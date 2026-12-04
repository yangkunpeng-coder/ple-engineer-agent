"""Generate the tracked Python tool catalog from the same loader used by Agent."""
import argparse
import json
from pathlib import Path

from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tools.bootstrap import TOOL_MODULES


def render_catalog() -> str:
    registry = ToolRegistry()
    load_python_tools(registry, TOOL_MODULES)
    lines = ["# PLE-EngineerAgent Python 工具清单", "",
             "本文件由 `python -m tool_system.catalog` 自动生成，请勿手工编辑。",
             "包含原 Minimal Agent 工具与自研工具；任务 MCP 工具随会话加载，不在此静态清单中。",
             "", f"当前 Python 工具总数：**{len(registry.get_all())}**。", ""]
    for spec in registry.get_all():
        execution_context = ("Agent Memory Store 注入" if spec.metadata["module"] == "tools.memory"
                             else "TaskBridge 会话注入" if spec.context_parameter else "Agent Python")
        lines.extend([f"## `{spec.name}`", "", f"- 模块：`{spec.metadata['module']}`",
                      f"- 描述：{spec.description}",
                      f"- 返回：{spec.metadata['returns']}",
                      f"- 执行上下文：{execution_context}",
                      "", "```json", json.dumps(spec.input_schema, ensure_ascii=False, indent=2),
                      "```", ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if catalog is outdated")
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / "docs" / "tool_catalog.md"
    content = render_catalog()
    if args.check:
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            parser.exit(1, "tool_catalog.md is outdated; regenerate it\n")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
