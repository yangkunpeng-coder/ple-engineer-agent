"""Bounded UTF-8 XML record extraction, without external entities or DTDs."""
import asyncio
import json
import re
from typing import Annotated
import xml.etree.ElementTree as ET

from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext


def _local(tag):
    return tag.rsplit('}',1)[-1]


def _read(data, tag, offset, limit, max_text):
    if len(data)>4*1024*1024:
        raise ValueError('XML exceeds 4 MiB')
    text=data.decode('utf-8-sig')
    if re.search(r'<!\s*(DOCTYPE|ENTITY)\b', text, re.I):
        raise ValueError('DTD and entity declarations are forbidden')
    root=ET.fromstring(text)
    matches=[]
    for index, elem in enumerate(root.iter()):
        if index>=50000:
            raise ValueError('XML element budget exceeded')
        if elem.tag==tag or _local(elem.tag)==tag:
            matches.append(elem)
    if offset>len(matches):
        raise ValueError('Offset exceeds XML record count')
    out=[]
    def clip(s):
        return {'text':s[:max_text],'truncated':len(s)>max_text}
    for elem in matches[offset:offset+limit]:
        children=[]
        for child in list(elem)[:100]:
            children.append({'tag':child.tag,'attributes':{k:clip(v) for k,v in child.attrib.items()},
                             **clip(''.join(child.itertext()).strip())})
        record={'tag':elem.tag,'attributes':{k:clip(v) for k,v in elem.attrib.items()},
                **clip((elem.text or '').strip()), 'children':children,'children_truncated':len(elem)>100}
        if len(json.dumps([*out, record],ensure_ascii=False))>14000:
            if not out:
                raise ValueError('Record too large; reduce max_text or select a more specific tag')
            break
        out.append(record)
    end=offset+len(out)
    return {'root_tag':root.tag,'total_records':len(matches),'records':out,'next_offset':end if end<len(matches) else None,
            'note':'Direct children retain order and repeated tags; nested child content is flattened to text. Truncation flags indicate incomplete text.'}


@tool
async def read_xml_records(path: str, tag: Annotated[str,Field(min_length=1,max_length=150)],context: ToolContext,
                           offset: Annotated[int,Field(ge=0)] = 0,
                           limit: Annotated[int,Field(ge=1,le=50)] = 10,
                           max_text: Annotated[int,Field(ge=50,le=1500)] = 600) -> dict:
    """Read XML records by element tag, preserving attributes and direct child fields, for review logs, regulation exports and other structured XML. No DTD or external entity support.

    Args:
        path: UTF-8 XML file in task container, at most 4 MiB.
        tag: Exact XML tag or local name (namespace prefix not required), matched anywhere in the tree.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        offset: Record offset for the same tag and file.
        limit: Maximum records, subject to output size limit.
        max_text: Maximum characters per text or attribute value; explicit truncation flags are returned.

    Returns:
        Root tag, record count, selected records and continuation offset.
    """
    return await asyncio.to_thread(_read,await context.session.read_file(path),tag,offset,limit,max_text)
