"""Resource accounting for a user-supplied schedule, not a scheduler."""
from collections import defaultdict
import math
from typing import Annotated
from pydantic import BaseModel, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Nonnegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Hour = Annotated[float, Field(ge=0, le=87600, allow_inf_nan=False)]

class Activity(BaseModel):
    id: str = Field(min_length=1, max_length=100, description="Unique activity identifier")
    start_h: Hour = Field(description="Start hour from time origin")
    finish_h: Hour = Field(description="Finish hour from time origin")
    quantity: Nonnegative = Field(default=0, description="Total uniform resource draw across the interval, e.g. gallons")
    resources: list[str] = Field(default_factory=list, max_length=20, description="Exclusive resource IDs used for the entire activity, e.g. crew or equipment unit")


@tool
def check_schedule_resources(activities: Annotated[list[Activity], Field(min_length=1,max_length=300)],
                             daily_quantity_limit: Nonnegative | None = None,
                             origin_hour_of_day: Annotated[float, Field(ge=0,lt=24,allow_inf_nan=False)] = 0) -> dict | ToolResult:
    """Check exclusive equipment/crew overlaps and allocate uniform activity quantities across calendar days. Does not optimize schedules or verify dependencies.

    Args:
        activities: Activities with unique IDs, start/finish hours, optional quantity and exclusive resource IDs.
        daily_quantity_limit: Optional maximum total quantity per calendar day, in the same units as activity quantity.
        origin_hour_of_day: Local clock hour at time zero; 0 means midnight. Days are numbered from 0.

    Returns:
        Daily quantity totals, limit violations, exclusive resource overlap count and examples, and total quantity; daily details capped at 90 days.
    """
    ids = set()
    daily = defaultdict(float)
    resources = defaultdict(list)
    for a in activities:
        if a.id in ids or len(set(a.resources)) != len(a.resources):
            return ToolResult(False,"Duplicate activity ID or resource within an activity")
        ids.add(a.id)
        if a.finish_h < a.start_h or (a.finish_h == a.start_h and a.quantity):
            return ToolResult(False,f"Invalid interval for {a.id}; nonzero quantity requires positive duration")
        if a.finish_h == a.start_h:
            continue
        start, end = a.start_h+origin_hour_of_day, a.finish_h+origin_hour_of_day
        for day in range(math.floor(start/24), math.ceil(end/24)):
            overlap = max(0,min(end,24*(day+1))-max(start,24*day))
            if overlap:
                daily[day] += a.quantity*overlap/(end-start)
        for r in a.resources:
            resources[r].append(a)
    conflicts = []
    conflict_count = 0
    for r, rows in sorted(resources.items()):
        active = []
        for a in sorted(rows,key=lambda a:(a.start_h,a.finish_h,a.id)):
            active = [b for b in active if b.finish_h > a.start_h]
            for b in active:
                conflict_count += 1
                if len(conflicts)<30:
                    conflicts.append({"resource":r,"activities":[b.id,a.id],"start_h":a.start_h,"finish_h":min(a.finish_h,b.finish_h)})
            active.append(a)
    days = sorted(daily.items())
    violations = [(d,v) for d,v in days if daily_quantity_limit is not None and v > daily_quantity_limit+1e-9*max(1,daily_quantity_limit)]
    return {"activity_count":len(activities),"total_quantity":math.fsum(a.quantity for a in activities),
            "daily": [{"day":d,"quantity":v} for d,v in days[:90]],"day_count":len(days),
            "daily_truncated":len(days)>90,"max_daily_quantity":max(daily.values(),default=0),
            "daily_limit_violation_count":len(violations),"daily_limit_violation_examples":[{"day":d,"quantity":v} for d,v in violations[:20]],
            "overlap_count":conflict_count,"overlap_examples":conflicts,
            "valid_for_checked_constraints":not violations and not conflict_count}
