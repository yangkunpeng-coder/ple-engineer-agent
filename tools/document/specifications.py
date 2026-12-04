"""Read and tailor SpecsIntact XML guides without a word processor or XML network access."""
import asyncio
import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import PurePosixPath
from typing import Annotated, Literal

from docx import Document
from docx.styles.style import ParagraphStyle
from docx.shared import Inches, Pt
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

_LIMIT = 2 * 1024 * 1024


def _clean(text):
    return ' '.join(text.split())


def _inline(node):
    # Keep both unit systems and agency alternatives for the designer to decide.
    if node.tag == 'NTE':
        return ''
    if node.tag in ('BRK', 'BRL'):
        return ' '
    if node.tag == 'TAB':
        return '\n' + ' ; '.join(' | '.join(_clean(_inline(cell)) for cell in row.findall('CEL'))
                                 for row in node.iter('ROW')) + '\n'
    text = (node.text or '') + ''.join(_inline(child) + (child.tail or '') for child in node)
    if node.tag == 'TAI':
        return f'[AGENCY {node.attrib.get("OPT", "unspecified")}: {text}]'
    if node.tag in ('MET', 'ENG'):
        return f'[{node.tag}: {text}]'
    return text


def _parse(data):
    if len(data) > _LIMIT:
        raise ValueError('Guide exceeds 2 MiB')
    # SEC source is XML; disallow DTD/entities instead of attempting expansion.
    if re.search(rb'<!\s*(?:DOCTYPE|ENTITY)', data.replace(b'\x00', b''), re.I):
        raise ValueError('DTD and entity declarations are unsupported')
    root = ET.fromstring(data)
    if root.tag != 'SEC':
        raise ValueError('Expected SpecsIntact SEC root')
    if sum(1 for _ in root.iter()) > 60000:
        raise ValueError('Guide exceeds XML element budget')
    blocks = []
    def add(kind, text, section='', **extra):
        text = _clean(text)
        if text:
            blocks.append({'id': len(blocks)+1, 'kind': kind, 'section': section, 'text': text, **extra})
    def walk(node, prefix='', depth=0, state=None):
        if depth > 30:
            raise ValueError('Guide nesting exceeds budget')
        if state is None:
            state = {'article': 0, 'item': 0}
        def marker(text):
            if _clean(text or ''):
                add('choice_marker', text, prefix)
        marker(node.text)
        for ch in node:
            tag = ch.tag
            if tag == 'SPT':
                state['article'] += 1
                number = f"{prefix}.{state['article']}"
                title = _clean(_inline(ch.find('TTL'))) if ch.find('TTL') is not None else ''
                add('article', f'{number} {title}', number)
                walk(ch, number, depth+1)
                state['item'] = 0
            elif tag == 'TTL':
                pass
            elif tag == 'NTE':
                add('designer_note', ' '.join(_inline(p) for p in ch.iter('NPR')), prefix)
            elif tag == 'REF':
                for ref in ch:
                    if ref.tag in ('ORG','RID','RTL'):
                        add('reference', _inline(ref), prefix)
            elif tag == 'OLG':
                walk(ch, prefix, depth+1)
            elif tag in ('OLI', 'LST', 'ITM'):
                if tag == 'OLI':
                    state['item'] += 1
                    item = state['item']
                    label = chr(96+item)+'.' if item <= 26 else str(item)+'.'
                    add('list_item', f'{label} {_inline(ch)}', prefix)
                else:
                    add('list_item', _inline(ch), prefix)
            elif tag == 'TAI' and any(c.tag in ('SPT','OLI','LST','ITM') for c in ch):
                add('choice_marker', f'[AGENCY {ch.attrib.get("OPT", "unspecified")}]', prefix)
                walk(ch, prefix, depth+1, state)
                add('choice_marker', '[END AGENCY]', prefix)
            elif tag in ('BRK','BRL','AST','NED','PGE'):
                pass
            else:
                add('table' if tag == 'TAB' else 'paragraph', _inline(ch), prefix)
            marker(ch.tail)
    # Preserve every header and all body alternatives. Notes are separate blocks, never output by default.
    part_count = 0
    for ch in root:
        if ch.tag in ('SCN','STL','DTE'):
            add('header', _inline(ch))
        elif ch.tag == 'NTE':
            add('designer_note', ' '.join(_inline(p) for p in ch.iter('NPR')))
        elif ch.tag == 'PRT':
            part_count += 1
            title = ch.find('TTL')
            add('part', _inline(title) if title is not None else f'PART {part_count}', str(part_count))
            walk(ch, str(part_count))
        elif ch.tag == 'TAI':
            add('choice_marker', _inline(ch))
        if ch.tail and ch.tail.strip():
            add('choice_marker', ch.tail)
    if part_count != 3:
        raise ValueError('Expected three specification parts')
    if len(blocks) > 10000:
        raise ValueError('Guide exceeds block budget')
    add('end', '-- End of Section --')
    return blocks


@tool
async def read_spec_guide(path: str, context: ToolContext,
                          start_block: Annotated[int, Field(ge=1)] = 1,
                          block_count: Annotated[int, Field(ge=1, le=100)] = 30,
                          max_chars_per_block: Annotated[int, Field(ge=100, le=8000)] = 2500,
                          text_offset: Annotated[int, Field(ge=0)] = 0,
                          kinds: Annotated[list[Literal['header','part','article','paragraph','reference','list_item','table','designer_note','choice_marker','end']], Field(max_length=10)] = [],
                          section_prefix: Annotated[str,Field(max_length=50)] = '',
                          query: Annotated[str,Field(max_length=200)] = '',
                          only_choices: bool = False) -> dict | ToolResult:
    """Read SpecsIntact SEC XML into numbered editable blocks. Designer notes, agency choices and unresolved brackets remain visible for explicit review. Both unit systems are retained. Tables are flattened to text; complex list numbering needs review.

    Args:
        path: SEC source file in the task container.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        start_block: First stable source block ID, starting at 1.
        block_count: Maximum blocks in this response.
        max_chars_per_block: Maximum characters of text per block.
        text_offset: Character offset into the first matching block for reading long blocks; use the returned next_text_offset with the same filters.
        kinds: Restrict to these block kinds, for example article to see a table of contents; empty means all.
        section_prefix: Restrict to a section number and descendants, e.g. 2.4, or empty for all.
        query: Case-insensitive literal substring to match against full block text, or empty for all.
        only_choices: Return choice markers and text with brackets or underscore placeholders only.

    Returns:
        Source SHA-256, source block count, ordered blocks and continuation. Use block IDs and SHA-256 with write_spec_docx.
    """
    data = await context.session.read_file(path)
    try:
        blocks = await asyncio.to_thread(_parse, data)
    except (ValueError, ET.ParseError) as exc:
        return ToolResult(False, str(exc))
    matching = [b for b in blocks if (not kinds or b['kind'] in kinds)
                and (not section_prefix or b['section']==section_prefix or b['section'].startswith(section_prefix+'.'))
                and (not query or query.casefold() in b['text'].casefold())
                and (not only_choices or b['kind']=='choice_marker' or re.search(r'[\[\]]|_{3,}',b['text']))]
    pending = [b for b in matching if b['id']>=start_block]
    if text_offset and (not pending or pending[0]['id']!=start_block):
        return ToolResult(False, 'Text offset requires the exact matching block ID')
    result = []
    next_block = None
    next_offset = 0
    for block in pending[:block_count]:
        offset = text_offset if block['id'] == start_block else 0
        if offset > len(block['text']):
            return ToolResult(False, 'Text offset exceeds block length')
        end = offset + max_chars_per_block
        record = {**block, 'text': block['text'][offset:end], 'text_offset': offset,
                  'text_length': len(block['text'])}
        if len(json.dumps([*result, record], ensure_ascii=False)) > 12000:
            if result:
                next_block = block['id']
                next_offset = offset
                break
            # Escaped punctuation can be larger than the raw text. Ensure cursor advances.
            while len(json.dumps([record],ensure_ascii=False))>12000 and end>offset+1:
                end = offset+(end-offset)//2
                record['text']=block['text'][offset:end]
        result.append(record)
        if end < len(block['text']):
            next_block, next_offset = block['id'], end
            break
    if next_block is None and len(result)<len(pending):
        next_block = pending[len(result)]['id']
    return {'source_sha256': hashlib.sha256(data).hexdigest(), 'block_count': len(blocks), 'matching_count':len(matching),
            'blocks': result, 'next_block': next_block, 'next_text_offset': next_offset}


class SpecEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start_block: int = Field(ge=1, description='First original block ID to replace, inclusive')
    end_block: int = Field(ge=1, description='Last original block ID to replace, inclusive')
    paragraphs: list[Annotated[str, Field(min_length=1, max_length=16000)]] = Field(max_length=300, description='Replacement literal paragraphs; empty list deletes the range. Include numbering explicitly.')


def _render(blocks, edits, allow_unresolved):
    # Original IDs remain stable regardless of edits. A range can span notes and choice markers.
    final = []
    cursor = 1
    for edit in sorted(edits, key=lambda e: e.start_block):
        if edit.start_block < cursor or edit.end_block < edit.start_block or edit.end_block > len(blocks):
            raise ValueError('Edit ranges must be valid and nonoverlapping')
        final.extend((b['kind'], b['text']) for b in blocks[cursor-1:edit.start_block-1] if b['kind'] != 'designer_note')
        final.extend(('edited', p) for p in edit.paragraphs)
        cursor = edit.end_block+1
    final.extend((b['kind'], b['text']) for b in blocks[cursor-1:] if b['kind'] != 'designer_note')
    if len(final) > 10000 or sum(len(t) for _,t in final)>2_000_000:
        raise ValueError('Rendered section exceeds content budget')
    if len(final)<4 or not final[0][1].startswith('SECTION ') or final[-1][1] != '-- End of Section --':
        raise ValueError('Section header or final end marker missing')
    parts = [re.match(r'^PART\s+([123])\b', t) for _,t in final]
    if [p.group(1) for p in parts if p] != ['1','2','3']:
        raise ValueError('Section must retain PART 1, PART 2 and PART 3, in order')
    part_indices=[i for i,p in enumerate(parts) if p]
    if part_indices[0]!=3 or not all(final[i][1].strip() for i in range(3)):
        raise ValueError('Expected SECTION number, title and date as three initial paragraphs')
    # A genuinely empty part is explicitly identified as such.
    for i,j in reversed(list(zip(part_indices,[*part_indices[1:], len(final) - 1], strict=True))):
        if j==i+1:
            final.insert(j,('paragraph','Not used.'))
    issues = [i for i,(k,t) in enumerate(final,1) if k == 'choice_marker' or re.search(r'[\[\]]|_{3,}',t)]
    if issues and not allow_unresolved:
        return None, {'unresolved_count':len(issues), 'output_paragraph_samples':issues[:30], 'hint':'Use read_spec_guide only_choices=true with original block IDs; review replacements too.'}
    doc = Document()
    s = doc.sections[0]
    s.left_margin = s.right_margin = Inches(.9)
    normal = doc.styles['Normal']
    if not isinstance(normal, ParagraphStyle):
        raise ValueError('Normal style must be a paragraph style')
    normal.font.name = 'Arial'
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(5)
    for kind, text in final:
        # All markers are literal paragraph text, not automatic Word numbering.
        p = doc.add_paragraph()
        run = p.add_run(text)
        if kind in ('header','part','article') or re.match(r'^(?:PART\s+[123]\b|\d+\.\d+(?:\.\d+)*\s)', text):
            run.bold = True
            p.paragraph_format.keep_with_next = True
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), {'paragraph_count':len(final), 'unresolved_count':len(issues), 'output_paragraph_samples':issues[:30]}


@tool
async def write_spec_docx(source_path: str, path: str, source_sha256: str,
                          edits: Annotated[list[SpecEdit], Field(max_length=500)], context: ToolContext,
                          allow_unresolved: bool = False,
                          edits_path: str | None = None) -> dict | ToolResult:
    """Create a project specification DOCX by preserving unedited guide paragraphs and applying explicit range edits to the original SEC guide. Designer notes are excluded. Does not automatically resolve engineering alternatives or renumber after deletions; review literal headings, lists, tables and citations before delivery.

    Args:
        source_path: Original SEC guide path in the task container.
        path: Destination DOCX path; must differ from the source and parent must exist.
        source_sha256: SHA-256 returned by read_spec_guide; prevents editing a different revision.
        edits: Nonoverlapping original block ranges and replacement paragraphs; an empty list preserves all body blocks. For iterative edits, supply the cumulative edits against the original source.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        allow_unresolved: Permit unresolved bracket choices and placeholders for a draft only; default rejects them without writing.
        edits_path: Optional task JSON file containing the cumulative edit array in the same format as edits; if set, edits must be empty. Allows reuse of a saved edit plan without resending it.

    Returns:
        Output path, size, paragraph count and unresolved choice diagnostics; a rejected final write leaves the destination untouched.
    """
    if not path.lower().endswith('.docx') or PurePosixPath(path)==PurePosixPath(source_path):
        return ToolResult(False, 'Destination must be a distinct DOCX path')
    if edits_path is not None:
        if edits or PurePosixPath(edits_path)==PurePosixPath(path):
            return ToolResult(False,'Use either inline edits or a separate JSON edits_path')
        raw = await context.session.read_file(edits_path)
        if len(raw)>1024*1024:
            return ToolResult(False,'Edit plan exceeds 1 MiB')
        try:
            edits = TypeAdapter(Annotated[list[SpecEdit], Field(max_length=500)]).validate_json(raw,strict=True)
        except ValidationError:
            return ToolResult(False,'Invalid edit plan JSON; expected the same array schema as edits')
    if sum(len(p) for edit in edits for p in edit.paragraphs)>300000:
        return ToolResult(False, 'Edits exceed 300000 character budget')
    data = await context.session.read_file(source_path)
    if hashlib.sha256(data).hexdigest() != source_sha256:
        return ToolResult(False, 'Source hash mismatch; reread the guide')
    try:
        blocks = await asyncio.to_thread(_parse,data)
        content, info = await asyncio.to_thread(_render,blocks,edits,allow_unresolved)
    except (ValueError,ET.ParseError) as exc:
        return ToolResult(False,str(exc))
    if content is None:
        return ToolResult(False,'Unresolved specification choices; use a draft or resolve edits: '+json.dumps(info))
    size = await context.session.write_file(path,content)
    return {'path':path,'bytes_written':size,**info,'draft':allow_unresolved}
