"""Explicit-input hydraulic calculations; no assumed project criteria."""
import math
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Nonnegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]


@tool
def calculate_pipe_hydraulics(flow_gpm: Nonnegative, inside_diameter_in: Positive,
                              length_ft: Nonnegative, density_kg_m3: Positive,
                              dynamic_viscosity_pa_s: Positive, roughness_ft: Nonnegative,
                              minor_loss_k: Nonnegative = 0,
                              darcy_friction_factor: Positive | None = None) -> dict | ToolResult:
    """Calculate full circular pipe volume, mean velocity, Reynolds number, Darcy-Weisbach friction and minor head losses for a single segment. No static lift or equipment losses included.

    Args:
        flow_gpm: Flow through this segment in US gallons per minute, not total parallel-branch flow.
        inside_diameter_in: Actual internal diameter in inches, not nominal pipe size.
        length_ft: Physical pipe length in feet, not schematic drawing length.
        density_kg_m3: Fluid density in kg/m³ at the operating condition.
        dynamic_viscosity_pa_s: Fluid dynamic viscosity in Pa·s at the operating condition.
        roughness_ft: Absolute internal roughness in feet.
        minor_loss_k: Sum of dimensionless minor-loss coefficients referenced to this segment velocity.
        darcy_friction_factor: Optional supplied Darcy factor; otherwise 64/Re for laminar and Haaland for turbulent flow. Transitional flow requires an explicit factor.

    Returns:
        Volume in US gallons, velocity in ft/s, Reynolds number, Darcy factor and losses in feet of fluid and psi.
    """
    gallon = 0.003785411784
    ft = 0.3048
    diameter = inside_diameter_in * 0.0254
    length = length_ft * ft
    area = math.pi * diameter**2 / 4
    velocity = flow_gpm * gallon / 60 / area
    re = density_kg_m3 * velocity * diameter / dynamic_viscosity_pa_s
    relative_roughness = roughness_ft * ft / diameter
    if relative_roughness >= 1:
        return ToolResult(False, "Absolute roughness must be less than the internal diameter")
    if re == 0:
        f, method = None, 'zero flow'
    elif darcy_friction_factor is not None:
        f, method = darcy_friction_factor, 'supplied Darcy factor'
    elif re < 2300:
        f, method = 64/re, 'laminar 64/Re'
    elif re < 4000:
        return ToolResult(False, "Transitional flow: supply an appropriate Darcy friction factor")
    else:
        f, method = (-1.8*math.log10((relative_roughness/3.7)**1.11+6.9/re))**-2, 'Haaland approximation'
    velocity_head = velocity**2 / (2*9.80665)
    friction_head = (f or 0)*length/diameter*velocity_head
    minor_head = minor_loss_k*velocity_head
    return {"volume_gal":area*length/gallon,"velocity_fps":velocity/ft,"reynolds":re,
            "darcy_friction_factor":f,"friction_method":method,
            "friction_head_ft":friction_head/ft,"minor_head_ft":minor_head/ft,
            "total_loss_head_ft":(friction_head+minor_head)/ft,
            "pressure_loss_psi":density_kg_m3*9.80665*(friction_head+minor_head)/6894.757293168,
            "note":"Single full pipe segment; no static head, network balance, pump/equipment losses or design acceptance check."}
