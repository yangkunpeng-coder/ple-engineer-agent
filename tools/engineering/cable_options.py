"""Finite cable option screening and quantity/cost ledger calculations."""
import math
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult
from .cable_thermal import Pos, Nonneg, Name

class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')

class Price(Model):
    material: Nonneg
    labor: Nonneg

class Wire(Model):
    size: Name
    cmil: Pos
    od_in: Pos
    per_ft: Price

class Candidate(Model):
    id: Name
    wire: Wire
    material: Literal['CU','AL']
    sets: Annotated[int,Field(ge=1,le=32)]
    corrected_ampacity_a: Nonneg = Field(description='Per set after actual heat balance and termination cap, not total')
    resistance_ohm_per_kft: Nonneg
    reactance_ohm_per_kft: Nonneg
    reference_raceway_in: Nonneg = 0
    termination_per_set_end: Price
    ampacity_baseline_cmil: Pos = Field(description='Smallest admissible ampacity-only phase size for this comparison, established separately')

class Raceway(Model):
    trade_in: Pos
    inside_diameter_in: Pos
    area_in2: Pos
    per_ft: Price

class Circuit(Model):
    id: Name
    installation: Literal['raceway','duct','tray']
    length_ft: Nonneg
    voltage_v: Pos
    phases: Literal[1,3]
    power_factor: Annotated[float,Field(gt=0,le=1,allow_inf_nan=False)]
    design_current_a: Pos
    vd_current_a: Nonneg
    max_vd_pct: Nonneg
    full_size_wires_per_set: Annotated[int,Field(ge=1,le=20)]
    egc_baseline_cmil: Pos
    max_sets: Annotated[int,Field(ge=1,le=32)]
    min_phase_cmil: Pos
    max_phase_cmil: Pos
    min_parallel_cmil: Pos
    allowed_materials: Annotated[list[Literal['CU','AL']],Field(min_length=1,max_length=2)]
    max_fill_pct: Annotated[float,Field(gt=0,le=100)] = 40
    jam_ratio_exclusion: tuple[Pos,Pos] | None = None


def _money(price,quantity):
    return [Decimal(str(price.material))*Decimal(str(quantity)),Decimal(str(price.labor))*Decimal(str(quantity))]

@tool
def screen_cable_candidates(circuit: Circuit,
                            candidates: Annotated[list[Candidate],Field(min_length=1,max_length=250)],
                            grounding_catalog: Annotated[list[Wire],Field(min_length=1,max_length=40)],
                            raceways: Annotated[list[Raceway],Field(max_length=40)],
                            offset: Annotated[int,Field(ge=0,le=250)] = 0,
                            limit: Annotated[int,Field(ge=1,le=20)] = 10) -> dict | ToolResult:
    """Screen explicit conductor/parallel-set candidates using supplied corrected ampacity, voltage-drop load, impedance, material/termination limits, proportional copper EGC upsizing, fill/jam ratio and installed prices. Raceway selects the smallest permitted size at or above reference, duct uses exactly one supplied existing duct size, tray reports total outside diameters. Does not calculate thermal coupling or upstream voltage budget; caller must verify each complete assignment. No built-in code table.

    Args:
        circuit: Circuit design current and separate VD current, voltage and phase count, length including allowances, full-size wire count (including neutral if installed), allowed sizes/materials/sets, base copper EGC circular mils from applicable code, fill and optional jam exclusion interval. Set max_sets to physical terminal limit or smaller.
        candidates: Each candidate has actual per-set corrected ampacity, number of sets, phase-wire geometry and per-foot material/labor price, impedance, reference raceway, per-set per-end termination price covering that set, and the independently established ampacity-only baseline phase circular mils. For proportional EGC use the baseline required by the adopted rule, not a guessed value.
        grounding_catalog: Copper grounding conductor size, circular mils, insulated outside diameter and unit material/labor price. Exactly one EGC per set is assumed.
        raceways: Permitted raceway catalog with internal area/diameter and material/labor per-foot price. For duct supply one existing duct geometry with zero price; tray requires an empty list. Raceway uses reference size or larger. Jam check applies when total wire count is three, using phase-wire OD as the supplied model.
        offset: Offset into feasible candidates sorted by undiscounted installed cost.
        limit: Maximum candidate rows returned, capped at 20 to bound context.

    Returns:
        Feasible candidate count, rejection counts, cost-sorted paginated rows with ampacity, VD, EGC, conduit, fill, tray diameter sum, wire length and material/labor cost components before any campus discount. No cumulative VD, coupled thermal or code approval claim.
    """
    if len({x.id for x in candidates})!=len(candidates) or len({x.cmil for x in grounding_catalog})!=len(grounding_catalog) or len({x.trade_in for x in raceways})!=len(raceways):
        return ToolResult(False,'Duplicate candidate, grounding size or raceway size')
    if circuit.min_phase_cmil>circuit.max_phase_cmil or (circuit.jam_ratio_exclusion and circuit.jam_ratio_exclusion[0]>circuit.jam_ratio_exclusion[1]):
        return ToolResult(False,'Invalid size or jam interval')
    if (circuit.installation=='duct' and (len(raceways)!=1 or any(r.per_ft.material or r.per_ft.labor for r in raceways))) or (circuit.installation=='tray' and raceways) or (circuit.installation=='raceway' and not raceways):
        return ToolResult(False,'Supply applicable raceway/duct geometry only')
    rejected={}; rows=[]
    def reject(reason): rejected[reason]=rejected.get(reason,0)+1
    n=circuit.full_size_wires_per_set
    for c in candidates:
        if c.material not in circuit.allowed_materials or c.sets>circuit.max_sets or not circuit.min_phase_cmil<=c.wire.cmil<=circuit.max_phase_cmil or (c.sets>1 and c.wire.cmil<circuit.min_parallel_cmil):
            reject('eligibility');continue
        if c.corrected_ampacity_a*c.sets<circuit.design_current_a:
            reject('ampacity');continue
        if c.ampacity_baseline_cmil>c.wire.cmil:
            reject('inconsistent_baseline');continue
        drop=(math.sqrt(3) if circuit.phases==3 else 2)*circuit.vd_current_a*circuit.length_ft/1000*(c.resistance_ohm_per_kft*circuit.power_factor+c.reactance_ohm_per_kft*math.sqrt(1-circuit.power_factor**2))/c.sets
        pct=100*drop/circuit.voltage_v
        if pct>circuit.max_vd_pct: reject('voltage_drop');continue
        required=Decimal(str(circuit.egc_baseline_cmil))*Decimal(str(c.wire.cmil))/Decimal(str(c.ampacity_baseline_cmil))
        egc=next((g for g in sorted(grounding_catalog,key=lambda g:g.cmil) if Decimal(str(g.cmil))>=required),None)
        if egc is None: reject('egc_catalog');continue
        fill=None; jam=None; rw=None
        if circuit.installation!='tray':
            area=math.pi/4*(n*c.wire.od_in**2+egc.od_in**2)
            for r in sorted(raceways,key=lambda r:r.trade_in):
                if circuit.installation=='raceway' and r.trade_in<c.reference_raceway_in:continue
                f=100*area/r.area_in2; j=r.inside_diameter_in/c.wire.od_in
                if f>circuit.max_fill_pct:continue
                if n+1==3 and circuit.jam_ratio_exclusion and circuit.jam_ratio_exclusion[0]<=j<=circuit.jam_ratio_exclusion[1]:continue
                rw=r;fill=f;jam=j if n+1==3 else None;break
            if rw is None:reject('raceway_fill_or_jam');continue
        q=Decimal(str(circuit.length_ft))*c.sets
        phase=_money(c.wire.per_ft,q*n);ground=_money(egc.per_ft,q)
        term=_money(c.termination_per_set_end,c.sets*2)
        race=_money(rw.per_ft,q) if rw else [Decimal(0)]*2
        conductor=[a+b for a,b in zip(phase,ground, strict=True)]
        mat,lab=[a+b+d for a,b,d in zip(conductor,term,race, strict=True)]
        rows.append(dict(id=c.id,size=c.wire.size,material=c.material,sets=c.sets,egc_size=egc.size,
                         corrected_ampacity_a=c.corrected_ampacity_a,drop_v=drop,vd_pct=pct,raceway_trade_in=rw.trade_in if rw else None,fill_pct=fill,jam_ratio=jam,
                         tray_sum_od_in=c.sets*(n*c.wire.od_in+egc.od_in) if circuit.installation=='tray' else 0,
                         wire_length_ft=float(q*(n+1)),conductor_material_usd=float(conductor[0]),conductor_labor_usd=float(conductor[1]),
                         termination_material_usd=float(term[0]),termination_labor_usd=float(term[1]),raceway_material_usd=float(race[0]),raceway_labor_usd=float(race[1]),
                         material_usd=float(mat),labor_usd=float(lab),total_usd=float(mat+lab)))
    rows.sort(key=lambda r:(r['total_usd'],r['id']))
    return dict(circuit=circuit.id,feasible_count=len(rows),rejections=rejected,offset=offset,candidates=rows[offset:offset+limit],next_offset=offset+limit if offset+limit<len(rows) else None)
