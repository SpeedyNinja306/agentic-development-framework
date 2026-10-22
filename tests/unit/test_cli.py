from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from agentic_framework.cli import main


ROOT = Path(__file__).resolve().parents[2]


class CliTests(unittest.TestCase):
    def capture_main(self, arguments: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(arguments)
        return result, stdout.getvalue(), stderr.getvalue()

    def test_valid_repository_exits_zero(self) -> None:
        result, stdout, stderr = self.capture_main(["validate", str(ROOT)])
        self.assertEqual(0, result)
        self.assertEqual("OK: 5 core artifacts valid\n", stdout)
        self.assertEqual("", stderr)

    def test_invalid_repository_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result, stdout, stderr = self.capture_main(["validate", temporary])
        self.assertEqual(1, result)
        self.assertEqual("", stdout)
        self.assertIn("PATH_MISSING", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_missing_root_exits_two(self) -> None:
        missing = ROOT / "does-not-exist"
        result, stdout, stderr = self.capture_main(["validate", str(missing)])
        self.assertEqual(2, result)
        self.assertEqual("", stdout)
        self.assertIn("usage error", stderr)

    def test_unexpected_failure_exits_three_without_traceback(self) -> None:
        with mock.patch(
            "agentic_framework.cli.validate_repository",
            side_effect=RuntimeError("synthetic failure"),
        ):
            result, stdout, stderr = self.capture_main(["validate", str(ROOT)])
        self.assertEqual(3, result)
        self.assertEqual("", stdout)
        self.assertIn("internal error: RuntimeError: synthetic failure", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_module_entry_point_and_help(self) -> None:
        help_run = subprocess.run(
            [sys.executable, "-m", "agentic_framework", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, help_run.returncode)
        self.assertIn("validate", help_run.stdout)

        validate_run = subprocess.run(
            [sys.executable, "-m", "agentic_framework", "validate", "starter"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, validate_run.returncode)
        self.assertEqual("OK: 5 core artifacts valid\n", validate_run.stdout)
        self.assertEqual("", validate_run.stderr)

    def test_module_entry_point_exposes_exit_one_and_two(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            invalid_run = subprocess.run(
                [sys.executable, "-m", "agentic_framework", "validate", temporary],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(1, invalid_run.returncode)
        self.assertIn("PATH_MISSING", invalid_run.stderr)

        missing_run = subprocess.run(
            [
                sys.executable,
                "-m",
                "agentic_framework",
                "validate",
                str(ROOT / "does-not-exist"),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(2, missing_run.returncode)
        self.assertIn("usage error", missing_run.stderr)

        usage_run = subprocess.run(
            [sys.executable, "-m", "agentic_framework", "unknown-command"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(2, usage_run.returncode)
        self.assertIn("invalid choice", usage_run.stderr)

    def test_invalid_output_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            first = self.capture_main(["validate", temporary])
            second = self.capture_main(["validate", temporary])
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
