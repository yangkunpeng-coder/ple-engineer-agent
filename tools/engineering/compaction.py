"""Bounded per-location compaction and per-lift quality-control checks."""
from decimal import Decimal, ROUND_CEILING
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Positive = Annotated[float, Field(ge=1e-9, le=1e9, allow_inf_nan=False)]
Density = Annotated[float, Field(gt=0, le=100000, allow_inf_nan=False)]
Percent = Annotated[float, Field(ge=0, le=1000, allow_inf_nan=False)]
Identifier = Annotated[str, Field(min_length=1, max_length=80)]
Evidence = Literal['confirmed', 'unconfirmed', 'mismatch']


def _d(value):
    return Decimal(str(value))


class FieldDensityPoint(BaseModel):
    model_config = ConfigDict(extra='forbid')
    test_id: Identifier = Field(description='Unique test location identifier')
    dry_density: Density = Field(description='Measured dry density, same units as reference maximum')
    moisture_percent: Percent = Field(description='Measured gravimetric water content, percent, not fraction')
    reported_compaction_percent: Percent | None = Field(default=None, description='Optional compaction percent from original report')


@tool
def check_fill_compaction(points: Annotated[list[FieldDensityPoint], Field(min_length=1, max_length=300)],
                          maximum_dry_density: Density, optimum_moisture_percent: Percent,
                          minimum_compaction_percent: Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)],
                          moisture_below_optimum_pp: Percent, moisture_above_optimum_pp: Percent,
                          reference_correspondence: Evidence = 'unconfirmed',
                          reference_id: Identifier | None = None,
                          offset: Annotated[int, Field(ge=0, le=300)] = 0,
                          limit: Annotated[int, Field(ge=1, le=40)] = 20) -> dict | ToolResult:
    """Recalculate each field density test against a caller-supplied laboratory compaction curve. Check dry density AND moisture independently, without averaging or rounding before comparison. A numerical pass is not an acceptance decision: material correspondence must be independently established and testing coverage, procedures and release requirements reviewed separately.

    Args:
        points: Unique field test IDs with measured dry density and moisture; optional original reported percent for discrepancy comparison.
        maximum_dry_density: Maximum laboratory dry density in the same units as all point densities. Do not substitute wet density.
        optimum_moisture_percent: Laboratory optimum moisture content as percent (9.2 means 9.2%).
        minimum_compaction_percent: Required minimum relative compaction from governing specification, percent.
        moisture_below_optimum_pp: Allowed moisture decrease below optimum, in percentage points, nonnegative.
        moisture_above_optimum_pp: Allowed moisture increase above optimum, in percentage points, nonnegative.
        reference_correspondence: Caller-established evidence status for this curve versus actually placed material; unconfirmed by default. Use separate calls for different materials. Not inferred by tool.
        reference_id: Optional laboratory curve identifier for traceability.
        offset: Zero-based detail offset; summaries always cover all points.
        limit: Maximum detailed test rows returned.

    Returns:
        Exact comparison thresholds, per-location compaction and moisture deviations, separate pass flags, reported-minus-recomputed discrepancy, all-point counts and reference evidence status. Conditional numerical results never certify material acceptance.
    """
    if len({p.test_id for p in points}) != len(points):
        return ToolResult(False, 'Duplicate test IDs; each location must be distinct')
    if offset > len(points):
        return ToolResult(False, 'Offset exceeds point count')
    mdd, opt, pct = map(_d, (maximum_dry_density, optimum_moisture_percent, minimum_compaction_percent))
    threshold = mdd*pct/100
    lo, hi = opt-_d(moisture_below_optimum_pp), opt+_d(moisture_above_optimum_pp)
    rows = []
    for p in points:
        dry, wet = _d(p.dry_density), _d(p.moisture_percent)
        relative = dry*100/mdd
        density_ok, moisture_ok = dry >= threshold, lo <= wet <= hi
        rows.append(dict(test_id=p.test_id, dry_density=p.dry_density, moisture_percent=p.moisture_percent,
                         compaction_percent=float(relative), moisture_deviation_pp=float(wet-opt),
                         density_margin=float(dry-threshold), density_pass=density_ok, moisture_pass=moisture_ok,
                         numeric_pass=density_ok and moisture_ok,
                         reported_minus_recomputed_pp=None if p.reported_compaction_percent is None else float(_d(p.reported_compaction_percent)-relative)))
    n_pass = sum(r['numeric_pass'] for r in rows)
    result = dict(reference_id=reference_id, reference_correspondence=reference_correspondence,
                  minimum_dry_density=float(threshold), moisture_min_percent=float(lo), moisture_max_percent=float(hi),
                  total_points=len(rows), density_fail_count=sum(not r['density_pass'] for r in rows),
                  moisture_fail_count=sum(not r['moisture_pass'] for r in rows), numeric_pass_count=n_pass,
                  numeric_fail_count=len(rows)-n_pass, all_numeric_pass=n_pass==len(rows),
                  status=('conditional_reference_not_established' if reference_correspondence!='confirmed' else
                          'numeric_pass_only' if n_pass==len(rows) else 'numeric_failure'),
                  records=rows[offset:offset+limit], next_offset=None)
    # Keep detail comfortably below the harness text cap, without affecting totals.
    page = result['records']
    if not isinstance(page, list): raise ValueError('Invalid record page')
    while len(json.dumps(result, ensure_ascii=False)) > 15500 and len(page) > 1:
        page.pop()
    end = offset+len(page)
    result['next_offset'] = end if end < len(rows) else None
    return result


class FillLiftRecord(BaseModel):
    model_config = ConfigDict(extra='forbid')
    lift_id: Identifier = Field(description='Unique lift or independently tested area identifier')
    area: Positive = Field(description='Placed area, same units as area per test')
    logged_test_count: int = Field(ge=0, le=100000, description='Number of distinct test locations recorded in placement log; not retest attempts')
    documented_test_count: int | None = Field(default=None, ge=0, le=100000, description='Distinct test locations with actual reports reviewed; null if unknown')
    loose_thickness: Positive | None = Field(default=None, description='Recorded loose thickness in caller-selected units; null if unknown')
    roller_passes: int | None = Field(default=None, ge=0, le=10000, description='Recorded coverage passes for specified equipment, null if unknown')
    prior_lift_release: Evidence = Field(default='unconfirmed', description='Evidence of prior lift or subgrade release before placement; independently assessed by caller')


@tool
def check_fill_lift_coverage(lifts: Annotated[list[FillLiftRecord], Field(min_length=1, max_length=200)],
                             area_per_test: Positive,
                             minimum_tests_per_lift: Annotated[int, Field(ge=1, le=100000)],
                             maximum_loose_thickness: Positive | None = None,
                             minimum_roller_passes: Annotated[int, Field(ge=1, le=10000)] | None = None,
                             offset: Annotated[int, Field(ge=0, le=200)] = 0,
                             limit: Annotated[int, Field(ge=1, le=40)] = 20) -> dict | ToolResult:
    """Check per-lift testing frequency, recorded thickness and equipment passes against explicit specification limits. Do not pool tests across lifts, count retest attempts as new locations, or infer that a logged report proves acceptance. Does not certify spatial coverage, test procedure or engineering release.

    Args:
        lifts: Lift records with area, logged and independently documented distinct test counts, optional thickness, coverage passes and release evidence.
        area_per_test: Maximum area allowed per required test, in same area units as lifts; rounds each lift upward.
        minimum_tests_per_lift: Independent minimum test locations required per lift.
        maximum_loose_thickness: Optional maximum allowed loose thickness in same units as lift records.
        minimum_roller_passes: Optional required coverage passes established by a witnessed test strip for the specified equipment.
        offset: Zero-based detail offset.
        limit: Maximum detailed rows returned; totals include all lifts.

    Returns:
        Required per-lift counts, logged and documented frequency checks, separate thickness/pass/release checks, totals, deficits and missing-evidence counts. Null means insufficient input, not a pass.
    """
    if len({r.lift_id for r in lifts}) != len(lifts):
        return ToolResult(False, 'Duplicate lift IDs')
    if offset > len(lifts):
        return ToolResult(False, 'Offset exceeds lift count')
    rows = []
    for r in lifts:
        required = max(minimum_tests_per_lift, int((_d(r.area)/_d(area_per_test)).to_integral_value(rounding=ROUND_CEILING)))
        documented = r.documented_test_count
        rows.append(dict(lift_id=r.lift_id, required_tests=required, logged_tests=r.logged_test_count,
                         documented_tests=documented, logged_frequency_pass=r.logged_test_count>=required,
                         documented_frequency_pass=None if documented is None else documented>=required,
                         logged_shortfall=max(0, required-r.logged_test_count),
                         documented_shortfall=None if documented is None else max(0, required-documented),
                         loose_thickness=r.loose_thickness,
                         thickness_pass=None if r.loose_thickness is None or maximum_loose_thickness is None else r.loose_thickness<=maximum_loose_thickness,
                         roller_passes=r.roller_passes,
                         passes_pass=None if r.roller_passes is None or minimum_roller_passes is None else r.roller_passes>=minimum_roller_passes,
                         prior_lift_release=r.prior_lift_release))
    result = dict(total_lifts=len(rows), total_required_tests=sum(r['required_tests'] for r in rows),
                  total_logged_tests=sum(r['logged_tests'] for r in rows),
                  total_known_documented_tests=sum(r['documented_tests'] or 0 for r in rows),
                  total_logged_shortfall=sum(r['logged_shortfall'] for r in rows),
                  total_known_documented_shortfall=sum(r['documented_shortfall'] or 0 for r in rows),
                  lifts_unknown_documented_count=sum(r['documented_tests'] is None for r in rows),
                  lifts_without_confirmed_release=sum(r['prior_lift_release']!='confirmed' for r in rows),
                  logged_frequency_all_pass=all(r['logged_frequency_pass'] for r in rows),
                  documented_frequency_all_pass=(False if any(r['documented_frequency_pass'] is False for r in rows) else None if any(r['documented_frequency_pass'] is None for r in rows) else True),
                  records=rows[offset:offset+limit], next_offset=None)
    page = result['records']
    if not isinstance(page, list): raise ValueError('Invalid record page')
    while len(json.dumps(result, ensure_ascii=False)) > 15500 and len(page) > 1:
        page.pop()
    end = offset+len(page)
    result['next_offset'] = end if end < len(rows) else None
    return result
