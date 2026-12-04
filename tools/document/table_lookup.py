"""Conservative multidimensional lookup of discrete manufacturer tables."""
import asyncio
import io
import json
import math
import zipfile
from typing import Annotated
from openpyxl import load_workbook
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Name=Annotated[str,Field(min_length=1,max_length=100)]
Number=Annotated[float,Field(allow_inf_nan=False)]
class Lookup(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id: Name
    exact: Annotated[dict[Name,str|int|float],Field(max_length=10)] = Field(default_factory=dict)
    next_higher: Annotated[dict[Name,Number],Field(max_length=10)] = Field(default_factory=dict)
    next_lower: Annotated[dict[Name,Number],Field(max_length=10)] = Field(default_factory=dict)


def _lookup(data,sheet,header_row,end_row,queries,values):
    if len(data)>8*1024*1024: raise ValueError('Workbook exceeds 8 MiB')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist())>64*1024*1024: raise ValueError('Workbook XML exceeds budget')
    w=load_workbook(io.BytesIO(data),read_only=True,data_only=True)
    try:
        if sheet not in w.sheetnames: raise ValueError('Unknown sheet')
        ws=w[sheet]
        if ws.max_column is None or ws.max_column>80: raise ValueError('Table must have known width at most 80 columns')
        end=end_row if end_row is not None else ws.max_row
        if end is None or not header_row<end<=header_row+10000: raise ValueError('Supply bounded table row range (up to 10000 records)')
        itr=ws.iter_rows(min_row=header_row,max_row=end,values_only=True)
        header=list(next(itr)); index={}
        for i,c in enumerate(header):
            if c is None: continue
            if not isinstance(c,str) or c in index: raise ValueError('Non-text or duplicate table header')
            index[c]=i
        def val(row,key): return row[index[key]]
        data_rows=[(i,row) for i,row in enumerate(itr,header_row+1) if any(v is not None for v in row)]
        result=[]
        for q in queries:
            keys=list(q.exact)+list(q.next_higher)+list(q.next_lower)
            if len(set(keys))!=len(keys) or any(k not in index for k in keys+values): raise ValueError('Unknown or repeated lookup column')
            if not keys: raise ValueError('Query must specify at least one selector')
            pool=[(i,r) for i,r in data_rows if all(val(r,k)==v for k,v in q.exact.items())]
            chosen=dict(q.exact); status=None
            # Select each axis independently within the exact category. A sparse missing combination is not silently substituted.
            for mode,axes in [('higher',q.next_higher),('lower',q.next_lower)]:
                for k,v in axes.items():
                    numeric={val(r,k) for _,r in pool if isinstance(val(r,k),(int,float)) and not isinstance(val(r,k),bool) and math.isfinite(val(r,k))}
                    valid=[a for a in numeric if a>=v] if mode=='higher' else [a for a in numeric if a<=v]
                    if not valid: status='out_of_range';break
                    chosen[k]=min(valid) if mode=='higher' else max(valid)
                if status: break
            matches = []
            if status is None:
                matches=[(i,r) for i,r in pool if all(val(r,k)==v for k,v in chosen.items())]
                status='not_found' if not matches else 'ambiguous' if len(matches)>1 else 'found'
            rec={'id':q.id,'status':status,'selected':chosen}
            if status=='found':
                i,r=matches[0]; vals={k:val(r,k) for k in values}
                if any(v is None for v in vals.values()): rec['status']='missing_value'
                else: rec.update(row=i,values=vals)
            result.append(rec)
        out={'sheet':sheet,'results':result,'records_scanned':len(data_rows)}
        if len(json.dumps(out,default=str,ensure_ascii=False))>17000: raise ValueError('Result exceeds budget; reduce queries or returned columns')
        return out
    finally: w.close()

@tool
async def lookup_discrete_xlsx(path: str, sheet: Name, header_row: Annotated[int,Field(ge=1,le=10000)],
                               queries: Annotated[list[Lookup],Field(min_length=1,max_length=40)],
                               value_columns: Annotated[list[Name],Field(min_length=1,max_length=12)],
                               context: ToolContext, end_row: Annotated[int,Field(ge=2,le=20000)]|None=None) -> dict|ToolResult:
    """Read a bounded worksheet table and select exact categorical matches plus independent next-higher or next-lower numeric axes. Suitable for manufacturer tables forbidding interpolation. No extrapolation above the maximum for next-higher or below minimum for next-lower; missing combinations and duplicate matching records are reported rather than guessed.

    Args:
        path: Task-container XLSX path; formulas are read from cached values only.
        sheet: Exact sheet name.
        header_row: One-based row containing unique column labels.
        queries: Up to 40 queries, each with an ID, exact selectors and numeric axes with the required rounding direction. Use explicit manufacturer selection policy; text categories match exactly, including case.
        value_columns: Columns to return from the matched record.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        end_row: Inclusive last data row; defaults to worksheet-reported last row. Exclude footer notes.

    Returns:
        Per-query selected axes, source row and values or missing, ambiguous or out-of-range status. No implicit correction multipliers, interpolation or engineering decisions.
    """
    if len({q.id for q in queries})!=len(queries): return ToolResult(False,'Duplicate query IDs')
    try: return await asyncio.to_thread(_lookup,await context.session.read_file(path),sheet,header_row,end_row,queries,value_columns)
    except (ValueError,zipfile.BadZipFile) as exc: return ToolResult(False,str(exc))
