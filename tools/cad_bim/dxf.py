"""Read DXF drawings without assuming drawing units or topology."""
import asyncio
from collections import Counter
import tempfile
from pathlib import Path
import json
from typing import Annotated

from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError
from ezdxf.entities.text import Text
from ezdxf.entities.mtext import MText
from pydantic import Field

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


def _load(data):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "drawing.dxf"
        path.write_bytes(data)
        return readfile(path)


def _inspect(data):
    doc = _load(data)
    return {"dxf_version": doc.dxfversion, "insunits_code": doc.units,
            "layouts": [{"name": x.name, "entity_count": len(x),
                         "types": dict(Counter(e.dxftype() for e in x))} for x in list(doc.layouts)[:30]],
            "layout_count": len(doc.layouts),
            "layers": [x.dxf.name for x in list(doc.layers)[:100]], "layer_count": len(doc.layers),
            "blocks": [{"name": b.name, "entity_count": len(b)} for b in list(doc.blocks)[:50]],
            "block_count": len(doc.blocks),
            "note": "Units are header metadata, not verified physical scale. Counts are direct entities; block contents are not expanded."}


@tool
async def inspect_dxf(path: str, context: ToolContext) -> dict:
    """Inspect a DXF drawing's layers, layouts, block definitions, entity counts and declared units before querying geometry.

    Args:
        path: DXF file path in the task container; TaskBridge single-read limit applies.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        DXF version, unit code, capped layer/layout/block inventories and entity counts.
    """
    return await asyncio.to_thread(_inspect, await context.session.read_file(path))


def _vec(value):
    return [float(x) for x in value]


def _entity(e, max_vertices):
    kind = e.dxftype()
    d = e.dxf
    result = {"handle": d.handle, "type": kind, "layer": d.layer}
    if kind in ("TEXT", "MTEXT", "ATTRIB", "ATTDEF"):
        text = e.plain_text() if hasattr(e, "plain_text") else d.text
        result.update(text=text[:1000], text_truncated=len(text)>1000, insert=_vec(d.insert), rotation=d.get("rotation", 0))
    elif kind == "LINE":
        result.update(start=_vec(d.start), end=_vec(d.end))
    elif kind in ("CIRCLE", "ARC"):
        result.update(center=_vec(d.center), radius=d.radius, extrusion=_vec(d.extrusion))
        if kind == "ARC":
            result.update(start_angle=d.start_angle, end_angle=d.end_angle)
    elif kind == "LWPOLYLINE":
        points = list(e.get_points("xyb"))
        result.update(vertices=[_vec(v) for v in points[:max_vertices]], vertex_count=len(points),
                      vertices_truncated=len(points)>max_vertices, closed=e.closed,
                      elevation=d.elevation, extrusion=_vec(d.extrusion), vertex_format="x,y,bulge (OCS)")
    elif kind == "POLYLINE":
        vertices = e.vertices
        result.update(vertices=[_vec(v.dxf.location) for v in vertices[:max_vertices]], vertex_count=len(vertices),
                      vertices_truncated=len(vertices)>max_vertices, closed=e.is_closed,
                      mode=e.get_mode(), vertex_format="native DXF coordinates; bulges not exported")
    elif kind == "INSERT":
        result.update(block=d.name, insert=_vec(d.insert), rotation=d.rotation,
                      scale=[d.xscale,d.yscale,d.zscale], extrusion=_vec(d.extrusion),
                      attributes=[{"tag": a.dxf.tag, "text": a.dxf.text[:500]} for a in e.attribs[:20]],
                      attribute_count=len(e.attribs), row_count=d.row_count, column_count=d.column_count)
    elif kind == "POINT":
        result.update(location=_vec(d.location))
    else:
        result["note"] = "Geometry not exported for this entity type."
    return result


def _query(data, space, layers, entity_types, text_contains, offset, limit, max_vertices):
    doc = _load(data)
    try:
        entities = doc.blocks.get(space[6:]) if space.startswith('block:') else doc.layouts.get(space)
    except (KeyError, ValueError, DXFError):
        return ToolResult(False, f"Unknown layout or block: {space}")
    if entities is None:
        return ToolResult(False, f"Unknown layout or block: {space}")
    layer_set = {s.casefold() for s in layers or []}
    type_set = {s.upper() for s in entity_types or []}
    rows = []
    matched = 0
    next_offset = None
    for e in entities:
        if layer_set and e.dxf.layer.casefold() not in layer_set:
            continue
        if type_set and e.dxftype() not in type_set:
            continue
        if text_contains is not None:
            if e.dxftype() not in ('TEXT','MTEXT','ATTRIB','ATTDEF'):
                continue
            if isinstance(e, MText):
                plain = e.plain_text(split=False)
                text = "\n".join(plain) if isinstance(plain, list) else plain
            elif isinstance(e, Text):
                text = e.plain_text()
            else:
                text = str(e.dxf.text)
            if text_contains.casefold() not in text.casefold():
                continue
        if matched >= offset:
            if next_offset is None:
                item = _entity(e, max_vertices)
                if len(rows) >= limit or len(json.dumps([*rows, item], ensure_ascii=False)) > 12000:
                    next_offset = matched
                else:
                    rows.append(item)
        matched += 1
    if offset > matched:
        return ToolResult(False, f"offset exceeds matched entity count ({matched})")
    if next_offset == offset and not rows:
        return ToolResult(False, "Entity exceeds result budget; reduce max_vertices")
    return {"space":space,"matched_count":matched,"entities":rows,"next_offset":next_offset,
            "note":"Direct DXF entities in native coordinates; no block expansion, connectivity, unit conversion or inferred real pipe lengths."}


@tool
async def query_dxf_entities(path: str, context: ToolContext,
                             space: str = "Model", layers: list[str] | None = None,
                             entity_types: list[str] | None = None, text_contains: str | None = None,
                             offset: Annotated[int, Field(ge=0)] = 0,
                             limit: Annotated[int, Field(ge=1,le=100)] = 30,
                             max_vertices: Annotated[int, Field(ge=2,le=200)] = 40) -> dict | ToolResult:
    """Read DXF text labels and basic geometry by layer/type/layout, retaining handles and coordinates for drawing interpretation.

    Args:
        path: DXF file path in the task container.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        space: Layout name (Model by default), or block:NAME to inspect a block definition.
        layers: Optional exact layer names, case insensitive.
        entity_types: Optional DXF entity types, for example TEXT, MTEXT, LINE, LWPOLYLINE, INSERT, CIRCLE.
        text_contains: Optional case-insensitive substring filter for text entities only.
        offset: Zero-based index among matched entities; use next_offset for continuation.
        limit: Maximum entities per call; fewer may fit result budget.
        max_vertices: Maximum vertices returned per polyline; truncation is explicitly flagged.

    Returns:
        Matched entity count, text/geometry records, continuation offset and coordinate limitations.
    """
    return await asyncio.to_thread(_query, await context.session.read_file(path), space, layers,
                                   entity_types, text_contains, offset, limit, max_vertices)
