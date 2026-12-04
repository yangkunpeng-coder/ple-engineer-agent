"""PDF text-layer reading and literal search; files travel through TaskBridge."""
import asyncio
import io
import json
import re
from typing import Annotated

from pydantic import Field
from pypdf import PdfReader

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


def _read_pages(data, start_page, page_count, max_chars_per_page, char_offset):
    reader = PdfReader(io.BytesIO(data))
    total = len(reader.pages)
    if start_page > total:
        return ToolResult(False, f"start_page exceeds PDF page count ({total})")
    pages = []
    end = min(start_page + page_count, total + 1)
    for number in range(start_page, end):
        text = reader.pages[number - 1].extract_text() or ""
        offset = char_offset if number == start_page else 0
        if offset > len(text):
            return ToolResult(False, f"char_offset exceeds extracted page length ({len(text)})")
        snippet = text[offset:offset + max_chars_per_page]
        record = {"page": number, "text": snippet, "total_chars": len(text),
                  "char_offset": offset, "next_char_offset": offset + len(snippet) if offset + len(snippet) < len(text) else None,
                  "no_text_layer_detected": not text.strip()}
        if len(json.dumps([*pages, record], ensure_ascii=False)) > 13500:
            if not pages:
                return ToolResult(False, "Text exceeds result budget; decrease max_chars_per_page")
            break
        pages.append(record)
    next_page = pages[-1]["page"] + 1 if pages else start_page
    return {"page_count": total, "pages": pages, "next_page": next_page if next_page <= total else None,
            "note": "Text layer only; empty text does not prove a blank page. Layout, images and OCR are not included."}


@tool
async def read_pdf_pages(path: str, context: ToolContext,
                         start_page: Annotated[int, Field(ge=1)] = 1,
                         page_count: Annotated[int, Field(ge=1, le=10)] = 3,
                         max_chars_per_page: Annotated[int, Field(ge=100, le=8000)] = 3000,
                         char_offset: Annotated[int, Field(ge=0)] = 0) -> dict | ToolResult:
    """Extract PDF text with page numbers and bounded output. Use for standards, letters and reports.

    Args:
        path: PDF file path inside the task container (TaskBridge single-read size limit applies).
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        start_page: First page, numbered from 1.
        page_count: Number of consecutive pages requested, at most 10. Fewer may fit the output budget.
        max_chars_per_page: Maximum extracted characters for each page.
        char_offset: Character offset within the first requested page; use next_char_offset to continue a long page.

    Returns:
        Total page count, page-labelled text, next page and per-page continuation offsets; flags pages with no text.
    """
    data = await context.session.read_file(path)
    return await asyncio.to_thread(_read_pages, data, start_page, page_count, max_chars_per_page, char_offset)


def _search(data, queries, start_page, max_pages, max_hits, context_chars, match_offset):
    reader = PdfReader(io.BytesIO(data))
    total = len(reader.pages)
    if start_page > total:
        return {"page_count": total, "error": "start_page exceeds page count"}
    hits, empty = [], []
    last = start_page - 1
    for number in range(start_page, min(total + 1, start_page + max_pages)):
        text = reader.pages[number - 1].extract_text() or ""
        if not text.strip():
            empty.append(number)
        # Use regex on original text to preserve exact offsets for Unicode.
        matches = sorted((m.start(), m.end(), query) for query in queries
                         for m in re.finditer(re.escape(query), text, re.IGNORECASE))
        offset = match_offset if number == start_page else 0
        if offset > len(matches):
            return {"page_count": total, "error": "match_offset exceeds matches on starting page"}
        for index, (left, right, query) in enumerate(matches[offset:], offset):
            hit = {"page": number, "query": query, "offset": left,
                   "excerpt": text[max(0, left-context_chars):right+context_chars]}
            if len(hits) >= max_hits or len(json.dumps([*hits, hit], ensure_ascii=False)) > 10000:
                return {"page_count": total, "hits": hits, "pages_without_text": empty,
                        "next_page": number, "next_match_offset": index,
                        "hit_limit_reached": True, "incomplete_page": number}
            hits.append(hit)
        last = number
    return {"page_count": total, "hits": hits, "pages_without_text": empty,
            "next_page": last + 1 if last < total else None, "next_match_offset": 0, "hit_limit_reached": False}


@tool
async def search_pdf_text(path: str, queries: Annotated[list[Annotated[str, Field(min_length=1, max_length=200)]], Field(min_length=1, max_length=10)],
                          context: ToolContext,
                          start_page: Annotated[int, Field(ge=1)] = 1,
                          max_pages: Annotated[int, Field(ge=1, le=100)] = 30,
                          max_hits: Annotated[int, Field(ge=1, le=40)] = 15,
                          context_chars: Annotated[int, Field(ge=20, le=300)] = 120,
                          match_offset: Annotated[int, Field(ge=0)] = 0) -> dict:
    """Find literal case-insensitive keywords in PDF text, with page references and excerpts; not semantic search or OCR.

    Args:
        path: PDF path inside the task container.
        queries: One to ten literal keywords or phrases; matches any keyword.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        start_page: First page to search, numbered from 1.
        max_pages: Maximum pages to scan in this call.
        max_hits: Maximum returned matches; incomplete_page indicates a page whose matches were omitted.
        context_chars: Characters of surrounding context on either side of each match.
        match_offset: Skip this many matches on start_page; use next_match_offset and next_page together with unchanged queries to continue.

    Returns:
        Matches with page numbers and excerpts, pages lacking text, and continuation or truncation information.
    """
    data = await context.session.read_file(path)
    return await asyncio.to_thread(_search, data, queries, start_page, max_pages, max_hits, context_chars, match_offset)
