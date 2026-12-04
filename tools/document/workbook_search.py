"""Bounded literal cell search, retaining source worksheet and address."""
import asyncio
import io
import json
import zipfile
from typing import Annotated, Literal

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Term = Annotated[str, Field(min_length=1, max_length=160)]


def _search(data, terms, sheets, mode, match, case_sensitive, offset, limit):
    if len(data) > 8*1024*1024:
        raise ValueError('Workbook exceeds 8 MiB')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist()) > 3000 or sum(i.file_size for i in z.infolist()) > 64*1024*1024:
            raise ValueError('Workbook archive exceeds expansion budget')
    w = load_workbook(io.BytesIO(data), read_only=True, data_only=mode == 'cached', keep_links=False)
    try:
        names = w.sheetnames if sheets is None else sheets
        if len(names) > 100 or len(set(names)) != len(names) or any(n not in w.sheetnames for n in names):
            raise ValueError('Unknown, duplicate or excessive worksheet selection')
        dims = [(w[n].max_row, w[n].max_column) for n in names]
        if any(r is None or c is None for r,c in dims):
            raise ValueError('Worksheet dimensions unavailable; use read_excel_range')
        if sum(r*c for r,c in dims) > 250000:
            raise ValueError('Cell scan budget exceeded; select fewer worksheets')
        norm = (lambda s: s) if case_sensitive else (lambda s: s.casefold())
        needles = [norm(t) for t in terms]
        if len(set(needles)) != len(needles):
            raise ValueError('Duplicate search terms')
        counts = dict.fromkeys(terms,0)
        rows = []
        total = scanned = 0
        for name, (nr,nc) in zip(names,dims, strict=True):
            for ri,row in enumerate(w[name].iter_rows(min_row=1,max_row=nr,min_col=1,max_col=nc,values_only=True),1):
                scanned += len(row)
                for ci,v in enumerate(row,1):
                    if v is None:
                        continue
                    text = str(v)
                    s = norm(text)
                    hits = [t for t,k in zip(terms,needles, strict=True) if (s == k if match == 'exact' else k in s)]
                    if not hits:
                        continue
                    for t in hits:
                        counts[t] += 1
                    total += 1
                    if total <= offset or len(rows) >= limit:
                        continue
                    # A clipped cell can always be reread by its exact address.
                    rec = {'sheet':name,'cell':f'{get_column_letter(ci)}{ri}','value':text[:600],
                           'truncated':len(text)>600,'terms':hits}
                    if len(json.dumps([*rows, rec],ensure_ascii=False)) <= 11000:
                        rows.append(rec)
                    else:
                        # Prevent gaps in pagination when a row cannot fit.
                        limit = len(rows)
        if offset > total:
            raise ValueError('Offset exceeds matching cell count')
        return {'mode':mode,'matching_cells':total,'term_counts':counts,'cells_scanned':scanned,
                'sheets_scanned':names,'matches':rows,'next_offset':offset+len(rows) if offset+len(rows)<total else None,
                'note':'Literal cell search only. Cached formula values may be missing or stale; no formula evaluation or semantic equivalence.'}
    finally:
        w.close()


@tool
async def search_xlsx_cells(path: str, terms: Annotated[list[Term],Field(min_length=1,max_length=12)],
                            context: ToolContext,
                            sheets: Annotated[list[Term],Field(min_length=1,max_length=100)]|None=None,
                            mode: Literal['cached','formula']='cached',
                            match: Literal['contains','exact']='contains', case_sensitive: bool=False,
                            offset: Annotated[int,Field(ge=0,le=250000)]=0,
                            limit: Annotated[int,Field(ge=1,le=40)]=20) -> dict|ToolResult:
    """Locate literal equipment IDs, model numbers, project names or other evidence across workbook cells, including hidden worksheets if selected. Search never treats a substring as a verified equipment match; use exact mode for exact text. Source workbook is not modified.

    Args:
        path: Task-container XLSX or XLSM path, at most 8 MiB compressed and 64 MiB expanded.
        terms: One to twelve literal text terms; any matching term selects a cell.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        sheets: Exact worksheet names to search, or all worksheets if omitted. Selected reported rectangular dimensions must total at most 250000 cells.
        mode: Search cached cell values or stored formulas. No recalculation.
        match: Contains for substring search, exact for whole-cell text equality (no whitespace trimming).
        case_sensitive: Whether to compare case exactly; otherwise Unicode casefolding.
        offset: Zero-based matching cell offset for identical input, not worksheet row number.
        limit: Maximum detailed cells per page; character budget may return fewer.

    Returns:
        Full match counts by term, scanned worksheets and cell count, paginated source sheet and cell addresses with text previews, and next matching offset. One cell is counted once even if several terms match.
    """
    try:
        return await asyncio.to_thread(_search,await context.session.read_file(path),terms,sheets,mode,match,case_sensitive,offset,limit)
    except (ValueError,zipfile.BadZipFile) as exc:
        return ToolResult(False,str(exc))
