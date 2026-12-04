"""Dated hosting-capacity bookkeeping, not a distribution-system study."""
from collections import Counter
from datetime import date
from decimal import Decimal
import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

ID = Annotated[str, Field(min_length=1, max_length=80)]
Source = Annotated[str, Field(min_length=1, max_length=240)]
Capacity = Annotated[str, Field(min_length=1, max_length=40)]


class QueueCapacityRecord(BaseModel):
    model_config = ConfigDict(extra='forbid')
    project_id: ID
    feeder: ID
    queue_date: date | None = None
    capacity: Capacity | None = None
    source: Source
    status: ID | None = None
    accounting: Literal['by_queue_date', 'exclude', 'unresolved'] = 'by_queue_date'
    reason: Source | None = None


class CapacityReference(BaseModel):
    model_config = ConfigDict(extra='forbid')
    as_of: date
    capacity: Capacity
    source: Source


def _mw(text):
    # Explicit engineering units; never guess whether a bare number is kW or MW.
    match = re.fullmatch(r'\s*([0-9]{1,10}(?:\.[0-9]{1,8})?)\s*(kW|MW)\s*', text)
    if not match:
        raise ValueError('Expected nonnegative capacity in kW or MW')
    value = Decimal(match[1]) / (1000 if match[2] == 'kW' else 1)
    if value > 1000000:
        raise ValueError('Capacity exceeds calculation bound')
    return value


@tool
def reconcile_feeder_capacity(feeder: ID, published_capacity: Capacity, publication_date: date,
                              publication_source: Source, requested_capacity: Capacity,
                              queue_snapshot_date: date, review_date: date,
                              records: Annotated[list[QueueCapacityRecord], Field(max_length=1000)],
                              snapshot_complete: bool = False,
                              reference: CapacityReference | None = None,
                              offset: Annotated[int, Field(ge=0, le=1000)] = 0,
                              limit: Annotated[int, Field(ge=1, le=30)] = 20) -> dict | ToolResult:
    """Reconcile a published feeder headroom figure with surviving active queue additions using a caller-confirmed publication-date netting rule. This is straight-line nameplate accounting, not a power-flow, thermal, voltage or protection study. Use one deduplicated current snapshot, not a concatenation of historical exports. Entries before publication are not deducted again; same-day, undated or unresolved entries require evidence. Never infer withdrawals, reassignment, changed nameplate, eligibility or physical headroom from a missing row or status label. Apply only where the published methodology explicitly permits this approximation.

    Args:
        feeder: Exact feeder identifier; no fuzzy matching or other-feeder substitution.
        published_capacity: Published available capacity with explicit kW or MW unit, e.g. '2.5 MW'.
        publication_date: Effective publication cutoff of the chosen baseline in ISO YYYY-MM-DD.
        publication_source: Source citation for baseline and the post-publication accounting rule.
        requested_capacity: Requested nameplate capacity in kW or MW; not included in queue deductions unless already queued and separately resolved by caller.
        queue_snapshot_date: Effective date of the supplied active queue snapshot; must not exceed review date.
        review_date: Review evidence cutoff in ISO YYYY-MM-DD.
        records: Up to 1000 unique project records from one snapshot. For matching feeder, by_queue_date counts surviving entries strictly after publication, excludes earlier entries under the stated rule and flags same-day/undated/missing-capacity/future-dated entries. Exclude or unresolved requires an explicit reason supported by source. Resolve changes of feeder, capacity or status independently before transcribing. Do not supply the pre-application request as another active queued project.
        snapshot_complete: Caller confirms all relevant current rows have been checked and the accounting basis applies; defaults to false. Does not prove electrical capacity.
        reference: Optional historical interim figure and its date and source. Compare with surviving current queue entries dated through that reference; this is not reconstruction of the historical queue and cannot prove historical completeness.
        offset: Zero-based detail offset among matching feeder records, for unchanged inputs.
        limit: Maximum matching feeder detail records to return per page; summary uses all input records.

    Returns:
        Published headroom, post-publication deductions, signed interim arithmetic headroom (not clipped), request gap, age, dated reference comparison if supplied, counts, source-linked row dispositions and completeness flags. Even complete arithmetic is provisional and cannot confirm capacity, reservation, upgrade requirements or interconnection approval. Missing evidence is not silently treated as zero capacity.
    """
    if not publication_date <= queue_snapshot_date <= review_date:
        return ToolResult(False, 'Require publication_date <= queue_snapshot_date <= review_date')
    if reference and not publication_date <= reference.as_of <= queue_snapshot_date:
        return ToolResult(False, 'Reference date must be between publication and snapshot dates')
    if len({r.project_id for r in records}) != len(records):
        return ToolResult(False, 'Duplicate project IDs: resolve snapshot records before netting')
    try:
        baseline, request = _mw(published_capacity), _mw(requested_capacity)
        historical = _mw(reference.capacity) if reference else None
        if request <= 0:
            return ToolResult(False, 'Requested capacity must be positive')
    except ValueError as exc:
        return ToolResult(False, str(exc))
    deduction = Decimal(0)
    through_reference = Decimal(0)
    rows = []
    for r in records:
        if r.feeder != feeder:
            continue
        if r.accounting != 'by_queue_date' and not (r.reason and r.reason.strip()):
            return ToolResult(False, f'Explicit accounting disposition needs reason: {r.project_id}')
        try:
            mw = _mw(r.capacity) if r.capacity is not None else None
        except ValueError:
            return ToolResult(False, f'Invalid explicit capacity unit or value: {r.project_id}')
        if r.accounting == 'exclude':
            disposition = 'explicitly_excluded'
        elif r.accounting == 'unresolved':
            disposition = 'unresolved'
        elif r.queue_date is None or r.queue_date > queue_snapshot_date:
            disposition = 'unresolved_date'
        elif r.queue_date < publication_date:
            disposition = 'pre_publication_not_deducted'
        elif r.queue_date == publication_date:
            disposition = 'unresolved_same_day'
        elif mw is None or mw <= 0:
            disposition = 'unresolved_capacity'
        else:
            disposition = 'post_publication_deducted'
            deduction += mw
            if reference and r.queue_date <= reference.as_of:
                through_reference += mw
        rows.append({'project_id': r.project_id, 'queue_date': r.queue_date.isoformat() if r.queue_date else None,
                     'capacity_mw': float(mw) if mw is not None else None, 'reported_status': r.status,
                     'disposition': disposition, 'source': r.source, 'reason': r.reason})
    if offset > len(rows):
        return ToolResult(False, 'Offset exceeds matching feeder record count')
    counts = dict(Counter(r['disposition'] for r in rows))
    unresolved = sum(n for k, n in counts.items() if k.startswith('unresolved'))
    net = baseline - deduction
    complete = snapshot_complete and queue_snapshot_date == review_date and unresolved == 0
    comparison = None
    if reference is not None and historical is not None:
        implied = baseline - through_reference
        comparison = {'as_of': reference.as_of.isoformat(), 'source': reference.source,
                      'recorded_interim_mw': float(historical),
                      'current_snapshot_implied_interim_mw': float(implied),
                      'implied_minus_recorded_mw': float(implied - historical),
                      'later_surviving_additions_mw': float(deduction - through_reference),
                      'recorded_interim_less_later_additions_mw': float(historical - (deduction - through_reference)),
                      'note': 'Uses current surviving rows, not a historical snapshot; reconcile any changed/withdrawn/reassigned records independently.'}
    detail = []
    for row in rows[offset:offset+limit]:
        if len(json.dumps([*detail, row], ensure_ascii=False)) > 14000:
            break
        detail.append(row)
    end = offset + len(detail)
    return {'feeder': feeder, 'publication_date': publication_date.isoformat(), 'publication_source': publication_source,
            'queue_snapshot_date': queue_snapshot_date.isoformat(), 'review_date': review_date.isoformat(),
            'publication_age_days_at_review': (review_date-publication_date).days,
            'snapshot_age_days_at_review': (review_date-queue_snapshot_date).days,
            'published_capacity_mw': float(baseline), 'post_publication_deduction_mw': float(deduction),
            'interim_arithmetic_headroom_mw': float(net), 'requested_capacity_mw': float(request),
            'interim_minus_request_mw': float(net-request),
            'request_within_arithmetic_headroom': request <= net,
            'caller_snapshot_complete': snapshot_complete, 'accounting_inputs_complete': complete,
            'matching_records': len(rows), 'other_feeder_records': len(records)-len(rows),
            'unresolved_records': unresolved, 'counts': counts, 'historical_comparison': comparison,
            'records': detail, 'next_offset': end if end < len(rows) else None,
            'note': 'Conditional arithmetic only, not confirmed or reserved hosting capacity. Verify current planning basis, queue changes, DER category and technical screens with Distribution Planning. No physical capacity or approval determination.'}
