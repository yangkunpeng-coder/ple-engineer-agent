"""Bounded decimal arithmetic for quantity takeoff, estimate review and bond totals."""
import re
import json
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP, localcontext
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

Key = Annotated[str, Field(min_length=1, max_length=80)]
Evidence = Annotated[str, Field(min_length=1, max_length=240)]
Number = Annotated[Decimal, Field(ge=0, le=Decimal('1000000000000'), max_digits=19, decimal_places=6, allow_inf_nan=False)]
Rate = Annotated[Decimal, Field(ge=0, le=Decimal('1000'), max_digits=10, decimal_places=6, allow_inf_nan=False)]
Station = Annotated[str, Field(min_length=1, max_length=32)]


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Reach(Model):
    reach_id: Key = Field(description='Unique reach ID; do not count the same physical reach twice')
    group: Key = Field(description='Quantity takeoff group, e.g. material and diameter')
    source: Evidence = Field(description='Drawing sheet or schedule reference')
    alignment: Key | None = Field(default=None, description='Alignment ID; required for station-based length')
    start: Station | None = Field(default=None, description='Start station, plain distance or major+minor notation')
    end: Station | None = Field(default=None, description='End station on same alignment, no station equations')
    measured_length: Number | None = Field(default=None, description='Published reach length in common units; may be supplied alongside stations for comparison')


def _station(text, interval):
    m = re.fullmatch(r'(\d{1,10})\+(\d{1,10}(?:\.\d{1,6})?)', text.strip())
    if m:
        major, minor = map(Decimal, m.groups())
        if minor >= interval:
            raise ValueError('Station minor part must be below station interval')
        return major * interval + minor
    if re.fullmatch(r'\d{1,12}(?:\.\d{1,6})?', text.strip()):
        return Decimal(text.strip())
    raise ValueError('Invalid station notation')


def _str(n):
    return format(n, 'f')


def _ceil(n, step):
    return (n / step).to_integral_value(rounding=ROUND_CEILING) * step


def _error(message):
    return ToolResult(False, message)


def _paged(result, rows, key, offset, limit):
    """Keep the serialized result under the existing 20k-character Harness clip."""
    result[key] = []
    result['next_offset'] = None
    result['details_truncated'] = bool(rows)
    if len(json.dumps(result, ensure_ascii=False)) > 18000:
        return _error('Summary exceeds output budget; reduce groups or shorten IDs')
    for row in rows[offset:offset+limit]:
        result[key].append(row)
        if len(json.dumps(result, ensure_ascii=False)) > 17900:
            result[key].pop()
            if not result[key]:
                return _error('One detail exceeds output budget; shorten evidence references')
            break
    end = offset + len(result[key])
    result['next_offset'] = end if limit and end < len(rows) else None
    result['details_truncated'] = offset > 0 or end < len(rows)
    return result


@tool
def summarize_reach_lengths(
    reaches: Annotated[list[Reach], Field(min_length=1, max_length=500)],
    station_interval: Number = Decimal('100'),
    round_increment: Number = Decimal('1'),
    rounding: Literal['group', 'reach', 'none'] = 'group',
    length_source: Literal['measured', 'station'] = 'measured',
    tolerance: Number = Decimal('0.01'),
    detail_limit: Annotated[int, Field(ge=0, le=100)] = 30,
    detail_offset: Annotated[int, Field(ge=0, le=500)] = 0,
) -> dict | ToolResult:
    """Group pipe or other linear takeoff lengths with explicit stationing and ceiling policy. Detect overlapping station ranges on the same alignment and compare measured lengths to station differences. No automatic drawing interpretation, station equations or unit conversion.

    Args:
        reaches: Unique reaches with takeoff group, evidence and measured length or complete same-alignment station pair.
        station_interval: Major station interval in common length units, e.g. 100 for US feet.
        round_increment: Positive length increment for ceiling, e.g. 1 foot.
        rounding: Group ceilings the summed unrounded lengths; reach ceilings each length before summing; none preserves raw lengths.
        length_source: Prefer measured or station lengths where both supplied; otherwise use the only supplied source.
        tolerance: Maximum absolute measured-versus-station difference before flagging, in common units.
        detail_limit: Maximum reach details to return; group totals and discrepancy counts always cover all inputs.
        detail_offset: Zero-based reach detail offset; continue at next_offset when returned.

    Returns:
        Raw and payable group lengths as decimal strings, discrepancy counts, total lengths and bounded reach evidence. Overlapping ranges or invalid station inputs are rejected, not silently counted.
    """
    if station_interval <= 0 or round_increment <= 0:
        return _error('Station interval and rounding increment must be positive')
    if len({r.reach_id for r in reaches}) != len(reaches):
        return _error('Duplicate reach ID')
    if len({r.group for r in reaches}) > 50:
        return _error('Maximum 50 takeoff groups per call')
    groups = defaultdict(lambda: [Decimal(0), Decimal(0), 0])
    intervals = defaultdict(list)
    details = []
    differences = 0
    with localcontext() as ctx:
        ctx.prec = 60
        for r in reaches:
            station_length = None
            if r.start is not None or r.end is not None:
                if r.start is None or r.end is None or not r.alignment:
                    return _error(f'Incomplete station pair: {r.reach_id}')
                try:
                    a, b = sorted((_station(r.start, station_interval), _station(r.end, station_interval)))
                except ValueError as exc:
                    return _error(f'{r.reach_id}: {exc}')
                station_length = b - a
                if station_length <= 0:
                    return _error(f'Zero station length: {r.reach_id}')
                intervals[r.alignment].append((a, b, r.reach_id))
            chosen = r.measured_length if length_source == 'measured' else station_length
            if chosen is None:
                chosen = station_length if length_source == 'measured' else r.measured_length
            if chosen is None or chosen <= 0 or (r.measured_length is not None and r.measured_length <= 0):
                return _error(f'Missing or nonpositive reach length: {r.reach_id}')
            difference = None if station_length is None or r.measured_length is None else r.measured_length - station_length
            flag = difference is not None and abs(difference) > tolerance
            differences += int(flag)
            payable = _ceil(chosen, round_increment) if rounding == 'reach' else chosen
            group = groups[r.group]
            group[0] += chosen
            group[1] += payable
            group[2] += 1
            details.append(dict(reach_id=r.reach_id, group=r.group, source=r.source,
                                length=_str(chosen), station_length=None if station_length is None else _str(station_length),
                                measured_minus_station=None if difference is None else _str(difference), discrepancy=flag))
        for ranges in intervals.values():
            previous = None
            for a, b, rid in sorted(ranges):
                if previous is not None and a < previous:
                    return _error(f'Overlapping station ranges on same alignment at {rid}')
                previous = b
        result = []
        raw_total = payable_total = Decimal(0)
        for name, (raw, payable, count) in sorted(groups.items()):
            if rounding == 'group':
                payable = _ceil(raw, round_increment)
            raw_total += raw
            payable_total += payable
            result.append(dict(group=name, raw_length=_str(raw), payable_length=_str(payable), reach_count=count))
        return _paged(dict(groups=result, raw_total=_str(raw_total), payable_total=_str(payable_total),
                           discrepancy_count=differences, rounding=rounding), details, "reach_details", detail_offset, detail_limit)


class ScheduleRate(Model):
    code: Key = Field(description='Unique schedule item ID')
    unit: Key = Field(description='Published unit, no implicit unit conversion')
    kind: Literal['fixed', 'actual'] = Field(description='Fixed numeric schedule rate or Actual carried amount')
    unit_price: Number | None = Field(default=None, description='Fixed rate only; null for Actual')
    source: Evidence = Field(description='Schedule edition, item or page evidence')


class OriginalItem(Model):
    item: Key = Field(description='Original unique estimate row ID')
    unit: Key = Field(description='Original quantity unit')
    quantity: Number = Field(description='Original quantity')
    unit_price: Number = Field(description='Original unit price')
    carried_amount: Number | None = Field(default=None, description='Published extended amount if known; overrides computed original amount and is reported explicitly')


class RevisedItem(Model):
    schedule_code: Key | None = Field(description='Explicit caller-selected schedule item ID, or null only when no matching rate exists')
    unit: Key = Field(description='Corrected quantity unit')
    quantity: Number | None = Field(default=None, description='Evidence-based corrected quantity; null retains original quantity only for one-to-one same-unit lines')
    source: Evidence = Field(description='Plan sheet or reason for retaining original quantity; include description or mismatch reason')


class EstimateGroup(Model):
    group_id: Key = Field(description='Unique reconciliation group ID')
    original: OriginalItem | None = Field(description='Original row or null for new omitted scope')
    revised: list[RevisedItem] = Field(min_length=1, max_length=12, description='One or more corrected components; explicit split allowed for fixed rates only')


def _amount(q, p, rounding):
    n = q*p
    if rounding == 'exact':
        return n
    return n.quantize(Decimal('1') if rounding == 'dollar' else Decimal('.01'), rounding=ROUND_HALF_UP)


@tool
def reconcile_estimate_items(
    groups: Annotated[list[EstimateGroup], Field(min_length=1, max_length=100)],
    schedule: Annotated[list[ScheduleRate], Field(max_length=200)],
    extension_rounding: Literal['exact', 'cent', 'dollar'] = 'exact',
    expected_original_subtotal: Number | None = None,
    detail_offset: Annotated[int, Field(ge=0, le=100)] = 0,
    detail_limit: Annotated[int, Field(ge=0, le=30)] = 15,
) -> dict | ToolResult:
    """Reconcile caller-matched estimate rows against a published rate schedule. Retain original carried amount for Actual or unmatched existing items; include omitted scope at known rates. No automatic matching, unit conversion, approval, or inference of missing quantities. All amounts use one currency.

    Args:
        groups: Every original row in the scoped subtotal exactly once, plus omitted items. Split an existing row into multiple fixed-rate revised components when required.
        schedule: Caller-extracted schedule rows with unique codes, units, fixed rates or Actual designation and evidence.
        extension_rounding: Round each computed line half-up to cents or dollars, or preserve exact products. Explicit carried amounts are always retained as provided.
        expected_original_subtotal: Optional original scope total to check for incomplete or duplicate baseline coverage.
        detail_offset: Zero-based group detail offset for paging; all totals always use the entire input.
        detail_limit: Maximum groups returned with audit details, 0 for totals only.

    Returns:
        Original and revised priced subtotal, exact delta, change and unresolved counts, completeness indicators, and paged original/revised quantities, rates, amounts and evidence. New Actual or unmatched items without a carried amount remain unpriced; the subtotal is provisional.
    """
    rates = {r.code:r for r in schedule}
    originals = [g.original.item for g in groups if g.original is not None]
    if len(rates)!=len(schedule) or len(set(originals))!=len(originals) or len({g.group_id for g in groups})!=len(groups):
        return _error('Duplicate schedule, original row or reconciliation group ID')
    if sum(len(g.revised) for g in groups)>300:
        return _error('Maximum 300 revised components per call')
    for rate in schedule:
        if (rate.kind == 'fixed') != (rate.unit_price is not None):
            return _error(f'Rate kind/price mismatch: {rate.code}')
    old_total = new_total = Decimal(0)
    changes = unmatched = actual = unpriced = 0
    details = []
    with localcontext() as ctx:
        ctx.prec = 60
        for g in groups:
            orig = g.original
            old = Decimal(0) if orig is None else (orig.carried_amount if orig.carried_amount is not None else _amount(orig.quantity,orig.unit_price,extension_rounding))
            new = Decimal(0)
            components = []
            changed = orig is None or len(g.revised)!=1
            for item in g.revised:
                rate = rates.get(item.schedule_code) if item.schedule_code is not None else None
                if item.schedule_code is not None and rate is None:
                    return _error(f'Unknown schedule code: {item.schedule_code}; use null only after reviewing schedule')
                if rate is not None and item.unit != rate.unit:
                    return _error(f'Unit mismatch: {g.group_id}/{rate.code}')
                qty = item.quantity
                if qty is None:
                    if orig is None or len(g.revised)!=1 or orig.unit!=item.unit:
                        return _error(f'Explicit quantity required: {g.group_id}')
                    qty = orig.quantity
                kind = rate.kind if rate else 'unmatched'
                price = rate.unit_price if rate else None
                if kind == 'fixed':
                    amount = _amount(qty,price,extension_rounding)
                else:
                    if len(g.revised)!=1:
                        return _error(f'Cannot allocate carried amount across a split with unresolved/Actual pricing: {g.group_id}')
                    if kind == 'actual': actual += 1
                    else: unmatched += 1
                    amount = old if orig is not None else None
                    if amount is None: unpriced += 1
                if amount is not None: new += amount
                changed |= (orig is not None and (qty!=orig.quantity or item.unit!=orig.unit or (kind=='fixed' and price!=orig.unit_price)))
                components.append(dict(schedule_code=item.schedule_code,unit=item.unit,quantity=_str(qty),
                                       pricing=kind,unit_price=None if price is None else _str(price),
                                       amount=None if amount is None else _str(amount),
                                       carried_amount_retained=kind!='fixed' and orig is not None,
                                       plan_source=item.source,schedule_source=None if rate is None else rate.source))
            changed |= old!=new
            changes += int(changed)
            old_total += old
            new_total += new
            details.append(dict(group_id=g.group_id,original=None if orig is None else dict(item=orig.item,unit=orig.unit,
                                quantity=_str(orig.quantity),unit_price=_str(orig.unit_price),amount=_str(old)),
                                revised=components,old_amount=_str(old),new_priced_amount=_str(new),delta=_str(new-old),changed=changed))
        baseline_matches=None if expected_original_subtotal is None else old_total==expected_original_subtotal
        return _paged(dict(original_subtotal=_str(old_total),revised_priced_subtotal=_str(new_total),delta=_str(new_total-old_total),
                           baseline_matches=baseline_matches,change_group_count=changes,unmatched_count=unmatched,actual_count=actual,
                           unpriced_new_count=unpriced,provisional=bool(unmatched or unpriced or baseline_matches is not True),
                           group_count=len(groups)), details, "details", detail_offset, detail_limit)


class Allowance(Model):
    name: Key = Field(description='Unique allowance ID')
    mode: Literal['fixed', 'percent', 'excluded'] = Field(description='Agreed fixed amount, percentage of construction subtotal, or expressly excluded')
    amount: Number | None = Field(default=None, description='Fixed amount only')
    percent: Rate | None = Field(default=None, description='Percentage points, e.g. 5 for 5%; percent mode only')
    source: Evidence = Field(description='Authority for applicable allowance or exclusion')


@tool
def calculate_revised_bond(
    original_construction_subtotal: Number,
    original_scope_subtotal: Number,
    revised_scope_subtotal: Number,
    allowances: Annotated[list[Allowance], Field(max_length=30)],
    rounding_increment: Number = Decimal('1000'),
    reported_original_bond: Number | None = None,
) -> dict | ToolResult:
    """Replace one scope subtotal in an unrounded construction total, apply explicitly supplied allowances, and ceiling-round the final bond. No default schedule percentages; fixed and owner-carried/excluded allowances are not automatically converted to percentages.

    Args:
        original_construction_subtotal: Original unrounded construction subtotal, excluding allowances.
        original_scope_subtotal: Original unrounded subtotal of the single scope being replaced.
        revised_scope_subtotal: Revised priced subtotal of the same scope; caller must disclose unresolved pricing separately.
        allowances: Complete applicable allowance list, including documented fixed sums, percentages of construction subtotal, or excluded items. Empty means none.
        rounding_increment: Positive currency increment for ceiling rounding; exact multiples remain unchanged.
        reported_original_bond: Optional published original rounded bond, used only for independent baseline check.

    Returns:
        Original and revised construction and allowance totals, unrounded and rounded bonds, differences, allowance evidence and optional baseline match. Does not establish applicability of allowances or approve bond.
    """
    if rounding_increment<=0 or original_scope_subtotal>original_construction_subtotal:
        return _error('Invalid scope subtotal or rounding increment')
    if len({a.name for a in allowances})!=len(allowances):
        return _error('Duplicate allowance ID')
    for a in allowances:
        if (a.mode=='fixed') != (a.amount is not None) or (a.mode=='percent') != (a.percent is not None):
            return _error(f'Allowance amount/percentage does not match mode: {a.name}')
    with localcontext() as ctx:
        ctx.prec=60
        revised=original_construction_subtotal-original_scope_subtotal+revised_scope_subtotal
        def totals(construction):
            vals: list[Decimal] = []
            for a in allowances:
                if a.mode == 'fixed' and a.amount is not None:
                    vals.append(a.amount)
                elif a.mode == 'percent' and a.percent is not None:
                    vals.append(construction*a.percent/100)
                else:
                    vals.append(Decimal(0))
            allowance_total=sum(vals,Decimal(0))
            unrounded=construction+allowance_total
            return vals,allowance_total,unrounded,_ceil(unrounded,rounding_increment)
        ov,oa,ou,ob=totals(original_construction_subtotal)
        nv,na,nu,nb=totals(revised)
        result = dict(original_construction_subtotal=_str(original_construction_subtotal),revised_construction_subtotal=_str(revised),
                    original_allowance_total=_str(oa),revised_allowance_total=_str(na),original_unrounded_bond=_str(ou),revised_unrounded_bond=_str(nu),
                    original_rounded_bond=_str(ob),revised_rounded_bond=_str(nb),unrounded_delta=_str(nu-ou),rounded_delta=_str(nb-ob),
                    baseline_matches=None if reported_original_bond is None else ob==reported_original_bond,
                    allowances=[dict(name=a.name,mode=a.mode,source=a.source,original_amount=_str(x),revised_amount=_str(y)) for a,x,y in zip(allowances,ov,nv, strict=True)])
        if len(json.dumps(result, ensure_ascii=False)) > 18000:
            return _error('Allowance evidence exceeds output budget; shorten references')
        return result
