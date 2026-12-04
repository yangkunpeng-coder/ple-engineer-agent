"""Explicit cable heat balances; no embedded project catalogs or regulatory tables."""
import math
from typing import Annotated, Literal, NotRequired, TypedDict
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Pos = Annotated[float, Field(ge=1e-8, le=1e9, allow_inf_nan=False)]
Nonneg = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Temp = Annotated[float, Field(ge=-100, le=250, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=64)]

class Model(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Duct(Model):
    id: Name
    x_m: Annotated[float, Field(ge=-100, le=100, allow_inf_nan=False)]
    depth_m: Pos
    reserved: bool = False
    operating_current_a: Nonneg = 0
    ccc: Annotated[int, Field(ge=1, le=50)] = 3
    resistance_ohm_per_kft_at_tc: Nonneg = 0

@tool
def calculate_duct_mutual_heating(ducts: Annotated[list[Duct], Field(min_length=1,max_length=64)],
                                  earth_resistivity_k_m_w: Pos,
                                  load_factor: Annotated[float,Field(ge=0,le=1,allow_inf_nan=False)] = 1.0) -> dict | ToolResult:
    """Compute mutual temperature rise of ducts using the half-space image-distance logarithmic model, excluding self-heating. Each occupied duct carries its actual operating current per set, not rated ampacity. Reserved ducts cannot be assigned new loads; their existing heat, if known, may be included explicitly.

    Args:
        ducts: Unique duct IDs, horizontal centres and positive depths in metres, reservation status, actual per-set operating current, current-carrying conductor count, and AC resistance at calculation conductor temperature in ohm/kft. Set current zero only for truly unloaded ducts or an explicit unloaded-reserve assumption.
        earth_resistivity_k_m_w: Thermal resistivity of surrounding medium in K m/W.
        load_factor: Multiplier of mutual heat in the supplied formulation, not a current multiplier. Use 1 for full load factor.

    Returns:
        Per-duct watts per metre and mutual temperature rise in K, including reserved positions for diagnostics. Geometry, source currents and reservation assumptions remain caller responsibilities.
    """
    if len({d.id for d in ducts}) != len(ducts) or len({(d.x_m,d.depth_m) for d in ducts}) != len(ducts):
        return ToolResult(False,'Duplicate duct ID or centre')
    if any(d.operating_current_a and not d.resistance_ohm_per_kft_at_tc for d in ducts):
        return ToolResult(False,'Loaded duct requires positive resistance')
    watts=[d.ccc*d.operating_current_a**2*d.resistance_ohm_per_kft_at_tc/304.8 for d in ducts]
    rows=[]
    for i,d in enumerate(ducts):
        rise=math.fsum(load_factor*watts[j]*earth_resistivity_k_m_w/(2*math.pi)*math.log(math.hypot(d.x_m-e.x_m,d.depth_m+e.depth_m)/math.hypot(d.x_m-e.x_m,d.depth_m-e.depth_m)) for j,e in enumerate(ducts) if j!=i)
        rows.append(dict(id=d.id,reserved=d.reserved,watts_per_m=watts[i],mutual_rise_k=rise))
    return dict(ducts=rows,maximum_mutual_rise_k=max(r['mutual_rise_k'] for r in rows))

class ThermalGeometry(Model):
    conductor_diameter_m: Pos
    insulated_diameter_m: Pos
    duct_inside_m: Pos
    duct_outside_m: Pos
    bank_centre_depth_m: Pos
    envelope_width_m: Pos
    envelope_height_m: Pos
    insulation_resistivity: Pos
    duct_resistivity: Pos
    earth_resistivity: Pos
    encasement_resistivity: Pos
    air_resistance_k_m_w: Nonneg

class CableHeatCase(Model):
    id: Name
    installation: Literal['raceway','duct','tray']
    ambient_c: Temp
    conductor_temp_c: Temp
    terminal_ampacity_a: Pos = Field(description='Uncorrected applicable catalog ampacity at governing termination temperature')
    ccc: Annotated[int,Field(ge=1,le=200)]
    resistance_75_ohm_per_kft: Pos
    resistance_temp_coefficient: Annotated[float,Field(ge=0,le=.02,allow_inf_nan=False)]
    raceway_reference_ampacity_a: Pos | None = None
    reference_ambient_c: Temp = 30
    reference_ccc: Annotated[int,Field(ge=1,le=200)] = 3
    geometry: ThermalGeometry | None = None
    mutual_rise_k: Nonneg = 0
    tray_diameter_m: Pos | None = None
    tray_total_ccc: Annotated[int,Field(ge=1,le=200)] | None = None
    film_coefficient_w_m2_k: Pos | None = None
    solar_w_m2: Nonneg = 0
    solar_absorptivity: Annotated[float,Field(ge=0,le=1,allow_inf_nan=False)] = 0
    tray_group_coefficient: Nonneg = 0


class CableHeatResult(TypedDict):
    id: str
    installation: Literal["raceway", "duct", "tray"]
    resistance_ohm_per_kft_at_tc: float
    external_rise_k: float
    thermal_headroom_k: float
    uncapped_ampacity_a: float
    corrected_ampacity_a: float
    termination_limited: bool
    ri: NotRequired[float]
    rd: NotRequired[float]
    re: NotRequired[float]
    rb: NotRequired[float]
    thermal_resistance_k_m_w: NotRequired[float]
    tray_group_factor: NotRequired[float]


def _heat(c: CableHeatCase) -> CableHeatResult:
    tc=c.conductor_temp_c; ta=c.ambient_c
    r=c.resistance_75_ohm_per_kft*(1+c.resistance_temp_coefficient*(tc-20))/(1+c.resistance_temp_coefficient*55)
    if r<=0: raise ValueError('Nonpositive temperature-adjusted resistance')
    extra: dict[str, float] = {}; rise=0.
    if c.installation=='raceway':
        if c.raceway_reference_ampacity_a is None or tc<=c.reference_ambient_c: raise ValueError('Raceway reference ampacity and valid reference ambient required')
        raw=c.raceway_reference_ampacity_a*math.sqrt(max(0,tc-ta)/(tc-c.reference_ambient_c))*math.sqrt(min(1,c.reference_ccc/c.ccc))
    elif c.installation=='duct':
        g=c.geometry
        if not g or not (g.conductor_diameter_m<g.insulated_diameter_m<g.duct_inside_m<g.duct_outside_m): raise ValueError('Invalid duct/conductor geometry')
        db=math.sqrt(4*g.envelope_width_m*g.envelope_height_m/math.pi); depth=4*g.bank_centre_depth_m
        if depth<=max(db,g.duct_outside_m): raise ValueError('Invalid buried envelope geometry')
        ri=g.insulation_resistivity/(2*math.pi)*math.log(g.insulated_diameter_m/g.conductor_diameter_m)
        rd=g.duct_resistivity/(2*math.pi)*math.log(g.duct_outside_m/g.duct_inside_m)+g.air_resistance_k_m_w
        re=g.earth_resistivity/(2*math.pi)*math.log(depth/g.duct_outside_m)
        rb=(g.encasement_resistivity-g.earth_resistivity)/(2*math.pi)*math.log(depth/db)
        total=ri+rd+re+rb
        if total<=0: raise ValueError('Nonpositive thermal resistance')
        rise=c.mutual_rise_k
        raw=math.sqrt(max(0,tc-ta-rise)/(c.ccc*r/304.8*total))
        extra=dict(ri=ri,rd=rd,re=re,rb=rb,thermal_resistance_k_m_w=total)
    else:
        if not c.tray_diameter_m or not c.film_coefficient_w_m2_k or c.tray_total_ccc is None or c.tray_total_ccc<c.ccc: raise ValueError('Tray diameter, film coefficient and total CCC required')
        rth=1/(math.pi*c.tray_diameter_m*c.film_coefficient_w_m2_k)
        rise=c.solar_absorptivity*c.solar_w_m2*c.tray_diameter_m*rth
        kt=1+c.tray_group_coefficient*(c.tray_total_ccc-c.reference_ccc)
        if kt<=0: raise ValueError('Nonpositive tray grouping factor')
        raw=math.sqrt(max(0,tc-ta-rise)/(r/304.8*rth*kt))
        extra=dict(thermal_resistance_k_m_w=rth,tray_group_factor=kt)
    result: CableHeatResult = {
        "id": c.id, "installation": c.installation, "resistance_ohm_per_kft_at_tc": r,
        "external_rise_k": rise, "thermal_headroom_k": tc-ta-rise,
        "uncapped_ampacity_a": raw, "corrected_ampacity_a": min(raw,c.terminal_ampacity_a),
        "termination_limited": c.terminal_ampacity_a<raw,
    }
    # Explicit keys preserve the per-installation optional output fields.
    if c.installation == "duct":
        result["ri"], result["rd"], result["re"], result["rb"] = extra["ri"], extra["rd"], extra["re"], extra["rb"]
        result["thermal_resistance_k_m_w"] = extra["thermal_resistance_k_m_w"]
    elif c.installation == "tray":
        result["thermal_resistance_k_m_w"] = extra["thermal_resistance_k_m_w"]
        result["tray_group_factor"] = extra["tray_group_factor"]
    return result

@tool
def calculate_cable_heat_balance(cases: Annotated[list[CableHeatCase],Field(min_length=1,max_length=40)]) -> dict | ToolResult:
    """Calculate per-conductor ampacity under explicit raceway, buried duct or solar-exposed tray heat models; cap by supplied termination rating. Duct mutual rise and tray total current-carrying conductor count must describe the complete proposed installation, not the individual circuit alone. No regulatory tables or automatic material eligibility.

    Args:
        cases: Up to 40 cases with AC resistance at 75 C, temperature coefficient, actual ambient, conductor temperature, CCC and uncorrected termination ampacity. Raceway uses supplied reference ampacity and ambient/CCC; duct uses metre geometry, thermal resistivities and mutual temperature rise from actual load; tray uses insulated diameter, film coefficient, shared total CCC, solar irradiance and absorptivity, and grouping coefficient. All constants supplied from design basis.

    Returns:
        Uncapped and termination-capped ampacity, adjusted resistance, external temperature rise and thermal components. Nonpositive thermal headroom yields zero ampacity, not a feasible design. Caller checks permitted model and all other constraints.
    """
    try:
        if len({c.id for c in cases})!=len(cases): raise ValueError('Duplicate case IDs')
        return dict(cases=[_heat(c) for c in cases])
    except (ValueError,OverflowError,ZeroDivisionError) as e: return ToolResult(False,str(e))
