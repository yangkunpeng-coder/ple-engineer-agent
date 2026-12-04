"""Read bounded workbook ranges without modifying the source workbook."""
import asyncio
import io
import json
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from pydantic import Field

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


def _inspect(data, start_sheet, max_sheets):
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=False)
    try:
        sheets = [{"name": s.title, "state": s.sheet_state,
                   "reported_rows": s.max_row, "reported_columns": s.max_column}
                  for s in workbook.worksheets[start_sheet-1:start_sheet-1+max_sheets]]
        next_sheet = start_sheet + len(sheets)
        return {"sheet_count": len(workbook.worksheets), "sheets": sheets,
                "next_sheet": next_sheet if next_sheet <= len(workbook.worksheets) else None,
                "note": "Dimensions are workbook-reported and may include formatting or be absent."}
    finally:
        workbook.close()


@tool
async def inspect_excel(path: str, context: ToolContext,
                        start_sheet: Annotated[int, Field(ge=1)] = 1,
                        max_sheets: Annotated[int, Field(ge=1, le=100)] = 40) -> dict:
    """List worksheets and reported dimensions in an XLSX or XLSM file before reading ranges.

    Args:
        path: Workbook path inside the task container. Legacy XLS is not supported.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        start_sheet: First worksheet index, starting at 1.
        max_sheets: Maximum worksheet names returned per call.

    Returns:
        Worksheet names, visibility, reported row and column counts, and pagination.
    """
    return await asyncio.to_thread(_inspect, await context.session.read_file(path), start_sheet, max_sheets)


def _cell_value(value, limit):
    if isinstance(value, (date, datetime, time)):
        return value.isoformat(), False
    if isinstance(value, timedelta):
        return str(value), False
    if value is None or isinstance(value, (int, float, bool)):
        return value, False
    text = str(value)
    return text[:limit], len(text) > limit


def _read(data, sheet, start_row, row_count, start_column, column_count, mode, max_cell_chars):
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=mode == "cached")
    try:
        if sheet not in workbook.sheetnames:
            return ToolResult(False, "Worksheet not found; use inspect_excel to list sheet names")
        ws = workbook[sheet]
        end_row = start_row + row_count - 1
        end_col = start_column + column_count - 1
        if end_row > 1048576 or end_col > 16384:
            return ToolResult(False, "Requested range exceeds Excel worksheet limits")
        if ws.max_row is not None:
            end_row = min(end_row, ws.max_row)
        if end_row < start_row:
            return {"sheet": sheet, "mode": mode, "columns": [get_column_letter(c) for c in range(start_column, end_col+1)],
                    "rows": [], "truncated_cells": [], "next_row": None}
        rows = []
        clipped = []
        for index, row in enumerate(ws.iter_rows(min_row=start_row, max_row=end_row,
                  min_col=start_column, max_col=end_col, values_only=True), start_row):
            values, truncated = [], []
            for column, cell in enumerate(row, start_column):
                value, cut = _cell_value(cell, max_cell_chars)
                values.append(value)
                if cut:
                    truncated.append(f"{get_column_letter(column)}{index}")
            record = {"row": index, "values": values}
            if len(json.dumps({"rows": [*rows, record], "truncated_cells": clipped + truncated}, ensure_ascii=False)) > 13500:
                if not rows:
                    return ToolResult(False, "Row exceeds output budget; request fewer columns or smaller max_cell_chars")
                break
            rows.append(record)
            clipped.extend(truncated)
        next_row = start_row + len(rows)
        more = bool(rows) and (ws.max_row is None or next_row <= ws.max_row)
        return {"sheet": sheet, "mode": mode, "columns": [get_column_letter(c) for c in range(start_column, end_col+1)],
                "rows": rows, "truncated_cells": clipped, "next_row": next_row if more else None,
                "note": "Cached formula results can be missing or stale; formulas are never recalculated."}
    finally:
        workbook.close()


@tool
async def read_excel_range(path: str, sheet: str, context: ToolContext,
                           start_row: Annotated[int, Field(ge=1, le=1048576)] = 1,
                           row_count: Annotated[int, Field(ge=1, le=100)] = 20,
                           start_column: Annotated[int, Field(ge=1, le=16384)] = 1,
                           column_count: Annotated[int, Field(ge=1, le=50)] = 15,
                           mode: Literal["cached", "formula"] = "cached",
                           max_cell_chars: Annotated[int, Field(ge=20, le=2000)] = 300) -> dict | ToolResult:
    """Read a bounded rectangular Excel range, with original row numbers and column letters. Does not edit or recalculate.

    Args:
        path: XLSX or XLSM workbook path inside the task container.
        sheet: Exact worksheet name from inspect_excel.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        start_row: First row number, starting at 1.
        row_count: Requested number of rows, at most 100.
        start_column: First column index, A=1, B=2, and so on.
        column_count: Requested number of columns, at most 50.
        mode: cached returns stored values; formula returns formula strings where present.
        max_cell_chars: Maximum characters per text cell; clipped cells are reported by address.

    Returns:
        Column labels, rows with values, next row if available, and addresses of truncated cells.
    """
    data = await context.session.read_file(path)
    return await asyncio.to_thread(_read, data, sheet, start_row, row_count, start_column, column_count, mode, max_cell_chars)
