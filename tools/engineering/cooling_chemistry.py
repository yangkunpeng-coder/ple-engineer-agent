"""Water-treatment concentration and scaling-index arithmetic with user-supplied limits."""
import math
from bisect import bisect_left
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Pos=Annotated[float,Field(gt=0,le=1e8,allow_inf_nan=False)]
Finite=Annotated[float,Field(ge=-1e6,le=1e6,allow_inf_nan=False)]

@tool
def check_cooling_water_cycles(makeup_calcium_mg_l: Pos, makeup_tds_mg_l: Pos,
                               circulating_alkalinity_mg_l_caco3: Pos, makeup_silica_mg_l: Pos,
                               silica_limit_mg_l: Pos, return_temp_f: Finite,
                               temperature_factors: Annotated[list[tuple[Finite,Finite]],Field(min_length=2,max_length=100)],
                               minimum_psi: Finite, cycles: Annotated[float,Field(gt=1,le=100)],
                               calcium_conversion: Pos=2.497) -> dict|ToolResult:
    """Check cycles of concentration using the Practical (Puckorius) Scaling Index, constant circulating alkalinity, and a non-inhibited silica limit. Compute the maximum COC supported by those two limits only; other salts and site constraints must be evaluated separately. Formula pHs=9.3+A+B-C-D, pHeq=1.465 log10(alkalinity)+4.54, PSI=2 pHs-pHeq. B is linearly interpolated, never extrapolated.

    Args:
        makeup_calcium_mg_l: Dissolved calcium as Ca in makeup water, not total hardness.
        makeup_tds_mg_l: Measured makeup total dissolved solids in mg/L.
        circulating_alkalinity_mg_l_caco3: Controlled circulating M-alkalinity as CaCO3, assumed constant at all cycles.
        makeup_silica_mg_l: Dissolved silica concentration using the same basis as silica_limit_mg_l.
        silica_limit_mg_l: Applicable maximum circulating silica concentration.
        return_temp_f: Achieved hot return-water temperature in degrees F.
        temperature_factors: Applicable table pairs (temperature F, factor B); use governing treatment criteria.
        minimum_psi: Lowest warranted PSI for the selected treatment program.
        cycles: Proposed cycles of concentration, unrounded.
        calcium_conversion: Conversion from calcium as Ca to calcium hardness as CaCO3.

    Returns:
        Interpolated B, calcium hardness, circulating TDS and silica, pHs, pHeq, PSI, limiting cycles for silica and PSI and proposed-cycle checks. No treatment effectiveness or acceptance is inferred outside the stated model.
    """
    try:
        table=sorted(temperature_factors);xs=[x for x,_y in table]; i=bisect_left(xs,return_temp_f)
        if len(set(xs))!=len(xs) or return_temp_f<xs[0] or return_temp_f>xs[-1]:raise ValueError('Unique B-table temperatures covering CWR required')
        if xs[i]==return_temp_f:b=table[i][1]
        else:
            x0,y0=table[i-1];x1,y1=table[i];b=y0+(y1-y0)*(return_temp_f-x0)/(x1-x0)
        calcium=makeup_calcium_mg_l*calcium_conversion; alk=circulating_alkalinity_mg_l_caco3
        def calc(c: float) -> tuple[float, float, float]:
            a=(math.log10(makeup_tds_mg_l*c)-1)/10
            cf=math.log10(calcium*c)-.4;df=math.log10(alk)
            phs=9.3+a+b-cf-df; pheq=1.465*df+4.54
            return phs,pheq,2*phs-pheq
        p0=calc(1)[2]; exponent=(p0-minimum_psi)/1.8
        if exponent>100:raise ValueError('Unreasonable PSI limit or input concentrations')
        psi_limit=10**exponent;silica_coc=silica_limit_mg_l/makeup_silica_mg_l
        phs,pheq,psi=calc(cycles); limit=min(psi_limit,silica_coc)
        return dict(cycles=cycles,factor_b=b,calcium_hardness_makeup_mg_l_caco3=calcium,circulating_calcium_hardness_mg_l_caco3=calcium*cycles,circulating_tds_mg_l=makeup_tds_mg_l*cycles,circulating_silica_mg_l=makeup_silica_mg_l*cycles,phs=phs,pheq=pheq,psi=psi,psi_limit_coc=psi_limit,silica_limit_coc=silica_coc,max_allowable_coc=limit,governing='psi' if psi_limit<silica_coc else 'silica',psi_pass=psi>=minimum_psi,silica_pass=cycles<=silica_coc,passes=cycles<=limit,feasible_coc_above_one=limit>1)
    except (ValueError,OverflowError,ZeroDivisionError) as e:return ToolResult(False,str(e))
