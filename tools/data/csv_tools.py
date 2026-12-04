"""Small reusable CSV preview tool."""
import csv
import io
from itertools import islice
from typing import Annotated

from pydantic import Field

from tool_system.decorator import tool
from tool_system.types import ToolContext


@tool
async def preview_csv(path: str, context: ToolContext,
                      max_rows: Annotated[int, Field(ge=1, le=100)] = 10,
                      delimiter: Annotated[str, Field(min_length=1, max_length=1)] = ",") -> dict:
    """Preview a UTF-8 CSV file with its header and a limited number of rows.

    Args:
        path: CSV file path in the task container.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        max_rows: Maximum number of data rows, from 1 to 100.
        delimiter: Single-character field separator; comma by default.

    Returns:
        Header, sample data rows and whether more rows exist.
    """
    text = (await context.session.read_file(path)).decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    header = next(reader, [])
    rows = list(islice(reader, max_rows + 1))
    return {"header": header, "rows": rows[:max_rows], "has_more": len(rows) > max_rows}
