"""Deterministic diagnostics shared by parsers and validators."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A single user-actionable validation failure."""

    path: str
    code: str
    message: str
    location: str = ""

    def sort_key(self) -> tuple[str, str, str, str]:
        return (self.path.casefold(), self.location, self.code, self.message)

    def render(self) -> str:
        where = f"{self.path}:{self.location}" if self.location else self.path
        return f"{where}: {self.code}: {self.message}"


class FrameworkError(Exception):
    """Expected framework failure that can be rendered without a traceback."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
