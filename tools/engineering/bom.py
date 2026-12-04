"""Calculate bill-of-materials attribution and procurement with explicit assemblies."""
import asyncio
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING, localcontext
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.data.tabular import _csv_text

Key = Annotated[str,Field(min_length=1,max_length=100)]
Quantity = Annotated[int,Field(ge=1,le=100_000_000)]
Money = Annotated[Decimal,Field(ge=0,le=Decimal('1000000000'),max_digits=15,decimal_places=6,allow_inf_nan=False)]


class Model(BaseModel):
    model_config=ConfigDict(extra='forbid')


class PriceBand(Model):
    minimum: Quantity = Field(description='Inclusive lower required-quantity threshold')
    unit_price: Money = Field(description='Unit rate for quantities from this threshold to the next; decimal string recommended')


class CatalogItem(Model):
    item: Key = Field(description='Unique catalogue item ID')
    description: str = Field(max_length=300,description='Item description')
    unit: Key = Field(description='Unit of measure')
    carton: Quantity = Field(description='Purchase pack size in units')
    bands: list[PriceBand] = Field(min_length=1,max_length=30,description='Required-quantity price breaks, starting at 1')


class AssemblyPart(Model):
    item: Key = Field(description='Catalogue item ID')
    multiplicity: Quantity = Field(description='Number of units required per assembled device')


class AssemblyGroup(Model):
    type_mark: Key = Field(description='Device or assembly type identifier')
    condition: Key = Field(description='Installation or configuration condition identifier')
    count: Annotated[int,Field(ge=0,le=100_000_000)] = Field(description='Number of devices of this type and condition')
    parts: list[AssemblyPart] = Field(min_length=1,max_length=100,description='One caller-selected assembly, with unique part IDs and multiplicities')


_COLUMNS=['line_item','description','for_type_mark','condition','quantity','unit','unit_price','extended_price']


def _bom(groups,catalog,spare_percent,purchase_mark,purchase_condition):
    items={i.item:i for i in catalog}
    if len(items)!=len(catalog): raise ValueError('Duplicate catalogue item IDs')
    bands={}
    for item in catalog:
        ordered=sorted(item.bands,key=lambda b:b.minimum)
        if ordered[0].minimum!=1 or len({b.minimum for b in ordered})!=len(ordered):
            raise ValueError(f'Price bands for {item.item} must start at 1 and have unique thresholds')
        bands[item.item]=ordered
    required=defaultdict(int); attributes=[]; pairs=set()
    for g in groups:
        key=(g.type_mark,g.condition)
        if key in pairs or g.type_mark==purchase_mark:
            raise ValueError('Duplicate assembly group or reserved purchase type mark')
        pairs.add(key)
        if len({p.item for p in g.parts})!=len(g.parts):
            raise ValueError(f'Duplicate part in assembly {g.type_mark}/{g.condition}')
        for p in g.parts:
            if p.item not in items: raise ValueError(f'Unknown catalogue item {p.item}')
            if g.count:
                qty=g.count*p.multiplicity
                required[p.item]+=qty; attributes.append((p.item,g.type_mark,g.condition,qty))
    with localcontext() as ctx:
        ctx.prec=60
        rate={k:next(b.unit_price for b in reversed(bands[k]) if q>=b.minimum) for k,q in required.items()}
        bought={k:int((Decimal(q)*(1+spare_percent/100)/items[k].carton).to_integral_value(rounding=ROUND_CEILING))*items[k].carton for k,q in required.items()}
        basket=sum((q*rate[k] for k,q in required.items()),Decimal(0))
        procurement=sum((bought[k]*rate[k] for k in required),Decimal(0))
        def row(k,mark,condition,q):
            return [k,items[k].description,mark,condition,q,items[k].unit,format(rate[k],'f'),format(q*rate[k],'f')]
        rows=[row(k,m,c,q) for k,m,c,q in sorted(attributes)]
        rows.extend(row(k,purchase_mark,purchase_condition,bought[k]) for k in sorted(required))
        summary=[{'item':k,'required':required[k],'purchased':bought[k],'unit_price':format(rate[k],'f')} for k in sorted(required)]
        return rows,summary,format(basket,'f'),format(procurement,'f')


@tool
async def calculate_assembly_bom(groups: Annotated[list[AssemblyGroup],Field(min_length=1,max_length=1000)],
                                 catalog: Annotated[list[CatalogItem],Field(min_length=1,max_length=1000)],
                                 context: ToolContext,
                                 spare_percent: Annotated[Decimal,Field(ge=0,le=1000,max_digits=8,decimal_places=4,allow_inf_nan=False)] = Decimal('0'),
                                 purchase_mark: Key = '(PURCHASE)', purchase_condition: Key = '(STOCK)',
                                 output_csv: str | None = None,
                                 offset: Annotated[int,Field(ge=0)] = 0,
                                 limit: Annotated[int,Field(ge=1,le=30)] = 20) -> dict | ToolResult:
    """Calculate required parts per assembly type/condition, select each item's price band using its total REQUIRED quantity, and calculate purchased units with spare stock and whole-carton rounding. Separates attributed work cost from procurement value. Caller must determine compliant assemblies and price bands from actual documents; does not select or validate engineering assemblies.

    Args:
        groups: Unique type/condition groups with device counts and explicitly selected part IDs and multiplicities.
        catalog: Catalogue items, units, carton sizes and price bands with inclusive minimum thresholds starting at 1.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        spare_percent: Extra procurement percentage, e.g. "5" for five percent, not a fraction.
        purchase_mark: Reserved type mark identifying procurement rows.
        purchase_condition: Condition label for procurement rows.
        output_csv: Optional destination CSV task path; writes every attribution and purchase row.
        offset: Offset into sorted item summaries and BOM row preview.
        limit: Maximum records per preview list.

    Returns:
        Required and purchased quantities, exact decimal unit/extended prices, basket total excluding spares/cartons and procurement value at the same required-quantity rates, optional BOM CSV and pagination offsets.
    """
    if output_csv and not output_csv.lower().endswith('.csv'):
        return ToolResult(False,'Destination must end in .csv')
    if sum(len(g.parts) for g in groups)>10000:
        return ToolResult(False,'Too many assembly attribution rows; limit to 10000')
    try:
        rows,summary,basket,procurement=await asyncio.to_thread(_bom,groups,catalog,spare_percent,purchase_mark,purchase_condition)
    except ValueError as exc:
        return ToolResult(False,str(exc))
    if output_csv:
        await context.session.write_file(output_csv,await asyncio.to_thread(_csv_text,_COLUMNS,rows))
    page=rows[offset:offset+limit]; items=summary[offset:offset+limit]
    # Item descriptions can be long. Limit preview without dropping records from CSV.
    while sum(len(str(r)) for r in page)>6500: page.pop()
    return {'basket_total':basket,'procurement_value_at_required_rates':procurement,'item_count':len(summary),'row_count':len(rows),
            'columns':_COLUMNS,'rows':page,'items':items,'next_row_offset':offset+len(page) if offset+len(page)<len(rows) else None,
            'next_item_offset':offset+len(items) if offset+len(items)<len(summary) else None,'output_csv':output_csv,
            'note':'No engineering compliance or assembly optimization is inferred; unused catalogue items omitted.'}
