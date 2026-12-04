"""Bounded finite-choice optimization with shared additive limits and quantity discounts."""
import asyncio
from decimal import Decimal, localcontext
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.engineering.cable_thermal import Name

Number=Annotated[Decimal,Field(ge=0,le=Decimal('1000000000000'),max_digits=24,decimal_places=12,allow_inf_nan=False)]

class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')

class Choice(Model):
    id: Name
    feasible: bool = Field(description='Verified local feasibility, including any thermal coupling within a composite choice')
    conductor_cost: Number
    other_cost: Number
    conductor_length: Number
    resources: dict[Name,Number] = Field(default_factory=dict,max_length=100,description='Additive usage under named limits; e.g. VD contributions to each affected load path, tray width, duct occupancy')
    size_keys: Annotated[list[Name],Field(max_length=30)] = Field(default_factory=list,description='Distinct standardized sizes counted by the governing rule; exclude sizes exempt from limit')

class Group(Model):
    id: Name
    choices: Annotated[list[Choice],Field(min_length=1,max_length=300)]

class Programme(Model):
    groups: Annotated[list[Group],Field(min_length=1,max_length=64)]
    resource_limits: dict[Name,Number] = Field(default_factory=dict,max_length=100)
    max_distinct_sizes: Annotated[int,Field(ge=0,le=100)]
    discount_length_threshold: Number
    conductor_discount_fraction: Annotated[Decimal,Field(ge=0,lt=1,max_digits=12,decimal_places=10)]


def _optimize(m: Programme, budget: int) -> dict:
    with localcontext() as ctx:
        ctx.prec=64
        return _search(m,budget)

def _search(m: Programme, budget: int) -> dict:
    if len({g.id for g in m.groups})!=len(m.groups) or sum(len(g.choices) for g in m.groups)>5000:raise ValueError('Duplicate group IDs or candidate limit (5000) exceeded')
    for g in m.groups:
        if len({c.id for c in g.choices})!=len(g.choices):raise ValueError('Duplicate choice ID within group')
        if any(set(c.resources)-set(m.resource_limits) for c in g.choices):raise ValueError('Unknown resource name')
    # Two possible discount regimes. The lower bound assumes the discount even if it is not earned.
    discount=m.conductor_discount_fraction; keys=list(m.resource_limits); limits=tuple(m.resource_limits[k] for k in keys)
    groups=[]
    for g in m.groups:
        options=[]
        for c in g.choices:
            res=tuple(c.resources.get(k,Decimal(0)) for k in keys); sizes=frozenset(c.size_keys)
            if c.feasible and len(sizes)<=m.max_distinct_sizes and all(a<=b for a,b in zip(res,limits, strict=True)):
                options.append((c,res,sizes,c.other_cost+c.conductor_cost*(1-discount)))
        if not options:return dict(status='infeasible',optimal=False,reason='No locally feasible choice for '+g.id,visited=0)
        groups.append((g.id,sorted(options,key=lambda x:(x[3],x[0].id))))
    # Constrained/composite groups first; small branching factors early.
    groups.sort(key=lambda g:(len(g[1]),g[0]))
    n=len(groups); lower=[Decimal(0)]*(n+1); maxlen=[Decimal(0)]*(n+1); minres=[tuple(Decimal(0) for _ in keys) for _ in range(n+1)]
    for i in reversed(range(n)):
        opts=groups[i][1];lower[i]=lower[i+1]+min(o[3] for o in opts);maxlen[i]=maxlen[i+1]+max(o[0].conductor_length for o in opts)
        minres[i]=tuple(a+min(o[1][j] for o in opts) for j,a in enumerate(minres[i+1]))
    best: tuple[Decimal, tuple[tuple[str, str], ...], tuple[Decimal, ...], frozenset[str], Decimal, Decimal, Decimal, Decimal] | None = None
    visited=0; exhausted=False
    def dfs(i: int, usage: tuple[Decimal, ...], sizes: frozenset[str], cc: Decimal, other: Decimal, length: Decimal, path: list[tuple[str, str]]) -> None:
        nonlocal best,visited,exhausted
        if exhausted:return
        if any(a+b>lim for a,b,lim in zip(usage,minres[i],limits, strict=True)):return
        bound=other+cc*(1-discount)+lower[i]
        if length+maxlen[i]<m.discount_length_threshold:bound+=cc*discount
        if best is not None and bound>=best[0]:return
        if i==n:
            deduction=cc*discount if length>=m.discount_length_threshold else Decimal(0)
            total=cc+other-deduction
            if best is None or total<best[0]:best=(total,tuple(path),usage,sizes,cc,other,length,deduction)
            return
        gid,opts=groups[i]
        for c,res,ss,_ in opts:
            if visited>=budget:exhausted=True;return
            visited+=1
            ns=sizes|ss
            if len(ns)>m.max_distinct_sizes:continue
            nu=tuple(a+b for a,b in zip(usage,res, strict=True))
            if any(a>b for a,b in zip(nu,limits, strict=True)):continue
            dfs(i+1,nu,ns,cc+c.conductor_cost,other+c.other_cost,length+c.conductor_length,[*path, (gid, c.id)])
            if exhausted:return
    dfs(0,tuple(Decimal(0) for _ in keys),frozenset(),Decimal(0),Decimal(0),Decimal(0),[])
    if best is None:return dict(status='budget_exhausted' if exhausted else 'infeasible',optimal=False,visited=visited)
    total,path,usage,sizes,cc,other,length,deduction=best
    return dict(status='feasible_budget_exhausted' if exhausted else 'optimal',optimal=not exhausted,visited=visited,
                selected=dict(path),resource_usage={k:str(v) for k,v in zip(keys,usage, strict=True)},distinct_sizes=sorted(sizes),
                conductor_cost=str(cc),other_cost=str(other),conductor_length=str(length),discount=str(deduction),total_cost=str(total),
                optimistic_lower_bound=str(lower[0]),scope='Supplied locally feasible discrete choices and explicit additive constraints only')

@tool
async def optimize_cable_program(context: ToolContext, programme: Programme | None = None,
                                 programme_path: str | None = None,
                                 search_budget: Annotated[int,Field(ge=1,le=300000)] = 100000) -> dict | ToolResult:
    """Minimize installed cost of discrete candidate groups under shared additive limits, distinct-size standardization and an all-conductor quantity discount. Exactly one choice per group; combine thermally coupled circuits and duct assignments into a single composite group with verified internal feasibility. Model each cumulative voltage-drop path as a separate additive limit, adding upstream contribution to every dependent path (omit upstream contributions where reset is required). Model tray total OD, duct exclusivity and other additive limits explicitly. No automatic electrical constraint inference or nonlinear thermal search. Bounded branch-and-bound with an optimistic discounted lower bound; never reports optimality when budget exhausted.

    Args:
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        programme: Inline model with groups of locally verified choices, each containing conductor cost, other cost, total conductor length, named resource usage, and counted size keys; resource_limits, max_distinct_sizes, discount_length_threshold and conductor_discount_fraction at programme level. Include composite choices for coupled systems. Decimal quantities can be supplied as JSON numbers or strings; nonnegative only, at most 12 decimal places. Use exactly one input source.
        programme_path: Alternative task JSON file with the same schema, max 2 MiB. Up to 5000 choices across 64 groups and 100 shared limits. Round resource contributions conservatively if needed; no implicit tolerance.
        search_budget: Maximum candidate transitions, 1 to 300000; bounded search returns best verified incumbent if any, even without proof of optimality.

    Returns:
        Status, selected IDs, total resource usage, distinct sizes, conductor and other costs, length, discount and final cost as decimal strings, lower bound, and search count. Optimality only within supplied choices; exhausted without an incumbent is not infeasibility.
    """
    try:
        if (programme is None)==(programme_path is None):raise ValueError('Supply exactly one programme source')
        if programme_path is not None:
            raw=await context.session.read_file(programme_path)
            if len(raw)>2*1024*1024:raise ValueError('Programme exceeds 2 MiB')
            programme=Programme.model_validate_json(raw)
        if programme is None: raise ValueError("Missing programme")
        return await asyncio.to_thread(_optimize,programme,search_budget)
    except (ValueError,TypeError,OverflowError) as e:return ToolResult(False,str(e)[:500])
