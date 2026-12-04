"""Create or append literal tabular XLSX sheets using bounded, explicit inputs."""
import asyncio
import io
import math
import re
import zipfile
from typing import Annotated, Literal
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Cell = str | int | float | bool | None


def _write(base: bytes | None, sheet: str, columns: list[str], rows: list[list[Cell]],
           mode: Literal["new", "append", "replace"]) -> tuple[bytes, dict]:
    if base is None:
        wb = Workbook()
        active = wb.active
        if active is None:
            raise ValueError('New workbook has no active worksheet')
        wb.remove(active)
    else:
        if len(base) > 8*1024*1024:
            raise ValueError('Existing workbook exceeds 8 MiB')
        with zipfile.ZipFile(io.BytesIO(base)) as archive:
            if sum(x.file_size for x in archive.infolist()) > 64*1024*1024:
                raise ValueError('Workbook XML exceeds 64 MiB')
        wb = load_workbook(io.BytesIO(base))
    try:
        if any(n.casefold()==sheet.casefold() and n!=sheet for n in wb.sheetnames):
            raise ValueError('Sheet name differs from existing name only in case')
        if mode == 'append' and sheet in wb.sheetnames:
            ws = wb[sheet]
            if list(next(ws.iter_rows(min_row=1, max_row=1, values_only=True))) != columns:
                raise ValueError('Existing worksheet header differs from supplied columns')
        else:
            if sheet in wb.sheetnames:
                if mode != 'replace':
                    raise ValueError('Worksheet exists; choose append or replace')
                index = wb.sheetnames.index(sheet)
                wb.remove(wb[sheet])
                ws = wb.create_sheet(sheet,index)
            else:
                ws = wb.create_sheet(sheet)
            for j,col in enumerate(columns,1):
                cell = ws.cell(1,j,col)
                cell.data_type = 's'
                cell.font = Font(bold=True,color='FFFFFF')
                cell.fill = PatternFill('solid',fgColor='244B70')
                cell.alignment = Alignment(wrap_text=True)
                ws.column_dimensions[get_column_letter(j)].width = min(46,max(15,len(col)+3))
            ws.freeze_panes = 'A2'
        if ws.max_row + len(rows) > 50000:
            raise ValueError('Worksheet exceeds 50000 rows')
        if sum(s.max_row*s.max_column for s in wb.worksheets)+len(rows)*len(columns)>250000:
            raise ValueError('Workbook exceeds 250000 cell budget')
        first_row = ws.max_row+1
        for index,row in enumerate(rows,first_row):
            # Explicit index also retains wholly blank rows in a single call.
            for j,value in enumerate(row,1):
                cell = ws.cell(index,j,value)
                if isinstance(value,str):
                    cell.data_type = 's'  # strings starting with = are literal, not formulas
        ws.auto_filter.ref = f'A1:{get_column_letter(len(columns))}{ws.max_row}'
        result = io.BytesIO()
        wb.save(result)
        return result.getvalue(), {'sheet':sheet,'sheets':wb.sheetnames,'data_rows':ws.max_row-1}
    finally:
        wb.close()


@tool
async def write_xlsx_table(path: str, sheet: Annotated[str,Field(min_length=1,max_length=31)],
                           columns: Annotated[list[Annotated[str,Field(min_length=1,max_length=200)]],Field(min_length=1,max_length=50)],
                           rows: Annotated[list[list[Cell]],Field(max_length=2000)], context: ToolContext,
                           mode: Literal['new','append','replace'] = 'new',
                           base_path: str | None = None) -> dict | ToolResult:
    """Create a new XLSX or add, append or replace a named table sheet in an existing simple data workbook. Header is row 1; numeric values stay numeric and strings are literal, never formulas. Other worksheets are retained by openpyxl, but complex Excel objects and cached formula values may not survive a round trip.

    Args:
        path: Destination XLSX in the task container; parent must exist.
        sheet: Target worksheet name, case-insensitive unique, 1 to 31 characters.
        columns: Ordered, unique header strings.
        rows: Rectangular data rows matching columns; use numbers for numeric results and null for blanks. No formulas are evaluated or created.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        mode: new requires no base and creates a new workbook; append requires base and appends to matching headers or creates missing sheet; replace requires base and replaces the named sheet or creates it.
        base_path: Existing XLSX for append or replace, may equal destination; omitted for new.

    Returns:
        Destination, bytes written, sheet names and resulting data row count. Errors during input validation do not write output.
    """
    if not path.lower().endswith('.xlsx') or (base_path and not base_path.lower().endswith('.xlsx')):
        return ToolResult(False,'Use .xlsx paths')
    if (mode=='new') != (base_path is None):
        return ToolResult(False,'new requires no base_path; append/replace require base_path')
    if re.search(r'[\\/*?:\[\]]',sheet) or sheet.startswith("'") or sheet.endswith("'"):
        return ToolResult(False,'Invalid worksheet name')
    if len(set(columns)) != len(columns) or any(not c.strip() for c in columns):
        return ToolResult(False,'Headers must be nonblank and unique')
    if any(len(r)!=len(columns) or all(v is None for v in r) for r in rows) or len(rows)*len(columns)>20000:
        return ToolResult(False,'Rows must be rectangular, not entirely null, and at most 20000 cells per call')
    text_size = sum(len(c) for c in columns)
    for v in (v for r in rows for v in r):
        if isinstance(v,float) and not math.isfinite(v):
            return ToolResult(False,'Nonfinite numeric value')
        if isinstance(v,int) and not isinstance(v,bool) and abs(v)>999999999999999:
            return ToolResult(False,'Integer exceeds Excel exact precision; supply it as text')
        if isinstance(v,str):
            if len(v)>32767:
                return ToolResult(False,'Text exceeds Excel cell limit')
            text_size += len(v)
    if text_size>500000:
        return ToolResult(False,'Text exceeds per-call budget')
    try:
        base = await context.session.read_file(base_path) if base_path else None
        data, info = await asyncio.to_thread(_write,base,sheet,columns,rows,mode)
    except ValueError as exc:
        return ToolResult(False,str(exc))
    size = await context.session.write_file(path,data)
    return {'path':path,'bytes_written':size,**info}
