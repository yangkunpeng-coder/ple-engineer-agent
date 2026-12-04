"""Generate a plain, auditable CAD schedule directly from CSV."""
import asyncio
import csv
import io
from typing import Annotated
from ezdxf.filemanagement import new
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


def _build(raw,title,project,sheet,notes,height):
    if len(raw)>1024*1024:raise ValueError('CSV exceeds 1 MiB')
    rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True))
    if not 2<=len(rows)<=501 or not 1<=len(rows[0])<=60:raise ValueError('Expected header, 1–500 data rows, at most 60 columns')
    cols=len(rows[0])
    if len(set(rows[0]))!=cols or any(not h.strip() for h in rows[0]) or any(len(r)!=cols for r in rows):raise ValueError('Invalid header or inconsistent CSV row width')
    if any(len(c)>250 or any(ord(x)<32 for x in c) for r in rows for c in r):raise ValueError('Cells must be single-line, <=250 characters')
    for s in [title,project,sheet,*notes]:
        if any(ord(x)<32 for x in s):raise ValueError('Title and notes must be single-line')
    doc=new('R2010');doc.units=4
    for layer,color in [('SCHEDULE-TEXT',7),('SCHEDULE-GRID',8),('TITLE',7)]:doc.layers.new(layer,dxfattribs={'color':color})
    m=doc.modelspace(); h=height; row_h=2*h; padding=h
    # Single TEXT per row preserves field order and makes machine extraction straightforward.
    widths=[max(len(r[j]) for r in rows) for j in range(cols)]
    def line(row):return ' | '.join(c.ljust(w) for c,w in zip(row,widths, strict=True)).rstrip()
    lines=[line(r) for r in rows]
    if max(map(len,lines))>6000:raise ValueError('Schedule row exceeds 6000 characters')
    style=doc.styles.new('ScheduleMono',dxfattribs={'font':'DejaVuSansMono.ttf'})
    def text(s,x,y,hh,layer,mono=False):
        m.add_text(s,dxfattribs={'height':hh,'insert':(x,y),'layer':layer,'style':style.dxf.name if mono else 'Standard'})
    text(title,padding,4*h,1.5*h,'TITLE');text(f'PROJECT {project}   SHEET {sheet}',padding,2*h,h,'TITLE')
    for i,s in enumerate(lines):text(s,padding,-i*row_h,h,'SCHEDULE-TEXT',True)
    width=max(len(lines[0])*h*.85+2*padding, max(len(s) for s in [title,project+' '+sheet,*notes])*h*1.5+2*padding)
    for i in range(len(lines)+1):
        y=h-i*row_h;m.add_line((0,y),(width,y),dxfattribs={'layer':'SCHEDULE-GRID'})
    for x in (0,width):m.add_line((x,h),(x,h-len(lines)*row_h),dxfattribs={'layer':'SCHEDULE-GRID'})
    for j,s in enumerate(notes):text(s,padding,-(len(lines)+j+1)*row_h,h,'TITLE')
    out=io.StringIO();doc.write(out);result=out.getvalue()
    if len(result.encode('utf-8'))>5*1024*1024:raise ValueError('DXF exceeds 5 MiB')
    return result,len(rows)-1,cols

@tool
async def write_dxf_schedule(csv_path: str, output_path: str, title: Annotated[str,Field(min_length=1,max_length=160)],
                             project: Annotated[str,Field(min_length=1,max_length=80)],
                             sheet: Annotated[str,Field(min_length=1,max_length=80)], context: ToolContext,
                             notes: Annotated[list[Annotated[str,Field(max_length=250)]],Field(max_length=30)] = [],
                             text_height_mm: Annotated[float,Field(ge=.5,le=20,allow_inf_nan=False)] = 2.5) -> dict | ToolResult:
    """Generate a simple DXF model-space contract schedule from a CSV, preserving column order and one TEXT entity per row. Includes title/project/sheet identification, horizontal row rules and optional abbreviation notes. No drawing template, paper-space viewport or plotting certification; caller reviews fit and applicable drawing standards.

    Args:
        csv_path: Task CSV path, UTF-8, header and 1–500 data rows, 60 columns maximum, 1 MiB input. Cells must be single-line and <=250 characters.
        output_path: Distinct destination task DXF path, overwrites only after validation and generation.
        title: Drawing title.
        project: Project identifier.
        sheet: Sheet identifier.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        notes: Optional abbreviation legend or notes below schedule, up to 30 single lines.
        text_height_mm: Model-space text height in millimetres; drawing units mm. Table width follows contents.

    Returns:
        Destination, data row and column count, bytes written. Uses existing ezdxf dependency; inspect generated sheet before issue.
    """
    try:
        if csv_path==output_path or not output_path.lower().endswith('.dxf'):raise ValueError('Distinct DXF destination required')
        raw=await context.session.read_file(csv_path)
        result,rows,cols=await asyncio.to_thread(_build,raw,title,project,sheet,notes,text_height_mm)
        size=await context.session.write_file(output_path,result)
        return dict(path=output_path,rows=rows,columns=cols,bytes_written=size)
    except (ValueError,UnicodeError,csv.Error) as e:return ToolResult(False,str(e)[:500])
