"""Exact finite-candidate optimization of ordered foundation groups and shared rig charges."""
import itertools
import json
from decimal import Decimal
from math import ceil
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Name=Annotated[str,Field(min_length=1,max_length=64)]
Cost=Annotated[Decimal,Field(ge=0,le=Decimal('1000000000000'),max_digits=18,decimal_places=4,allow_inf_nan=False)]
Number=Annotated[float,Field(ge=0,le=1e9,allow_inf_nan=False)]


class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')


class Candidate(Model):
    candidate_id: Name
    settlement_in: Number
    cost: Cost = Field(description='Individual fully priced candidate, excluding shared charges')
    feasible: bool = Field(description='Caller-confirmed satisfaction of all individual hard constraints')


class Unit(Model):
    unit_id: Name
    station_ft: Number = Field(description='Along-line coordinate; strictly increasing within scenario')
    candidates: Annotated[list[Candidate],Field(min_length=1,max_length=100)]


class Scenario(Model):
    scenario_id: Name
    bearing_depth_in: Number
    improved: bool = Field(description='Whether this scenario consumes one improved-pad slot')
    fixed_cost: Cost = Field(description='Shared costs for this pad, excluding rig mobilization; e.g. testing and dewatering')
    units: Annotated[list[Unit],Field(min_length=1,max_length=20)]


class Pad(Model):
    pad_id: Name
    scenarios: Annotated[list[Scenario],Field(min_length=1,max_length=30)]


@tool
def optimize_foundation_program(pads: Annotated[list[Pad],Field(min_length=1,max_length=12)],
                                max_angular_distortion: Annotated[float,Field(gt=0,le=.1,allow_inf_nan=False)],
                                max_total_settlement_in: Number,
                                pads_per_rig: Annotated[int,Field(ge=1,le=12)],
                                mobilisation_cost_per_rig: Cost,
                                transition_budget: Annotated[int,Field(ge=1,le=300000)] = 100000) -> dict | ToolResult:
    """Choose minimum-cost supplied discrete footing candidates with common pad scenarios, adjacent differential settlement constraints, and shared rig mobilization. Dynamic programming on the ordered foundation line, followed by campus DP on improved-pad count. This is not geometry generation, and optimality is limited to explicitly supplied feasible candidates and assumptions.

    Args:
        pads: Each pad has alternatives representing one common bearing depth and improvement status, shared pad charges and the same ordered foundation IDs and stations. Each candidate needs an ID, computed settlement, cost and verified local feasibility. Up to 4000 candidates overall.
        max_angular_distortion: Allowable adjacent difference in settlement divided by station spacing, same units (e.g. 1/500).
        max_total_settlement_in: Maximum individual total settlement, inches.
        pads_per_rig: Maximum improved pads served per rig; assumes rigs interchangeable and no other scheduling constraints.
        mobilisation_cost_per_rig: Fixed charge for each whole mobilized rig, in same currency as candidate costs.
        transition_budget: Maximum adjacent candidate pair checks. Exhaustion returns explicit status, never a false optimality or feasibility claim.

    Returns:
        Best supplied alternative per pad and improvement status, selected candidate IDs, individual and shared costs, adjacent distortion, rig assignments, total programme cost and optimality scope. Infeasible or exhausted search is explicitly reported.
    """
    if len({p.pad_id for p in pads})!=len(pads): raise ValueError('Duplicate pad ID')
    if sum(len(u.candidates) for p in pads for s in p.scenarios for u in s.units)>4000:
        return ToolResult(False,'Candidate limit exceeded (4000); narrow alternatives')
    checked=0; pad_options=[]
    for p in pads:
        if len({s.scenario_id for s in p.scenarios})!=len(p.scenarios): raise ValueError('Duplicate scenario ID')
        signature=[(u.unit_id,u.station_ft) for u in p.scenarios[0].units]
        if len({x[0] for x in signature})!=len(signature) or any(b[1]<=a[1] for a,b in itertools.pairwise(signature)):
            raise ValueError('Units must have unique IDs and increasing stations')
        opts={}
        for s in p.scenarios:
            if [(u.unit_id,u.station_ft) for u in s.units]!=signature: raise ValueError('Scenarios must cover same ordered units')
            for u in s.units:
                if len({c.candidate_id for c in u.candidates})!=len(u.candidates): raise ValueError('Duplicate candidate ID in unit')
            states=[(c.cost,[c]) for c in s.units[0].candidates if c.feasible and c.settlement_in<=max_total_settlement_in]
            for prev,u in itertools.pairwise(s.units):
                next_states=[]; dist=12*(u.station_ft-prev.station_ft)
                for c in u.candidates:
                    if not c.feasible or c.settlement_in>max_total_settlement_in: continue
                    best=None
                    for old,path in states:
                        if checked>=transition_budget:
                            return dict(status='budget_exhausted',optimal=False,transitions=checked)
                        checked+=1
                        if abs(path[-1].settlement_in-c.settlement_in)/dist>max_angular_distortion: continue
                        total=old+c.cost
                        if best is None or total<best[0]: best=(total,[*path, c])
                    if best is not None: next_states.append(best)
                states=next_states
                if not states: break
            if not states: continue
            local,path=min(states,key=lambda x:x[0]); value=local+s.fixed_cost
            old=opts.get(s.improved)
            if old is None or value<old['cost']:
                opts[s.improved]=dict(cost=value,scenario=s,path=path,individual_cost=local)
        if not opts: return dict(status='infeasible_supplied_candidates',pad_id=p.pad_id,optimal=False,transitions=checked)
        pad_options.append(opts)
    # For each count of improved pads, retain cheapest programme before rig cost.
    states={0:(Decimal(0),[])}
    for opts in pad_options:
        nxt={}
        for n,(cost,path) in states.items():
            for improved,option in opts.items():
                k=n+int(improved); value=cost+option['cost']
                if k not in nxt or value<nxt[k][0]: nxt[k]=(value,[*path, option])
        states=nxt
    n,(base,path)=min(states.items(),key=lambda item:item[1][0]+ceil(item[0]/pads_per_rig)*mobilisation_cost_per_rig)
    rigs=ceil(n/pads_per_rig); mob=rigs*mobilisation_cost_per_rig
    rows=[]; improved_ids=[]
    for p,opts,o in zip(pads,pad_options,path, strict=True):
        s=o['scenario']; cs=o['path']
        if s.improved: improved_ids.append(p.pad_id)
        distortions=[abs(b.settlement_in-a.settlement_in)/(12*(v.station_ft-u.station_ft)) for (a,b),(u,v) in zip(itertools.pairwise(cs),itertools.pairwise(s.units), strict=True)]
        rows.append(dict(pad_id=p.pad_id,scenario_id=s.scenario_id,bearing_depth_in=s.bearing_depth_in,improved=s.improved,
                         cost=str(o['cost']),fixed_cost=str(s.fixed_cost),
                         spread_option_cost=str(opts[False]['cost']) if False in opts else None,
                         improved_option_cost=str(opts[True]['cost']) if True in opts else None,
                         max_adjacent_distortion=max(distortions,default=0),selected=[dict(unit_id=u.unit_id,candidate_id=c.candidate_id,settlement_in=c.settlement_in,cost=str(c.cost)) for u,c in zip(s.units,cs, strict=True)]))
    result=dict(status='optimal_over_supplied_candidates',optimal=True,transitions=checked,pads=rows,rigs_mobilised=rigs,
                rig_assignments={f'RIG-{i+1}':improved_ids[i*pads_per_rig:(i+1)*pads_per_rig] for i in range(rigs)},
                subtotal=str(base),mobilisation_cost=str(mob),total_cost=str(base+mob))

    if len(json.dumps(result,ensure_ascii=False))>18000:
        return ToolResult(False,'Result exceeds output budget; shorten identifiers or split independent programmes')
    return result
