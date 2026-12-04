"""Explicit opt-in internal workbook formulas; literal table writer remains unchanged."""
import asyncio
import io
import re
import zipfile
from typing import Annotated
from openpyxl import load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.formula.translate import Translator, TranslatorError
from openpyxl.formula.tokenizer import TokenizerError
from openpyxl.utils.cell import coordinate_to_tuple
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Address=Annotated[str,Field(pattern=r'^[A-Z]{1,3}[1-9][0-9]{0,6}$')]
class FormulaFill(BaseModel):
    model_config=ConfigDict(extra='forbid')
    start: Address
    formula: Annotated[str,Field(min_length=2,max_length=1000)]
    end_row: Annotated[int,Field(ge=1,le=50000)]|None=None

# Only same-workbook A1 references, including quoted local sheet names and ranges.
REF=re.compile(r"(?:(?P<sheet>[A-Za-z0-9_ .-]+|'(?:[^'\[\]!:]|'')+')!)?(?P<first>\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6})(?::(?P<last>\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}))?\Z",re.ASCII|re.IGNORECASE)
FUNCS={'SUM','SUMIFS','MIN','MAX','ROUND','IF','INDEX','MATCH','VLOOKUP','ABS','COUNT','COUNTIF','SUMIF','AVERAGE'}

def _validate(formula,sheet_names):
    if not formula.startswith('=') or len(formula)>1000: raise ValueError('Explicit formula must start with = and fit length budget')
    tokens=Tokenizer(formula).items
    if not tokens or len(tokens)>250: raise ValueError('Empty formula or token limit exceeded')
    for t in tokens:
        if t.type=='OPERAND':
            if t.subtype=='RANGE':
                m=REF.fullmatch(t.value)
                if not m: raise ValueError('Only internal A1 cell/range references allowed')
                name=m['sheet']
                if name is not None:
                    if name.startswith("'"): name=name[1:-1].replace("''", "'")
                    if name.casefold() not in sheet_names: raise ValueError('Referenced worksheet does not exist')
                for addr in (m['first'],m['last']):
                    if addr:
                        r,c=coordinate_to_tuple(addr.replace('$','').upper())
                        if r>50000 or c>100: raise ValueError('Reference outside supported workbook region')
            elif t.subtype not in ('NUMBER','TEXT','LOGICAL'): raise ValueError('Unsupported formula operand')
        elif t.type=='FUNC':
            if t.subtype=='OPEN' and t.value[:-1].upper() not in FUNCS: raise ValueError('Unsupported function')
        elif t.type=='OPERATOR-INFIX':
            if t.value not in ('+','-','*','/','^','=','<>','>=','<=','>','<'): raise ValueError('Unsupported operator')
        elif t.type=='OPERATOR-PREFIX':
            if t.value not in ('+','-'): raise ValueError('Unsupported prefix')
        elif t.type=='OPERATOR-POSTFIX':
            if t.value!='%': raise ValueError('Unsupported postfix')
        elif t.type not in ('PAREN','SEP','WHITE-SPACE'): raise ValueError('Unsupported formula token')
        elif t.type=='SEP' and t.subtype!='ARG': raise ValueError('Only argument separators supported')


def _edit(data,sheet,fills,overwrite):
    if len(data)>8*1024*1024: raise ValueError('Workbook exceeds 8 MiB')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist())>64*1024*1024: raise ValueError('Workbook XML exceeds 64 MiB')
    wb=load_workbook(io.BytesIO(data),data_only=False)
    try:
        if sheet not in wb.sheetnames: raise ValueError('Target sheet not found')
        ws=wb[sheet]; names={s.casefold() for s in wb.sheetnames}; changes={}
        for f in fills:
            start,col=coordinate_to_tuple(f.start); end=f.end_row or start
            if not 1<=start<=end<=50000 or col>100: raise ValueError('Fill outside allowed rows/columns')
            if len(changes)+end-start+1>10000: raise ValueError('Formula cell budget exceeded')
            _validate(f.formula,names)
            translator=Translator(f.formula,origin=f.start)
            for row in range(start,end+1):
                cell=ws.cell(row,col)
                if cell.coordinate in changes or (cell.value is not None and not overwrite): raise ValueError('Duplicate or occupied target cell; explicitly allow overwrite if intended')
                formula=translator.translate_formula(cell.coordinate)
                _validate(formula,names); changes[cell.coordinate]=formula
        for addr,f in changes.items(): ws[addr]=f
        if sum(s.max_row*s.max_column for s in wb.worksheets)>250000: raise ValueError('Workbook exceeds 250000 cell budget')
        wb.calculation.fullCalcOnLoad=True
        wb.calculation.forceFullCalc=True
        out=io.BytesIO();wb.save(out)
        return out.getvalue(),len(changes)
    finally: wb.close()

@tool
async def write_xlsx_formulas(base_path:str,path:str,sheet:Annotated[str,Field(min_length=1,max_length=31)],
                              fills:Annotated[list[FormulaFill],Field(min_length=1,max_length=100)],context:ToolContext,
                              overwrite:bool=False)->dict|ToolResult:
    """Write explicit ordinary Excel formulas into an existing workbook, optionally filling each formula down with translated relative references. Supports a small allowlist of arithmetic and common lookup/aggregate functions with internal A1 references only. No external workbook links, volatile functions, macros, or evaluation. Existing workbook formatting is retained where openpyxl supports it. This is an explicit opt-in separate from literal table writing.

    Args:
        base_path: Source XLSX in task container; may equal destination.
        path: Destination XLSX in task container.
        sheet: Existing worksheet name.
        fills: Formula start cell (uppercase A1), expression beginning with =, and optional inclusive end row. Absolute references remain fixed while relative references translate. Maximum 10000 written cells.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        overwrite: Explicit permission to replace populated target cells; otherwise occupied cells cause rejection.

    Returns:
        Destination, sheet, formula count and bytes written; formulas remain live but are not evaluated or checked for circularity or semantic correctness. Validation failures do not write destination.
    """
    if not base_path.lower().endswith('.xlsx') or not path.lower().endswith('.xlsx'): return ToolResult(False,'Use XLSX paths')
    try: data,count=await asyncio.to_thread(_edit,await context.session.read_file(base_path),sheet,fills,overwrite)
    except (ValueError,TypeError,zipfile.BadZipFile,TokenizerError,TranslatorError) as exc: return ToolResult(False,str(exc))
    size=await context.session.write_file(path,data)
    return dict(path=path,sheet=sheet,formula_cells=count,bytes_written=size,calculated=False)
