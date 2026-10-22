from __future__ import annotations

import tempfile
from pathlib import Path
import unittest

from agentic_framework.diagnostics import FrameworkError
from agentic_framework.frontmatter import MAX_FRONTMATTER_BYTES, parse_markdown


ROOT = Path(__file__).resolve().parents[2]


class FrontmatterTests(unittest.TestCase):
    def parse_bytes(self, content: bytes):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "record.md"
            path.write_bytes(content)
            return parse_markdown(path)

    def assert_code(self, content: bytes, code: str) -> None:
        with self.assertRaises(FrameworkError) as raised:
            self.parse_bytes(content)
        self.assertEqual(code, raised.exception.code)

    def test_valid_fixture(self) -> None:
        parsed = parse_markdown(ROOT / "tests/fixtures/frontmatter/valid.md")
        self.assertEqual("fixture/v0.1", parsed.metadata["format"])
        self.assertIn("Valid body.", parsed.body)

    def test_crlf_is_accepted(self) -> None:
        parsed = self.parse_bytes(b"+++\r\nvalue = 1\r\n+++\r\n\r\nBody\r\n")
        self.assertEqual({"value": 1}, parsed.metadata)

    def test_bom_is_rejected(self) -> None:
        self.assert_code(b"\xef\xbb\xbf+++\nvalue = 1\n+++\n", "FM_BOM")

    def test_invalid_utf8_is_rejected(self) -> None:
        self.assert_code(b"+++\nvalue = \xff\n+++\n", "FM_UTF8")

    def test_opening_delimiter_must_be_first_and_standalone(self) -> None:
        for content in (b"\n+++\n+++\n", b"+++ \n+++\n"):
            with self.subTest(content=content):
                self.assert_code(content, "FM_OPEN")

    def test_closing_delimiter_is_required(self) -> None:
        self.assert_code(b"+++\nvalue = 1\n", "FM_CLOSE")

    def test_invalid_and_duplicate_toml_are_rejected(self) -> None:
        for content in (
            b"+++\nvalue = [\n+++\n",
            b"+++\nvalue = 1\nvalue = 2\n+++\n",
        ):
            with self.subTest(content=content):
                self.assert_code(content, "FM_TOML")

    def test_native_dates_times_and_floats_are_rejected(self) -> None:
        for value in (b"1.5", b"2026-10-22", b"12:30:00", b"2026-10-22T12:30:00Z"):
            with self.subTest(value=value):
                self.assert_code(b"+++\nvalue = " + value + b"\n+++\n", "FM_UNSUPPORTED_TYPE")

    def test_frontmatter_size_limit_is_enforced(self) -> None:
        padding = b"a" * (MAX_FRONTMATTER_BYTES + 1)
        self.assert_code(b"+++\nvalue = \"" + padding + b"\"\n+++\n", "FM_TOO_LARGE")


if __name__ == "__main__":
    unittest.main()
