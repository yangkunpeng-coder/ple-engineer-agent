"""Mark functions without registering them or wrapping their execution."""
from typing import Any, TypeVar, overload
from collections.abc import Callable

from tool_system.errors import ToolDefinitionError

# Returning the same callable type preserves both sync and async signatures,
# including overloads, keyword-only arguments and concrete return types.
F = TypeVar("F", bound=Callable[..., Any])


@overload
def tool(func: F, *, name: str | None = None) -> F: ...


@overload
def tool(func: None = None, *, name: str | None = None) -> Callable[[F], F]: ...


def tool(func: F | None = None, *, name: str | None = None) -> F | Callable[[F], F]:
    """Mark a function using @tool or @tool(name='unique_name').

    Args:
        func: Function to mark directly, or None to return a decorator.
        name: Optional registered name; defaults to the function name.

    Returns:
        The original marked function or a decorator that marks it unchanged.
    """
    def mark(fn: F) -> F:
        if not callable(fn):
            raise ToolDefinitionError("@tool requires a callable")
        setattr(fn, "__ple_tool__", {"name": name if name is not None else fn.__name__})
        return fn

    return mark if func is None else mark(func)
