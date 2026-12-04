"""Check tabular deliverables against an explicit caller-supplied contract."""
import asyncio
import csv
import io
import math
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


@tool
async def validate_csv(path: str, required_columns: Annotated[list[str], Field(min_length=1,max_length=100)],
                       context: ToolContext, numeric_columns: list[str] | None = None,
                       nullable_numeric_columns: list[str] | None = None,
                       unique_key_columns: list[str] | None = None,
                       null_tokens: list[str] | None = None,
                       max_examples: Annotated[int, Field(ge=1,le=40)] = 20) -> dict | ToolResult:
    """Validate a UTF-8 comma-separated deliverable: exact headers (case-insensitive), row width, finite numeric fields, and optional composite-key uniqueness. Reports errors without altering the file.

    Args:
        path: CSV file path in the task container.
        required_columns: Required header names, compared case-insensitively after stripping whitespace.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        numeric_columns: Columns that must contain finite numbers; blank values are errors unless nullable.
        nullable_numeric_columns: Subset of numeric columns in which null tokens are allowed.
        unique_key_columns: Optional composite key; duplicate keys and empty key components are errors.
        null_tokens: Allowed null markers only in nullable numeric columns; defaults to empty string, N/A, NONE and -- (case insensitive).
        max_examples: Maximum validation issue examples to return; all rows are still checked.

    Returns:
        Validity, row count, missing columns, total issue count and bounded examples. Does not check engineering correctness.
    """
    data = await context.session.read_file(path)
    return await asyncio.to_thread(_validate,data,required_columns,numeric_columns or [],nullable_numeric_columns or [],unique_key_columns or [],null_tokens,max_examples)


def _validate(data, required, numeric, nullable, keys, null_tokens, max_examples):
    norm = lambda s:s.strip().casefold()
    required,numeric,nullable,keys = map(lambda x:[norm(s) for s in x], (required,numeric,nullable,keys))
    if not set(nullable)<=set(numeric):
        return ToolResult(False,"nullable_numeric_columns must be a subset of numeric_columns")
    nulls = {norm(s) for s in (null_tokens if null_tokens is not None else ['', 'N/A','NONE','--'])}
    # Nonfinite and common unfinished-answer markers must never count as numeric nulls.
    forbidden = {'nan','inf','-inf','+inf','infinity','-infinity','+infinity','tbd','tba','to be determined','to be advised','xxx','<fill in>'}
    if nulls & forbidden:
        return ToolResult(False,"null_tokens cannot include nonfinite values or unfinished-answer markers")
    reader = csv.reader(io.StringIO(data.decode('utf-8-sig'),newline=''),strict=True)
    issues = []
    count = 0
    def issue(kind,row,column=None,value=None):
        nonlocal count
        count += 1
        if len(issues)<max_examples:
            issues.append({'kind':kind,'line':row,'column':column,'value':str(value)[:120] if value is not None else None})
    try:
        header = next(reader,[])
        normalized = [norm(s) for s in header]
        if not header or '' in normalized or len(set(normalized)) != len(normalized):
            issue('empty_or_duplicate_header',1)
        missing = sorted(set(required+numeric+keys)-set(normalized))
        for col in missing:
            issue('missing_column',1,col)
        lookup = {v:i for i,v in enumerate(normalized)}
        seen = set()
        row_count = 0
        for row in reader:
            row_count += 1
            line = reader.line_num
            if len(row)!=len(header):
                issue('row_width',line,value=len(row)); continue
            for col in numeric:
                if col not in lookup: continue
                value=row[lookup[col]].strip()
                if col in nullable and norm(value) in nulls: continue
                try:
                    valid=math.isfinite(float(value))
                except ValueError:
                    valid=False
                if not valid: issue('not_finite_number',line,col,value)
            if keys and all(k in lookup for k in keys):
                key=tuple(row[lookup[k]].strip() for k in keys)
                if not all(key): issue('empty_key',line,value=key)
                if key in seen: issue('duplicate_key',line,value=key)
                seen.add(key)
        return {'valid':count==0,'row_count':row_count,'missing_columns':missing,'issue_count':count,'examples':issues}
    except csv.Error:
        return ToolResult(False,f"Invalid CSV syntax near physical line {reader.line_num}")
