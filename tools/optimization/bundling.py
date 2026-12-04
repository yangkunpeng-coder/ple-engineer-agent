"""Deterministic, bounded bin packing of indivisible groups."""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool


class BundleGroup(BaseModel):
    model_config = ConfigDict(extra='forbid')
    group_id: str = Field(min_length=1,max_length=64,description='Unique indivisible group ID (e.g. discipline)')
    size: int = Field(ge=0,le=10**12,description='Combined group size in a common integer unit (e.g. bytes)')
    count: int = Field(ge=1,le=100000,description='Number of items in this group')


@tool
def pack_indivisible_groups(groups: Annotated[list[BundleGroup],Field(min_length=1,max_length=60)],
                            capacity: Annotated[int,Field(ge=1,le=10**12)],
                            count_capacity: Annotated[int,Field(ge=1,le=100000)] | None = None,
                            node_budget: Annotated[int,Field(ge=1,le=100000)] = 20000) -> dict:
    """Minimize the number of capacity-limited bundles of indivisible groups. Starts with first-fit decreasing and optionally improves it by bounded branch-and-bound; never splits groups.

    Args:
        groups: Groups with combined integer size and number of items. Group identifiers must be unique.
        capacity: Maximum total size per bundle, in the same integer units as groups.
        count_capacity: Optional maximum item count per bundle, independent of size.
        node_budget: Maximum search nodes; returns a feasible incumbent even when budget runs out, not a false optimality claim.

    Returns:
        Bundle membership and totals, bundle-count lower bound, optimality proof flag and search budget status. Infeasible individual groups are reported explicitly.
    """
    if len({g.group_id for g in groups})!=len(groups):
        raise ValueError('Duplicate group ID')
    count_cap=count_capacity if count_capacity is not None else sum(g.count for g in groups)
    oversized=[g.group_id for g in groups if g.size>capacity or g.count>count_cap]
    if oversized:
        return {'status':'infeasible','oversized_groups':oversized,'bundles':[],'optimal':False}
    ordered=sorted(groups,key=lambda g:(-max(g.size*count_cap,g.count*capacity),-g.size,-g.count,g.group_id))
    bins=[]
    for g in ordered:
        for b in bins:
            if b[0]+g.size<=capacity and b[1]+g.count<=count_cap:
                b[0]+=g.size;b[1]+=g.count;b[2].append(g.group_id);break
        else:
            bins.append([g.size,g.count,[g.group_id]])
    best=[[b[0],b[1],list(b[2])] for b in bins]
    size_total=sum(g.size for g in groups); count_total=sum(g.count for g in groups)
    lower=max(1,(size_total+capacity-1)//capacity,(count_total+count_cap-1)//count_cap)
    nodes=0; exhausted=False
    active=[]
    def visit(i):
        nonlocal best,nodes,exhausted
        if len(best)==lower or exhausted or len(active)>=len(best):
            return
        if nodes>=node_budget:
            exhausted=True;return
        nodes+=1
        if i==len(ordered):
            best=[[b[0],b[1],list(b[2])] for b in active];return
        g=ordered[i]
        equivalent=set()
        for b in active:
            state=(b[0],b[1])
            if state in equivalent:continue
            equivalent.add(state)
            if b[0]+g.size<=capacity and b[1]+g.count<=count_cap:
                b[0]+=g.size;b[1]+=g.count;b[2].append(g.group_id)
                visit(i+1)
                b[0]-=g.size;b[1]-=g.count;b[2].pop()
                if exhausted or len(best)==lower:return
        if len(active)+1<len(best):
            active.append([g.size,g.count,[g.group_id]])
            visit(i+1)
            active.pop()
    visit(0)
    optimal=len(best)==lower or not exhausted
    return {'status':'optimal' if optimal else 'budget_exhausted','optimal':optimal,'bundle_count':len(best),
            'lower_bound':len(best) if optimal else lower,'search_nodes':nodes,
            'bundles':[{'bundle':i+1,'size':b[0],'count':b[1],'groups':b[2]} for i,b in enumerate(best)]}
