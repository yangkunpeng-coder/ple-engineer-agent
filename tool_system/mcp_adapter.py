"""Use only MCP endpoints advertised by the active TaskBridge session."""
import asyncio
import hashlib
import re
from typing import Any, Protocol

from jsonschema.validators import validator_for
from referencing import Registry

import taskbridge
from tool_system.errors import ToolDefinitionError
from tool_system.registry import ToolRegistry
from tool_system.types import ToolSpec


class MCPSession(taskbridge.MCPTransport, Protocol):
    @property
    def mcp_servers(self) -> list[dict[str, Any]]: ...
    def time_left(self) -> float | None: ...
    async def log(self, text: str, /) -> None: ...


def mcp_name(server: str, original: str) -> str:
    raw = f"mcp_{server}_{original}"
    clean = re.sub(r"[^A-Za-z0-9_-]", "_", raw)
    if clean != raw or len(clean) > 64:
        suffix = hashlib.sha256(raw.encode()).hexdigest()[:12]
        clean = f"{clean[:51]}_{suffix}"
    return clean


def mcp_spec(server: str, client: taskbridge.MCPClient, definition: dict[str, Any]) -> ToolSpec:
    original = definition.get("name")
    if not isinstance(original, str) or not original:
        raise ToolDefinitionError("MCP tool requires a nonempty name")
    schema = definition.get("inputSchema") or {"type": "object"}
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise ToolDefinitionError(f"MCP tool {original}: expected object input schema")
    validator_class = validator_for(schema)
    validator_class.check_schema(schema)
    return ToolSpec(
        mcp_name(server, original), definition.get("description") or f"MCP tool {original} on {server}",
        schema, "mcp", metadata={"server": server, "original_name": original,
                                  "client": client, "validator": validator_class(schema, registry=Registry())},
    )


async def _fetch(client: taskbridge.MCPClient) -> list[dict[str, Any]]:
    await client.initialize()
    return await client.list_tools()


async def register_mcp_tools(registry: ToolRegistry, session: MCPSession) -> None:
    for server in session.mcp_servers:
        name = server.get("name") or "server"
        try:
            if server.get("transport", "streamable-http") != "streamable-http" or not server.get("url"):
                raise ValueError("unsupported MCP server descriptor")
            client = taskbridge.MCPClient(session, server["url"], timeout_sec=60)
            left = session.time_left()
            timeout = 60 if left is None else max(0.1, min(60, left - 240))
            definitions = await asyncio.wait_for(_fetch(client), timeout=timeout)
        except (taskbridge.Cancelled, asyncio.CancelledError):
            raise
        except Exception as exc:
            await session.log(f"MCP {name} unavailable: {type(exc).__name__}")
            continue
        for definition in definitions:
            try:
                spec = mcp_spec(name, client, definition)
                registry.register(spec)
            except Exception as exc:
                # Do not overwrite tools or silently hide a failed definition.
                await session.log(f"MCP {name}/{definition.get('name')} skipped: {type(exc).__name__}: {str(exc)[:180]}")


def format_mcp_result(result: object) -> str:
    """Keep textual/structured results; never dump binary base64 to the model."""
    import json
    if not isinstance(result, dict):
        raise ValueError("MCP returned a non-object result")
    parts: list[str] = []
    content = result.get("content", [])
    if not isinstance(content, list):
        raise ValueError("MCP content must be an array")
    for item in content:
        if not isinstance(item, dict):
            continue
        kind = item.get("type")
        if kind == "text":
            parts.append(str(item.get("text", "")))
        elif kind == "resource":
            resource = item.get("resource", {})
            if isinstance(resource, dict):
                parts.append(str(resource.get("uri", "")))
                if "text" in resource:
                    parts.append(str(resource["text"]))
                elif "blob" in resource:
                    parts.append("[binary resource omitted]")
        elif kind == "resource_link":
            parts.append(str(item.get("uri", "")))
        else:
            parts.append(f"[MCP {kind} content omitted by text-only harness]")
    if "structuredContent" in result:
        parts.append(json.dumps(result["structuredContent"], ensure_ascii=False, allow_nan=False))
    if not parts:
        parts.append("MCP returned no textual content")
    return "\n".join(parts)
