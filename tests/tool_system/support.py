"""Typed test helpers for tool boundaries; never used by the Agent runtime."""
from typing import Any
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

# Raw tool payloads intentionally include malformed and heterogeneous JSON in
# negative tests. The executor, rather than a Python constructor, validates them.
RawToolArgs = dict[str, Any]


def active_sheet(workbook: Workbook) -> Worksheet:
    sheet = workbook.active
    if not isinstance(sheet, Worksheet):
        raise AssertionError("Expected an active worksheet in test workbook")
    return sheet

from tool_system.types import ToolResult


class SessionStub:
    """Fail explicitly if a test invokes an operation it has not provided."""

    async def exec(self, command: str, /) -> dict[str, Any]:
        raise AssertionError(f"Unexpected exec: {command}")

    async def read_file(self, path: str, /) -> bytes:
        raise AssertionError(f"Unexpected read: {path}")

    async def write_file(self, path: str, data: bytes | str, /) -> int:
        raise AssertionError(f"Unexpected write: {path}")

    async def log(self, text: str, /) -> None:
        raise AssertionError(f"Unexpected log: {text}")


def expect_dict(result: dict[str, Any] | ToolResult) -> dict[str, Any]:
    """Narrow a tool result and report its real failure instead of a TypeError."""
    if isinstance(result, ToolResult):
        raise AssertionError(f"Expected dictionary result, got: {result.to_text()}")
    if not isinstance(result, dict):
        raise AssertionError(f"Expected dictionary result, got: {type(result).__name__}")
    return result
