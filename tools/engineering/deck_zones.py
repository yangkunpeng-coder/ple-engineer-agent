"""Audit rectilinear deck zoning, procurement and schedule-based BOM/cost."""
import itertools
import asyncio
from collections import defaultdict
import io
import json
import math
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.engineering.roof_deck import Name, NN, Pos, Num, Rect

class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')

class Zone(Model):
    id: Name
    rect_ft: Rect
    gage: Name
    support_count: Annotated[int,Field(ge=1,le=30)]
    sidelap_type: Name
    sidelap_count: Annotated[int,Field(ge=0,le=30)]

class Gage(Model):
    id: Name
    cost_per_sf: NN
    lead_weeks: NN
    allowed_sidelap_types: Annotated[list[Name],Field(min_length=1,max_length=10)]
    available_area_sf: NN|None=None

class ZoneRules(Model):
    max_zones: Annotated[int,Field(ge=1,le=100)]
    max_rectangles: Annotated[int,Field(ge=1,le=100)]
    max_gages: Annotated[int,Field(ge=1,le=30)]
    max_patterns: Annotated[int,Field(ge=1,le=100)]
    allowed_support_counts: Annotated[list[Annotated[int,Field(ge=1,le=30)]],Field(min_length=1,max_length=30)]
    allowed_sidelap_counts: Annotated[list[Annotated[int,Field(ge=0,le=30)]],Field(min_length=1,max_length=30)]
    boundary_support_min: Annotated[int,Field(ge=1,le=30)]
    boundary_sidelap_min: Annotated[int,Field(ge=0,le=30)]
    cover_width_ft: Pos
    span_ft: Pos
    lead_time_limit_weeks: NN
    gages: Annotated[list[Gage],Field(min_length=1,max_length=30)]
    support_cost_each: NN
    sidelap_cost_each: dict[Name,NN]=Field(min_length=1,max_length=20)
    zone_setup_cost: NN
    rectangle_setup_cost: NN
    gage_setup_cost: NN
    pattern_setup_cost: NN

class Framing(Model):
    x_ft: Annotated[list[Num],Field(min_length=2,max_length=151)]
    y_ft: Annotated[list[Num],Field(min_length=2,max_length=151)]
    text_height_ft: Pos=1.


def _audit(loads,zones,rules):
    nx,ny=int(loads['nx']),int(loads['ny']);dx,dy=float(loads['cell_x_ft']),float(loads['cell_y_ft'])
    if not 1<=nx<=150 or not 1<=ny<=150 or nx*ny>5000 or not all(math.isfinite(v) and 0<v<=1e6 for v in [dx,dy]):raise ValueError('Invalid roof grid')
    cells=loads['cells'];active={(c['i'],c['j']) for c in cells}
    if not active or len(active)!=len(cells) or any(type(i)!=int or type(j)!=int or not 0<=i<nx or not 0<=j<ny for i,j in active):raise ValueError('Invalid active cell list')
    available={g.id:g for g in rules.gages}
    if len(available)!=len(rules.gages):raise ValueError('Duplicate gage records')
    ids={};patterns=set();gages=set();occupancy={};invalid=[];overlaps=0;holes=0;perimeter_zones=set();by_area=defaultdict(float);by_sl=defaultdict(float);support=0.
    def grid(val,step,maxval):
        k=round(val/step)
        if not 0<=k<=maxval or abs(k*step-val)>1e-6:raise ValueError('Zone rectangle is outside roof or off cell grid')
        return k
    for z in zones:
        if z.gage not in available or z.sidelap_type not in rules.sidelap_cost_each:raise ValueError('Missing catalogue/cost record for zone '+z.id)
        if any(ord(c)<32 for c in z.id):raise ValueError('Zone IDs must be single-line')
        pattern=(z.support_count,z.sidelap_type,z.sidelap_count);spec=(z.gage,pattern)
        if z.id in ids and ids[z.id]!=spec:raise ValueError('Inconsistent specification within zone '+z.id)
        ids[z.id]=spec;patterns.add(pattern);gages.add(z.gage)
        x0,y0,x1,y1=z.rect_ft;i0,i1=grid(x0,dx,nx),grid(x1,dx,nx);j0,j1=grid(y0,dy,ny),grid(y1,dy,ny)
        if i1<=i0 or j1<=j0:raise ValueError('Empty or reversed zone rectangle')
        for j in range(j0,j1):
            for i in range(i0,i1):
                key=(i,j)
                if key not in active:holes+=1;continue
                if key in occupancy:overlaps+=1;continue
                occupancy[key]=z
                if any(k not in active for k in ((i-1,j),(i+1,j),(i,j-1),(i,j+1))):perimeter_zones.add(z.id)
    missing=len(active-occupancy.keys());geometry_pass=not (missing or overlaps or holes)
    for id,(gage,pat) in ids.items():
        n,sl,ns=pat;g=available[gage]
        reasons=[]
        if n not in rules.allowed_support_counts or ns not in rules.allowed_sidelap_counts:reasons.append('attachment_not_listed')
        if sl not in g.allowed_sidelap_types:reasons.append('incompatible_connector')
        if g.lead_weeks>rules.lead_time_limit_weeks:reasons.append('lead_time')
        if id in perimeter_zones and (n<rules.boundary_support_min or ns<rules.boundary_sidelap_min):reasons.append('boundary_attachment')
        if reasons:invalid.append(dict(zone=id,reasons=reasons))
    for z in occupancy.values():
        area=dx*dy;lines=area/(rules.cover_width_ft*rules.span_ft)
        by_area[z.gage]+=area;support+=lines*z.support_count;by_sl[z.sidelap_type]+=lines*z.sidelap_count
    stock=[g for g in by_area if available[g].available_area_sf is not None and by_area[g]>available[g].available_area_sf+1e-8]
    unconfirmed_stock=[g for g in by_area if available[g].available_area_sf is None]
    limits=dict(zones=len(ids)<=rules.max_zones,rectangles=len(zones)<=rules.max_rectangles,gages=len(gages)<=rules.max_gages,patterns=len(patterns)<=rules.max_patterns)
    if geometry_pass:
        material=sum(a*available[g].cost_per_sf for g,a in by_area.items());support_cost=support*rules.support_cost_each;sidelap_cost=sum(n*rules.sidelap_cost_each[s] for s,n in by_sl.items());setup=len(ids)*rules.zone_setup_cost+len(zones)*rules.rectangle_setup_cost+len(gages)*rules.gage_setup_cost+len(patterns)*rules.pattern_setup_cost
        bom=dict(area_sf_by_gage=dict(by_area),support_fasteners=support,sidelap_connectors_by_type=dict(by_sl),sidelap_connectors=sum(by_sl.values()))
        cost=dict(deck=material,support=support_cost,sidelap=sidelap_cost,setup=setup,total=material+support_cost+sidelap_cost+setup)
    else:bom=cost=None
    return dict(geometry_pass=geometry_pass,missing_cells=missing,overlapping_assignments=overlaps,opening_cell_assignments=holes,zone_count=len(ids),rectangle_count=len(zones),gage_count=len(gages),pattern_count=len(patterns),limits_pass=limits,boundary_zones=sorted(perimeter_zones),invalid_zones=invalid,stock_shortages=stock,stock_quantity_unconfirmed=unconfirmed_stock,zoning_procurement_pass=geometry_pass and all(limits.values()) and not invalid and not stock,bom=bom,cost=cost,notes=['BOM uses supplied area/(cover width × support spacing) counting convention; not exact field fastener layout.','Only zoning, attachment rules and provided procurement limits checked; no strength or lateral stiffness acceptance. Unknown stock quantity is not a confirmed reservation.'])


def _dxf(loads,zones,framing):
    from ezdxf.filemanagement import new
    nx,ny=loads['nx'],loads['ny'];w=nx*loads['cell_x_ft'];l=ny*loads['cell_y_ft']
    x=framing.x_ft;y=framing.y_ft
    if abs(x[0])>1e-7 or abs(y[0])>1e-7 or abs(x[-1]-w)>1e-7 or abs(y[-1]-l)>1e-7 or any(b<=a for a,b in itertools.pairwise(x)) or any(b<=a for a,b in itertools.pairwise(y)):raise ValueError('Framing axes must be ordered and cover roof extent')
    d=new('R2010');d.units=2
    for name,c in [('S-DECK-ZONE',3),('S-DECK-TEXT',7),('S-FRAMING',8),('S-OPENING',1)]:d.layers.new(name,dxfattribs={'color':c})
    ms=d.modelspace();seen=set()
    def rect(r,layer):
        a,b,c,e=r;ms.add_lwpolyline([(a,b),(c,b),(c,e),(a,e)],close=True,dxfattribs={'layer':layer})
    for v in x:ms.add_line((v,0),(v,l),dxfattribs={'layer':'S-FRAMING'})
    for v in y:ms.add_line((0,v),(w,v),dxfattribs={'layer':'S-FRAMING'})
    for r in loads.get('openings_ft',[]):rect(r,'S-OPENING')
    for z in zones:
        rect(z.rect_ft,'S-DECK-ZONE')
        if z.id not in seen:
            a,b,c,e=z.rect_ft;h=min(framing.text_height_ft,(e-b)/3,(c-a)/(max(1,len(z.id))*1.5));ms.add_text(z.id,dxfattribs={'insert':(a+(c-a)*.15,b+(e-b)*.45),'height':h,'layer':'S-DECK-TEXT'});seen.add(z.id)
    s=io.StringIO();d.write(s);return s.getvalue()


@tool
async def audit_roof_deck_zones(load_map_path: str, zones: Annotated[list[Zone],Field(min_length=1,max_length=100)], rules: ZoneRules, context: ToolContext, dxf_path: str|None=None, framing: Framing|None=None) -> dict|ToolResult:
    """Audit rectangular modular roof deck zones against a map_roof_load_cells JSON file. Checks exact active-cell coverage, overlapping rectangles, hole exclusion, consistent repeated zone IDs, whole-zone boundary attachment minima, permitted patterns, lead time and optional stock area. Computes area-based fastener BOM and cost with separate zone/rectangle/gage/pattern setup costs. Optionally produces simple model-space DXF of valid geometry. Not a local capacity or global diaphragm analysis; run those separately. No optimization claim.

    Args:
        load_map_path: Roof cell JSON created by map_roof_load_cells (max 5 MB). Active cells define roof requiring deck; excluded cells have no deck. Do not edit the active cell list to force geometry to pass.
        zones: Up to 100 axis-aligned grid rectangles with zone ID, gage and complete attachment pattern. All rectangles of one ID must share the same specification. Coordinates in ft.
        rules: All governing buildability, compatibility, procurement and unit cost parameters, including allowed support/sidelap counts, boundary minimum, lead limit and gage options. Omitted stock area means not independently confirmed, not guaranteed inventory.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        dxf_path: Optional new task DXF destination, distinct from map. Written only when exact cell geometry passes, even if procurement or structural checks remain outstanding.
        framing: Required with dxf_path, grid axes in ft. DXF uses S-DECK-ZONE, S-DECK-TEXT, S-FRAMING and S-OPENING layers; framing is a simple schematic line grid, not fabrication detail.

    Returns:
        Coverage counts, boundary zones, distinct design counts, rule violations, stock flags, BOM and installed cost when geometry is valid, plus optional DXF path. BOM counts follow specified area-based estimating convention, may be fractional; no rounding is imposed.
    """
    try:
        if bool(dxf_path)!=(framing is not None):raise ValueError('Supply both DXF destination and framing or neither')
        if dxf_path and (dxf_path==load_map_path or not dxf_path.lower().endswith('.dxf')):raise ValueError('Distinct DXF destination required')
        raw=await context.session.read_file(load_map_path)
        if len(raw)>5_000_000:raise ValueError('Load map exceeds 5 MB')
        loads=json.loads(raw);r=await asyncio.to_thread(_audit,loads,zones,rules)
        if dxf_path and r['geometry_pass']:
            text=await asyncio.to_thread(_dxf,loads,zones,framing);await context.session.write_file(dxf_path,text);r['dxf_path']=dxf_path
        return r
    except (ValueError,TypeError,KeyError,OverflowError) as e:return ToolResult(False,str(e)[:500])
