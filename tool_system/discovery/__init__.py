"""Task-scoped BM25 discovery and cumulative tool loading."""

from tool_system.discovery.active import ActiveToolSet
from tool_system.discovery.contracts import (
    ActiveToolBudgetExceeded,
    DiscoveryBatch,
    DiscoveryRefreshResult,
    DiscoverySearchLimitExceeded,
    InvalidDiscoveryQuery,
    InvalidToolSelection,
    ToolDiscoveryControlResult,
    ToolDiscoveryError,
    ToolLoadAdmissionRejected,
    ToolLoadResult,
    ToolNotActive,
    ToolNotDiscovered,
    ToolRole,
    ToolSelection,
)
from tool_system.discovery.manager import ToolDiscoveryConfig, ToolDiscoveryManager
from tool_system.discovery.tools import (
    DEFAULT_ALWAYS_ON_TOOL_NAMES,
    DISCOVER_TOOLS_NAME,
    DISCOVERY_CONTROL_TOOL_NAMES,
    DISCOVERY_INSTRUCTIONS,
    LOAD_TOOLS_NAME,
    discovery_control_tools,
    is_discovery_control_tool,
)

__all__ = [
    "ActiveToolBudgetExceeded",
    "ActiveToolSet",
    "DEFAULT_ALWAYS_ON_TOOL_NAMES",
    "DISCOVER_TOOLS_NAME",
    "DISCOVERY_CONTROL_TOOL_NAMES",
    "DISCOVERY_INSTRUCTIONS",
    "DiscoveryBatch",
    "DiscoveryRefreshResult",
    "DiscoverySearchLimitExceeded",
    "InvalidDiscoveryQuery",
    "InvalidToolSelection",
    "LOAD_TOOLS_NAME",
    "ToolDiscoveryConfig",
    "ToolDiscoveryControlResult",
    "ToolDiscoveryError",
    "ToolDiscoveryManager",
    "ToolLoadResult",
    "ToolLoadAdmissionRejected",
    "ToolNotActive",
    "ToolNotDiscovered",
    "ToolRole",
    "ToolSelection",
    "discovery_control_tools",
    "is_discovery_control_tool",
]
