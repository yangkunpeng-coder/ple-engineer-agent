"""Linear rectangular-grid shear panels, axial framing and discrete springs.

A deliberately reduced-order analysis, not a general finite-element solver.
All geometry is in ft, displacements in inches, forces in kip.
"""
import asyncio
import json
import math
from typing import Annotated, Literal, TypedDict
import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.engineering.roof_deck import Num, Pos, NN, Name

Axis = Literal['X','Y']
Node = tuple[Annotated[int,Field(ge=0,le=100)],Annotated[int,Field(ge=0,le=100)]]
Strip = Annotated[list[NN],Field(min_length=1,max_length=30)]
Panel = NN | Strip

class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')

class Frame(Model):
    id: Name
    axis: Axis
    start: Node
    end: Node
    stiffness_kip_per_in: Pos = Field(description='Complete frame stiffness, split equally at its two nodes')

class Case(Model):
    id: Name
    axis: Axis
    force_kip: Pos
    entry: Literal['walls','area'] = Field(description='Half total on each wall normal to force, or tributary area over plan')
    eccentricity_ft: Num = Field(default=0,description='Signed eccentricity; positive produces positive global z moment. Supply both signs as separate cases.')
    chord_axis: Axis = Field(description='Axis of perimeter chord lines to report, set from governing structural model')
    collector_amplification: Pos = 1
    collector_reach_ft: NN = Field(description='Distance along perimeter past ends of braced bay included in collector report')

class DiaphragmModel(Model):
    x_ft: Annotated[list[Num],Field(min_length=2,max_length=101)]
    y_ft: Annotated[list[Num],Field(min_length=2,max_length=101)]
    panels: Annotated[list[Annotated[list[Panel],Field(min_length=1,max_length=100)]],Field(min_length=1,max_length=100)] = Field(description='Rows by y panel, columns by x panel; effective G prime kip/in or equal-depth strips in series; zero disables panel; any zero strip disables panel conservatively')
    axial_ea_x_kip: NN
    axial_ea_y_kip: NN
    perimeter_ea_kip: NN
    frames: Annotated[list[Frame],Field(min_length=1,max_length=80)]
    cases: Annotated[list[Case],Field(min_length=1,max_length=24)]
    regularization_kip_per_in: Pos = Field(description='Small artificial spring at every DOF, never counted as actual load path')
    max_artificial_fraction: Annotated[float,Field(gt=0,lt=1)]
    deflection_limit_in: Pos
    chord_capacity_kip: Pos
    collector_capacity_kip: Pos
    flexible_ratio: Pos = 2
    storey_drift_limit_in: Pos|None = None


class _FrameResult(TypedDict):
    id: str
    axis: Axis
    reaction_kip: float
    mean_abs_drift_in: float
    max_abs_drift_in: float


def _solve(m: DiaphragmModel) -> dict:
    x=np.asarray(m.x_ft,dtype=float)*12;y=np.asarray(m.y_ft,dtype=float)*12
    nx,ny=len(x),len(y);nd=2*nx*ny
    if nd>800 or min(np.diff(x))<.01 or min(np.diff(y))<.01:raise ValueError('Grid must be strictly increasing, minimum 0.01 in step, <=800 DOFs')
    if len(m.panels)!=ny-1 or any(len(row)!=nx-1 for row in m.panels):raise ValueError('Panel dimensions must match grid intervals')
    if len({f.id for f in m.frames})!=len(m.frames) or len({c.id for c in m.cases})!=len(m.cases):raise ValueError('Duplicate frame or case ID')
    def node(i,j):return 2*(j*nx+i)
    def dof(i,j,a):return node(i,j)+(a=='Y')
    K=np.zeros((nd,nd));panel_info=[];bars=[];springs=[]
    def add(ids,b,k):K[np.ix_(ids,ids)]+=k*np.outer(b,b)
    for j,row in enumerate(m.panels):
        for i,g in enumerate(row):
            if isinstance(g,list):
                if any(0<v<1e-9 for v in g):raise ValueError('Nonzero strip stiffness must be at least 1e-9 kip/in')
                g=0. if min(g)==0 else len(g)/math.fsum(1/v for v in g)
            if 0<g<1e-9:raise ValueError('Nonzero panel stiffness must be at least 1e-9 kip/in')
            if g==0:continue
            w=x[i+1]-x[i];h=y[j+1]-y[j]
            # Constant engineering shear strain from average opposite-edge translations.
            ids=[node(i,j),node(i,j)+1,node(i+1,j),node(i+1,j)+1,node(i,j+1),node(i,j+1)+1,node(i+1,j+1),node(i+1,j+1)+1]
            b=np.array([-1/(2*h),-1/(2*w),-1/(2*h),1/(2*w),1/(2*h),-1/(2*w),1/(2*h),1/(2*w)])
            add(ids,b,g*w*h);panel_info.append((i,j,g,ids,b))
    for a in ('X','Y'):
        for j in range(ny-(a=='Y')):
            for i in range(nx-(a=='X')):
                i2=i+(a=='X');j2=j+(a=='Y');perim=(j in (0,ny-1) if a=='X' else i in (0,nx-1))
                ea=(m.axial_ea_x_kip if a=='X' else m.axial_ea_y_kip)+(m.perimeter_ea_kip if perim else 0)
                length=x[i2]-x[i] if a=='X' else y[j2]-y[j]
                ids=[dof(i,j,a),dof(i2,j2,a)];k=ea/length
                if k: add(ids,np.array([-1.,1.]),k)
                bars.append((a,i,j,i2,j2,perim,k,ids))
    for f in m.frames:
        i,j=f.start;ii,jj=f.end
        if max(i,ii)>=nx or max(j,jj)>=ny:raise ValueError('Frame node outside grid')
        if f.axis=='X':valid=j==jj and j in (0,ny-1) and i!=ii
        else:valid=i==ii and i in (0,nx-1) and j!=jj
        if not valid:raise ValueError('Frame endpoints must form a perimeter segment parallel to resisting axis')
        ids=[dof(i,j,f.axis),dof(ii,jj,f.axis)];k=f.stiffness_kip_per_in/2
        K[ids,ids]+=k;springs.append((f,ids,k))
    # Tributary weights at grid nodes, including half intervals along boundary.
    def trib(a):return np.r_[np.diff(a)[0]/2,(a[2:]-a[:-2])/2,np.diff(a)[-1]/2]
    tx=trib(x);ty=trib(y);area=np.outer(ty,tx);area/=area.sum()
    F=np.zeros((nd,len(m.cases)))
    for col,c in enumerate(m.cases):
        q=np.zeros((ny,nx));a=c.axis
        if c.entry=='area':q=area*c.force_kip
        elif a=='X':q[:,0]=q[:,-1]=ty/ty.sum()*c.force_kip/2
        else:q[0,:]=q[-1,:]=tx/tx.sum()*c.force_kip/2
        # Signed torque via opposing parallel line forces on transverse edges.
        torque=c.force_kip*c.eccentricity_ft*12
        if a=='X':
            couple=torque/(y[-1]-y[0]);q[0,:]+=couple*tx/tx.sum();q[-1,:]-=couple*tx/tx.sum()
        else:
            couple=torque/(x[-1]-x[0]);q[:,0]-=couple*ty/ty.sum();q[:,-1]+=couple*ty/ty.sum()
        F[0 if a=='X' else 1::2,col]=q.ravel()
    K.flat[::nd+1]+=m.regularization_kip_per_in
    U=np.linalg.solve(K,F)
    if not np.all(np.isfinite(U)):raise ValueError('Nonfinite displacement; check stiffness and units')
    out=[]
    for col,c in enumerate(m.cases):
        u=U[:,col];art=m.regularization_kip_per_in*u
        # Absolute artificial reaction sum counts opposite signs rather than cancelling disconnected mechanisms.
        artificial=float(np.sum(np.abs(art)))/c.force_kip
        residual=float(np.max(np.abs(K@u-F[:,col])))/c.force_kip
        pp=[dict(i=i,j=j,effective_g_kip_per_in=g,signed_shear_plf=float(g*(b@u[ids])*12000)) for i,j,g,ids,b in panel_info]
        bb=[];chord=collector=0.
        for a,i,j,ii,jj,perim,k,ids in bars:
            force=float(k*(u[ids[1]]-u[ids[0]]));is_chord=perim and a==c.chord_axis;is_collector=False
            if perim and a==c.axis:
                for f,_,_ in springs:
                    if f.axis!=a:continue
                    fi,fj=f.start;ei,ej=f.end
                    if a=='X' and j==fj:
                        lo,hi=sorted((x[fi],x[ei]));is_collector|=x[ii]>lo-c.collector_reach_ft*12+1e-8 and x[i]<hi+c.collector_reach_ft*12-1e-8
                    elif a=='Y' and i==fi:
                        lo,hi=sorted((y[fj],y[ej]));is_collector|=y[jj]>lo-c.collector_reach_ft*12+1e-8 and y[j]<hi+c.collector_reach_ft*12-1e-8
            if is_chord:chord=max(chord,abs(force))
            if is_collector:collector=max(collector,abs(force))
            bb.append(dict(axis=a,start=[i,j],end=[ii,jj],perimeter=perim,axial_force_kip=force,chord=is_chord,collector=bool(is_collector)))
        rr: list[_FrameResult]=[_FrameResult(id=f.id,axis=f.axis,reaction_kip=float(k*(u[ids[0]]+u[ids[1]])),mean_abs_drift_in=float(np.mean(np.abs(u[ids]))),max_abs_drift_in=float(np.max(np.abs(u[ids])))) for f,ids,k in springs]
        direction=0 if c.axis=='X' else 1;disp=float(np.max(np.abs(u[direction::2])));vector=float(np.max(np.hypot(u[0::2],u[1::2])))
        drifts=[r['mean_abs_drift_in'] for r in rr if r['axis']==c.axis]
        mean=math.fsum(drifts)/len(drifts) if drifts else None
        max_frame=max((r['max_abs_drift_in'] for r in rr if r['axis']==c.axis),default=0.)
        classification=None if not mean else 'flexible' if disp>m.flexible_ratio*mean else 'semi-rigid'
        path=bool(artificial<=m.max_artificial_fraction and residual<=1e-7 and drifts)
        s=dict(id=c.id,axis=c.axis,force_kip=c.force_kip,eccentricity_ft=c.eccentricity_ft,max_shear_plf=max((abs(p['signed_shear_plf']) for p in pp),default=0.),max_directional_deflection_in=disp,max_vector_deflection_in=vector,max_chord_kip=chord,max_collector_unamplified_kip=collector,max_collector_kip=collector*c.collector_amplification,mean_frame_drift_in=mean,max_frame_drift_in=max_frame,classification=classification if path else None,artificial_reaction_fraction=artificial,equilibrium_relative_residual=residual,load_path_pass=path,deflection_pass=path and disp<=m.deflection_limit_in,chord_pass=path and chord<=m.chord_capacity_kip,collector_pass=path and collector*c.collector_amplification<=m.collector_capacity_kip,frame_drift_pass=None if m.storey_drift_limit_in is None else path and max_frame<=m.storey_drift_limit_in)
        out.append(dict(summary=s,panels=pp,bars=bb,frames=rr,displacements_in=u.reshape(ny,nx,2).tolist()))
    return dict(x_ft=m.x_ft,y_ft=m.y_ft,dof_count=nd,regularization_kip_per_in=m.regularization_kip_per_in,cases=out,notes=['Constant shear panels, axial grid bars, combined perimeter EA, two half springs per braced frame.','Equal-depth strips use harmonic mean; zero strip disables full panel conservatively. Supply independently derived effective stiffness if opening redistribution differs.','Eccentricity uses opposing parallel wall line forces; deflection/classification uses maximum absolute loaded-direction nodal displacement, mean absolute same-axis frame-end drift.','Artificial fraction uses sum of absolute reactions of all regularizing springs divided by applied force. Shear strengths must be checked separately against local deck options.'])

@tool
async def analyze_shear_diaphragm(model: DiaphragmModel, output_path: str, context: ToolContext) -> dict|ToolResult:
    """Solve a bounded linear elastic in-plane rectangular-grid diaphragm, with pure constant shear panels, axial joist/girder bars, added perimeter EA and discrete braced-frame springs. Supports area or edge force entry and signed plan couples. Not a general finite-element model. Re-run for each changed stiffness zoning; local strength must be checked independently. Panel values may be effective G prime or equal-depth series strips; a missing strip conservatively removes whole panel, so explicitly derive effective values for other hole models. Does not automatically model local opening-frame members or stress concentrations.

    Args:
        model: Full geometry in ft, axial EA in kip, panel and spring stiffness in kip/in, force cases in kip. Panel rows by y and columns by x; frames use zero-based grid node indices [i,j]. Supply actual collector reach, chord axis, amplification and acceptance limits. Signed eccentricity positive creates positive z torque; the tool applies opposing wall line forces. Provide both torsion signs as separate cases and compare envelopes externally. Total DOFs <=800, max 24 cases. Artificial spring fraction threshold and classification ratio are caller-specified.
        output_path: Task JSON file for all case results, signed panel and bar forces, frame reactions, displacements and modeling assumptions. Writes only on successful numerical solve.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Case summaries and full JSON path. Summary list is shortened if needed to fit a 16500-character budget; all cases remain in the output file. Reports maximum loaded-direction and vector deflections separately. Classification uses loaded-direction absolute displacement and mean same-axis frame-end absolute drift. A failed artificial-reaction or equilibrium check invalidates acceptance flags and classification; numeric values remain diagnostic. Does not claim complete structural compliance.
    """
    try:
        r=await asyncio.to_thread(_solve,model)
        data=json.dumps(r,allow_nan=False,separators=(',',':'))
        if len(data)>8_000_000:raise ValueError('Result exceeds 8 MB; split cases')
        await context.session.write_file(output_path,data)
        summaries=[c['summary'] for c in r['cases']]
        response=dict(output_path=output_path,dof_count=r['dof_count'],case_count=len(summaries),regularization_kip_per_in=r['regularization_kip_per_in'],summaries=summaries,notes=r['notes'])
        total_summaries=len(summaries)
        while len(json.dumps(response,ensure_ascii=False))>16500 and summaries:summaries.pop()
        response['summaries_omitted']=total_summaries-len(summaries)
        return response
    except (ValueError,OverflowError,np.linalg.LinAlgError) as e:return ToolResult(False,str(e)[:500])
