"""Auditable construction estimate roll-ups and graduated surety premium."""
from decimal import Decimal, localcontext
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Money=Annotated[Decimal,Field(ge=0,le=10**12,allow_inf_nan=False)]
Pct=Annotated[Decimal,Field(ge=0,le=100,allow_inf_nan=False)]
Name=Annotated[str,Field(min_length=1,max_length=80)]
class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')
class CostAlternative(Model):
    id: Name
    length_ft: Annotated[Decimal,Field(gt=0,le=10**9,allow_inf_nan=False)]
    labor_usd: Money
    equipment_usd: Money
    material_usd: Money
    subcontract_usd: Money
    selected: bool=False
class ProfitFactor(Model):
    name: Name
    weight: Annotated[Decimal,Field(ge=0,le=1,allow_inf_nan=False)]
    rate_pct: Pct
class BondTier(Model):
    width_usd: Money|None
    rate_pct: Pct

@tool
def calculate_construction_rollup(alternatives: Annotated[list[CostAlternative],Field(min_length=1,max_length=60)],
                                   jooh_pct: Pct, hooh_pct: Pct,
                                   profit_factors: Annotated[list[ProfitFactor],Field(min_length=1,max_length=20)],
                                   bond_tiers: Annotated[list[BondTier],Field(min_length=1,max_length=20)],
                                   bond_surcharge_pct: Pct, escalation_factor: Annotated[Decimal,Field(gt=0,le=10,allow_inf_nan=False)],
                                   contingency_pct: Pct, sioh_pct: Pct) -> dict|ToolResult:
    """Compute sequential construction estimate markups, weighted profit and graduated surety premium. Bond is calculated on the selected programme's total before bond, then the same effective bond rate applies to every alternative. SIOH is calculated on contract cost plus contingency. All rates and selection flags are explicit; no price or standards database. Use the stated order only where supported by the governing estimate basis.

    Args:
        alternatives: Distinct alternative IDs, route length and direct cost components; selected flags identify one complete programme for bond calculation, not an optimization objective.
        jooh_pct: Job office overhead percent of direct cost.
        hooh_pct: Home office overhead percent of direct plus job office overhead.
        profit_factors: Factor names, fractional weights summing to one and percentage rates.
        bond_tiers: Ordered marginal premium brackets with width in dollars, not cumulative ceilings; last width must be null for unlimited bracket. Rates are percentages, not dollars per thousand.
        bond_surcharge_pct: Percentage increase applied to graduated premium after base computation.
        escalation_factor: Multiplicative factor on subtotal including bond; may be below one for deflation.
        contingency_pct: Design contingency percent of contract cost.
        sioh_pct: Supervision, inspection and overhead percent of contract cost plus contingency.

    Returns:
        Weighted profit percentage, selected pre-bond cost, premium, effective rate and sequential cost lines for every alternative, without intermediate rounding (decimal strings). Caller ensures selected alternatives are mutually consistent.
    """
    if len({a.id for a in alternatives})!=len(alternatives): return ToolResult(False,'Duplicate alternative IDs')
    if not any(a.selected for a in alternatives): return ToolResult(False,'Select complete programme for effective bond calculation')
    if any(t.width_usd is None or t.width_usd<=0 for t in bond_tiers[:-1]) or bond_tiers[-1].width_usd is not None: return ToolResult(False,'Positive finite tiers followed by unlimited tier required')
    if len({p.name for p in profit_factors})!=len(profit_factors) or sum(p.weight for p in profit_factors)!=1: return ToolResult(False,'Unique profit factors and weights summing to one required')
    with localcontext() as ctx:
        ctx.prec=36
        hundred=Decimal(100); profit_pct=sum(p.weight*p.rate_pct for p in profit_factors)
        def subtotal(a):
            direct=a.labor_usd+a.equipment_usd+a.material_usd+a.subcontract_usd
            j=direct*jooh_pct/hundred; h=(direct+j)*hooh_pct/hundred; p=(direct+j+h)*profit_pct/hundred
            return direct,j,h,p
        base=sum(sum(subtotal(a)) for a in alternatives if a.selected)
        if base<=0: return ToolResult(False,'Selected pre-bond cost must be positive')
        remaining=base; premium=Decimal(0)
        for t in bond_tiers:
            portion=remaining if t.width_usd is None else min(remaining,t.width_usd)
            premium+=portion*t.rate_pct/hundred; remaining-=portion
        premium*=1+bond_surcharge_pct/hundred; rate=premium/base
        rows=[]
        def outval(v): return format(v,'f')
        for a in alternatives:
            direct,j,h,p=subtotal(a); pre=direct+j+h+p; bond=pre*rate
            esc=(pre+bond)*(escalation_factor-1); contract=pre+bond+esc; cont=contract*contingency_pct/hundred
            sioh=(contract+cont)*sioh_pct/hundred; total=contract+cont+sioh
            rows.append({'id':a.id,**{k:outval(v) for k,v in zip(['direct_cost_usd','jooh_usd','hooh_usd','profit_usd','bond_usd','escalation_usd','contract_cost_usd','contingency_usd','sioh_usd','total_project_cost_usd','cost_per_lf_usd'],[direct,j,h,p,bond,esc,contract,cont,sioh,total,total/a.length_ft], strict=True)}})
        # Return compact decimal results with explicit presentation precision, enough for estimate verification.
        def compact(v): return format(Decimal(v).quantize(Decimal('0.000001')),'f')
        rows=[{k:(v if k=='id' else compact(v)) for k,v in row.items()} for row in rows]
        import json
        result=dict(profit_pct=outval(profit_pct),selected_prebond_usd=outval(base),premium_usd=outval(premium),effective_bond_pct=outval(rate*hundred),alternatives=rows,detail_precision_usd='0.000001')
        if len(json.dumps(result))>18000: return ToolResult(False,'Result exceeds output budget; reduce alternatives while retaining selected programme')
        return result
