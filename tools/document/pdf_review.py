"""Bounded PDF review annotation and text-fragment extraction (no OCR)."""
import asyncio
import io
import json
import math
from typing import Annotated, NotRequired, TypedDict

from pydantic import Field
from pypdf import PageObject, PdfReader
from tool_system.decorator import tool
from tool_system.types import ToolContext


class _PageInfo(TypedDict):
    page: int
    page_count: int
    media_box: list[float]
    crop_box: list[float]
    rotation: int
    user_unit: float
    coordinate_system: str
    note: NotRequired[str]


def _reader(data: bytes, page_number: int) -> tuple[PageObject, int]:
    if len(data) > 8 * 1024 * 1024:
        raise ValueError('PDF exceeds 8 MiB input limit')
    reader = PdfReader(io.BytesIO(data))
    if page_number > len(reader.pages):
        raise ValueError('Page out of range')
    return reader.pages[page_number - 1], len(reader.pages)


def _page_info(page: PageObject, count: int, number: int) -> _PageInfo:
    return {'page': number, 'page_count': count, 'media_box': list(map(float, page.mediabox)),
            'crop_box': list(map(float, page.cropbox)), 'rotation': page.rotation,
            'user_unit': float(page.user_unit),
            'coordinate_system': 'unrotated PDF user space, x right and y up; one unit = user_unit / 72 inches'}


def _page_records(records, offset, limit, info):
    if offset > len(records):
        raise ValueError('Offset exceeds record count')
    out = []
    for r in records[offset:offset + limit]:
        if len(json.dumps([*out, r], ensure_ascii=False)) > 13000:
            if not out:
                raise ValueError('Single record exceeds output limit')
            break
        out.append(r)
    end = offset + len(out)
    return dict(info, records=out, total_records=len(records), next_offset=end if end < len(records) else None)


def _string(d, key, maximum=1000):
    value = d.get(key)
    if value is None:
        return None
    value = str(value)
    return value[:maximum]


def _numbers(obj, limit):
    if obj is None or not isinstance(obj, (list, tuple)) or len(obj) > limit:
        return None
    try:
        values = [float(v) for v in obj]
        return values if all(math.isfinite(v) for v in values) else None
    except (TypeError, ValueError):
        return None


def _annotations(data, page_number, include_popups, offset, limit):
    page, count = _reader(data, page_number)
    info = _page_info(page, count, page_number)
    refs = page.get('/Annots', [])
    if hasattr(refs, 'get_object'):
        refs = refs.get_object()
    if len(refs) > 2000:
        raise ValueError('Annotation count exceeds 2000')
    records = []
    for index, ref in enumerate(refs):
        d = ref.get_object()
        subtype = _string(d, '/Subtype', 80)
        if subtype == '/Popup' and not include_popups:
            continue
        rect = _numbers(d.get('/Rect'), 4)
        area = None
        if rect is not None and len(rect) == 4:
            area = abs((rect[2]-rect[0])*(rect[3]-rect[1]))*(info['user_unit']/72)**2
        oc = d.get('/OC')
        if oc is not None:
            oc = oc.get_object()
        layer = _string(oc, '/Name', 200) if hasattr(oc, 'get') else None
        contents = d.get('/Contents')
        records.append({'annotation_index': index, 'object_id': getattr(ref, 'idnum', None),
                        'subtype': subtype, 'id': _string(d, '/NM', 200),
                        'author': _string(d, '/T', 200), 'subject': _string(d, '/Subj', 200),
                        'contents': _string(d, '/Contents'), 'contents_truncated': contents is not None and len(str(contents)) > 1000,
                        'created': _string(d, '/CreationDate', 100), 'modified': _string(d, '/M', 100),
                        'color': _numbers(d.get('/C'), 4), 'rect': rect,
                        'rect_area_square_inches': area, 'vertices': _numbers(d.get('/Vertices'), 200),
                        'quad_points': _numbers(d.get('/QuadPoints'), 200), 'layer_name': layer,
                        'flags': int(d.get('/F', 0)), 'has_appearance': '/AP' in d})
    info['note'] = 'Rectangle area is the bounding extent, not exact polygon/ink area or a determination of incorporated work. Popup annotations excluded by default.'
    return _page_records(records, offset, limit, info)


@tool
async def read_pdf_annotations(path: str, context: ToolContext,
                               page_number: Annotated[int, Field(ge=1)] = 1,
                               include_popups: bool = False,
                               offset: Annotated[int, Field(ge=0)] = 0,
                               limit: Annotated[int, Field(ge=1, le=40)] = 15) -> dict:
    """Read actual PDF annotation objects, including review author, date, color, layer, geometry and ID. Does not infer approval or modify the drawing.

    Args:
        path: Task-container PDF path, at most 8 MiB.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        page_number: One-based page to inspect.
        include_popups: Include auxiliary Popup objects; normally false to avoid double-counting review markups.
        offset: Record offset within the selected page and popup filter.
        limit: Maximum number of records; output size may reduce this.

    Returns:
        Page geometry, raw annotation metadata, rectangular extent in square inches and continuation offset.
    """
    return await asyncio.to_thread(_annotations, await context.session.read_file(path), page_number, include_popups, offset, limit)


def _text_positions(data, page_number, query, region, offset, limit):
    page, count = _reader(data, page_number)
    info = _page_info(page, count, page_number)
    if region is not None and (region[0] > region[2] or region[1] > region[3]):
        raise ValueError('Region bounds reversed')
    records = []
    visited = 0
    def visitor(text, cm, tm, font_dict, font_size):
        nonlocal visited
        if not text.strip():
            return
        visited += 1
        if visited > 20000:
            raise ValueError('Text fragment budget exceeded')
        x, y = tm[4]*cm[0]+tm[5]*cm[2]+cm[4], tm[4]*cm[1]+tm[5]*cm[3]+cm[5]
        if not all(math.isfinite(v) for v in (x,y,font_size)):
            return
        if query and query.casefold() not in text.casefold():
            return
        if region is not None and not (region[0] <= x <= region[2] and region[1] <= y <= region[3]):
            return
        records.append({'text':text.strip()[:600], 'text_truncated':len(text.strip())>600,
                        'origin':[round(x,4),round(y,4)], 'font_size_user_units':float(font_size),
                        'fragment_index':visited-1})
    page.extract_text(visitor_text=visitor)
    info['note'] = 'Approximate text-fragment origins from PDF text matrices, not glyph bounding boxes. Complex forms, rotations and multiline text may have inaccurate positions. No OCR or automatic callout interpretation.'
    return _page_records(records, offset, limit, info)


@tool
async def read_pdf_text_positions(path: str, context: ToolContext,
                                  page_number: Annotated[int, Field(ge=1)] = 1,
                                  query: Annotated[str, Field(max_length=200)] = '',
                                  region: Annotated[list[Annotated[float, Field(allow_inf_nan=False)]], Field(min_length=4,max_length=4)] | None = None,
                                  offset: Annotated[int, Field(ge=0)] = 0,
                                  limit: Annotated[int, Field(ge=1,le=100)] = 40) -> dict:
    """Locate searchable text fragments in a drawing or PDF page to assist manual callout, title-block and reference interpretation.

    Args:
        path: Task-container PDF path, at most 8 MiB.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        page_number: One-based page to inspect.
        query: Optional case-insensitive literal substring filter on extracted fragments.
        region: Optional [xmin, ymin, xmax, ymax] filter on fragment origins in unrotated PDF user units.
        offset: Record offset within unchanged filters.
        limit: Maximum fragments returned; output size may reduce this.

    Returns:
        Page dimensions, text fragments with approximate origins, total matching fragments and continuation offset.
    """
    return await asyncio.to_thread(_text_positions, await context.session.read_file(path), page_number, query, region, offset, limit)
