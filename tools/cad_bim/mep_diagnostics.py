"""Geometry-only diagnostics for service clearance and elevation bands (mm)."""
import asyncio
import json
from typing import Annotated

from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.cad_bim.geometry import GeometryModel, Id
from tools.cad_bim.routing3d import (Box3D, Coord, Gap, Size, XYZ, Segment3D,
                                    Separation3D, EPS, _axis, _solid, _valid_box, _gap)


class SprinklerClearance(GeometryModel):
    id: Id = Field(description='Unique deflector ID')
    deflector_mm: XYZ = Field(description='Deflector X,Y,Z in world mm')
    min_vertical_mm: Gap = Field(description='Caller-specified minimum clearance below deflector')
    plan_margin_mm: Gap = Field(default=0, description='Square plan neighborhood half-width about deflector; zero checks its exact vertical projection')


class EquipmentClearance(GeometryModel):
    box: Box3D = Field(description='Equipment world solid box, top face is vertical reference')
    service: Id = Field(description='Service restricted in space above this equipment')
    min_vertical_mm: Gap = Field(description='Required vertical gap above top face')
    plan_margin_mm: Gap = Field(default=0, description='Expand equipment footprint by this amount on each side')


def _plan_intersects(a, b):
    return all(min(a[1][i],b[1][i]) >= max(a[0][i],b[0][i])-EPS for i in (0,1))


def _rect(xlo, ylo, xhi, yhi):
    return ((xlo,ylo,0),(xhi,yhi,0))


def _band_lengths(s, floor, top):
    a,b=s.start,s.end; axis=_axis(a,b)
    length=abs(a[axis]-b[axis]); lo,hi=sorted((a[2],b[2]))
    if axis!=2:
        if lo<floor: return (length,0,0,length)
        if lo<=top: return (0,length,0,0)
        return (0,0,length,0)
    below=max(0,min(hi,floor)-lo)
    above=max(0,hi-max(lo,top))
    band=max(0,min(hi,top)-max(lo,floor))
    return (below,band,above,length if hi<floor else 0)


def _diagnose(segments,sprinklers,equipment_zones,separations,finished_floor_mm,clear_height_mm) -> dict:
    if len({s.id for s in segments})!=len(segments): raise ValueError('Duplicate segment IDs')
    if len({h.id for h in sprinklers})!=len(sprinklers): raise ValueError('Duplicate deflector IDs')
    if len({(e.box.id,e.service) for e in equipment_zones})!=len(equipment_zones): raise ValueError('Duplicate equipment/service rules')
    solid=[_solid(s) for s in segments]; groups={}
    for i,s in enumerate(segments): groups.setdefault(s.service,[]).append(i)
    if len(groups)>12: raise ValueError('At most 12 distinct services')
    rules=set(); top=finished_floor_mm+clear_height_mm
    service_data={}
    for name,idx in sorted(groups.items()):
        lengths=[_band_lengths(segments[i],finished_floor_mm,top) for i in idx]
        sums=[sum(x[k] for x in lengths) for k in range(4)]
        service_data[name]=dict(below_floor_mm=sums[0],clear_height_band_mm=sums[1],above_band_mm=sums[2],
                                entirely_below_floor_segments_mm=sums[3],total_mm=sum(sums[:3]))
    count=0; examples=[]; head_rows=[]; equipment_rows=[]; pair_rows=[]
    def issue(row):
        nonlocal count
        count+=1
        if len(examples)<12: examples.append(row)
    for h in sprinklers:
        x,y,z=h.deflector_mm; m=h.plan_margin_mm; plan=_rect(x-m,y-m,x+m,y+m)
        for name,idx in sorted(groups.items()):
            candidates=[i for i in idx if solid[i][0][2]<=z+EPS and _plan_intersects(plan,solid[i])]
            i=min(candidates,key=lambda i:(z-solid[i][1][2],segments[i].id),default=None)
            gap=None if i is None else z-solid[i][1][2]
            row=dict(rule='sprinkler_vertical',id=h.id,service=name,
                     clearance_mm=gap,required_mm=h.min_vertical_mm,segment=None if i is None else segments[i].id,
                     applicable=i is not None,passed=None if gap is None else gap+EPS>=h.min_vertical_mm)
            head_rows.append(row)
            if row['passed'] is False: issue(row)
    for e in equipment_zones:
        lo,hi=_valid_box(e.box); m=e.plan_margin_mm; plan=_rect(lo[0]-m,lo[1]-m,hi[0]+m,hi[1]+m)
        if e.service not in groups: raise ValueError(f'Unknown restricted service {e.service}')
        # A segment entirely below the top face cannot obstruct space above it.
        candidates=[i for i in groups[e.service] if solid[i][1][2]>hi[2]+EPS and _plan_intersects(plan,solid[i])]
        i=min(candidates,key=lambda i:(solid[i][0][2]-hi[2],segments[i].id),default=None)
        gap=None if i is None else solid[i][0][2]-hi[2]
        row=dict(rule='equipment_vertical',id=e.box.id,service=e.service,clearance_mm=gap,required_mm=e.min_vertical_mm,
                 segment=None if i is None else segments[i].id,applicable=i is not None,
                 passed=None if gap is None else gap+EPS>=e.min_vertical_mm)
        equipment_rows.append(row)
        if row['passed'] is False: issue(row)
    for r in separations:
        key=tuple(sorted((r.service_a,r.service_b)))
        if key[0]==key[1] or key in rules or any(n not in groups for n in key):
            raise ValueError('Separation rules require distinct, present, nonduplicate service pairs')
        rules.add(key); worst=None; pairs=violations=0
        for i in groups[key[0]]:
            for j in groups[key[1]]:
                gaps=_gap(solid[i],solid[j]); gap=max(gaps); pairs+=1
                ids=(segments[i].id,segments[j].id)
                if worst is None or (gap,ids)<(worst[0],worst[1]): worst=(gap,ids,gaps)
                if gap+EPS<r.min_gap_mm:
                    violations+=1; issue(dict(rule='service_separation',a=ids[0],b=ids[1],gap_mm=gap,required_mm=r.min_gap_mm))
        if worst is None: raise ValueError("No segment pairs for separation rule")
        pair_rows.append(dict(services=key,pairs=pairs,violation_count=violations,
                              minimum_best_axis_gap_mm=worst[0],worst_pair=worst[1],worst_pair_axis_gaps_mm=worst[2],required_mm=r.min_gap_mm))
    return dict(passed=count==0,violation_count=count,violation_examples=examples,
                services=service_data,sprinkler_clearances=head_rows,equipment_clearances=equipment_rows,
                separation_summaries=pair_rows,
                note='AABB geometry diagnostics only; null means no applicable segment, not a proven code pass. No automatic NFPA obstruction, sprinkler coverage, headroom or full IFC validation.')


@tool
async def check_mep_clearances(
    segments: Annotated[list[Segment3D], Field(min_length=1,max_length=600)],
    finished_floor_mm: Coord,
    clear_height_mm: Size,
    context: ToolContext,
    sprinklers: Annotated[list[SprinklerClearance],Field(max_length=200)] | None = None,
    equipment_zones: Annotated[list[EquipmentClearance],Field(max_length=100)] | None = None,
    separations: Annotated[list[Separation3D],Field(max_length=20)] | None = None,
    detail_path: str | None = None,
) -> dict | ToolResult:
    """Report sprinkler-to-service and equipment-to-service vertical clearance, pairwise service separation and centreline length split by elevation. Uses conservative world-axis solid boxes including caller-specified insulation. Sprinkler checks consider segments at or below the deflector within its square plan neighborhood; equipment checks consider segments extending above its top within the expanded footprint. Negative clearance means crossing the reference elevation. Service pair clearance is the maximum edge gap across X/Y/Z for each pair (separation on at least one axis), then the minimum across pairs. Length is split at finished floor and floor plus clear height, including vertical segments; does not certify headroom or all fire-code rules. Optional task-side JSON stores full target details without consuming model context.

    Args:
        segments: Axis-aligned service segments; cross sections include insulation, all in mm.
        finished_floor_mm: World Z of finished floor in mm.
        clear_height_mm: Positive band height above finished floor in mm.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        sprinklers: Deflector points, plan margins and required vertical gaps; checked against every supplied service.
        equipment_zones: Equipment boxes, restricted service names, plan margins and required gaps above each top face.
        separations: Minimum required best-axis edge gaps between distinct service pairs.
        detail_path: Optional task-side .json path for full sprinkler/equipment rows and summaries; overwrites existing file.

    Returns:
        Rule violation count, first 12 violations, per-service elevation length totals, per-pair separation summaries and first 8 target rows of each type; optional full JSON report path. Null clearance means no applicable segment, not a verified code pass.
    """
    if detail_path is not None and not detail_path.lower().endswith('.json'):
        return ToolResult(False,'Detail path must end in .json')
    try:
        result=await asyncio.to_thread(_diagnose,segments,sprinklers or [],equipment_zones or [],
                                       separations or [],finished_floor_mm,clear_height_mm)
        if detail_path is not None:
            payload=json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)
            if len(payload.encode())>2_000_000: raise ValueError('Diagnostic JSON exceeds 2 MB')
            await context.session.write_file(detail_path,payload)
        for key in ('sprinkler_clearances','equipment_clearances'):
            rows=result[key]
            if not isinstance(rows, list): raise ValueError(f'Invalid diagnostic rows: {key}')
            result[key+'_count']=len(rows); result[key]=rows[:8]
        result['detail_path']=detail_path
        return result
    except ValueError as exc:
        return ToolResult(False,str(exc))
