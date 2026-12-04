"""Explicit three-single-conductor pulling model and route quantity calculations."""
import math
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Pos = Annotated[float, Field(gt=0, le=1e9, allow_inf_nan=False)]
Nonneg = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=80)]
class Model(BaseModel):
    model_config = ConfigDict(extra='forbid')

class PullSection(Model):
    kind: Literal['straight','bend']
    friction: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    conduit_id_in: Pos | None = None
    length_ft: Nonneg = 0
    angle_deg: Annotated[float, Field(ge=0, le=180, allow_inf_nan=False)] = 0
    radius_ft: Pos | None = None

@tool
def calculate_cable_pull(sections: Annotated[list[PullSection], Field(min_length=1,max_length=100)],
                         cable_od_in: Pos, single_cable_weight_lb_ft: Pos, conductor_cmil: Pos,
                         tension_per_cmil: Pos, effective_conductors: Annotated[int,Field(ge=1,le=3)],
                         tension_cap_lb: Pos, sidewall_limit_lb_ft: Pos, feed_tension_lb: Nonneg,
                         min_bend_radius_in: Pos, reel_length_ft: Pos,
                         max_fill_pct: Annotated[float,Field(gt=0,le=100)] = 40,
                         jam_band: tuple[Pos,Pos] = (2.8,3.2),
                         configuration_cutoff: Pos = 2.8) -> dict | ToolResult:
    """Evaluate a three-single-conductor cable pull in both directions with a straight friction and bend capstan model. Conduit configuration and weight correction depend on local inside diameter. Non-conduit roller sections use unit weight correction and T/R at bends. Only the supplied horizontal-equivalent model is calculated; vertical gravity, dynamic loads, intermediate pulling equipment and different cable arrangements require separate evaluation.

    Args:
        sections: Ordered sections from source to destination, with friction and local conduit inside diameter (null for rollers). Straight length or bend angle and inside bend radius, not both. Straight lengths must exclude bend arcs. Include terminal elbows explicitly if applicable.
        cable_od_in: Outside diameter of one cable, inches.
        single_cable_weight_lb_ft: Weight of one cable in lb/ft.
        conductor_cmil: Cross section of one conductor in circular mils.
        tension_per_cmil: Manufacturer pulling eye coefficient in lb/cmil.
        effective_conductors: Effective number of conductors sharing tension per manufacturer.
        tension_cap_lb: Absolute manufacturer tension cap in lb.
        sidewall_limit_lb_ft: Approved sidewall pressure limit in lb/ft, not superseded catalogue limit.
        feed_tension_lb: Reel feed-in tension at start of either direction.
        min_bend_radius_in: Manufacturer minimum bend radius in inches.
        reel_length_ft: Maximum continuous shipping length of one set in ft; include additional cable allowance separately.
        max_fill_pct: Allowed aggregate cable cross-sectional fill percent.
        jam_band: Inclusive forbidden conduit-to-cable diameter ratio interval; caller sets applicable rule.
        configuration_cutoff: Ratio below which triangular rather than cradled weight correction applies.

    Returns:
        Forward and reverse peak tension and sidewall pressure, preferred lower-tension direction, geometry and reel checks, feasible directions and per-section details for preferred direction. No approval of actual pulling operations.
    """
    if jam_band[0]>jam_band[1] or configuration_cutoff<=2:
        return ToolResult(False,'Invalid configuration or jam interval')
    limit=min(tension_cap_lb,conductor_cmil*tension_per_cmil*effective_conductors)
    prepared=[]; issues=[]; total=0.
    for i,s in enumerate(sections):
        if s.kind=='straight':
            if s.length_ft<=0 or s.angle_deg or s.radius_ft is not None:
                return ToolResult(False,'Straight section must specify positive length only')
            length=s.length_ft
        else:
            if not s.radius_ft or not s.angle_deg or s.length_ft:
                return ToolResult(False,'Bend must specify positive angle and radius only')
            length=s.radius_ft*math.radians(s.angle_deg)
            if s.radius_ft*12<min_bend_radius_in: issues.append([i,'minimum_bend_radius'])
        total+=length
        ratio=fill=None; config='rollers'; wc=1.
        if s.conduit_id_in is not None:
            ratio=s.conduit_id_in/cable_od_in; fill=300/ratio**2
            if ratio<1+2/math.sqrt(3):
                return ToolResult(False,f'Section {i}: three circular cables cannot fit in conduit')
            x=(1/(ratio-1))**2
            if ratio<configuration_cutoff: config='triangular'; wc=1/math.sqrt(1-x)
            else: config='cradled'; wc=1+4*x/3
            if fill>max_fill_pct: issues.append([i,'fill'])
            if jam_band[0]<=ratio<=jam_band[1]: issues.append([i,'jamming'])
        prepared.append((i,s,length,ratio,fill,config,wc))
    if total>reel_length_ft: issues.append([None,'reel_length'])
    def run(rows):
        t=feed_tension_lb; max_t=t; sw=0.; detail=[]
        for i,s,length,ratio,fill,config,wc in rows:
            incoming=t; pressure=0.
            if s.kind=='straight': t+=wc*s.friction*single_cable_weight_lb_ft*3*length
            else:
                t*=math.exp(wc*s.friction*math.radians(s.angle_deg))
                factor=wc/2 if config=='triangular' else (3*wc-2)/3 if config=='cradled' else 1.
                pressure=factor*t/s.radius_ft
            if not math.isfinite(t) or not math.isfinite(pressure): raise ValueError('Pull tension exceeds numerical range; subdivide')
            max_t=max(max_t,t); sw=max(sw,pressure)
            detail.append(dict(section=i,tension_in_lb=incoming,tension_out_lb=t,sidewall_lb_ft=pressure,weight_factor=wc,configuration=config,jam_ratio=ratio,fill_pct=fill))
        return dict(max_tension_lb=max_t,max_sidewall_lb_ft=sw,passes=not issues and max_t<=limit and sw<=sidewall_limit_lb_ft),detail
    try: f,fd=run(prepared); r,rd=run(reversed(prepared))
    except (ValueError,OverflowError) as exc: return ToolResult(False,str(exc))
    preferred='forward' if f['max_tension_lb']<=r['max_tension_lb'] else 'reverse'
    feasible=[k for k,v in [('forward',f),('reverse',r)] if v['passes']]
    details=fd if preferred=='forward' else rd
    # Bound details; all sections still included in the peak values.
    return dict(length_ft=total,tension_limit_lb=limit,sidewall_limit_lb_ft=sidewall_limit_lb_ft,forward=f,reverse=r,
                lower_tension_direction=preferred,feasible_directions=feasible,geometry_issues=issues,
                max_fill_pct=max((p[4] for p in prepared if p[4] is not None),default=None),
                jam_ratios=sorted(set(p[3] for p in prepared if p[3] is not None)),
                preferred_sections=details[:30],details_truncated=len(details)>30)

class Trench(Model):
    id: Name
    method: Literal['encased','unencased','direct_burial']
    length_ft: Pos
    cover_in: Nonneg
    duct_rows: Annotated[int,Field(ge=1,le=20)] = 1
    duct_cols: Annotated[int,Field(ge=1,le=20)] = 1
    duct_od_in: Pos | None = None
    cable_od_in: Pos | None = None
    shares: Annotated[int,Field(ge=1,le=100)] = 1
    pavement_length_ft: Nonneg = 0
    protection: Literal['none','slope','box'] = 'none'
    slope_h_per_v: Nonneg = 0
    groundwater_depth_ft: Nonneg | None = None
    reinforced: bool = False

class TrenchBasis(Model):
    duct_gap_in: Nonneg
    encasement_margin_in: Nonneg
    working_margin_in: Nonneg
    bedding_in: Nonneg
    sand_cover_in: Nonneg
    db_width_in: Pos
    db_height_factor: Pos
    protection_depth_ft: Pos
    pavement_extra_width_ft: Nonneg
    spacer_interval_ft: Pos
    tie_interval_ft: Pos
    tie_inset_in: Nonneg
    narrow_bars: Annotated[int,Field(ge=0,le=50)]
    wide_bars: Annotated[int,Field(ge=0,le=50)]
    wide_threshold_in: Pos
    bar_weight_lb_ft: Nonneg
    tie_weight_lb_ft: Nonneg

@tool
def calculate_trench_takeoff(segments: Annotated[list[Trench],Field(min_length=1,max_length=20)], basis: TrenchBasis) -> dict | ToolResult:
    """Calculate uniform trench cross-section quantities, including concrete net of ducts, sand, excavation, backfill, reinforcement, spacers, pavement, dewatering and shield lengths. Shared physical quantities are allocated equally to each participating circuit. Caller must split routes wherever geometry, pavement, protection, groundwater or sharing changes. Does not select regulatory requirements or model manholes and bores.

    Args:
        segments: Unique uniform trench segments with length, cover, duct array or direct-buried cable diameter, shared item count, pavement length, protection, groundwater depth (null unknown), reinforcement flag. Slope is horizontal per vertical. For direct burial, trench excavation volume is diagnostic; separate linear trenching length is returned.
        basis: Explicit geometric, protection and estimating constants; dimensions in inches or feet as named, weights in lb/ft. Sand cover is above and below cable/duct envelope; unencased duct sand also includes bedding. No embedded project standards.

    Returns:
        Allocated physical quantities per segment and totals, unallocated cross-section dimensions, protection and unknown-groundwater flags. Volumes in cubic yards, pavement in square yards, reinforcement in pounds, lengths in feet. Does not certify soil type, stability or compliance.
    """
    if len({s.id for s in segments})!=len(segments): return ToolResult(False,'Duplicate segment IDs')
    rows=[]; totals={}; flags=[]
    for s in segments:
        if s.pavement_length_ft>s.length_ft or (s.protection=='slope')!=(s.slope_h_per_v>0):
            return ToolResult(False,'Invalid pavement length or slope/protection combination')
        if s.reinforced and s.method!='encased': return ToolResult(False,'Reinforcement requires encased ductbank')
        n=s.duct_rows*s.duct_cols; length=s.length_ft; b=basis
        ce=s.method=='encased'; db=s.method=='direct_burial'
        if db:
            if not s.cable_od_in: return ToolResult(False,'Direct burial requires cable OD')
            w=bottom=b.db_width_in/12; h=s.cable_od_in*b.db_height_factor/12
            envelope=0.; sand=bottom*(h+2*b.sand_cover_in/12); concrete=0.; n=0
        else:
            if not s.duct_od_in: return ToolResult(False,'Ductbank requires duct OD')
            margin=2*b.encasement_margin_in if ce else 0
            w=(s.duct_cols*s.duct_od_in+(s.duct_cols-1)*b.duct_gap_in+margin)/12
            h=(s.duct_rows*s.duct_od_in+(s.duct_rows-1)*b.duct_gap_in+margin)/12
            bottom=w+2*b.working_margin_in/12; envelope=w*h
            concrete=envelope-n*math.pi*(s.duct_od_in/12)**2/4 if ce else 0.
            sand=0. if ce else bottom*(h+(2*b.sand_cover_in+b.bedding_in)/12)-envelope
        depth=s.cover_in/12+h+b.bedding_in/12
        if depth>=b.protection_depth_ft and s.protection=='none': flags.append([s.id,'protection_required'])
        if s.groundwater_depth_ft is None: flags.append([s.id,'groundwater_unknown'])
        top=bottom+2*s.slope_h_per_v*depth
        area=(top+bottom)/2*depth
        backfill=area-envelope-sand
        if backfill < -1e-9: return ToolResult(False,'Negative backfill; check cover, sand and bedding geometry')
        bars=0.; ties=0
        if s.reinforced:
            if min(w,h)*12<=b.tie_inset_in: return ToolResult(False,'Tie inset exceeds envelope dimensions')
            bars=(b.wide_bars if w*12>b.wide_threshold_in else b.narrow_bars)*b.bar_weight_lb_ft*length
            ties=math.floor(length/b.tie_interval_ft)+1
            bars+=ties*2*(w+h-2*b.tie_inset_in/12)*b.tie_weight_lb_ft
        q=dict(excavation_cy=area*length/27,backfill_cy=max(0.,backfill)*length/27,sand_cy=sand*length/27,
               concrete_cy=concrete*length/27,rebar_lb=bars,ties=ties,duct_ft=n*length,
               spacers=n*(math.floor(length/b.spacer_interval_ft)+1),ground_ft=0 if db else length,tape_ft=length,
               pavement_sy=s.pavement_length_ft*(top+b.pavement_extra_width_ft)/9,
               dewatering_ft=None if s.groundwater_depth_ft is None else length if depth>s.groundwater_depth_ft else 0,
               shield_ft=length if depth>=b.protection_depth_ft and s.protection=='box' else 0,
               direct_burial_trenching_ft=length if db else 0)
        q={k:v/s.shares if v is not None else None for k,v in q.items()}
        for k,v in q.items():
            if k not in totals: totals[k]=0.
            totals[k]=None if v is None or totals[k] is None else totals[k]+v
        rows.append(dict(id=s.id,envelope_width_ft=w,envelope_height_ft=h,trench_bottom_ft=bottom,trench_top_ft=top,trench_depth_ft=depth,allocated=q))
    return dict(segments=rows,totals=totals,flags=flags)
