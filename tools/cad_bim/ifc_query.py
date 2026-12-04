"""Bounded text inspection of ISO 10303-21 IFC entities; not a BIM geometry engine."""
import asyncio
from collections import Counter
from collections.abc import Iterator
import json
import re
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

_TOKEN = re.compile(r"'(?:''|[^'])*'|\"[^\"]*\"|/\*.*?\*/|;", re.S)
_ENTITY = re.compile(r'^\s*#(\d+)\s*=\s*([A-Z][A-Z0-9_]*)\s*\((.*)\)\s*$', re.I|re.S)
_REF = re.compile(r"'(?:''|[^'])*'|\"[^\"]*\"|#(\d+)",re.S)


def _statements(text: str) -> Iterator[str]:
    pieces=[]
    last=0
    for token in _TOKEN.finditer(text):
        pieces.append(text[last:token.start()])
        value=token.group()
        last=token.end()
        if value==';':
            yield ''.join(pieces).strip()
            pieces=[]
        elif value.startswith('/*'):
            pieces.append(' ')
        else:
            pieces.append(value)
    if (''.join(pieces)+text[last:]).strip():
        raise ValueError('Incomplete STEP statement')


def _entities(data: bytes) -> tuple[str | None, dict[int, tuple[str, str]]]:
    if len(data)>8*1024*1024:
        raise ValueError('IFC exceeds 8 MiB text inspection budget')
    try:
        text=data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text=data.decode('latin-1')
    if not text.lstrip().startswith('ISO-10303-21;'):
        raise ValueError('Expected ISO-10303-21 text IFC')
    records: dict[int, tuple[str, str]] = {}
    active=False
    complete=False
    schema=None
    for statement in _statements(text):
        if statement.upper().startswith('FILE_SCHEMA('):
            schema=statement[:300]
        if statement.upper()=='DATA':
            active=True
            continue
        if statement.upper()=='ENDSEC' and active:
            active=False
            complete=True
            continue
        if not active:
            continue
        match=_ENTITY.fullmatch(statement)
        if not match:
            raise ValueError('Unsupported or malformed STEP DATA entity (simple records only)')
        raw_number,kind,args=match.groups()
        number=int(raw_number)
        if number in records:
            raise ValueError('Duplicate STEP entity ID')
        records[number]=(kind.upper(),args.strip())
        if len(records)>80000:
            raise ValueError('IFC exceeds 80000 entity budget')
    if not complete or not records:
        raise ValueError('IFC DATA section missing or incomplete')
    return schema,records


def _query(data: bytes, entity_types: list[str], entity_ids: list[int], after_id: int, max_entities: int, max_chars: int) -> dict:
    schema, records=_entities(data)
    counts=Counter(k for k,_ in records.values())
    types={t.upper() for t in entity_types}
    ids=set(entity_ids)
    matches=[n for n,(kind,_) in records.items() if (not types or kind in types) and (not ids or n in ids)]
    pending=sorted(n for n in matches if n>after_id)
    rows=[]
    for n in pending[:max_entities]:
        kind,args=records[n]
        refs=list(dict.fromkeys(int(m.group(1)) for m in _REF.finditer(args) if m.group(1)))
        row={'id':n,'type':kind,'arguments':args[:max_chars], 'arguments_length':len(args),
             'truncated':len(args)>max_chars,'references':refs[:100],'reference_count':len(refs)}
        if len(json.dumps([*rows, row],ensure_ascii=False))>10500:
            break
        rows.append(row)
    next_id=rows[-1]['id'] if rows and len(rows)<len(pending) else None
    return {'schema_statement':schema,'entity_count':len(records),'type_count':len(counts),
            'type_counts':dict(sorted(counts.items(), key=lambda x:(-x[1],x[0]))[:60]),
            'matching_count':len(matches),'missing_ids':sorted(ids-records.keys()),'entities':rows,'next_after_id':next_id,
            'note':'Raw STEP arguments, not decoded IFC properties, geometry, placements or units; entity references exclude quoted strings.'}


@tool
async def query_ifc_entities(path: str, context: ToolContext,
                             entity_types: Annotated[list[str],Field(max_length=30)] = [],
                             entity_ids: Annotated[list[Annotated[int,Field(ge=1)]],Field(max_length=100)] = [],
                             after_id: Annotated[int,Field(ge=0)] = 0,
                             max_entities: Annotated[int,Field(ge=1,le=50)] = 15,
                             max_chars: Annotated[int,Field(ge=100,le=4000)] = 1200) -> dict | ToolResult:
    """Inspect text IFC STEP records by entity type or ID without IfcOpenShell. Handles multiline simple records and quoted semicolons. Useful for following placements, quantities, property sets and unit references; does not interpret their meaning or validate IFC schema.

    Args:
        path: IFC file inside task container, at most 8 MiB.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        entity_types: Exact IFC entity names such as IFCSPACE; empty means all types.
        entity_ids: Numeric STEP IDs without #; empty means all IDs. When both filters are set their intersection is returned.
        after_id: Return matching entities with IDs greater than this cursor.
        max_entities: Maximum entities per call.
        max_chars: Maximum raw argument characters per entity; longer records are flagged, use task-side text tools for full contents.

    Returns:
        Schema header, type counts, matching count, raw records, referenced IDs and next_after_id cursor.
    """
    try:
        return await asyncio.to_thread(_query,await context.session.read_file(path),entity_types,entity_ids,after_id,max_entities,max_chars)
    except ValueError as exc:
        return ToolResult(False,str(exc))
