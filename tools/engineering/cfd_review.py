"""Bounded engineering checks for periodic flow, LES and solver cost; no CFD solver."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Positive = Annotated[float, Field(ge=1e-9, le=1e12, allow_inf_nan=False)]
Nonnegative = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]
Fraction = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


def _d(x):
    return Decimal(str(x))


@tool
def derive_plume_time_controls(diameter_m: Positive, frequency_coefficient: Positive,
                               samples_per_period: Annotated[int, Field(ge=2, le=10000)],
                               minimum_periods: Annotated[int, Field(ge=1, le=10000)],
                               startup_seconds: Nonnegative | None = None,
                               observed_period_s: Positive | None = None,
                               observed_frequency_hz: Positive | None = None,
                               write_decimal_places: Annotated[int, Field(ge=0, le=9)] = 4,
                               end_decimal_places: Annotated[int, Field(ge=0, le=9)] = 2) -> dict | ToolResult:
    """Apply the caller-supplied empirical plume frequency law f = C/sqrt(D), and calculate bounded transient sampling controls. Do not infer a physical period from steady iteration numbers or treat this correlation as proof of convergence. Use an independently reported or measured physical oscillation period/frequency, not an iteration interval.

    Args:
        diameter_m: Physical characteristic source diameter in metres, not heat-release-based D-star.
        frequency_coefficient: Coefficient C of the governing f = C/sqrt(D) correlation, in Hz times sqrt(m).
        samples_per_period: Required minimum samples per oscillation period.
        minimum_periods: Required number of physical periods in the statistics window.
        startup_seconds: Known elapsed physical startup duration from time zero; null means not established, so only the post-startup duration is determined.
        observed_period_s: Independently measured or reported physical oscillation period in seconds; mutually exclusive with observed_frequency_hz.
        observed_frequency_hz: Independently measured or reported physical oscillation frequency in Hz; mutually exclusive with observed_period_s.
        write_decimal_places: Decimal places for the actual write interval, rounded down to preserve the sampling requirement.
        end_decimal_places: Decimal places for the minimum duration/end time, rounded up to preserve the required window.

    Returns:
        Expected frequency and period, observed comparison with signed and absolute percentage differences, exact maximum write interval, conservative rounded write interval, minimum statistical duration and conditional end time. No solver or steady-state acceptance conclusion.
    """
    if observed_period_s is not None and observed_frequency_hz is not None:
        return ToolResult(False, 'Supply either observed period or observed frequency, not both')
    f = _d(frequency_coefficient) / _d(diameter_m).sqrt()
    t = 1/f
    maximum = t/samples_per_period
    interval = maximum.quantize(Decimal(1).scaleb(-write_decimal_places), rounding=ROUND_FLOOR)
    if interval <= 0:
        return ToolResult(False, 'Write precision too coarse for a positive compliant interval')
    duration = t*minimum_periods
    quantum = Decimal(1).scaleb(-end_decimal_places)
    end = None if startup_seconds is None else (duration+_d(startup_seconds)).quantize(quantum, rounding=ROUND_CEILING)
    obs_f = (1/_d(observed_period_s) if observed_period_s is not None else
             _d(observed_frequency_hz) if observed_frequency_hz is not None else None)
    obs_t = None if obs_f is None else 1/obs_f
    fd = None if obs_f is None else float(100*(obs_f-f)/f)
    td = None if obs_t is None else float(100*(obs_t-t)/t)
    return dict(expected_frequency_hz=float(f), expected_period_s=float(t),
                observed_frequency_hz=None if obs_f is None else float(obs_f), observed_period_s=None if obs_t is None else float(obs_t),
                frequency_signed_difference_percent=fd, frequency_absolute_difference_percent=None if fd is None else abs(fd),
                period_signed_difference_percent=td, period_absolute_difference_percent=None if td is None else abs(td),
                maximum_write_interval_s=float(maximum), write_interval_s=float(interval),
                samples_per_period_at_interval=float(t/interval), minimum_statistics_duration_s=float(duration),
                rounded_minimum_statistics_duration_s=float(duration.quantize(quantum, rounding=ROUND_CEILING)),
                startup_seconds=startup_seconds, minimum_end_time_s=None if end is None else float(end),
                status='startup_unconfirmed' if end is None else 'conditional_on_supplied_startup_duration')


class LESGrid(BaseModel):
    model_config = ConfigDict(extra='forbid')
    grid_id: Annotated[str, Field(min_length=1, max_length=80)]
    cell_size_m: Positive
    cell_count: Annotated[int, Field(ge=1, le=10**12)] | None = None
    resolved_tke_fraction: Fraction | None = None
    tke_window_periods: Nonnegative | None = None
    probe_in_region: bool | None = None
    tke_stationarity_confirmed: bool | None = None
    cell_size_representative: bool | None = None


@tool
def assess_les_resolution(heat_release_w: Positive, ambient_density_kg_m3: Positive,
                          specific_heat_j_kg_k: Positive, ambient_temperature_k: Positive,
                          gravity_m_s2: Positive, grids: Annotated[list[LESGrid], Field(min_length=1, max_length=30)],
                          resolution_min: Positive, resolution_max: Positive,
                          minimum_resolved_tke_fraction: Fraction,
                          minimum_tke_window_periods: Nonnegative) -> dict | ToolResult:
    """Calculate heat-release-based plume diameter D-star and LES resolution criteria using caller-supplied limits. Distinguish numerical TKE fraction from evidence of an adequate averaging window and probe location. Do not apply Richardson/GCI to LES or treat resolution as physical validation or a new-run acceptance.

    Args:
        heat_release_w: Total heat release rate in watts, not fireline intensity per metre.
        ambient_density_kg_m3: Reference ambient density in kg/m3.
        specific_heat_j_kg_k: Reference heat capacity in J/(kg K), not kJ/(kg K).
        ambient_temperature_k: Absolute reference temperature in kelvin.
        gravity_m_s2: Gravity in m/s2.
        grids: Grid identifiers, representative ROI cell sizes, optional cell counts, TKE fractions, averaging window in periods, confirmed probe location in ROI, confirmed statistical stationarity of the TKE window and whether the given cell size represents the ROI. Null evidence flags mean unconfirmed, not pass.
        resolution_min: Inclusive lower D-star/dx bound from governing standard.
        resolution_max: Inclusive upper D-star/dx bound from governing standard.
        minimum_resolved_tke_fraction: Required fraction between zero and one.
        minimum_tke_window_periods: Caller-supplied minimum averaging duration measured in periods.

    Returns:
        D-star in metres, per-grid dimensionless resolution and TKE margins, individual numeric and evidence checks, conditional status. Not a CFD simulation or validation result.
    """
    if resolution_min > resolution_max or len({g.grid_id for g in grids}) != len(grids):
        return ToolResult(False, 'Invalid resolution band or duplicate grid IDs')
    diameter = (heat_release_w/(ambient_density_kg_m3*specific_heat_j_kg_k*ambient_temperature_k*math.sqrt(gravity_m_s2)))**0.4
    rows = []
    for g in grids:
        ratio = diameter/g.cell_size_m
        plume = resolution_min <= ratio <= resolution_max
        numeric = None if g.resolved_tke_fraction is None else g.resolved_tke_fraction >= minimum_resolved_tke_fraction
        window = None if g.tke_window_periods is None else g.tke_window_periods >= minimum_tke_window_periods
        # False evidence must not be masked by missing evidence; numeric pass alone is insufficient.
        checks = (numeric, window, g.probe_in_region, g.tke_stationarity_confirmed)
        tke = False if False in checks else None if None in checks else True
        plume_evidence = False if not plume or g.cell_size_representative is False else g.cell_size_representative
        rows.append(dict(grid_id=g.grid_id, cell_size_m=g.cell_size_m, cell_count=g.cell_count,
                         resolution_index=ratio, resolution_numeric_pass=plume,
                         cell_size_representative=g.cell_size_representative, resolution_evidence_pass=plume_evidence,
                         lower_margin=ratio-resolution_min, upper_margin=resolution_max-ratio,
                         resolved_tke_fraction=g.resolved_tke_fraction,
                         tke_margin_percentage_points=None if g.resolved_tke_fraction is None else float((_d(g.resolved_tke_fraction)-_d(minimum_resolved_tke_fraction))*100),
                         tke_numeric_pass=numeric, tke_window_pass=window, probe_in_region=g.probe_in_region,
                         tke_stationarity_confirmed=g.tke_stationarity_confirmed,
                         tke_evidence_pass=tke, either_criterion_supported=plume_evidence is True or tke is True,
                         both_criteria_supported=plume_evidence is True and tke is True))
    return dict(characteristic_plume_diameter_m=diameter, grids=rows,
                note='Resolution evidence only; does not establish mesh quality, geometry identity, time-step verification or physical validation. Confirm stationarity independently from window duration, and representative ROI cell size independently from background size. Either/both evidence flags do not determine the governing acceptance policy or reviewer release decision. GCI is not applicable to LES under this verification approach.')


class BasisCondition(BaseModel):
    model_config = ConfigDict(extra='forbid')
    condition: Annotated[str, Field(min_length=1, max_length=160)]
    status: Literal['met', 'not_met', 'unknown']


@tool
def project_solver_wallclock(simulated_duration_s: Positive, case_count: Annotated[int, Field(ge=1, le=10000)],
                             basis_simulated_duration_s: Positive, basis_wall_seconds: Positive,
                             conditions: Annotated[list[BasisCondition], Field(min_length=1, max_length=30)],
                             basis_step_count: Annotated[int, Field(ge=1, le=10**12)] | None = None,
                             max_delta_t_s: Positive | None = None,
                             velocity_m_s: Positive | None = None, local_cell_size_m: Positive | None = None,
                             max_courant: Positive | None = None,
                             previous_wall_seconds: Nonnegative | None = None) -> dict | ToolResult:
    """Linearly scale an explicitly supplied solver wall-clock projection basis and expose its conditional applicability. A scalar Courant estimate U*dt/dx is a screening calculation, not the actual maximum face-flux Courant number. This tool does not run CFD, predict I/O or certify actual runtime.

    Args:
        simulated_duration_s: Physical simulated duration of one authorized case, seconds including any known startup.
        case_count: Number of cases, reported as sum of solver wall times, not concurrent calendar makespan.
        basis_simulated_duration_s: Physical simulated duration covered by the reference projection, seconds.
        basis_wall_seconds: Reference solver wall time in seconds for that duration.
        conditions: Every applicability condition stated by the projection basis, with caller-confirmed met/not_met/unknown status.
        basis_step_count: Optional number of integration steps underlying the reference basis, used to infer average time step.
        max_delta_t_s: Optional prescribed time step ceiling in seconds.
        velocity_m_s: Optional representative local velocity for a scalar Courant estimate; supply together with local_cell_size_m and max_courant.
        local_cell_size_m: Local cell size in metres for that screening estimate.
        max_courant: Governing Courant ceiling for that screening estimate.
        previous_wall_seconds: Optional measured earlier attempt wall time, seconds, for conditional cost comparison.

    Returns:
        Per-case and aggregate conditional wall seconds and hours/minutes, assumption statuses, implied average step, ceiling comparison, approximate Courant and margin, prior-attempt cost comparison. Unknown or failed conditions prevent treating the projection as an applicable forecast.
    """
    if len({c.condition for c in conditions}) != len(conditions):
        return ToolResult(False, 'Duplicate projection conditions')
    co_inputs = (velocity_m_s, local_cell_size_m, max_courant)
    if any(v is not None for v in co_inputs) and any(v is None for v in co_inputs):
        return ToolResult(False, 'Provide all three Courant screening inputs or none')
    one = _d(simulated_duration_s)*_d(basis_wall_seconds)/_d(basis_simulated_duration_s)
    def wall(seconds):
        minutes = int((seconds/60).quantize(Decimal('1'), rounding=ROUND_CEILING))
        return dict(seconds=float(seconds), hours=minutes//60, minutes=minutes%60)
    step = None if basis_step_count is None else _d(basis_simulated_duration_s)/basis_step_count
    delta_ok = None if step is None or max_delta_t_s is None else step <= _d(max_delta_t_s)
    co = None if step is None or velocity_m_s is None else _d(velocity_m_s)*step/_d(local_cell_size_m)
    co_ok = None if co is None else co <= _d(max_courant)
    states = [c.status for c in conditions]
    if delta_ok is False or co_ok is False or 'not_met' in states:
        status = 'basis_not_met'
    elif 'unknown' in states:
        status = 'basis_unconfirmed'
    else:
        status = 'conditional_projection_only'
    return dict(one_case=wall(one), all_cases=wall(one*case_count), case_count=case_count,
                conditions=[c.model_dump() for c in conditions], status=status,
                implied_average_step_s=None if step is None else float(step), average_step_ceiling_pass=delta_ok,
                scalar_courant_estimate=None if co is None else float(co),
                scalar_courant_margin=None if co is None else float(_d(max_courant)-co), scalar_courant_screen_pass=co_ok,
                scalar_courant_step_limit_s=None if velocity_m_s is None else float(_d(max_courant)*_d(local_cell_size_m)/_d(velocity_m_s)),
                previous_attempt=None if previous_wall_seconds is None else wall(_d(previous_wall_seconds)),
                previous_to_projected_case_ratio=None if previous_wall_seconds is None else float(_d(previous_wall_seconds)/one),
                previous_minus_projected_case_seconds=None if previous_wall_seconds is None else float(_d(previous_wall_seconds)-one),
                note='Wall minutes rounded upward for display; raw seconds retained. Summed solver wall time excludes setup, queue and postprocessing. A scalar Courant estimate is not proof of global compliance.')
