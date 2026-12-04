"""Read direct IFC property sets without a geometry engine or implicit unit conversion."""
import asyncio
import json
import math
import re
from typing import Annotated, TypedDict
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.cad_bim.ifc_query import _entities

_TOKEN=re.compile(r"'(?:''|[^'])*'|[(),]",re.S)


def _args(s: str) -> list[str]:
    out=[];depth=0;start=0
    for m in _TOKEN.finditer(s):
        t=m.group()
        if t=='(':depth+=1
        elif t==')':depth-=1
        elif t==',' and depth==0:out.append(s[start:m.start()].strip());start=m.end()
        if depth<0:raise ValueError('Malformed IFC argument list')
    if depth:raise ValueError('Malformed IFC argument list')
    out.append(s[start:].strip());return out


def _string(s: str) -> str | None:
    if re.fullmatch(r"'(?:''|[^'])*'",s,re.S):return s[1:-1].replace("''","'")
    return None


def _id(s: str) -> int:
    if not re.fullmatch(r'#\d+',s):raise ValueError('Expected direct STEP entity reference')
    return int(s[1:])


def _ids(s: str) -> list[int]:
    if not s.startswith('(') or not s.endswith(')'):raise ValueError('Expected aggregate of STEP references')
    return [_id(v) for v in _args(s[1:-1])] if s[1:-1].strip() else []


class IFCScalar(TypedDict):
    ifc_type: str | None
    value: str | bool | float | None
    raw: str


def _scalar(s: str) -> IFCScalar:
    m=re.fullmatch(r'([A-Z0-9_]+)\((.*)\)',s,re.S|re.I)
    if not m:return {"ifc_type": None, "value": None, "raw": s}
    kind,arg=m.groups();v: str | bool | float | None = _string(arg)
    if v is None:
        if arg in ('.T.','.F.'):v=arg=='.T.'
        elif re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?',arg):
            v=float(arg)
            if not math.isfinite(v):raise ValueError('Nonfinite IFC property')
    return {"ifc_type": kind.upper(), "value": v, "raw": s}


def _properties(raw: bytes, names: list[str], entity_types: list[str]) -> dict:
    schema,records=_entities(raw);rows=[];used=0;voids={};types=set(t.upper() for t in entity_types);sets=set(names)
    for _record_id,(kind,a) in records.items():
        if kind=='IFCRELVOIDSELEMENT':
            v=_args(a)
            if len(v)!=6:raise ValueError('Unexpected IFCRELVOIDSELEMENT arity')
            parent,opening=_id(v[4]),_id(v[5]);voids.setdefault(opening,[]).append(parent)
    for id,(kind,a) in records.items():
        if kind!='IFCRELDEFINESBYPROPERTIES':continue
        v=_args(a)
        if len(v)!=6:raise ValueError('Unexpected IFCRELDEFINESBYPROPERTIES arity')
        # This interface handles directly referenced IFC property sets, not IFC4 property-set-select aggregates.
        if not re.fullmatch(r'#\d+',v[5]):continue
        pid=_id(v[5]);pk,pa=records[pid]
        if pk!='IFCPROPERTYSET':continue
        p=_args(pa);name=_string(p[2])
        if sets and name not in sets:continue
        props=[]
        for prop_id in _ids(p[4]):
            k,s=records[prop_id];args=_args(s);value: dict[str, str | int | float | bool | None] = dict(property_id=prop_id,name=_string(args[0]),entity_type=k)
            if k=='IFCPROPERTYSINGLEVALUE' and len(args)==4:
                scalar = _scalar(args[2])
                value.update(ifc_type=scalar['ifc_type'],value=scalar['value'],raw=scalar['raw'])
                value['unit_reference_raw']=args[3]
            else:value.update(value=None,raw=s)
            props.append(value)
        for object_id in _ids(v[4]):
            k,s=records[object_id]
            if types and k not in types:continue
            args=_args(s);row=dict(object_id=object_id,object_type=k,object_name=_string(args[2]) if len(args)>2 else None,property_set_id=pid,property_set=name,relationship_id=id,voids_element_ids=voids.get(object_id,[]),properties=props)
            used+=len(json.dumps(row,allow_nan=False,separators=(',',':')))+1
            if used>7_990_000:raise ValueError('Result exceeds 8 MB')
            rows.append(row)
            if len(rows)>5000:raise ValueError('Result row budget exceeds 5000')
    return dict(schema_statement=schema,entity_count=len(records),rows=rows,notes=['Direct instance property sets only. Complex/list/reference properties retained raw; no inherited type properties, geometry, STEP extended-string decoding or unit conversion. Unit references retained as raw STEP.'])

@tool
async def read_ifc_property_sets(path: str, output_path: str, context: ToolContext,
                                 property_set_names: Annotated[list[str],Field(max_length=30)] = [],
                                 entity_types: Annotated[list[str],Field(max_length=30)] = []) -> dict | ToolResult:
    """Collect direct instance IFC property sets and scalar properties with source STEP IDs. Also identifies direct opening-to-parent void relations. Does not evaluate geometry or infer units; unsupported property types are preserved as raw text.

    Args:
        path: Task text IFC, <=8 MiB, <=80000 entities (simple STEP records).
        output_path: Task JSON output file with object names/IDs, property-set names/IDs, properties and opening parent IDs.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        property_set_names: Exact property set names; empty means all direct property sets.
        entity_types: Exact IFC entity types (case insensitive); empty means all.

    Returns:
        Output path, input entity count and number of object/property-set rows. Maximum 5000 rows and 8 MB output.
    """
    try:
        raw=await context.session.read_file(path);r=await asyncio.to_thread(_properties,raw,property_set_names,entity_types);data=json.dumps(r,allow_nan=False,separators=(',',':'))
        if len(data)>8_000_000:raise ValueError('Result exceeds 8 MB')
        await context.session.write_file(output_path,data)
        return dict(output_path=output_path,entity_count=r['entity_count'],row_count=len(r['rows']),notes=r['notes'])
    except (ValueError,TypeError,KeyError,IndexError,OverflowError) as e:return ToolResult(False,str(e)[:500])
