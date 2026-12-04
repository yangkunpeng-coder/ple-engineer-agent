"""Bounded binary PLY registration using reflective survey targets and wall slices."""
import asyncio
import itertools
import json
import numpy as np
from typing import Annotated, Literal, TypedDict
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.engineering.roof_deck import Model, Num, Pos, Name

class SurveyTarget(Model):
    id: Name
    xyz_ft: tuple[Num,Num,Num]

class ScanSlice(Model):
    id: Name
    fixed_axis: Literal['X','Y']
    fixed_ft: Num
    half_width_ft: Pos
    z_min_ft: Num
    z_max_ft: Num
    along_min_ft: Num
    along_max_ft: Num
    bin_ft: Pos


def _read_ply(data):
    if len(data)>9_000_000:raise ValueError('PLY exceeds 9 MB')
    marker=b'end_header\n';pos=data.find(marker)
    if pos<0:marker=b'end_header\r\n';pos=data.find(marker)
    if not 0<pos<16000:raise ValueError('Missing or oversized PLY header')
    lines=data[:pos].decode('ascii').splitlines()
    if len(lines)<2 or lines[0]!='ply' or lines[1]!='format binary_little_endian 1.0':raise ValueError('Only binary little endian PLY 1.0 supported')
    fields=[];count=None
    types={'float':'<f4','float32':'<f4','double':'<f8','float64':'<f8','uchar':'u1','uint8':'u1','ushort':'<u2','uint16':'<u2','int':'<i4','uint':'<u4'}
    for line in lines[2:]:
        p=line.split()
        if not p or p[0] in ('comment','obj_info'):continue
        if p[0]=='element' and len(p)==3 and p[1]=='vertex' and count is None:count=int(p[2]);continue
        if p[0]=='property' and len(p)==3 and count is not None and p[1] in types and p[2] not in dict(fields):fields.append((p[2],types[p[1]]));continue
        raise ValueError('Only scalar vertex properties supported; no faces or other elements')
    if count is None or not 1<=count<=500000 or not {'x','y','z','intensity'}<=set(dict(fields)) or len(fields)>16:raise ValueError('Require <=500000 vertices with x,y,z,intensity')
    dtype=np.dtype(fields);raw=data[pos+len(marker):]
    if len(raw)!=count*dtype.itemsize:raise ValueError('PLY payload length mismatch')
    a=np.frombuffer(raw,dtype=dtype);points=np.column_stack([a[k] for k in ('x','y','z')]).astype(float);intensity=a['intensity']
    if not np.isfinite(points).all() or not np.isfinite(intensity).all():raise ValueError('Nonfinite PLY coordinate or intensity')
    return points,intensity


class SliceReport(TypedDict):
    id: str
    along_start_ft: float
    bin_ft: float
    along_end_ft: float
    point_counts: list[int]
    selected_points: int


class ControlReport(TypedDict):
    id: str
    scanner_centroid_ft: list[float]
    points: int
    residual_ft: float


class RegistrationReport(TypedDict):
    vertex_count: int
    target_rms_ft: float
    second_fit_rms_ft: float
    rotation_row_vector: list[list[float]]
    translation_ft: list[float]
    controls: list[ControlReport]
    bounds_grid_ft: list[list[float]]
    slices: list[SliceReport]
    notes: list[str]


def _register(data: bytes, targets: list[SurveyTarget], threshold: float, radius: float, max_rms: float, slices: list[ScanSlice]) -> RegistrationReport:
    p,intensity=_read_ply(data);hi=p[intensity>threshold]
    if not len(hi) or len(hi)>20000:raise ValueError('No reflective points or reflective point budget exceeded')
    groups=[]
    # Isolated compact targets: seed-radius grouping; reject extra groups instead of merging arbitrary clutter.
    while len(hi):
        if len(groups)>=len(targets):raise ValueError('More reflective clusters than control targets; adjust threshold/radius')
        mask=np.sum((hi-hi[0])**2,axis=1)<=radius**2;g=hi[mask];hi=hi[~mask]
        if len(g)<3:raise ValueError('Reflective cluster has fewer than 3 points')
        groups.append((g.mean(axis=0),len(g)))
    if len(groups)!=len(targets):raise ValueError('Reflective cluster count does not match controls')
    source=np.array([g[0] for g in groups]);dest=np.array([t.xyz_ft for t in targets]);dc=dest.mean(axis=0);sc=source.mean(axis=0)
    if np.linalg.matrix_rank(dest-dc)<2 or np.linalg.matrix_rank(source-sc)<2:raise ValueError('Controls must not be collinear')
    fits=[]
    for perm in itertools.permutations(range(len(targets))):
        a=source[list(perm)];u,_,vt=np.linalg.svd((a-sc).T@(dest-dc));rot=u@np.diag([1,1,np.linalg.det(u@vt)])@vt;trans=dc-sc@rot;err=np.linalg.norm(a@rot+trans-dest,axis=1);rms=float(np.sqrt(np.mean(err**2)));fits.append((rms,perm,rot,trans,err))
    fits.sort(key=lambda x:x[0]);rms,perm,rot,trans,err=fits[0]
    if rms>max_rms or fits[1][0]-rms<max(1e-6,max_rms*.1):raise ValueError(f'Control registration too inaccurate or ambiguous: best RMS {rms:.6g}, second {fits[1][0]:.6g} ft')
    q=p@rot+trans;rows: list[SliceReport]=[];total_bins=0
    for s in slices:
        n=int(np.ceil((s.along_max_ft-s.along_min_ft)/s.bin_ft));total_bins+=max(0,n)
        if not 1<=n<=2000 or total_bins>8000 or s.z_min_ft>=s.z_max_ft:raise ValueError('Invalid slice or >8000 aggregate bins')
        axis=0 if s.fixed_axis=='X' else 1;mask=(np.abs(q[:,axis]-s.fixed_ft)<=s.half_width_ft)&(q[:,2]>=s.z_min_ft)&(q[:,2]<s.z_max_ft)&(q[:,1-axis]>=s.along_min_ft)&(q[:,1-axis]<s.along_max_ft)
        counts=np.bincount(np.floor((q[mask,1-axis]-s.along_min_ft)/s.bin_ft).astype(int),minlength=n)
        rows.append(SliceReport(id=s.id,along_start_ft=s.along_min_ft,bin_ft=s.bin_ft,along_end_ft=s.along_max_ft,point_counts=counts.tolist(),selected_points=int(mask.sum())))
    return RegistrationReport(vertex_count=len(p),target_rms_ft=rms,second_fit_rms_ft=fits[1][0],rotation_row_vector=rot.tolist(),translation_ft=trans.tolist(),controls=[ControlReport(id=t.id,scanner_centroid_ft=source[k].tolist(),points=groups[k][1],residual_ft=float(e)) for t,k,e in zip(targets,perm,err, strict=True)],bounds_grid_ft=[q.min(axis=0).tolist(),q.max(axis=0).tolist()],slices=rows,notes=['Rigid transform: grid = scanner @ rotation_row_vector + translation_ft. No scaling.','Compact isolated reflective targets required. Centroids approximate target centers; check residuals. Empty slice bins are not proof of openings (occlusion or sampling can cause gaps).'])

@tool
async def register_ply_survey(scan_path: str, targets: Annotated[list[SurveyTarget],Field(min_length=3,max_length=6)], intensity_threshold: Num, cluster_radius_ft: Pos, max_rms_ft: Pos, output_path: str, context: ToolContext, slices: Annotated[list[ScanSlice],Field(max_length=24)] = []) -> dict | ToolResult:
    """Register a binary little-endian vertex-only PLY scan in feet to surveyed reflective control points. Fit proper rigid rotation and translation with unknown target order, reject ambiguous or inaccurate fits, optionally count points in narrow vertical wall slices along the building axes. No point-cloud library or machine learning needed.

    Args:
        scan_path: Task-container PLY path with scalar x,y,z,intensity vertex properties, <=9 MB and <=500000 points.
        targets: Three to six surveyed target IDs and XYZ coordinates in building-grid feet; isolated noncollinear targets required.
        intensity_threshold: Strict lower threshold for reflective target points.
        cluster_radius_ft: Seed-neighborhood radius large enough to encompass one entire target and smaller than inter-target spacing.
        max_rms_ft: Maximum permitted control centroid registration RMS in ft; also sets ambiguity threshold at 10 percent of tolerance.
        output_path: Task-container JSON output for transform, controls and optional wall slices.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        slices: Optional fixed X or Y wall bands, half width in ft, vertical range [z_min,z_max), along-wall range and bin width in ft. Returns counts, not classified openings.

    Returns:
        Output path, vertex and target counts, RMS error, fitted controls and slice summaries; detailed bin counts in JSON file. No survey acceptance or opening classification.
    """
    try:
        if len({t.id for t in targets})!=len(targets) or len({s.id for s in slices})!=len(slices):raise ValueError('Duplicate target or slice ID')
        r=await asyncio.to_thread(_register,await context.session.read_file(scan_path),targets,intensity_threshold,cluster_radius_ft,max_rms_ft,slices)
        await context.session.write_file(output_path,json.dumps(r,allow_nan=False,separators=(',',':')))
        return dict(output_path=output_path,vertex_count=r['vertex_count'],target_rms_ft=r['target_rms_ft'],second_fit_rms_ft=r['second_fit_rms_ft'],controls=r['controls'],slices=[dict(id=s['id'],selected_points=s['selected_points'],bins=len(s['point_counts'])) for s in r['slices']])
    except (ValueError,OverflowError,np.linalg.LinAlgError,UnicodeError) as e:return ToolResult(False,str(e)[:500])
