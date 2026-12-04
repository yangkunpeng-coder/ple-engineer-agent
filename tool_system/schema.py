"""Build and validate a tool input model from a typed Google-style function."""
import inspect
import json
import re
from typing import Any, get_type_hints
from collections.abc import Callable

from pydantic import ConfigDict, Field, create_model

from tool_system.errors import ToolDefinitionError
from tool_system.types import ToolContext, ToolSpec

_SECTION = re.compile(r"^[A-Za-z][A-Za-z ]*:$")
_ARG = re.compile(r"^\s+([A-Za-z_]\w*)(?:\s*\([^)]*\))?:\s*(.*)$")


def parse_docstring(fn: Callable[..., Any]) -> tuple[str, dict[str, str], str]:
    """Parse the supported Google-style summary, Args and Returns sections.

    Args:
        fn: Function whose documentation defines the tool contract.

    Returns:
        Summary, parameter descriptions and return-value description.
    """
    doc = inspect.getdoc(fn) or ""
    sections: dict[str, list[str]] = {"description": []}
    section = "description"
    for line in doc.splitlines():
        if _SECTION.fullmatch(line):
            section = line[:-1]
            if section in sections:
                raise ToolDefinitionError(f"duplicate docstring section: {section}")
            sections[section] = []
        else:
            sections[section].append(line)
    description = "\n".join(sections["description"]).strip()
    if not description or not "\n".join(sections.get("Returns", [])).strip():
        raise ToolDefinitionError("docstring requires a description and Returns")
    args: dict[str, str] = {}
    current: str | None = None
    indent: int | None = None
    for line in sections.get("Args", []):
        if not line.strip():
            continue
        match = _ARG.match(line)
        level = len(line) - len(line.lstrip())
        if match and (indent is None or level == indent):
            current, text = match.group(1), match.group(2)
            if current is None or text is None:
                raise ToolDefinitionError(f"invalid Args line: {line.strip()}")
            indent = level
            if current in args:
                raise ToolDefinitionError(f"duplicate Args entry: {current}")
            args[current] = text.strip()
        elif current is not None and indent is not None and level > indent:
            args[current] = (args[current] + " " + line.strip()).strip()
        else:
            raise ToolDefinitionError(f"invalid Args line: {line.strip()}")
    return description, args, "\n".join(sections["Returns"]).strip()


def build_spec(fn: Callable[..., Any]) -> ToolSpec:
    """Validate a marked function and build its registry definition.

    Args:
        fn: Marked callable with concrete annotations and documentation for
            every parameter, including any injected ToolContext.

    Returns:
        Tool specification whose input schema excludes injected context.

    Raises:
        ToolDefinitionError: If the function contract is invalid.
    """
    try:
        description, docs, returns = parse_docstring(fn)
        hints = get_type_hints(fn, include_extras=True)
        # Pydantic accepts dynamic field definitions through **kwargs. The field
        # names are determined by inspect.signature, not a static keyword set.
        fields: dict[str, Any] = {}
        context_parameter = None
        if "return" not in hints:
            raise ToolDefinitionError("missing return type annotation")
        for name, param in inspect.signature(fn).parameters.items():
            if param.kind not in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY):
                raise ToolDefinitionError(f"unsupported parameter kind: {name}")
            if name not in hints or hints[name] is Any:
                raise ToolDefinitionError(f"missing concrete type for {name}")
            if not docs.get(name):
                raise ToolDefinitionError(f"missing Args description for {name}")
            if hints[name] is ToolContext:
                if context_parameter is not None or param.default is not param.empty:
                    raise ToolDefinitionError("ToolContext must be a single required parameter")
                context_parameter = name
                continue
            default = ... if param.default is param.empty else param.default
            fields[name] = (hints[name], Field(default, description=docs[name]))
        unknown = set(docs) - set(fields) - {context_parameter}
        if unknown:
            raise ToolDefinitionError(f"unknown Args entries: {sorted(unknown)}")
        model = create_model(
            f"{fn.__name__}_input", __config__=ConfigDict(extra="forbid", validate_default=True),
            **fields,
        )
        schema = model.model_json_schema()
        json.dumps(schema, allow_nan=False)
        marker = getattr(fn, "__ple_tool__", None)
        if not isinstance(marker, dict) or not isinstance(marker.get("name"), str):
            raise ToolDefinitionError("missing or invalid @tool marker")
        return ToolSpec(marker["name"], description, schema, "python",
                        handler=fn, input_model=model, context_parameter=context_parameter,
                        metadata={"module": fn.__module__, "returns": " ".join(returns.split())})
    except Exception as exc:
        raise ToolDefinitionError(f"{fn.__module__}.{fn.__name__}: {exc}") from exc
