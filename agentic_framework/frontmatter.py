"""Strict UTF-8 Markdown plus TOML frontmatter reader."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import Any

from .diagnostics import FrameworkError


MAX_FRONTMATTER_BYTES = 64 * 1024


@dataclass(frozen=True, slots=True)
class ParsedMarkdown:
    metadata: dict[str, Any]
    body: str


def _reject_unsupported_toml_values(value: Any, location: str = "metadata") -> None:
    if isinstance(value, (float, dt.date, dt.time, dt.datetime)):
        raise FrameworkError(
            "FM_UNSUPPORTED_TYPE",
            f"{location} uses an unsupported TOML value type: {type(value).__name__}",
        )
    if isinstance(value, dict):
        for key, child in value.items():
            _reject_unsupported_toml_values(child, f"{location}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_unsupported_toml_values(child, f"{location}[{index}]")


def parse_markdown(path: Path) -> ParsedMarkdown:
    """Read one framework record without accepting ambiguous frontmatter."""

    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise FrameworkError("FILE_READ", str(exc)) from exc

    if raw.startswith(b"\xef\xbb\xbf"):
        raise FrameworkError("FM_BOM", "UTF-8 byte-order marks are not allowed")

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FrameworkError(
            "FM_UTF8", f"file is not valid UTF-8 at byte {exc.start}"
        ) from exc

    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "+++":
        raise FrameworkError(
            "FM_OPEN", "the first line must be the standalone delimiter +++"
        )

    close_index: int | None = None
    frontmatter_size = 0
    for index, line in enumerate(lines[1:], start=1):
        if line.rstrip("\r\n") == "+++":
            close_index = index
            break
        frontmatter_size += len(line.encode("utf-8"))
        if frontmatter_size > MAX_FRONTMATTER_BYTES:
            raise FrameworkError(
                "FM_TOO_LARGE",
                f"frontmatter exceeds {MAX_FRONTMATTER_BYTES} bytes",
            )

    if close_index is None:
        raise FrameworkError("FM_CLOSE", "frontmatter has no closing +++ delimiter")

    frontmatter = "".join(lines[1:close_index])
    try:
        metadata = tomllib.loads(frontmatter)
    except tomllib.TOMLDecodeError as exc:
        raise FrameworkError("FM_TOML", f"invalid TOML: {exc}") from exc

    _reject_unsupported_toml_values(metadata)
    return ParsedMarkdown(metadata=metadata, body="".join(lines[close_index + 1 :]))
