"""Exact, dated equipment/catalog membership checks, not regulatory approval."""
import asyncio
from collections import Counter, defaultdict
from datetime import date, datetime
import io
import json
from typing import Annotated, TypedDict
import zipfile

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Text = Annotated[str, Field(min_length=1, max_length=120)]
Source = Annotated[str, Field(min_length=1, max_length=240)]


class CatalogBody(BaseModel):
    model_config = ConfigDict(extra='forbid')
    sheet: Text
    header_row: Annotated[int, Field(ge=1, le=10000)] = 1
    end_row: Annotated[int, Field(ge=2, le=20000)]
    model_column: Text
    manufacturer_column: Text
    firmware_column: Text | None = None
    effective_date_column: Text | None = None


class CatalogEdition(BaseModel):
    model_config = ConfigDict(extra='forbid')
    path: Source
    edition: Text
    effective_on: date
    bodies: Annotated[list[CatalogBody], Field(min_length=1, max_length=12)]
    complete: bool = False


class InstalledEquipment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: Text
    model: Text
    source: Source
    manufacturer: Text | None = None
    firmware: Text | None = None
    installed_identity_confirmed: bool = False


class CatalogRow(TypedDict):
    sheet: str
    row: int
    model_cell: str
    manufacturer: str
    firmware: str | None
    effective_on: str | None


class CatalogMatch(TypedDict):
    status: str
    firmware_status: str
    model_rows: int
    active_model_rows: int
    make_model_rows: int
    firmware_match_rows: int
    rows: list[CatalogRow]
    rows_truncated: bool
    matched_row: CatalogRow | None


def _text(v: object) -> str:
    if not isinstance(v, str) or not v.strip() or len(v.strip()) > 120 or v.startswith('='):
        raise ValueError('Catalog identity must be nonempty literal text of at most 120 characters')
    return v.strip()


def _date(v: object) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str):
        for fmt in ('%Y-%m-%d', '%m/%d/%Y'):
            try:
                return datetime.strptime(v.strip(), fmt).date()
            except ValueError:
                pass
    raise ValueError('Catalog effective date must be an Excel date, ISO date or MM/DD/YYYY')


def _read(data: bytes, edition: CatalogEdition) -> tuple[dict[str, list[CatalogRow]], int]:
    if len(data) > 8*1024*1024:
        raise ValueError('Catalog exceeds 8 MiB')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist()) > 3000 or sum(i.file_size for i in z.infolist()) > 64*1024*1024:
            raise ValueError('Catalog archive exceeds expansion budget')
    w = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
    index: defaultdict[str, list[CatalogRow]] = defaultdict(list)
    count = cells = 0
    try:
        if len({b.sheet for b in edition.bodies}) != len(edition.bodies):
            raise ValueError('Use one explicit body range per sheet')
        for b in edition.bodies:
            if b.sheet not in w.sheetnames:
                raise ValueError('Unknown catalog body sheet')
            s = w[b.sheet]
            if not s.max_column or s.max_column > 80 or not s.max_row or not b.header_row < b.end_row <= s.max_row:
                raise ValueError('Invalid catalog body range or width')
            cells += (b.end_row-b.header_row+1)*s.max_column
            if cells > 250000:
                raise ValueError('Catalog cell budget exceeded')
            it = s.iter_rows(min_row=b.header_row, max_row=b.end_row, values_only=True)
            header = next(it)
            keys = [b.model_column, b.manufacturer_column, b.firmware_column, b.effective_date_column]
            names = [k for k in keys if k is not None]
            if len(set(names)) != len(names) or any(header.count(k) != 1 for k in names):
                raise ValueError('Catalog columns must be distinct and uniquely named')
            m = header.index(b.model_column)
            maker = header.index(b.manufacturer_column)
            fw = header.index(b.firmware_column) if b.firmware_column is not None else None
            eff = header.index(b.effective_date_column) if b.effective_date_column is not None else None
            for ri, r in enumerate(it, b.header_row+1):
                if all(v is None for v in r):
                    continue
                model, manufacturer = _text(r[m]), _text(r[maker])
                firmware = _text(r[fw]) if fw is not None and r[fw] is not None else None
                effective = _date(r[eff]) if eff is not None else None
                count += 1
                if count > 5000:
                    raise ValueError('Catalog exceeds 5000 records')
                index[model].append({'sheet': b.sheet, 'row': ri, 'model_cell': f'{get_column_letter(m+1)}{ri}',
                                     'manufacturer': manufacturer, 'firmware': firmware,
                                     'effective_on': effective.isoformat() if effective else None})
        if not count:
            raise ValueError('Catalog body is empty')
        return index, count
    finally:
        w.close()


def _match(index: dict[str, list[CatalogRow]], q: InstalledEquipment, cutoff: date) -> CatalogMatch:
    # Match the exact model, then make, then firmware; no substring/alias guesses.
    candidates = index.get(q.model.strip(), [])
    active = [r for r in candidates if r['effective_on'] is None or r['effective_on'] <= cutoff.isoformat()]
    make = [r for r in active if q.manufacturer is None or r['manufacturer'] == q.manufacturer.strip()]
    exact_fw = [r for r in make if q.firmware is not None and r['firmware'] == q.firmware.strip()]
    status = ('absent' if not candidates else 'future_only' if not active else
              'manufacturer_mismatch' if not make else 'model_only' if q.manufacturer is None else
              'ambiguous' if len(make) > 1 and len(exact_fw) != 1 else 'make_model_match')
    firmware = ('not_supplied' if q.firmware is None else 'matched' if len(exact_fw) == 1 else
                'ambiguous' if len(exact_fw) > 1 else 'unverified' if not make or any(r['firmware'] is None for r in make) else 'mismatch')
    return {'status': status, 'firmware_status': firmware, 'model_rows': len(candidates),
            'active_model_rows': len(active), 'make_model_rows': len(make), 'firmware_match_rows': len(exact_fw),
            'rows': candidates[:3], 'rows_truncated': len(candidates)>3,
            'matched_row': exact_fw[0] if len(exact_fw)==1 else make[0] if len(make)==1 else None}


@tool
async def audit_catalog_membership(current: CatalogEdition,
                                   equipment: Annotated[list[InstalledEquipment], Field(min_length=1, max_length=100)],
                                   as_of: date, context: ToolContext,
                                   previous: CatalogEdition | None = None,
                                   current_edition_confirmed: bool = False,
                                   offset: Annotated[int, Field(ge=0, le=100)] = 0,
                                   limit: Annotated[int, Field(ge=1, le=25)] = 10) -> dict | ToolResult:
    """Audit exact installed equipment identities against explicitly selected formal catalog body rows, with optional historical comparison. Do not search front matter, annotations or superseded references as current listings. No fuzzy matching, inferred firmware compatibility, waiver disposition or operating permission. This tool cannot establish which sites are in scope or whether the installed inventory and catalog edition are authoritative.

    Args:
        current: Caller-selected current XLSX edition, effective date and explicit body sheet/header/end rows and identity columns. Complete confirms all relevant body tables are included. Select formal listing rows only, not notes or cover sheets. Effective date columns, if provided, accept Excel dates, YYYY-MM-DD or MM/DD/YYYY; otherwise membership dates are based on edition date only. Firmware column is optional and must be an exact family label if provided.
        equipment: Up to 100 distinct caller-transcribed equipment identities (unique id, model, source, optional manufacturer and firmware). Confirm actual installed identity only after checking field evidence, not application or cover sheet alone. Use the full exact manufacturer/model text; matching is case-sensitive after trimming outer whitespace.
        as_of: Review date for edition and row-effective-date comparisons, YYYY-MM-DD.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        previous: Optional older edition with explicit body ranges; only historical evidence, never current eligibility. Prior row dates are checked against the review date to allow documented addenda after original publication.
        current_edition_confirmed: Caller confirms selected edition is in force on as_of and no successor supersedes it. Defaults false; tool does not establish this independently.
        offset: Zero-based equipment detail offset for identical inputs.
        limit: Maximum detail records, additionally limited by output character budget.

    Returns:
        Current and historical exact-model/make/firmware comparisons with source row addresses; evidence-gated model carriage status and paginated details. Model carriage is distinct from complete equipment/firmware eligibility, test results, waiver or PTO. Missing, conflicting, future-only and incomplete evidence are not silently resolved.
    """
    if current.effective_on > as_of or (previous and (previous.effective_on >= current.effective_on or previous.edition == current.edition)):
        return ToolResult(False, 'Invalid current or previous edition chronology')
    if len({q.id for q in equipment}) != len(equipment) or offset > len(equipment):
        return ToolResult(False, 'Duplicate equipment id or invalid offset')
    try:
        cur, n = await asyncio.to_thread(_read, await context.session.read_file(current.path), current)
        old, old_n = await asyncio.to_thread(_read, await context.session.read_file(previous.path), previous) if previous else ({}, 0)
        rows = []
        for q in equipment:
            _text(q.model)
            if q.manufacturer is not None: _text(q.manufacturer)
            if q.firmware is not None: _text(q.firmware)
            c = _match(cur, q, as_of)
            p = _match(old, q, as_of) if previous else None
            if not current_edition_confirmed or not q.installed_identity_confirmed:
                carriage = 'unconfirmed'
            elif c['status'] == 'make_model_match':
                carriage = 'carried_model'
            elif c['status'] in ('absent', 'future_only') and current.complete:
                carriage = 'not_carried_model'
            else:
                carriage = 'unconfirmed'
            rows.append({'id':q.id,'source':q.source,'model':q.model,'manufacturer':q.manufacturer,
                         'installed_identity_confirmed':q.installed_identity_confirmed,'carriage':carriage,
                         'current':c,'previous':p})
        detail = []
        for r in rows[offset:offset+limit]:
            if len(json.dumps([*detail, r], ensure_ascii=False)) > 13500:
                break
            detail.append(r)
        end = offset+len(detail)
        return {'as_of':as_of.isoformat(),'current_edition':current.edition,'current_path':current.path,
                'current_edition_confirmed':current_edition_confirmed,'current_body_complete':current.complete,
                'current_rows_scanned':n,'previous_edition':previous.edition if previous else None,
                'previous_path':previous.path if previous else None,'previous_rows_scanned':old_n,
                'counts':dict(Counter(r['carriage'] for r in rows)),'records':detail,
                'next_offset':end if end<len(rows) else None,
                'note':'Model carriage only. Firmware, protective-device inventory, signed disposition and all other release prerequisites require independent evidence.'}
    except (ValueError, zipfile.BadZipFile) as exc:
        return ToolResult(False, str(exc))
