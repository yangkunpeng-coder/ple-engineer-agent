"""Bounded, fixed-offset work-package scheduling with renewable resource calendars."""
import asyncio
from collections import defaultdict
import heapq
import json
from pathlib import PurePosixPath
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Name = Annotated[str, Field(min_length=1, max_length=100)]
Day = Annotated[int, Field(ge=0, le=1000)]
PositiveDays = Annotated[int, Field(ge=1, le=1000)]
Amount = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]

class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')

class _Activity(_Strict):
    id: Name
    offset: Day
    duration: PositiveDays
    daily: dict[Name, Amount] = Field(default_factory=dict, max_length=32)

class _Reservation(_Strict):
    resource: Name
    start: Day
    end: Day
    amount: Amount

class _Package(_Strict):
    id: Name
    activities: list[_Activity] = Field(min_length=1,max_length=100)
    reservations: list[_Reservation] = Field(default_factory=list,max_length=100)
    release: Day = 0

class _Edge(_Strict):
    before: Name
    after: Name
    lag: Day = 0

class _Programme(_Strict):
    horizon: PositiveDays
    capacities: dict[Name, Amount] = Field(min_length=1,max_length=32)
    packages: list[_Package] = Field(min_length=1,max_length=100)
    edges: list[_Edge] = Field(default_factory=list,max_length=3000)

class _Starts(_Strict):
    package_starts: dict[Name, Day] = Field(max_length=100)


class _Budget(Exception): pass


# Internal compiled representation; retain its tuple layout for existing callers.
_Compiled = tuple[dict[str, _Package], dict[str, tuple[str, _Activity]],
                  dict[str, list[tuple[str, int, float]]], dict[str, int], dict[str, int],
                  dict[str, dict[str, int]], dict[str, set[str]], dict[str, int], dict[str, float]]


def _compile(p: _Programme) -> _Compiled:
    packages = {g.id:g for g in p.packages}
    if len(packages)!=len(p.packages): raise ValueError('Duplicate package ID')
    acts: dict[str, tuple[str, _Activity]] = {}
    profiles: dict[str, list[tuple[str, int, float]]] = {}
    spans: dict[str, int] = {}; finish: dict[str, int] = {}; footprint: dict[str, float] = {}
    if sum(len(g.activities) for g in p.packages)>500 or sum(len(g.reservations) for g in p.packages)>1200:
        raise ValueError('Maximum 500 activities and 1200 reservations')
    cells=0
    for g in p.packages:
        rows: defaultdict[tuple[str, int], float] = defaultdict(float)
        def add(resource: str, start: int, end: int, amount: float, rows: defaultdict[tuple[str, int], float]) -> None:
            nonlocal cells
            if resource not in p.capacities: raise ValueError('Unknown resource: '+resource)
            if not 0<=start<end<=p.horizon: raise ValueError('Invalid relative resource interval')
            cells+=end-start
            if cells>250000: raise ValueError('Resource profile cell budget exceeded')
            if amount:
                for d in range(start,end): rows[(resource,d)]+=amount
        for a in g.activities:
            if a.id in acts: raise ValueError('Duplicate activity ID: '+a.id)
            if a.offset+a.duration>p.horizon: raise ValueError('Activity exceeds horizon: '+a.id)
            acts[a.id]=(g.id,a)
            for r,v in a.daily.items(): add(r,a.offset,a.offset+a.duration,v,rows)
        finish[g.id]=max(a.offset+a.duration for a in g.activities)
        for x in g.reservations: add(x.resource,x.start,x.end,x.amount,rows)
        spans[g.id]=max([finish[g.id]]+[x.end for x in g.reservations])
        # Check larger resource draws first, to reject impossible starts cheaply.
        ratio=lambda r,v:v/p.capacities[r] if p.capacities[r] else float('inf')
        profiles[g.id]=sorted(((r,d,v) for (r,d),v in rows.items()),key=lambda x:(-ratio(x[0],x[2]),x[1],x[0]))
        footprint[g.id]=sum(ratio(r,v) for (r,_d),v in rows.items())
    pred: dict[str, dict[str, int]] = {g: {} for g in packages}
    succ: dict[str, set[str]] = {g:set() for g in packages}
    for e in p.edges:
        if e.before not in acts or e.after not in acts: raise ValueError('Unknown activity in dependency')
        ga,a=acts[e.before]; gb,b=acts[e.after]
        lag=a.offset+a.duration+e.lag-b.offset
        if ga==gb:
            if lag>0: raise ValueError('Internal fixed offsets violate dependency: '+e.before+' -> '+e.after)
        else:
            pred[gb][ga]=max(lag,pred[gb].get(ga,lag));succ[ga].add(gb)
    degree={g:len(v) for g,v in pred.items()}; ready=[g for g,n in degree.items() if not n];heapq.heapify(ready); order=[]
    while ready:
        g=heapq.heappop(ready);order.append(g)
        for h in sorted(succ[g]):
            degree[h]-=1
            if not degree[h]:heapq.heappush(ready,h)
    if len(order)!=len(packages): raise ValueError('Cyclic package dependency graph; fixed-package planner requires an acyclic graph')
    tail: dict[str, int] = {}
    for g in reversed(order):tail[g]=max([finish[g]]+[pred[h][g]+tail[h] for h in succ[g]])
    return packages,acts,profiles,spans,finish,pred,succ,tail,footprint


def _audit(p: _Programme, c: _Compiled, starts: dict[str, int]) -> dict:
    packages,_,profiles,spans,_,pred,_,_,_=c
    if set(starts)!=set(packages):raise ValueError('Package starts must cover exactly all package IDs')
    daily={r:[0.0]*p.horizon for r in p.capacities}; violations=[]; count=0
    def report(item):
        nonlocal count
        count+=1
        if len(violations)<30:violations.append(item)
    rows=[]; reservation_rows=[]
    for g,group in packages.items():
        s=starts[g]
        if s<group.release or s+spans[g]>p.horizon:report(dict(kind='time_window',package=g,start=s,end=s+spans[g]))
        for other,lag in pred[g].items():
            if s<starts[other]+lag:report(dict(kind='precedence',package=g,predecessor_package=other,earliest=starts[other]+lag,actual=s))
        for r,d,v in profiles[g]:
            if 0<=s+d<p.horizon: daily[r][s+d]+=v
        for a in group.activities:rows.append(dict(activity_id=a.id,package_id=g,start_day=s+a.offset,finish_day=s+a.offset+a.duration,duration_days=a.duration))
        for x in group.reservations:reservation_rows.append(dict(package_id=g,resource=x.resource,start_day=s+x.start,finish_day=s+x.end,amount=x.amount))
    peaks={}
    for r,values in daily.items():
        cap=p.capacities[r]; peak=max(values); peaks[r]=dict(peak=peak,day=values.index(peak),capacity=cap)
        for d,v in enumerate(values):
            if v>cap+1e-9*max(1,cap):report(dict(kind='resource',resource=r,day=d,usage=v,capacity=cap))
    return dict(valid=count==0,violation_count=count,violation_examples=violations,activity_count=len(rows),package_count=len(packages),
                finish_day=max(x['finish_day'] for x in rows),reservation_finish_day=max(starts[g]+spans[g] for g in packages),
                resource_peaks=peaks,package_starts=starts,activities=rows,reservations=reservation_rows,daily_resources=daily)


def _plan(p: _Programme, c: _Compiled, budget: int) -> tuple[dict, dict | None]:
    packages,_,profiles,spans,finish,pred,succ,tail,footprint=c
    spent=0; best=None; attempts=0; exhausted=False
    impossible=[g for g,profile in profiles.items() if any(v>p.capacities[r]+1e-9*max(1,p.capacities[r]) for r,_d,v in profile)]
    if impossible:return dict(status='infeasible_fixed_package_resource',packages=impossible,checks=0,attempts=0),None
    priorities=[lambda g:(-tail[g],-footprint[g],g),lambda g:(-tail[g],footprint[g],g),lambda g:(-footprint[g],-tail[g],g),lambda g:(finish[g],-tail[g],g),lambda g:(g,),lambda g:(-finish[g],-tail[g],g)]
    for key in priorities:
        attempts+=1; degree={g:len(v) for g,v in pred.items()}; ready=[g for g,n in degree.items() if not n]
        daily={r:[0.0]*p.horizon for r in p.capacities}; starts={}
        try:
            while ready:
                g=min(ready,key=key);ready.remove(g)
                earliest=max([0,packages[g].release]+[starts[h]+lag for h,lag in pred[g].items()]); chosen=None
                for s in range(earliest,p.horizon-spans[g]+1):
                    spent+=1
                    if spent>budget:raise _Budget
                    for r,d,v in profiles[g]:
                        spent+=1
                        if spent>budget:raise _Budget
                        if daily[r][s+d]+v>p.capacities[r]+1e-9*max(1,p.capacities[r]):break
                    else: chosen=s;break
                if chosen is None:break
                starts[g]=chosen
                for r,d,v in profiles[g]:daily[r][chosen+d]+=v
                for h in sorted(succ[g]):
                    degree[h]-=1
                    if degree[h]==0:ready.append(h)
            if len(starts)==len(packages):
                score=(max(starts[g]+finish[g] for g in starts),sum(starts[g]+finish[g] for g in starts))
                if best is None or score<best[0]:best=(score,starts)
        except _Budget:
            exhausted=True;break
    if best is None:return dict(status='budget_exhausted' if exhausted else 'no_schedule_found',checks=min(spent,budget),attempts=attempts,optimal=False),None
    return dict(status='feasible',checks=min(spent,budget),attempts=attempts,budget_exhausted=exhausted,optimal=False),_audit(p,c,best[1])


async def _read(path: str, context: ToolContext) -> bytes:
    """Read a bounded JSON input file.

    Args:
        path: JSON file path in the task container.
        context: Harness-injected context for reading the file via TaskBridge.

    Returns:
        File bytes, limited to 2 MiB.
    """
    raw=await context.session.read_file(path)
    if len(raw)>2*1024*1024:raise ValueError('JSON input exceeds 2 MiB')
    return raw


def _summary(result: dict) -> dict:
    return {k:v for k,v in result.items() if k not in ('activities','reservations','daily_resources','package_starts')}


def _paths(output: str, *inputs: str) -> None:
    if not output.lower().endswith('.json') or PurePosixPath(output) in [PurePosixPath(x) for x in inputs]:
        raise ValueError('Output must be a distinct JSON path')


@tool
async def schedule_resource_packages(programme_path: str, output_path: str, context: ToolContext,
                                     check_budget: Annotated[int,Field(ge=1,le=5000000)]=2000000) -> dict | ToolResult:
    """Build a complete feasible fixed-offset work-package programme by bounded multi-priority serial scheduling. Daily renewable resources include crane hours, crews, stock, protected zones, and space reserved during idle/cure intervals. Not a global optimizer. All constraints are explicit; no engineering rules are inferred.

    Args:
        programme_path: Task JSON file: {horizon: integer days, capacities: {resource: daily_limit}, packages: [{id, release?: day, activities: [{id, offset, duration, daily?: {resource: amount_per_day}}], reservations?: [{resource, start, end, amount}]}], edges?: [{before: activity_id, after: activity_id, lag?: nonnegative days}]}. Offsets and reservations are relative to each package start; half-open intervals [start,end). Set daily crane hours to issued total divided by duration. Model curing as explicit offsets and stock during idle periods as reservations; use capacity 1 for exclusive spaces. All IDs unique, package-level dependency graph acyclic. Max 500 activities, 100 packages, 32 resources, 1000 days. Reservations must finish within horizon.
        output_path: Distinct task JSON output; complete feasible programme only, with package_starts, activities, reservations, daily_resources and audit summary. No write on failure.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        check_budget: Maximum candidate and resource-cell checks, shared across deterministic priority passes.

    Returns:
        Status, resource peaks, counts, completion day, budget usage and output reference. Feasible means verified against supplied fixed offsets, edges and resource caps only. No schedule found does not prove infeasibility; no optimality claim.
    """
    try:
        _paths(output_path,programme_path)
        p=_Programme.model_validate_json(await _read(programme_path,context),strict=True)
        c=await asyncio.to_thread(_compile,p)
        status,result=await asyncio.to_thread(_plan,p,c,check_budget)
        if result is None:return status
        if not result['valid']:return ToolResult(False,'Internal schedule audit failed; no output written')
        await context.session.write_file(output_path,json.dumps(result,ensure_ascii=False,allow_nan=False))
        return status|_summary(result)|{'output_path':output_path}
    except ValueError as exc:return ToolResult(False,str(exc)[:500])


@tool
async def audit_resource_packages(programme_path: str, starts_path: str, context: ToolContext,
                                  output_path: str | None=None) -> dict | ToolResult:
    """Replay a complete fixed-offset work-package programme independently of the scheduling heuristic, checking precedence, release dates, daily resource caps and reservations during idle periods. Missing packages are rejected.

    Args:
        programme_path: Same JSON problem definition as schedule_resource_packages (horizon, capacities, packages with relative activities and reservations, edges).
        starts_path: Task JSON file containing package_starts mapping each package ID to an integer start day; may be the planner's full JSON output. All other fields are ignored and recomputed.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        output_path: Optional distinct task JSON file for complete recomputed activities, daily resources, reservations and violation summary; written even if constraints fail.

    Returns:
        Validity for supplied constraints, counts, first 30 violations, resource peaks, activity and reservation finish days. Does not establish engineering compliance beyond supplied constraints.
    """
    try:
        if output_path is not None:_paths(output_path,programme_path,starts_path)
        p=_Programme.model_validate_json(await _read(programme_path,context),strict=True)
        raw=json.loads(await _read(starts_path,context))
        if not isinstance(raw,dict):raise ValueError('Starts file must contain a JSON object')
        starts=_Starts.model_validate({'package_starts':raw.get('package_starts')},strict=True).package_starts
        c=await asyncio.to_thread(_compile,p)
        result=await asyncio.to_thread(_audit,p,c,starts)
        if output_path is not None:await context.session.write_file(output_path,json.dumps(result,ensure_ascii=False,allow_nan=False))
        return _summary(result)|{'output_path':output_path}
    except ValueError as exc:return ToolResult(False,str(exc)[:500])
