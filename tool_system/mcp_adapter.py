"""Use only MCP endpoints advertised by the active TaskBridge session."""
import asyncio
import hashlib
import re
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from jsonschema.validators import validator_for
from referencing import Registry

import taskbridge
from runtime_deadline import Deadline, DeadlineExceeded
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
    schema = definition.get("inputSchema")
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise ToolDefinitionError(f"MCP tool {original}: expected object input schema")
    validator_class = validator_for(schema)
    validator_class.check_schema(schema)
    return ToolSpec(
        mcp_name(server, original), definition.get("description") or f"MCP tool {original} on {server}",
        schema, "mcp", metadata={"server": server, "original_name": original,
                                  "client": client, "validator": validator_class(schema, registry=Registry())},
    )


@dataclass(frozen=True)
class MCPRegistration:
    service: str
    status: Literal["ready", "partial", "unavailable", "incomplete"]
    stage: str
    registered: int = 0
    skipped: int = 0


async def register_mcp_tools(registry: ToolRegistry, session: MCPSession, *,
                             deadline: Deadline | None = None) -> tuple[MCPRegistration, ...]:
    startup = deadline or Deadline.after(session.time_left()).limit(reserve=240)
    reports: list[MCPRegistration] = []
    for server in session.mcp_servers:
        raw_name = server.get("name")
        name = raw_name if isinstance(raw_name, str) and raw_name.strip() else "server"
        label = re.sub(r"[^A-Za-z0-9_-]", "_", name)[:64]
        stage = "initialize"
        service_deadline = startup.limit(cap=60)
        diagnostics = taskbridge.MCPListDiagnostics()
        try:
            url = server.get("url")
            if server.get("transport", "streamable-http") != "streamable-http" or not isinstance(url, str) or not url:
                raise ValueError("unsupported MCP server descriptor")
            client = taskbridge.MCPClient(session, url, timeout_sec=60)
            await client.initialize(deadline=service_deadline)
            stage = "list"
            definitions = await client.list_tools(deadline=service_deadline, diagnostics=diagnostics)
        except (taskbridge.Cancelled, asyncio.CancelledError):
            raise
        except taskbridge.MCPPaginationError:
            reports.append(MCPRegistration(label, "incomplete", "pagination"))
            await session.log(f"MCP {label} incomplete: pagination")
            continue
        except Exception as exc:
            reports.append(MCPRegistration(label, "unavailable", stage))
            await session.log(f"MCP {label} unavailable during {stage}: {type(exc).__name__}")
            continue
        registered, skipped = 0, diagnostics.invalid_definitions
        for index, definition in enumerate(definitions):
            try:
                service_deadline.require()
                spec = mcp_spec(name, client, definition)
                registry.register(spec)
                registered += 1
            except DeadlineExceeded:
                skipped += len(definitions) - index
                break
            except Exception as exc:
                skipped += 1
                await session.log(f"MCP {label} definition {index + 1} rejected: {type(exc).__name__}")
        status = ("partial" if registered else "unavailable") if skipped else "ready"
        reports.append(MCPRegistration(label, status, "register" if skipped else "complete", registered, skipped))
        await session.log(f"MCP {label} {status}: {registered} registered, {skipped} skipped")
    return tuple(reports)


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
