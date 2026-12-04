# PLE-EngineerAgent Tool System 设计方案

- 版本：V1.0（初版实施基线）
- 基础：用户提供的 Minimal Agent（`minimal-agent.zip`，基线提交 `dd20d4b`）
- 研发路线：先固定工具系统，再用 29 道任务逐步增加和完善 Python 工具库。
- 管理文档仅两份：本文件与 `docs/tool_catalog.md`（工具清单自动生成）。

> **Memory V1.0 集成：** `ToolContext` 新增可选 `memory` 字段，注册三个 Agent 本地记忆工具。此类工具不通过 TaskBridge，仍复用现有 Registry、Schema 和 Executor；详见 [Memory System 设计](memory_system_design.md)。

## 1. 目标与边界

保留 Minimal Agent 的 `solve(session)`、模型接口、重试、上下文截断、收尾流程和 TaskBridge 协议。新增工具系统负责 Python 工具的定义、注册、加载、Schema 生成和执行；复用竞赛提供的 MCP 服务和现有 `taskbridge.MCPClient`，不开发 MCP Server。

每个任务创建独立 Registry，加载全部已启用的 Python 工具与该任务实际可连接的 MCP 工具，每次模型请求发送完整列表。LLM 自行选择调用哪个工具。不做语义检索、按任务筛选、动态发现、自动安装依赖或多智能体工作流。

保留官方原有 `bash`、`read_file`、`write_file` 工具及其名称和使用方式。禁止新增在 Agent 自身进程中直接执行模型任意代码的工具；原有 Bash 经 TaskBridge 在 Task Container 执行的能力不受影响。

## 2. 目录与模块职责

以下是初版实际目录；未来专业工具目录按需求增加，不预建空文件。

```text
ple-engineer-agent/
├── serve.py                   # 原 Agent Loop，接入 Tool System
├── taskbridge.py              # 官方通信协议，不修改
├── submission.yaml            # 原部署入口，不修改
├── requirements.txt           # 增加 Schema / 参数校验依赖
├── docs/
│   ├── tool_system_design.md  # 架构基线
│   └── tool_catalog.md        # 自动生成的 Python 工具清单
├── tool_system/
│   ├── __init__.py
│   ├── types.py               # ToolSpec / ToolContext / ToolResult
│   ├── decorator.py           # @tool，仅标记函数
│   ├── schema.py              # Docstring + Type Hints → Pydantic / JSON Schema
│   ├── registry.py            # 工具字典，检查名称冲突
│   ├── loader.py              # 按显式模块清单导入、收集和注册
│   ├── executor.py            # 参数校验、统一调用、结果与异常
│   ├── mcp_adapter.py         # TaskBridge MCP 接入、命名与结果适配
│   ├── llm_adapter.py         # Chat Completions 工具格式
│   ├── errors.py              # 工具定义及查询异常
│   └── catalog.py             # 从实际 Registry 生成 Markdown 清单
├── tools/
│   ├── __init__.py
│   ├── bootstrap.py           # 显式工具模块清单
│   ├── builtin.py             # 原始 3 个 Minimal Agent 工具
│   └── data/
│       ├── __init__.py
│       ├── json_tools.py
│       ├── csv_tools.py
│       └── statistics.py
└── tests/tool_system/
    ├── test_system.py
    └── test_agent_integration.py
```

未来按能力领域扩展 `tools/document/`、`tools/image/`、`tools/cad_bim/`、`tools/engineering/`、`tools/optimization/`、`tools/verification/` 等。一个 Python 文件可以包含一个或多个工具与普通辅助函数；Registry 不依赖物理文件划分。不要按题号制作专用求解器。

## 3. 工具定义标准

正常开发者不必手填工具名称、描述和 JSON Schema。

```python
from tool_system.decorator import tool


@tool
def multiply(value: float, factor: float = 1.0) -> float:
    """Multiply a numeric value by a dimensionless factor.

    Args:
        value: Numeric input in its original units.
        factor: Dimensionless multiplier; defaults to one.

    Returns:
        Product in the same units as value.
    """
    return value * factor
```

规则：

- `@tool` 标记函数，不在 import 时操作全局 Registry，不改变函数本身。只有被标记且在模块中定义的函数才被加载。
- 默认函数名作为工具名称；可用 `@tool(name="unique_name")` 覆盖。使用英文 snake_case；名称必须唯一、长度 1–64、仅字母数字、下划线和连字符。
- Google Style Docstring 必须有功能描述、每个函数参数（包括注入的 `ToolContext`）的非空 `Args` 描述及 `Returns`。英文描述推荐用于英文任务。说明业务意义、单位、输入格式、适用范围及限制；不要只写数据类型。
- 参数与返回值必须有类型注解；默认值决定是否必填。无参数工具可以省略 `Args`。支持普通命名参数和 keyword-only 参数，不支持 `*args`、`**kwargs`、positional-only 参数。禁止无类型或直接 `Any` 参数。
- 第一版用 `inspect`、`typing`、轻量 Google Docstring 解析器和 Pydantic v2；只支持规范的 `Args:`、`Returns:` 与缩进续行，不追求完整 Google/NumPy/Sphinx 语法兼容。复杂参数使用 Pydantic BaseModel、Field、Literal、Annotated 等。
- 参数校验统一通过 Pydantic；`extra=forbid`（顶层）、严格 JSON 类型校验。嵌套模型如需禁止额外字段，自己设置 `ConfigDict(extra="forbid")`。工程语义约束与单位仍由工具开发者负责。
- `Returns` 用于文档和工具清单；目前只向模型发送输入 Schema，不生成输出 Schema。工具必须返回字符串、JSON 可序列化对象、Pydantic 对象或 ToolResult。
- `ToolContext` 参数由 Executor 注入，不出现在模型 Schema 中。必须在 `Args:` 说明其用途、由 Harness 注入且不由 LLM 提供；`build_spec()` 对所有参数统一检查描述，缺失、空白、重复或未知参数说明均拒绝注册。需要任务 I/O 的工具使用 `async def` 与 `context.session`；普通计算用 `def`。

## 4. 内部接口与调用流程

`ToolSpec` 保存 `name`、`description`、`input_schema`、`source`、`handler`、`input_model`、`context_parameter` 与 `metadata`。Python 工具保存函数及校验模型；MCP 工具保存原始服务名称、原始工具名、客户端及 JSON Schema validator。内部定义独立于模型 API。

`ToolRegistry` 提供 `register(spec)`、`get(name)`、`get_all()`、`list_names()`。Python 定义不合规范或重复注册时立即报错，不静默覆盖。Registry 不扫描目录、不筛选工具、不执行工具。

`load_python_tools(registry, TOOL_MODULES)` 导入 `tools/bootstrap.py` 中明确列出的模块，收集标记函数，由 `schema.build_spec()` 生成 ToolSpec 后注册。新文件只需在 bootstrap 增加一条模块路径；同一文件增加工具不需修改清单。

`register_mcp_tools(registry, session)` 读取当前任务的 `session.mcp_servers`，复用 `MCPClient.initialize()`、`list_tools()` 和 `call_tool()`。对外工具名称使用 `mcp_<server>_<original_name>`，非法字符或超长名称使用清洗及稳定哈希后缀，保留原名用于实际调用。服务器初始化/列举失败或单个定义无效时记录日志并保留其他可用工具；不默默覆盖重名。无 MCP 的任务直接使用 Python 工具。初版只支持现有 Streamable HTTP 接口。

`to_llm_tools(registry)` 输出 OpenAI-compatible Chat Completions 的 `type/function/name/description/parameters` 格式。第一版不按数量限制或筛选工具；若真实模型 API 拒绝完整工具列表，须记录实际限制并另行决策，不在 V1.0 暗中改变全量暴露策略。

`ToolExecutor.execute(name, arguments)` 根据注册表查找工具，校验参数，注入上下文，然后调用 Python handler（异步直接 await，同步在线程中运行）或原 MCP 客户端。结果统一为 `ToolResult(ok, content)`，由当前入口交给 Context System 先归档再按预算截断超长文本；工具系统不管理上下文压缩。TaskBridge 取消和 asyncio 取消必须继续向上传播。普通异常转换为错误结果，避免整个 Agent 因一个工具出错而退出；日志记录工具名、状态、耗时，不记录原始模型参数。

```text
solve(session)
  ├─ 创建任务独立 Registry
  ├─ Loader → Python 模块 → @tool → Schema → Registry
  ├─ MCP Adapter → 当前任务 MCP → Registry
  ├─ LLM Adapter → 全部工具定义 → LLM
  └─ Agent Loop
       └─ Tool Call → Executor → Registry 查询 + 参数校验
           ├─ Python handler（可注入 TaskBridge session）
           └─ MCPClient.call_tool（保留原始工具名）
                 ↓
             ToolResult → clip → LLM → 下一轮
```

## 5. 执行环境、可靠性和已知边界

Agent Container 和 Task Container 是分开的，不假设共享文件系统和 Python 依赖。普通 Python 计算在 Agent 容器；任务文件使用 `context.session.read_file/write_file/exec`。TaskBridge 单次读取上限等协议约束不变。大文件应按任务需求通过 TaskBridge/任务端脚本处理；不要把完整二进制放进模型上下文。只应访问任务授权的输入、工作目录与交付路径；V1 保留官方 Bash 和文件访问权限，不添加不符合任务要求的硬性路径前缀限制，也不声称 Registry 提供文件沙箱。

初版模型结果仍为文本：MCP 文本、结构化数据和资源引用会返回，图像/音频/二进制内容只返回省略提示。后续若任务需要模型直接看图，单独扩展多模态结果链路，不隐式改变现有 Loop。

Python 同步工具在线程中执行，不能强制终止线程。工具应有限、可预测，耗时计算和独立进程超时控制后续按任务需要建设。MCP 初始化/列表每服务有最多 60 秒的本地等待预算，MCP 请求沿用 TaskBridge 超时与会话取消；没有全局重试、复杂沙箱或自动依赖安装。

当前新增依赖仅 Pydantic 和 jsonschema（以及它们正常的传递依赖）；保留现有模型 SDK 与 WebSocket 版本。真实模型是否接受所有 MCP/Pydantic Schema 关键字、实际网关工具数量及兼容性必须通过竞赛环境验证，不能由离线单测代替。

### 5.1 资源与模型使用硬性约束（Task 05 起）

- 只使用竞赛允许的主 LLM 进行理解、规划和判断。Python 工具不得另行调用、下载或部署其他大模型或远程 AI 服务；默认 CPU-only、离线运行，不依赖 GPU。
- 优先采用现有依赖、传统计算机视觉、数学公式、空间索引、稀疏搜索和确定性算法。新增依赖前评估安装体积、内存、CPU、运行环境和实际收益；避免在 Agent 和 Task 两边重复安装大型库。
- 对组合搜索、图搜索、优化、图像处理和批量 I/O 设置明确的输入尺寸、节点数、迭代数或计算次数上限。超限时返回可理解的错误或预算耗尽状态，不将不完整结果冒充有效解；不能依赖线程取消来强制中断同步算法。
- 避免密集三维体素、无界搜索和大量中间副本。优先使用稀疏坐标层、局部区域、分批处理和候选筛选；返回摘要或任务端文件路径而非大量原始数据。不得在日志或上下文写入完整二进制文件。
- 实际 CPU、内存、存储、网络、求解时限及依赖约束以当前任务公开配置和交付合同为准。Agent 资源与 Task 资源分开判断，不能把 Task 配置当作 Agent 的资源保证。任务要求自包含脚本时，脚本必须独立于 Harness，只依赖任务允许的库，并满足规定的运行时限制。
- 新工具测试覆盖预算边界和失败状态；离线小样例不代表完整任务在指定资源预算内通过。性能和真实得分仍需以 PLE Evaluator 实测为准。

## 6. 工具库迭代流程

初版只提供原 3 个工具及 3 个示例自研通用工具（JSON 结构、CSV 预览、数值统计），用于验证全链路，不代表 29 道题所需的工具已经齐备。

每次研究新任务时，将任务原始说明、输入材料概览、当前本文件与最新 `tool_catalog.md` 提供给 ChatGPT；需要判断已有工具实现时，再提供相关 Python 文件。分析输出以复用、修改、新增工具为核心，并说明目标文件、函数签名、输入输出、依赖、实现和测试要求。优先复用或扩展通用工具，避免硬编码题目答案、评分逻辑和特定测试数据。经用户确认后交付工具 patch，更新相关测试和清单；运行任务后根据实际失败原因继续迭代。

只维护两份管理文档：

| 文件 | 更新条件 |
|---|---|
| `docs/tool_system_design.md` | 架构、接口或工具系统规范发生变化时 |
| `docs/tool_catalog.md` | 每次新增、修改或删除 Python 工具时，由实际加载代码自动生成 |

新工具开发步骤：新增或修改 `tools/` 中的函数；新模块加入 `TOOL_MODULES`；增加独立单元测试；运行 `python -m tool_system.catalog`；运行测试并检查 `python -m tool_system.catalog --check`；再执行真实任务。工具模块变动不应要求修改 Agent Loop。

## 7. 验收与命令

```bash
.venv/bin/python -m unittest discover -s tests/tool_system -v
.venv/bin/python -m tool_system.catalog --check
```

核心验收：多工具同模块注册、跨文件加载、辅助函数不暴露、Schema 与注释自动生成、默认值和约束、重复名称检测、参数错误与执行错误可反馈、原 Bash/文件读写可用、任务 MCP 分页注册与调用、任务会话隔离、完整工具定义送入模型、工具结果进入下一轮 Loop。真实模型 API、真实 MCP 网关与 29 道任务回归另行执行。

本文件为后续工具系统设计基线。需求变化时先更新本文件，再修改架构；常规增加工具只需更新工具库、测试与工具清单。
