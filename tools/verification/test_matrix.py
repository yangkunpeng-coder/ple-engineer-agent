"""Traceable test coverage and independent limit checks from caller-transcribed records."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import json
from typing import Annotated, ClassVar, Literal
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolResult

ID=Annotated[str,Field(min_length=1,max_length=80)]
Number=Annotated[float,Field(allow_inf_nan=False,ge=-1e15,le=1e15)]
Source=Annotated[str,Field(min_length=1,max_length=240)]

class RequiredTest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    asset: ID
    test: ID
    basis: Source
    minimum: Number|None=None
    maximum: Number|None=None
    unit: ID|None=None

class TestObservation(BaseModel):
    __test__: ClassVar[bool] = False
    model_config=ConfigDict(extra='forbid')
    asset: ID
    test: ID
    source: Source
    record_date: date|None=None
    disposition: Literal['pass','fail','unknown','not_performed']
    value: Number|None=None
    unit: ID|None=None

@tool
def audit_test_matrix(required: Annotated[list[RequiredTest],Field(min_length=1,max_length=400)],
                      observations: Annotated[list[TestObservation],Field(max_length=800)],
                      as_of: date, offset: Annotated[int,Field(ge=0,le=400)]=0,
                      limit: Annotated[int,Field(ge=1,le=30)]=20) -> dict|ToolResult:
    """Compare required asset/test pairs against explicitly transcribed test records as of a stated date. Check reported disposition and numerical limits independently. Do not infer approval from a passing test, silently choose among retests, or count undated/future evidence as current. All requirements, limits, sources and asset identities must be established by the caller.

    Args:
        required: Unique required asset/test pairs with governing source, optional inclusive numeric minimum/maximum and required unit. No wildcard expansion.
        observations: Reported records with exact asset/test IDs, source citation, record date, disposition, optional measured value and unit. Use only one governing record per test after independently resolving superseded/retest records; unresolved multiple current records are ambiguous.
        as_of: Evidence cutoff in ISO YYYY-MM-DD; records after it and undated records do not establish a current pass.
        offset: Zero-based required-test detail offset for identical inputs.
        limit: Maximum detailed tests per page; full summary is independent of paging.

    Returns:
        Counts and paginated records identifying missing, ambiguous, undated, future-only, failed, unverified or supported-pass tests, including numeric comparison and evidence references. Unrequested observations are counted but not treated as required. No final engineering acceptance decision.
    """
    keys=[(r.asset,r.test) for r in required]; known=set(keys)
    if len(known)!=len(keys) or offset>len(keys): return ToolResult(False,'Duplicate required pair or invalid offset')
    groups: defaultdict[tuple[str, str], list[TestObservation]] = defaultdict(list); extras=0
    for obs in observations:
        k=(obs.asset,obs.test)
        if k in known: groups[k].append(obs)
        else: extras+=1
    rows=[]
    for r,k in zip(required,keys, strict=True):
        numeric=r.minimum is not None or r.maximum is not None
        if numeric and not r.unit: return ToolResult(False,'Numeric requirements need an explicit unit')
        if r.minimum is not None and r.maximum is not None and r.minimum>r.maximum:
            return ToolResult(False,'Minimum exceeds maximum')
        candidates=groups[k]
        current=[o for o in candidates if o.record_date is not None and o.record_date<=as_of]
        undated=sum(o.record_date is None for o in candidates)
        future=len(candidates)-len(current)-undated
        row={'asset':r.asset,'test':r.test,'basis':r.basis,'minimum':r.minimum,'maximum':r.maximum,'unit':r.unit,
             'current_records':len(current),'undated_records':undated,'future_records':future,'numeric_pass':None}
        if len(current)>1 or (current and undated): status='ambiguous'
        elif not current: status='undated' if undated else 'future_only' if future else 'missing'
        else:
            o=current[0]
            record_date = o.record_date
            if record_date is None:
                return ToolResult(False, 'Current observation lacks a record date')
            row.update(source=o.source,record_date=record_date.isoformat(),reported_disposition=o.disposition,value=o.value,observed_unit=o.unit)
            if numeric and o.value is not None and o.unit==r.unit:
                v=Decimal(str(o.value)); row['numeric_pass']=(r.minimum is None or v>=Decimal(str(r.minimum))) and (r.maximum is None or v<=Decimal(str(r.maximum)))
            if o.disposition=='fail' or row['numeric_pass'] is False: status='failed'
            elif o.disposition!='pass' or (numeric and row['numeric_pass'] is not True): status='unverified'
            else: status='supported_pass'
        row['status']=status
        rows.append(row)
    detail=[]
    for r in rows[offset:offset+limit]:
        if len(json.dumps([*detail, r],ensure_ascii=False))>14000: break
        detail.append(r)
    end=offset+len(detail)
    counts=dict(Counter(r['status'] for r in rows))
    return {'as_of':as_of.isoformat(),'required_count':len(rows),'counts':counts,'unrequested_observations':extras,
            'all_required_supported':counts.get('supported_pass',0)==len(rows),'records':detail,'next_offset':end if end<len(rows) else None,
            'note':'Only the provided test matrix is evaluated; source authority, test method, coverage and engineering release remain separate.'}
