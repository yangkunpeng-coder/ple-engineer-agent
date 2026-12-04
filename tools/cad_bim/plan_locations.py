"""Map caller-supplied point locations onto drawing grids and reference geometry."""
import asyncio
import csv
import io
import math
from bisect import bisect_right
from pathlib import PurePosixPath
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import Point

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.cad_bim.geometry import XY, Ring, Path, polygon, line
from tools.data.tabular import _csv_text

Key=Annotated[str,Field(min_length=1,max_length=100)]
Num=Annotated[float,Field(allow_inf_nan=False)]


class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')


class PlanPoint(Model):
    id: Key = Field(description='Unique input location ID')
    xy: XY = Field(description='Point coordinates in the source drawing')


class Region(Model):
    id: Key = Field(description='Region label, e.g. a room or area condition')
    vertices: Ring = Field(description='Polygon exterior vertices in the reference coordinate system')


class ReferenceLine(Model):
    id: Key = Field(description='Unique line identifier, e.g. a wall centerline')
    vertices: Path = Field(description='Polyline vertices in reference coordinates')


class GridAxis(Model):
    boundaries: list[Num] = Field(min_length=2,max_length=501,description='Strictly increasing grid boundary positions')
    labels: list[Key] = Field(min_length=1,max_length=500,description='Label of each interval between consecutive boundaries')


class PointCSV(Model):
    path: str = Field(description='Task CSV file with source point coordinates')
    x_column: Key = Field(default='cx',description='X-coordinate column')
    y_column: Key = Field(default='cy',description='Y-coordinate column')
    id_column: Key | None = Field(default=None,description='Unique ID column; if omitted use one-based data-row index')


class Affine(Model):
    x: tuple[Num,Num,Num] = Field(default=(1,0,0),description='Coefficients a,b,c of reference X = a*source X + b*source Y + c')
    y: tuple[Num,Num,Num] = Field(default=(0,1,0),description='Coefficients d,e,f of reference Y = d*source X + e*source Y + f')


def _read_points(data,source):
    reader=csv.DictReader(io.StringIO(data.decode('utf-8-sig'),newline=''),strict=True)
    header=reader.fieldnames or []
    if len(set(header))!=len(header) or not {source.x_column,source.y_column}<=set(header) or (source.id_column and source.id_column not in header):
        raise ValueError('Missing or duplicate coordinate CSV headers')
    points=[]
    for i,r in enumerate(reader,1):
        if i>10000: raise ValueError('Point CSV exceeds 10000 rows')
        if None in r or any(v is None for v in r.values()): raise ValueError(f'Invalid CSV row {i}')
        points.append(PlanPoint(id=r[source.id_column] if source.id_column else str(i),xy=(float(r[source.x_column]),float(r[source.y_column]))))
    return points


def _axis_label(axis,v):
    if axis is None: return None
    if v<axis.boundaries[0] or v>axis.boundaries[-1]: return None
    return axis.labels[min(len(axis.labels)-1,bisect_right(axis.boundaries,v)-1)]


def _locate(points,regions,lines,x_grid,y_grid,transform,tie_tolerance):
    for axis in (x_grid,y_grid):
        if axis and (len(axis.labels)!=len(axis.boundaries)-1 or any(a>=b for a,b in zip(axis.boundaries,axis.boundaries[1:], strict=False))):
            raise ValueError('Grid labels must match strictly increasing boundary intervals')
    for seq in (points,regions,lines):
        if len({v.id for v in seq})!=len(seq): raise ValueError('Duplicate IDs within an input collection')
    if len(points)*(len(regions)+len(lines))>2_000_000:
        raise ValueError('Geometry search budget exceeded; split the points into batches')
    polys=[(r.id,polygon(r.vertices)) for r in regions]
    paths=[(l.id,line(l.vertices)) for l in lines]
    t=transform or Affine()
    if abs(t.x[0]*t.y[1]-t.x[1]*t.y[0])<1e-15: raise ValueError('Affine transform is singular')
    result=[]
    for p in points:
        x,y=p.xy
        u=t.x[0]*x+t.x[1]*y+t.x[2]; v=t.y[0]*x+t.y[1]*y+t.y[2]
        if not math.isfinite(u) or not math.isfinite(v): raise ValueError('Nonfinite transformed location')
        pt=Point(u,v)
        contained=[k for k,g in polys if g.covers(pt)]
        distances=sorted((g.distance(pt),k) for k,g in paths)
        if distances:
            dist=distances[0][0]; nearest=[k for d,k in distances if d<=dist+tie_tolerance]
        else: dist=None; nearest=[]
        result.append({'id':p.id,'x':u,'y':v,'grid_x':_axis_label(x_grid,u),'grid_y':_axis_label(y_grid,v),
                       'regions':contained,'nearest_lines':nearest,'distance':dist})
    return result


@tool
async def locate_plan_points(context: ToolContext,
                             points: Annotated[list[PlanPoint],Field(max_length=1000)] | None = None,
                             point_csv: PointCSV | None = None,
                             regions: Annotated[list[Region],Field(max_length=200)] | None = None,
                             lines: Annotated[list[ReferenceLine],Field(max_length=200)] | None = None,
                             x_grid: GridAxis | None = None, y_grid: GridAxis | None = None,
                             transform: Affine | None = None,
                             tie_tolerance: Annotated[float,Field(ge=0,allow_inf_nan=False)] = 0.000001,
                             output_csv: str | None = None,
                             offset: Annotated[int,Field(ge=0)] = 0,
                             limit: Annotated[int,Field(ge=1,le=30)] = 20) -> dict | ToolResult:
    """Locate supplied points in reference polygons and grid intervals, and find nearest reference polylines by distance. Optional affine transform maps coordinates across sheets. Does not infer walls, grid coordinates, mounting, condition precedence or semantic device identity from drawings.

    Args:
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        points: Explicit uniquely identified source coordinates; supply this or point_csv, not both.
        point_csv: Task CSV containing coordinates, e.g. reviewed symbol candidates from match_image_symbols. Every row is used, including any unreviewed candidates.
        regions: Reference polygon labels and vertices; boundary counts as inside and all overlapping regions are reported.
        lines: Reference polyline IDs and vertices, e.g. wall centerlines; all distance ties are reported.
        x_grid: Optional increasing X grid boundaries and interval labels, in reference units.
        y_grid: Optional increasing Y grid boundaries and interval labels, in reference units.
        transform: Optional affine transform from source to reference coordinates; defaults to identity.
        tie_tolerance: Absolute distance tolerance for nearest-line ties, in reference units.
        output_csv: Optional distinct output task CSV with all location records; list fields encoded as JSON.
        offset: Offset into point results for preview.
        limit: Maximum point records returned in the preview.

    Returns:
        Point count, paginated transformed coordinates, grid labels, region membership and nearest-line IDs/distances; optional full CSV. Internal grid boundaries belong to the higher-coordinate interval, outer maximum to the final interval.
    """
    import json
    if (points is None)==(point_csv is None): return ToolResult(False,'Supply exactly one of points or point_csv')
    if output_csv and (not output_csv.lower().endswith('.csv') or (point_csv and PurePosixPath(output_csv)==PurePosixPath(point_csv.path))):
        return ToolResult(False,'Output must be a distinct CSV path')
    try:
        if point_csv: points=await asyncio.to_thread(_read_points,await context.session.read_file(point_csv.path),point_csv)
        result=await asyncio.to_thread(_locate,points,regions or [],lines or [],x_grid,y_grid,transform,tie_tolerance)
    except (ValueError,csv.Error) as exc:
        return ToolResult(False,str(exc))
    if output_csv:
        columns=['id','x','y','grid_x','grid_y','regions','nearest_lines','distance']
        rows=[[json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],list) else r[k] for k in columns] for r in result]
        content=await asyncio.to_thread(_csv_text,columns,rows)
        if len(content.encode())>10*1024*1024: return ToolResult(False,'Output exceeds 10 MiB; split input points')
        await context.session.write_file(output_csv,content)
    page=[]; size=0
    for r in result[offset:offset+limit]:
        n=len(json.dumps(r,ensure_ascii=False))
        if n>8000:
            return ToolResult(False,'Point has too many region/line matches for preview; reduce reference set')
        if size+n>8000: break
        page.append(r); size+=n
    return {'point_count':len(result),'locations':page,'next_offset':offset+len(page) if offset+len(page)<len(result) else None,
            'output_csv':output_csv,'note':'No condition precedence or semantic filtering is applied.'}
