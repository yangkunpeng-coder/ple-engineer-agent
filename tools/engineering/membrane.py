"""Rectangular Q4 membrane, axial bars and distributed nodal springs, in kip/in."""
import asyncio
import json
import numpy as np
from typing import Annotated, Literal
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.engineering.roof_deck import Model, Pos, Num, Name
from tools.engineering.diaphragm import Node

class MembraneCell(Model):
    i: Annotated[int,Field(ge=0,le=99)]
    j: Annotated[int,Field(ge=0,le=99)]
    zone: Name
    shear_kip_per_in: Pos
    axial_kip_per_in: Pos

class MembraneBar(Model):
    id: Name
    start: Node
    end: Node
    ea_kip: Pos

class MembraneSpring(Model):
    id: Name
    group: Name
    axis: Literal['X','Y']
    node: Node
    stiffness_kip_per_in: Pos

class NodalLoad(Model):
    node: Node
    fx_kip: Num=0
    fy_kip: Num=0

class NodalMass(Model):
    node: Node
    weight_kip: Pos

class MembraneCase(Model):
    id: Name
    loads: Annotated[list[NodalLoad],Field(max_length=1500)] = []
    masses: Annotated[list[NodalMass],Field(max_length=1500)] = []
    mass_axis: Literal['X','Y']='X'
    mass_coefficient: Num=0
    torque_kip_ft: Num=0

class MembraneInput(Model):
    x_ft: Annotated[list[Num],Field(min_length=2,max_length=51)]
    y_ft: Annotated[list[Num],Field(min_length=2,max_length=51)]
    cells: Annotated[list[MembraneCell],Field(min_length=1,max_length=1200)]
    bars: Annotated[list[MembraneBar],Field(max_length=2000)] = []
    springs: Annotated[list[MembraneSpring],Field(min_length=1,max_length=2000)]
    cases: Annotated[list[MembraneCase],Field(min_length=1,max_length=24)]
    rigid_multiplier: Annotated[float,Field(ge=1,le=1e7)] = 1e7


def _membrane(m: MembraneInput) -> dict:
    x=np.array(m.x_ft)*12;y=np.array(m.y_ft)*12
    if min(np.diff(x))<.01 or min(np.diff(y))<.01:raise ValueError('Grid must be strictly increasing with >=0.01 inch spacing')
    nx,ny=len(x),len(y)
    for collection in (m.bars,m.springs,m.cases):
        if len({v.id for v in collection})!=len(collection):raise ValueError('Duplicate ID')
    cells=set();active=set()
    for c in m.cells:
        if c.i>=nx-1 or c.j>=ny-1 or (c.i,c.j) in cells:raise ValueError('Invalid or duplicate membrane cell')
        cells.add((c.i,c.j));active.update([(c.i,c.j),(c.i+1,c.j),(c.i+1,c.j+1),(c.i,c.j+1)])
    if len(active)*2>1200:raise ValueError('Maximum 1200 active DOFs')
    nodes=sorted(active);index={v:i for i,v in enumerate(nodes)};nd=2*len(nodes)
    coords=np.array([[x[i],y[j]] for i,j in nodes]);K=np.zeros((nd,nd));other=np.zeros_like(K);info=[];bars=[];springs=[]
    def ids(n: Node) -> list[int]:
        if n not in index:raise ValueError('Load, bar or spring node not on active membrane')
        return [2*index[n],2*index[n]+1]
    for c in m.cells:
        i,j=c.i,c.j;dofs=[d for n in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)] for d in ids(n)];w=x[i+1]-x[i];h=y[j+1]-y[j]
        D=np.diag([c.axial_kip_per_in,c.axial_kip_per_in,c.shear_kip_per_in]);ke=np.zeros((8,8));bs=[]
        for xi in [-1/np.sqrt(3),1/np.sqrt(3)]:
            for eta in [-1/np.sqrt(3),1/np.sqrt(3)]:
                dx=np.array([-(1-eta),1-eta,1+eta,-(1+eta)])/(2*w)
                dy=np.array([-(1-xi),-(1+xi),1+xi,1-xi])/(2*h)
                B=np.zeros((3,8));B[0,::2]=dx;B[1,1::2]=dy;B[2,::2]=dy;B[2,1::2]=dx
                ke+=B.T@D@B*w*h/4;bs.append(B)
        K[np.ix_(dofs,dofs)]+=ke;info.append((c,dofs,np.mean(bs,axis=0)))
    for b in m.bars:
        ds=ids(b.start)+ids(b.end);delta=coords[index[b.end]]-coords[index[b.start]];length=np.linalg.norm(delta)
        if length<.01:raise ValueError('Zero length bar')
        v=delta/length;row=np.r_[-v,v];k=b.ea_kip/length;other[np.ix_(ds,ds)]+=k*np.outer(row,row);bars.append((b,ds,row,k))
    for s in m.springs:
        d=ids(s.node)[s.axis=='Y'];other[d,d]+=s.stiffness_kip_per_in;springs.append((s,d))
    F=np.zeros((nd,len(m.cases)))
    for col,c in enumerate(m.cases):
        for load in c.loads:F[ids(load.node),col]+=[load.fx_kip,load.fy_kip]
        mass=np.zeros(len(nodes))
        for a in c.masses:mass[ids(a.node)[0]//2]+=a.weight_kip
        F[(c.mass_axis=='Y')::2,col]+=mass*c.mass_coefficient
        if c.torque_kip_ft:
            if not mass.sum():raise ValueError('Torque requires nodal masses')
            center=mass@coords/mass.sum();r=coords-center;inertia=mass@np.sum(r*r,axis=1)
            if inertia<=0:raise ValueError('Zero polar mass moment')
            F[::2,col]-=mass*r[:,1]*c.torque_kip_ft*12/inertia;F[1::2,col]+=mass*r[:,0]*c.torque_kip_ft*12/inertia
    results={}
    for mode,mult in [('semi_rigid',1.),('rigid',m.rigid_multiplier)]:
        matrix=K*mult+other
        # No artificial springs. Cholesky also rejects non-positive-definite disconnected mechanisms.
        np.linalg.cholesky(matrix);U=np.linalg.solve(matrix,F)
        if not np.all(np.isfinite(U)):raise ValueError('Nonfinite displacement')
        cases=[]
        for col,c in enumerate(m.cases):
            u=U[:,col];f=F[:,col];den=max(1.,float(np.sum(np.abs(f))));res=float(np.max(np.abs(matrix@u-f))/den)
            pp=[];sections={}
            for cell,ds,strain_matrix in info:
                shear=float(cell.shear_kip_per_in*mult*(strain_matrix@u[ds])[2]*12000)
                pp.append(dict(i=cell.i,j=cell.j,zone=cell.zone,shear_plf=shear))
                for axis,k in [('i',cell.i),('j',cell.j)]:sections.setdefault((cell.zone,axis,k),[]).append(abs(shear))
            zones={}
            for (zone,_axis,_k),values in sections.items():zones[zone]=max(zones.get(zone,0.),sum(values)/len(values))
            groups={};ss=[]
            for s,d in springs:
                reaction=float(s.stiffness_kip_per_in*u[d]);groups[s.group]=groups.get(s.group,0.)+reaction;ss.append(dict(id=s.id,group=s.group,axis=s.axis,reaction_kip=reaction,displacement_in=float(u[d])))
            br=[dict(id=b.id,axial_kip=float(k*(row@u[ds]))) for b,ds,row,k in bars]
            cases.append(dict(id=c.id,zone_section_mean_max_plf=zones,group_reaction_kip=groups,max_abs_displacement_in=float(np.max(np.abs(u))),relative_residual=res,applied_force_kip=[float(f[::2].sum()),float(f[1::2].sum())],springs=ss,bars=br,cells=pp,displacements_in=u.reshape(-1,2).tolist()))
        results[mode]=cases
    return dict(nodes=nodes,dof_count=nd,modes=results,notes=['Q4 membrane with 2x2 Gauss integration, diagonal A,A,G; signed centroid shear equals Gauss mean for rectangular cells.','Rigid multiplier applies to membrane only. No automatic flexible beam, torsional amplification, orthogonal combinations or code checks; caller supplies case loads and envelopes these results with independently computed flexible demands.','Only active membrane nodes are retained; a bar must connect active nodes. Group reactions are signed; use distinct group IDs per resisting segment.'])

@tool
async def analyze_membrane_diaphragm(model: MembraneInput, output_path: str, context: ToolContext) -> dict | ToolResult:
    """Solve rectangular four-node plane-stress membrane elements with axial bars and discrete wall springs, for semi-rigid and scaled rigid membrane cases. Explicit nodal forces or mass-proportional forces and torsion; absent cells represent openings. No external FEA dependency. Caller builds the mesh, distributes wall stiffness and mass, and separately computes flexible-envelope and orthogonal demands.

    Args:
        model: Grid coordinates in ft, active cells with zone, axial and shear rigidities in kip/in, individual bars with EA in kip, ground springs in kip/in, and cases with nodal forces in kip and optional weights in kip, signed mass coefficient and moment in kip-ft. Nodes are zero-based (x index,y index). Maximum 1200 active DOFs and 24 cases.
        output_path: Task-container JSON result file; full field results, signed forces and zone maximum section means for both idealizations.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Result path, DOF and case counts, and worst solve residual; full forces and displacements saved to file. Does not establish design compliance or load-path suitability.
    """
    try:
        r=await asyncio.to_thread(_membrane,model);data=json.dumps(r,allow_nan=False,separators=(',',':'))
        if len(data)>9_000_000:raise ValueError('Result exceeds 9 MB; split cases')
        await context.session.write_file(output_path,data)
        return dict(output_path=output_path,dof_count=r['dof_count'],case_count=len(model.cases),max_relative_residual=max(c['relative_residual'] for cases in r['modes'].values() for c in cases),notes=r['notes'])
    except (ValueError,OverflowError,np.linalg.LinAlgError) as e:return ToolResult(False,str(e)[:500])
