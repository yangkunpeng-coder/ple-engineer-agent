"""Small reusable numeric calculation tool."""
import statistics
from typing import Annotated

from pydantic import Field, FiniteFloat

from tool_system.decorator import tool


@tool
def calculate_statistics(values: Annotated[list[FiniteFloat], Field(min_length=1, max_length=10000)]) -> dict:
    """Calculate basic descriptive statistics for a nonempty numeric sample.

    Args:
        values: Finite numeric values in consistent units, up to 10000 entries.

    Returns:
        Count, minimum, maximum, mean, median and sample standard deviation
        (null when fewer than two values exist).
    """
    return {"count": len(values), "min": min(values), "max": max(values),
            "mean": statistics.mean(values), "median": statistics.median(values),
            "sample_stdev": statistics.stdev(values) if len(values) > 1 else None}
