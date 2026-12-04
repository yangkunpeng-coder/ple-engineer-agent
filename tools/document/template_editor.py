"""Conservative body-paragraph edits of existing DOCX templates."""
import asyncio
import hashlib
import io
import posixpath
from typing import Annotated, Literal
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


class ParagraphEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    block: int = Field(ge=1, le=10000, description='One-based top-level body block from read_docx_blocks, not paragraph-only index')
    expected_text: str = Field(max_length=16000, description='Exact full original paragraph text, including tabs and newlines')
    mode: Literal['replace', 'append'] = Field(description='Replace full paragraph or one unique substring, or append a new plain run')
    text: str = Field(max_length=16000, description='Replacement or appended content; newlines produce line breaks in same paragraph')
    target: str | None = Field(default=None, min_length=1, max_length=16000, description='Optional unique substring for replace; omit to replace entire paragraph; invalid for append')


def _simple(p):
    # Reject unsupported fields, hyperlinks, tracked changes, bookmarks, drawings, etc.
    if any(c.tag not in {qn('w:pPr'), qn('w:r')} for c in p._p):
        return False
    for r in p.runs:
        if any(c.tag not in {qn('w:rPr'), qn('w:t'), qn('w:tab'), qn('w:br'), qn('w:cr')} for c in r._r):
            return False
        if any(c.tag == qn('w:br') and c.get(qn('w:type')) not in (None, 'textWrapping') for c in r._r):
            return False
    return p.text == ''.join(r.text for r in p.runs)


def _apply(data, edits, expected_sha256):
    if len(data) > 8*1024*1024:
        raise ValueError('Template exceeds 8 MiB compressed input limit')
    digest = hashlib.sha256(data).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256.lower():
        raise ValueError('Template SHA-256 mismatch')
    with ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        if len(infos)>2000 or sum(i.file_size for i in infos)>48*1024*1024:
            raise ValueError('Template exceeds ZIP expansion budget')
    doc = Document(io.BytesIO(data))
    blocks = list(doc.iter_inner_content())
    if len(blocks)>10000:
        raise ValueError('Template exceeds body block budget')
    if len({e.block for e in edits})!=len(edits):
        raise ValueError('Only one edit per original block per call')
    for e in edits:
        if e.block>len(blocks) or not isinstance(blocks[e.block-1], Paragraph):
            raise ValueError(f'Block {e.block} is not a top-level paragraph')
        p=blocks[e.block-1]
        if p.text!=e.expected_text:
            raise ValueError(f'Block {e.block} original text mismatch')
        if not _simple(p):
            raise ValueError(f'Block {e.block} contains unsupported rich content')
        if e.mode=='append':
            if e.target is not None:
                raise ValueError('Append mode cannot specify target')
            run=p.add_run(e.text); run.bold=False; run.italic=False
            continue
        target=e.expected_text if e.target is None else e.target
        if not target:
            if p.text:
                raise ValueError('Empty target in nonempty paragraph')
            if p.runs:
                p.runs[0].text=e.text
            else:
                p.add_run(e.text)
            continue
        start=p.text.find(target)
        if start<0 or p.text.find(target,start+1)>=0:
            raise ValueError(f'Block {e.block} target missing or not unique')
        end=start+len(target); pos=0; inserted=False
        for run in p.runs:
            s=run.text; stop=pos+len(s)
            if pos<end and stop>start:
                left=max(0,start-pos); right=min(len(s),end-pos)
                replacement=e.text if not inserted else ''
                run.text=s[:left]+replacement+s[right:]
                inserted=True
            pos=stop
    buf=io.BytesIO();doc.save(buf)
    output=buf.getvalue()
    if len(output)>8*1024*1024:
        raise ValueError('Output exceeds 8 MiB limit')
    return output,digest,len(blocks)


@tool
async def edit_docx_template(template_path: str, output_path: str,
                             edits: Annotated[list[ParagraphEdit], Field(min_length=1, max_length=100)],
                             context: ToolContext,
                             expected_sha256: Annotated[str, Field(pattern=r'^[0-9a-fA-F]{64}$')] | None = None) -> dict | ToolResult:
    """Fill or revise simple top-level Word template paragraphs by exact original text and block index from read_docx_blocks. Preserve the original document, paragraph styles, layout, untouched runs, headers, footers and tables; replacements inherit the first affected run's formatting. Reject edited rich-content paragraphs rather than destroying fields or drawings. Does not render, sign or certify documents.

    Args:
        template_path: Existing .docx template path in task container; not an Agent-local path.
        output_path: Separate destination .docx path in task container; parent must exist. Existing destination overwritten only after all edits validate.
        edits: At most one edit per original block; exact expected full text required. Append preserves labels; replace target must be unique. Newlines become line breaks, not new body blocks. No table or header edits.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        expected_sha256: Optional hash of source bytes to guard against changed template.

    Returns:
        Destination path, source and output SHA-256, byte count, edited block count and unchanged total body block count. All edits validated before write; no visual layout verification.
    """
    if not template_path.lower().endswith('.docx') or not output_path.lower().endswith('.docx'):
        return ToolResult(False,'Both paths must end in .docx')
    if posixpath.normpath(template_path)==posixpath.normpath(output_path):
        return ToolResult(False,'Use a separate output path; preserve the original template')
    if sum(len(e.text)+len(e.expected_text)+len(e.target or '') for e in edits)>150000:
        return ToolResult(False,'Combined edit text exceeds 150000 characters')
    try:
        data, digest, count = await asyncio.to_thread(_apply, await context.session.read_file(template_path), edits, expected_sha256)
    except ValueError as exc:
        return ToolResult(False,str(exc))
    size=await context.session.write_file(output_path,data)
    return dict(path=output_path, bytes_written=size, source_sha256=digest, output_sha256=hashlib.sha256(data).hexdigest(), edited_blocks=len(edits), body_block_count=count)
