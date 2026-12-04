"""CPU-only rectangular work-plane photometry using supplied LM-63 Type C data."""
import itertools
import asyncio
from bisect import bisect_right
import math
from typing import Annotated
from pydantic import BaseModel, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


def _parse_ies(data: bytes) -> tuple[list[float], list[float], list[list[float]], float, float]:
    if len(data)>1024*1024:
        raise ValueError('IES exceeds 1 MiB')
    lines=data.decode('utf-8-sig',errors='replace').splitlines()
    if not lines or not lines[0].strip().upper().startswith('IES'):
        raise ValueError('Expected LM-63 IES header')
    idx=next((i for i,l in enumerate(lines) if l.strip().upper().startswith('TILT=')),None)
    if idx is None or lines[idx].strip().upper()!='TILT=NONE':
        raise ValueError('Only TILT=NONE is supported')
    numbers=[float(x) for x in ' '.join(lines[idx+1:]).replace(',',' ').split()]
    if len(numbers)<13 or not all(math.isfinite(x) for x in numbers):
        raise ValueError('Invalid numeric IES header')
    _lamps,_lumens,mult,nv,nh,typ,units,*_=numbers[:10]
    if nv!=int(nv) or nh!=int(nh) or not 2<=nv<=361 or not 1<=nh<=361 or typ!=1 or mult<=0 or units not in (1,2):
        raise ValueError('Only bounded Type C IES tables with positive multiplier are supported')
    nv,nh=int(nv),int(nh)
    if len(numbers)!=13+nv+nh+nv*nh:
        raise ValueError('IES numeric count does not match angle and candela table dimensions')
    v=numbers[13:13+nv]; h=numbers[13+nv:13+nv+nh]
    if v[0]!=0 or v[-1]!=90 or any(b<=a for a,b in itertools.pairwise(v)) or h[0]!=0 or (nh>1 and h[-1] not in (90,180,360)) or any(b<=a for a,b in itertools.pairwise(h)):
        raise ValueError('Requires downward 0..90 degree vertical range and rotational, quadrant, bilateral or full-circle horizontal data')
    matrix=[[x*mult for x in numbers[13+nv+nh+i*nv:13+nv+nh+(i+1)*nv]] for i in range(nh)]
    if any(not math.isfinite(x) or not 0<=x<=1e12 for row in matrix for x in row):
        raise ValueError('Candela values must be finite, nonnegative and no greater than 1e12')
    avg=[matrix[0][j] if nh==1 else sum((matrix[i][j]+matrix[i+1][j])*.5*(h[i+1]-h[i]) for i in range(nh-1))/(h[-1]-h[0]) for j in range(nv)]
    flux=sum(2*math.pi*(math.cos(math.radians(a))-math.cos(math.radians(b)))*(avg[j]+avg[j+1])*.5 for j,(a,b) in enumerate(itertools.pairwise(v)))
    return v,h,matrix,flux,numbers[12]


def _interpolate(angles: list[float], x: float) -> tuple[int, float]:
    i=min(len(angles)-2,max(0,bisect_right(angles,x)-1))
    return i,(x-angles[i])/(angles[i+1]-angles[i])


def _intensity(v: list[float], h: list[float], matrix: list[list[float]], theta: float, phi: float) -> float:
    if theta>=90:
        return 0.0
    j,f=_interpolate(v,theta)
    a=matrix[0] if len(h)==1 else None
    if a is not None:
        return a[j]*(1-f)+a[j+1]*f
    if h[-1]==90:
        phi=abs(phi)%180
        phi=min(phi,180-phi)
    elif h[-1]==180:
        phi=phi%360
        phi=min(phi,360-phi)
    else:
        phi=phi%360
    i,g=_interpolate(h,phi)
    a,b=matrix[i],matrix[i+1]
    return (a[j]*(1-f)+a[j+1]*f)*(1-g)+(b[j]*(1-f)+b[j+1]*f)*g


class LuminairePosition(BaseModel):
    x_ft: float = Field(description='X coordinate relative to room origin, feet')
    y_ft: float = Field(description='Y coordinate relative to room origin, feet')
    mounting_height_ft: float = Field(gt=0,description='Height above finished floor, feet')
    rotation_deg: float = Field(default=0,description='Counterclockwise rotation of horizontal zero-degree plane from +X axis')


class RoomReflectance(BaseModel):
    floor: float = Field(ge=0,lt=1,description='Floor reflectance fraction')
    wall: float = Field(ge=0,lt=1,description='Wall reflectance fraction')
    ceiling: float = Field(ge=0,lt=1,description='Ceiling reflectance fraction')


def _calculate(data: bytes, width: float, depth: float, height: float, workplane: float,
               spacing: float, offset: float, llf: float, watts: float, fixtures: list[LuminairePosition],
               reflectance: RoomReflectance, budget: int) -> dict[str, int | float | list[int] | None]:
    v,h,matrix,flux,ies_watts=_parse_ies(data)
    if not all(math.isfinite(x) for x in (width,depth,height,workplane,spacing,offset,llf,watts)):
        raise ValueError('Room parameters must be finite')
    if spacing<0.001 or min(width,depth)<0.001 or height<0.001:
        raise ValueError('Room extents and grid spacing must be at least 0.001 ft')
    if workplane>=height or offset>min(width,depth)/2:
        raise ValueError('Work plane or first grid offset exceeds room')
    nx=max(1,math.floor((width-2*offset)/spacing+1e-9)+1)
    ny=max(1,math.floor((depth-2*offset)/spacing+1e-9)+1)
    if nx*ny*len(fixtures)>budget:
        raise ValueError('Calculation exceeds point-luminaire budget; split analysis or increase spacing if permitted')
    pre=[]
    for p in fixtures:
        if not all(math.isfinite(x) for x in (p.x_ft,p.y_ft,p.mounting_height_ft,p.rotation_deg)) or not (0<=p.x_ft<=width and 0<=p.y_ft<=depth and workplane+0.001<=p.mounting_height_ft<=height):
            raise ValueError('Luminaire must be inside room and above work plane')
        pre.append((p.x_ft,p.y_ft,p.mounting_height_ft-workplane,math.radians(p.rotation_deg%360)))
    total=0.; minimum=math.inf; maximum=0.
    for i in range(nx):
        x=offset+i*spacing
        for j in range(ny):
            y=offset+j*spacing
            direct=0.
            for px,py,z,rot in pre:
                dx,dy=x-px,y-py
                r=math.hypot(dx,dy)
                d=math.hypot(r,z)
                theta=math.degrees(math.atan2(r,z))
                phi=math.degrees(math.atan2(dy,dx)-rot) if r else 0.
                direct+=_intensity(v,h,matrix,theta,phi)*z/(d*d*d)
            direct*=llf
            total+=direct
            minimum=min(minimum,direct)
            maximum=max(maximum,direct)
    area=width*depth
    wall_area=2*height*(width+depth)
    surface=2*area+wall_area
    avg=total/(nx*ny)
    rho=(area*(reflectance.floor+reflectance.ceiling)+wall_area*reflectance.wall)/surface
    indirect=rho/(1-rho)*max(0.,flux*len(fixtures)*llf-avg*area)/surface
    return {'grid_points':nx*ny,'grid_shape':[nx,ny],'evaluations':nx*ny*len(fixtures),'quantity':len(fixtures),
            'luminaire_flux_lm':flux,'ies_input_watts':ies_watts,'input_watts_each':watts,
            'floor_area_ft2':area,'avg_direct_fc':avg,'indirect_fc':indirect,'avg_maintained_fc':avg+indirect,
            'min_fc':minimum+indirect,'max_fc':maximum+indirect,'uniformity_avg_to_min':(avg+indirect)/(minimum+indirect) if minimum+indirect>0 else None,
            'total_watts':watts*len(fixtures),'lpd_w_ft2':watts*len(fixtures)/area,'area_weighted_reflectance':rho}


@tool
async def calculate_room_photometry(ies_path: str, width_ft: Annotated[float,Field(gt=0,le=1000)],
                                     depth_ft: Annotated[float,Field(gt=0,le=1000)],
                                     ceiling_height_ft: Annotated[float,Field(gt=0,le=1000)],
                                     workplane_height_ft: Annotated[float,Field(ge=0,le=1000)],
                                     fixtures: Annotated[list[LuminairePosition],Field(min_length=1,max_length=500)],
                                     reflectance: RoomReflectance, light_loss_factor: Annotated[float,Field(gt=0,le=1)],
                                     input_watts: Annotated[float,Field(ge=0,le=100000)],
                                     grid_spacing_ft: Annotated[float,Field(gt=0,le=100)],
                                     grid_offset_ft: Annotated[float,Field(ge=0,le=100)], context: ToolContext,
                                     max_evaluations: Annotated[int,Field(ge=1,le=500000)] = 100000) -> dict | ToolResult:
    """Compute maintained illuminance of a rectangular room with one luminaire type, using downward Type C LM-63 candela tables (TILT=NONE, rotational, quadrant, bilateral or full-circle horizontal data). Uses bilinear interpolation, cosine inverse-square direct illuminance and a simplified uniform interreflection model from area-weighted reflectance and unused luminous flux. Not a full radiosity or obstruction model.

    Args:
        ies_path: LM-63 .ies file in task container.
        width_ft: Room X extent in feet.
        depth_ft: Room Y extent in feet.
        ceiling_height_ft: Ceiling height above floor in feet.
        workplane_height_ft: Horizontal work plane height above floor in feet.
        fixtures: Luminaire coordinates in feet relative to room origin, mounting height above floor, and optional orientation; all use this IES type.
        reflectance: Floor, wall and ceiling reflectance fractions from governing input data.
        light_loss_factor: Maintained illuminance multiplier from design basis.
        input_watts: Scheduled input power per luminaire, W, not inferred from rated lamp lumens.
        grid_spacing_ft: Horizontal grid spacing in feet; supply governing spacing.
        grid_offset_ft: First grid point offset from each room wall in feet; same minimum far-wall clearance.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        max_evaluations: Hard limit on point-luminaire pairs; no partial result if exceeded.

    Returns:
        Grid dimensions, integrated emitted lumens, maintained average and minimum footcandles, average/minimum uniformity, total power and lighting power density W/ft². No compliance judgement.
    """
    try:
        return await asyncio.to_thread(_calculate,await context.session.read_file(ies_path),width_ft,depth_ft,ceiling_height_ft,workplane_height_ft,grid_spacing_ft,grid_offset_ft,light_loss_factor,input_watts,fixtures,reflectance,max_evaluations)
    except (ValueError,OverflowError,ZeroDivisionError) as exc:
        return ToolResult(False,str(exc))
