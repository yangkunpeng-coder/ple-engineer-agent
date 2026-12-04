"""Bounded threshold-event and validation arithmetic; no solver or certification logic."""
import csv
import io
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_UP, localcontext
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Number = Annotated[float, Field(allow_inf_nan=False, ge=-1e15, le=1e15)]
Nonnegative = Annotated[float, Field(allow_inf_nan=False, ge=0, le=1e15)]
Positive = Annotated[float, Field(allow_inf_nan=False, gt=0, le=1e15)]
Label = Annotated[str, Field(min_length=1, max_length=100)]


def _d(value):
    result = Decimal(str(value))
    if not result.is_finite() or abs(result) > Decimal('1e15'):
        raise ValueError('Nonfinite or out-of-range numeric value')
    return result


class ThresholdCriterion(BaseModel):
    model_config = ConfigDict(extra='forbid')
    criterion_id: Label = Field(description='Unique criterion label')
    column: Label = Field(description='CSV measurement column, not an unrelated internal model quantity')
    threshold: Number = Field(description='Limit in the measurement units; rise above baseline if baseline is nonzero')
    baseline: Number = Field(default=0, description='Reference value to subtract from raw measurements; zero if already expressed as a rise')
    direction: Literal['above', 'below'] = Field(default='above', description='Inclusive crossing direction: >= or <=')


@tool
async def analyze_threshold_crossings(path: str, time_column: Label,
                                      criteria: Annotated[list[ThresholdCriterion], Field(min_length=1, max_length=8)],
                                      context: ToolContext,
                                      time_unit: Label,
                                      value_unit: Label,
                                      report_columns: Annotated[list[Label], Field(max_length=8)] | None = None,
                                      time_decimals: Annotated[int, Field(ge=0, le=6)] = 0) -> dict | ToolResult:
    """Find first inclusive threshold crossings in a sampled CSV time series using piecewise linear interpolation, not the first sample beyond the limit. Compare criteria and interpolate requested raw channels at the earliest crossing. No extrapolation; a criterion already met at the initial sample is left-censored. All selected measurement columns must have the same units. Supports initial hash-comment lines before the header.

    Args:
        path: UTF-8 CSV file path in the task container, at most 1 MiB and 10000 data rows.
        time_column: Header of strictly increasing numeric physical time or independent coordinate.
        criteria: One to eight named criteria, each with measurement column, threshold, reference baseline and crossing direction. Supply governing limits from the applicable source.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        time_unit: Unit label for the independent coordinate, e.g. min. No automatic conversion.
        value_unit: Common measurement unit label, e.g. degC; raw values and differences use this same unit.
        report_columns: Additional raw measurement columns to interpolate at the governing event, for example a mean and a maximum. At most eight, with pairwise differences reported only for two columns, in second-minus-first order.
        time_decimals: Decimal places for separately reported rounded times, using nearest with half-up rounding. Event ordering and differences use unrounded values.

    Returns:
        Each criterion's crossing status, interpolated time and bracketing samples, governing criterion(s), inter-criterion time gaps and requested channel values at governance. Left-censored or missing events are explicitly distinguished; no governing time is invented. Numeric results are accompanied by time and value units.
    """
    try:
        if len({c.criterion_id for c in criteria}) != len(criteria):
            raise ValueError('Criterion IDs must be unique')
        reports = report_columns or []
        if len(set(reports)) != len(reports):
            raise ValueError('Report columns must be unique')
        columns = list(dict.fromkeys([c.column for c in criteria] + reports))
        if time_column in columns:
            raise ValueError('Time column cannot also be a measurement column')
        raw = await context.session.read_file(path)
        if len(raw) > 1024 * 1024:
            raise ValueError('CSV exceeds 1 MiB parser budget')
        lines = raw.decode('utf-8-sig').splitlines(keepends=True)
        start = 0
        while start < len(lines) and (not lines[start].strip() or lines[start].lstrip().startswith('#')):
            start += 1
        reader = csv.reader(io.StringIO(''.join(lines[start:]), newline=''), strict=True)
        header = next(reader, [])
        if not header or len(header) > 64 or len(set(header)) != len(header):
            raise ValueError('Missing, duplicate or oversized CSV header')
        if any(col not in header for col in [time_column, *columns]):
            raise ValueError('Required CSV column missing')
        ti = header.index(time_column)
        indices = {c: header.index(c) for c in columns}
        events = {}
        times = []
        previous = None
        row_count = 0
        with localcontext() as ctx:
            ctx.prec = 40
            quantum = Decimal(1).scaleb(-time_decimals)
            for row in reader:
                if not row:  # genuinely blank record only
                    continue
                row_count += 1
                if row_count > 10000 or len(row) != len(header):
                    raise ValueError('CSV row budget or column count violated')
                t = _d(row[ti].strip())
                vals = {col: _d(row[i].strip()) for col, i in indices.items()}
                if previous is not None and t <= previous[0]:
                    raise ValueError('Time coordinates must be strictly increasing')
                for c in criteria:
                    if c.criterion_id in events:
                        continue
                    limit = _d(c.threshold) + _d(c.baseline)
                    y = vals[c.column]
                    met = y >= limit if c.direction == 'above' else y <= limit
                    if not met:
                        continue
                    if previous is None:
                        events[c.criterion_id] = dict(status='left_censored', time=None,
                                                      observed_at_or_before=float(t), initial_value=float(y))
                        continue
                    t0, v0 = previous
                    y0 = v0[c.column]
                    frac = (limit - y0) / (y - y0)
                    when = t0 + frac * (t - t0)
                    events[c.criterion_id] = dict(status='crossed', time=when,
                                                  bracket=[{'time': float(t0), 'raw_value': float(y0)},
                                                           {'time': float(t), 'raw_value': float(y)}],
                                                  interpolated={col: float(v0[col] + frac * (vals[col] - v0[col])) for col in reports})
                if row_count == 1:
                    times.append(t)
                previous = (t, vals)
            if row_count < 2 or previous is None:
                raise ValueError('At least two time samples are required')
            times.append(previous[0])
            crossings = [(e['time'], c.criterion_id) for c in criteria
                         if (e := events.get(c.criterion_id)) and e['status'] == 'crossed']
            censored = any(e['status'] == 'left_censored' for e in events.values())
            earliest = min((t for t, _ in crossings), default=None) if not censored else None
            # Simultaneous events are determined at full working precision.
            governing = [name for t, name in crossings if t == earliest]
            rounded = lambda t: float(t.quantize(quantum, rounding=ROUND_HALF_UP))
            results = []
            for c in criteria:
                e = events.get(c.criterion_id, dict(status='not_reached', time=None))
                t = e['time']
                results.append(dict(criterion_id=c.criterion_id, column=c.column,
                                    direction=c.direction, threshold=c.threshold, baseline=c.baseline,
                                    raw_threshold=float(_d(c.threshold)+_d(c.baseline)),
                                    **{k:v for k,v in e.items() if k not in ('time','interpolated')},
                                    crossing_time=None if t is None else float(t),
                                    rounded_crossing_time=None if t is None else rounded(t)))
            gaps = []
            for i, (t1, n1) in enumerate(crossings):
                for t2, n2 in crossings[i+1:]:
                    gap = t2 - t1
                    gaps.append(dict(first=n1, second=n2, second_minus_first=float(gap), rounded_gap=rounded(gap)))
            at_event = events[governing[0]]['interpolated'] if governing else None
            difference = (float(_d(at_event[reports[1]])-_d(at_event[reports[0]]))
                          if at_event is not None and len(reports) == 2 else None)
            return dict(time_unit=time_unit, value_unit=value_unit, sample_count=row_count,
                        first_sample_time=float(times[0]), last_sample_time=float(times[-1]),
                        criteria=results, governing_criteria=governing,
                        governing_status='left_censored' if censored else 'crossed' if governing else 'not_reached',
                        governing_time=None if earliest is None else float(earliest),
                        rounded_governing_time=None if earliest is None else rounded(earliest),
                        inter_criterion_gaps=gaps, raw_values_at_governance=at_event,
                        second_report_column_minus_first=difference,
                        method='piecewise linear interpolation; first inclusive crossing in observed window')
    except (ValueError, InvalidOperation, UnicodeError, csv.Error) as exc:
        return ToolResult(False, f'Time series rejected: {exc}')


class UncertaintyComponent(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: Label = Field(description='Unique uncertainty component label')
    magnitude: Nonnegative = Field(description='Nonnegative absolute uncertainty in the comparison unit')


@tool
def calculate_validation_error(simulation: Number, experiment: Number,
                               unit: Label,
                               acceptance_percent: Annotated[float, Field(allow_inf_nan=False, ge=0, le=100)],
                               uncertainty_components: Annotated[list[UncertaintyComponent], Field(min_length=1, max_length=12)],
                               independence: Literal['confirmed', 'unknown', 'not_independent'],
                               reporting_decimals: Annotated[int, Field(ge=0, le=6)] = 0) -> dict | ToolResult:
    """Compute signed model error S-D, percentage-of-reference acceptance band, and root-sum-square uncertainty for independent absolute components. Compare unrounded values; provide separately rounded reporting values and the inclusive allowable prediction interval. Does not authenticate a test, certify a rating, or establish model validity for other conditions.

    Args:
        simulation: Simulation prediction S, in the same units as D.
        experiment: Experimental reference D; caller must establish that it is the authorized value of record.
        unit: Common unit for S, D, error, uncertainty, and limits.
        acceptance_percent: Inclusive absolute error limit as percent of abs(D), e.g. 10 for 10 percent; caller supplies applicable criterion.
        uncertainty_components: Nonnegative absolute numerical, input, experimental or other uncertainty magnitudes in the same units, with unique names.
        independence: Whether independence of components is confirmed, unknown, or contradicted. RSS is only valid if independent; unknown yields a conditional result, contradicted yields no RSS.
        reporting_decimals: Decimal places for nearest half-up display and largest/smallest representable prediction within the exact primary criterion.

    Returns:
        Ordered S, D, signed E, u_val, absolute and relative error, exact acceptance band, comparisons to both limits, RSS evidence status, permitted prediction interval and inward-rounded grid limits. The primary arithmetic result is not a certification or unqualified validation claim.
    """
    if len({c.name for c in uncertainty_components}) != len(uncertainty_components):
        return ToolResult(False, 'Uncertainty component names must be unique')
    with localcontext() as ctx:
        ctx.prec = 40
        s, d = _d(simulation), _d(experiment)
        if d == 0:
            return ToolResult(False, 'Nonzero experimental reference required for percentage criterion')
        error = s-d
        absolute = abs(error)
        limit = abs(d)*_d(acceptance_percent)/100
        lo, hi = d-limit, d+limit
        quantum = Decimal(1).scaleb(-reporting_decimals)
        nearest = lambda x: float(x.quantize(quantum, rounding=ROUND_HALF_UP))
        low_grid = lo.quantize(quantum, rounding=ROUND_CEILING)
        high_grid = hi.quantize(quantum, rounding=ROUND_FLOOR)
        rss = None if independence == 'not_independent' else sum((_d(c.magnitude)**2 for c in uncertainty_components), Decimal(0)).sqrt()
        primary = absolute <= limit
        secondary = None if rss is None else absolute <= rss
        return dict(unit=unit, S=float(s), D=float(d), E=float(error), u_val=None if rss is None else float(rss),
                    absolute_error=float(absolute), signed_error_percent=float(100*error/abs(d)),
                    acceptance_percent=acceptance_percent, acceptance_limit=float(limit), primary_pass=primary,
                    uncertainty_components=[c.model_dump() for c in uncertainty_components],
                    uncertainty_independence=independence, within_uncertainty=secondary,
                    uncertainty_comparison_status='not_computable' if rss is None else 'conditional' if independence=='unknown' else 'confirmed',
                    discrepancy_exceeds_uncertainty=None if secondary is None else not secondary,
                    primary_prediction_interval=[float(lo),float(hi)],
                    representable_prediction_interval=None if low_grid > high_grid else [float(low_grid),float(high_grid)],
                    largest_representable_prediction=None if low_grid > high_grid else float(high_grid),
                    reported=dict(S=nearest(s), D=nearest(d), E=nearest(error), u_val=None if rss is None else nearest(rss)),
                    note='Compare exact values before rounding. Primary pass alone does not establish validation or certification.')
