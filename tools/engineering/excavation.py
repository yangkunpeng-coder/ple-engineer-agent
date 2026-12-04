"""Bounded excavation verification arithmetic in US customary units.

These checks are not a coupled groundwater/soil-structure model or a design release.
All strength parameters and acceptance criteria are supplied by the caller.
"""
import itertools
from math import cos, sin, radians, pi, sqrt, fsum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool

Elev = Annotated[float, Field(ge=-100000, le=100000, allow_inf_nan=False)]
Pos = Annotated[float, Field(gt=0, le=1e8, allow_inf_nan=False)]
Nonneg = Annotated[float, Field(ge=0, le=1e8, allow_inf_nan=False)]
Factor = Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)]
Label = Annotated[str, Field(min_length=1, max_length=64)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlugStage(Model):
    id: Label
    base_elevation_ft: Elev
    confined_head_ft: Elev
    head_confirmed: bool | None = None


@tool
def check_confined_base_heave(aquifer_top_ft: Elev, clay_top_ft: Elev,
                              saturated_weight_pcf: Pos,
                              stages: Annotated[list[PlugStage], Field(min_length=1, max_length=30)],
                              resistance_factor: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)],
                              minimum_fs: Factor, water_weight_pcf: Pos = 62.4,
                              action_head_ft: Elev | None = None) -> dict:
    """Check the weight-only stability of a residual saturated confining plug against confined aquifer uplift at its underside. Use absolute elevations in a common datum, not shallow water-table depth. No credit for side shear or structural ballast; no pump sizing, hydraulic gradient or excavation approval.

    Args:
        aquifer_top_ft: Elevation of underside of clay plug.
        clay_top_ft: Elevation of top of confining clay; each stage base must lie in the clay or above it.
        saturated_weight_pcf: Total saturated plug unit weight, not buoyant unit weight.
        stages: Excavation stages with confined piezometric heads, explicitly indicate whether observed and confirmed.
        resistance_factor: Applied factor on total plug weight, supplied by design basis.
        minimum_fs: Required ratio of factored plug weight to uplift pressure.
        water_weight_pcf: Unit weight of water.
        action_head_ft: Optional absolute monitoring stop/action head for comparison at each stage.

    Returns:
        Per-stage residual thickness, uplift and resistance in psf, numeric safety factor, maximum permissible head, required drawdown, action-head margin and evidence state. Zero uplift has no finite FS; penetrated clay is not treated as passing.
    """
    if clay_top_ft <= aquifer_top_ft or saturated_weight_pcf <= water_weight_pcf:
        raise ValueError("Invalid clay geometry or saturated weight")
    if len({s.id for s in stages}) != len(stages):
        raise ValueError("Duplicate stage IDs")
    rows = []
    for s in stages:
        thickness = max(0.0, min(clay_top_ft, s.base_elevation_ft) - aquifer_top_ft)
        w = thickness * saturated_weight_pcf
        resistance = resistance_factor * w
        uplift = water_weight_pcf * max(0., s.confined_head_ft - aquifer_top_ft)
        max_head = aquifer_top_ft + resistance / (minimum_fs * water_weight_pcf)
        passed = thickness > 0 and s.confined_head_ft <= max_head
        action_u = None if action_head_ft is None else water_weight_pcf * max(0., action_head_ft-aquifer_top_ft)
        rows.append(dict(id=s.id, residual_plug_ft=thickness, plug_weight_psf=w,
                         resistance_psf=resistance, uplift_psf=uplift,
                         fs=resistance/uplift if uplift else None,
                         numeric_pass=passed, head_confirmed=s.head_confirmed,
                         conditional_pass=passed and s.head_confirmed is True,
                         maximum_head_ft=max_head,
                         required_additional_drawdown_ft=max(0., s.confined_head_ft-max_head),
                         action_head_margin_ft=None if action_head_ft is None else max_head-action_head_ft,
                         fs_at_action_head=None if not action_u else resistance/action_u,
                         action_head_within_limit=None if action_head_ft is None else thickness>0 and action_head_ft<=max_head))
    return {"stages":rows, "all_numeric_pass":all(r["numeric_pass"] for r in rows),
            "all_stage_heads_confirmed":all(r["head_confirmed"] is True for r in rows),
            "basis":"weight-only; excludes extra overburden above clay, perimeter shear and ballast"}


class PressureLayer(Model):
    id: Label
    bottom_elevation_ft: Elev
    total_weight_pcf: Pos
    earth_coefficient: Factor
    cohesion_psf: Nonneg = 0


def _linear_resultant(z0: float, z1: float, p0: float, p1: float, reference_depth: float) -> tuple[float, float]:
    """Exact integration of piecewise-linear pressure; z positive downward."""
    d=z1-z0
    force=d*(p0+p1)/2
    moment=force*(z0-reference_depth)+d*d*(p0+2*p1)/6
    return force,moment


@tool
def integrate_layered_wall_pressure(grade_ft: Elev, base_ft: Elev, anchor_ft: Elev,
                                    layers: Annotated[list[PressureLayer], Field(min_length=1,max_length=20)],
                                    surcharge_psf: Nonneg, retained_water_ft: Elev,
                                    excavation_water_ft: Elev | None = None,
                                    water_weight_pcf: Pos = 62.4) -> dict:
    """Integrate layered drained earth pressure plus differential hydrostatic pressure on a vertical exposed wall. Effective vertical stress derives from total soil weight minus retained pore pressure; use caller's K and optional cohesion term -2c sqrt(K), with tension cut off at zero. Exact piecewise-linear force and signed moment about an anchor. This is a hydrostatic scenario, not a seepage solution; coefficients and head profile must be justified.

    Args:
        grade_ft: Retained ground surface elevation.
        base_ft: Bottom elevation of exposed wall; must be below grade.
        anchor_ft: Moment reference elevation (can be within exposed height).
        layers: Contiguous layers starting at grade, descending bottom elevations covering base; coefficients may differ by layer.
        surcharge_psf: Uniform retained surface surcharge.
        retained_water_ft: Retained-side hydrostatic free surface, no higher than grade.
        excavation_water_ft: Excavation-side free water surface, no higher than grade; omit for zero opposing hydrostatic pressure over exposed height.
        water_weight_pcf: Water unit weight.

    Returns:
        Segment pressures at both ends (soil and signed water), component forces in lb/ft, signed moments in ft-lb/ft, resultant elevation and total/effective vertical stress at base. Soil pressure jumps at layer boundaries are preserved.
    """
    if not base_ft < grade_ft or retained_water_ft > grade_ft or (excavation_water_ft is not None and excavation_water_ft > grade_ft):
        raise ValueError("Invalid wall/water elevations")
    bottoms=[l.bottom_elevation_ft for l in layers]
    if any(b>=a for a,b in zip([grade_ft, *bottoms[:-1]],bottoms, strict=True)) or bottoms[-1]>base_ft:
        raise ValueError("Layers must descend and cover wall base")
    if len(set(l.id for l in layers))!=len(layers):
        raise ValueError("Duplicate layer IDs")
    ref=grade_ft-anchor_ft
    h=grade_ft-base_ft
    rw=grade_ft-retained_water_ft
    ew=None if excavation_water_ft is None else grade_ft-excavation_water_ft
    total=surcharge_psf
    rows=[]; start=0.
    def water(z: float, level: float | None) -> float:
        return 0. if level is None else water_weight_pcf*max(0.,z-level)
    for l in layers:
        end=min(h,grade_ft-l.bottom_elevation_ft)
        if end<=start: break
        if end>max(start,rw) and l.total_weight_pcf<=water_weight_pcf:
            raise ValueError("Nonpositive submerged unit weight")
        def effective(z: float, overburden: float = total, layer: PressureLayer = l, top: float = start) -> float:
            return overburden+layer.total_weight_pcf*(z-top)-water(z,rw)
        def raw(z: float, layer: PressureLayer = l) -> float:
            return layer.earth_coefficient*effective(z)-2*layer.cohesion_psf*sqrt(layer.earth_coefficient)
        points=sorted({start,end,*[v for v in (rw,ew) if v is not None and start<v<end]})
        roots=[]
        for a,b in itertools.pairwise(points):
            pa,pb=raw(a),raw(b)
            if pa*pb<0:
                roots.append(a+(b-a)*(-pa)/(pb-pa))
        points=sorted(set(points+roots))
        for a,b in itertools.pairwise(points):
            p0,p1=max(0.,raw(a)),max(0.,raw(b))
            u0,u1=water(a,rw)-water(a,ew),water(b,rw)-water(b,ew)
            pf,pm=_linear_resultant(a,b,p0,p1,ref)
            wf,wm=_linear_resultant(a,b,u0,u1,ref)
            rows.append(dict(layer=l.id,top_ft=grade_ft-a,bottom_ft=grade_ft-b,
                             soil_top_psf=p0,soil_bottom_psf=p1,water_top_psf=u0,water_bottom_psf=u1,
                             soil_force_plf=pf,water_force_plf=wf,soil_moment_ftlb_per_ft=pm,water_moment_ftlb_per_ft=wm))
        total+=l.total_weight_pcf*(end-start)
        start=end
        if start>=h: break
    sf=fsum(r["soil_force_plf"] for r in rows); wf=fsum(r["water_force_plf"] for r in rows)
    sm=fsum(r["soil_moment_ftlb_per_ft"] for r in rows); wm=fsum(r["water_moment_ftlb_per_ft"] for r in rows)
    return dict(segments=rows,soil_force_plf=sf,water_force_plf=wf,total_force_plf=sf+wf,
                soil_moment_ftlb_per_ft=sm,water_moment_ftlb_per_ft=wm,total_moment_ftlb_per_ft=sm+wm,
                resultant_elevation_ft=anchor_ft-(sm+wm)/(sf+wf) if abs(sf+wf)>1e-9 else None,
                base_total_vertical_psf=total,base_effective_vertical_psf=total-water(h,rw),
                base_net_lateral_psf=rows[-1]["soil_bottom_psf"]+rows[-1]["water_bottom_psf"])


class ToeLayer(Model):
    id: Label
    bottom_ft: Elev
    net_passive_psf: Nonneg | None = None
    undrained_su_psf: Pos | None = None


@tool
def check_anchored_wall_toe(base_ft: Elev, toe_ft: Elev, anchor_ft: Elev,
                             driving_force_plf: Pos, driving_moment_ftlb_per_ft: Pos,
                             base_total_overburden_psf: Nonneg,
                             layers: Annotated[list[ToeLayer], Field(min_length=1,max_length=30)],
                             minimum_rotation_fs: Factor, passive_force_factor: Factor,
                             anchor_spacing_ft: Pos,
                             anchor_angle_deg: Annotated[float, Field(ge=0,le=85,allow_inf_nan=False)]) -> dict:
    """Screen embedded wall rotation and anchor demand by integrating layer-specific uniform net passive resistance below excavation base. For an explicitly undrained clay layer use 4su - base total overburden (no negative passive credit; reject if negative, requiring separate driving-load analysis). Other strata require independent net pressure or remain uncredited. No proof of mobilization, seepage stability, full wall equilibrium or structural adequacy.

    Args:
        base_ft: Excavation subgrade elevation.
        toe_ft: Sheet tip elevation below base.
        anchor_ft: Anchor elevation above base.
        driving_force_plf: Net driving force above base, lb/ft.
        driving_moment_ftlb_per_ft: Signed net driving moment about anchor, positive for overturning.
        base_total_overburden_psf: Retained total vertical stress including surcharge at base; used only for supplied undrained clay model.
        layers: Ordered contiguous embedment layers starting at base and covering toe; provide either verified uniform net passive pressure or undrained su for each known layer, neither for unknown.
        minimum_rotation_fs: Required rotation safety factor.
        passive_force_factor: Divisor on credited passive force for conditional anchor demand, at least 1.
        anchor_spacing_ft: Anchor spacing along wall.
        anchor_angle_deg: Downward angle from horizontal.

    Returns:
        Per-layer force and moment, uncredited length, rotation FS, conditional anchor demand and moment-equilibrium diagnostic at the factored passive distribution. Unknown or uncredited resistance never proves the entire model valid.
    """
    if not toe_ft<base_ft<anchor_ft or minimum_rotation_fs<1 or passive_force_factor<1:
        raise ValueError("Invalid wall elevations or safety factors")
    ends=[l.bottom_ft for l in layers]
    if len({l.id for l in layers})!=len(layers):
        raise ValueError("Duplicate embedment layer IDs")
    if any(b>=a for a,b in zip([base_ft, *ends[:-1]],ends, strict=True)) or ends[-1]>toe_ft:
        raise ValueError("Embedment layers must descend and cover toe")
    top=base_ft; rows=[]; unknown=0.
    for l in layers:
        bottom=max(toe_ft,l.bottom_ft)
        if bottom>=top: break
        if l.net_passive_psf is not None and l.undrained_su_psf is not None:
            raise ValueError("Provide either net pressure or undrained strength, not both")
        p=l.net_passive_psf
        if l.undrained_su_psf is not None:
            p=4*l.undrained_su_psf-base_total_overburden_psf
            if p<0: raise ValueError("Negative net clay pressure requires driving-side analysis")
        if p is None: unknown+=top-bottom
        force=(p or 0.)*(top-bottom); arm=anchor_ft-(top+bottom)/2
        rows.append(dict(layer=l.id,top_ft=top,bottom_ft=bottom,net_passive_psf=p,force_plf=force,
                         moment_ftlb_per_ft=force*arm))
        top=bottom
        if top<=toe_ft:break
    force=fsum(r["force_plf"] for r in rows); moment=fsum(r["moment_ftlb_per_ft"] for r in rows)
    allow=force/passive_force_factor
    horizontal=driving_force_plf-allow
    fs=moment/driving_moment_ftlb_per_ft
    return dict(layers=rows,uncredited_embedment_ft=unknown,passive_force_plf=force,
                passive_moment_ftlb_per_ft=moment,rotation_fs=fs,rotation_numeric_pass=fs>=minimum_rotation_fs,
                all_embedment_parameters_supplied=unknown==0,
                factored_passive_force_plf=allow,anchor_horizontal_plf=horizontal,
                anchor_axial_kip=horizontal*anchor_spacing_ft/cos(radians(anchor_angle_deg))/1000 if horizontal>=0 else None,
                factored_moment_residual_ftlb_per_ft=driving_moment_ftlb_per_ft-moment/passive_force_factor,
                basis="conditional force balance; moment residual is not a full equilibrium/mobilization solution")


class BondLayer(Model):
    id: Label
    bottom_ft: Elev
    ultimate_bond_stress_psi: Nonneg | None = None


@tool
def check_tieback_bond_geometry(anchor_elevation_ft: Elev,
                                 inclination_deg: Annotated[float,Field(ge=0,le=85,allow_inf_nan=False)],
                                 free_length_ft: Pos,bond_length_ft: Pos, bore_diameter_in: Pos,
                                 working_load_kip: Pos, minimum_bond_fs: Factor,
                                 layers: Annotated[list[BondLayer],Field(min_length=1,max_length=30)],
                                 tendon_design_kip: Pos | None = None,
                                 proof_factor: Factor | None = None,
                                 lockoff_factor: Factor | None = None) -> dict:
    """Map a straight inclined ground anchor bond zone through actual horizontal strata and compute layer-specific ultimate grout-to-ground bond capacity. Layer coverage or bond stress unknown is never silently substituted from another stratum. Does not verify anchor failure wedge, group effects, installation, testing or permanent-work conflicts.

    Args:
        anchor_elevation_ft: Anchor head elevation; first layer starts at this elevation.
        inclination_deg: Downward angle from horizontal, degrees.
        free_length_ft: Unbonded axial length.
        bond_length_ft: Grouted axial length.
        bore_diameter_in: Nominal bond diameter in inches.
        working_load_kip: Axial design working load per anchor.
        minimum_bond_fs: Required ultimate bond capacity / working load.
        layers: Contiguous soil strata from anchor elevation down, with ultimate bond stresses only where justified; must cover anchor tip.
        tendon_design_kip: Optional independently established tendon design capacity.
        proof_factor: Optional proof test multiplier on working load (demand only, not test evidence).
        lockoff_factor: Optional lock-off multiplier on working load.

    Returns:
        Bond start/end elevations, horizontal reach, actual length in each layer, credited capacity, missing length and conditional bond FS. Full bond check is unknown when any bond stress is missing; proof and lock-off demands do not establish actual test performance.
    """
    if minimum_bond_fs<1:
        raise ValueError("Minimum bond FS must be at least one")
    angle=radians(inclination_deg)
    s=sin(angle); total=free_length_ft+bond_length_ft
    start_e=anchor_elevation_ft-free_length_ft*s; end_e=anchor_elevation_ft-total*s
    ends=[l.bottom_ft for l in layers]
    if len({l.id for l in layers})!=len(layers):
        raise ValueError("Duplicate bond layer IDs")
    if any(b>=a for a,b in zip([anchor_elevation_ft, *ends[:-1]],ends, strict=True)) or ends[-1]>end_e+1e-9:
        raise ValueError("Bond layers must descend and cover anchor tip")
    top=anchor_elevation_ft; rows=[]; unknown=0.
    for l in layers:
        if s==0:
            length=bond_length_ft if top==anchor_elevation_ft else 0.
        else:
            length=max(0.,min(total,(anchor_elevation_ft-l.bottom_ft)/s)-max(free_length_ft,(anchor_elevation_ft-top)/s))
        top=l.bottom_ft
        if length<=1e-9:continue
        p=l.ultimate_bond_stress_psi
        if p is None:unknown+=length
        capacity=pi*bore_diameter_in*length*12*(p or 0.)/1000
        rows.append(dict(layer=l.id,bond_length_ft=length,bond_stress_psi=p,credited_ultimate_kip=capacity))
    if abs(fsum(r["bond_length_ft"] for r in rows)-bond_length_ft)>1e-6:
        raise ValueError("Bond length not covered")
    cap=fsum(r["credited_ultimate_kip"] for r in rows)
    proof=None if proof_factor is None else proof_factor*working_load_kip
    return dict(bond_start_ft=start_e,bond_end_ft=end_e,horizontal_reach_ft=total*cos(angle),layers=rows,
                unknown_bond_length_ft=unknown,credited_ultimate_kip=cap,credited_bond_fs=cap/working_load_kip,
                required_ultimate_kip=minimum_bond_fs*working_load_kip,
                bond_numeric_pass=None if unknown>1e-6 else cap>=minimum_bond_fs*working_load_kip,
                tendon_numeric_pass=None if tendon_design_kip is None else working_load_kip<=tendon_design_kip,
                proof_load_kip=proof,proof_within_tendon_capacity=None if proof is None or tendon_design_kip is None else proof<=tendon_design_kip,
                lockoff_load_kip=None if lockoff_factor is None else lockoff_factor*working_load_kip)
