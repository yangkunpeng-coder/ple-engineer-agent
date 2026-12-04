"""Bounded banded Q4 solver for orthotropic framed diaphragms; no SciPy dependency."""
import itertools
import asyncio
import json
import math
from typing import Annotated
import numpy as np
from numpy.typing import NDArray
from pydantic import Field
from shapely.geometry import Polygon
from shapely import contains_xy
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.engineering.roof_deck import Model, Name, Num, Pos, NN

XY = tuple[Num, Num]
Poly = Annotated[list[XY],Field(min_length=3,max_length=100)]

class Zone(Model):
    id: Name
    polygon_ft: Poly
    g_prime_kip_per_in: Pos
    capacity_asd_plf: Pos | None = None

class Wall(Model):
    id: Name
    start_ft: XY
    end_ft: XY
    inward_normal: XY

class BarLine(Model):
    id: Name
    start_ft: XY
    end_ft: XY
    ea_kip: Pos
    tension_capacity_kip: Pos | None = None
    compression_capacity_kip: Pos | None = None

class Pier(Model):
    id: Name
    line: Name
    station_ft: NN
    stiffness_kip_per_in: Pos

class Case(Model):
    id: Name
    line_loads_kip_per_ft: dict[Name, Num]
    torque_kip_ft: Num = 0

class StructuredInput(Model):
    outline_ft: Poly
    openings_ft: Annotated[list[Poly],Field(max_length=40)] = Field(default_factory=list)
    origin_ft: XY = (0.,0.)
    mesh_size_ft: Pos
    axial_x_kip_per_ft: Pos
    axial_y_kip_per_ft: Pos
    zones: Annotated[list[Zone],Field(min_length=1,max_length=100)]
    walls: Annotated[list[Wall],Field(min_length=1,max_length=60)]
    bars: Annotated[list[BarLine],Field(max_length=100)] = Field(default_factory=list)
    piers: Annotated[list[Pier],Field(min_length=1,max_length=1000)]
    cases: Annotated[list[Case],Field(min_length=1,max_length=24)]
    station_fractions: Annotated[list[Annotated[float,Field(ge=0,le=1)]],Field(min_length=1,max_length=10)] = [.25,.5,.75]
    displacement_limit_in: Pos | None = None
    pier_drift_limit_in: Pos | None = None


def _polygon(p: list[XY]) -> Polygon:
    q=Polygon(p)
    if not q.is_valid or q.area<=0:raise ValueError('Invalid polygon')
    return q


def _factor_solve(A: NDArray[np.float64], F: NDArray[np.float64]) -> NDArray[np.float64]:
    """Upper band A[i,d]=K[i,i+d]. In-place Cholesky, then solve multiple RHS."""
    n,b=A.shape;bw=b-1;U=F.copy();cache={}
    for i in range(n):
        w=min(bw,n-i-1);p=A[i,0]
        if not np.isfinite(p) or p<=0:raise ValueError('Nonpositive stiffness pivot; missing restraint or disconnected model')
        root=math.sqrt(p);A[i,0]=root;v=A[i,1:w+1];v/=root
        U[i]/=root
        if w:
            if w==bw:
                if w not in cache:
                    a,b=np.triu_indices(w);cache[w]=(a,b,b-a)
                a,b,d=cache[w]
            else:
                a,b=np.triu_indices(w);d=b-a
            A[i+1+a,d]-=v[a]*v[b]
            U[i+1:i+w+1]-=v[:,None]*U[i]
    for i in range(n-1,-1,-1):
        w=min(bw,n-i-1)
        U[i]=(U[i]-A[i,1:w+1]@U[i+1:i+w+1])/A[i,0]
    return U


def _solve(m: StructuredInput) -> dict:
    for c in (m.zones,m.walls,m.bars,m.piers,m.cases):
        if len({x.id for x in c})!=len(c):raise ValueError('Duplicate ID')
    h=m.mesh_size_ft;ox,oy=m.origin_ft;outline=_polygon(m.outline_ft);holes=[_polygon(p) for p in m.openings_ft]
    if any(not outline.covers(p) for p in holes):raise ValueError('Opening outside outline')
    a,b,c,d=outline.bounds
    ix0=math.floor((a-ox)/h+1e-9);iy0=math.floor((b-oy)/h+1e-9);ix1=math.ceil((c-ox)/h-1e-9);iy1=math.ceil((d-oy)/h-1e-9)
    nx,ny=ix1-ix0,iy1-iy0
    if min(nx,ny)<1 or nx*ny>10000 or max(nx,ny)>160:raise ValueError('Mesh exceeds 10000 bounding cells or 160 intervals per axis')
    I,J=np.meshgrid(np.arange(ix0,ix1),np.arange(iy0,iy1),indexing='ij');X=ox+(I+.5)*h;Y=oy+(J+.5)*h
    mask=contains_xy(outline,X,Y)
    for hole in holes:mask &= ~contains_xy(hole,X,Y)
    cells=[(int(i),int(j)) for i,j in zip(I[mask],J[mask], strict=True)]
    if not cells:raise ValueError('Empty diaphragm')
    xx=X[mask];yy=Y[mask];zone_idx=np.full(len(cells),-1,dtype=int)
    for k,z in enumerate(m.zones):
        hit=contains_xy(_polygon(z.polygon_ft),xx,yy)
        if np.any(hit & (zone_idx>=0)):raise ValueError('Overlapping deck zones at cell centres')
        zone_idx[hit]=k
    if np.any(zone_idx<0):raise ValueError('Unassigned active deck cell centre')
    active=set();edge_cells={}
    cn=[]
    for i,j in cells:
        n=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)];cn.append(n);active.update(n)
        for a,b in zip(n,n[1:]+n[:1], strict=True):edge_cells.setdefault(tuple(sorted((a,b))),[]).append(len(cn)-1)
    # Number along the shorter bounding dimension within each strip, reducing band width.
    nodes=sorted(active,key=(lambda v:v) if ny<=nx else (lambda v:(v[1],v[0])))
    idx={p:i for i,p in enumerate(nodes)};nd=2*len(nodes)
    if nd>16000:raise ValueError('Active DOF budget exceeds 16000')
    coords=np.array([(ox+i*h,oy+j*h) for i,j in nodes]);dofs=np.array([[2*idx[p]+k for p in ns for k in (0,1)] for ns in cn],dtype=np.intp);bw=int(np.max(dofs.max(axis=1)-dofs.min(axis=1)))
    if nd*(bw+1)>3_000_000 or nd*bw*bw>500_000_000:raise ValueError('Banded matrix memory/work budget exceeded')
    K=np.zeros((nd,bw+1));F=np.zeros((nd,len(m.cases)));mass=np.zeros(len(nodes))
    np.add.at(mass,dofs[:,::2].ravel()//2,h*h/4)
    B0=None;ke_by_zone=[]
    # Coordinates in inches: divide axial kip/ft by 12; shear G' already kip/in.
    for z in m.zones:
        D=np.diag([m.axial_x_kip_per_ft/12,m.axial_y_kip_per_ft/12,z.g_prime_kip_per_in]);ke=np.zeros((8,8));bs=[];w=h*12
        for xi in (-1/math.sqrt(3),1/math.sqrt(3)):
            for eta in (-1/math.sqrt(3),1/math.sqrt(3)):
                dx=np.array([-(1-eta),1-eta,1+eta,-(1+eta)])/(2*w);dy=np.array([-(1-xi),-(1+xi),1+xi,1-xi])/(2*w)
                B=np.zeros((3,8));B[0,::2]=dx;B[1,1::2]=dy;B[2,::2]=dy;B[2,1::2]=dx;ke+=B.T@D@B*w*w/4;bs.append(B)
        B0=np.mean(bs,axis=0);ke_by_zone.append(ke)
    if B0 is None: raise ValueError("Missing membrane zones")
    kk=np.asarray(ke_by_zone)
    for i in range(8):
        for j in range(i,8):
            a=dofs[:,i];b=dofs[:,j];np.add.at(K.ravel(),np.minimum(a,b)*(bw+1)+abs(b-a),kk[zone_idx,i,j])
    def mesh_node(p: XY) -> tuple[int, int]:
        i=round((p[0]-ox)/h);j=round((p[1]-oy)/h)
        if max(abs(ox+i*h-p[0]),abs(oy+j*h-p[1]))>1e-7:raise ValueError('Line endpoint not aligned to mesh; explicitly reconcile geometry before solving')
        return (i,j)
    def line_nodes(l: Wall | BarLine) -> tuple[list[tuple[int, int]], list[tuple[tuple[int, int], tuple[int, int]]], int]:
        a=mesh_node(l.start_ft);b=mesh_node(l.end_ft);di=b[0]-a[0];dj=b[1]-a[1]
        if (di==0)==(dj==0):raise ValueError('Line must be nonzero and axis-aligned')
        n=max(abs(di),abs(dj));seq=[(a[0]+i*(di//n),a[1]+i*(dj//n)) for i in range(n+1)]
        if any(p not in idx for p in seq):raise ValueError(f'Line {l.id} crosses absent mesh node')
        edges=[(p,q) if p<=q else (q,p) for p,q in itertools.pairwise(seq)]
        if any(e not in edge_cells for e in edges):raise ValueError(f'Line {l.id} crosses absent mesh edge')
        return seq,edges,0 if di else 1
    wallmap={};wall_edge_set=set();barinfo=[]
    for l in m.walls:
        seq,edges,axis=line_nodes(l);normal=np.array(l.inward_normal)
        if abs(normal[axis])>1e-8 or abs(abs(normal[1-axis])-1)>1e-8:raise ValueError('Wall inward normal is not perpendicular unit vector')
        if any(len(edge_cells[e])!=1 or e in wall_edge_set for e in edges):raise ValueError('Wall must follow unique external boundary edges')
        for e in edges:
            ci=edge_cells[e][0];mid=(coords[idx[e[0]]]+coords[idx[e[1]]])/2
            if np.dot(np.array([xx[ci],yy[ci]])-mid,normal)<=0:raise ValueError('Wall normal points outside diaphragm')
        wall_edge_set.update(edges);wallmap[l.id]=(seq,edges,axis,normal)
    for l in m.bars:
        seq,edges,axis=line_nodes(l);k=l.ea_kip/(12*h);pairs=[]
        for a,b in itertools.pairwise(seq):
            # Positive extension measured along line, independent of coordinate orientation.
            da,db=2*idx[a]+axis,2*idx[b]+axis
            if coords[idx[a],axis]>coords[idx[b],axis]:da,db=db,da
            K[da,0]+=k;K[db,0]+=k;K[min(da,db),abs(db-da)]-=k;pairs.append((da,db))
        barinfo.append((l,k,np.asarray(pairs)))
    pp=[]
    for p in m.piers:
        if p.line not in wallmap:raise ValueError('Pier refers to unknown wall')
        seq,_,axis,_=wallmap[p.line]
        if p.station_ft>(len(seq)-1)*h+1e-8:raise ValueError('Pier station outside wall')
        # Tie -> even global grid index, then lower coordinate (independent of line direction).
        s=min(range(len(seq)),key=lambda i:(abs(i*h-p.station_ft),seq[i][axis]%2,seq[i]));node=seq[s];d=2*idx[node]+axis;K[d,0]+=p.stiffness_kip_per_in;pp.append((p,d,axis))
    if {a for _p,_d,a in pp}!={0,1}:raise ValueError('Both axes require pier supports')
    centroid=mass@coords/mass.sum();r=coords-centroid;polar=mass@np.sum(r*r,axis=1)
    for i,c in enumerate(m.cases):
        if set(c.line_loads_kip_per_ft)!=set(wallmap):raise ValueError('Case must specify every wall line, including zero loads')
        for l,v in c.line_loads_kip_per_ft.items():
            seq,_,axis,normal=wallmap[l]
            for j,p in enumerate(seq):
                fac=.5 if j in (0,len(seq)-1) else 1.;F[2*idx[p]:2*idx[p]+2,i]+=normal*v*h*fac
        F[::2,i]-=mass*r[:,1]*c.torque_kip_ft/polar;F[1::2,i]+=mass*r[:,0]*c.torque_kip_ft/polar
    original=K.copy();U=_factor_solve(K,F)
    if not np.all(np.isfinite(U)):raise ValueError('Nonfinite solution')
    KU=original[:,0,None]*U
    for d in range(1,bw+1):
        v=original[:-d,d,None];KU[:-d]+=v*U[d:];KU[d:]+=v*U[:-d]
    res=np.max(abs(KU-F),axis=0)/np.maximum(1,np.sum(abs(F),axis=0))
    if np.max(res)>1e-7:raise ValueError('Excessive relative equation residual')
    # Residual alone cannot establish that a near-singular mechanism is absent; inspect pivots.
    if np.min(K[:,0]**2/original[:,0])<1e-11:raise ValueError('Near singular stiffness matrix')
    out=[];g=np.asarray([z.g_prime_kip_per_in for z in m.zones])[zone_idx]
    for i,c in enumerate(m.cases):
        u=U[:,i];shear=(u[dofs]@B0[2])*g*12000;wall_reactions={l:0. for l in wallmap};pout=[];mean=[]
        for p,d,_axis in pp:
            force=float(u[d]*p.stiffness_kip_per_in);wall_reactions[p.line]+=force;pout.append(dict(id=p.id,line=p.line,reaction_kip=force,displacement_in=float(u[d]),node_ft=coords[d//2].tolist()))
        for a in (0,1):
            support=[(p.stiffness_kip_per_in,u[d]) for p,d,k in pp if k==a];mean.append(sum(k*v for k,v in support)/sum(k for k,_v in support))
        rel=np.max(abs(u.reshape(-1,2)-np.asarray(mean)),axis=0);max_abs=np.max(abs(u.reshape(-1,2)),axis=0);stations=[]
        for lid,(seq,edges,_axis,_normal) in wallmap.items():
            start=coords[idx[seq[0]]];end=coords[idx[seq[-1]]]
            for f in m.station_fractions:
                station=start+f*(end-start);indices=[edge_cells[e][0] for e in edges];ci=min(indices,key=lambda k:((xx[k]-station[0])**2+(yy[k]-station[1])**2,cells[k]));stations.append(dict(line=lid,station_frac=f,unit_shear_plf=float(abs(shear[ci])),cell_ij=cells[ci]))
        zones=[]
        for j,z in enumerate(m.zones):
            vals=abs(shear[zone_idx==j]);peak=float(max(vals)) if len(vals) else None
            zones.append(dict(zone=z.id,peak_shear_plf=peak,capacity_asd_plf=z.capacity_asd_plf,passed=None if peak is None or z.capacity_asd_plf is None else peak<=z.capacity_asd_plf))
        chords=[]
        for l,k,pairs in barinfo:
            f=k*(u[pairs[:,1]]-u[pairs[:,0]]);t=max(0,float(max(f)));comp=max(0,float(-min(f)))
            chords.append(dict(id=l.id,max_abs_force_kip=max(t,comp),tension_kip=t,compression_kip=comp,passed=None if l.tension_capacity_kip is None or l.compression_capacity_kip is None else t<=l.tension_capacity_kip and comp<=l.compression_capacity_kip))
        drift=max(abs(v['displacement_in']) for v in pout);applied=F[:,i].reshape(-1,2);react=np.zeros_like(applied)
        for p,d,a in pp:react[d//2,a]+=u[d]*p.stiffness_kip_per_in
        # Signed loads/reactions for force and moment equilibrium; magnitudes for reporting.
        out.append(dict(id=c.id,applied_force_kip=applied.sum(axis=0).tolist(),reaction_force_kip=react.sum(axis=0).tolist(),applied_moment_kip_ft=float(np.sum(r[:,0]*applied[:,1]-r[:,1]*applied[:,0])),reaction_moment_kip_ft=float(np.sum(r[:,0]*react[:,1]-r[:,1]*react[:,0])),relative_residual=float(res[i]),wall_line_loads_kip_per_ft=c.line_loads_kip_per_ft,wall_reactions_kip=wall_reactions,piers=pout,stations=stations,zones=zones,chords=chords,max_unit_shear_plf=float(max(abs(shear))),max_abs_displacement_in=max_abs.tolist(),relative_displacement_in=rel.tolist(),max_pier_drift_in=drift,displacement_passed=None if m.displacement_limit_in is None else bool(max(rel)<=m.displacement_limit_in),pier_drift_passed=None if m.pier_drift_limit_in is None else drift<=m.pier_drift_limit_in))
    return dict(mesh_size_ft=h,element_count=len(cells),node_count=len(nodes),dof_count=nd,half_bandwidth=bw,band_bytes=original.nbytes,area_ft2=float(mass.sum()),centroid_ft=centroid.tolist(),cases=out,notes=['Cell-centre inclusion; zones must cover every active centre exactly once. Lines must align to mesh edges. Pier ties use even global grid index; station ties use lower global grid coordinate.','Q4 orthotropic membrane, 2x2 Gauss integration, centre shear recovery, consistent uniform wall loads, area-weighted torsion; no artificial springs.','Report per mesh and compare chosen wall reaction between refinements. Load basis is supplied by caller; capacity checks require ASD loads.'])

@tool
async def solve_structured_diaphragm(model_path: str, output_path: str, context: ToolContext) -> dict | ToolResult:
    """Solve one structured square-mesh orthotropic Q4 diaphragm with independent wall piers, chord bars and uniform inward-normal wall-line loads. Uses compact banded Cholesky instead of a dense matrix. Supports area-weighted torsion, station shear recovery, support-relative displacement and signed equilibrium. Run separate mesh levels for convergence; no automatic design optimization.

    Args:
        model_path: Task JSON file with outline_ft polygon, optional openings_ft polygons and origin_ft, mesh_size_ft, axial_x_kip_per_ft, axial_y_kip_per_ft, zones [{id,polygon_ft,g_prime_kip_per_in,capacity_asd_plf?}], walls [{id,start_ft,end_ft,inward_normal}], bars [{id,start_ft,end_ft,ea_kip,tension_capacity_kip?,compression_capacity_kip?}], piers [{id,line,station_ft,stiffness_kip_per_in}], cases [{id,line_loads_kip_per_ft map,torque_kip_ft?}], optional station_fractions, displacement_limit_in and pier_drift_limit_in. All lines axis-aligned and grid-aligned; stations measured from wall start. Cases must specify every wall, even zero. Load factor already applied upstream. Limits: 10000 bounding cells, 16000 active DOFs, 3 million band entries, 500 million DOF-times-bandwidth-squared, 24 cases.
        output_path: Task JSON file for per-case line reactions, station shears, zone peaks, chord and pier demands, displacement and equilibrium; compact, no full nodal field.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Output path, mesh counts, band storage, maximum residual and maximum unit shear. Numerical solution does not establish model or code compliance.
    """
    try:
        raw=await context.session.read_file(model_path)
        if len(raw)>2_000_000:raise ValueError('Model exceeds 2 MB')
        m=StructuredInput.model_validate_json(raw);r=await asyncio.to_thread(_solve,m);data=json.dumps(r,allow_nan=False,separators=(',',':'))
        if len(data)>8_000_000:raise ValueError('Output exceeds 8 MB')
        await context.session.write_file(output_path,data)
        return dict(output_path=output_path,element_count=r['element_count'],node_count=r['node_count'],dof_count=r['dof_count'],band_bytes=r['band_bytes'],max_relative_residual=max(c['relative_residual'] for c in r['cases']),max_unit_shear_plf=max(c['max_unit_shear_plf'] for c in r['cases']))
    except (ValueError,TypeError,KeyError,OverflowError,np.linalg.LinAlgError) as e:return ToolResult(False,str(e)[:500])
