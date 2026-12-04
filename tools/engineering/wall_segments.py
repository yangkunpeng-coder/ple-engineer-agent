"""Condense connected precast cantilevers on a common roof translation."""
import numpy as np
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolResult
from tools.engineering.roof_deck import Model, Pos, NN, Name

class WallPanel(Model):
    id: Name
    length_ft: Pos
    solid_fraction: Annotated[float, Field(gt=0,le=1)] = 1

class WallSegment(Model):
    id: Name
    panels: Annotated[list[WallPanel],Field(min_length=1,max_length=60)]
    joint_stiffness_kip_per_in: Annotated[list[NN],Field(max_length=59)]


def _condense(segment: WallSegment, height_ft: float, thickness_in: float, concrete_e_ksi: float, concrete_g_ksi: float, cracked_fraction: float, shear_area_fraction: float, lever_fraction: float) -> dict:
    h=height_ft*12
    n=len(segment.panels)
    if len(segment.joint_stiffness_kip_per_in)!=n-1 or len({p.id for p in segment.panels})!=n:
        raise ValueError('Require one joint stiffness per adjacent pair and unique panel IDs')
    # q = [common u, v1, theta1, ...]. Panel stiffness is inverse tip flexibility.
    K=np.zeros((1+2*n,1+2*n)); mats=[]; slips=[]
    for i,p in enumerate(segment.panels):
        l=p.length_ft*12; a=thickness_in*l; inertia=thickness_in*l**3/12*cracked_fraction
        ei=concrete_e_ksi*inertia*p.solid_fraction; ga=concrete_g_ksi*a*shear_area_fraction*p.solid_fraction
        flex=np.array([[h**3/(3*ei)+h/ga,h*h/(2*ei)],[h*h/(2*ei),h/ei]])
        k=np.zeros((3,3));k[np.ix_([0,2],[0,2])]=np.linalg.inv(flex);k[1,1]=concrete_e_ksi*a/h
        ids=[0,1+2*i,2+2*i];K[np.ix_(ids,ids)]+=k;mats.append((ids,k,l))
    for i,k in enumerate(segment.joint_stiffness_kip_per_in):
        b=np.zeros(len(K));b[1+2*i]=1;b[2+2*i]=mats[i][2]/2;b[3+2*i]=-1;b[4+2*i]=mats[i+1][2]/2
        K+=k*np.outer(b,b);slips.append((b,k))
    f=np.zeros(len(K));f[0]=1;u=np.linalg.solve(K,f)
    panels=[]
    for p,(ids,k,l) in zip(segment.panels,mats, strict=True):
        shear,axial,moment=k@u[ids];base=shear*h-moment
        panels.append(dict(id=p.id,shear_per_kip=float(shear),axial_per_kip=float(axial),base_moment_kip_in_per_kip=float(base),tie_down_conservative_per_kip=float(abs(base)/(lever_fraction*l)+abs(axial))))
    return dict(id=segment.id,stiffness_kip_per_in=float(1/u[0]),joint_shear_per_kip=[float(abs(k*(b@u))) for b,k in slips],panels=panels,unit_force_residual=float(np.max(np.abs(K@u-f))))

@tool
def condense_precast_wall_segments(segments: Annotated[list[WallSegment],Field(min_length=1,max_length=40)], height_ft: Pos, thickness_in: Pos, concrete_e_ksi: Pos, concrete_g_ksi: Pos, cracked_fraction: Annotated[float,Field(gt=0,le=1)], shear_area_fraction: Annotated[float,Field(gt=0,le=1)], lever_fraction: Annotated[float,Field(gt=0,le=1)]) -> dict | ToolResult:
    """Condense jointed fixed-base cantilever wall panels onto a common roof lateral translation; recover unit-load joint shear, panel base moment and axial force including flexural and shear flexibility. Supports partial-height openings by scaling EI and GA but not EA. Does not model foundation flexibility, connector yielding or out-of-plane response.

    Args:
        segments: Continuous wall runs with ordered panel IDs, lengths in ft, optional solid height fractions and one total vertical shear spring stiffness per adjacent joint in kip/in; zero means disconnected joint.
        height_ft: Cantilever height from foundation to diaphragm, excluding parapet.
        thickness_in: Panel thickness in inches.
        concrete_e_ksi: Concrete elastic modulus in kip/in2.
        concrete_g_ksi: Concrete shear modulus in kip/in2.
        cracked_fraction: Multiplier on gross in-plane moment of inertia.
        shear_area_fraction: Effective shear area divided by gross area.
        lever_fraction: Internal base-couple lever arm divided by panel length.

    Returns:
        Segment stiffness and unit-force panel/joint demands, conservative tie-down coefficient and equilibrium residual. Scale by independently determined segment design forces. No capacity or system qualification judgment.
    """
    try:
        if sum(len(s.panels) for s in segments)>180 or len({s.id for s in segments})!=len(segments):raise ValueError('At most 180 panels and unique segment IDs')
        rows=[_condense(s,height_ft,thickness_in,concrete_e_ksi,concrete_g_ksi,cracked_fraction,shear_area_fraction,lever_fraction) for s in segments]
        import json
        if len(json.dumps(rows))>17000:raise ValueError('Result exceeds context budget; split segments')
        return dict(segments=rows,notes=['Base tie-down coefficient is absolute base couple divided by lever plus absolute coupling axial force (conservative).','Panel moment and axial signs refer to positive common roof translation.'])
    except (ValueError,np.linalg.LinAlgError,OverflowError) as e:return ToolResult(False,str(e)[:400])
