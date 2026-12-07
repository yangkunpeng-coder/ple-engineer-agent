# PLE-EngineerAgent

面向 Physical-Engineering's Last Exam（PLE）的 Python Agent Harness。模型理解约束、规划步骤并解释结果，Python 工具负责输入和适用范围明确的计算与检查。Harness 在 Agent 容器内调度两者，经 TaskBridge 读取工程资料、调用任务 MCP，将交付物写入任务容器并在预算内复核。

项目以 **29 个公开开发任务**为样本，Registry 已注册 **126 个 Python 工具**，覆盖工程计算、CAD/BIM、文档与表格处理、优化排程和交付校验。 [Python 工具清单](docs/tool_catalog.md)

## 核心设计与工程贡献

### Tool System 把工具发现、Schema 加载和执行授权连在一起

- Python 工具按显式模块清单注册，Schema 来自函数类型注解和参数说明。Executor 校验参数并注入 TaskBridge 等运行时能力。Catalog 从 Registry 生成，可用命令检查文档与注册项是否一致。
- 初始请求默认提供 6 个常驻工具，以及 `discover_tools`、`load_tools` 和 `update_plan`。`discover_tools` 用本地 BM25L 返回精简候选卡片。模型选定工具后，`load_tools` 把待加载的 Schema 计入下一轮完整请求。预算允许才将工具加入本任务的累计 Active Tool Set，实际调用仍要校验权限。
- MCP 工具和 Python 工具共同注册。Harness 按协议分页获取 MCP 工具，向执行角色报告无效游标、列表不完整或单个工具注册失败，同时保留可用服务和 Python 工具。工具描述与返回结果只作为任务数据，调用权限由 Harness 控制。

离线评测以 29 个任务的标题和摘要为查询，用人工标注的相关工具衡量候选排序。增强索引的 **HitRate@5 为 93.1%**，**MRR@10 为 76.6%**。 [工具系统设计](docs/tool_system_design.md) · [Tool Discovery 设计](docs/tool_discovery_design.md) · [BM25L 评测报告](docs/tool_retrieval_bm25_report.md)

### Memory System 让关键工程事实能在长任务中复用

- `MEMORY.md` 的 `TASK`、`KNOWLEDGE` 和 `STATE` 分别记录目标、工程事实与决策、进度与未决事项。执行角色用 `memory_read`、`memory_write`、`memory_update` 管理记忆，按规范保留关键数值、单位、适用条件和证据位置。
- 局部更新须唯一匹配旧文本，再原子替换文件。达到 8 KiB 提示整理，超过 16 KiB 拒绝写入。原始资料留在任务文件中，记忆记录结论和出处。
- Loop 管当前计划，Memory 保存跨步骤复用的事实，Context 归档原始消息。每次 `solve()` 使用独立目录 `runtime/tasks/<run>/`，其中的记忆与各角色历史随任务清理。 [Memory System 设计](docs/memory_system_design.md)

### Context Management 压缩模型输入，保留原始记录和消息配对

Context 先归档原始消息，再组装本轮输入。估算计入原始任务、当前计划和实际发送的工具 Schema，用模型返回的输入 Token 用量校准。压缩保留工具调用与结果的 `tool_call_id` 配对，以及供应商要求的消息字段。

| 压缩层级 | 处理方式 |
| --- | --- |
| **L1 截断** | 超长工具结果进入模型输入时，只保留首尾和截断标记。 |
| **L2 屏蔽** | 旧工具结果可替换为简短的归档引用。 |
| **L3 摘要** | 复用任务模型整理早期交互，调用时禁用工具。检查覆盖范围、历史版本和输出预算，确认缩短输入后才采用摘要。 |

常规请求按预算逐级压缩。供应商明确报告上下文溢出时，Loop 可在预算内进一步压缩，限次重试。原始归档供本次运行引用和复查。 [Context System 设计](docs/context_system_design.md)

### Agent Loop 用交付物和检查证据决定如何收尾

Execution Agent 和 Verification Agent 共用任务模型。执行角色先只读检查输入，再用 `update_plan` 登记有序步骤和交付物清单。清单须列出必需目录中的实际文件，更新计划时提交完整清单和新修订号。

[![Agent Loop 的任务执行、独立复核和一次修复流程](docs/images/agent-loop.svg)](docs/images/agent-loop.svg)

Verifier 用独立上下文和只读工具检查交付物。证据覆盖必需路径、达到检查深度且对应当前计划版本时，Harness 才接受 `PASS`。目录列表只提供元数据，内容验收要检查对应文件。证据不足时报告无法判定。明确失败且时间允许时，执行角色最多修复一轮。

任务、阶段与调用共享单调时钟 Deadline。Loop 为复核和收尾预留时间，每次模型请求和每个工具调用前重算剩余预算。远端调用超时且效果未确认时，记录结果未知并阻止相同调用再次派发。 [Agent Loop 设计](docs/agent_loop_design.md)

## 快速开始

在 Linux 或 WSL Ubuntu 的仓库根目录，用 `uv` 创建与评测一致的 Python 3.12 环境。

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
uv pip install --python .venv/bin/python pytest
```

### 运行本地检查

```bash
.venv/bin/python -B -m pytest -q -p no:cacheprovider
.venv/bin/python -B -m tool_system.catalog --check
```

本地回归用模拟模型响应和任务会话检查工具权限、计划与验收证据、Context 溢出恢复和 Deadline。缺少可选依赖 `ifcopenshell` 时会跳过两个原生 IFC 测试。真实模型、外部 MCP 和官方任务得分需在评测环境验证。

### 复现工具检索评测

```bash
report_dir="$(mktemp -d)"
.venv/bin/python -B scripts/evaluate_tool_retrieval.py --output "$report_dir/tool-retrieval.md"
```

报告写入临时目录。 [评测样本](tests/fixtures/tool_retrieval_eval.json)

## 接入 PLE 任务环境

评测端通过 WebSocket 建立任务会话，提供任务指令、工作区、时间限制和可用的 MCP 服务。交付物写到任务指定路径。评测模型、依赖安装和启动入口见 [提交配置](submission.yaml)。

本地联调先设置环境变量，再启动 Harness。

| 环境变量 | 用途 |
| --- | --- |
| `MODEL_NAME` | 传给模型 API 的模型标识 |
| `OPENAI_BASE_URL` | 兼容 OpenAI Chat Completions 的模型服务地址 |
| `OPENAI_API_KEY` | 模型服务凭据 |
| `PORT` | WebSocket 服务端口，默认为 `8765` |
| `CONTEXT_HARD_INPUT_BUDGET` | 可选。填写扣除输出和推理预留后的已知输入 Token 硬上限 |

```bash
.venv/bin/python serve.py
```

服务启动后等待评测任务。TaskBridge 在任务容器中用 Linux Bash、系统工具和 `/proc/self/fd` 执行只读检查。

## 源码导航

| 路径 | 职责 |
| --- | --- |
| [`serve.py`](serve.py) · [`agent_control.py`](agent_control.py) | 运行入口、角色调度、计划与交付物清单 |
| [`taskbridge.py`](taskbridge.py) · [`verification.py`](verification.py) · [`runtime_deadline.py`](runtime_deadline.py) | 评测协议、只读检查、验收证据与时间预算 |
| [`tool_system/`](tool_system/) · [`tools/`](tools/) | 工具注册、检索、执行与工程工具实现 |
| [`memory_system/`](memory_system/) · [`context_system/`](context_system/) | 任务记忆、原始归档、消息组装和预算控制 |
| [`tests/`](tests/) · [`docs/`](docs/) | 单元及集成测试、架构设计和工具 Catalog |

开发与维护约定见 [AGENTS.md](AGENTS.md)。

## 第三方来源

本项目基于 PLE Minimal Agent 扩展，基线文件保留原版权声明。BM25L 适配自 deepset Haystack，归属和授权见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 和 [Apache License 2.0](LICENSES/Apache-2.0.txt)。
