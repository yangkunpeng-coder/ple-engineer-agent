"""Planar polyline networks with geometric connectivity and quantity diagnostics."""
import math
from typing import Annotated
from pydantic import Field
from shapely.geometry import Point
from shapely.ops import unary_union
from tools.cad_bim.geometry import GeometryModel, Id, XY, Ring, Path, Nonnegative, Obstacle, polygon, line, unique, fail
from tool_system.decorator import tool
from tool_system.types import ToolResult


class NetworkLine(GeometryModel):
    id: Id = Field(description="Unique polyline ID")
    type: Id = Field(description="Network type, e.g. road or mv_power")
    geom: Path = Field(description="Ordered centreline vertices in metres")
    width_m: Nonnegative | None = Field(default=None, description="Full corridor width in metres; omit for a zero-width utility")
    phase: Annotated[int, Field(ge=1, le=100)] = Field(default=1, description="Construction phase")


class NetworkEdge(GeometryModel):
    u: Id = Field(description="First node ID")
    v: Id = Field(description="Second node ID")
    type: Id = Field(description="Edge type")
    via: Id | None = Field(default=None, description="ID of the polyline realizing this edge, when applicable")


class NetworkGraph(GeometryModel):
    nodes: Annotated[list[Id], Field(max_length=200)] = Field(description="Distinct graph node IDs")
    edges: Annotated[list[NetworkEdge], Field(max_length=300)] = Field(description="Typed edges linking graph nodes")


class ConnectionPoint(GeometryModel):
    id: Id = Field(description="Point ID")
    point: XY = Field(description="Connection location in metres")
    max_distance_m: Nonnegative = Field(description="Maximum distance to a line of the selected network")


def validate_graph(graph, lines, buildings):
    if len(set(graph.nodes)) != len(graph.nodes): raise ValueError("Duplicate graph node IDs")
    nodes=set(graph.nodes)
    if not set(buildings)<=nodes: raise ValueError("Graph must contain every supplied building ID")
    ids={n.id for n in lines}
    for edge in graph.edges:
        if edge.u not in nodes or edge.v not in nodes or edge.u==edge.v: raise ValueError("Graph edge must reference two distinct existing nodes")
        if edge.via is not None and edge.via not in ids: raise ValueError("Graph edge references an unknown network ID")


@tool
def check_planar_network(lines: Annotated[list[NetworkLine], Field(min_length=1,max_length=60)],
                         network_type: Id,
                         join_tolerance_m: Nonnegative = 0,
                         min_segment_length_m: Nonnegative = 0,
                         points: Annotated[list[ConnectionPoint], Field(max_length=40)] | None = None,
                         obstacles: Annotated[list[Obstacle], Field(max_length=40)] | None = None,
                         parcel: Ring | None = None,
                         max_length_m: Nonnegative | None = None,
                         require_connected: bool = True) -> dict | ToolResult:
    """Check one network type at a time: geometric connectivity, segment lengths, point connection distances, exclusion conflicts and quantities. Joins are based on minimum distance between whole polylines, not only endpoints. Corridor area uses flat caps and mitred joins. To assess a phase, supply only active lines. No graph semantics, common-bus exceptions, turning radii or road frontage exceptions are inferred.

    Args:
        lines: Candidate polylines with types, optional full widths and phase tags.
        network_type: Exact type to select from lines, e.g. road.
        join_tolerance_m: Maximum gap between polylines that counts as a connection.
        min_segment_length_m: Minimum allowed length of every drawn segment.
        points: Connection points that must be within their supplied distances of the selected network.
        obstacles: Exclusions with extra buffers that the line/corridor must not enter.
        parcel: Optional parcel polygon; both centreline and full corridor must stay inside, no entrance exception.
        max_length_m: Optional cap on total drawn length (overlapping lengths counted separately).
        require_connected: Whether disconnected components constitute a violation.

    Returns:
        Drawn length, unique corridor area, connected components, point distances and first 40 violations plus total violation count.
    """
    try:
        unique(lines);unique(points or []);unique(obstacles or [])
        selected=[n for n in lines if n.type==network_type]
        if not selected: raise ValueError("No lines of requested type")
        paths=[line(n.geom) for n in selected]
        corridors=[p.buffer(n.width_m/2,cap_style="flat",join_style="mitre") if n.width_m else p for n,p in zip(selected,paths, strict=True)]
        blocked=[(o,polygon(o.polygon)) for o in obstacles or []]
        land=polygon(parcel) if parcel is not None else None
        violations=[]; eps=1e-7
        parent=list(range(len(paths)))
        def root(i):
            while parent[i]!=i:
                parent[i]=parent[parent[i]];i=parent[i]
            return i
        for i,p in enumerate(paths):
            n=selected[i]; c=corridors[i]
            for j in range(i):
                if p.distance(paths[j])<=join_tolerance_m+eps: parent[root(i)]=root(j)
            for k,(a,b) in enumerate(zip(n.geom,n.geom[1:], strict=False)):
                d=math.dist(a,b)
                if d+eps<min_segment_length_m: violations.append({"rule":"segment_length","id":n.id,"segment":k+1,"actual_m":d})
            if land is not None and not land.buffer(eps).covers(c): violations.append({"rule":"outside_parcel","id":n.id})
            for o,q in blocked:
                d=c.distance(q)
                # Interior/interior intersection also catches a zero-width line crossing a polygon.
                if c.relate_pattern(q,"T********") or d+eps<o.buffer_m:
                    violations.append({"rule":"exclusion","id":n.id,"obstacle":o.id,"actual_m":d})
        groups={}
        for i,n in enumerate(selected): groups.setdefault(root(i),[]).append(n.id)
        if require_connected and len(groups)>1: violations.append({"rule":"disconnected","component_count":len(groups)})
        distances=[]
        for point in points or []:
            d=min(p.distance(Point(point.point)) for p in paths)
            distances.append({"id":point.id,"distance_m":d})
            if d>point.max_distance_m+eps: violations.append({"rule":"connection_distance","id":point.id,"actual_m":d,"limit_m":point.max_distance_m})
        length=sum(p.length for p in paths)
        if max_length_m is not None and length>max_length_m+eps: violations.append({"rule":"length_cap","actual_m":length,"limit_m":max_length_m})
        return {"ok":not violations,"network_type":network_type,"length_m":length,
                "corridor_union_area_m2":unary_union(corridors).area,"components":list(groups.values()),
                "point_distances":distances,"violation_count":len(violations),"violations":violations[:40]}
    except ValueError as exc: return fail(exc)
