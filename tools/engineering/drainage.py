"""Bounded, explicit US customary drainage calculations; no project-specific criteria."""
import itertools
import math
from bisect import bisect_right
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

# Bounds keep arithmetic finite even for malformed model-generated inputs.
Elevation = Annotated[float, Field(ge=-1e6, le=1e6, allow_inf_nan=False)]
Nonnegative = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Positive = Annotated[float, Field(ge=1e-9, le=1e9, allow_inf_nan=False)]
ACRE_FT = 43560.0  # cubic feet per acre-foot
G = 9.80665 / 0.3048  # ft/s²


@tool
def check_weir_capacity(crest_elevation_ft: Elevation, berm_elevation_ft: Elevation,
                        design_water_elevation_ft: Elevation, effective_length_ft: Positive,
                        coefficient_us: Positive, required_design_freeboard_ft: Nonnegative,
                        overflow_target_cfs: Nonnegative | None = None,
                        overflow_residual_freeboard_ft: Nonnegative = 0,
                        tailwater_elevation_ft: Elevation | None = None) -> dict | ToolResult:
    """Screen a rectangular free-discharge weir using Q = C L H^1.5, with H approximated by water elevation minus crest (negligible approach velocity head). Keep design-storm freeboard separate from emergency-overflow head. No submerged-flow correction, routing, erosion design or code approval.

    Args:
        crest_elevation_ft: Weir crest elevation in ft, common vertical datum.
        berm_elevation_ft: Lowest controlling non-spillway berm elevation in ft, same datum.
        design_water_elevation_ft: Design-storm water surface elevation in ft, same datum.
        effective_length_ft: Effective weir crest length across flow in ft, after any contraction allowance; not crest dimension along flow.
        coefficient_us: Caller-supplied coefficient C for Q in cfs, L and H in ft (ft^0.5/s), appropriate to crest geometry and free flow. No default or unit conversion.
        required_design_freeboard_ft: Required design-storm water-surface-to-berm freeboard in ft from governing record.
        overflow_target_cfs: Optional independently established emergency overflow flow in cfs. Omit when unknown; do not substitute unrelated inflow or shared outfall cap.
        overflow_residual_freeboard_ft: Required remaining berm freeboard under emergency overflow in ft; zero gives an at-berm theoretical ceiling, not a safe design discharge.
        tailwater_elevation_ft: Optional downstream water elevation in ft. At or above crest, free-discharge assumption is not accepted by this screening tool.

    Returns:
        Design freeboard, crest clearances, maximum screening head, conditional free-flow capacity, required head and effective length for supplied overflow target, and separate geometry and flow checks. Unknown tailwater leaves capacity conditional.
    """
    if berm_elevation_ft <= crest_elevation_ft:
        return ToolResult(False, 'Berm elevation must exceed weir crest elevation')
    freeboard = berm_elevation_ft - design_water_elevation_ft
    crest_margin = crest_elevation_ft - design_water_elevation_ft
    head = max(0.0, berm_elevation_ft - overflow_residual_freeboard_ft - crest_elevation_ft)
    free_flow = tailwater_elevation_ft is None or tailwater_elevation_ft < crest_elevation_ft
    capacity = coefficient_us * effective_length_ft * head**1.5
    required_head = None if overflow_target_cfs is None else (overflow_target_cfs / (coefficient_us * effective_length_ft))**(2/3)
    required_length = (None if overflow_target_cfs is None or head <= 0 or not free_flow
                       else overflow_target_cfs / (coefficient_us * head**1.5))
    return {
        'design_freeboard_ft': freeboard,
        'design_freeboard_meets_input': freeboard >= required_design_freeboard_ft - 1e-9,
        'crest_above_design_water_ft': crest_margin,
        'design_water_at_or_above_crest': crest_margin <= 0,
        'crest_to_berm_ft': berm_elevation_ft - crest_elevation_ft,
        'available_overflow_head_ft': head,
        'overflow_residual_freeboard_possible': berm_elevation_ft - crest_elevation_ft >= overflow_residual_freeboard_ft,
        'tailwater_screen': ('unknown_assume_free' if tailwater_elevation_ft is None else
                             'below_crest' if free_flow else 'at_or_above_crest_free_flow_not_assumed'),
        'conditional_free_flow_capacity_cfs': capacity if free_flow else None,
        'overflow_target_cfs': overflow_target_cfs,
        'conditional_required_head_ft': required_head if free_flow else None,
        'conditional_required_effective_length_ft': required_length,
        'conditional_berm_freeboard_at_target_ft': (berm_elevation_ft - crest_elevation_ft - required_head
                                                     if required_head is not None and free_flow else None),
        'target_within_screened_capacity': (overflow_target_cfs <= capacity + 1e-9 and
                                          berm_elevation_ft - crest_elevation_ft >= overflow_residual_freeboard_ft
                                          if overflow_target_cfs is not None and free_flow else None),
        'note': 'Conditional screening only; verify coefficient, approach head, submergence, emergency design hydrograph and erosion protection independently.'
    }


class StageArea(BaseModel):
    model_config = ConfigDict(extra='forbid')
    elevation_ft: Elevation = Field(description='Contour elevation in ft, common datum')
    area_sqft: Nonnegative = Field(description='Horizontal inundated area in square feet')
    reported_storage_acft: Nonnegative | None = Field(default=None, description='Optional cumulative volume printed in the source, in acre-ft from first elevation')


@tool
def calculate_stage_storage(contours: Annotated[list[StageArea], Field(min_length=2, max_length=100)],
                            query_elevations_ft: Annotated[list[Elevation], Field(max_length=20)] | None = None,
                            reported_tolerance_acft: Nonnegative = 0.01) -> dict | ToolResult:
    """Recompute cumulative detention storage by average-end-area integration of elevation/area contours. Compare published cumulative volumes without silently replacing them. Assume linear area variation between contours; no extrapolation or storm routing.

    Args:
        contours: Two to 100 contour records, with unique elevations and nondecreasing horizontal inundated areas. Volume is zero at the lowest input elevation.
        query_elevations_ft: Optional intermediate elevations in ft within the provided range; integrate the partial interval rather than interpolate volume linearly.
        reported_tolerance_acft: Absolute discrepancy tolerance in acre-ft for comparisons with source-reported cumulative storage.

    Returns:
        Stage-by-stage incremental and cumulative storage in acre-ft, reported minus computed differences, discrepancy count and optional query volumes.
    """
    rows = sorted(contours, key=lambda r: r.elevation_ft)
    levels = [r.elevation_ft for r in rows]
    if len(set(levels)) != len(levels):
        return ToolResult(False, 'Contour elevations must be unique')
    if any(b.area_sqft < a.area_sqft for a,b in itertools.pairwise(rows)):
        return ToolResult(False, 'Inundated contour areas must be nondecreasing')
    if any(not levels[0] <= z <= levels[-1] for z in query_elevations_ft or []):
        return ToolResult(False, 'Query elevations must be inside the contour range; no extrapolation')
    increments = [0.0] + [(b.elevation_ft-a.elevation_ft)*(a.area_sqft+b.area_sqft)/2/ACRE_FT
                           for a,b in itertools.pairwise(rows)]
    volumes = [math.fsum(increments[:i+1]) for i in range(len(rows))]
    result = []
    for r, dv, v in zip(rows,increments,volumes, strict=True):
        delta = None if r.reported_storage_acft is None else r.reported_storage_acft - v
        result.append({'elevation_ft':r.elevation_ft, 'area_sqft':r.area_sqft,
                       'incremental_storage_acft':dv, 'cumulative_storage_acft':v,
                       'reported_storage_acft':r.reported_storage_acft,
                       'reported_minus_computed_acft':delta,
                       'within_tolerance':None if delta is None else abs(delta) <= reported_tolerance_acft + 1e-12})
    queries = []
    for z in query_elevations_ft or []:
        i = bisect_right(levels,z)-1
        a = rows[i]
        if i == len(rows)-1 or z == levels[i]:
            area, v = a.area_sqft, volumes[i]
        else:
            b = rows[i+1]
            dz = z-a.elevation_ft
            area = a.area_sqft+(b.area_sqft-a.area_sqft)*dz/(b.elevation_ft-a.elevation_ft)
            v = volumes[i]+dz*(a.area_sqft+area)/2/ACRE_FT
        queries.append({'elevation_ft':z,'area_sqft':area,'storage_acft':v})
    return {'stages':result,'queries':queries,'discrepancy_count':sum(r['within_tolerance'] is False for r in result),
            'reported_comparison_count':sum(r['within_tolerance'] is not None for r in result),
            'method':'average-end-area, 43560 ft³/ac-ft, no intermediate rounding'}


class HydrographSample(BaseModel):
    model_config = ConfigDict(extra='forbid')
    time_h: Nonnegative = Field(description='Elapsed time in hours; strictly increasing in input order')
    inflow_cfs: Nonnegative = Field(description='Inflow in cubic feet per second')
    outflow_cfs: Nonnegative = Field(description='Outflow in cubic feet per second')


@tool
def check_hydrograph_storage(samples: Annotated[list[HydrographSample], Field(min_length=2,max_length=500)],
                             initial_storage_acft: Nonnegative = 0,
                             sample_method: Literal['instantaneous_trapezoid','interval_end_mean'] = 'instantaneous_trapezoid',
                             available_storage_acft: Nonnegative | None = None,
                             detail_limit: Annotated[int, Field(ge=0,le=100)] = 20) -> dict | ToolResult:
    """Audit a supplied inflow/outflow hydrograph by conservation of volume. Compute peak storage and compare against optional available capacity. Does not solve outlet rating or level-pool routing; negative computed storage indicates inconsistent inputs, not zero-clamped storage.

    Args:
        samples: Ordered flow/time records, strictly increasing time in hours and flows in cfs. Maximum 500 points.
        initial_storage_acft: Storage in acre-ft at the first time sample.
        sample_method: instantaneous_trapezoid for linear flow between timestamps; interval_end_mean when each later record gives mean flow for the preceding interval (first flow ignored).
        available_storage_acft: Optional available storage in acre-ft above the same datum as initial storage.
        detail_limit: Maximum number of interval detail rows returned; summary always uses all samples.

    Returns:
        Total inflow and outflow in acre-ft, final/peak/minimum computed storage (including interior extrema for linear net flow), peak time, optional capacity margin and negative storage flag.
    """
    if any(b.time_h <= a.time_h for a,b in itertools.pairwise(samples)):
        return ToolResult(False, 'Sample times must be strictly increasing in input order')
    volume = initial_storage_acft
    peak = minimum = volume
    peak_time = samples[0].time_h
    inflows, outflows, details = [], [], []
    for a,b in itertools.pairwise(samples):
        dt = b.time_h-a.time_h
        scale = dt*3600/ACRE_FT
        if sample_method == 'instantaneous_trapezoid':
            vin = (a.inflow_cfs+b.inflow_cfs)/2*scale
            vout = (a.outflow_cfs+b.outflow_cfs)/2*scale
            n0,n1 = a.inflow_cfs-a.outflow_cfs,b.inflow_cfs-b.outflow_cfs
            if n0*n1 < 0:
                f = -n0/(n1-n0)
                extremum = volume + scale*(n0*f+(n1-n0)*f*f/2)
                if extremum > peak:
                    peak,peak_time = extremum,a.time_h+dt*f
                minimum = min(minimum,extremum)
        else:
            vin,vout = b.inflow_cfs*scale,b.outflow_cfs*scale
        inflows.append(vin); outflows.append(vout)
        volume += vin-vout
        if volume > peak:
            peak,peak_time = volume,b.time_h
        minimum = min(minimum,volume)
        if len(details) < detail_limit:
            details.append({'end_time_h':b.time_h,'inflow_acft':vin,'outflow_acft':vout,'storage_acft':volume})
    margin = None if available_storage_acft is None else available_storage_acft-peak
    return {'total_inflow_acft':math.fsum(inflows),'total_outflow_acft':math.fsum(outflows),
            'final_storage_acft':volume,'peak_storage_acft':peak,'peak_time_h':peak_time,
            'minimum_storage_acft':minimum,'negative_storage_detected':minimum < -1e-9,
            'capacity_margin_acft':margin,'within_supplied_capacity':None if margin is None else margin >= -1e-9,
            'sample_method':sample_method,'interval_count':len(samples)-1,'interval_details':details,
            'details_truncated':len(details)<len(samples)-1,
            'note':'Mass balance audit of prescribed flows only, not a routed prediction.'}


@tool
def calculate_open_channel(flow_cfs: Nonnegative, bottom_width_ft: Nonnegative,
                           side_slope_h_to_v: Nonnegative, bed_slope_ft_per_ft: Positive,
                           manning_n: Positive, maximum_depth_ft: Positive,
                           required_freeboard_ft: Nonnegative = 0,
                           allowable_velocity_fps: Positive | None = None,
                           allowable_shear_psf: Positive | None = None,
                           water_unit_weight_pcf: Positive = 62.4) -> dict | ToolResult:
    """Screen a straight prismatic trapezoidal (including rectangular or triangular) open channel with steady uniform Manning flow in US customary units. Solve normal depth by at most 80 bisection steps within supplied bank depth. No backwater, hydraulic jump, local scour or riprap sizing.

    Args:
        flow_cfs: Steady design flow in cubic feet per second.
        bottom_width_ft: Flat bottom width in ft (zero for a triangular section).
        side_slope_h_to_v: Equal side slopes as horizontal to vertical ratio, zero for rectangular vertical sides.
        bed_slope_ft_per_ft: Positive longitudinal energy slope approximated by bed slope, ft/ft (not percent).
        manning_n: Caller-supplied Manning roughness coefficient for wetted channel.
        maximum_depth_ft: Physical bank depth in ft measured from invert, not water depth.
        required_freeboard_ft: Required vertical margin below bank in ft from governing criteria.
        allowable_velocity_fps: Optional caller-supplied maximum mean velocity in ft/s.
        allowable_shear_psf: Optional caller-supplied maximum mean boundary shear in lb/ft².
        water_unit_weight_pcf: Water unit weight in lb/ft³; default 62.4 for fresh water.

    Returns:
        Capacity at bank and allowed freeboard, normal depth if within physical bank, velocity, hydraulic radius, Froude number, mean shear and separate caller-defined checks. No extrapolation if flow exceeds bank capacity.
    """
    if bottom_width_ft == 0 and side_slope_h_to_v == 0:
        return ToolResult(False,'Channel must have positive bottom width or side slope')
    if required_freeboard_ft > maximum_depth_ft:
        return ToolResult(False,'Required freeboard exceeds physical bank depth')
    b,z = bottom_width_ft,side_slope_h_to_v
    def section(y):
        area = y*(b+z*y)
        top = b+2*z*y
        perimeter = b+2*y*math.hypot(1,z)
        radius = area/perimeter if perimeter else 0
        q = 1.486/manning_n*area*radius**(2/3)*math.sqrt(bed_slope_ft_per_ft)
        return area,top,radius,q
    bank_capacity = section(maximum_depth_ft)[3]
    allowed_capacity = section(maximum_depth_ft-required_freeboard_ft)[3]
    result = {'bank_capacity_cfs':bank_capacity,'capacity_with_required_freeboard_cfs':allowed_capacity,
              'within_bank_capacity':flow_cfs<=bank_capacity,
              'within_required_freeboard_capacity':flow_cfs<=allowed_capacity,
              'normal_depth_ft':None,'velocity_fps':None,'froude_number':None,
              'mean_boundary_shear_psf':None,'hydraulic_radius_ft':None,'remaining_freeboard_ft':None,
              'velocity_meets_input':None,'shear_meets_input':None,
              'note':'Uniform-flow screening only; average shear is not maximum local shear or apron erosion design.'}
    if flow_cfs > bank_capacity:
        return result
    lo,hi=0.0,maximum_depth_ft
    if flow_cfs == 0:
        depth=0.0
    else:
        for _ in range(80):
            mid=(lo+hi)/2
            if section(mid)[3] < flow_cfs:
                lo=mid
            else:
                hi=mid
        depth=(lo+hi)/2
    area,top,radius,_=section(depth)
    velocity=flow_cfs/area if area else 0.0
    froude=velocity/math.sqrt(G*area/top) if area and top else None
    shear=water_unit_weight_pcf*radius*bed_slope_ft_per_ft
    result.update(normal_depth_ft=depth,velocity_fps=velocity,froude_number=froude,
                  mean_boundary_shear_psf=shear,hydraulic_radius_ft=radius,
                  remaining_freeboard_ft=maximum_depth_ft-depth,
                  velocity_meets_input=None if allowable_velocity_fps is None else velocity<=allowable_velocity_fps,
                  shear_meets_input=None if allowable_shear_psf is None else shear<=allowable_shear_psf)
    return result
