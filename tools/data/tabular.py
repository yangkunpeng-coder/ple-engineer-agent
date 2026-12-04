"""Generic CSV generation and grouped numeric reconciliation."""
import asyncio
import csv
import io
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import PurePosixPath
from typing import Annotated

from pydantic import Field

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Cell = str | int | float | bool | None


def _csv_text(columns, rows):
    stream=io.StringIO(newline='')
    writer=csv.writer(stream,lineterminator='\n')
    writer.writerow(columns); writer.writerows(rows)
    return stream.getvalue()


def _check_header(columns):
    if not columns or any(not s.strip() for s in columns) or len(set(columns))!=len(columns):
        raise ValueError('Header names must be nonempty and unique')


@tool
async def write_csv_rows(path: str, columns: Annotated[list[str],Field(min_length=1,max_length=100)],
                         rows: Annotated[list[list[Cell]],Field(max_length=10000)],
                         context: ToolContext) -> dict | ToolResult:
    """Write a UTF-8 CSV deliverable with explicit columns and rows, preserving quoting and field order. Validates row width before writing; does not invent missing values.

    Args:
        path: Destination CSV path inside the task container; overwrites an existing file.
        columns: Unique nonempty header names, in desired output order.
        rows: Data rows in header order; null becomes an empty cell. Maximum 10000 rows and 5 MiB encoded output.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Destination path, number of rows and bytes written, or a validation error before writing.
    """
    if not path.lower().endswith('.csv'):
        return ToolResult(False,'Destination must end in .csv')
    try:
        _check_header(columns)
        for i,row in enumerate(rows,1):
            if len(row)!=len(columns):
                raise ValueError(f'Data row {i} has wrong number of fields')
        result=await asyncio.to_thread(_csv_text,columns,rows)
        if len(result.encode())>5*1024*1024:
            raise ValueError('CSV output exceeds 5 MiB')
    except ValueError as exc:
        return ToolResult(False,str(exc))
    size=await context.session.write_file(path,result)
    return {'path':path,'rows':len(rows),'bytes_written':size}


def _aggregate(data, group_by, sum_columns, count_name):
    if count_name in group_by+sum_columns or set(group_by)&set(sum_columns):
        raise ValueError('Grouping, summed and count column names must be distinct')
    _check_header(group_by); _check_header([*sum_columns, count_name])
    reader=csv.reader(io.StringIO(data.decode('utf-8-sig'),newline=''),strict=True)
    header=next(reader,[]); _check_header(header)
    if not set(group_by+sum_columns)<=set(header):
        raise ValueError('Requested columns do not exist in input CSV')
    group_indices=[header.index(x) for x in group_by]; sum_indices=[header.index(x) for x in sum_columns]
    groups={}; total=0
    with localcontext() as ctx:
        ctx.prec=120
        for row in reader:
            total+=1
            if len(row)!=len(header):
                raise ValueError(f'Wrong row width at line {reader.line_num}')
            key=tuple(row[i] for i in group_indices)
            if any(not k.strip() for k in key):
                raise ValueError(f'Empty group key at line {reader.line_num}')
            try:
                values=[Decimal(row[i].strip()) for i in sum_indices]
                if any(not x.is_finite() or len(x.as_tuple().digits)>30 or abs(x.adjusted())>30 for x in values):
                    raise ValueError('Nonfinite or oversized number')
            except (InvalidOperation,ValueError) as exc:
                raise ValueError(f'Invalid numeric field at line {reader.line_num}') from exc
            if key not in groups:
                if len(groups)>=100000:
                    raise ValueError('Too many distinct groups; split the source file')
                groups[key]=[0,[Decimal(0)]*len(values)]
            item=groups[key]; item[0]+=1; item[1]=[a+b for a,b in zip(item[1],values, strict=True)]
    columns=group_by+sum_columns+[count_name]
    rows=[list(key)+[format(x,'f') for x in values]+[count] for key,(count,values) in sorted(groups.items())]
    return columns,rows,total


@tool
async def aggregate_csv(path: str, group_by: Annotated[list[str],Field(min_length=1,max_length=12)],
                        context: ToolContext,
                        sum_columns: Annotated[list[str],Field(max_length=12)] | None = None,
                        count_column: str = 'row_count',
                        output_csv: str | None = None,
                        offset: Annotated[int,Field(ge=0)] = 0,
                        limit: Annotated[int,Field(ge=1,le=40)] = 20) -> dict | ToolResult:
    """Group CSV records by exact key fields, sum specified numeric columns with decimal arithmetic, and count records. Use to reconcile location counts, quantities or cost subtotals; no filtering or semantic deduplication is inferred.

    Args:
        path: UTF-8 source CSV task path with a header.
        group_by: Exact header names forming the composite grouping key.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        sum_columns: Numeric columns to sum, or omit for simple row counting. Blank/nonfinite values are rejected.
        count_column: Name of the generated record-count column; must not conflict with output keys/sums.
        output_csv: Optional distinct task CSV path for all grouped records, overwriting an existing file.
        offset: Offset into the sorted groups for text preview.
        limit: Maximum number of groups in the preview.

    Returns:
        Source row count, group count, output columns and paginated rows; decimal sums are exact text. Optional full CSV.
    """
    if output_csv and (not output_csv.lower().endswith('.csv') or PurePosixPath(path)==PurePosixPath(output_csv)):
        return ToolResult(False,'Output must be a distinct CSV path')
    try:
        columns,rows,total=await asyncio.to_thread(_aggregate,await context.session.read_file(path),group_by,sum_columns or [],count_column)
    except (ValueError,csv.Error) as exc:
        return ToolResult(False,str(exc))
    if output_csv:
        result=await asyncio.to_thread(_csv_text,columns,rows)
        if len(result.encode())>10*1024*1024:
            return ToolResult(False,'Grouped CSV exceeds 10 MiB; split the source file')
        await context.session.write_file(output_csv,result)
    # Bound response size even when source grouping keys are long.
    page=[]; chars=0
    for row in rows[offset:offset+limit]:
        size=sum(len(str(x)) for x in row)
        if size>3000:
            return ToolResult(False,'A group key is too long for preview; reduce input field lengths')
        if chars+size>7000:
            break
        page.append(row); chars+=size
    return {'source_rows':total,'group_count':len(rows),'columns':columns,'rows':page,
            'next_offset':offset+len(page) if offset+len(page)<len(rows) else None,'output_csv':output_csv}
