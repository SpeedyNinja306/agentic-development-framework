"""Repository-bound path resolution with operation-sensitive symlink rules."""

from __future__ import annotations

from collections import deque
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import stat

from .diagnostics import FrameworkError


_RESERVED_WINDOWS_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "CLOCK$",
    "CONIN$",
    "CONOUT$",
}
_DEVICE_SUFFIXES = tuple(str(number) for number in range(1, 10)) + (
    "¹",
    "²",
    "³",
)
_RESERVED_WINDOWS_NAMES.update(f"COM{suffix}" for suffix in _DEVICE_SUFFIXES)
_RESERVED_WINDOWS_NAMES.update(f"LPT{suffix}" for suffix in _DEVICE_SUFFIXES)


def _reject_portability_aliases(parts: tuple[str, ...]) -> None:
    for part in parts:
        if part in ("", ".", ".."):
            continue
        if "\x00" in part:
            raise FrameworkError("PATH_NUL", "path contains a NUL byte")
        if "\\" in part:
            raise FrameworkError(
                "PATH_SEPARATOR", "repository paths must use forward slashes"
            )
        if ":" in part:
            raise FrameworkError(
                "PATH_ALTERNATE_STREAM",
                "NTFS alternate-data-stream paths are not allowed",
            )
        if part.endswith((" ", ".")):
            raise FrameworkError(
                "PATH_WINDOWS_ALIAS",
                "path components must not end with a space or dot",
            )
        device_name = part.split(".", 1)[0].upper()
        if device_name in _RESERVED_WINDOWS_NAMES:
            raise FrameworkError(
                "PATH_WINDOWS_DEVICE",
                "Windows reserved device names are not allowed",
            )


def _reject_lexically_unsafe_path(value: str) -> None:
    if not value:
        raise FrameworkError("PATH_EMPTY", "path must not be empty")
    if "\x00" in value:
        raise FrameworkError("PATH_NUL", "path contains a NUL byte")

    windows_path = PureWindowsPath(value)
    posix_path = PurePosixPath(value)
    if windows_path.drive:
        if str(windows_path.drive).startswith("\\\\"):
            raise FrameworkError("PATH_UNC", "UNC paths are not allowed")
        raise FrameworkError("PATH_DRIVE", "drive-qualified paths are not allowed")
    if windows_path.root or posix_path.is_absolute():
        raise FrameworkError("PATH_ABSOLUTE", "absolute paths are not allowed")

    if "\\" in value:
        raise FrameworkError(
            "PATH_SEPARATOR", "repository paths must use forward slashes"
        )
    _reject_portability_aliases(windows_path.parts)


def _is_link_or_reparse(metadata: os.stat_result) -> bool:
    if stat.S_ISLNK(metadata.st_mode):
        return True
    attributes = getattr(metadata, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(reparse_flag and attributes & reparse_flag)


def _strip_windows_namespace(value: str) -> str:
    if value.startswith("\\\\?\\UNC\\"):
        return "\\\\" + value[8:]
    if value.startswith("\\\\?\\"):
        return value[4:]
    if value.startswith("\\??\\"):
        return value[4:]
    return value


def _relative_to_root_alias(target: Path, root: Path) -> Path | None:
    try:
        return target.relative_to(root)
    except ValueError:
        pass

    if os.name != "nt":
        return None

    # Windows link targets may use an 8.3 spelling while ``root`` uses the
    # corresponding long path. Walk lexical prefixes only until the first
    # parent traversal so the alias check cannot collapse a leave-and-reenter
    # target before containment is evaluated component by component.
    current = Path(target.anchor)
    relative_parts = target.parts[1:] if target.anchor else target.parts
    for index, part in enumerate(relative_parts):
        if part == "..":
            break
        if part in ("", "."):
            continue
        current /= part
        try:
            metadata = os.lstat(current)
            if _is_link_or_reparse(metadata):
                continue
            if os.path.samefile(current, root):
                return Path(*relative_parts[index + 1 :])
        except (FileNotFoundError, NotADirectoryError, OSError, ValueError):
            continue
    return None


def _resolve_candidate(
    root: Path, value: str, *, integrity_sensitive: bool
) -> Path:
    pending = deque(Path(value).parts)
    current = root
    link_hops = 0

    while pending:
        part = pending.popleft()
        if part in ("", "."):
            continue
        if part == "..":
            current = current.parent
            if not current.is_relative_to(root):
                raise FrameworkError(
                    "PATH_ESCAPE", "path traversal leaves the repository root"
                )
            continue

        entry = current / part
        try:
            metadata = os.lstat(entry)
        except (FileNotFoundError, NotADirectoryError):
            current = entry
            continue
        except OSError as exc:
            raise FrameworkError("PATH_INSPECT", str(exc)) from exc

        if not _is_link_or_reparse(metadata):
            current = entry
            continue

        if integrity_sensitive:
            raise FrameworkError(
                "PATH_INTEGRITY_SYMLINK",
                "links and reparse points are not supported for integrity-sensitive inputs",
            )

        link_hops += 1
        if link_hops > 40:
            raise FrameworkError("PATH_LINK_LIMIT", "too many link hops")

        try:
            raw_target = _strip_windows_namespace(os.fspath(os.readlink(entry)))
        except OSError as exc:
            raise FrameworkError(
                "PATH_REPARSE_UNSUPPORTED",
                f"cannot inspect link or reparse target: {exc}",
            ) from exc

        target = Path(raw_target)
        remaining = tuple(pending)
        if target.is_absolute():
            relative_target = _relative_to_root_alias(target, root)
            if relative_target is None:
                raise FrameworkError(
                    "PATH_ESCAPE",
                    "a link component targets outside the repository root",
                )
            _reject_portability_aliases(relative_target.parts)
            pending = deque(relative_target.parts + remaining)
            current = root
        else:
            if os.name == "nt":
                windows_target = PureWindowsPath(raw_target)
                if windows_target.drive or windows_target.root:
                    raise FrameworkError(
                        "PATH_ESCAPE", "a link target uses an unsafe Windows anchor"
                    )
            _reject_portability_aliases(target.parts)
            pending = deque(target.parts + remaining)
            current = entry.parent

    if not current.is_relative_to(root):
        raise FrameworkError(
            "PATH_ESCAPE", "resolved path is outside the repository root"
        )
    return current


def resolve_repo_path(
    repository_root: Path,
    value: str,
    *,
    require_exists: bool = False,
    require_regular_file: bool = False,
    integrity_sensitive: bool = False,
) -> Path:
    """Resolve a path while keeping the result inside the repository.

    Safe in-repository symlinks are permitted. Integrity-sensitive operations
    reject any link or reparse component because v0.1 does not define link
    provenance.
    """

    _reject_lexically_unsafe_path(value)

    try:
        root = repository_root.resolve(strict=True)
    except OSError as exc:
        raise FrameworkError("ROOT_RESOLVE", str(exc)) from exc

    if not root.is_dir():
        raise FrameworkError("ROOT_NOT_DIRECTORY", "repository root is not a directory")

    candidate = _resolve_candidate(root, value, integrity_sensitive=integrity_sensitive)

    if require_exists and not candidate.exists():
        raise FrameworkError("PATH_MISSING", "path does not exist")
    if require_regular_file and not candidate.is_file():
        raise FrameworkError("PATH_NOT_FILE", "path must resolve to a regular file")
    return candidate


def validate_repo_relative_path(value: str) -> None:
    """Validate lexical portability without resolving against a repository."""

    _reject_lexically_unsafe_path(value)
