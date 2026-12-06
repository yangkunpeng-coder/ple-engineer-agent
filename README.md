# PLE-EngineerAgent

面向 PLE 工程任务的 Agent Harness。项目复用 TaskBridge、Python Tool System、任务提供的 MCP、Context System 和任务内 Memory，目标是完成可验证的工程交付物。

## Agent Loop V1

`serve.py` 使用两个逻辑角色，复用同一个任务模型：

1. **Execution Agent** 以原始任务指令为目标，先检查输入，通过内部 `update_plan` 登记有序计划和完整交付物清单，再执行 Python 或 MCP 工具。
2. **Verification Agent** 在独立上下文使用只读工具检查交付物。Harness 核对必需文件和对应证据后才接受 `PASS`。
3. Execution Agent 已接入 Tool Discovery：初始只暴露 6 个 always-on、2 个 Discovery 控制工具和 `update_plan`，按需通过 BM25L 检索并加载完整 Schema；普通工具调用经过 Active Tool Set 门禁。Verifier 不使用 Discovery，继续独立只读。
4. 验证失败时，将问题反馈给 Execution Agent，进行最多一轮修复，再次验证；修复阶段复用同一 Discovery 状态。验证结果是 Agent 侧复核，不等同于官方 Evaluator。

每次运行使用独立 Memory 和 Context 目录。单调时钟 Deadline 管理模型及工具调用，Context 按预算调度截断、屏蔽与摘要。架构与边界见 [`docs/agent_loop_design.md`](docs/agent_loop_design.md) 和 [`docs/tool_discovery_design.md`](docs/tool_discovery_design.md)。

## 主要模块

| 路径 | 职责 |
|---|---|
| `serve.py` | 任务入口、Execution/Verification 调度及模型调用循环 |
| `agent_control.py` | 计划与交付物清单、角色规则和验证结论 |
| `verification.py` | 任务侧只读检查和交付物证据 |
| `runtime_deadline.py` | 任务、阶段与单次调用的时间预算 |
| `taskbridge.py` | PLE 运行协议和任务容器访问 |
| `tool_system/` | Python/MCP 工具注册、Schema、适配和执行 |
| `tools/` | 工程、文档、数据、CAD/BIM、验证和优化工具 |
| `context_system/` | 当前模型请求上下文、预算和历史归档 |
| `memory_system/` | 任务内 Markdown 工作记忆 |
| `tests/` | 单元、工具和 Agent 集成测试 |

## 配置

`submission.yaml` 是模型和启动配置入口。模型 API 由评测环境提供的 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY` 配置；`MODEL_NAME` 由运行环境提供。项目不增加额外模型或运行依赖。

主要预算参数位于 `serve.py`：验证预留时间、验证阶段时间、单轮修复时间和最大模型响应轮数。
