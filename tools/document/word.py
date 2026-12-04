"""Read and create basic Word documents using bytes transferred by TaskBridge."""
import asyncio
import io
import json
from typing import Annotated, Literal

from docx import Document
from docx.styles.style import ParagraphStyle
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.shared import Inches, Pt
from pydantic import BaseModel, Field

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


def _read(data, start_block, block_count, max_chars_per_block):
    doc = Document(io.BytesIO(data))
    items = list(doc.iter_inner_content())
    records = []
    for index, item in enumerate(items[start_block-1:start_block-1+block_count], start_block):
        if isinstance(item, Paragraph):
            text = item.text
            rec = {"block": index, "kind": "paragraph", "style": item.style.name if item.style else None,
                   "text": text[:max_chars_per_block], "truncated": len(text) > max_chars_per_block}
        elif isinstance(item, Table):
            # Row and cell order are retained; repeated merged cells may occur.
            rows, remaining, cut = [], max_chars_per_block, False
            for row in item.rows:
                cells = []
                for cell in row.cells:
                    text = cell.text
                    # Include per-cell overhead in the bound, including empty cells.
                    if remaining < 8:
                        cut = True
                        break
                    keep = min(len(text), remaining - 8)
                    cells.append(text[:keep])
                    remaining -= keep + 8
                    if keep < len(text):
                        cut = True
                        break
                rows.append(cells)
                if cut:
                    break
            rec = {"block": index, "kind": "table", "rows": rows, "truncated": cut}
        else:
            continue
        if len(json.dumps([*records, rec], ensure_ascii=False)) > 13500:
            if not records:
                return ToolResult(False, "Block exceeds output budget; reduce max_chars_per_block")
            break
        records.append(rec)
    next_block = start_block + len(records)
    return {"block_count": len(items), "blocks": records,
            "next_block": next_block if records and next_block <= len(items) else None,
            "note": "Top-level body paragraphs/tables only; headers, footers, images, text boxes, and tracked changes are not extracted. Merged cells may repeat."}


@tool
async def read_docx_blocks(path: str, context: ToolContext,
                           start_block: Annotated[int, Field(ge=1)] = 1,
                           block_count: Annotated[int, Field(ge=1, le=100)] = 30,
                           max_chars_per_block: Annotated[int, Field(ge=100, le=8000)] = 2000) -> dict | ToolResult:
    """Read Word body paragraphs and tables in document order, preserving block indices and paragraph styles.

    Args:
        path: DOCX file path inside the task container (not legacy DOC).
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        start_block: First body paragraph or table index, starting at 1.
        block_count: Maximum number of consecutive blocks to return.
        max_chars_per_block: Text budget per paragraph or table; truncated blocks are flagged.

    Returns:
        Ordered body blocks, total block count, truncation flags, and next block for pagination.
    """
    return await asyncio.to_thread(_read, await context.session.read_file(path), start_block, block_count, max_chars_per_block)


class WordBlock(BaseModel):
    kind: Literal["paragraph", "heading", "bullet", "numbered", "table", "page_break"] = Field(description="Type of document body block")
    text: str = Field(default="", max_length=12000, description="Paragraph, heading or list item text; empty for table or page break")
    level: int = Field(default=1, ge=1, le=3, description="Heading level, 1 to 3; ignored for other kinds")
    rows: list[list[str]] = Field(default_factory=list, max_length=100, description="Table rows including optional header as first row; rectangular, at most 12 columns")


def _create(title, blocks):
    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.8)
    section.left_margin = section.right_margin = Inches(0.9)
    normal = doc.styles["Normal"]
    if not isinstance(normal, ParagraphStyle):
        raise ValueError("Normal style must be a paragraph style")
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    if title:
        doc.core_properties.title = title
        doc.add_heading(title, level=0)
    for block in blocks:
        if block.kind == "table":
            if block.text or not block.rows or not 1 <= len(block.rows[0]) <= 12:
                raise ValueError("Table requires rectangular rows, no text, and 1 to 12 columns")
            cols = len(block.rows[0])
            if any(len(row) != cols for row in block.rows):
                raise ValueError("Table rows must be rectangular")
            table = doc.add_table(rows=0, cols=cols)
            table.style = "Table Grid"
            for row in block.rows:
                for cell, value in zip(table.add_row().cells, row, strict=True):
                    cell.text = value
        elif block.rows:
            raise ValueError("Only table blocks may contain rows")
        elif block.kind == "page_break":
            if block.text:
                raise ValueError("Page breaks must have no text")
            doc.add_page_break()
        elif block.kind == "heading":
            doc.add_heading(block.text, level=block.level)
        else:
            style = {"paragraph": None, "bullet": "List Bullet", "numbered": "List Number"}[block.kind]
            doc.add_paragraph(block.text, style=style)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@tool
async def create_docx(path: str, blocks: Annotated[list[WordBlock], Field(min_length=1, max_length=150)],
                      context: ToolContext,
                      title: Annotated[str, Field(max_length=300)] = "") -> dict | ToolResult:
    """Create a new Word document for letters, memos or reports from supplied content. Overwrites the specified DOCX path; does not invent content or edit templates.

    Args:
        path: Destination .docx file path in the task container; parent directory must exist.
        blocks: Ordered paragraphs, headings, list items, rectangular tables, or page breaks. Provide all wording explicitly.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        title: Optional displayed title; omit for a letter that starts with an address or date.

    Returns:
        Output path, written file size and body block count. Does not render or visually verify the document.
    """
    if not path.lower().endswith(".docx"):
        return ToolResult(False, "Destination must end in .docx")
    if sum(len(b.text) + sum(len(cell) for row in b.rows for cell in row) for b in blocks) > 100000:
        return ToolResult(False, "Document content exceeds 100000 characters")
    if sum(len(row) for b in blocks for row in b.rows) > 3000:
        return ToolResult(False, "Document exceeds 3000 table cells")
    try:
        data = await asyncio.to_thread(_create, title, blocks)
    except ValueError as exc:
        return ToolResult(False, str(exc))
    size = await context.session.write_file(path, data)
    return {"path": path, "bytes_written": size, "block_count": len(blocks)}
