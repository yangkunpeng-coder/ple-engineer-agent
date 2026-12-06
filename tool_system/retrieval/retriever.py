"""Tool Catalog projection and BM25 retrieval for the task-scoped registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

from tool_system.registry import ToolRegistry
from tool_system.retrieval.bm25 import BM25LIndex
from tool_system.retrieval.tokenizer import tokenize
from tool_system.types import ToolSpec

IndexMode = Literal["name_description", "enriched"]


@dataclass(frozen=True)
class ToolSearchResult:
    """Lightweight result card; deliberately excludes the complete JSON Schema."""

    name: str
    description: str
    module: str
    source: str
    returns: str
    score: float
    parameter_names: tuple[str, ...]
    parameter_descriptions: tuple[str, ...]

    def to_card(self, *, max_parameters: int = 12) -> dict[str, object]:
        """Return a bounded model-facing card without the complete JSON Schema."""
        if type(max_parameters) is not int or max_parameters < 0:
            raise ValueError("max_parameters must be a non-negative integer")
        description = self.description.strip()
        if len(description) > 500:
            description = description[:497].rstrip() + "..."
        returns = self.returns.strip()
        if len(returns) > 160:
            returns = returns[:157].rstrip() + "..."
        parameters = []
        pairs = list(zip(self.parameter_names, self.parameter_descriptions))
        for name, parameter_description in pairs[:max_parameters]:
            summary = parameter_description.strip()
            if len(summary) > 140:
                summary = summary[:137].rstrip() + "..."
            parameters.append({"name": name, "description": summary})
        card: dict[str, object] = {
            "name": self.name,
            "description": description,
            "module": self.module,
            "source": self.source,
            "returns": returns,
            "parameters": parameters,
        }
        omitted = max(0, len(pairs) - len(parameters))
        if omitted:
            card["omitted_parameter_count"] = omitted
        return card


def _iter_schema_fields(schema: object, *, max_depth: int = 5, max_fields: int = 256):
    """Yield nested JSON Schema property names and descriptions in stable order."""
    stack: list[tuple[object, int]] = [(schema, 0)]
    seen: set[int] = set()
    count = 0
    while stack and count < max_fields:
        node, depth = stack.pop()
        if not isinstance(node, dict) or id(node) in seen or depth > max_depth:
            continue
        seen.add(id(node))

        children: list[object] = []
        properties = node.get("properties")
        if isinstance(properties, dict):
            for name, definition in properties.items():
                if count >= max_fields:
                    break
                if isinstance(name, str):
                    yield name
                    count += 1
                if isinstance(definition, dict):
                    description = definition.get("description")
                    if isinstance(description, str) and description.strip() and count < max_fields:
                        yield description[:600]
                        count += 1
                    children.append(definition)

        items = node.get("items")
        if isinstance(items, dict):
            children.append(items)
        additional = node.get("additionalProperties")
        if isinstance(additional, dict):
            children.append(additional)
        for key in ("$defs", "definitions"):
            definitions = node.get(key)
            if isinstance(definitions, dict):
                for name, definition in definitions.items():
                    if isinstance(name, str) and count < max_fields:
                        yield name
                        count += 1
                    if isinstance(definition, dict):
                        children.append(definition)
        for key in ("anyOf", "oneOf", "allOf", "prefixItems"):
            variants = node.get(key)
            if isinstance(variants, list):
                children.extend(item for item in variants if isinstance(item, dict))

        for child in reversed(children):
            stack.append((child, depth + 1))


def _module_for(spec: ToolSpec) -> str:
    module = spec.metadata.get("module")
    if isinstance(module, str) and module:
        return module
    server = spec.metadata.get("server")
    if isinstance(server, str) and server:
        return f"mcp.{server}"
    return spec.source


def build_tool_search_text(spec: ToolSpec, *, mode: IndexMode = "enriched") -> str:
    """Project a ToolSpec into lightweight search text, never indexing full JSON Schema."""
    if mode not in ("name_description", "enriched"):
        raise ValueError(f"unsupported index mode: {mode}")

    parts = [spec.name, spec.description]
    if mode == "enriched":
        parts.append(_module_for(spec))
        returns = spec.metadata.get("returns")
        if isinstance(returns, str) and returns.strip():
            parts.append(returns)
        parts.extend(_iter_schema_fields(spec.input_schema))
    return " ".join(part for part in parts if isinstance(part, str) and part.strip())


class ToolRetriever:
    """Search the current registry and return lightweight tool cards.

    ``name_description`` reproduces the searchable text used by Haystack's
    SearchableToolset. ``enriched`` additionally indexes module names and
    nested parameter names/descriptions for PLE's engineering tools.
    """

    def __init__(
        self,
        specs: Iterable[ToolSpec],
        *,
        mode: IndexMode = "enriched",
        k1: float = 1.5,
        b: float = 0.75,
        delta: float = 0.5,
    ) -> None:
        if mode not in ("name_description", "enriched"):
            raise ValueError(f"unsupported index mode: {mode}")
        self.mode = mode
        self._specs = list(specs)
        names = [spec.name for spec in self._specs]
        if len(names) != len(set(names)):
            raise ValueError("tool names must be unique")
        self._documents = [
            build_tool_search_text(spec, mode=mode) for spec in self._specs
        ]
        self._index = BM25LIndex(
            [tokenize(document) for document in self._documents],
            k1=k1,
            b=b,
            delta=delta,
        )

    @classmethod
    def from_registry(
        cls,
        registry: ToolRegistry,
        *,
        mode: IndexMode = "enriched",
        k1: float = 1.5,
        b: float = 0.75,
        delta: float = 0.5,
    ) -> "ToolRetriever":
        """Build a fresh task-local index from all currently registered tools."""
        return cls(registry.get_all(), mode=mode, k1=k1, b=b, delta=delta)

    @property
    def tool_count(self) -> int:
        return len(self._specs)

    def search(self, query: str, *, top_k: int = 10) -> list[ToolSearchResult]:
        """Search by natural-language or keyword query; return compact results."""
        if not isinstance(query, str) or not query.strip():
            return []
        if not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer")

        ranked = self._index.search(tokenize(query), top_k=top_k)
        results: list[ToolSearchResult] = []
        for index, score in ranked:
            spec = self._specs[index]
            properties = spec.input_schema.get("properties", {})
            parameter_names = tuple(
                str(name) for name in properties if isinstance(name, str)
            ) if isinstance(properties, dict) else ()
            parameter_descriptions = tuple(
                str(properties[name].get("description", ""))
                if isinstance(properties.get(name), dict) else ""
                for name in parameter_names
            ) if isinstance(properties, dict) else ()
            results.append(
                ToolSearchResult(
                    name=spec.name,
                    description=spec.description,
                    module=_module_for(spec),
                    source=spec.source,
                    returns=str(spec.metadata.get("returns", "")),
                    score=score,
                    parameter_names=parameter_names,
                    parameter_descriptions=parameter_descriptions,
                )
            )
        return results
