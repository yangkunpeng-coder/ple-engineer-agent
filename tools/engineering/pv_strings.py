"""PV array arithmetic, preserving operating and design-current distinctions."""
from decimal import Decimal as D
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Positive = Annotated[float,Field(gt=0,le=1e7,allow_inf_nan=False)]
Temp = Annotated[float,Field(ge=-100,le=150,allow_inf_nan=False)]
Coeff = Annotated[float,Field(ge=-5,le=5,allow_inf_nan=False)]
Count = Annotated[int,Field(ge=1,le=10000)]


@tool
def check_pv_string_design(module_voc_v: Positive, module_vmp_v: Positive, module_isc_a: Positive,
                           module_imp_a: Positive, module_power_w: Positive,
                           modules_per_string: Count, strings_per_input: Annotated[list[Count],Field(min_length=1,max_length=64)],
                           voc_coefficient_pct_c: Coeff, minimum_cell_temp_c: Temp,
                           max_dc_voltage_v: Positive, max_operating_current_a: Positive,
                           max_short_circuit_current_a: Positive,
                           mppt_min_v: Positive, mppt_max_v: Positive,
                           reference_temp_c: Temp=25,
                           design_isc_multiplier: Positive=1.25,
                           per_input_max_operating_a: Positive|None=None,
                           per_input_max_short_circuit_a: Positive|None=None,
                           vmp_coefficient_pct_c: Coeff|None=None, maximum_cell_temp_c: Temp|None=None,
                           inverter_ac_kw: Positive|None=None) -> dict|ToolResult:
    """Recalculate identical PV strings connected to one inverter across one or more inputs. Distinguish STC operating current, raw short-circuit current and multiplied design current. Compare aggregate and optional input-specific equipment ratings; do not assume design current and manufacturer short-circuit rating have the same basis. Linear temperature correction uses caller-supplied module coefficients and cell temperatures, not ambient temperatures unless justified.

    Args:
        module_voc_v: Module open-circuit voltage at reference conditions, volts.
        module_vmp_v: Module maximum-power voltage at reference conditions, volts.
        module_isc_a: Module short-circuit current at reference conditions, amps.
        module_imp_a: Module operating current at maximum power at reference conditions, amps.
        module_power_w: Module nameplate DC power, watts.
        modules_per_string: Series-connected modules in each identical string.
        strings_per_input: Number of parallel strings on each inverter DC input; each entry must be positive.
        voc_coefficient_pct_c: Signed voltage temperature coefficient in percent per degree C (e.g. -0.27, not -0.0027).
        minimum_cell_temp_c: Minimum design module cell temperature in degrees C.
        max_dc_voltage_v: Governing maximum DC equipment voltage, volts; use the lowest applicable series equipment rating.
        max_operating_current_a: Total inverter operating current rating, amps.
        max_short_circuit_current_a: Total inverter short-circuit current rating, amps; raw and multiplied comparisons reported separately.
        mppt_min_v: Lower MPPT voltage limit, volts.
        mppt_max_v: Upper MPPT voltage limit, volts.
        reference_temp_c: Reference module temperature for the supplied Voc and Vmp.
        design_isc_multiplier: Caller-selected multiplier for design short-circuit current, not an automatic code conclusion.
        per_input_max_operating_a: Optional individual input operating-current rating, amps; not inferred from total rating.
        per_input_max_short_circuit_a: Optional individual input short-circuit current rating, amps.
        vmp_coefficient_pct_c: Optional signed Vmp temperature coefficient in percent per degree C; required with maximum cell temperature to assess the full MPPT range.
        maximum_cell_temp_c: Optional maximum design module cell temperature in degrees C.
        inverter_ac_kw: Optional rated AC output power in kW for DC/AC ratio.

    Returns:
        Cold and maximum endpoint Voc, reference and optional temperature-range Vmp, individual and total operating/raw short-circuit/design currents, separate comparison flags, DC nameplate and optional DC/AC ratio. Missing temperature or input ratings remain unassessed. Not an equipment listing, protection or permission-to-operate determination.
    """
    d=lambda v:D(str(v))
    if module_vmp_v > module_voc_v or module_imp_a > module_isc_a or mppt_min_v > mppt_max_v:
        return ToolResult(False,'Inconsistent module or MPPT ratings')
    if minimum_cell_temp_c > reference_temp_c or (maximum_cell_temp_c is not None and maximum_cell_temp_c < reference_temp_c):
        return ToolResult(False,'Temperature range must bracket reference temperature')
    if voc_coefficient_pct_c > 0 and maximum_cell_temp_c is None:
        return ToolResult(False,'Positive Voc coefficient requires maximum cell temperature')
    if design_isc_multiplier < 1:
        return ToolResult(False,'Design short-circuit multiplier must be at least one')
    def voltage(v,coef,t):
        return d(v)*modules_per_string*(1+d(coef)*(d(t)-d(reference_temp_c))/100)
    cold=voltage(module_voc_v,voc_coefficient_pct_c,minimum_cell_temp_c)
    ref=d(module_vmp_v)*modules_per_string
    peak=max(cold,d(module_voc_v)*modules_per_string)
    if maximum_cell_temp_c is not None:
        hot=voltage(module_voc_v,voc_coefficient_pct_c,maximum_cell_temp_c)
        if hot<=0: return ToolResult(False,'Nonphysical voltage from linear correction')
        peak=max(peak,hot)
    if cold<=0: return ToolResult(False,'Nonphysical voltage from linear correction')
    vmp_range=None
    if vmp_coefficient_pct_c is not None and maximum_cell_temp_c is not None:
        lo,hi=sorted([voltage(module_vmp_v,vmp_coefficient_pct_c,t) for t in (minimum_cell_temp_c,maximum_cell_temp_c)])
        if lo<=0: return ToolResult(False,'Nonphysical MPPT voltage from linear correction')
        vmp_range={'min_v':float(lo),'max_v':float(hi),'within_mppt':lo>=d(mppt_min_v) and hi<=d(mppt_max_v)}
    def currents(n,op_lim,sc_lim):
        op=d(module_imp_a)*n; sc=d(module_isc_a)*n; design=sc*d(design_isc_multiplier)
        return {'strings':n,'operating_a':float(op),'raw_isc_a':float(sc),'design_isc_a':float(design),
                'operating_within_rating':None if op_lim is None else op<=d(op_lim),
                'raw_isc_within_rating':None if sc_lim is None else sc<=d(sc_lim),
                'design_isc_within_rating_if_applicable':None if sc_lim is None else design<=d(sc_lim)}
    n=sum(strings_per_input); dc=d(module_power_w)*modules_per_string*n/1000
    return {'cold_string_voc_v':float(cold),'maximum_endpoint_voc_v':float(peak),'voc_within_rating':peak<=d(max_dc_voltage_v),
            'reference_string_vmp_v':float(ref),'reference_vmp_within_mppt':d(mppt_min_v)<=ref<=d(mppt_max_v),
            'temperature_vmp_range':vmp_range,'dc_nameplate_kw':float(dc),
            'dc_ac_ratio':None if inverter_ac_kw is None else float(dc/d(inverter_ac_kw)),
            'inputs':[{'input':i,**currents(k,per_input_max_operating_a,per_input_max_short_circuit_a)} for i,k in enumerate(strings_per_input,1)],
            'inverter_total':currents(n,max_operating_current_a,max_short_circuit_current_a),
            'note':'Manufacturer rating basis and applicable code factors must be confirmed separately. STC currents do not model all irradiance/temperature conditions; no conductor or fuse sizing, listing or approval conclusion.'}
