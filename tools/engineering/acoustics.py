"""Point-source spreading and solid-prism line-of-sight screening."""
import math
from typing import Annotated
from pydantic import Field
from shapely.geometry import LineString, Point
from tools.cad_bim.geometry import GeometryModel, Id, Number, Ring, polygon, unique, fail
from tool_system.decorator import tool
from tool_system.types import ToolResult

XYZ = tuple[Number, Number, Number]


class SoundSource(GeometryModel):
    id: Id = Field(description="Source identifier")
    point: XYZ = Field(description="Source x,y,z in metres")
    sound_power_db: Annotated[float, Field(ge=-100, le=250, allow_inf_nan=False)] = Field(description="Sound power level in dB")


class Receiver(GeometryModel):
    id: Id = Field(description="Receiver identifier")
    point: XYZ = Field(description="Receiver x,y,z in metres")


class Screen(GeometryModel):
    id: Id = Field(description="Screen identifier; matching source or receiver ID is excluded from its own sightline")
    polygon: Ring = Field(description="Solid screen footprint in metres")
    top_z_m: Number = Field(description="Screen top elevation in metres")
    bottom_z_m: Number = Field(default=0, description="Screen bottom elevation in metres")


def _blocked(a, b, screens, excluded):
    # Intersect the horizontal projection, then check the vertical interval on each piece.
    if a[:2] == b[:2]:
        p = Point(a[:2])
        return [s.id for s, shape in screens if s.id not in excluded and shape.contains(p)
                and max(min(a[2],b[2]),s.bottom_z_m) < min(max(a[2],b[2]),s.top_z_m)]
    line = LineString([a[:2],b[:2]])
    hits=[]
    for s, shape in screens:
        if s.id in excluded: continue
        intersection=line.intersection(shape)
        parts=[intersection] if intersection.geom_type=="LineString" else list(getattr(intersection,"geoms",[]))
        for part in parts:
            if part.geom_type!="LineString" or part.length<1e-8: continue
            # A line merely grazing the side of a prism is not screening.
            if not shape.contains(part.interpolate(0.5,normalized=True)): continue
            ts=[line.project(Point(part.coords[i]),normalized=True) for i in [0,-1]]
            lo,hi=sorted(a[2]+t*(b[2]-a[2]) for t in ts)
            if hi>s.bottom_z_m+1e-8 and lo<s.top_z_m-1e-8:
                hits.append(s.id);break
    return hits


@tool
def calculate_screened_sound(sources: Annotated[list[SoundSource], Field(min_length=1,max_length=30)],
                             receivers: Annotated[list[Receiver], Field(min_length=1,max_length=15)],
                             screens: Annotated[list[Screen], Field(max_length=50)] | None = None,
                             insertion_loss_db: Annotated[float, Field(ge=0,le=100,allow_inf_nan=False)] = 10,
                             spreading_constant_db: Annotated[float, Field(ge=0,le=50,allow_inf_nan=False)] = 11,
                             limit_db: Number | None = None) -> dict | ToolResult:
    """Calculate free-field spherical spreading of point sound sources and energetic summation at each receiver. Credit one fixed insertion loss when the 3D sightline crosses a supplied solid screen (not per screen). Also reports blocked sightlines for screening studies; rerun with actual eye/source heights for visibility. No diffraction, atmospheric or ground correction.

    Args:
        sources: Source positions and sound power levels; use actual equipment elevations.
        receivers: Receiver positions including receiver height.
        screens: Solid screening prisms; do not include objects that are not eligible barriers.
        insertion_loss_db: Single attenuation credited to a screened source-receiver ray.
        spreading_constant_db: Constant C in Lp = Lw - 20 log10(distance_m) - C.
        limit_db: Optional cumulative sound level limit at each receiver.

    Returns:
        Receiver totals and compliance, individual contributions and blocker IDs for first 25 pairs, total pair count and truncation flag.
    """
    try:
        unique(sources);unique(receivers);unique(screens or [])
        solids=[]
        for s in screens or []:
            if s.top_z_m<=s.bottom_z_m: raise ValueError("Screen top must be above bottom")
            solids.append((s,polygon(s.polygon)))
        summaries=[];pairs=[];passed=True
        for r in receivers:
            levels=[]
            for s in sources:
                d=math.dist(s.point,r.point)
                if d<=0: raise ValueError("Source and receiver must not coincide")
                blockers=_blocked(s.point,r.point,solids,{s.id,r.id})
                lp=s.sound_power_db-20*math.log10(d)-spreading_constant_db-(insertion_loss_db if blockers else 0)
                levels.append(lp)
                if len(pairs)<25: pairs.append({"source":s.id,"receiver":r.id,"distance_m":d,"level_db":lp,"blocked":bool(blockers),"blockers":blockers[:3],"blocker_count":len(blockers)})
            peak=max(levels)
            total=peak+10*math.log10(sum(10**((v-peak)/10) for v in levels))
            ok=None if limit_db is None else total<=limit_db
            if ok is False: passed=False
            summaries.append({"receiver":r.id,"total_db":total,"within_limit":ok})
        count=len(sources)*len(receivers)
        return {"within_limit":None if limit_db is None else passed,"receivers":summaries,"pairs":pairs,"pair_count":count,"truncated":count>len(pairs)}
    except ValueError as exc: return fail(exc)
