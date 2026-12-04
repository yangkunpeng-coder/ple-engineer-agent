"""Bounded US-customary footing review calculations. Not a complete design code."""
from math import atan, ceil, cos, exp, fsum, pi, radians, sin, tan, sqrt
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool

Pos = Annotated[float, Field(gt=0, le=1e9, allow_inf_nan=False)]
Nonneg = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Feet = Annotated[float, Field(gt=0, le=250, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=64)]


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid')


class SoilLayer(Model):
    bottom_depth_ft: Feet = Field(description='Bottom depth from grade; layers contiguous starting at grade')
    unit_weight_pcf: Pos = Field(description='Total unit weight, pcf')
    modulus_ksf: Pos = Field(description='Elastic modulus, ksf')
    label: Name


def _validate_layers(layers: list[SoilLayer], depth: float) -> None:
    ends = [l.bottom_depth_ft for l in layers]
    if any(b <= a for a, b in zip([0, *ends[:-1]], ends, strict=True)) or ends[-1] < depth:
        raise ValueError('Soil layers must be ordered and cover the requested depth')


def _stress(layers: list[SoilLayer], depth: float, water: float, water_weight: float) -> float:
    start = 0.0
    total = 0.0
    for l in layers:
        end = min(depth, l.bottom_depth_ft)
        if end > start:
            submerged = max(0.0, end-max(start, water))
            if submerged and l.unit_weight_pcf <= water_weight:
                raise ValueError('Nonpositive submerged unit weight')
            total += (end-start)*l.unit_weight_pcf-submerged*water_weight
        start = l.bottom_depth_ft
        if start >= depth:
            break
    return total/1000


class BearingFactors(Model):
    method: Name = Field(description='Named independent method, such as Terzaghi, Meyerhof or Hansen')
    nc: Nonneg
    nq: Pos
    ngamma: Nonneg
    psi_c: Nonneg = Field(default=1, description='Product of applicable cohesion correction factors')
    psi_q: Nonneg = Field(default=1, description='Product of applicable surcharge correction factors')
    psi_gamma: Nonneg = Field(default=1, description='Product of applicable unit-weight correction factors')


class DrainedBearingBasis(Model):
    friction_angle_deg: Annotated[float,Field(gt=10,le=45,allow_inf_nan=False)]
    terzaghi_ngamma: Nonneg = Field(description='Terzaghi N_gamma from governing table or justified interpolation')


def _three_methods(width: float, length: float, depth: float, basis: DrainedBearingBasis) -> list[BearingFactors]:
    # UFC 3-220-20 tables 5-5, 5-6, 5-8; level ground and centered vertical loading.
    ph=radians(basis.friction_angle_deg); t=tan(ph); ratio=width/length
    kp=tan(pi/4+ph/2)**2; nq=kp*exp(pi*t); nc=(nq-1)/t
    ter_q=exp((1.5*pi-ph)*t)/(2*cos(pi/4+ph/2)**2)
    ter_c=(ter_q-1)/t
    d=depth/width; k=d if d<1 else atan(d)
    return [
        BearingFactors(method='Terzaghi',nc=ter_c,nq=ter_q,ngamma=basis.terzaghi_ngamma,
                       psi_c=1+.3*ratio,psi_gamma=1-.2*ratio),
        BearingFactors(method='Meyerhof',nc=nc,nq=nq,ngamma=(nq-1)*tan(1.4*ph),
                       psi_c=(1+.2*ratio*kp)*(1+.2*d*sqrt(kp)),
                       psi_q=(1+.1*ratio*kp)*(1+.1*d*sqrt(kp)),
                       psi_gamma=(1+.1*ratio*kp)*(1+.1*d*sqrt(kp))),
        BearingFactors(method='Brinch Hansen',nc=nc,nq=nq,ngamma=1.5*(nq-1)*t,
                       psi_c=(1+ratio*(nq/nc)*cos(ph))*(1+k*(1-sin(ph))**2*(nq/nc)),
                       psi_q=(1+ratio*sin(ph))*(1+2*k*t*(1-sin(ph))**2),psi_gamma=1-.4*ratio),
    ]


@tool
def calculate_footing_bearing(width_ft: Feet, length_ft: Feet, bearing_depth_ft: Nonneg,
                              layers: Annotated[list[SoilLayer], Field(min_length=1,max_length=30)],
                              groundwater_depth_ft: Nonneg, cohesion_ksf: Nonneg,
                              safety_factor: Annotated[float,Field(gt=1,le=20,allow_inf_nan=False)],
                              net_service_force_kip: Nonneg,
                              water_weight_pcf: Pos = 62.4,
                              factors: Annotated[list[BearingFactors],Field(min_length=1,max_length=5)] | None = None,
                              drained_basis: DrainedBearingBasis | None = None) -> dict:
    """Evaluate drained general bearing-capacity equations using either supplied factors or three centered vertical-load methods (Terzaghi, Meyerhof, Brinch Hansen). Automatic methods use UFC 3-220-20 Tables 5-5, 5-6 and 5-8 with rectangular Terzaghi shape interpolation; use only for level ground and concentric vertical loading. Integrate effective surcharge to footing base and average effective unit weight over one width beneath it, including groundwater and layer boundaries. Select the least net allowable capacity. For level ground and effective footing dimensions; no automatic local shear or layered failure mechanism check.

    Args:
        width_ft: Effective bearing width, ft, no greater than length.
        length_ft: Effective bearing length, ft.
        bearing_depth_ft: Base depth below grade, ft.
        layers: Contiguous soil profile covering depth plus width; supply measured unit weights and moduli.
        groundwater_depth_ft: Groundwater depth below grade, ft; use a sufficiently deep value for dry conditions.
        cohesion_ksf: Effective cohesion of the bearing stratum, ksf.
        safety_factor: Required safety factor applied to net ultimate capacity, not gross.
        net_service_force_kip: Net vertical service force on the effective area, kip; caller accounts for weight and replaced soil consistently.
        water_weight_pcf: Water unit weight, pcf.
        factors: Optional one to five distinct named sets of Nc, Nq, Ngamma and applicable correction products. Supply either factors or drained_basis, not both.
        drained_basis: Optional automatic three-method calculation for centered vertical loads, actual dimensions, level footing and ground, with supplied friction angle and Terzaghi N_gamma table value.

    Returns:
        Effective surcharge, average effective unit weight, each method's gross and net ultimate and net allowable pressure, controlling allowable, net applied pressure, and numeric pass flag. Does not certify the selected factors or soil failure model.
    """
    if width_ft > length_ft or (factors is None)==(drained_basis is None):
        raise ValueError('Supply one bearing factor basis and valid dimensions')
    if factors is None:
        if drained_basis is None: raise ValueError("Missing drained bearing basis")
        factors=_three_methods(width_ft,length_ft,bearing_depth_ft,drained_basis)
    if len({f.method for f in factors}) != len(factors):
        raise ValueError('Invalid width or duplicate method')
    _validate_layers(layers, bearing_depth_ft+width_ft)
    surcharge = _stress(layers,bearing_depth_ft,groundwater_depth_ft,water_weight_pcf)
    gamma = (_stress(layers,bearing_depth_ft+width_ft,groundwater_depth_ft,water_weight_pcf)-surcharge)/width_ft
    q = net_service_force_kip/(width_ft*length_ft)
    rows=[]
    for f in factors:
        gross = cohesion_ksf*f.nc*f.psi_c + surcharge*f.nq*f.psi_q + .5*gamma*width_ft*f.ngamma*f.psi_gamma
        net=gross-surcharge
        rows.append(dict(method=f.method,factors=f.model_dump(exclude={'method'}),gross_ultimate_ksf=gross,net_ultimate_ksf=net,net_allowable_ksf=net/safety_factor))
    control=min(rows,key=lambda r:r['net_allowable_ksf'])
    return dict(effective_surcharge_ksf=surcharge,mean_effective_unit_weight_pcf=gamma*1000,
                bearing_stratum=next(l.label for l in layers if l.bottom_depth_ft>bearing_depth_ft),
                applied_net_ksf=q,methods=rows,controlling_method=control['method'],
                allowable_net_ksf=control['net_allowable_ksf'],within_capacity=q<=control['net_allowable_ksf'])


class PierZone(Model):
    count: Annotated[int,Field(ge=1,le=10000)]
    diameter_ft: Feet
    depth_ft: Feet
    stress_ratio: Annotated[float,Field(ge=1,le=100,allow_inf_nan=False)]
    stiffness_pci: Pos
    max_top_stress_psf: Pos
    min_clear_spacing_ft: Nonneg
    grid: Literal['square','triangular'] = 'square'


@tool
def calculate_layered_footing_settlement(width_ft: Feet, length_ft: Feet, bearing_depth_ft: Nonneg,
                                         net_pressure_ksf: Nonneg,
                                         layers: Annotated[list[SoilLayer],Field(min_length=1,max_length=30)],
                                         influence_depth_ft: Feet, step_ft: Annotated[float,Field(ge=.01,le=2,allow_inf_nan=False)],
                                         settlement_limit_in: Pos | None = None, pier_zone: PierZone | None = None) -> dict:
    """Calculate layered elastic settlement by 2V:1H stress spreading and midpoint integration. Optional aggregate pier zone replaces upper-zone compression with FHWA GEC13 top-of-pier stress / stiffness and integrates only below it. No presumptive soil modulus or treatment design is inferred.

    Args:
        width_ft: Loaded footing width, ft.
        length_ft: Loaded footing length, ft.
        bearing_depth_ft: Base depth below grade, ft.
        net_pressure_ksf: Average applied net pressure, ksf.
        layers: Soil profile from grade covering base plus full influence depth. Each layer's modulus in ksf.
        influence_depth_ft: Explicit integration depth below base, ft; use governing criterion (e.g. max(4B,40 ft)).
        step_ft: Uniform midpoint integration interval in ft; final interval shortened if necessary. At most 10000 intervals.
        settlement_limit_in: Optional total settlement limit, inches.
        pier_zone: Optional installed pier count, diameter, depth, stress ratio, stiffness and stress limit. Packing check uses ideal infinite grid area fraction, not an actual edge layout.

    Returns:
        Upper and lower zone settlements in inches, total, conditional limit checks, integration count, and for improved soil replacement ratio, top stress and ideal grid density check. Actual pier layout, bearing, bulging and global stability require separate checks.
    """
    if width_ft>length_ft or ceil(influence_depth_ft/step_ft)>10000:
        raise ValueError('Invalid dimensions or integration budget exceeded')
    _validate_layers(layers,bearing_depth_ft+influence_depth_ft)
    area=width_ft*length_ft
    upper=0.0; pier=None; cutoff=0.0
    if pier_zone:
        p=pier_zone
        if p.depth_ft>influence_depth_ft:
            raise ValueError('Pier depth exceeds integration depth')
        pa=pi*p.diameter_ft**2/4
        ra=p.count*pa/area
        cell=(p.diameter_ft+p.min_clear_spacing_ft)**2*(sqrt(3)/2 if p.grid=='triangular' else 1)
        max_ra=pa/cell
        if ra>1:
            raise ValueError('Pier area exceeds footing area')
        qg=1000*net_pressure_ksf*p.stress_ratio/(1+ra*(p.stress_ratio-1))
        upper=qg/144/p.stiffness_pci
        cutoff=p.depth_ft
        pier=dict(replacement_ratio=ra,ideal_max_replacement_ratio=max_ra,within_ideal_grid_density=ra<=max_ra+1e-12,
                  top_stress_psf=qg,within_top_stress_limit=qg<=p.max_top_stress_psf,total_pier_lf=p.count*p.depth_ft)
    contributions=[]; j=0; n=ceil(influence_depth_ft/step_ft)
    for i in range(n):
        a=max(i*step_ft,cutoff); b=min((i+1)*step_ft,influence_depth_ft)
        if b<=a: continue
        z=(a+b)/2
        while j<len(layers)-1 and bearing_depth_ft+z>=layers[j].bottom_depth_ft: j+=1
        dq=net_pressure_ksf*area/((width_ft+z)*(length_ft+z))
        contributions.append(12*dq*(b-a)/layers[j].modulus_ksf)
    lower=fsum(contributions); total=upper+lower
    return dict(upper_zone_settlement_in=upper,lower_zone_settlement_in=lower,total_settlement_in=total,
                within_settlement_limit=None if settlement_limit_in is None else total<=settlement_limit_in,
                integration_intervals=len(contributions),pier_zone=pier)


@tool
def check_wall_footing_stability(width_ft: Feet, length_ft: Feet,
                                  sliding_vertical_kip: Pos, sliding_horizontal_kip: Nonneg,
                                  base_friction_angle_deg: Annotated[float,Field(ge=0,lt=60,allow_inf_nan=False)],
                                  available_passive_kip: Nonneg, passive_credit_fraction: Annotated[float,Field(ge=0,le=1,allow_inf_nan=False)],
                                  overturn_vertical_kip: Pos, overturn_moment_kipft: Nonneg,
                                  uplift_demand_kip: Nonneg, resisting_dead_weight_kip: Nonneg,
                                  uplift_dead_factor: Annotated[float,Field(ge=0,le=1,allow_inf_nan=False)],
                                  min_sliding_fs: Pos, min_uplift_fs: Pos,
                                  max_eccentricity_fraction: Annotated[float,Field(gt=0,le=.5,allow_inf_nan=False)] = 1/6) -> dict:
    """Check sliding, resultant eccentricity and uplift for separately supplied governing load combinations. Width is in the overturning direction. Forces must include the appropriate effective weights and water effects; passive resistance must be justified independently.

    Args:
        width_ft: Footing dimension along overturning axis, ft.
        length_ft: Perpendicular dimension, ft.
        sliding_vertical_kip: Effective compressive reaction in sliding combination, kip.
        sliding_horizontal_kip: Magnitude of horizontal demand, kip.
        base_friction_angle_deg: Adopted soil-footing interface friction angle, degrees.
        available_passive_kip: Available passive resistance before credit reduction, kip.
        passive_credit_fraction: Allowed fraction of passive resistance.
        overturn_vertical_kip: Effective vertical force for service resultant, kip.
        overturn_moment_kipft: Absolute total moment at bearing surface including lever arms, kip-ft.
        uplift_demand_kip: Positive uplift demand, kip.
        resisting_dead_weight_kip: Sum of resisting unfactored weights and dead reaction, kip; exclude unjustified soil shear.
        uplift_dead_factor: Applicable multiplier on resisting dead weight.
        min_sliding_fs: Required sliding factor of safety.
        min_uplift_fs: Required uplift factor of safety.
        max_eccentricity_fraction: Allowable e/B, e.g. 1/6 for middle third.

    Returns:
        Sliding resistance and factor, eccentricity and full-contact edge pressures if applicable, uplift resistance and factor, and individual numeric pass flags. Zero demand gives null factor rather than infinity.
    """
    sr=sliding_vertical_kip*tan(radians(base_friction_angle_deg))+available_passive_kip*passive_credit_fraction
    e=overturn_moment_kipft/overturn_vertical_kip
    q=overturn_vertical_kip/(width_ft*length_ft)
    ur=uplift_dead_factor*resisting_dead_weight_kip
    return dict(sliding_resistance_kip=sr,sliding_fs=sr/sliding_horizontal_kip if sliding_horizontal_kip else None,
                sliding_pass=sr>=min_sliding_fs*sliding_horizontal_kip,eccentricity_in=e*12,
                eccentricity_pass=e<=max_eccentricity_fraction*width_ft,
                full_contact=e<=width_ft/6,q_max_full_contact_ksf=q*(1+6*e/width_ft) if e<=width_ft/6 else None,
                q_min_full_contact_ksf=q*(1-6*e/width_ft) if e<=width_ft/6 else None,
                uplift_resistance_kip=ur,uplift_fs=ur/uplift_demand_kip if uplift_demand_kip else None,
                uplift_pass=ur>=min_uplift_fs*uplift_demand_kip)


@tool
def calculate_footing_quantities(width_ft: Feet,length_ft: Feet,thickness_ft: Feet,bearing_depth_ft: Feet,
                                  reinforcement_ratio: Annotated[float,Field(ge=0,le=.1,allow_inf_nan=False)],
                                  working_room_ft: Nonneg, slope_start_depth_ft: Nonneg, side_slope_hv: Nonneg,
                                  groundwater_depth_ft: Nonneg, dewatering_days_per_ft: Nonneg,
                                  concrete_rate_per_cy: Nonneg, steel_rate_per_lb: Nonneg,
                                  excavation_rate_per_cy: Nonneg,backfill_rate_per_cy: Nonneg,
                                  steel_unit_weight_pcf: Pos=490) -> dict:
    """Calculate concrete, two-direction steel pay quantity and isolated rectangular excavation with working room and sloping sides. Uses exact prism integration; reports dewatering duration separately because it may be a shared site charge.

    Args:
        width_ft: Footing width, ft.
        length_ft: Footing length, ft.
        thickness_ft: Concrete thickness, ft.
        bearing_depth_ft: Excavation depth to soffit, ft.
        reinforcement_ratio: Gross steel area ratio per direction, dimensionless.
        working_room_ft: Horizontal working room on each side at base, ft.
        slope_start_depth_ft: Vertical cut depth from grade where sloping becomes required, ft. Above this elevation the excavation remains at the widened plan dimensions.
        side_slope_hv: Horizontal expansion per vertical foot of sloping cut; zero for vertical sides.
        groundwater_depth_ft: Groundwater depth below grade, ft.
        dewatering_days_per_ft: Duration per foot below groundwater, rounded up once.
        concrete_rate_per_cy: Concrete price per cubic yard for selected strength.
        steel_rate_per_lb: Steel price per pound.
        excavation_rate_per_cy: Excavation price per cubic yard.
        backfill_rate_per_cy: Backfill price per cubic yard.
        steel_unit_weight_pcf: Steel unit weight, lb/ft3.

    Returns:
        Concrete and backfill and excavation CY, steel lb, individual item costs, subtotal excluding dewatering and improvement, and dewatering days. Does not account for overlapping excavation or ancillary works.
    """
    if thickness_ft>bearing_depth_ft: raise ValueError('Footing projects above grade')
    b=width_ft+2*working_room_ft; l=length_ft+2*working_room_ft
    h=max(0,bearing_depth_ft-slope_start_depth_ft); m=side_slope_hv
    volume=b*l*h+m*(b+l)*h*h+4*m*m*h**3/3 + (bearing_depth_ft-h)*(b+2*m*h)*(l+2*m*h)
    concrete=width_ft*length_ft*thickness_ft; backfill=volume-concrete
    steel=2*reinforcement_ratio*concrete*steel_unit_weight_pcf
    costs=dict(concrete=concrete/27*concrete_rate_per_cy,steel=steel*steel_rate_per_lb,
               excavation=volume/27*excavation_rate_per_cy,backfill=backfill/27*backfill_rate_per_cy)
    return dict(concrete_cy=concrete/27,excavation_cy=volume/27,backfill_cy=backfill/27,steel_lb=steel,
                costs=costs,subtotal=fsum(costs.values()),dewatering_days=ceil(max(0,bearing_depth_ft-groundwater_depth_ft)*dewatering_days_per_ft))


@tool
def check_footing_rc_section(width_ft: Feet,length_ft: Feet,loaded_width_ft: Feet,loaded_length_ft: Feet,
                             thickness_in: Pos,effective_depth_in: Pos,pressure_ksf: Nonneg,
                             concrete_psi: Pos,steel_yield_psi: Pos,
                             phi_shear: Annotated[float,Field(gt=0,le=1,allow_inf_nan=False)],
                             phi_flexure: Annotated[float,Field(gt=0,le=1,allow_inf_nan=False)],
                             one_way_coefficient: Pos,punching_coefficient: Pos,
                             min_gross_steel_ratio: Annotated[float,Field(ge=0,le=.1,allow_inf_nan=False)],
                             max_gross_steel_ratio: Annotated[float,Field(gt=0,le=.1,allow_inf_nan=False)],
                             foundation_kind: Literal['interior_column','continuous_wall']) -> dict:
    """Screen a centered rectangular reinforced concrete footing under uniform upward factored net pressure. Checks cantilever strips, interior column punching at d/2, and singly reinforced rectangular flexure. Shear stress coefficients and reduction factors must be selected by the engineer under the governing criteria; no automatic code compliance, eccentricity, development length or edge-column check.

    Args:
        width_ft: Plan dimension across the supported member, ft.
        length_ft: Other plan dimension, ft.
        loaded_width_ft: Centered column or wall width, ft.
        loaded_length_ft: Centered column length, ft; for continuous wall use the full footing length.
        thickness_in: Gross section thickness, inches.
        effective_depth_in: Effective steel depth, inches; account for actual cover and bars.
        pressure_ksf: Factored uniform upward net structural pressure, ksf; use applicable strength load combination.
        concrete_psi: Specified concrete compressive strength, psi.
        steel_yield_psi: Reinforcement yield strength, psi.
        phi_shear: Applicable shear resistance factor.
        phi_flexure: Applicable flexural resistance factor; verify strain compatibility independently.
        one_way_coefficient: Nominal shear stress coefficient multiplying sqrt(fc in psi), selected for size and reinforcement effects where applicable.
        punching_coefficient: Governing nominal punching shear stress coefficient multiplying sqrt(fc in psi), including aspect ratio and size effects where applicable; unused for walls.
        min_gross_steel_ratio: Required minimum gross steel area ratio per direction.
        max_gross_steel_ratio: Maximum permitted gross steel ratio per direction for this screening model.
        foundation_kind: interior_column for centered isolated columns or continuous_wall for centered uniform wall strips.

    Returns:
        One-way shear and flexure demands per foot in each applicable direction, required gross reinforcement ratio, punching demand/capacity when applicable, and section screening status. A truncated punching perimeter is marked not evaluated, not passed.
    """
    if not (loaded_width_ft<=width_ft and loaded_length_ft<=length_ft and effective_depth_in<thickness_in and min_gross_steel_ratio<=max_gross_steel_ratio):
        raise ValueError('Invalid member dimensions or steel limits')
    if foundation_kind=='continuous_wall' and abs(loaded_length_ft-length_ft)>1e-9:
        raise ValueError('Continuous wall model requires full-length loaded strip')
    d=effective_depth_in; fy=steel_yield_psi; fc=concrete_psi
    cap=phi_shear*one_way_coefficient*sqrt(fc)*12*d/1000
    rows=[]
    axes=[('width',width_ft,loaded_width_ft)]
    if foundation_kind=='interior_column': axes.append(('length',length_ft,loaded_length_ft))
    for axis,span,loaded in axes:
        a=(span-loaded)/2
        vu=pressure_ksf*max(0,a-d/12)
        mu=pressure_ksf*a*a/2
        # phi As fy (d - As fy/(2*.85 fc b)); solve smaller root with stable arithmetic.
        m=mu*12000/phi_flexure
        k=fy*fy/(2*.85*fc*12); j=fy*d
        disc=j*j-4*k*m
        required=None if disc<0 else max(min_gross_steel_ratio, (2*m/(j+sqrt(disc)))/(12*thickness_in))
        rows.append(dict(axis=axis,one_way_demand_kip_per_ft=vu,one_way_capacity_kip_per_ft=cap,
                         shear_pass=vu<=cap,moment_kipft_per_ft=mu,required_gross_steel_ratio=required,
                         flexure_pass=required is not None and required<=max_gross_steel_ratio))
    punch=None; punch_pass=True
    if foundation_kind=='interior_column':
        cb=loaded_width_ft+d/12; cl=loaded_length_ft+d/12
        if cb>width_ft or cl>length_ft:
            punch=dict(status='perimeter_outside_footing'); punch_pass=False
        else:
            perimeter=2*(cb+cl)*12
            demand=pressure_ksf*(width_ft*length_ft-cb*cl)
            capacity=phi_shear*punching_coefficient*sqrt(fc)*perimeter*d/1000
            punch_pass=demand<=capacity
            punch=dict(status='evaluated',demand_kip=demand,capacity_kip=capacity,within_capacity=punch_pass)
    return dict(strips=rows,punching=punch,section_screen_pass=punch_pass and all(r['shear_pass'] and r['flexure_pass'] for r in rows),
                required_common_gross_ratio=max(r['required_gross_steel_ratio'] for r in rows) if all(r['required_gross_steel_ratio'] is not None for r in rows) else None)
