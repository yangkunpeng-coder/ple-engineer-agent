"""Decimal issue-production cost and calendar schedule calculator."""
from datetime import date, timedelta
from decimal import Decimal, localcontext
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool

Money = Annotated[Decimal, Field(ge=0,le=Decimal('1000000000000'),max_digits=19,decimal_places=6,allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0,le=10000)]


class IssueRates(BaseModel):
    model_config = ConfigDict(extra='forbid')
    per_bundle: Money = Field(description='Setup cost per bundle')
    per_sheet: Money = Field(description='Base cost per reissued sheet; caller defines whether added sheets also incur base cost')
    per_markup_area: Money = Field(description='Cost per area unit of incorporated markups')
    per_added_sheet: Money = Field(description='Cost per newly added sheet')
    per_marked_sheet: Money = Field(description='Revision graphics cost per marked sheet')
    per_overflow_sheet: Money = Field(description='Cost per sheet charged under selected overflow policy')
    per_nonconcurrence: Money = Field(description='Cost per documented non-concurrence')
    delay_linear: Money = Field(description='Linear coefficient in delay cost per day')
    delay_quadratic: Money = Field(description='Quadratic coefficient in delay cost per squared day')
    sheets_per_day: int = Field(ge=1,le=10000,description='Whole-day production throughput')
    days_per_bundle: int = Field(ge=0,le=1000,description='Additional calendar days per bundle')
    days_per_nonconcurrence: int = Field(ge=0,le=1000,description='Additional calendar days per non-concurrence')


@tool
def calculate_issue_cost(rates: IssueRates, production_start: date, deadline: date,
                         start_is_day_one: bool,
                         produced_sheets: Count, reissued_sheets: Count,
                         added_sheets: Count, bundles: Count,
                         markup_area: Money, marked_sheets: Count,
                         overflow_sheets: Count, nonconcurrences: Count) -> dict:
    """Recompute drawing/document issue production costs and calendar delay from an explicitly supplied plan and rate schedule. No engineering or legal decisions are made.

    Args:
        rates: Published cost and calendar-day coefficients; no embedded project rates.
        production_start: First date of production, ISO YYYY-MM-DD.
        deadline: Controlling deadline, ISO YYYY-MM-DD; caller determines which date governs.
        start_is_day_one: True means a one-day job finishes on production_start; false means finish = start + duration days.
        produced_sheets: Total sheets produced for throughput including new sheets as applicable.
        reissued_sheets: Number of sheets subject to the base reissue charge, according to the governing rates.
        added_sheets: Number subject to the added-sheet charge.
        bundles: Number of delivered bundles.
        markup_area: Total billable incorporated markup extent in units consistent with the rate; overlaps and inclusion rules determined by caller.
        marked_sheets: Number subject to revision graphics charge.
        overflow_sheets: Number subject to the selected overflow charge.
        nonconcurrences: Number of documented non-concurrences subject to cost and schedule charges.

    Returns:
        Production days, finish date, nonnegative delay, individual cost lines and exact decimal total as strings.
    """
    if max(reissued_sheets,added_sheets,marked_sheets,overflow_sheets)>produced_sheets or overflow_sheets>marked_sheets:
        raise ValueError('Sheet charge counts inconsistent with production/mark counts')
    if produced_sheets and not bundles:
        raise ValueError('Produced sheets require at least one bundle')
    days=(produced_sheets+rates.sheets_per_day-1)//rates.sheets_per_day + bundles*rates.days_per_bundle + nonconcurrences*rates.days_per_nonconcurrence
    finish=production_start+timedelta(days=max(0,days-int(start_is_day_one)))
    delay=max(0,(finish-deadline).days) if days else 0
    with localcontext() as ctx:
        ctx.prec=40
        ledger={'bundle_setup':rates.per_bundle*bundles,'base_reissue':rates.per_sheet*reissued_sheets,
                'markup_incorporation':rates.per_markup_area*markup_area,'added_sheets':rates.per_added_sheet*added_sheets,
                'revision_marks':rates.per_marked_sheet*marked_sheets,'overflow':rates.per_overflow_sheet*overflow_sheets,
                'nonconcurrence':rates.per_nonconcurrence*nonconcurrences,
                'delay':rates.delay_linear*delay+rates.delay_quadratic*delay**2}
        total=sum(ledger.values(),Decimal(0))
    return {'production_days':days,'finish_date':finish.isoformat() if days else None,'delay_days':delay,
            'ledger':{k:str(v) for k,v in ledger.items()},'total':str(total)}
