"""Original Minimal Agent tools, executing in the task container."""
from tool_system.decorator import tool
from tool_system.types import ToolContext


@tool
async def bash(command: str, context: ToolContext) -> str:
    """Run a bash command inside the task container (120 s limit).

    Args:
        command: Shell command to execute in the task working directory.
        context: Harness-injected context for executing commands in the task container via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Exit code and command output.
    """
    result = await context.session.exec(command)
    return f"exit code {result['exit_code']}\n{result['output']}"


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
