"""Bounded roof load mapping and catalogue-based local deck checks, US customary units."""
import asyncio
import json
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Num = Annotated[float, Field(ge=-1e9, le=1e9, allow_inf_nan=False)]
Pos = Annotated[float, Field(ge=1e-9, le=1e9, allow_inf_nan=False)]
NN = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=64)]
Rect = tuple[Num, Num, Num, Num]

class Model(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Obstruction(Model):
    id: Name
    rect_ft: Rect = Field(description='Actual obstruction plan rectangle x0,y0,x1,y1 in project coordinates, including thin screen thickness')
    height_ft: NN = Field(description='Height above roof surface, not above balanced snow')
    group: Name = Field(description='Load scenario group, e.g. enclosure or equipment')

class RoofLoads(Model):
    width_ft: Pos
    length_ft: Pos
    cell_x_ft: Pos
    cell_y_ft: Pos
    ground_snow_psf: NN
    exposure_factor: Pos
    thermal_factor: Pos
    snow_importance: Pos
    snow_density_slope: NN = .13
    snow_density_intercept_pcf: Pos = 14
    snow_density_cap_pcf: Pos = 30
    min_fetch_ft: Pos = 20
    obstruction_clear_threshold_ft: NN
    parapet_height_ft: NN
    parapet_group: Name = 'parapet'
    parapet_insets_ft: tuple[NN, NN, NN, NN] = Field(default=(0,0,0,0),description='Inside face distances inward from W,E,S,N roof grid boundaries respectively')
    obstructions: Annotated[list[Obstruction], Field(max_length=100)] = []
    openings_ft: Annotated[list[Rect], Field(max_length=100)] = []
    roof_live_psf: NN
    wind_speed_mph: Pos
    roof_height_ft: Pos
    kz: Pos
    kzt: Pos
    kd: Pos
    ke: Pos
    gcpi_positive: NN
    uplift_external_magnitudes: tuple[NN, NN, NN, NN] = Field(description='Absolute negative GCp for corner, edge, inner band, interior, in descending severity')
    seismic_dead_psf: NN
    seismic_snow_threshold_psf: NN
    seismic_snow_fraction: NN
    sds: NN
    seismic_importance: Pos
    response_factor: Pos
    fpx_lower_coefficient: NN = .2
    fpx_upper_coefficient: NN = .4
    overlap_rule: Literal['max', 'sum_upper_bound'] = Field(description='Max individual drift, or conservative sum of cellwise peaks within same wind direction and group; never sums different winds')


def _rect(r: Rect, w: float, l: float) -> Rect:
    x0,y0,x1,y1=r
    if not 0<=x0<x1<=w or not 0<=y0<y1<=l:
        raise ValueError('Invalid rectangle or outside roof')
    return r


def _overlap(a: Rect, b: Rect) -> bool:
    return min(a[2],b[2])>max(a[0],b[0])+1e-9 and min(a[3],b[3])>max(a[1],b[1])+1e-9


def _roof_loads(m: RoofLoads) -> dict:
    w,l=m.width_ft,m.length_ft
    nx,ny=round(w/m.cell_x_ft),round(l/m.cell_y_ft)
    if not 1<=nx<=150 or not 1<=ny<=150 or nx*ny>5000 or abs(nx*m.cell_x_ft-w)>1e-7 or abs(ny*m.cell_y_ft-l)>1e-7:
        raise ValueError('Roof must be an integer cell grid, at most 5000 cells')
    if len({o.id for o in m.obstructions})!=len(m.obstructions):raise ValueError('Duplicate obstruction ID')
    for r in m.openings_ft+[o.rect_ft for o in m.obstructions]:_rect(r,w,l)
    if sorted(m.uplift_external_magnitudes,reverse=True)!=list(m.uplift_external_magnitudes):raise ValueError('Pressure magnitudes must be descending')
    if not 0<=m.seismic_snow_fraction<=1 or m.fpx_lower_coefficient>m.fpx_upper_coefficient:raise ValueError('Invalid seismic factors')
    pf=.7*m.exposure_factor*m.thermal_factor*m.snow_importance*m.ground_snow_psf
    gamma=min(m.snow_density_cap_pcf,m.snow_density_slope*m.ground_snow_psf+m.snow_density_intercept_pcf)
    hb=pf/gamma
    qh=.00256*m.kz*m.kzt*m.kd*m.ke*m.wind_speed_mph**2
    a=max(min(.1*min(w,l),.4*m.roof_height_ft),.04*min(w,l),3.)
    wt=m.seismic_dead_psf+(m.seismic_snow_fraction*pf if pf>m.seismic_snow_threshold_psf else 0.)
    base=m.sds*m.seismic_importance
    cs=min(m.fpx_upper_coefficient*base,max(m.fpx_lower_coefficient*base,base/m.response_factor))
    drifts=[]
    # face W/E/S/N outward normal; wind named by its origin. Parapet faces point inward.
    opposite={'W':'E','E':'W','S':'N','N':'S'}
    def add(id,group,face,wind,height,fetch,factor,axis,at,sign,lo,hi):
        hc=height-hb
        if hc<=0:return
        hd=max(0.,.43*max(fetch,m.min_fetch_ft)**(1/3)*(m.ground_snow_psf+10)**.25-1.5)*factor
        if hd<=0:return
        width=4*hd if hd<=hc else min(4*hd*hd/hc,8*hc)
        peak=min(hc,hd)*gamma
        end=at+sign*width
        b0,b1=sorted((at,end))
        rect=(b0,lo,b1,hi) if axis==0 else (lo,b0,hi,b1)
        drifts.append(dict(id=id,group=group,face=face,wind_from=wind,axis=axis,face_ft=at,sign=sign,fetch_ft=fetch,clear_height_ft=hc,drift_height_ft=hd,width_ft=width,peak_psf=peak,band_from_ft=at,band_to_ft=end,rect_ft=rect))
    for o in m.obstructions:
        if o.height_ft-hb<=m.obstruction_clear_threshold_ft:continue
        x0,y0,x1,y1=o.rect_ft
        for face,axis,at,sign,lo,hi,fetch,along in [('W',0,x0,-1,y0,y1,x0,x1-x0),('E',0,x1,1,y0,y1,w-x1,x1-x0),('S',1,y0,-1,x0,x1,y0,y1-y0),('N',1,y1,1,x0,x1,l-y1,y1-y0)]:
            add(o.id,o.group,face,face,o.height_ft,fetch,.75,axis,at,sign,lo,hi)
            add(o.id,o.group,face,opposite[face],o.height_ft,along,1.,axis,at,sign,lo,hi)
    iw,ie,is_,inn=m.parapet_insets_ft
    if iw+ie>=w or is_+inn>=l:raise ValueError('Invalid parapet insets')
    for face,axis,at,sign,hi,fetch in [('W',0,iw,1,l,w),('E',0,w-ie,-1,l,w),('S',1,is_,1,w,l),('N',1,l-inn,-1,w,l)]:
        add('parapet',m.parapet_group,face,opposite[face],m.parapet_height_ft,fetch,.75,axis,at,sign,0,hi)
    groups=sorted({o.group for o in m.obstructions}|{m.parapet_group})
    if len(groups)>12 or len(drifts)*nx*ny>2_000_000:raise ValueError('Drift/cell comparison budget exceeded')
    cells=[]
    for j in range(ny):
        for i in range(nx):
            r=(i*m.cell_x_ft,j*m.cell_y_ft,(i+1)*m.cell_x_ft,(j+1)*m.cell_y_ft)
            if any(_overlap(r,o) for o in m.openings_ft):continue
            x0,y0,x1,y1=r
            dx=min(x0,w-x1);dy=min(y0,l-y1)
            zone=0 if dx<a and dy<a else 1 if min(dx,dy)<a else 2 if min(dx,dy)<2*a else 3
            loads={}
            for d in drifts:
                if not _overlap(r,d['rect_ft']):continue
                axis=d['axis'];at=d['face_ft'];sg=d['sign']
                distance=max(0.,r[axis]-at if sg>0 else at-r[axis+2])
                value=d['peak_psf']*max(0.,1-distance/d['width_ft'])
                key=(d['group'],d['wind_from'])
                loads[key]=max(loads.get(key,0.),value) if m.overlap_rule=='max' else loads.get(key,0.)+value
            snow={g:pf+max((loads.get((g,f),0.) for f in opposite),default=0.) for g in groups}
            cells.append(dict(i=i,j=j,rect_ft=r,roof_live_psf=m.roof_live_psf,snow_psf_by_group=snow,wind_zone=['corner','edge','inner_band','interior'][zone],gross_uplift_psf=qh*(m.uplift_external_magnitudes[zone]+m.gcpi_positive)))
    if not cells:raise ValueError('No deck cells remain')
    return dict(basis=dict(flat_snow_psf=pf,snow_density_pcf=gamma,balanced_depth_ft=hb,velocity_pressure_psf=qh,wind_zone_width_ft=a,seismic_weight_psf=wt,seismic_coefficient=cs,diaphragm_force_kip=cs*wt*w*l/1000),nx=nx,ny=ny,cell_x_ft=m.cell_x_ft,cell_y_ft=m.cell_y_ft,drifts=drifts,cells=cells,openings_ft=m.openings_ft,overlap_rule=m.overlap_rule)


@tool
async def map_roof_load_cells(model: RoofLoads, output_path: str, context: ToolContext) -> dict | ToolResult:
    """Map rectangular roof cells to balanced snow, triangular obstruction drifts and C&C uplift; compute snow, velocity pressure and bounded diaphragm force basis. Uses the supplied project-specific US customary drift rule (0.43 fetch^(1/3)(pg+10)^1/4 - 1.5, windward factor 0.75, triangular truncation); not a general ASCE code implementation. Treats all four winds independently, groups obstructions by scenario, and excludes cells intersecting framed openings. No averaging across a cell. No load on the bare opening; obstructions are not automatically openings.

    Args:
        model: Roof dimensions, grid, governing snow/wind/seismic factors, rectangular obstructions and openings. Origin (0,0), x east and y north. W/E/S/N faces are geometric faces; wind_from is wind origin. Provide actual applicable factors and choose same-direction overlap rule explicitly. Sum upper bound is conservative, not exact coincident peak. Does not implement other snow load cases or building-specific special coefficients.
        output_path: New JSON path in task container for basis, all drift bands and all active cells (zero-based i,j indices).
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Basis, active and omitted cell counts, drift count, maximum cell snow by group and gross uplift, and output file path. Gross uplift does not deduct resisting dead load. Drift bands extend from face before clipping to roof; cell peaks are clipped by actual overlap.
    """
    try:
        r=await asyncio.to_thread(_roof_loads,model)
        data=json.dumps(r,allow_nan=False,separators=(',',':'))
        if len(data)>5_000_000:raise ValueError('Roof load output exceeds 5 MB')
        await context.session.write_file(output_path,data)
        cells=r['cells'];groups=cells[0]['snow_psf_by_group']
        return dict(output_path=output_path,basis=r['basis'],active_cells=len(cells),omitted_cells=r['nx']*r['ny']-len(cells),drift_count=len(r['drifts']),max_snow_psf_by_group={g:max(c['snow_psf_by_group'][g] for c in cells) for g in groups},max_gross_uplift_psf=max(c['gross_uplift_psf'] for c in cells))
    except (ValueError,OverflowError) as e:return ToolResult(False,str(e)[:500])


class DeckOption(Model):
    id: Name
    gage: Name
    weight_psf: NN
    thickness_in: Pos
    inertia_in4_per_ft: Pos
    negative_section_in3_per_ft: Pos
    end_reaction_allow_lb_per_ft: Pos
    support_count: Annotated[int,Field(ge=1,le=30)]
    sidelap_type: Name
    sidelap_count: Annotated[int,Field(ge=0,le=30)]
    nominal_shear_plf: Pos
    shear_stiffness_kip_per_in: Pos
    connector_permitted: bool
    material_cost_per_sf: NN
    support_cost_each: NN
    sidelap_cost_each: NN

class DeckDemand(Model):
    span_ft: Pos
    cover_width_ft: Pos
    collateral_dead_psf: NN
    roofing_dead_psf: NN
    roof_live_psf: NN
    snow_psf: NN = Field(description='Total snow including surcharge, not surcharge alone')
    gross_uplift_psf: NN
    shear_plf: NN
    fy_ksi: Pos
    fu_ksi: Pos
    e_ksi: Pos
    bending_safety_factor: Pos
    moment_coefficient: Pos = .1
    deflection_coefficient: Pos = .0069
    end_reaction_coefficient: Pos
    deflection_span_ratio: Pos
    fastener_head_in: Pos
    pull_over_coefficient: Pos = .85
    tension_phi: Annotated[float,Field(gt=0,le=1)]
    shear_phi: Annotated[float,Field(gt=0,le=1)]
    resisting_dead_factor: Annotated[float,Field(ge=0,le=1)]
    min_support_count: Annotated[int,Field(ge=1,le=30)]
    min_sidelap_count: Annotated[int,Field(ge=0,le=30)]
    erection_load_psf: NN|None = None
    erection_deflection_limit_in: Pos|None = None


@tool
def screen_roof_deck_options(demand: DeckDemand, options: Annotated[list[DeckOption],Field(min_length=1,max_length=100)], offset: Annotated[int,Field(ge=0,le=100)]=0, limit: Annotated[int,Field(ge=1,le=20)]=15) -> dict:
    """Screen locally loaded continuous steel deck candidates using catalogue section properties, allowable bending and end reaction, live/snow deflection, factored nominal diaphragm shear and sheet pull-over. Assumes uniform worst-cell loads and caller-specified moment/reaction/deflection coefficients for the actual span condition. The nominal diaphragm strength and G' must come from the applicable catalogue; no interpolation of attachment tables. Does not check global load redistribution, support pull-out, connection interaction, stock or final detailing. Cost is area-proportional screening, not exact boundary fastener takeoff.

    Args:
        demand: US customary demand and design basis including actual span condition coefficients, gravity loads, gross uplift, shear and minimum attachment. Provide erection load AND its limit when applicable (load excludes deck weight; check total bare deck plus erection load).
        options: Up to 100 candidate catalogue records with actual properties, connector compatibility, cost and nominal shear strength/stiffness.
        offset: Offset in results sorted by local pass then estimated cost and ID.
        limit: Number of detailed results to return, at most 20.

    Returns:
        Local numerical check values, utilization ratios, failed criteria, conditional feasible flag, approximate unit area cost and G' for each candidate; summary counts are unpaginated. Erection check is null if unspecified. No global feasibility or optimality claim.
    """
    d=demand
    if len({o.id for o in options})!=len(options):raise ValueError('Duplicate deck candidate IDs')
    if (d.erection_load_psf is None)!=(d.erection_deflection_limit_in is None):raise ValueError('Provide both erection load and limit or neither')
    rows=[]; span=d.span_ft*12
    for o in options:
        gravity=d.collateral_dead_psf+o.weight_psf+max(d.roof_live_psf,d.snow_psf)
        bending=1000*d.fy_ksi/d.bending_safety_factor*o.negative_section_in3_per_ft/(12*d.moment_coefficient*d.span_ft**2)
        reaction=gravity*d.span_ft*d.end_reaction_coefficient
        def deflection(q: float, option: DeckOption = o) -> float:
            return d.deflection_coefficient*(q/12)*span**4/(d.e_ksi*1000*option.inertia_in4_per_ft)
        delta=deflection(max(d.roof_live_psf,d.snow_psf))
        net=max(0,d.gross_uplift_psf-d.resisting_dead_factor*(o.weight_psf+d.roofing_dead_psf))
        pull=d.pull_over_coefficient*d.fastener_head_in*o.thickness_in*d.fu_ksi*1000
        uplift=d.tension_phi*pull*o.support_count/(d.cover_width_ft*d.span_ft)
        shear=o.nominal_shear_plf*d.shear_phi
        erection=None if d.erection_load_psf is None else deflection(d.erection_load_psf+o.weight_psf)
        ratios=dict(gravity=gravity/bending,end_reaction=reaction/o.end_reaction_allow_lb_per_ft,deflection=delta/(span/d.deflection_span_ratio),uplift=net/uplift,shear=d.shear_plf/shear)
        if erection is not None and d.erection_deflection_limit_in is not None:ratios['erection_deflection']=erection/d.erection_deflection_limit_in
        failed=[k for k,v in ratios.items() if v>1+1e-10]
        if not o.connector_permitted:failed.append('connector_not_permitted')
        if o.support_count<d.min_support_count or o.sidelap_count<d.min_sidelap_count:failed.append('minimum_attachment')
        rows.append(dict(id=o.id,gage=o.gage,local_checks_pass=not failed,failed=failed,gravity_psf=gravity,gravity_capacity_psf=bending,end_reaction_lb_per_ft=reaction,deflection_in=delta,erection_deflection_in=erection,net_uplift_psf=net,uplift_capacity_psf=uplift,shear_capacity_plf=shear,stiffness_kip_per_in=o.shear_stiffness_kip_per_in,ratios=ratios,estimated_cost_per_sf=o.material_cost_per_sf+(o.support_cost_each*o.support_count+o.sidelap_cost_each*o.sidelap_count)/(d.cover_width_ft*d.span_ft)))
    rows.sort(key=lambda r:(not r['local_checks_pass'],r['estimated_cost_per_sf'],r['id']))
    if offset>len(rows):raise ValueError('Offset exceeds candidate count')
    page=rows[offset:offset+limit]
    while len(json.dumps(page,ensure_ascii=False))>15500:page.pop()
    end=offset+len(page)
    return dict(candidate_count=len(rows),local_pass_count=sum(r['local_checks_pass'] for r in rows),erection_checked=d.erection_load_psf is not None,results=page,next_offset=end if end<len(rows) else None)
