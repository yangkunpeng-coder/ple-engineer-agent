"""Temporary-works catalogue screening. Explicit inputs, not a certified design."""
import itertools
from bisect import bisect_left
from math import ceil, floor, hypot
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool

Pos=Annotated[float,Field(ge=1e-6,le=1e9,allow_inf_nan=False)]
Nonneg=Annotated[float,Field(ge=0,le=1e9,allow_inf_nan=False)]
Coord=Annotated[float,Field(ge=-1e7,le=1e7,allow_inf_nan=False)]
Feet=Annotated[float,Field(ge=0.01,le=1000,allow_inf_nan=False)]
Name=Annotated[str,Field(min_length=1,max_length=80)]
class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')
class Shore(Model):
    id: Name
    extension_ft: Feet
    capacity_lb: Pos
    cost: Nonneg

@tool
def screen_shoring_options(area_sf: Pos, clear_height_ft: Feet, assembly_depth_ft: Nonneg,
                          slab_weight_psf: Nonneg, formwork_psf: Nonneg, live_load_psf: Nonneg,
                          protective_deck_psf: Nonneg, wind_exposed_sf: Nonneg, wind_psf: Nonneg,
                          notional_fraction: Annotated[float,Field(ge=0,le=1,allow_inf_nan=False)],
                          posts: Annotated[list[Shore],Field(min_length=1,max_length=30)],
                          spacings_ft: Annotated[list[Feet],Field(min_length=1,max_length=20)],
                          brace_capacity_lb: Pos, brace_cost: Nonneg,
                          reshore_spacing_ft: Feet | None=None, reshore_unit_cost: Nonneg | None=None,
                          rectangle_width_ft: Feet | None=None, rectangle_length_ft: Feet | None=None) -> dict:
    """Screen square-grid shoring catalogue options by tributary design load, extension and component cost; calculate construction lateral demand and temporary brace count. Area-based post counts are minimum takeoff estimates, not an engineered layout.

    Args:
        area_sf: Supported plan area in square feet.
        clear_height_ft: Lift base to slab soffit, ft.
        assembly_depth_ft: Form assembly thickness deducted from clear height, ft.
        slab_weight_psf: Slab self-weight, lb/sf.
        formwork_psf: Formwork allowance, lb/sf.
        live_load_psf: Construction live load, lb/sf.
        protective_deck_psf: Additional protective deck load, lb/sf; zero if not applicable.
        wind_exposed_sf: Exposed area for construction wind, sf.
        wind_psf: Construction wind pressure, lb/sf.
        notional_fraction: Fraction of total supported vertical load used as lateral demand.
        posts: Candidate shoring posts, IDs, maximum extensions, rated service capacities and unit costs; use only appropriate catalogue components.
        spacings_ft: Allowed square-grid spacings in ft.
        brace_capacity_lb: Applicable design lateral resistance per brace bay in lb (caller must verify load path and resistance basis).
        brace_cost: Cost per brace bay.
        reshore_spacing_ft: Optional separate reshoring grid spacing; does not verify reshore load or removal age.
        reshore_unit_cost: Optional unit price, required if reshoring spacing provided.
        rectangle_width_ft: Optional rectangular slab width for explicit grid count, must be supplied with length and match area within 2%.
        rectangle_length_ft: Optional rectangular slab length. Grid uses ceil(width/spacing)*ceil(length/spacing) tributary cells; actual edge and post layout needs design.

    Returns:
        Load, extension, lateral demand, temporary bracing quantity, reshoring takeoff and cheapest screened candidate; counts and costs are conditional on the supplied load model and catalogue ratings. No final structural certification.
    """
    if clear_height_ft<=assembly_depth_ft:raise ValueError('Form assembly must be shallower than clear height')
    if (reshore_spacing_ft is None)!=(reshore_unit_cost is None):raise ValueError('Supply both reshoring spacing and cost')
    if (rectangle_width_ft is None)!=(rectangle_length_ft is None):raise ValueError('Supply both rectangle dimensions')
    if rectangle_width_ft is not None and rectangle_length_ft is not None and abs(rectangle_width_ft*rectangle_length_ft-area_sf)>.02*area_sf:raise ValueError('Rectangle does not agree with plan area')
    if len({x.id for x in posts})!=len(posts):raise ValueError('Duplicate post ID')
    def count(s):return ceil(area_sf/s**2) if rectangle_width_ft is None or rectangle_length_ft is None else ceil(rectangle_width_ft/s)*ceil(rectangle_length_ft/s)
    q=slab_weight_psf+formwork_psf+live_load_psf+protective_deck_psf; ext=clear_height_ft-assembly_depth_ft
    wind=wind_exposed_sf*wind_psf; notional=q*area_sf*notional_fraction; lateral=max(wind,notional)
    bays=ceil(lateral/brace_capacity_lb); bracing=dict(demand_lb=lateral,wind_lb=wind,notional_lb=notional,braced_bays=bays,capacity_lb=bays*brace_capacity_lb,cost=bays*brace_cost)
    reshore=None if reshore_spacing_ft is None or reshore_unit_cost is None else dict(posts=count(reshore_spacing_ft),cost=count(reshore_spacing_ft)*reshore_unit_cost,capacity_checked=False)
    options=[]; rejected=0
    for p in posts:
        for s in sorted(set(spacings_ft)):
            load=q*s*s
            if p.extension_ft<ext or p.capacity_lb<load:rejected+=1;continue
            n=count(s);options.append(dict(post_type=p.id,spacing_ft=s,posts=n,design_load_per_post_lb=load,capacity_lb=p.capacity_lb,utilization=load/p.capacity_lb,cost=n*p.cost))
    options.sort(key=lambda x:(x['cost'],x['utilization'],x['post_type'],x['spacing_ft']))
    return dict(design_load_psf=q,required_extension_ft=ext,bracing=bracing,reshore=reshore,feasible_count=len(options),rejected_count=rejected,best=options[0] if options else None,options=options[:20],note='Post quantities are minimum tributary takeoffs. Verify layout, stability, base bearing, load transfer, bracing connections and reshoring capacity separately.')

class ScaffoldSystem(Model):
    id: Name
    base_width_ft: Feet
    bay_length_ft: Feet
    lift_height_ft: Feet
    leg_ultimate_lb: Pos
    frame_weight_lb: Nonneg
    frame_cost: Nonneg

@tool
def screen_scaffold_options(face_length_ft: Feet, height_ft: Feet, systems: Annotated[list[ScaffoldSystem],Field(min_length=1,max_length=20)],
                            intended_load_per_bay_lb: Nonneg, capacity_factor: Pos,
                            plank_width_in: Pos, plank_length_ft: Feet, plank_ultimate_lb: Pos,
                            plank_weight_lb: Nonneg, plank_cost: Nonneg, min_platform_width_in: Pos,
                            ratio_limit: Pos, narrow_width_ft: Feet, narrow_tie_interval_ft: Feet,
                            wide_tie_interval_ft: Feet, horizontal_tie_interval_ft: Feet,
                            tie_cost: Nonneg, guardrail_cost: Nonneg, platform_levels: Annotated[int,Field(ge=1,le=50)],
                            loaded_platform_levels: Annotated[int,Field(ge=1,le=50)],
                            bearing_area_per_leg_sf: Pos, allowable_bearing_psf: Pos,
                            front_edge_gap_in: Nonneg, max_front_gap_in: Nonneg,
                            guardrail_height_in: Pos, min_guardrail_height_in: Pos, max_guardrail_height_in: Pos,
                            min_end_overhang_in: Nonneg, max_end_overhang_in: Nonneg,
                            min_overlap_in: Nonneg, end_restraint_confirmed: bool=False,
                            plank_abutment_support_confirmed: bool=False) -> dict:
    """Screen supported scaffold catalogue systems for simplified platform load, leg load, bearing, tie spacing, end overhang and component quantities. Assumes a straight two-leg frame run, uniformly distributed loads, working platforms at caller-selected levels, and guardrails on outer side and ends. Not a qualified scaffold design or complete safety compliance check.

    Args:
        face_length_ft: Length of face served, ft.
        height_ft: Required working height above grade, ft.
        systems: Candidate frames with base width, bay length, lift height, per-leg ultimate resistance, frame weight and cost.
        intended_load_per_bay_lb: Maximum intended live load per bay per loaded platform, lb.
        capacity_factor: Applicable ultimate/live-load factor (own weight accounted separately).
        plank_width_in: Individual plank width, inches.
        plank_length_ft: Individual plank length, ft.
        plank_ultimate_lb: Applicable ultimate load per plank for candidate spans, lb; caller verifies span rating.
        plank_weight_lb: Dead weight per plank, lb.
        plank_cost: Unit plank cost.
        min_platform_width_in: Minimum required platform width, inches.
        ratio_limit: Height/base ratio triggering ties.
        narrow_width_ft: Width boundary for narrow versus wide tie intervals, ft.
        narrow_tie_interval_ft: Maximum vertical tie interval for narrow frames, ft.
        wide_tie_interval_ft: Maximum vertical tie interval for wider frames, ft.
        horizontal_tie_interval_ft: Maximum horizontal tie interval, ft.
        tie_cost: Cost per tie.
        guardrail_cost: Cost per guardrail bay/end.
        platform_levels: Number of planked levels (working and rest platforms), caller selects required levels.
        loaded_platform_levels: Maximum number of simultaneously loaded platform levels.
        bearing_area_per_leg_sf: Effective firm bearing/mudsill area per leg, sf.
        allowable_bearing_psf: Allowable service ground bearing pressure, psf.
        front_edge_gap_in: Actual platform-to-work gap, inches; front guardrails added if exceeding specified limit.
        max_front_gap_in: Gap above which front guardrails are required for this model.
        guardrail_height_in: Selected toprail height, inches.
        min_guardrail_height_in: Governing minimum toprail height, inches.
        max_guardrail_height_in: Governing maximum toprail height, inches.
        min_end_overhang_in: Minimum plank end extension where not restrained, inches.
        max_end_overhang_in: Maximum plank end extension where not separately protected, inches.
        min_overlap_in: Minimum adjacent plank overlap on bearers, inches.
        end_restraint_confirmed: Caller confirms engineered restraint/protection at ends if nominal centered overhang is outside limits.
        plank_abutment_support_confirmed: Caller confirms adequate separate bearing or approved equivalent when planks abut without overlap.

    Returns:
        Candidate quantities, simplified load and geometry checks, cost and rejected reasons. Does not verify manufacturer-specific assembly, access/fall arrest, tie anchor resistance, full decking, uneven loading, sway or actual site bearing.
    """
    if loaded_platform_levels>platform_levels or not min_guardrail_height_in<=guardrail_height_in<=max_guardrail_height_in or min_end_overhang_in>max_end_overhang_in:raise ValueError('Inconsistent platform or guardrail parameters')
    if len({s.id for s in systems})!=len(systems):raise ValueError('Duplicate system ID')
    rows=[]
    for s in systems:
        bays=ceil(face_length_ft/s.bay_length_ft); lifts=ceil(height_ft/s.lift_height_ft); erected=lifts*s.lift_height_ft; frames=(bays+1)*lifts
        reasons=[]
        if lifts>200 or bays>2000:raise ValueError('Scaffold geometric count exceeds screening budget')
        if platform_levels>lifts:reasons.append('platform_levels_exceed_frame_lifts')
        plank_net=plank_ultimate_lb-plank_weight_lb
        if plank_net<=0:reasons.append('plank_dead_weight_exceeds_capacity')
        needed=max(ceil(min_platform_width_in/plank_width_in),ceil(capacity_factor*intended_load_per_bay_lb/max(1e-9,plank_net)))
        width=needed*plank_width_in; cap=needed*plank_ultimate_lb; planks=bays*needed*platform_levels
        if width>s.base_width_ft*12+1e-8:reasons.append('platform_does_not_fit')
        overlap=(plank_length_ft-s.bay_length_ft)*12; overhang=overlap/2
        if overlap < -1e-8:reasons.append('plank_shorter_than_bay')
        elif not end_restraint_confirmed and not min_end_overhang_in<=overhang<=max_end_overhang_in:reasons.append('end_overhang_needs_restraint_or_protection')
        if bays>1 and overlap<min_overlap_in and not plank_abutment_support_confirmed:reasons.append('overlap_or_abutment_not_confirmed')
        # Conservative interior leg: one full bay of uniformly distributed platform load, shared by two legs.
        dead=(lifts*s.frame_weight_lb+platform_levels*needed*plank_weight_lb)/2
        live=loaded_platform_levels*intended_load_per_bay_lb/2
        if dead+capacity_factor*live>s.leg_ultimate_lb:reasons.append('leg_capacity')
        bearing=(dead+live)/bearing_area_per_leg_sf
        if bearing>allowable_bearing_psf:reasons.append('bearing_pressure')
        ties=[]; columns=0
        if erected/s.base_width_ft>ratio_limit:
            target=ratio_limit*s.base_width_ft
            first=max(1,min(lifts,floor(target/s.lift_height_ft+.5))); ties=[first*s.lift_height_ft]
            step=floor((narrow_tie_interval_ft if s.base_width_ft<=narrow_width_ft else wide_tie_interval_ft)/s.lift_height_ft)
            if step<1 and erected-ties[-1]>target:reasons.append('tie_interval_shorter_than_lift')
            elif step>=1:
                while erected-ties[-1]>target:ties.append(min(erected,ties[-1]+step*s.lift_height_ft))
            stride=floor(horizontal_tie_interval_ft/s.bay_length_ft)
            if stride<1:reasons.append('horizontal_tie_interval_shorter_than_bay')
            else:columns=ceil(bays/stride)+1
        front=front_edge_gap_in>max_front_gap_in
        guardrails=(bays*(2 if front else 1)+2)*platform_levels
        nt=columns*len(ties); cost=frames*s.frame_cost+planks*plank_cost+nt*tie_cost+guardrails*guardrail_cost
        rows.append(dict(system=s.id,base_width_ft=s.base_width_ft,bays=bays,frame_lifts=lifts,frames=frames,planks_per_bay=needed,platform_width_in=width,platform_capacity_lb=cap,platform_levels=platform_levels,planks=planks,guardrail_height_in=guardrail_height_in,guardrails=guardrails,height_ft=height_ft,erected_height_ft=erected,height_to_base_ratio=height_ft/s.base_width_ft,erected_height_to_base_ratio=erected/s.base_width_ft,tie_levels_ft=ties,tie_columns=columns,ties=nt,maximum_intended_load_lb=intended_load_per_bay_lb,front_edge_gap_in=front_edge_gap_in,front_edge_guardrail=front,bearing_pressure_psf=bearing,leg_dead_load_lb=dead,leg_live_load_lb=live,leg_factored_load_lb=dead+capacity_factor*live,nominal_end_overhang_in=overhang,cost=cost,passes_screen=not reasons,reasons=reasons))
    rows.sort(key=lambda x:(not x['passes_screen'],x['cost'],x['system']))
    return dict(best=next((x for x in rows if x['passes_screen']),None),option_count=len(rows),options=rows[:8],note='Preliminary screening only; verify full decking, actual loads, manufacturer instructions, tie anchorage, access/rest platforms, fall protection and ground conditions before use.')

class ChartPoint(Model):
    radius_ft: Feet
    capacity_lb: Nonneg
class CranePosition(Model):
    id: Name
    x_ft: Coord
    y_ft: Coord
    max_radius_ft: Feet
    line_distance_ft: Nonneg

@tool
def screen_crane_positions(target_x_ft: Coord,target_y_ft: Coord,pick_weight_lb: Pos,
                           chart: Annotated[list[ChartPoint],Field(min_length=2,max_length=100)],
                           positions: Annotated[list[CranePosition],Field(min_length=1,max_length=30)],
                           minimum_approach_ft: Nonneg, extra_clearance_ft: Nonneg=0) -> dict:
    """Screen crane standing positions against a user-supplied radius/capacity chart and radial exclusion limit for an overhead line. No capacity extrapolation beyond chart maximum; conservative first chart capacity inside minimum radius. Does not replace lift planning or electrical safety controls.

    Args:
        target_x_ft: Load target x coordinate, feet.
        target_y_ft: Load target y coordinate, feet.
        pick_weight_lb: Complete suspended pick weight including rigging as applicable, lb.
        chart: Capacity versus working radius for the actual crane configuration; unique radii, nonincreasing capacities.
        positions: Candidate crane locations, coordinates, maximum working radius and nearest distance to overhead line, feet.
        minimum_approach_ft: Governing minimum approach clearance, supplied from applicable rules and voltage.
        extra_clearance_ft: Additional margin for hook/load envelope, swing or other uncertainty. Caller must verify the entire working envelope.

    Returns:
        Radius, interpolated rated capacity, allowable demarcated radius and feasibility screening for each position, sorted by feasibility then capacity margin. Does not certify actual crane operation.
    """
    points=sorted(chart,key=lambda p:p.radius_ft); radii=[p.radius_ft for p in points]
    if len(set(radii))!=len(radii) or any(b.capacity_lb>a.capacity_lb for a,b in itertools.pairwise(points)):raise ValueError('Chart radii must be unique and capacities nonincreasing')
    if len({p.id for p in positions})!=len(positions):raise ValueError('Duplicate crane position ID')
    rows=[]
    for p in positions:
        r=hypot(p.x_ft-target_x_ft,p.y_ft-target_y_ft); allowed=min(p.max_radius_ft,p.line_distance_ft-minimum_approach_ft-extra_clearance_ft,radii[-1]); cap=None
        if r<=radii[0]:cap=points[0].capacity_lb
        elif r<=radii[-1]:
            j=bisect_left(radii,r);a,b=points[j-1],points[j];cap=a.capacity_lb+(b.capacity_lb-a.capacity_lb)*(r-a.radius_ft)/(b.radius_ft-a.radius_ft)
        rows.append(dict(position=p.id,radius_ft=r,rated_capacity_lb=cap,capacity_margin_lb=None if cap is None else cap-pick_weight_lb,min_approach_ft=minimum_approach_ft,demarcated_radius_ft=max(0,allowed),within_radius=r<=allowed,passes_screen=cap is not None and cap>=pick_weight_lb and r<=allowed))
    rows.sort(key=lambda x:(not x['passes_screen'],-(x['capacity_margin_lb'] if x['capacity_margin_lb'] is not None else -1e12),x['radius_ft'],x['position']))
    return dict(best=next((x for x in rows if x['passes_screen']),None),options=rows,note='Screen only; chart configuration, rigging, load envelope, physical demarcation, line control and lift supervision require confirmation.')
