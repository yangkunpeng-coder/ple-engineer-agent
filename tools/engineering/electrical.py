"""Bounded deterministic electrical design-basis calculations with caller-supplied catalogs."""
import math
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult


class ConductorOption(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    size: str = Field(min_length=1,max_length=40,description='Conductor size label from source catalog')
    ampacity_a: float = Field(gt=0,le=1e6,description='Allowable current of one conductor after applicable derating, A')
    resistance_ohm_per_kft: float = Field(ge=0,le=1e5,description='AC resistance of one conductor, ohm/1000 ft')
    reactance_ohm_per_kft: float = Field(ge=0,le=1e5,description='AC reactance of one conductor, ohm/1000 ft')
    area_in2: float = Field(gt=0,le=1000,description='Overall insulated cross-sectional area of one phase conductor, in²')
    other_conductor_area_in2: float = Field(ge=0,le=1000,description='Combined area of all additional conductors in each raceway, e.g. grounding conductor, in²; exclude full-size conductors counted separately')
    parallel_allowed: bool = Field(default=True,description='Whether this size is allowed in parallel sets under governing rules')


class RacewayOption(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    size: str = Field(min_length=1,max_length=40,description='Raceway trade-size label')
    interior_area_in2: float = Field(gt=0,le=1e5,description='Usable interior cross-sectional area, in²')


@tool
def evaluate_feeder_options(voltage_v: Annotated[float,Field(gt=0,le=1e6)],
                            design_current_a: Annotated[float,Field(gt=0,le=1e6)],
                            length_ft: Annotated[float,Field(ge=0,le=1e7)],
                            power_factor: Annotated[float,Field(gt=0,le=1)],
                            conductors: Annotated[list[ConductorOption],Field(min_length=1,max_length=100)],
                            raceways: Annotated[list[RacewayOption],Field(min_length=1,max_length=50)],
                            installed_raceway: str,
                            available_raceways: Annotated[int,Field(ge=1,le=32)],
                            full_size_conductors_per_set: Annotated[int,Field(ge=1,le=20)],
                            max_voltage_drop_pct: Annotated[float,Field(gt=0,le=100)],
                            max_fill_pct: Annotated[float,Field(gt=0,le=100)],
                            max_results: Annotated[int,Field(ge=1,le=30)] = 10) -> dict | ToolResult:
    """Evaluate three-phase lagging-power-factor feeder selections against ampacity, voltage drop and raceway fill. One equal-length parallel set per raceway. Prefer the installed raceway if any option fits; otherwise identify the smallest larger supplied raceway by interior area. No embedded conductor catalog or electrical-code judgement.

    Args:
        voltage_v: Nominal line-to-line voltage, V.
        design_current_a: Design current including required demand factors, A.
        length_ft: One-way developed route length, ft.
        power_factor: Lagging displacement power factor.
        conductors: Candidate conductor properties and additional conductor areas from governing data; caller determines allowed parallel sizes and derating.
        raceways: Candidate raceways of the same permitted material and construction, from source catalog.
        installed_raceway: Exact size label of existing/modelled raceway.
        available_raceways: Maximum number of physical parallel raceways.
        full_size_conductors_per_set: Number of full-size insulated conductors in each raceway, including any full-size neutral.
        max_voltage_drop_pct: Allowed voltage drop for this feeder as percent, not fraction.
        max_fill_pct: Allowed raceway fill as percent, not fraction.
        max_results: Maximum candidate selections returned, sorted by raceway area then total conductor area and number of sets; not a cost optimization.

    Returns:
        Whether installed size has a feasible option, required size if not, candidate ampacity/drop/fill and search counts. Does not check cumulative voltage drop, harmonics, thermal conditions, protection or code beyond supplied constraints.
    """
    if not all(math.isfinite(x) for x in (voltage_v,design_current_a,length_ft,power_factor,max_voltage_drop_pct,max_fill_pct)):
        return ToolResult(False,'Inputs must be finite')
    by_size={r.size:r for r in raceways}
    if len(by_size)!=len(raceways) or len({c.size for c in conductors})!=len(conductors) or installed_raceway not in by_size:
        return ToolResult(False,'Unique catalog sizes and installed raceway entry required')
    existing=by_size[installed_raceway]
    ordered=[existing, *sorted((r for r in raceways if r.interior_area_in2 > existing.interior_area_in2), key=lambda r: (r.interior_area_in2, r.size))]
    sin_phi=math.sqrt(max(0.,1-power_factor**2))
    checked=0
    for r in ordered:
        feasible=[]
        for c in conductors:
            for n in range(1,available_raceways+1):
                checked+=1
                if n>1 and not c.parallel_allowed:
                    continue
                amp=n*c.ampacity_a
                occupied=full_size_conductors_per_set*c.area_in2+c.other_conductor_area_in2
                fill=100*occupied/r.interior_area_in2
                drop=math.sqrt(3)*design_current_a*(c.resistance_ohm_per_kft*power_factor+c.reactance_ohm_per_kft*sin_phi)*length_ft/1000/n
                pct=100*drop/voltage_v
                if amp+1e-9>=design_current_a and fill<=max_fill_pct+1e-9 and pct<=max_voltage_drop_pct+1e-9:
                    feasible.append({'size':c.size,'sets':n,'raceway':r.size,'ampacity_a':amp,'vd_v':drop,'vd_pct':pct,'fill_pct':fill,'total_occupied_area_in2':occupied*n})
        if feasible:
            feasible.sort(key=lambda x:(x['total_occupied_area_in2'],x['sets'],x['size']))
            return {'status':'feasible','installed_raceway_feasible':r.size==installed_raceway,
                    'required_raceway':r.size,'candidate_count':len(feasible),'checked_combinations':checked,'candidates':feasible[:max_results]}
    return {'status':'no_feasible_selection','installed_raceway_feasible':False,'required_raceway':None,'candidate_count':0,'checked_combinations':checked,'candidates':[]}


class FaultBus(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    id: str = Field(min_length=1,max_length=60,description='Unique bus ID')
    voltage_v: float = Field(gt=0,le=1e6,description='Nominal line-to-line voltage of bus, V')
    motor_fla_a: float = Field(default=0,ge=0,le=1e6,description='Motor full-load current connected at this bus for arithmetic contribution, A; use zero if excluded by basis')
    ratings_ka: list[Annotated[float,Field(gt=0,le=10000)]] = Field(min_length=1,max_length=30,description='Permitted standard symmetrical ratings, kA')
    minimum_rating_ka: float = Field(default=0,ge=0,le=10000,description='Governing equipment minimum symmetrical rating, kA')


class FaultBranch(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    upstream: str = Field(description='Parent bus ID')
    downstream: str = Field(description='Child bus ID')
    resistance_ohm: float = Field(ge=0,le=1e6,description='Total branch resistance referred to downstream bus voltage, ohms; include transformer equivalent impedance if present')
    reactance_ohm: float = Field(ge=0,le=1e6,description='Total branch reactance referred to downstream bus voltage, ohms')


@tool
def calculate_radial_faults(source_bus: str, source_fault_mva: Annotated[float,Field(gt=0,le=1e7)],
                            source_x_over_r: Annotated[float,Field(ge=0,le=1e5)],
                            buses: Annotated[list[FaultBus],Field(min_length=1,max_length=50)],
                            branches: Annotated[list[FaultBranch],Field(max_length=49)],
                            motor_multiplier: Annotated[float,Field(ge=0,le=100)] = 0.) -> dict | ToolResult:
    """Calculate symmetrical three-phase bolted short-circuit current for a single-source radial network at nominal prefault voltage. Complex impedance is referred across voltage changes; optional arithmetic motor contribution is propagated upstream only through equal-voltage branches. Not an arc-flash, unbalanced-fault, meshed-network or protection coordination solver.

    Args:
        source_bus: ID of the root utility/source bus.
        source_fault_mva: Available three-phase short-circuit apparent power at root, MVA.
        source_x_over_r: Root source impedance X/R ratio.
        buses: Bus voltage, supplied minimum/standard ratings and any included motor full-load current. Include intermediate buses if needed.
        branches: Exactly one incoming branch for each non-root bus. Supply complex ohms already referred to downstream voltage. For a transformer use magnitude (percent Z / 100) * downstream V² / rated VA and split by its X/R; for a cable use per-length impedance times one-way length divided by parallel sets.
        motor_multiplier: Arithmetic multiple of connected motor full-load amps, per governing method; default zero excludes motors.

    Returns:
        Symmetrical source fault current, arithmetic motor contribution, total available current and next permitted equipment rating for each bus. Missing feasible ratings are flagged; no compliance certification.
    """
    if not all(math.isfinite(x) for x in (source_fault_mva,source_x_over_r,motor_multiplier)):
        return ToolResult(False,'Source parameters must be finite')
    by_id={b.id:b for b in buses}
    if len(by_id)!=len(buses) or source_bus not in by_id or len(branches)!=len(buses)-1:
        return ToolResult(False,'Expected unique buses and a single-root radial tree')
    parent={}
    for e in branches:
        if e.upstream not in by_id or e.downstream not in by_id or e.upstream==e.downstream or e.downstream==source_bus or e.downstream in parent:
            return ToolResult(False,'Invalid or multiple-parent branch')
        parent[e.downstream]=e
    root=by_id[source_bus]
    mag=root.voltage_v**2/(source_fault_mva*1e6)
    r=mag/math.hypot(1,source_x_over_r)
    impedances={source_bus:complex(r,r*source_x_over_r)}
    order=[source_bus]
    pending=set(by_id)-{source_bus}
    while pending:
        ready=sorted(n for n in pending if n in parent and parent[n].upstream in impedances)
        if not ready:
            return ToolResult(False,'Network has a cycle or disconnected buses')
        for n in ready:
            edge=parent[n]; u=by_id[edge.upstream]; d=by_id[n]
            impedances[n]=impedances[u.id]*(d.voltage_v/u.voltage_v)**2+complex(edge.resistance_ohm,edge.reactance_ohm)
            order.append(n)
        pending.difference_update(ready)
    motors={b.id:b.motor_fla_a*motor_multiplier/1000 for b in buses}
    for n in reversed(order[1:]):
        up=parent[n].upstream
        if by_id[n].voltage_v==by_id[up].voltage_v:
            motors[up]+=motors[n]
    rows=[]
    for b in buses:
        z=impedances[b.id]
        if not math.isfinite(abs(z)) or abs(z)<=0:
            return ToolResult(False,'Invalid calculated source impedance')
        source_ka=b.voltage_v/(math.sqrt(3)*abs(z))/1000
        total=source_ka+motors[b.id]
        rating=next((x for x in sorted(b.ratings_ka) if x>=max(total,b.minimum_rating_ka)),None)
        rows.append({'bus':b.id,'voltage_v':b.voltage_v,'r_ohm':z.real,'x_ohm':z.imag,'source_fault_ka':source_ka,
                     'motor_ka':motors[b.id],'available_fault_ka':total,'specified_rating_ka':rating,'rating_available':rating is not None})
    return {'all_ratings_available':all(x['rating_available'] for x in rows),'buses':rows}


class GeneratorLoad(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    id: str = Field(min_length=1,max_length=60,description='Unique transferred load tag')
    running_kva: float = Field(ge=0,le=1e6,description='Running apparent load, kVA')
    starting_kva: float = Field(ge=0,le=1e6,description='Scheduled starting apparent load, kVA')
    first_step_required: bool = Field(default=False,description='Must be included in first load step under governing sequence rules')


@tool
def check_generator_steps(rated_kva: Annotated[float,Field(gt=0,le=1e6)],
                          rated_kw: Annotated[float,Field(gt=0,le=1e6)],
                          rated_power_factor: Annotated[float,Field(gt=0,le=1)],
                          subtransient_reactance_pu: Annotated[float,Field(gt=0,le=10)],
                          loads: Annotated[list[GeneratorLoad],Field(min_length=1,max_length=100)],
                          steps: Annotated[list[list[str]],Field(min_length=1,max_length=50)],
                          recovery_intercept_s: Annotated[float,Field(ge=0,le=1000)],
                          recovery_s_per_pct: Annotated[float,Field(ge=0,le=1000)],
                          max_dip_pct: Annotated[float,Field(gt=0,le=100)],
                          max_recovery_s: Annotated[float,Field(gt=0,le=10000)]) -> dict | ToolResult:
    """Validate an explicit generator step-load sequence using a supplied simplified subtransient voltage dip and linear recovery model. Each load appears exactly once; mandatory first-step loads and steady-state capacity are checked. Does not optimize sequences or replace manufacturer transient simulation.

    Args:
        rated_kva: Alternator standby apparent power, kVA.
        rated_kw: Set standby real-power rating, kW.
        rated_power_factor: Power factor to convert cumulative running kVA to kW under the specified method.
        subtransient_reactance_pu: Saturated direct-axis subtransient reactance on alternator base, per unit.
        loads: All transferred loads with scheduled running and starting kVA and first-step requirement flags.
        steps: Ordered nonempty groups of load tags, with each load exactly once.
        recovery_intercept_s: Constant recovery time in supplied model, seconds.
        recovery_s_per_pct: Recovery time coefficient per percentage point of voltage dip.
        max_dip_pct: Maximum permissible step voltage dip, percent.
        max_recovery_s: Maximum permissible recovery time, seconds.

    Returns:
        Per-step starting and prior running kVA, calculated voltage dip, recovery time, and violations including final running capacity.
    """
    if not all(math.isfinite(x) for x in (rated_kva,rated_kw,rated_power_factor,subtransient_reactance_pu,recovery_intercept_s,recovery_s_per_pct,max_dip_pct,max_recovery_s)):
        return ToolResult(False,'Generator inputs must be finite')
    by_id={x.id:x for x in loads}
    if len(by_id)!=len(loads) or any(not group for group in steps) or sum(len(g) for g in steps)!=len(loads):
        return ToolResult(False,'Unique loads and nonempty steps covering each load once are required')
    flattened=[x for group in steps for x in group]
    if len(set(flattened))!=len(flattened) or set(flattened)!=set(by_id):
        return ToolResult(False,'Step loads must match load catalog exactly, without duplicates')
    violations=[]
    missing=[x.id for x in loads if x.first_step_required and x.id not in steps[0]]
    if missing:
        violations.append({'kind':'missing_first_step_loads','loads':missing})
    running=0.; rows=[]
    for i,group in enumerate(steps,1):
        start=sum(by_id[x].starting_kva for x in group)
        dip=100*subtransient_reactance_pu*start/(rated_kva+subtransient_reactance_pu*(start+running))
        recovery=recovery_intercept_s+recovery_s_per_pct*dip
        row={'step':i,'loads':group,'step_kva_start':start,'running_kva_before':running,'voltage_dip_pct':dip,'recovery_s':recovery}
        running+=sum(by_id[x].running_kva for x in group)
        row['running_kva_after']=running
        rows.append(row)
        if dip>max_dip_pct:
            violations.append({'kind':'voltage_dip','step':i})
        if recovery>max_recovery_s:
            violations.append({'kind':'recovery_time','step':i})
    kw=running*rated_power_factor
    if kw>rated_kw or running>rated_kva:
        violations.append({'kind':'running_capacity'})
    return {'ok':not violations,'steps':rows,'final_running_kva':running,'final_running_kw':kw,'violations':violations}
