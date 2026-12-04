"""Wind patch transfer and independent precast panel checks; US customary units."""
import itertools
import csv
import io
import json
import math
from typing import Annotated, TypedDict
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.engineering.roof_deck import Model, Name, Num, Pos, NN

class WindLine(Model):
    id: Name
    length_ft: Pos
    inward_normal: tuple[Num, Num]

class Panel(Model):
    id: Name
    line: Name
    s0_ft: NN
    s1_ft: Pos
    thickness_in: Pos
    top_z_ft: Pos
    openings_ft: Annotated[list[tuple[NN, NN]], Field(max_length=20)] = Field(default_factory=list, description='Opening horizontal extents measured along wall line, not panel-local; vertical dimensions not used for pier strips')

class WindBand(Model):
    id: Name
    lower_ft: NN
    upper_ft: Pos

class WindCase(Model):
    id: Name
    azimuth_deg: Annotated[float,Field(ge=0,lt=360)]
    pressure_factor: Pos = 1
    eccentricity_fraction: Num = 0
    perpendicular_width_ft: NN = 0

class WindInput(Model):
    lines: Annotated[list[WindLine], Field(min_length=1,max_length=60)]
    panels: Annotated[list[Panel], Field(min_length=1,max_length=400)]
    bands: Annotated[list[WindBand], Field(min_length=1,max_length=30)]
    roof_height_ft: Pos
    wind_speed_mph: Pos
    kzt: Pos
    kd: Pos
    ke: Pos
    kz_coefficient: Pos
    kz_gradient_height_ft: Pos
    kz_exponent: Pos
    kz_min_height_ft: Pos
    load_factor: Pos
    parapet_band: Name = 'P'
    cases: Annotated[list[WindCase], Field(min_length=1,max_length=24)]


def _unique(items):
    d={x.id:x for x in items}
    if len(d)!=len(items):raise ValueError('Duplicate ID')
    return d


def _panel_ranges(panels, lines, roof):
    ids=_unique(panels)
    for p in panels:
        if p.line not in lines or not p.s0_ft<p.s1_ft<=lines[p.line].length_ft+1e-8 or p.top_z_ft<roof:
            raise ValueError(f'Invalid panel extent or top: {p.id}')
    for line in lines.values():
        pp=sorted((p.s0_ft,p.s1_ft) for p in panels if p.line==line.id)
        if not pp or abs(pp[0][0])>1e-7 or abs(pp[-1][1]-line.length_ft)>1e-7 or any(abs(a[1]-b[0])>1e-7 for a,b in itertools.pairwise(pp)):
            raise ValueError(f'Panel gaps or overlaps on {line.id}')
    return ids


class PatchTransfer(TypedDict):
    patch_id: str
    pressure_psf_strength: float
    roof_kip: float
    base_kip: float


class WindCaseReport(TypedDict):
    id: str
    line_loads_kip_per_ft: dict[str, float]
    line_transfer: dict[str, dict[str, float]]
    resultant_kip: list[float]
    torque_kip_ft: float
    patches: list[PatchTransfer]


class WindReport(TypedDict):
    qh_psf_strength: float
    load_factor: float
    cases: list[WindCaseReport]


def _wind(m: WindInput, raw: bytes) -> WindReport:
    lines=_unique(m.lines);panels=_panel_ranges(m.panels,lines,m.roof_height_ft);_unique(m.cases);_unique(m.bands)
    for l in m.lines:
        if abs(math.hypot(*l.inward_normal)-1)>1e-8:raise ValueError('Inward normal must have unit length')
    bands=sorted(m.bands,key=lambda b:b.lower_ft)
    if m.parapet_band in {b.id for b in bands} or bands[0].lower_ft!=0 or abs(bands[-1].upper_ft-m.roof_height_ft)>1e-8 or any(b.upper_ft<=b.lower_ft for b in bands) or any(abs(a.upper_ft-b.lower_ft)>1e-8 for a,b in itertools.pairwise(bands)):
        raise ValueError('Wall bands must partition foundation to deck; parapet is separate')
    patches={f'{p.id}-{b.id}':(p,b.lower_ft,b.upper_ft,False) for p in panels.values() for b in bands}
    patches.update({f'{p.id}-{m.parapet_band}':(p,m.roof_height_ft,p.top_z_ft,True) for p in panels.values() if p.top_z_ft>m.roof_height_ft})
    if len(patches)!=len(panels)*len(bands)+sum(p.top_z_ft>m.roof_height_ft for p in panels.values()):raise ValueError('Ambiguous patch ID')
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not reader.fieldnames or not {'patch_id','azimuth_deg','cp'}<=set(reader.fieldnames):raise ValueError('Coefficient CSV must contain patch_id,azimuth_deg,cp')
    angles={c.azimuth_deg for c in m.cases};coeff={}
    for i,row in enumerate(reader):
        if i>=100000:raise ValueError('Coefficient row budget exceeded')
        angle=float(row['azimuth_deg']);v=float(row['cp']);pid=row['patch_id']
        if not math.isfinite(angle) or not math.isfinite(v) or abs(v)>100:raise ValueError('Invalid coefficient')
        if angle in angles and pid in patches:
            key=(angle,pid)
            if key in coeff:raise ValueError(f'Duplicate coefficient {key}')
            coeff[key]=v
    if len(coeff)!=len(angles)*len(patches):raise ValueError('Missing required patch coefficients')
    def q(z):return .00256*m.kz_coefficient*(max(z,m.kz_min_height_ft)/m.kz_gradient_height_ft)**m.kz_exponent*m.kzt*m.kd*m.ke*m.wind_speed_mph**2
    qh=q(m.roof_height_ft);out: list[WindCaseReport]=[]
    for c in m.cases:
        if c.eccentricity_fraction and not c.perpendicular_width_ft:raise ValueError('Torsion requires perpendicular dimension')
        sums={l:[0.,0.,0.] for l in lines};details: list[PatchTransfer]=[]
        for pid,(p,a,b,parapet) in patches.items():
            cp=coeff[c.azimuth_deg,pid];pressure=(q(p.top_z_ft) if parapet else qh)*cp
            force=pressure*(b-a)*(p.s1_ft-p.s0_ft)/1000;roof=force*(a+b)/(2*m.roof_height_ft);base=force-roof
            factor=m.load_factor*c.pressure_factor
            sums[p.line][0]+=roof*factor;sums[p.line][1]+=base*factor;sums[p.line][2]+=roof*factor if parapet else 0
            details.append(PatchTransfer(patch_id=pid,pressure_psf_strength=pressure,roof_kip=roof*factor,base_kip=base*factor))
        fx=sum(sums[l.id][0]*l.inward_normal[0] for l in lines.values());fy=sum(sums[l.id][0]*l.inward_normal[1] for l in lines.values())
        # Meteorological azimuth is FROM north clockwise; projection onto wind travel direction.
        a=math.radians(c.azimuth_deg);projected=abs(-fx*math.sin(a)-fy*math.cos(a))
        torque=c.eccentricity_fraction*c.perpendicular_width_ft*projected
        out.append(WindCaseReport(id=c.id,line_loads_kip_per_ft={k:v[0]/lines[k].length_ft for k,v in sums.items()},line_transfer={k:dict(roof_kip=v[0],base_kip=v[1],parapet_roof_kip=v[2]) for k,v in sums.items()},resultant_kip=[fx,fy],torque_kip_ft=torque,patches=details))
    return WindReport(qh_psf_strength=qh,load_factor=m.load_factor,cases=out)

@tool
async def calculate_wind_patch_transfer(model: WindInput, coefficients_path: str, output_path: str, context: ToolContext) -> dict | ToolResult:
    """Compute gross facade patch pressures and simple-span roof/base reactions including parapet lever action. Applies caller-specified exposure, elevation, pressure/load factors; torsion uses projected factored resultant. No internal pressure added; caller confirms its cancellation. CSV patch IDs use panel-band convention.

    Args:
        model: Wall lines, full panel extents, wall elevation bands, pressure parameters and wind cases. Panel extents must partition each line. Explicit load factor (1 strength or e.g. 0.6 ASD); torsion eccentricity is signed fraction of perpendicular width.
        coefficients_path: Task-container UTF-8 CSV with patch_id, azimuth_deg, cp; exact azimuth match, no interpolation. Parapet coefficients are net values, other coefficients referenced to mean roof height.
        output_path: Task JSON file with pressures, signed transfers and line loads, in kip/ft, plus torque in kip-ft for each case.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Strength-level roof velocity pressure, case count and output path. Transfer each case ID, line_loads_kip_per_ft and torque_kip_ft to the structured diaphragm solver. No code or permit determination.
    """
    try:
        raw=await context.session.read_file(coefficients_path)
        if len(raw)>4_000_000:raise ValueError('Coefficient file exceeds 4 MB')
        r=_wind(model,raw);data=json.dumps(r,allow_nan=False,separators=(',',':'))
        if len(data)>8_000_000:raise ValueError('Result exceeds 8 MB')
        await context.session.write_file(output_path,data)
        return dict(output_path=output_path,qh_psf_strength=r['qh_psf_strength'],case_count=len(r['cases']),load_factor=r['load_factor'])
    except (ValueError,TypeError,KeyError,OverflowError) as e:return ToolResult(False,str(e)[:500])

class PanelRules(Model):
    roof_height_ft: Pos
    concrete_e_ksi: Pos
    concrete_g_ksi: Pos
    shear_flexibility_factor: Pos
    min_leg_width_ft: Pos
    weight_pcf: Pos
    dead_factor: NN
    embed_capacity_kip: Pos
    max_embed_spacing_ft: Pos
    min_embeds: Annotated[int,Field(ge=0,le=100)]
    base_capacity_kip_per_ft: Pos
    tiedown_capacity_kip: Pos
    embed_cost: NN
    tiedown_cost: NN
    max_drift_in: Pos


def _piers(panels,r):
    _unique(panels);out=[];ignored=[]
    for p in panels:
        if p.s1_ft<=p.s0_ft or p.top_z_ft<r.roof_height_ft:raise ValueError('Invalid panel extent or top')
        edges=sorted(p.openings_ft);last=p.s0_ft;legs=[]
        for a,b in edges:
            if not last<=a<b<=p.s1_ft:raise ValueError(f'Invalid/overlapping opening on {p.id}; merge intervals first')
            if a>last:legs.append((last,a))
            last=b
        if last<p.s1_ft:legs.append((last,p.s1_ft))
        for j,(a,b) in enumerate(legs):
            if b-a<r.min_leg_width_ft:ignored.append(dict(panel=p.id,s0_ft=a,s1_ft=b));continue
            l=(b-a)*12;h=r.roof_height_ft*12;t=p.thickness_in
            k=1/(h**3/(3*r.concrete_e_ksi*t*l**3/12)+r.shear_flexibility_factor*h/(r.concrete_g_ksi*t*l))
            out.append(dict(id=f'{p.id}:{j+1}',panel=p.id,line=p.line,s0_ft=a,s1_ft=b,station_ft=(a+b)/2,stiffness_kip_per_in=k))
    return out,ignored

@tool
async def check_independent_wall_panels(panels: Annotated[list[Panel],Field(min_length=1,max_length=400)], rules: PanelRules, output_path: str, context: ToolContext, diaphragm_results_path: str | None = None) -> dict | ToolResult:
    """Generate independent cantilever piers from opening strips; optionally check panel connection and stability demands from structured diaphragm results. No panel-to-panel shear transfer, gross panel weight, signed pier shear summed per panel before envelope. Caller supplies allowable basis and all vendor limits.

    Args:
        panels: Panel geometry and opening horizontal intervals in wall-line coordinates; union overlapping openings before calling.
        rules: Concrete properties, shear flexibility, minimum pier width, gross-weight factor, allowable embed/base/tiedown capacities, spacing and unit costs, drift limit.
        output_path: Task JSON file containing pier IDs, positions, stiffness, ignored legs and optional panel checks.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        diaphragm_results_path: Optional structured diaphragm result JSON (same pier IDs and stiffnesses, ASD demands); omit to only generate piers. Caller must confirm load basis before use.

    Returns:
        Output path, pier count, ignored leg count, and panel check failure count if demands provided. To build the structured solver input, select id, line, station_ft and stiffness_kip_per_in from each pier. No connection approval; excludes out-of-plane behavior and anchor detailing.
    """
    try:
        pp,ignored=_piers(panels,rules);out: dict = dict(piers=pp,ignored_legs=ignored);fail=None
        if diaphragm_results_path:
            raw=await context.session.read_file(diaphragm_results_path)
            if len(raw)>8_000_000:raise ValueError('Diaphragm result exceeds 8 MB')
            rr=json.loads(raw);expected={p['id']:p for p in pp};env={p.id:0. for p in panels};drift=env.copy()
            if not rr['cases']:raise ValueError('No load cases')
            for c in rr['cases']:
                actual={s['id']:s for s in c['piers']}
                if len(actual)!=len(c['piers']) or actual.keys()!=expected.keys():raise ValueError('Pier IDs do not match')
                sums={p.id:0. for p in panels}
                for k,p in expected.items():
                    s=actual[k];force=float(s['reaction_kip']);disp=float(s['displacement_in'])
                    if s['line']!=p['line'] or not math.isfinite(force) or not math.isfinite(disp) or not math.isclose(force,p['stiffness_kip_per_in']*disp,rel_tol=1e-6,abs_tol=1e-7):raise ValueError('Inconsistent pier demand/stiffness')
                    sums[p['panel']]+=force;drift[p['panel']]=max(drift[p['panel']],abs(disp))
                for p,v in sums.items():env[p]=max(env[p],abs(v))
            checks=[]
            for p in panels:
                L=p.s1_ft-p.s0_ft;d=env[p.id];r=rules;weight=L*p.top_z_ft*p.thickness_in/12*r.weight_pcf/1000;overturn=d*r.roof_height_ft;resist=r.dead_factor*weight*L/2
                n=max(r.min_embeds,math.ceil(L/r.max_embed_spacing_ft),math.ceil(d/r.embed_capacity_kip));tie=overturn>resist
                passed=d<=L*r.base_capacity_kip_per_ft and overturn<=resist+(r.tiedown_capacity_kip*L if tie else 0) and drift[p.id]<=r.max_drift_in
                checks.append(dict(panel=p.id,shear_kip=d,base_capacity_kip=L*r.base_capacity_kip_per_ft,drift_in=drift[p.id],gross_weight_kip=weight,overturn_kip_ft=overturn,dead_resistance_kip_ft=resist,tiedown=tie,embeds=n,cost_usd=n*r.embed_cost+tie*r.tiedown_cost,passed=passed))
            out['panel_checks']=checks;fail=sum(not c['passed'] for c in checks);out['total_connection_cost_usd']=sum(c['cost_usd'] for c in checks)
        await context.session.write_file(output_path,json.dumps(out,allow_nan=False,separators=(',',':')))
        return dict(output_path=output_path,pier_count=len(pp),ignored_leg_count=len(ignored),failed_panels=fail)
    except (ValueError,TypeError,KeyError,OverflowError) as e:return ToolResult(False,str(e)[:500])
