"""Small dependency-free tokenizer for engineering tool search."""

from __future__ import annotations

import re
import unicodedata

# Split acronym-to-word and lower/digit-to-uppercase boundaries before casefolding.
_CAMEL_ACRONYM_BOUNDARY = re.compile(r"(?<=[A-Z])(?=[A-Z][a-z])")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_ALPHA_DIGIT_BOUNDARY = re.compile(r"(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])")
_CJK_CHAR_CLASS = (
    r"\u1100-\u11ff"  # Hangul Jamo
    r"\ua960-\ua97f"  # Hangul Extended-A
    r"\ud7b0-\ud7ff"  # Hangul Extended-B
    r"\u3130-\u318f"  # Hangul Compatibility Jamo
    r"\uac00-\ud7af"  # Hangul syllables
    r"\u3041-\u3096"  # Hiragana
    r"\u30a1-\u30fa\u30fc"  # Katakana and prolonged sound mark
    r"\u31f0-\u31ff"  # Katakana extensions
    r"\u3400-\u4dbf"  # CJK Extension A
    r"\u4e00-\u9fff"  # CJK Unified Ideographs
    r"\uf900-\ufaff"  # CJK compatibility ideographs
    r"\uff66-\uff9f"  # Halfwidth Katakana
    r"\uffa0-\uffdc"  # Halfwidth Hangul Jamo
)
_TOKEN_PATTERN = re.compile(
    rf"[a-z]+|\d+(?:\.\d+)?|[{_CJK_CHAR_CLASS}]+",
    flags=re.IGNORECASE,
)
_CJK_PATTERN = re.compile(rf"[{_CJK_CHAR_CLASS}]+")


def _cjk_tokens(run: str) -> list[str]:
    """Return unigrams and bigrams for a CJK run, supporting short queries."""
    if len(run) == 1:
        return [run]
    tokens = list(run)
    tokens.extend(run[index : index + 2] for index in range(len(run) - 1))
    return tokens


def tokenize(text: str) -> list[str]:
    """Normalize and tokenize tool/query text.

    Compared with Haystack's default ``\\b\\w+\\b`` tokenizer, this also
    splits snake_case, kebab-case, camelCase, acronym boundaries and
    letter/digit boundaries. CJK runs produce character unigrams and bigrams
    so Chinese/Japanese/Korean text can be searched without an extra package.
    """
    if not isinstance(text, str) or not text:
        return []

    normalized = unicodedata.normalize("NFKC", text)
    normalized = _CAMEL_ACRONYM_BOUNDARY.sub(" ", normalized)
    normalized = _CAMEL_BOUNDARY.sub(" ", normalized)
    normalized = _ALPHA_DIGIT_BOUNDARY.sub(" ", normalized)
    normalized = normalized.casefold()

    tokens: list[str] = []
    for match in _TOKEN_PATTERN.finditer(normalized):
        token = match.group(0)
        if _CJK_PATTERN.fullmatch(token):
            tokens.extend(_cjk_tokens(token))
        else:
            tokens.append(token)
    return tokens
