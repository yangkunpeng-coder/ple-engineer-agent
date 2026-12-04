"""Statically determinate flexible-diaphragm beam section demands."""
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolResult
from tools.engineering.roof_deck import Model, Num, Pos, Name

class PointForce(Model):
    x_ft: Num
    force_kip: Num

class LineForce(Model):
    start_ft: Num
    end_ft: Num
    force_kip_per_ft: Num

class BeamSection(Model):
    id: Name
    x_ft: Num
    net_depth_ft: Pos

@tool
def calculate_flexible_diaphragm_beam(span_ft: Pos, point_loads: Annotated[list[PointForce],Field(max_length=300)], line_loads: Annotated[list[LineForce],Field(max_length=100)], sections: Annotated[list[BeamSection],Field(min_length=1,max_length=80)]) -> dict | ToolResult:
    """Calculate a simply supported flexible diaphragm idealization from signed point and uniform line loads. Returns both sides of each cut at concentrated forces, section mean shear flow using supplied net depth, and chord force from bending moment divided by net depth. No accidental torsion in this idealization. Caller supplies direction-specific mass load, effective net section depth, cut coordinates and separate wall self-inertia.

    Args:
        span_ft: Distance between resisting wall lines in ft; beam coordinate starts at zero.
        point_loads: Signed point forces in kip and coordinates within span.
        line_loads: Signed uniform distributed forces in kip/ft and start/end positions within span.
        sections: Unique section IDs, coordinates in ft, positive effective net diaphragm depth in ft. Include support cuts and critical sections on both sides of openings where depth changes.

    Returns:
        Total force, simple-support reactions, and signed section shears/moments plus absolute peak shear flow in plf and chord demand in kip. Results at supplied cuts only; no automatic envelope or collector analysis.
    """
    if len({s.id for s in sections})!=len(sections) or any(not 0<=p.x_ft<=span_ft for p in point_loads) or any(not 0<=p.start_ft<p.end_ft<=span_ft for p in line_loads) or any(not 0<=s.x_ft<=span_ft for s in sections):return ToolResult(False,'Invalid load or section coordinate, or duplicate ID')
    total=sum(p.force_kip for p in point_loads)+sum(p.force_kip_per_ft*(p.end_ft-p.start_ft) for p in line_loads)
    moment=sum(p.force_kip*p.x_ft for p in point_loads)+sum(p.force_kip_per_ft*(p.end_ft-p.start_ft)*(p.start_ft+p.end_ft)/2 for p in line_loads)
    right=moment/span_ft;left=total-right;rows=[]
    for s in sections:
        x=s.x_ft
        v=left-sum(p.force_kip for p in point_loads if p.x_ft<x);m=left*x-sum(p.force_kip*(x-p.x_ft) for p in point_loads if p.x_ft<x)
        for p in line_loads:
            l=max(0,min(x,p.end_ft)-p.start_ft);v-=p.force_kip_per_ft*l;m-=p.force_kip_per_ft*l*(x-p.start_ft-l/2)
        after=v-sum(p.force_kip for p in point_loads if p.x_ft==x)
        # Exterior side of supports excluded; only interior cut used at each support.
        peak=abs(after) if x==0 else abs(v) if x==span_ft else max(abs(v),abs(after))
        rows.append(dict(id=s.id,x_ft=x,shear_left_kip=v,shear_right_kip=after,moment_kip_ft=m,shear_flow_plf=peak*1000/s.net_depth_ft,chord_force_kip=abs(m)/s.net_depth_ft))
    import json
    if len(json.dumps(rows))>17500:return ToolResult(False,'Output exceeds context budget; split cuts')
    return dict(total_force_kip=total,left_reaction_kip=left,right_reaction_kip=right,sections=rows,notes=['Flexible beam only; take independent rigid and semi-rigid envelopes and add direct wall inertia per governing protocol.','Section cuts only; include critical load and depth transitions. No automatic collector forces.'])
