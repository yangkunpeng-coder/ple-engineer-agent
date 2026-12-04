# PLE-EngineerAgent

面向 PLE 工程任务的 Agent Harness。项目复用 TaskBridge、Python Tool System、任务提供的 MCP、Context System 和任务内 Memory，目标是完成可验证的工程交付物。

## Agent Loop V1

`serve.py` 使用两个逻辑角色，复用同一个任务模型：

1. **Execution Agent**：以原始任务指令为固定目标，先检查输入，通过内部 `update_plan` 登记有序计划，再调用现有 Python/MCP 工具执行。只有新证据实质改变剩余方案时才更新计划。
2. **Verification Agent**：在独立上下文中检查实际交付物，只使用只读检查工具，输出 `PASS` 或具体 `FAIL` 问题。
3. 验证失败时，将问题反馈给 Execution Agent，进行最多一轮修复，再次验证。验证结果是 Agent 侧复核，不等同于官方 Evaluator。

架构与边界见 [`docs/agent_loop_design.md`](docs/agent_loop_design.md)。

## 主要模块

| 路径 | 职责 |
|---|---|
| `serve.py` | 任务入口、Execution/Verification 调度及模型调用循环 |
| `agent_control.py` | 计划状态、内部计划工具、验证结果解析和只读 Shell 规则 |
| `taskbridge.py` | PLE 运行协议和任务容器访问 |
| `tool_system/` | Python/MCP 工具注册、Schema、适配和执行 |
| `tools/` | 工程、文档、数据、CAD/BIM、验证和优化工具 |
| `context_system/` | 当前模型请求上下文、预算和历史归档 |
| `memory_system/` | 任务内 Markdown 工作记忆 |
| `tests/` | 单元、工具和 Agent 集成测试 |

## 配置

`submission.yaml` 是模型和启动配置入口。模型 API 由评测环境提供的 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY` 配置；`MODEL_NAME` 由运行环境提供。项目不增加额外模型或运行依赖。

主要预算参数位于 `serve.py`：验证预留时间、验证阶段时间、单轮修复时间和最大模型响应轮数。
