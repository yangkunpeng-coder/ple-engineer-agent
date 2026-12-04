"""Interpolate tabulated engineering data without extrapolation."""
from bisect import bisect_left
from typing import Annotated
from pydantic import Field, BaseModel
from tool_system.decorator import tool
from tool_system.types import ToolResult

Finite = Annotated[float, Field(allow_inf_nan=False)]

class CurvePoint(BaseModel):
    x: Finite = Field(description="Independent coordinate in consistent user-selected units")
    y: Finite = Field(description="Dependent coordinate in consistent user-selected units")


@tool
def interpolate_curve(points: Annotated[list[CurvePoint], Field(min_length=2,max_length=200)],
                      x: Finite) -> dict | ToolResult:
    """Piecewise linear interpolation of tabulated engineering curves, e.g. pump head versus flow; never extrapolates.

    Args:
        points: At least two unique x/y points from one curve, using consistent units; order may be arbitrary.
        x: Requested independent coordinate in the same units as the table x values.

    Returns:
        Interpolated y, bounding table points and method; an error for duplicate x or out-of-range input.
    """
    data = sorted(points,key=lambda p:p.x)
    xs = [p.x for p in data]
    if len(set(xs)) != len(xs):
        return ToolResult(False,"Curve x coordinates must be unique")
    if not xs[0] <= x <= xs[-1]:
        return ToolResult(False,"Requested x is outside the tabulated range; extrapolation is not supported")
    i = bisect_left(xs,x)
    if xs[i] == x:
        lo = hi = data[i]
        y = lo.y
    else:
        lo,hi = data[i-1],data[i]
        t = (x-lo.x)/(hi.x-lo.x)
        y = (1-t)*lo.y+t*hi.y
    return {"x":x,"y":y,"lower":lo.model_dump(),"upper":hi.model_dump(),"method":"linear interpolation"}
