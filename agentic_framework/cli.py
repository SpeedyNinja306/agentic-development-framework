"""Command-line interface for deterministic repository validation."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .artifacts import validate_repository


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentic-framework",
        description="Validate repository-local agentic framework records.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate = subparsers.add_parser(
        "validate",
        help="validate the five canonical v0.1 records without executing commands",
    )
    validate.add_argument(
        "root",
        nargs="?",
        default=".",
        help="repository root to validate (default: current directory)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command != "validate":
        return 2

    root = Path(args.root)
    if not root.exists() or not root.is_dir():
        print(f"usage error: repository root is not a directory: {root}", file=sys.stderr)
        return 2

    try:
        diagnostics = validate_repository(root)
    except Exception as exc:  # internal contracts or programming failures
        print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3

    if diagnostics:
        for diagnostic in diagnostics:
            print(diagnostic.render(), file=sys.stderr)
        print(f"INVALID: {len(diagnostics)} diagnostic(s)", file=sys.stderr)
        return 1

    print("OK: 5 core artifacts valid")
    return 0
