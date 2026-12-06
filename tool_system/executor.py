"""Dispatch registered tools; preserve task cancellation and return text results."""
import asyncio
import inspect
import json
import time
from contextlib import suppress
from copy import copy
from typing import Any

import taskbridge
from pydantic import BaseModel, ValidationError
from jsonschema.exceptions import ValidationError as JSONSchemaValidationError
from runtime_deadline import Deadline, DeadlineExceeded, OperationTimeout

from tool_system.errors import ToolDefinitionError, ToolNotFoundError
from tool_system.registry import ToolRegistry
from tool_system.mcp_adapter import format_mcp_result
from tool_system.types import ToolContext, ToolResult, ToolSession


class DeadlineSession:
    """Bind existing tool I/O to the current call budget without changing its protocol."""

    def __init__(self, session: ToolSession, deadline: Deadline):
        self.session = session
        self.deadline = deadline

    async def exec(self, command: str, /) -> dict[str, Any]:
        if isinstance(self.session, taskbridge.Session):
            return await self.session.exec(command, deadline=self.deadline)
        return await self.deadline.limit(cap=120).wait(lambda: self.session.exec(command), outcome_unknown=True)

    async def read_file(self, path: str, /) -> bytes:
        return await self.deadline.wait(lambda: self.session.read_file(path))

    async def write_file(self, path: str, data: bytes | str, /) -> int:
        if isinstance(self.session, taskbridge.Session):
            return await self.session.write_file(path, data, deadline=self.deadline)
        return await self.deadline.wait(lambda: self.session.write_file(path, data), outcome_unknown=True)

    async def log(self, text: str, /) -> None:
        with suppress(DeadlineExceeded, OperationTimeout):
            await self.deadline.wait(lambda: self.session.log(text))


def _serialize(value: Any) -> ToolResult:
    if isinstance(value, ToolResult):
        return value
    if isinstance(value, str):
        return ToolResult(True, value)
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return ToolResult(True, json.dumps(value, ensure_ascii=False, allow_nan=False))


class ToolExecutor:
    def __init__(self, registry: ToolRegistry, context: ToolContext) -> None:
        """Bind the executor to one task.

        Args:
            registry: Registry of available Python and MCP tools.
            context: Harness-provided TaskBridge session wrapper injected into
                Python tools that declare a ToolContext parameter.
        """
        self.registry = registry
        self.context = context
        self.workers: set[asyncio.Task] = set()

    def scoped(self, context: ToolContext) -> "ToolExecutor":
        executor = copy(self)
        executor.context = context
        return executor

    def _worker_finished(self, worker: asyncio.Task) -> None:
        self.workers.discard(worker)
        if not worker.cancelled():
            worker.exception()

    async def execute(self, name: str, arguments: object) -> ToolResult:
        """Validate arguments, execute a registered tool and serialize its result.

        Args:
            name: Registered tool name.
            arguments: Model-supplied JSON object; injected context is excluded.

        Returns:
            ToolResult with success state and text or controlled error message.
        """
        start = time.monotonic()
        deadline = self.context.deadline or Deadline(None)
        try:
            deadline.require()
            if not isinstance(arguments, dict):
                raise TypeError("arguments must be a JSON object")
            spec = self.registry.get(name)
            if spec.source == "python":
                model, handler = spec.input_model, spec.handler
                if model is None or handler is None:
                    raise ToolDefinitionError("missing Python handler/model")
                validated = model.model_validate_json(
                    json.dumps(arguments, allow_nan=False), strict=True)
                kwargs: dict[str, Any] = {key: getattr(validated, key) for key in model.model_fields}
                if spec.context_parameter:
                    kwargs[spec.context_parameter] = self.context
                if inspect.iscoroutinefunction(handler):
                    value = await deadline.wait(lambda: handler(**kwargs), outcome_unknown=not self.context.read_only)
                else:
                    deadline.require()
                    worker = asyncio.create_task(asyncio.to_thread(handler, **kwargs))
                    self.workers.add(worker)
                    worker.add_done_callback(self._worker_finished)
                    # Cancellation of the caller cannot interrupt a running thread.
                    value = await asyncio.shield(worker)
                result = _serialize(value)
            else:
                spec.metadata["validator"].validate(arguments)
                client = spec.metadata["client"]
                options = {"deadline": deadline} if self.context.deadline is not None else {}
                value = await client.call_tool(spec.metadata["original_name"], arguments, **options)
                if not isinstance(value, dict):
                    raise ValueError("MCP result must be an object")
                is_error = value.get("isError", False)
                if not isinstance(is_error, bool):
                    raise ValueError("MCP isError must be a boolean")
                result = ToolResult(not is_error, format_mcp_result(value))
        except (taskbridge.Cancelled, asyncio.CancelledError):
            raise
        except DeadlineExceeded:
            result = ToolResult(False, "tool budget exhausted", status="budget_exhausted")
        except OperationTimeout as exc:
            if exc.outcome_unknown:
                result = ToolResult(False, "operation timed out; outcome unknown", status="outcome_unknown")
            else:
                result = ToolResult(False, "operation timed out", status="timeout")
        except ValidationError as exc:
            errors = exc.errors(include_input=False, include_context=False, include_url=False)
            result = ToolResult(False, f"invalid arguments: {json.dumps(errors, ensure_ascii=False)}")
        except JSONSchemaValidationError as exc:
            result = ToolResult(False, f"invalid MCP arguments at {list(exc.absolute_path)} ({exc.validator})")
        except taskbridge.TaskError as exc:
            result = ToolResult(False, f"TaskError: {exc}")
        except ToolNotFoundError as exc:
            result = ToolResult(False, str(exc))
        except Exception as exc:
            # Do not disclose arbitrary exception messages or tracebacks (may contain credentials).
            result = ToolResult(False, f"{type(exc).__name__}: tool {name} failed")
        await self.context.session.log(f"tool {name}: {'ok' if result.ok else 'error'} ({time.monotonic() - start:.3f}s)")
        return result
