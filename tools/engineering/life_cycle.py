"""Constant-dollar present-value calculations; rates and service lives are supplied."""
import math
from typing import Annotated
from pydantic import Field, BaseModel, ConfigDict
from tool_system.decorator import tool
from tool_system.types import ToolResult

N=Annotated[float,Field(ge=0,le=1e12,allow_inf_nan=False)]
Rate=Annotated[float,Field(gt=-.95,le=1,allow_inf_nan=False)]
Years=Annotated[int,Field(ge=0,le=100)]

class RecurringCost(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name: Annotated[str,Field(min_length=1,max_length=80)]
    annual_cost: N
    upv_start: N|None=None
    upv_end: N|None=None
    real_escalation: Rate|None=None

class ReplacementItem(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name: Annotated[str,Field(min_length=1,max_length=80)]
    installed_cost: N
    life_years: Annotated[int,Field(ge=1,le=100)]
    quantity: Annotated[int,Field(ge=1,le=10000)]=1

@tool
def calculate_life_cycle_cost(investment: N, discount_rate: Rate, construction_years: Years,
                              study_years: Years, recurring_costs: Annotated[list[RecurringCost],Field(max_length=20)],
                              replacement_items: Annotated[list[ReplacementItem],Field(max_length=20)],
                              basic_design_lcc: N|None=None) -> dict|ToolResult:
    """Calculate constant-dollar life-cycle cost using end-of-year recurring costs, delayed occupancy, replacement and straight-line salvage. For published cumulative UPV factors, subtract the construction-period factor from the study-period factor; never shift the published base year.

    Args:
        investment: Initial total installed investment at base date, including all initial equipment and controls.
        discount_rate: Real annual discount rate as fraction, not percent.
        construction_years: Years until beneficial occupancy; first recurring payment is the following year.
        study_years: Total study years from base date including construction.
        recurring_costs: Named base-date annual costs. Supply either both cumulative published factors (upv_start, upv_end) or real_escalation as a fraction (0 for constant real costs), not both. Escalation applies from base date to each end-of-year payment.
        replacement_items: Named equipment groups, constant-dollar installed replacement cost per unit, service life and quantity. Include only equipment whose replacement/salvage is governed by the study rules.
        basic_design_lcc: Optional independently calculated baseline LCC in the same units and study period.

    Returns:
        Factors and present values by recurring cost, replacement years and present values, terminal salvage present value, LCC and optional net savings. No discount rates or study periods are inferred.
    """
    try:
        if study_years<=construction_years: raise ValueError('Study must extend beyond construction')
        if len({x.name for x in recurring_costs})!=len(recurring_costs) or len({x.name for x in replacement_items})!=len(replacement_items): raise ValueError('Duplicate cost names')
        recurring=[]; replacements=[]
        for c in recurring_costs:
            if c.real_escalation is not None and c.upv_start is None and c.upv_end is None:
                factor=math.fsum(((1+c.real_escalation)/(1+discount_rate))**y for y in range(construction_years+1,study_years+1))
            elif c.real_escalation is None and c.upv_start is not None and c.upv_end is not None and c.upv_end>=c.upv_start:
                factor=c.upv_end-c.upv_start
            else: raise ValueError('Supply one complete factor method per cost')
            recurring.append(dict(name=c.name,annual_cost=c.annual_cost,factor=factor,present_value=factor*c.annual_cost))
        for x in replacement_items:
            years=list(range(construction_years+x.life_years,study_years,x.life_years)); cost=x.installed_cost*x.quantity
            last=years[-1] if years else construction_years
            salvage=cost*(last+x.life_years-study_years)/x.life_years
            replacements.append(dict(name=x.name,replacement_years=years,pv_replacement=math.fsum(cost/(1+discount_rate)**y for y in years),pv_salvage=salvage/(1+discount_rate)**study_years))
        rep=math.fsum(x['pv_replacement'] for x in replacements); sal=math.fsum(x['pv_salvage'] for x in replacements)
        lcc=investment+math.fsum(x['present_value'] for x in recurring)+rep-sal
        if not math.isfinite(lcc): raise ValueError('Nonfinite life cycle cost')
        return dict(investment=investment,discount_rate=discount_rate,study_years=study_years,construction_years=construction_years,recurring=recurring,replacements=replacements,pv_replacement=rep,pv_salvage=sal,lcc=lcc,basic_design_lcc=basic_design_lcc,net_savings=None if basic_design_lcc is None else basic_design_lcc-lcc)
    except (ValueError,OverflowError) as e: return ToolResult(False,str(e))
