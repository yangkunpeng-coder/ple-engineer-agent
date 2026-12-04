"""Read explicitly named literal EnergyPlus IDF objects, without running EnergyPlus."""
import re
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext,ToolResult

@tool
async def read_idf_objects(path: str, names: Annotated[list[str],Field(min_length=1,max_length=12)], context: ToolContext,
                           include_chiller_curves: bool=True) -> dict | ToolResult:
    """Extract named EnergyPlus IDF objects and optionally the three EIR chiller curve references. Preserve ordered fields (including blanks), not a complete IDD validator. Supports literal IDF records, quoted fields and comments; never executes macros or includes.

    Args:
        path: IDF dataset path in the task container, at most 8 MiB.
        names: Exact case-insensitive object names, not object types.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        include_chiller_curves: Also retrieve CAPFT, EIRFT and EIRFPLR objects referenced by Chiller:Electric:EIR records.

    Returns:
        Matched object types, names and ordered fields after the name, missing names, and field count. Duplicate matching object names are rejected rather than arbitrarily selected.
    """
    try:
        raw=await context.session.read_file(path)
        if len(raw)>8*1024*1024: raise ValueError('IDF file exceeds budget')
        text=raw.decode('utf-8-sig')
        # Lex quoted spans as literals, including any commas or semicolons in them.
        token=re.compile(r'![^\r\n]*|"[^"\r\n]*"|[;,]|[^!";,]+')
        index={}; fields=[]; chunks=[]; end=0; count=0
        for match in token.finditer(text):
            if match.start()!=end: raise ValueError('Malformed quoted IDF field')
            end=match.end(); v=match.group()
            if v.startswith('!'): chunks.append(' '); continue
            if v not in (',',';'):
                if not v.startswith('"') and re.search(r'^\s*#',v,re.M): raise ValueError('Macro directives unsupported')
                chunks.append(v);continue
            field=''.join(chunks).strip();chunks=[]
            if field.startswith('"') and field.endswith('"'):field=field[1:-1]
            fields.append(field)
            if len(fields)>500:raise ValueError('IDF field budget exceeded')
            if v==';':
                count+=1
                if count>30000 or len(fields)<2 or not fields[0]:raise ValueError('Malformed IDF or object budget exceeded')
                index.setdefault(fields[1].casefold(),[]).append(fields);fields=[]
        if end!=len(text) or fields or ''.join(chunks).strip():raise ValueError('Unterminated IDF record')
        requested=list(dict.fromkeys(n.casefold() for n in names)); result=[]; missing=[]
        for key in requested:
            matches=index.get(key,[])
            if not matches: missing.append(key); continue
            if len(matches)!=1: raise ValueError('Ambiguous IDF name: '+key)
            fields=matches[0]
            if include_chiller_curves and fields[0].casefold()=='chiller:electric:eir':
                if len(fields)<11: raise ValueError('Incomplete chiller object')
                for ref in fields[8:11]:
                    if ref.casefold() not in requested: requested.append(ref.casefold())
            result.append(dict(type=fields[0],name=fields[1],fields=fields[2:]))
        if sum(len(x['fields']) for x in result)>500 or len(str(result))>15500: raise ValueError('Result exceeds context budget; request fewer objects')
        return dict(objects=result,missing=missing)
    except (ValueError,UnicodeError) as e: return ToolResult(False,str(e))
