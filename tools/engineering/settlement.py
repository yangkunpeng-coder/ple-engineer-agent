"""Bounded geotechnical settlement arithmetic, without implicit design approval."""
import itertools
from datetime import date
from math import fsum, log10, log1p, pi, log, sqrt, exp
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool

Pos = Annotated[float, Field(allow_inf_nan=False, ge=1e-12, le=1e12)]
Nonneg = Annotated[float, Field(allow_inf_nan=False, ge=0, le=1e12)]
Index = Annotated[float, Field(allow_inf_nan=False, ge=0, le=10)]
Label = Annotated[str, Field(min_length=1, max_length=80)]


class ClayLayer(BaseModel):
    model_config = ConfigDict(extra='forbid')
    layer_id: Label
    thickness: Pos = Field(description='Compressible thickness in selected length unit')
    initial_effective_stress: Pos = Field(description='Initial vertical effective stress at representative depth')
    stress_increase: Nonneg = Field(description='Net long-term effective stress increment in same stress units')
    compression_index: Index = Field(description='Cc, base-10 virgin compression index')
    initial_void_ratio: Index = Field(description='Initial void ratio e0')
    preconsolidation_stress: Pos | None = Field(default=None, description='Prior maximum effective stress, required for stress-history method')
    recompression_index: Index | None = Field(default=None, description='Cr, required for stress-history method')


@tool
def calculate_primary_settlement(layers: Annotated[list[ClayLayer], Field(min_length=1,max_length=30)],
                                 length_unit: Literal['ft','m','in','mm'],
                                 stress_unit: Label,
                                 method: Literal['normally_consolidated','stress_history'],
                                 immediate_settlement: Nonneg | None = None,
                                 total_settlement_limit: Pos | None = None) -> dict:
    """Calculate one-dimensional primary consolidation by layer using base-10 compression indices. Select the normally consolidated approximation only if justified by the governing record, or explicitly use the recompression/virgin stress-history model. Separately report immediate and primary settlement. No differential settlement, creep, bearing or approval conclusion is inferred.

    Args:
        layers: One to thirty nonoverlapping clay sublayers of a single settlement location; provide representative initial effective stress, stress increment, thickness, Cc and e0. Stress-history method additionally needs preconsolidation stress and Cr.
        length_unit: Layer thickness unit; results and immediate settlement and limit use inches for ft/in or millimetres for m/mm.
        stress_unit: Common effective stress unit for every layer; no stress conversion is performed.
        method: normally_consolidated applies Cc to full increment; stress_history splits the log stress ratio at preconsolidation pressure. Use only the specified design basis.
        immediate_settlement: Independent immediate settlement at the same location, in inches (ft/in) or mm (m/mm); omit if unknown, never silently assume zero.
        total_settlement_limit: Applicable positive total settlement limit, in same output units as immediate settlement. Omit if not established.

    Returns:
        Layer stress ratios, OCR if available, recompression and virgin components, primary sum, total if immediate is supplied, and conditional numeric limit checks. Unknown total is not treated as passing.
    """
    if len({l.layer_id for l in layers}) != len(layers):
        raise ValueError('Layer IDs must be unique')
    scale, out_unit = {'ft':(12,'in'),'in':(1,'in'),'m':(1000,'mm'),'mm':(1,'mm')}[length_unit]
    rows = []
    for l in layers:
        p, delta, pc, cr = l.initial_effective_stress, l.stress_increase, l.preconsolidation_stress, l.recompression_index
        final = p + delta
        factor = l.thickness * scale / (1+l.initial_void_ratio)
        if cr is not None and cr > l.compression_index:
            raise ValueError('Recompression index must not exceed compression index')
        r = 0.0
        if method == 'normally_consolidated':
            v = factor*l.compression_index*log1p(delta/p)/log(10)
        else:
            if pc is None or cr is None or pc < p:
                raise ValueError('Stress-history method requires Cr and preconsolidation stress >= initial effective stress')
            recompression_delta = min(delta, pc-p)
            r = factor*cr*log1p(recompression_delta/p)/log(10)
            v = factor*l.compression_index*log1p((delta-recompression_delta)/(p+recompression_delta))/log(10)
        rows.append(dict(layer_id=l.layer_id, initial_stress=p, final_stress=final, stress_ratio=final/p,
                         OCR=None if pc is None else pc/p, recompression=r, virgin=v, primary=r+v))
    primary = fsum(r['primary'] for r in rows)
    total = None if immediate_settlement is None else fsum([primary,immediate_settlement])
    return dict(method=method, stress_unit=stress_unit, settlement_unit=out_unit, layers=rows,
                primary_settlement=primary, immediate_settlement=immediate_settlement,total_settlement=total,
                total_settlement_limit=total_settlement_limit,
                primary_alone_exceeds_limit=None if total_settlement_limit is None else primary>total_settlement_limit,
                total_within_limit=None if total is None or total_settlement_limit is None else total<=total_settlement_limit,
                scope='primary compression only; no secondary compression or differential inference')


@tool
def estimate_consolidation_time(thickness: Pos, length_unit: Literal['ft','m','in','mm'],
                                cv: Pos, cv_unit: Literal['cm2/s','m2/s','ft2/day','m2/day'],
                                drainage: Literal['single','double'],
                                target_percent: Annotated[list[Annotated[float,Field(allow_inf_nan=False,ge=1,le=99.9)]],Field(min_length=1,max_length=12)],
                                elapsed_days: Nonneg | None = None) -> dict:
    """Estimate Terzaghi one-dimensional average degree-of-consolidation times for a homogeneous layer under instantaneous constant load. Convert cv explicitly, use Hdr=H or H/2, and standard approximate Tv(U) relations. Do not use elapsed time as proof of settlement completion under staged loading.

    Args:
        thickness: Full compressible layer thickness, not drainage path.
        length_unit: Unit of full layer thickness.
        cv: Positive coefficient of consolidation.
        cv_unit: Unit of cv; converted to m²/day before calculating time.
        drainage: single for one draining face, double for two draining faces.
        target_percent: Desired average primary consolidation percentages, 1 to 99.9 inclusive.
        elapsed_days: Optional elapsed days from instantaneous loading; returns model-average degree, not observed settlement.

    Returns:
        Drainage path, cv in m²/day and ft²/day, time factor and days/years for each target, optional model-average degree at elapsed time. Assumptions and approximate method stated.
    """
    h = thickness*{'ft':.3048,'m':1,'in':.0254,'mm':.001}[length_unit]
    cv_m = cv*{'cm2/s':8.64,'m2/s':86400,'ft2/day':.3048**2,'m2/day':1}[cv_unit]
    hd = h/(2 if drainage=='double' else 1)
    scale = hd**2/cv_m
    def tv(u: float) -> float:
        return pi/4*u*u if u<=.60 else -0.933*log10(1-u)-0.085
    rows = [dict(percent=p,time_factor=tv(p/100),days=tv(p/100)*scale,years=tv(p/100)*scale/365.25) for p in target_percent]
    degree = None
    if elapsed_days is not None:
        t = elapsed_days/scale
        # Exact series for uniform initial excess pore pressure; early-time asymptote avoids slow convergence.
        if t < .05:
            degree = 100*2*sqrt(t/pi)
        else:
            degree = 100*(1-8/pi**2*fsum(exp(-((2*n+1)**2)*pi**2*t/4)/(2*n+1)**2 for n in range(32)))
        degree = min(100,max(0,degree))
    return dict(drainage=drainage,drainage_path_m=hd,drainage_path_ft=hd/.3048,cv_m2_day=cv_m,
                cv_ft2_day=cv_m/.3048**2,targets=rows,elapsed_days=elapsed_days,model_degree_percent=degree,
                method='Tv=pi*U²/4 (U<=0.60), otherwise -0.933*log10(1-U)-0.085; elapsed degree from series/early asymptote',
                assumptions='homogeneous layer, constant cv, instantaneous constant load, uniform initial excess pore pressure; not a staged-load forecast')


class StrainLayer(BaseModel):
    model_config = ConfigDict(extra='forbid')
    thickness: Pos = Field(description='Sublayer thickness in length_unit')
    influence_factor: Annotated[float, Field(allow_inf_nan=False, ge=0, le=10)] = Field(description='Given strain influence factor Iz')
    modulus: Pos = Field(description='Sublayer modulus in same stress units as net pressure')


@tool
def calculate_strain_settlement(layers: Annotated[list[StrainLayer],Field(min_length=1,max_length=60)],
                                net_pressure: Nonneg, stress_unit: Label,
                                length_unit: Literal['ft','m','in','mm'],
                                correction_c1: Annotated[float,Field(allow_inf_nan=False,gt=0,le=10)],
                                correction_c2: Annotated[float,Field(allow_inf_nan=False,gt=0,le=10)]) -> dict:
    """Reproduce a supplied Schmertmann-type strain-influence integration: S=C1*C2*q*sum(Iz*dz/Es). Influence factors, moduli and correction factors must come from a justified design basis; no automatic choice of soil model or influence depth.

    Args:
        layers: Ordered sublayers with thickness, influence factor Iz, and modulus Es, at most 60.
        net_pressure: Net service pressure in same stress units as every modulus.
        stress_unit: Common pressure and modulus unit; convert mixed units before calling.
        length_unit: Sublayer thickness unit; output in inches for ft/in and millimetres for m/mm.
        correction_c1: Supplied embedment correction factor.
        correction_c2: Supplied time correction factor.

    Returns:
        Layer contributions, total influence integral and computed settlement in input and output length units. This calculation alone does not establish long-term serviceability.
    """
    scale, out_unit = {'ft':(12,'in'),'in':(1,'in'),'m':(1000,'mm'),'mm':(1,'mm')}[length_unit]
    terms = [l.influence_factor*l.thickness/l.modulus for l in layers]
    result = correction_c1*correction_c2*net_pressure*fsum(terms)
    return dict(stress_unit=stress_unit,length_unit=length_unit,settlement_unit=out_unit,
                influence_integral=fsum(terms),layer_terms=terms,total_depth=fsum(l.thickness for l in layers),
                settlement_input_unit=result,settlement=result*scale,
                scope='supplied strain influence integration only; not primary consolidation')


class SurveyRound(BaseModel):
    model_config = ConfigDict(extra='forbid')
    reading_date: Annotated[str,Field(pattern=r'^\d{4}-\d{2}-\d{2}$')]
    readings: Annotated[dict[Label,Annotated[float,Field(allow_inf_nan=False,ge=-1e9,le=1e9)]],Field(min_length=1,max_length=64)]


@tool
def summarize_settlement_monitoring(rounds: Annotated[list[SurveyRound],Field(min_length=3,max_length=200)],
                                    unit: Literal['in','mm','ft','m'],
                                    downward_sign: Literal['negative','positive'],
                                    window_intervals: Annotated[int,Field(ge=1,le=20)] = 3,
                                    rate_tolerance: Nonneg = 0) -> dict:
    """Summarize observed cumulative settlement and interval rates using actual dates. Normalize downward motion to positive and compare equal-count, non-overlapping initial and recent windows for the latest worst downward point. No future projection, stabilization guarantee or adjacent-footing inference.

    Args:
        rounds: Chronological ISO dates with cumulative readings relative to a common baseline, same set of point IDs in every round (max 64 points and 200 rounds).
        unit: Common displacement unit, used also for reported rates per day.
        downward_sign: Whether downward motion is negative or positive in the original survey records.
        window_intervals: Number of intervals in each of initial and recent comparison windows; require at least twice this many intervals.
        rate_tolerance: Absolute difference in downward rate per day below or equal to which the tool labels the comparison unchanged; caller supplies appropriate survey resolution criterion.

    Returns:
        Latest worst downward point(s), latest spread across all measured points (not adjacent differential), latest per-point displacement, initial/recent window rates and recent interval history for the governing point. Rate comparison describes observations only.
    """
    if len(rounds)-1 < 2*window_intervals:
        raise ValueError('Need two nonoverlapping rate windows')
    dates=[date.fromisoformat(r.reading_date) for r in rounds]
    if any(b<=a for a,b in itertools.pairwise(dates)):
        raise ValueError('Dates must be strictly increasing')
    points=sorted(rounds[0].readings)
    if any(set(r.readings)!=set(points) for r in rounds):
        raise ValueError('Point IDs must be consistent across all rounds')
    sign=-1 if downward_sign=='negative' else 1
    latest={p:sign*rounds[-1].readings[p] for p in points}
    worst=max(latest.values())
    worst_points=[p for p in points if latest[p]==worst]
    p=worst_points[0]
    def rate(a: int,b: int) -> float:
        return sign*(rounds[b].readings[p]-rounds[a].readings[p])/(dates[b]-dates[a]).days
    early=rate(0,window_intervals)
    recent=rate(len(rounds)-1-window_intervals,len(rounds)-1)
    diff=recent-early
    history=[dict(start=dates[i-1].isoformat(),end=dates[i].isoformat(),days=(dates[i]-dates[i-1]).days,
                  downward_rate_per_day=rate(i-1,i)) for i in range(max(1,len(rounds)-20),len(rounds))]
    return dict(unit=unit,rate_unit=unit+'/day',round_count=len(rounds),point_count=len(points),
                first_date=dates[0].isoformat(),latest_date=dates[-1].isoformat(),latest_downward=latest,
                worst_downward_points=worst_points,worst_downward_value=worst,all_point_spread=worst-min(latest.values()),
                rate_point=p,initial_rate_per_day=early,recent_rate_per_day=recent,rate_change_per_day=diff,
                rate_comparison='increasing' if diff>rate_tolerance else 'decreasing' if diff< -rate_tolerance else 'unchanged_within_tolerance',
                latest_interval_rate_per_day=rate(len(rounds)-2,len(rounds)-1),recent_intervals=history,
                scope='observed rates; not a proof of stabilization, forecast, or adjacent differential')
