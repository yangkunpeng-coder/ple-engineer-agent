"""Conservative comparison of literal top-level OpenFOAM control dictionaries."""
from decimal import Decimal, InvalidOperation
import re
from typing import Annotated

from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

# Preserve quoted strings; strip comments without accidentally treating URLs as comments.
_TOKEN = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|[{};]|[^\s{};"/]+|/|\s+')
_KEY = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')
_NUMBER = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\Z')


def _parse(text):
    tokens = []
    for m in _TOKEN.finditer(text):
        t = m.group()
        if t.isspace() or t.startswith(('//','/*')):
            continue
        if t.startswith(('#', '$')) or t == '/' or len(t) > 512:
            raise ValueError('Unsupported directive, substitution, token or unterminated comment')
        tokens.append(t)
        if len(tokens) > 20000:
            raise ValueError('Token budget exceeded')
    # Reject unmatched characters (e.g. a broken quote) without silently skipping them.
    if ''.join(m.group() for m in _TOKEN.finditer(text)) != text:
        raise ValueError('Malformed token stream')
    result, blocks, seen = {}, [], set()
    i = 0
    while i < len(tokens):
        key = tokens[i]; i += 1
        if not _KEY.fullmatch(key) or key in seen or i == len(tokens):
            raise ValueError('Malformed or duplicate top-level key')
        seen.add(key)
        if len(seen) > 100:
            raise ValueError('Top-level key budget exceeded')
        if tokens[i] == '{':
            blocks.append(key); depth = 1; i += 1
            while i < len(tokens) and depth:
                depth += int(tokens[i]=='{')-int(tokens[i]=='}'); i += 1
            if depth:
                raise ValueError('Unclosed nested dictionary')
            if i < len(tokens) and tokens[i] == ';': i += 1
            continue
        values = []
        while i < len(tokens) and tokens[i] != ';':
            if tokens[i] in ('{','}') or len(values) >= 30:
                raise ValueError('Unsupported or unterminated scalar entry')
            values.append(tokens[i]); i += 1
        if not values or i == len(tokens):
            raise ValueError('Missing scalar value or terminator')
        i += 1
        val = ' '.join(values)
        if len(val) > 256:
            raise ValueError('Value length budget exceeded')
        result[key] = val
    return result, blocks


def _same(a,b):
    if a == b: return True
    if a is None or b is None: return False
    if _NUMBER.fullmatch(a) and _NUMBER.fullmatch(b):
        try: return Decimal(a)==Decimal(b)
        except InvalidOperation: return False
    return False


@tool
async def compare_foam_dictionaries(delivered_path: str, reference_path: str, context: ToolContext,
                                    overrides: Annotated[dict[str, str], Field(max_length=40)] | None = None,
                                    offset: Annotated[int, Field(ge=0, le=200)] = 0,
                                    limit: Annotated[int, Field(ge=1, le=30)] = 20) -> dict | ToolResult:
    """Compare top-level literal OpenFOAM dictionary entries against a reference plus explicit caller-selected overrides. Does not evaluate includes, variables, macros or code, and does not interpret or compare nested blocks. Intended for simple controlDict time-control audits; not a full OpenFOAM parser.

    Args:
        delivered_path: Delivered UTF-8 dictionary in the task container.
        reference_path: Reference UTF-8 dictionary in the task container.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        overrides: Optional top-level key/value strings to replace or add to the reference; caller must determine governing values, including units and time controls.
        offset: Zero-based offset into differing entries.
        limit: Maximum number of differing entries returned; counts cover all entries.

    Returns:
        Delivered versus effective reference differences (added, missing, changed), counts, pagination and names of skipped nested blocks. Numeric lexical equivalents compare equal. Never writes or executes dictionary contents.
    """
    try:
        parsed=[]
        for path in (delivered_path, reference_path):
            data = await context.session.read_file(path)
            if len(data)>256*1024:
                return ToolResult(False, 'Dictionary exceeds 256 KiB parser budget')
            parsed.append(_parse(data.decode('utf-8-sig')))
        (actual, actual_blocks), (expected, ref_blocks) = parsed
        for key,value in (overrides or {}).items():
            if not _KEY.fullmatch(key) or key in ref_blocks or key in actual_blocks or len(value)>256 or not value.strip() or re.search(r'[{};#$\n\r]',value):
                raise ValueError('Unsupported override')
            test, blocks = _parse(f'{key} {value};')
            if blocks or set(test)!={key}: raise ValueError('Invalid override value')
            expected[key]=test[key]
        differences=[]
        skipped=set(actual_blocks)|set(ref_blocks)
        for key in sorted(set(actual)|set(expected)):
            if key in skipped: continue
            a,b=actual.get(key),expected.get(key)
            if not _same(a,b):
                differences.append(dict(key=key,delivered=a,expected=b,status='missing' if a is None else 'extra' if b is None else 'changed'))
        if offset>len(differences): raise ValueError('Offset exceeds difference count')
        end=min(offset+limit,len(differences))
        # Bound output even with maximum-sized scalar values.
        import json
        while end>offset+1 and len(json.dumps(differences[offset:end]))>12000: end-=1
        return dict(delivered_entry_count=len(actual),expected_entry_count=len(expected),difference_count=len(differences),
                    differences=differences[offset:end], next_offset=end if end<len(differences) else None,
                    skipped_nested_blocks=sorted(skipped), note='Literal top-level comparison only; nested blocks and physical solver settings are not verified.')
    except (ValueError, UnicodeError) as exc:
        return ToolResult(False, f'Dictionary parse rejected: {exc}')
