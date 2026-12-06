"""Original Minimal Agent tools, executing in the task container."""
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


@tool
async def bash(command: str, context: ToolContext) -> ToolResult:
    """Run a bash command inside the task container (120 s limit).

    Args:
        command: Shell command to execute in the task working directory.
        context: Harness-injected context for executing commands in the task container via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Exit code and command output, including reported timeout or truncation.
    """
    result = await context.session.exec(command)
    code, output = result.get("exit_code"), result.get("output")
    if type(code) is not int or not isinstance(output, str):
        return ToolResult(False, "invalid task command response")
    truncated = result.get("truncated") is True
    status = None
    if result.get("timed_out") is True:
        status = "timeout" if context.read_only else "outcome_unknown"
    content = f"exit code {code}\n{output}"
    if status is not None:
        content += "\n[task command timed out]"
    if status == "outcome_unknown":
        content += "\n[task command effects may have been applied]"
    if truncated:
        content += "\n[task command output was truncated]"
    return ToolResult(code == 0 and status is None, content, truncated=truncated, status=status)


@tool
async def read_file(path: str, context: ToolContext) -> str:
    """Read a text file in the task container.

    Args:
        path: File path in the task container.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        UTF-8 text, with invalid byte sequences replaced.
    """
    return (await context.session.read_file(path)).decode("utf-8", "replace")


@tool
async def write_file(path: str, content: str, context: ToolContext) -> str:
    """Create or overwrite a text file in the task container; create parent folders.

    Args:
        path: Output file path in the task container.
        content: Text content to write.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Number of bytes written and output path.
    """
    count = await context.session.write_file(path, content)
    return f"wrote {count} bytes to {path}"
