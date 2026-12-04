"""Deterministic landscape quantity, canopy and annual water-demand calculations."""
from decimal import Decimal, ROUND_CEILING
import math
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

ID = Annotated[str, Field(min_length=1, max_length=64)]
Nonnegative = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Positive = Annotated[float, Field(ge=1e-6, le=1e9, allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0, le=1000000)]
Percent = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]


def _d(v):
    return Decimal(str(v))


class Frontage(BaseModel):
    model_config = ConfigDict(extra='forbid')
    frontage_id: ID = Field(description='Unique independently measured frontage ID')
    length: Positive = Field(description='Actual frontage length, same length unit as spacing')
    spacing: Positive = Field(description='Maximum length per required tree under caller-selected canopy tier')
    eligible_tree_count: Count = Field(description='Only trees eligible for this frontage requirement, not park or accent trees unless expressly eligible')


class CanopyGroup(BaseModel):
    model_config = ConfigDict(extra='forbid')
    group_id: ID = Field(description='Unique tree species or diameter group')
    count: Count = Field(description='Number of trees counted in this shade calculation')
    diameter: Positive = Field(description='Projected canopy diameter at the specified design age, in same length units as streetscape area')


@tool
def check_frontage_canopy(frontages: Annotated[list[Frontage], Field(min_length=1, max_length=40)],
                          streetscape_area: Positive | None = None,
                          canopy_groups: Annotated[list[CanopyGroup], Field(max_length=40)] = [],
                          shade_target_percent: Percent | None = None,
                          canopy_age_years: Annotated[int, Field(ge=1, le=100)] | None = None,
                          measured_canopy_area: Nonnegative | None = None) -> dict | ToolResult:
    """Check street tree counts per independently measured frontage, rounding each requirement up before summing. Separately check a shade-area target using caller-provided canopy diameters or externally measured canopy area. Numeric counts alone do not prove feasible planting locations or regulatory approval.

    Args:
        frontages: Actual frontage lengths, applicable length per tree, and eligible tree counts. Use consistent length units and separate independently rounded frontages.
        streetscape_area: Denominator area in squared length units; null if not established.
        canopy_groups: Optional eligible canopy diameter/count groups, at the same design age. Circular areas are summed without overlap correction or clipping.
        shade_target_percent: Independent percentage shade target; null if no target provided.
        canopy_age_years: Design age of canopy diameters or measured canopy area; required for shade comparison.
        measured_canopy_area: Optional externally measured canopy area in squared length units, instead of circular sum; caller must establish accepted measurement method.

    Returns:
        Per-frontage requirement, count, deficit and surplus; summed required counts, total local deficit, and independent shade calculation/status. Missing shade evidence is not reported as a pass.
    """
    if len({f.frontage_id for f in frontages}) != len(frontages) or len({g.group_id for g in canopy_groups}) != len(canopy_groups):
        return ToolResult(False, 'Duplicate frontage or canopy group ID')
    if canopy_groups and measured_canopy_area is not None:
        return ToolResult(False, 'Choose canopy groups OR measured canopy area, not both')
    rows = []
    for f in frontages:
        need = int((_d(f.length)/_d(f.spacing)).to_integral_value(rounding=ROUND_CEILING))
        rows.append(dict(frontage_id=f.frontage_id, length=f.length, spacing=f.spacing,
                         required=need, shown=f.eligible_tree_count, deficit=max(0, need-f.eligible_tree_count),
                         surplus=max(0, f.eligible_tree_count-need)))
    required, shown, deficit = (sum(r[k] for r in rows) for k in ('required','shown','deficit'))
    area = (measured_canopy_area if measured_canopy_area is not None else
            math.fsum(g.count*math.pi*(g.diameter/2)**2 for g in canopy_groups) if canopy_groups else None)
    ratio = 100*area/streetscape_area if area is not None and streetscape_area is not None else None
    shade_pass = (ratio >= shade_target_percent if ratio is not None and shade_target_percent is not None
                  and canopy_age_years is not None else None)
    return dict(frontages=rows, required_total=required, eligible_total=shown, additional_trees_required=deficit,
                count_pass=deficit==0, canopy_area=area, streetscape_area=streetscape_area,
                canopy_method='caller_measured' if measured_canopy_area is not None else 'gross_circle_sum' if canopy_groups else None,
                shade_percent=ratio, shade_target_percent=shade_target_percent, canopy_age_years=canopy_age_years,
                shade_pass=shade_pass, shade_status='numeric_pass' if shade_pass is True else 'numeric_fail' if shade_pass is False else 'not_established',
                note='Circular sum is gross area; overlaps and off-site canopy are not removed. Confirm measurement method, species, siting and required approvals separately.')


class AreaWaterUse(BaseModel):
    model_config = ConfigDict(extra='forbid')
    item_id: ID = Field(description='Unique area-based irrigation line item')
    area_sf: Nonnegative = Field(description='Actual irrigated footprint in square feet')
    depth_ft_per_year: Nonnegative = Field(description='Gross annual applied irrigation depth in feet, including any required efficiency adjustment')


class CountWaterUse(BaseModel):
    model_config = ConfigDict(extra='forbid')
    item_id: ID = Field(description='Unique count-based irrigation line item')
    count: Count = Field(description='Number of trees or other individually rated plants')
    gallons_per_item_year: Nonnegative = Field(description='Gross US gallons per item per year')


class IrrigationScenario(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scenario_id: ID = Field(description='Scenario identifier')
    area_items: list[AreaWaterUse] = Field(default_factory=list, max_length=20, description='Nonoverlapping area-based gross application lines')
    count_items: list[CountWaterUse] = Field(default_factory=list, max_length=20, description='Separately rated tree or plant count lines')


def _water(scenario, gal_per_af):
    ids = [i.item_id for i in scenario.area_items + scenario.count_items]
    if len(set(ids)) != len(ids) or not ids:
        raise ValueError('Scenario must contain at least one line and unique item IDs')
    rows = []
    area_af = sum((_d(i.area_sf)*_d(i.depth_ft_per_year)/43560 for i in scenario.area_items), Decimal(0))
    count_af = sum((Decimal(i.count)*_d(i.gallons_per_item_year)/gal_per_af for i in scenario.count_items), Decimal(0))
    for i in scenario.area_items:
        af = _d(i.area_sf)*_d(i.depth_ft_per_year)/43560
        rows.append(dict(item_id=i.item_id, method='area', acre_feet_per_year=float(af)))
    for i in scenario.count_items:
        af = Decimal(i.count)*_d(i.gallons_per_item_year)/gal_per_af
        rows.append(dict(item_id=i.item_id, method='count', acre_feet_per_year=float(af)))
    total = area_af+count_af
    return dict(scenario_id=scenario.scenario_id, area_acre_feet_per_year=float(area_af),
                count_acre_feet_per_year=float(count_af), total_acre_feet_per_year=float(total),
                total_gallons_per_year=float(total*gal_per_af), items=rows), total


@tool
def compare_landscape_water_demand(baseline: IrrigationScenario, revised: IrrigationScenario,
                                    gallons_per_acre_foot: Positive = 325851,
                                    annual_limit_acre_feet: Nonnegative | None = None) -> dict | ToolResult:
    """Compare annual irrigation demand for two explicit landscape scenarios. Separate area-based gross application from per-tree allowances; preserve all other lines explicitly in each scenario. Use unrounded Decimal totals and do not silently change turf to drip irrigation or assume a tree count revision covers other landscape changes.

    Args:
        baseline: Existing irrigated areas with gross depth and separate per-item water allowances.
        revised: Revised areas and counts, including unchanged items; do not double count irrigated footprints or tree allowances.
        gallons_per_acre_foot: US gallons per acre-foot conversion used by the project calculation basis; default 325851.
        annual_limit_acre_feet: Optional documented annual water allocation, in acre-feet/year. Null if unknown.

    Returns:
        Both scenario component and total annual demands in acre-feet, annual gallons, signed change and percentage change, and optional allocation check. No conclusion on legal turf classification or utility approval.
    """
    if baseline.scenario_id == revised.scenario_id:
        return ToolResult(False, 'Scenario IDs must differ')
    gal = _d(gallons_per_acre_foot)
    try:
        a, av = _water(baseline, gal)
        b, bv = _water(revised, gal)
    except ValueError as exc:
        return ToolResult(False, str(exc))
    delta = bv-av
    return dict(baseline=a, revised=b, delta_acre_feet_per_year=float(delta), delta_gallons_per_year=float(delta*gal),
                percent_change=float(delta*100/av) if av else None, annual_limit_acre_feet=annual_limit_acre_feet,
                revised_within_limit=bv<=_d(annual_limit_acre_feet) if annual_limit_acre_feet is not None else None,
                note='Area rates and per-item allowances must be gross and nonduplicative. No determination of water entitlement or turf compliance.')
