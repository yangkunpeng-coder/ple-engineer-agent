"""Auditable local-clock interval-load screening, not an interconnection decision."""
import asyncio
from collections import Counter
from datetime import date, datetime, time, timedelta
import io
import math
from typing import Annotated, Literal, TypedDict
import zipfile

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


class LoadExclusion(BaseModel):
    model_config = ConfigDict(extra='forbid')
    start: datetime
    end: datetime
    reason: Annotated[str, Field(min_length=1, max_length=160)]
    source: Annotated[str, Field(min_length=1, max_length=160)]


class MinimumRecord(TypedDict):
    kw: float
    timestamp: str
    row: int


class ExclusionDetail(TypedDict):
    start: str
    end_exclusive: str
    reason: str
    source: str
    excluded_intervals: int
    excluded_window_intervals: int


def _local_timestamp(value: object) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.tzinfo is not None:
        raise ValueError('Expected a local-clock datetime without timezone offset')
    return value


def _aligned(t: datetime | time, step: int) -> bool:
    return t.second == t.microsecond == 0 and t.minute % step == 0


def _month_start(review_date: date, months: int) -> datetime:
    index = review_date.year * 12 + review_date.month - 1 - months
    return datetime(index // 12, index % 12 + 1, 1)


def _read(data: bytes, sheet: str, first_row: int, timestamp_col: int, load_col: int,
          start: datetime, end: datetime, step: int, factor: float) -> tuple[dict[datetime, tuple[float | None, int]], int, int]:
    if len(data) > 8 * 1024 * 1024:
        raise ValueError('Workbook exceeds 8 MiB')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist()) > 3000 or sum(i.file_size for i in z.infolist()) > 64 * 1024 * 1024:
            raise ValueError('Workbook archive exceeds expansion budget')
    # Do not treat a formula or stale cached value as a raw meter observation.
    w = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
    try:
        if sheet not in w.sheetnames:
            raise ValueError('Unknown worksheet')
        s = w[sheet]
        lo, hi = sorted((timestamp_col, load_col))
        if (s.max_row is None or s.max_column is None or hi > s.max_column or
                first_row > s.max_row or s.max_row > 100001 or s.max_row * (hi-lo+1) > 500000):
            raise ValueError('Worksheet dimensions, selected columns or scan budget invalid')
        observations: dict[datetime, tuple[float | None, int]] = {}
        outside = blank = 0
        for ri, row in enumerate(s.iter_rows(min_row=first_row, max_row=s.max_row,
                                              min_col=lo, max_col=hi, values_only=True), first_row):
            ts, val = row[timestamp_col-lo], row[load_col-lo]
            if ts is None and val is None:
                blank += 1
                continue
            try:
                ts = _local_timestamp(ts)
            except (ValueError, TypeError) as exc:
                raise ValueError(f'Invalid timestamp at row {ri}: {exc}') from exc
            if not start <= ts < end:
                outside += 1
                continue
            if not _aligned(ts, step):
                raise ValueError(f'Timestamp not aligned to required {step}-minute cadence at row {ri}')
            if ts in observations:
                raise ValueError(f'Duplicate local-clock timestamp at row {ri}: {ts.isoformat()}')
            # Preserve signed net load. Non-numeric or absent observations are not zero.
            load: float | None = None
            if isinstance(val, (int, float)) and type(val) in (int, float) and math.isfinite(val) and abs(val) <= 1e9:
                load = float(val)*factor
            observations[ts] = (load, ri)
        return observations, outside, blank
    finally:
        w.close()


def _calculate(data: bytes, sheet: str, first_row: int, timestamp_col: int, load_col: int,
               review_date: date, months: int, cadence_minutes: int, window_start: str, window_end: str,
               include_end: bool, load_unit: Literal["kW", "MW"], requested_kw: float,
               exclusions: list[LoadExclusion], exclusions_reviewed: bool, allow_shorter_period: bool,
               availability_confirmed: bool) -> dict:
    if timestamp_col == load_col:
        raise ValueError('Timestamp and load columns must differ')
    if not 1901 <= review_date.year <= 9998:
        raise ValueError('Review year outside supported range')
    step = cadence_minutes
    if 60 % step:
        raise ValueError('Cadence must divide 60 minutes')
    a, b = time.fromisoformat(window_start), time.fromisoformat(window_end)
    if a.tzinfo or b.tzinfo or not a < b or any(t.second or t.microsecond or t.minute % step for t in (a,b)):
        raise ValueError('Require increasing same-day HH:MM window bounds aligned to cadence')
    if not math.isfinite(requested_kw) or requested_kw <= 0:
        raise ValueError('Requested capacity must be positive and finite')
    target_start, target_end = _month_start(review_date, months), _month_start(review_date, 0)
    delta = timedelta(minutes=step)
    count = (target_end-target_start)//delta
    if count > 100000:
        raise ValueError('Requested period exceeds 100000 expected intervals')
    ex = sorted(exclusions, key=lambda x: _local_timestamp(x.start))
    for i, x in enumerate(ex):
        st, en = _local_timestamp(x.start), _local_timestamp(x.end)
        if not (target_start <= st < en <= target_end and _aligned(st,step) and _aligned(en,step)):
            raise ValueError('Exclusion must be a nonempty aligned half-open range within target period')
        if i and st < ex[i-1].end:
            raise ValueError('Overlapping exclusions: resolve the evidence before calculating')
        if not x.reason.strip() or not x.source.strip():
            raise ValueError('Exclusion needs a reason and source')
    obs, outside, blank = _read(data,sheet,first_row,timestamp_col,load_col,target_start,target_end,step,
                               1 if load_unit == 'kW' else 1000)
    # Enumerate expected slots once, including the night-time coverage check.
    daily = Counter()
    absent = invalid = 0
    missing_examples = []
    ex_by_time = {}
    for i,x in enumerate(ex):
        t=x.start
        while t<x.end:
            ex_by_time[t]=i
            t+=delta
    for i in range(count):
        t=target_start+i*delta
        record=obs.get(t)
        if record is None:
            absent+=1
        elif record[0] is None:
            invalid+=1
        if record is not None and (record[0] is not None or t in ex_by_time):
            daily[t.date()]+=1
        elif len(missing_examples)<12:
            missing_examples.append(t.isoformat())
    # Longest continuous complete whole-day run (earliest on equal length).
    # Missing timestamps are not manufactured by an exclusion; only a recorded
    # timestamp with a documented excluded invalid reading can count as covered.
    per_day=1440//step
    days=(target_end-target_start).days
    best_start=run_start=target_start
    best_days=run_days=0
    for i in range(days):
        d=target_start+timedelta(days=i)
        if daily[d.date()]==per_day:
            if not run_days:
                run_start=d
            run_days+=1
            if run_days>best_days:
                best_start,best_days=run_start,run_days
        else:
            run_days=0
    full=best_days==days
    use_short=not full and allow_shorter_period and best_days>0
    start,end=(best_start,best_start+timedelta(days=best_days)) if use_short else (target_start,target_end)
    used=Counter()
    ex_details: list[ExclusionDetail] = [{"start": x.start.isoformat(), "end_exclusive": x.end.isoformat(),
                    "reason": x.reason, "source": x.source, "excluded_intervals": 0,
                    "excluded_window_intervals": 0} for x in ex]
    minimum: float | None = None
    all_min: MinimumRecord | None = None
    min_rows=[]
    ties=0
    # Sorted records make the source locations and ties deterministic.
    for t,(v,row) in sorted(obs.items()):
        if not start<=t<end:
            continue
        in_window=a<=t.time() and (t.time()<=b if include_end else t.time()<b)
        used['observed']+=1
        if in_window:
            used['window_observed']+=1
        if t in ex_by_time:
            item=ex_details[ex_by_time[t]]
            item['excluded_intervals']+=1
            item['excluded_window_intervals']+=int(in_window)
            used['excluded']+=1
            used['window_excluded']+=int(in_window)
            continue
        if v is None:
            used['invalid']+=1
            used['window_invalid']+=int(in_window)
            continue
        if all_min is None or v<all_min['kw']:
            all_min={'kw':v,'timestamp':t.isoformat(),'row':row}
        if not in_window:
            continue
        used['evaluated']+=1
        if minimum is None or v<minimum:
            minimum=v; ties=0; min_rows=[]
        if v==minimum:
            ties+=1
            if len(min_rows)<12:
                min_rows.append({'timestamp':t.isoformat(),'cell':f'{get_column_letter(load_col)}{row}'})
    comparison=None if minimum is None else requested_kw<=minimum
    complete=full or (use_short and availability_confirmed)
    supported=complete and exclusions_reviewed and comparison is not None
    window_slots=(datetime.combine(date.min,b)-datetime.combine(date.min,a))//delta+int(include_end)
    return {'sheet':sheet,'target_start':target_start.isoformat(),'target_end_exclusive':target_end.isoformat(),
            'target_expected_intervals':count,'target_missing_timestamps':absent,'target_invalid_loads':invalid,
            'target_complete':full,'target_uncovered_examples':missing_examples,
            'longest_complete_days':best_days,'longest_complete_start':best_start.isoformat() if best_days else None,
            'selected_start':start.isoformat(),'selected_end_exclusive':end.isoformat(),'selected_days':(end-start).days,
            'shorter_period_used':use_short,'shorter_period_availability_confirmed':availability_confirmed,
            'cadence_minutes':step,'window_start':window_start,'window_end':window_end,'include_end':include_end,
            'expected_window_intervals':(end-start).days*window_slots,'observed_intervals':used['observed'],
            'observed_window_intervals':used['window_observed'],'evaluated_window_intervals':used['evaluated'],
            'excluded_intervals':used['excluded'],'excluded_window_intervals':used['window_excluded'],
            'invalid_nonexcluded_intervals':used['invalid'],'invalid_nonexcluded_window_intervals':used['window_invalid'],
            'outside_target_rows':outside,'blank_rows':blank,'exclusions_reviewed':exclusions_reviewed,
            'exclusions':ex_details,'minimum_window_kw':minimum,'minimum_locations':min_rows,'minimum_ties':ties,
            'all_clock_minimum_after_exclusions':all_min,'requested_kw':requested_kw,
            'minimum_minus_requested_kw':None if minimum is None else minimum-requested_kw,
            'numeric_comparison_pass':comparison,'screen_status':('pass' if comparison else 'fail') if supported else 'inconclusive',
            'note':'Raw local-clock intervals only, no interpolation, resampling, DST repair or inferred outages. '
                   'All-clock minimum is diagnostic only. A numeric pass does not establish other screens or interconnection approval.'}


@tool
async def audit_interval_load_window(path: str, sheet: str, review_date: date,
        requested_kw: Annotated[float, Field(gt=0, le=1e9)], context: ToolContext,
        first_row: Annotated[int, Field(ge=1, le=1000)]=2,
        timestamp_col: Annotated[int, Field(ge=1, le=256)]=1,
        load_col: Annotated[int, Field(ge=1, le=256)]=2,
        load_unit: Literal['kW','MW']='kW',
        months: Annotated[int, Field(ge=1, le=24)]=12,
        cadence_minutes: Annotated[int, Field(ge=1, le=60)]=15,
        window_start: Annotated[str, Field(pattern=r'^\d{2}:\d{2}$')]='10:00',
        window_end: Annotated[str, Field(pattern=r'^\d{2}:\d{2}$')]='16:00',
        include_end: bool=True,
        exclusions: Annotated[list[LoadExclusion], Field(max_length=30)]|None=None,
        exclusions_reviewed: bool=False, allow_shorter_period: bool=False,
        availability_confirmed: bool=False) -> dict|ToolResult:
    """Audit a feeder's observed minimum interval load within a specified daily local-clock window and compare it with a requested nameplate capacity. Use the complete calendar months immediately before the review month. Never substitute an overnight minimum, a planning-study minimum or hourly data for a required 15-minute record. No interpolation, averaging or DST adjustment: duplicate local times and off-cadence data are rejected; missing timestamps and invalid loads are disclosed. Optional shorter-period mode uses the longest continuous complete whole-day run within the target months, but requires caller confirmation that no better data are available. Only the specified minimum-load screen is evaluated, not overall approval.

    Args:
        path: Task-container XLSX path, up to 8 MiB compressed and 64 MiB expanded.
        sheet: Exact interval-data worksheet name.
        review_date: Evidence cutoff date YYYY-MM-DD; current calendar month is excluded.
        requested_kw: Requested positive nameplate capacity in kW, regardless of workbook load unit.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        first_row: First data row, after all headings, one-based.
        timestamp_col: One-based timestamp column containing local naive Excel datetimes or ISO datetime strings.
        load_col: One-based raw numeric load column; signed net load allowed, formulas and missing values are not measurements.
        load_unit: Explicit workbook load unit kW or MW.
        months: Number of most recent complete calendar months required, default 12.
        cadence_minutes: Expected interval-start cadence, dividing 60; no conversion from other cadences. Maximum 100000 expected slots.
        window_start: Inclusive local-clock HH:MM start aligned to cadence.
        window_end: Local-clock HH:MM end aligned to cadence, later than start.
        include_end: Include an interval whose start equals window_end; default true. Set false for a half-open daily window if required by the governing procedure.
        exclusions: Up to 30 nonoverlapping half-open timestamp ranges within the target period, with reason and source for outage, transfer, switching or other authorized exclusions. Missing timestamps remain missing even if excluded.
        exclusions_reviewed: Caller has independently checked relevant outage, transfer and switching evidence and confirmed the exclusion list, including an empty list if none apply. Default false.
        allow_shorter_period: If full target coverage is unavailable, calculate over the longest complete whole-day run within it (earliest on tie). Default false; no silent truncation.
        availability_confirmed: Caller confirms shorter period is permitted and longest available based on source availability. Only used for shorter-period determinations; default false.

    Returns:
        Target and selected periods, expected and evaluated counts, missing/invalid slots, exclusion reasons and counts, minimum kW with exact source locations, separate all-clock minimum, signed capacity margin, numerical pass and evidence-qualified screen status. Incomplete coverage or unreviewed exclusions produce inconclusive status. Does not evaluate other interconnection screens.
    """
    try:
        return await asyncio.to_thread(_calculate,await context.session.read_file(path),sheet,first_row,
            timestamp_col,load_col,review_date,months,cadence_minutes,window_start,window_end,include_end,
            load_unit,requested_kw,exclusions or [],exclusions_reviewed,allow_shorter_period,availability_confirmed)
    except (ValueError,TypeError,OverflowError,zipfile.BadZipFile) as exc:
        return ToolResult(False,str(exc))
