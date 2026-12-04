"""Load explicitly listed Python modules and collect their marked functions."""
import importlib
import inspect
from collections.abc import Iterable

from tool_system.registry import ToolRegistry
from tool_system.schema import build_spec


def load_python_tools(registry: ToolRegistry, modules: Iterable[str]) -> None:
    """Register locally defined marked functions from explicit modules.

    Args:
        registry: Per-task registry receiving validated Python tool specs.
        modules: Importable module names selected by the bootstrap list.

    Returns:
        None. Invalid definitions raise an error during loading.
    """
    for module_name in modules:
        module = importlib.import_module(module_name)
        for _, fn in inspect.getmembers(module, inspect.isfunction):
            if fn.__module__ == module.__name__ and hasattr(fn, "__ple_tool__"):
                registry.register(build_spec(fn))
