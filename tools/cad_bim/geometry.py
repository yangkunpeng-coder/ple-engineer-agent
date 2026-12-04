"""Reusable planar geometry, layout diagnostics and straight-segment routing."""
import itertools
import heapq
import math
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from tool_system.decorator import tool
from tool_system.types import ToolResult

Number = Annotated[float, Field(allow_inf_nan=False)]
Nonnegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
XY = tuple[Number, Number]
Ring = Annotated[list[XY], Field(min_length=3, max_length=500)]
Path = Annotated[list[XY], Field(min_length=2, max_length=500)]
Id = Annotated[str, Field(min_length=1, max_length=80)]


class GeometryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Footprint(GeometryModel):
    id: Id = Field(description="Unique footprint identifier")
    polygon: Ring = Field(description="Exterior polygon vertices in metres, no holes")
    setback_m: Nonnegative = Field(default=0, description="Minimum distance from parcel boundary")
    min_area_m2: Nonnegative = Field(default=0, description="Minimum footprint area")
    max_aspect: Annotated[float, Field(ge=1, allow_inf_nan=False)] | None = Field(default=None, description="Maximum long-to-short side ratio of minimum rotated bounding rectangle")
    count_coverage: bool = Field(default=True, description="Include this footprint in total covered area")


class Obstacle(GeometryModel):
    id: Id = Field(description="Exclusion identifier")
    polygon: Ring = Field(description="Exterior polygon vertices in metres")
    buffer_m: Nonnegative = Field(default=0, description="Required additional clearance around exclusion")


class Separation(GeometryModel):
    a: Id = Field(description="First footprint ID")
    b: Id = Field(description="Second footprint ID")
    min_distance_m: Nonnegative = Field(description="Minimum edge-to-edge separation in metres")


def polygon(points: Ring) -> Polygon:
    p = Polygon(points)
    if not p.is_valid or p.is_empty or p.area <= 1e-9 or not math.isfinite(p.area):
        raise ValueError("Invalid, self-intersecting or zero-area polygon")
    return p


def line(points: Path) -> LineString:
    if any(a == b for a, b in itertools.pairwise(points)):
        raise ValueError("Consecutive duplicate vertices")
    l = LineString(points)
    if l.is_empty or not l.is_valid or l.length <= 1e-9 or not math.isfinite(l.length):
        raise ValueError("Invalid or zero-length polyline")
    return l


def unique(items):
    if len({x.id for x in items}) != len(items):
        raise ValueError("Duplicate IDs")


def fail(exc):
    return ToolResult(False, str(exc))


@tool
def check_site_layout(parcel: Ring, footprints: Annotated[list[Footprint], Field(min_length=1, max_length=40)],
                      obstacles: Annotated[list[Obstacle], Field(max_length=40)] | None = None,
                      separations: Annotated[list[Separation], Field(max_length=200)] | None = None,
                      max_coverage_ratio: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] | None = None) -> dict | ToolResult:
    """Check candidate planar building footprints against caller-supplied parcel, exclusions, setbacks, area, aspect, overlaps and separations. Use separately for each phase with the active footprints. Does not infer requirements from prose.

    Args:
        parcel: Exterior vertices of the lot polygon in metres, no holes.
        footprints: Candidate footprints, individual setbacks, area and aspect rules, and coverage flags.
        obstacles: Exclusion polygons and required buffers, applicable to all supplied footprints.
        separations: Explicit footprint pairs with minimum edge-to-edge distances.
        max_coverage_ratio: Optional maximum covered fraction of the parcel (0 to 1, not percent).

    Returns:
        Per-footprint area, centroid, boundary distance and aspect; sum of counted areas, union area, coverage fraction, total violations and first 40 violation records. A pass covers only supplied rules.
    """
    try:
        land = polygon(parcel)
        unique(footprints)
        unique(obstacles or [])
        shapes = {f.id: polygon(f.polygon) for f in footprints}
        blocked = [(o, polygon(o.polygon)) for o in obstacles or []]
        violations, metrics = [], []
        eps = 1e-7
        for f in footprints:
            p = shapes[f.id]
            dist = p.distance(land.boundary)
            rectangle = p.minimum_rotated_rectangle
            if not isinstance(rectangle, Polygon):
                raise ValueError("Degenerate footprint bounding rectangle")
            rect = list(rectangle.exterior.coords)
            sides = [math.dist(rect[i], rect[i+1]) for i in range(4)]
            aspect = max(sides) / min(sides)
            inside = land.covers(p)
            metrics.append({"id":f.id,"area_m2":round(p.area,6),"centroid":next(iter(p.centroid.coords)),
                            "boundary_distance_m":round(dist,6),"inside":inside,"aspect":round(aspect,6)})
            if not inside: violations.append({"rule":"outside_parcel","id":f.id})
            if dist + eps < f.setback_m: violations.append({"rule":"setback","id":f.id,"actual_m":dist,"required_m":f.setback_m})
            if p.area + eps < f.min_area_m2: violations.append({"rule":"min_area","id":f.id,"actual_m2":p.area,"required_m2":f.min_area_m2})
            if f.max_aspect is not None and aspect > f.max_aspect + eps: violations.append({"rule":"aspect","id":f.id,"actual":aspect,"limit":f.max_aspect})
            for o, q in blocked:
                d = p.distance(q)
                if p.intersection(q).area > eps or d + eps < o.buffer_m:
                    violations.append({"rule":"exclusion","id":f.id,"obstacle":o.id,"actual_m":d,"required_m":o.buffer_m})
        for i, a in enumerate(footprints):
            for b in footprints[i+1:]:
                area = shapes[a.id].intersection(shapes[b.id]).area
                if area > eps: violations.append({"rule":"overlap","a":a.id,"b":b.id,"area_m2":area})
        for r in separations or []:
            if r.a == r.b or r.a not in shapes or r.b not in shapes: raise ValueError("Separation must reference two distinct footprint IDs")
            d = shapes[r.a].distance(shapes[r.b])
            if d + eps < r.min_distance_m: violations.append({"rule":"separation","a":r.a,"b":r.b,"actual_m":d,"required_m":r.min_distance_m})
        counted = [shapes[f.id] for f in footprints if f.count_coverage]
        total = sum(p.area for p in counted)
        ratio = total / land.area
        if max_coverage_ratio is not None and ratio > max_coverage_ratio + eps:
            violations.append({"rule":"coverage","actual":ratio,"limit":max_coverage_ratio})
        return {"ok":not violations,"parcel_area_m2":land.area,"counted_area_m2":total,
                "union_area_m2":unary_union(counted).area,"coverage_ratio":ratio,"footprints":metrics,
                "violation_count":len(violations),"violations":violations[:40]}
    except ValueError as exc:
        return fail(exc)


@tool
def route_planar_path(parcel: Ring, start: XY, end: XY,
                      obstacles: Annotated[list[Obstacle], Field(max_length=40)] | None = None,
                      clearance_m: Nonnegative = 0,
                      boundary_clearance_m: Nonnegative = 0) -> dict | ToolResult:
    """Find a short straight-segment centreline inside a planar parcel using a visibility graph and Dijkstra search. Uses conservative mitred obstacle buffers; boundary touching is allowed. Not a road design or turning-radius solver. For a road, supply half the width plus desired safety margin as clearance; a frontage endpoint needs boundary_clearance_m=0.

    Args:
        parcel: Exterior vertices of the allowed region in metres, no holes.
        start: Start centreline point [x,y] in metres.
        end: End centreline point [x,y] in metres.
        obstacles: Exclusion polygons with individual extra buffers.
        clearance_m: Extra clearance added to every obstacle buffer, e.g. half road width.
        boundary_clearance_m: Inward offset of parcel boundary for centreline search; zero allows frontage endpoints.

    Returns:
        Found flag, polyline coordinates, length and vertex count, or explanation when no route or search limit reached.
    """
    try:
        if start == end: raise ValueError("Start and end must differ")
        unique(obstacles or [])
        land: BaseGeometry = polygon(parcel)
        if boundary_clearance_m: land = land.buffer(-boundary_clearance_m, join_style="mitre")
        blocks = [polygon(o.polygon).buffer(o.buffer_m + clearance_m, join_style="mitre") for o in obstacles or []]
        free = land.difference(unary_union(blocks))
        parts = [free] if isinstance(free, Polygon) else [p for p in getattr(free,"geoms",[]) if isinstance(p, Polygon)]
        part = next((p for p in parts if p.covers(Point(start)) and p.covers(Point(end))), None)
        if part is None: return {"found":False,"reason":"Endpoints are not in the same free-space polygon"}
        if part.covers(LineString([start,end])): return {"found":True,"path":[start,end],"length_m":math.dist(start,end),"vertex_count":2}
        vertices = [start,end]
        for ring in [part.exterior, *part.interiors]:
            vertices.extend((p[0], p[1]) for p in list(ring.coords)[:-1])
        vertices = list(dict.fromkeys(vertices))
        if len(vertices)>250: return {"found":False,"reason":"Visibility graph exceeds 250 vertices; simplify geometry"}
        adj = [[] for _ in vertices]
        # Tiny tolerance avoids roundoff at analytically coincident buffer vertices.
        safe = part.buffer(1e-8)
        for i, a in enumerate(vertices):
            for j in range(i+1,len(vertices)):
                b = vertices[j]
                if safe.covers(LineString([a,b])):
                    d = math.dist(a,b)
                    adj[i].append((j,d)); adj[j].append((i,d))
        heap=[(0.,0)]; dist={0:0.}; prev={}
        while heap:
            cost,u=heapq.heappop(heap)
            if cost>dist[u]: continue
            if u==1: break
            for v,w in adj[u]:
                if cost+w<dist.get(v,math.inf):
                    dist[v]=cost+w;prev[v]=u;heapq.heappush(heap,(cost+w,v))
        if 1 not in dist: return {"found":False,"reason":"No visibility path"}
        idx=[1]
        while idx[-1]!=0: idx.append(prev[idx[-1]])
        path=[vertices[i] for i in reversed(idx)]
        if not safe.covers(LineString(path)): raise ValueError("Computed route failed containment check")
        return {"found":True,"path":path,"length_m":dist[1],"vertex_count":len(vertices)}
    except ValueError as exc:
        return fail(exc)
