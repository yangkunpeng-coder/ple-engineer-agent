"""Conditional ambient-property sensitivity for heat-release plume scales."""
import math
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Positive = Annotated[float, Field(ge=1e-9, le=1e12, allow_inf_nan=False)]


class AmbientState(BaseModel):
    model_config = ConfigDict(extra='forbid')
    state_id: Annotated[str, Field(min_length=1, max_length=80)]
    temperature_k: Annotated[float, Field(ge=150, le=450, allow_inf_nan=False)]
    specific_heat_j_kg_k: Annotated[float, Field(ge=100, le=10000, allow_inf_nan=False)]
    density_kg_m3: Annotated[float, Field(ge=1e-9, le=20, allow_inf_nan=False)] | None = None
    pressure_pa: Annotated[float, Field(ge=1e-9, le=300000, allow_inf_nan=False)] | None = None
    vapor_partial_pressure_pa: Annotated[float, Field(ge=0, le=100000, allow_inf_nan=False)] | None = None


def _properties(s: AmbientState) -> tuple[float, str]:
    if (s.density_kg_m3 is None) == (s.pressure_pa is None):
        raise ValueError('Supply exactly one of density_kg_m3 and absolute pressure_pa per state')
    if s.density_kg_m3 is not None:
        if s.vapor_partial_pressure_pa is not None:
            raise ValueError('Vapor partial pressure is only used with the pressure-based density model')
        return s.density_kg_m3, 'supplied_density'
    pressure = s.pressure_pa
    if pressure is None:
        raise ValueError("Absolute pressure is required when density is omitted")
    vapor = s.vapor_partial_pressure_pa or 0.0
    if vapor >= pressure:
        raise ValueError('Vapor partial pressure must be below absolute pressure')
    # Ideal gas mixture. No assumption about site elevation, atmospheric pressure or humidity.
    rho = ((pressure-vapor)/287.05 + vapor/461.5)/s.temperature_k
    return rho, 'ideal_gas_dry_air' if s.vapor_partial_pressure_pa is None else 'ideal_gas_air_water_vapor'


@tool
def compare_les_ambient_basis(heat_release_w: Positive, gravity_m_s2: Positive,
                              cell_size_m: Positive, reference: AmbientState,
                              scenarios: Annotated[list[AmbientState], Field(min_length=1, max_length=20)],
                              resolution_min: Positive, resolution_max: Positive,
                              reported_reference_diameter_m: Positive | None = None) -> dict | ToolResult:
    """Compare D-star and D-star/dx for explicit reference and alternative ambient states at unchanged heat release, gravity and cell size. Use measured/specified density or derive density from absolute pressure and temperature with an ideal-gas approximation. At constant dry-air pressure and cp, rho*T is constant, so a temperature change alone does not change D-star when density is updated consistently. Never infer site pressure, humidity or actual CFD boundary conditions from a location name.

    Args:
        heat_release_w: Total heat release in watts, not fireline intensity per metre.
        gravity_m_s2: Gravity in m/s2.
        cell_size_m: Same representative cell edge length in metres for all cases; caller must justify ROI representativeness separately.
        reference: Reference state ID, absolute temperature in K, specific heat in J/(kg K), and exactly one of density in kg/m3 or absolute pressure in Pa. Optional water-vapor partial pressure in Pa with pressure mode; omitted means dry-air approximation.
        scenarios: Alternative states with the same explicit fields as reference. Use labeled conditional cases when site density or pressure is not known; no automatic site-state inference or cp correction.
        resolution_min: Inclusive lower numeric resolution band limit from governing procedure.
        resolution_max: Inclusive upper numeric resolution band limit from governing procedure.
        reported_reference_diameter_m: Optional archived D-star for arithmetic cross-check, not used in recomputation.

    Returns:
        Reference and alternative density, rho*cp*T product, D-star, resolution index, numeric band results, signed percentage changes and optional archived-value discrepancy. All scenarios are sensitivity calculations, not evidence of the actual solver inputs or approval.
    """
    if resolution_min > resolution_max:
        return ToolResult(False, 'Invalid resolution band')
    states = [reference, *scenarios]
    if len({s.state_id for s in states}) != len(states):
        return ToolResult(False, 'Duplicate ambient state IDs')
    rows = []
    try:
        for s in states:
            density, basis = _properties(s)
            product = density*s.specific_heat_j_kg_k*s.temperature_k
            diameter = (heat_release_w/(product*math.sqrt(gravity_m_s2)))**0.4
            index = diameter/cell_size_m
            rows.append(dict(state_id=s.state_id, temperature_k=s.temperature_k,
                             specific_heat_j_kg_k=s.specific_heat_j_kg_k,
                             density_kg_m3=density, density_basis=basis,
                             pressure_pa=s.pressure_pa, vapor_partial_pressure_pa=s.vapor_partial_pressure_pa,
                             rho_cp_t_j_m3=product, characteristic_plume_diameter_m=diameter,
                             resolution_index=index, resolution_numeric_pass=resolution_min <= index <= resolution_max))
    except ValueError as exc:
        return ToolResult(False, str(exc))
    ref = rows[0]
    for row in rows[1:]:
        row['rho_cp_t_change_percent'] = 100*(row['rho_cp_t_j_m3']/ref['rho_cp_t_j_m3']-1)
        row['diameter_change_percent'] = 100*(row['characteristic_plume_diameter_m']/ref['characteristic_plume_diameter_m']-1)
    archived = None if reported_reference_diameter_m is None else dict(
        reported_diameter_m=reported_reference_diameter_m,
        recomputed_minus_reported_m=ref['characteristic_plume_diameter_m']-reported_reference_diameter_m,
        reported_resolution_index=reported_reference_diameter_m/cell_size_m)
    return dict(reference=ref, scenarios=rows[1:], archived_comparison=archived,
                note='Conditional arithmetic only. Verify actual ambient pressure/density, temperature, cp, HRR, representative ROI cell size and solution identity before changing a reported resolution basis. Pressure-derived density is ideal gas, not a site measurement.')
