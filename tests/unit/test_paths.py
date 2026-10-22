from __future__ import annotations

import errno
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from agentic_framework.diagnostics import FrameworkError
from agentic_framework.paths import resolve_repo_path


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/fixtures/path_safety"


class PathSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        shutil.copytree(FIXTURE, self.base / "path_safety")
        self.repository = self.base / "path_safety/repository"
        self.outside = self.base / "path_safety/outside"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def make_symlink(self, target: str | Path, link: Path) -> None:
        try:
            os.symlink(target, link, target_is_directory=False)
        except NotImplementedError as exc:
            self.skipTest(f"host cannot create file symlinks: {exc}")
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314 or exc.errno in {
                errno.EPERM,
                errno.ENOSYS,
            }:
                self.skipTest(f"host cannot create file symlinks: {exc}")
            raise

    def make_directory_symlink(self, target: str | Path, link: Path) -> None:
        try:
            os.symlink(target, link, target_is_directory=True)
        except NotImplementedError as exc:
            self.skipTest(f"host cannot create directory symlinks: {exc}")
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314 or exc.errno in {
                errno.EPERM,
                errno.ENOSYS,
            }:
                self.skipTest(f"host cannot create directory symlinks: {exc}")
            raise

    def assert_path_code(self, value: str, code: str, **kwargs) -> None:
        with self.assertRaises(FrameworkError) as raised:
            resolve_repo_path(self.repository, value, **kwargs)
        self.assertEqual(code, raised.exception.code)

    def make_junction(self, target: Path, junction: Path) -> None:
        result = subprocess.run(
            ["cmd", "/d", "/c", "mklink", "/J", str(junction), str(target)],
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            self.skipTest(
                f"host cannot create a test junction: {result.stderr or result.stdout}"
            )

    def test_regular_file_is_accepted(self) -> None:
        resolved = resolve_repo_path(
            self.repository,
            "inside/target.txt",
            require_exists=True,
            require_regular_file=True,
        )
        self.assertEqual((self.repository / "inside/target.txt").resolve(), resolved)

    def test_unsafe_lexical_forms_are_rejected(self) -> None:
        cases = (
            ("C:\\outside.txt", "PATH_DRIVE"),
            ("C:outside.txt", "PATH_DRIVE"),
            ("\\\\server\\share\\outside.txt", "PATH_UNC"),
            ("/outside.txt", "PATH_ABSOLUTE"),
            ("inside/target.txt\x00suffix", "PATH_NUL"),
            ("inside\\target.txt", "PATH_SEPARATOR"),
            ("inside/target.txt:hidden", "PATH_ALTERNATE_STREAM"),
            ("inside/NUL.txt", "PATH_WINDOWS_DEVICE"),
            ("inside/CONIN$", "PATH_WINDOWS_DEVICE"),
            ("inside/CONOUT$", "PATH_WINDOWS_DEVICE"),
            ("inside/COM\N{SUPERSCRIPT ONE}.txt", "PATH_WINDOWS_DEVICE"),
            ("inside/LPT\N{SUPERSCRIPT THREE}.log", "PATH_WINDOWS_DEVICE"),
            ("inside/name.", "PATH_WINDOWS_ALIAS"),
            ("inside/name ", "PATH_WINDOWS_ALIAS"),
        )
        for value, code in cases:
            with self.subTest(value=value):
                self.assert_path_code(value, code)

    def test_internal_normalization_is_allowed_but_escape_is_rejected(self) -> None:
        resolved = resolve_repo_path(
            self.repository,
            "inside/../inside/target.txt",
            require_exists=True,
        )
        self.assertTrue(resolved.is_relative_to(self.repository.resolve()))
        self.assert_path_code("../outside/secret.txt", "PATH_ESCAPE")
        sibling = self.repository.parent / "repository-evil"
        sibling.mkdir()
        (sibling / "target.txt").write_text("outside", encoding="utf-8")
        self.assert_path_code("../repository-evil/target.txt", "PATH_ESCAPE")

    def test_in_repository_symlink_fixture_is_permitted(self) -> None:
        link = self.repository / "safe-link.txt"
        self.make_symlink("inside/target.txt", link)
        resolved = resolve_repo_path(
            self.repository,
            "safe-link.txt",
            require_exists=True,
            require_regular_file=True,
        )
        self.assertEqual((self.repository / "inside/target.txt").resolve(), resolved)

    def test_escaping_symlink_fixture_is_rejected(self) -> None:
        link = self.repository / "escape-link.txt"
        self.make_symlink("../outside/secret.txt", link)
        self.assert_path_code(
            "escape-link.txt",
            "PATH_ESCAPE",
            require_exists=True,
            require_regular_file=True,
        )

    def test_integrity_sensitive_evidence_fixture_rejects_symlink(self) -> None:
        link = self.repository / "evidence-link.txt"
        self.make_symlink("inside/target.txt", link)
        self.assert_path_code(
            "evidence-link.txt",
            "PATH_INTEGRITY_SYMLINK",
            require_exists=True,
            require_regular_file=True,
            integrity_sensitive=True,
        )

    def test_directory_symlink_is_allowed_normally_and_rejected_for_integrity(self) -> None:
        link = self.repository / "inside-link"
        self.make_directory_symlink("inside", link)
        resolved = resolve_repo_path(
            self.repository,
            "inside-link/target.txt",
            require_exists=True,
            require_regular_file=True,
        )
        self.assertEqual((self.repository / "inside/target.txt").resolve(), resolved)
        self.assert_path_code(
            "inside-link/target.txt",
            "PATH_INTEGRITY_SYMLINK",
            require_exists=True,
            require_regular_file=True,
            integrity_sensitive=True,
        )

    def test_symlink_chain_cannot_escape_and_reenter(self) -> None:
        outside_back = self.outside / "back"
        repository_link = self.repository / "chain-link"
        self.make_directory_symlink(self.repository / "inside", outside_back)
        self.make_directory_symlink(outside_back, repository_link)
        self.assert_path_code(
            "chain-link/target.txt",
            "PATH_ESCAPE",
            require_exists=True,
            require_regular_file=True,
        )

    def test_absolute_symlink_target_cannot_leave_and_reenter(self) -> None:
        target = self.repository / ".." / self.repository.name / "inside"
        link = self.repository / "absolute-reentry-link"
        self.make_directory_symlink(target, link)
        self.assert_path_code(
            "absolute-reentry-link/target.txt",
            "PATH_ESCAPE",
            require_exists=True,
            require_regular_file=True,
        )

    def test_symlink_parent_traversal_cannot_hide_later_escape(self) -> None:
        nested = self.repository / "inside/nested"
        nested.mkdir()
        internal_link = self.repository / "internal-link"
        outside_back = self.outside / "back"
        escaping_link = self.repository / "inside/chain-link"
        self.make_directory_symlink(nested, internal_link)
        self.make_directory_symlink(self.repository / "inside", outside_back)
        self.make_directory_symlink(outside_back, escaping_link)
        self.assert_path_code(
            "internal-link/../chain-link/target.txt",
            "PATH_ESCAPE",
            require_exists=True,
            require_regular_file=True,
        )

    def test_symlink_target_cannot_hide_portability_alias(self) -> None:
        cases = (
            ("inside/base.txt:hidden", "PATH_ALTERNATE_STREAM"),
            ("inside/NUL.txt", "PATH_WINDOWS_DEVICE"),
            ("inside/trailing.", "PATH_WINDOWS_ALIAS"),
            ("inside/trailing ", "PATH_WINDOWS_ALIAS"),
        )
        for index, (target, code) in enumerate(cases):
            with self.subTest(target=target):
                link = self.repository / f"alias-link-{index}"
                self.make_symlink(target, link)
                try:
                    self.assert_path_code(str(link.name), code)
                finally:
                    link.unlink(missing_ok=True)

    @unittest.skipUnless(os.name == "nt", "Windows junction behavior")
    def test_internal_junction_is_rejected_only_for_integrity_sensitive_input(self) -> None:
        junction = self.repository / "inside-junction"
        self.make_junction(self.repository / "inside", junction)
        try:
            resolved = resolve_repo_path(
                self.repository,
                "inside-junction/target.txt",
                require_exists=True,
                require_regular_file=True,
            )
            self.assertEqual((self.repository / "inside/target.txt").resolve(), resolved)
            self.assert_path_code(
                "inside-junction/target.txt",
                "PATH_INTEGRITY_SYMLINK",
                require_exists=True,
                require_regular_file=True,
                integrity_sensitive=True,
            )
        finally:
            if junction.exists():
                os.rmdir(junction)

    @unittest.skipUnless(os.name == "nt", "Windows junction behavior")
    def test_external_junction_is_rejected(self) -> None:
        junction = self.repository / "outside-junction"
        self.make_junction(self.outside, junction)
        try:
            self.assert_path_code(
                "outside-junction/secret.txt",
                "PATH_ESCAPE",
                require_exists=True,
                require_regular_file=True,
            )
            self.assert_path_code(
                "outside-junction/../repository/inside/target.txt",
                "PATH_ESCAPE",
                require_exists=True,
                require_regular_file=True,
            )
        finally:
            if junction.exists():
                os.rmdir(junction)

    @unittest.skipUnless(os.name == "nt", "Windows junction behavior")
    def test_junction_chain_cannot_escape_and_reenter(self) -> None:
        outside_back = self.outside / "back"
        repository_link = self.repository / "chain-link"
        self.make_junction(self.repository / "inside", outside_back)
        self.make_junction(outside_back, repository_link)
        try:
            self.assert_path_code(
                "chain-link/target.txt",
                "PATH_ESCAPE",
                require_exists=True,
                require_regular_file=True,
            )
        finally:
            if repository_link.exists():
                os.rmdir(repository_link)
            if outside_back.exists():
                os.rmdir(outside_back)

    @unittest.skipUnless(os.name == "nt", "NTFS alternate-data-stream behavior")
    def test_actual_alternate_data_stream_is_rejected(self) -> None:
        base = self.repository / "inside/ads-base.txt"
        base.write_text("base", encoding="utf-8")
        stream = Path(f"{base}:hidden")
        try:
            stream.write_text("hidden", encoding="utf-8")
        except OSError as exc:
            self.skipTest(f"fixture filesystem does not support ADS: {exc}")
        try:
            self.assert_path_code(
                "inside/ads-base.txt:hidden",
                "PATH_ALTERNATE_STREAM",
                require_exists=True,
                require_regular_file=True,
            )
        finally:
            stream.unlink(missing_ok=True)

    def test_spaces_and_unicode_are_not_over_restricted(self) -> None:
        path = self.repository / "inside/valid name é.txt"
        path.write_text("valid", encoding="utf-8")
        resolved = resolve_repo_path(
            self.repository,
            "inside/valid name é.txt",
            require_exists=True,
            require_regular_file=True,
        )
        self.assertEqual(path.resolve(), resolved)

    def test_regular_file_is_allowed_for_integrity_sensitive_operation(self) -> None:
        resolve_repo_path(
            self.repository,
            "inside/target.txt",
            require_exists=True,
            require_regular_file=True,
            integrity_sensitive=True,
        )

    def test_directory_fails_explicit_regular_file_requirement(self) -> None:
        self.assert_path_code(
            "inside", "PATH_NOT_FILE", require_exists=True, require_regular_file=True
        )


if __name__ == "__main__":
    unittest.main()
