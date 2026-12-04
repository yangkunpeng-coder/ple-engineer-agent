"""Bounded rectilinear 3-D routing and conservative solid/network diagnostics (mm)."""
import itertools
import heapq
import math
from typing import Annotated

from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolResult
from tools.cad_bim.geometry import GeometryModel, Id

Coord = Annotated[float, Field(ge=-1e8, le=1e8, allow_inf_nan=False)]
Size = Annotated[float, Field(gt=0, le=1e7, allow_inf_nan=False)]
Gap = Annotated[float, Field(ge=0, le=1e7, allow_inf_nan=False)]
XYZ = tuple[Coord, Coord, Coord]
Pad = tuple[Gap, Gap, Gap]
Axis = Annotated[list[Coord], Field(min_length=1, max_length=120)]
EPS = 1e-7


class Box3D(GeometryModel):
    id: Id = Field(description="Unique box ID")
    low: XYZ = Field(description="Minimum world X,Y,Z in mm")
    high: XYZ = Field(description="Maximum world X,Y,Z in mm")


class Segment3D(GeometryModel):
    id: Id = Field(description="Unique segment ID")
    service: Id = Field(description="Network/service name")
    start: XYZ = Field(description="Centreline start in mm")
    end: XYZ = Field(description="Centreline end in mm, axis-aligned")
    section_mm: tuple[Size, Size] = Field(description="Full cross-section dimensions along the two remaining world axes in ascending X,Y,Z order; include insulation")


class Entry3D(GeometryModel):
    service: Id = Field(description="Network/service name")
    point: XYZ = Field(description="Required entry point in mm")


class Row3D(GeometryModel):
    id: Id = Field(description="Unique row/linear target ID")
    service: Id = Field(description="Service required along the target")
    start: XYZ = Field(description="Horizontal axis-aligned row start in mm")
    end: XYZ = Field(description="Horizontal row end in mm")
    max_across_mm: Gap = Field(description="Maximum perpendicular plan distance from row to parallel service centreline")
    min_fraction: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = Field(description="Required fraction of row length covered")


class Point3D(GeometryModel):
    id: Id = Field(description="Unique equipment/target ID")
    service: Id = Field(description="Service required near point")
    point: XYZ = Field(description="Equipment target in mm")
    max_distance_mm: Gap = Field(description="Maximum plan or 3-D distance to centreline")
    plan_only: bool = Field(default=True, description="Ignore Z in distance check if true")


class Separation3D(GeometryModel):
    service_a: Id = Field(description="First service")
    service_b: Id = Field(description="Second, different service")
    min_gap_mm: Gap = Field(description="Required edge-to-edge gap on at least one world axis")


def _valid_box(box):
    if any(a >= b for a, b in zip(box.low, box.high, strict=True)):
        raise ValueError(f"Box {box.id}: low must be strictly below high on all axes")
    return box.low, box.high


def _axis(a, b):
    changed = [i for i in range(3) if a[i] != b[i]]
    if len(changed) != 1:
        raise ValueError("Segments must be nonzero and exactly axis-aligned")
    return changed[0]


def _bounds(a, b, pad=(0, 0, 0)):
    return (tuple(min(x, y)-p for x, y, p in zip(a,b,pad, strict=True)),
            tuple(max(x, y)+p for x, y, p in zip(a,b,pad, strict=True)))


def _solid(segment):
    axis = _axis(segment.start, segment.end)
    widths = iter(segment.section_mm)
    pad = tuple(0 if i == axis else next(widths)/2 for i in range(3))
    return _bounds(segment.start, segment.end, pad)


def _overlap(a, b):
    return tuple(min(a[1][i], b[1][i])-max(a[0][i], b[0][i]) for i in range(3))


def _gap(a, b):
    return tuple(max(0, -v) for v in _overlap(a,b))


def _distance(a,b,plan=False):
    g = _gap(a,b)
    return math.hypot(*(g[:2] if plan else g))


@tool
def route_rectilinear_3d(start: XYZ, end: XYZ, x_levels_mm: Axis, y_levels_mm: Axis,
                         z_levels_mm: Axis, obstacles: Annotated[list[Box3D], Field(max_length=600)],
                         half_extent_mm: Pad = (0,0,0),
                         max_expansions: Annotated[int, Field(ge=1,le=25000)] = 12000,
                         max_box_tests: Annotated[int, Field(ge=1,le=2000000)] = 600000) -> dict | ToolResult:
    """Find a bounded shortest axis-aligned centreline on caller-selected nonuniform X/Y/Z levels in millimetres. A* uses sparse state, not a dense voxel model. Each edge uses a bounded per-coordinate obstacle index before exact box intersection; touching is blocked. Use conservative half extents including insulation and clearance on all axes. Only supplied levels plus endpoints are searched; no solution on this lattice does not prove physical infeasibility. Route one branch at a time.

    Args:
        start: Exact world start X,Y,Z in mm.
        end: Exact world end X,Y,Z in mm; must differ from start.
        x_levels_mm: Candidate X coordinates including corridor edges and detours; endpoints automatically inserted.
        y_levels_mm: Candidate Y coordinates in mm.
        z_levels_mm: Candidate elevations in mm; use only permitted tiers. Forbid transitions through prohibited zones with obstacles.
        obstacles: Closed axis-aligned exclusion boxes; include structures, other services and rule-specific forbidden space as appropriate.
        half_extent_mm: Conservative per-world-axis half extent plus clearance for this route; inflated even at segment ends.
        max_expansions: Hard cap on expanded graph vertices.
        max_box_tests: Hard cap on obstacle intersection tests.

    Returns:
        Status found, no_path or budget_exhausted; merged centreline vertices, length in mm, graph size and work counters (index comparisons separately from exact box tests). No partial path is presented as a valid route.
    """
    try:
        if start == end: raise ValueError("Start and end must differ")
        axes = [sorted(set(levels) | {start[i],end[i]}) for i,levels in enumerate((x_levels_mm,y_levels_mm,z_levels_mm))]
        shape = tuple(map(len,axes)); total = math.prod(shape)
        if total > 120000: raise ValueError("Lattice exceeds 120000 possible vertices; reduce level counts")
        if len({o.id for o in obstacles}) != len(obstacles): raise ValueError("Duplicate obstacle IDs")
        inflated=[]
        for o in obstacles:
            lo,hi=_valid_box(o)
            inflated.append((tuple(v-p for v,p in zip(lo,half_extent_mm, strict=True)),tuple(v+p for v,p in zip(hi,half_extent_mm, strict=True))))
        s=tuple(axes[i].index(start[i]) for i in range(3)); t=tuple(axes[i].index(end[i]) for i in range(3))
        def xyz(n): return tuple(axes[i][n[i]] for i in range(3))
        def h(n): return sum(abs(a-b) for a,b in zip(xyz(n),end, strict=True))
        # An axis-aligned edge is constant on two coordinates. An obstacle
        # excluded on either fixed coordinate cannot intersect that edge.
        # Precompute bounded one-dimensional lists, never dense 3-D voxels.
        # Keep endpoint checks on the full list for unchanged budget semantics.
        index = []
        for i, levels in enumerate(axes):
            index.append({v: [box for box in inflated if box[0][i]-EPS <= v <= box[1][i]+EPS]
                          for v in levels})
        index_tests = sum(shape)*len(inflated)
        tests=expanded=0
        def clear(a,b):
            nonlocal tests
            edge=_bounds(a,b)
            candidates = inflated if a == b else min(
                (index[i][a[i]] for i in range(3) if a[i] == b[i]), key=len)
            for box in candidates:
                if tests >= max_box_tests: raise InterruptedError
                tests += 1
                if min(_overlap(edge,box)) >= -EPS: return False
            return True
        def result(status,**kw): return {"status":status,"possible_vertices":total,"expanded":expanded,"box_tests":tests,"index_tests":index_tests,**kw}
        try:
            if not clear(start,start) or not clear(end,end): return result("no_path",reason="endpoint in inflated obstacle")
            queue: list[tuple[float, float, tuple[int, ...]]] = [(h(s),0,s)]
            dist: dict[tuple[int, ...], float] = {s:0}; parents={}; closed=set()
            while queue:
                _,g,n=heapq.heappop(queue)
                if n in closed or g != dist[n]: continue
                if n==t:
                    chain=[xyz(t)]
                    while n!=s:
                        n=parents[n]; chain.append(xyz(n))
                    chain.reverse(); merged=[chain[0]]; previous=None
                    for a,b in itertools.pairwise(chain):
                        direction=(_axis(a,b),b[_axis(a,b)]>a[_axis(a,b)])
                        if direction==previous: merged[-1]=b
                        else: merged.append(b)
                        previous=direction
                    return result("found",vertices_mm=merged,length_mm=g)
                if expanded>=max_expansions: return result("budget_exhausted",reason="expansion cap")
                closed.add(n); expanded+=1; a=xyz(n)
                for i in range(3):
                    for delta in (-1,1):
                        k=n[i]+delta
                        if not 0<=k<shape[i]: continue
                        m=(*n[:i], k, *n[i + 1:])
                        if m in closed: continue
                        b=xyz(m); new=g+abs(a[i]-b[i])
                        if new>=dist.get(m,math.inf) or not clear(a,b): continue
                        dist[m]=new;parents[m]=n;heapq.heappush(queue,(new+h(m),new,m))
            return result("no_path",reason="lattice exhausted")
        except InterruptedError: return result("budget_exhausted",reason="box-test cap")
    except ValueError as exc: return ToolResult(False,str(exc))


def _union_length(intervals):
    end=None; total=0
    for a,b in sorted(intervals):
        if end is None or a>end: total+=b-a; end=b
        elif b>end: total+=b-end;end=b
    return total


@tool
def check_rectilinear_network_3d(segments: Annotated[list[Segment3D], Field(min_length=1,max_length=600)],
                                  obstacles: Annotated[list[Box3D], Field(max_length=600)],
                                  entries: Annotated[list[Entry3D], Field(max_length=40)] | None = None,
                                  rows: Annotated[list[Row3D], Field(max_length=120)] | None = None,
                                  points: Annotated[list[Point3D], Field(max_length=120)] | None = None,
                                  separations: Annotated[list[Separation3D], Field(max_length=20)] | None = None,
                                  clash_tolerance_mm: Gap = 0,
                                  join_tolerance_mm: Gap = 0.001) -> dict | ToolResult:
    """Check axis-aligned route segments against supplied solid/exclusion boxes, other segments, entry connectivity, parallel row coverage, equipment proximity and cross-service separation. Rectangular solids use exact world boxes; circular pipe boxes are conservative. Touching is not a volume clash; overlapping by more than clash tolerance on all three axes is a clash, including same-service segments. No implicit sprinkler or building-code rules: encode forbidden regions as obstacles. Connectivity is centreline contact, not IFC ports. Bounded to 600 segments and 600 obstacle boxes.

    Args:
        segments: All candidate service segments with full world-axis cross sections (include insulation).
        obstacles: Physical or service-specific forbidden boxes. For service-specific exclusions call separately with that service only.
        entries: Required service entry points, one per service if checking entry reachability.
        rows: Horizontal linear service targets, checked by union of parallel projected coverage intervals.
        points: Required equipment proximity targets; use plan_only if elevation is irrelevant.
        separations: Optional service-pair minimum edge gap on at least one axis.
        clash_tolerance_mm: Overlap tolerance on each axis; zero flags any positive volumetric overlap.
        join_tolerance_mm: Maximum Euclidean centreline gap counted as network contact.

    Returns:
        Total length and components by service, entry distances, target coverage, point distances, violation count and first 40 violations. A pass applies only to supplied geometry and rules.
    """
    try:
        if len({s.id for s in segments})!=len(segments) or len({o.id for o in obstacles})!=len(obstacles): raise ValueError("Duplicate segment or obstacle IDs")
        if len({e.service for e in entries or []})!=len(entries or []): raise ValueError("Only one entry per service")
        solids=[_solid(s) for s in segments]; lines=[_bounds(s.start,s.end) for s in segments]
        boxes=[_valid_box(o) for o in obstacles]; groups={}
        for i,s in enumerate(segments): groups.setdefault(s.service,[]).append(i)
        rules={}
        for r in separations or []:
            key=tuple(sorted((r.service_a,r.service_b)))
            if key[0]==key[1] or key in rules: raise ValueError("Separation rules require distinct, nonduplicate service pairs")
            rules[key]=r.min_gap_mm
        count=0; violations=[]
        def issue(rule,**kw):
            nonlocal count
            count+=1
            if len(violations)<40: violations.append(dict(rule=rule,**kw))
        parent=list(range(len(segments)))
        def root(i):
            while parent[i]!=i: parent[i]=parent[parent[i]];i=parent[i]
            return i
        for i,s in enumerate(segments):
            for o,b in zip(obstacles,boxes, strict=True):
                if min(_overlap(solids[i],b))>clash_tolerance_mm+EPS: issue("obstacle_clash",segment=s.id,obstacle=o.id)
            for j in range(i):
                q=segments[j]; gap=_gap(solids[i],solids[j])
                if min(_overlap(solids[i],solids[j]))>clash_tolerance_mm+EPS: issue("segment_clash",a=s.id,b=q.id)
                if s.service==q.service:
                    if _distance(lines[i],lines[j])<=join_tolerance_mm+EPS: parent[root(i)]=root(j)
                else:
                    req=rules.get(tuple(sorted((s.service,q.service))))
                    if req is not None and max(gap)+EPS<req: issue("separation",a=s.id,b=q.id,gap_mm=max(gap),required_mm=req)
        summary={}
        for name,idx in groups.items():
            components=len({root(i) for i in idx})
            summary[name]={"length_mm":sum(math.dist(segments[i].start,segments[i].end) for i in idx),"components":components}
            if components>1: issue("disconnected",service=name,components=components)
        for e in entries or []:
            d=min((_distance((e.point,e.point),lines[i]) for i in groups.get(e.service,[])),default=None)
            if e.service in summary: summary[e.service]["entry_distance_mm"]=d
            if d is None or d>join_tolerance_mm+EPS: issue("entry_unreached",service=e.service,distance_mm=d)
        coverage=[]
        for r in rows or []:
            ax=_axis(r.start,r.end)
            if ax==2: raise ValueError("Row must be horizontal")
            across=1-ax; lo,hi=sorted((r.start[ax],r.end[ax])); intervals=[]
            for i in groups.get(r.service,[]):
                s=segments[i]
                if _axis(s.start,s.end)!=ax or abs(s.start[across]-r.start[across])>r.max_across_mm+EPS: continue
                a=max(lo,lines[i][0][ax]); b=min(hi,lines[i][1][ax])
                if b>a: intervals.append((a,b))
            fraction=_union_length(intervals)/(hi-lo)
            coverage.append(dict(id=r.id,service=r.service,fraction=fraction))
            if fraction+EPS<r.min_fraction: issue("row_coverage",id=r.id,service=r.service,fraction=fraction)
        distances=[]
        for p in points or []:
            d=min((_distance((p.point,p.point),lines[i],p.plan_only) for i in groups.get(p.service,[])),default=None)
            distances.append(dict(id=p.id,service=p.service,distance_mm=d))
            if d is None or d>p.max_distance_mm+EPS: issue("point_unserved",id=p.id,service=p.service,distance_mm=d)
        return dict(passed=count==0,services=summary,row_coverage=coverage,point_distances=distances,violation_count=count,violations=violations,
                    note="Coverage/proximity does not establish actual terminal connections; no IFC or code-compliance guarantee.")
    except ValueError as exc: return ToolResult(False,str(exc))
