# PLE-EngineerAgent 工具系统总结 / Tool System Summary

> **版本基线 / Baseline:** Minimal Agent + Tool System v1.0 + Task 01–29 + WarningFix v1.0–v1.5  
> **文档定位 / Purpose:** 第一阶段工具库能力总结、接口参考与后续 Harness 研发依据。  
> **统计口径 / Scope:** 以从 Minimal Agent 连续应用全部 36 份 Patch 后重建的源码树及其生成的 `docs/tool_catalog.md` 为准。  
> **语言 / Language:** 中文与英文双语；工具名、模块路径、API 标识符保留英文。

> **Memory V1.0 更新：** 本文保留上述历史工具库基线统计。新增 `tools.memory` 后，当前 Registry 为 126 个静态 Python 工具、81 个加载模块；三个新增工具注入本地 Memory Store，不进行 TaskBridge 文件访问。现行接口以 `docs/tool_catalog.md` 为准，记忆设计见 `docs/memory_system_design.md`。

------------------------------------------------------------------------

## 摘要 / Executive Summary

**中文。** PLE-EngineerAgent 在 Minimal Agent 的任务执行循环和 TaskBridge 通信基础上，建立了统一的 Python 工具系统，并围绕 29 个工程任务逐步扩展工具库。最终基线包含 **123 个静态 Python 工具**，分布在 **80 个已加载工具模块**中；工具覆盖任务文件操作、结构化数据、工程文档、CAD/BIM、空间路由、图像分析、电气与电缆、排水与冷却、CFD/火灾模拟、岩土基础、结构横隔板、估算成本、施工资源优化和证据验证。工具系统保留任务提供的 MCP 接口，通过当前 TaskBridge 会话动态加载 MCP 工具；MCP 工具不计入 123 个静态 Python 工具。

**English.** PLE-EngineerAgent extends the Minimal Agent task loop and TaskBridge transport with a unified Python tool system. The final baseline contains **123 static Python tools** across **80 loaded tool modules**, built incrementally against 29 engineering tasks. Capabilities cover task I/O, structured data, engineering documents, CAD/BIM, spatial routing, raster analysis, electrical and cable engineering, drainage and cooling, CFD/fire simulation, geotechnical and foundation checks, structural diaphragms, estimating, construction-resource optimization, and evidence verification. Task-provided MCP tools are loaded dynamically through the active TaskBridge session and are **not included** in the 123-tool static Python count.

### 关键指标 / Key Figures

| 指标 / Metric                                                           | 最终基线 / Final baseline |
|-------------------------------------------------------------------------|--------------------------:|
| 静态 Python 工具 / Static Python tools                                  |                   **123** |
| 工具模块 / Loaded tool modules                                          |                    **80** |
| Python 源文件 / Python source files                                     |                   **138** |
| `tools/` Python 文件 / Python files under `tools/`                      |                        89 |
| `tool_system/` Python 文件 / Tool-system Python files                   |                        11 |
| 测试 Python 文件 / Test Python files                                    |                        36 |
| TaskBridge 注入会话的工具 / Tools requiring injected TaskBridge context |                    **58** |
| 不需要注入会话的工具 / Tools without injected session context           |                    **65** |
| 任务数 / Engineering tasks                                              |                    **29** |
| 29 个任务新增工具 / Tools added across Tasks 01–29                      |                   **117** |
| WarningFix 维护补丁 / WarningFix maintenance patches                    |         **6 (v1.0–v1.5)** |

**重要口径 / Counting note:** 123 是 `docs/tool_catalog.md` 中由最终 Registry 生成的静态 Python 工具数；它不是 MCP 工具数，也不是 Python 文件数。每个工具可以与同模块中的辅助函数共存。所有 123 个工具的输入参数 Schema 由实际注册代码生成，完整接口以 `docs/tool_catalog.md` 为准。

------------------------------------------------------------------------

## 目录 / Contents

1.  [项目概述 / Project Overview](#1-项目概述--project-overview)
2.  [工具系统架构 / Tool System Architecture](#2-工具系统架构--tool-system-architecture)
3.  [工具能力总览 / Capability Inventory](#3-工具能力总览--capability-inventory)
4.  [123 个工具分类说明 / Catalog of 123 Tools](#4-123-个工具分类说明--catalog-of-123-tools)
5.  [典型工具链 / Representative Toolchains](#5-典型工具链--representative-toolchains)
6.  [29 个任务与工具映射 / Task-to-Tool Mapping](#6-29-个任务与工具映射--task-to-tool-mapping)
7.  [算法与计算方法 / Algorithms and Computational Methods](#7-算法与计算方法--algorithms-and-computational-methods)
8.  [运行环境、依赖与资源约束 / Runtime, Dependencies, and Resource Constraints](#8-运行环境依赖与资源约束--runtime-dependencies-and-resource-constraints)
9.  [测试与代码质量 / Testing and Code Quality](#9-测试与代码质量--testing-and-code-quality)
10. [版本演进 / Development and Version History](#10-版本演进--development-and-version-history)
11. [能力边界与风险 / Capability Boundaries and Risks](#11-能力边界与风险--capability-boundaries-and-risks)
12. [下一阶段建议 / Recommendations for the Next Phase](#12-下一阶段建议--recommendations-for-the-next-phase)
13. [附录 / Appendices](#13-附录--appendices)

------------------------------------------------------------------------

## 1. 项目概述 / Project Overview

### 1.1 研发目标 / Development Goal

**中文。** 目标不是为每道题编写一个独立 Agent，也不是把工程判断交给额外 AI 模型，而是建设一套可持续扩展的 Python 工具库：LLM 负责理解任务、选择工具、组织步骤和解释证据；Python 工具负责可重复的文件处理、数据转换、几何计算、工程公式、数值求解、候选筛选和约束校验。工具优先采用确定性、可测试、资源边界明确的实现。

**English.** The goal is not to build a separate agent for every task or delegate engineering calculations to additional AI models. It is to maintain a reusable Python tool library. The LLM interprets the task, selects tools, sequences work, and explains evidence; Python tools perform repeatable file handling, data transformation, geometry operations, engineering calculations, numerical solving, candidate screening, and constraint checks. Implementations favor deterministic behavior, testability, and explicit resource bounds.

### 1.2 研发范围与来源 / Scope and Inputs

- 基础工程：用户提供的 Minimal Agent，保留 `solve(session)` 主循环、模型接口、重试/收尾逻辑和 TaskBridge 通信协议。  
  Base: the supplied Minimal Agent; its `solve(session)` loop, model interface, retry/wrap-up behavior, and TaskBridge transport are retained.
- 工具系统：新增 `tool_system/`，负责工具定义、Schema 生成、加载、注册、MCP 适配、执行和 Catalog 生成。  
  Tool System: `tool_system/` handles tool definitions, schema generation, loading, registration, MCP adaptation, execution, and catalog generation.
- 工具库：新增 `tools/` 下的基础、数据、文档、CAD/BIM、图像、工程、优化和验证工具。  
  Tool library: reusable tools under `tools/` for runtime, data, documents, CAD/BIM, images, engineering, optimization, and verification.
- 任务来源：29 个任务的任务说明、任务资料概览及逐题工具 Patch。任务域统计为 Civil 9、Electrical 9、Mechanical 7、Structural 4。  
  Task source: the 29 task briefs, task-data overview, and per-task patches. The task-card domains are Civil 9, Electrical 9, Mechanical 7, and Structural 4.

### 1.3 任务环境元数据 / Task Environment Metadata

29 份任务卡记录的资源配置并不完全相同：CPU 为 2 或 4；内存为 4,096、8,192 或 12,288 MB；`agent_timeout_min` 均为 360。**这些是任务卡中的配置字段，不应直接解释为 Agent 容器在所有运行环境下都能独占获得的资源保证。** 29 个任务中有 12 个配置了 MCP server，其余任务没有 MCP server 配置。

The 29 task cards do not all declare the same resources: CPU values are 2 or 4; memory values are 4,096, 8,192, or 12,288 MB; `agent_timeout_min` is 360 for all cards. **These are task-card metadata, not a universal guarantee of resources exclusively available to the Agent container.** Twelve task cards include MCP server configurations; the other seventeen do not.

------------------------------------------------------------------------

## 2. 工具系统架构 / Tool System Architecture

### 2.1 设计原则 / Design Principles

1.  **统一入口 / Unified interface:** Python 工具通过 `@tool` 定义，最终进入同一个 `ToolRegistry`。 / Python tools use `@tool` and are exposed through one `ToolRegistry`.
2.  **显式加载 / Explicit loading:** `tools/bootstrap.py` 中维护模块清单 `TOOL_MODULES`；不扫描整个目录，也不依赖 import 时的全局注册副作用。 / `TOOL_MODULES` in `tools/bootstrap.py` explicitly lists modules; the system does not recursively scan directories or rely on import-time global registration.
3.  **Schema 自动生成 / Generated schemas:** 函数签名、Type Hints 和 Google-style Docstring 生成 Pydantic 输入模型与 JSON Schema；不手工重复维护工具 Schema。 / Function signatures, type hints, and Google-style docstrings produce Pydantic input models and JSON Schema.
4.  **每任务隔离 / Per-task isolation:** 每个 `solve(session)` 创建独立 Registry、MCP 连接和 Executor。 / Each `solve(session)` creates a task-scoped Registry, MCP connections, and Executor.
5.  **Python 与 MCP 统一暴露 / Unified exposure:** Python 工具和当前任务可用的 MCP 工具通过统一 LLM Adapter 转换为模型可调用格式。 / Python and active-task MCP tools are adapted to one model-facing tool format.
6.  **不做隐式筛选 / No implicit filtering:** 当前策略是向模型提供已加载的完整工具列表；没有语义检索、任务分类过滤或自动安装依赖。 / The current policy exposes the complete loaded tool list; semantic retrieval, task-based filtering, and automatic dependency installation are not implemented.
7.  **不增加工具侧模型 / No additional tool-side model:** Python 工具不调用额外 LLM、远程 AI 服务或 GPU 推理。 / Python tools do not invoke additional LLMs, remote AI services, or GPU inference.

### 2.2 调用架构 / Call Architecture

``` text
solve(session)
  ├─ create task-scoped ToolRegistry
  ├─ load_python_tools(registry, TOOL_MODULES)
  │    └─ import explicit modules → @tool markers → build_spec → register
  ├─ register_mcp_tools(registry, session)
  │    └─ active TaskBridge MCP servers → initialize/list_tools → register
  ├─ ToolExecutor(registry, ToolContext(session))
  ├─ to_llm_tools(registry) → full loaded tool list to the LLM
  └─ Agent loop
       └─ tool call → validate → inject context → execute
            ├─ Python handler
            └─ TaskBridge MCPClient.call_tool
                 ↓
             ToolResult → output clipping → next LLM turn
```

**中文说明。** Registry 不负责发现工具、筛选工具或执行工具；Loader 负责按清单导入；Schema Builder 负责解析注释和类型；Executor 负责校验、注入、执行、序列化和错误归一；MCP Adapter 复用 `taskbridge.MCPClient`，不自行实现 MCP Server。

**English.** The Registry does not discover, filter, or execute tools. The Loader imports the explicit module list; the Schema Builder parses docstrings and types; the Executor validates, injects context, dispatches, serializes, and normalizes errors; the MCP Adapter reuses `taskbridge.MCPClient` rather than implementing an MCP server.

### 2.3 核心模块职责 / Core Module Responsibilities

| 模块 / Module    | 职责（中文）                                                           | Responsibility (English)                                                                                      |
|------------------|------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------|
| `types.py`       | 定义 `ToolSession` Protocol、`ToolContext`、`ToolSpec`、`ToolResult`。 | Defines the session protocol and core tool/context/result records.                                            |
| `decorator.py`   | `@tool` 标记函数，保留原函数对象及静态签名。                           | Marks functions with `@tool` while preserving the original callable and typing signature.                     |
| `schema.py`      | 解析 Google Docstring、Type Hints，构建输入模型和 JSON Schema。        | Parses Google-style docstrings and type hints to build input models and JSON Schema.                          |
| `registry.py`    | 保存工具定义、检查名称冲突并提供查询接口。                             | Stores tool specifications, checks name collisions, and provides lookup operations.                           |
| `loader.py`      | 按 `TOOL_MODULES` 导入模块并注册标记函数。                             | Imports modules listed in `TOOL_MODULES` and registers marked functions.                                      |
| `executor.py`    | 参数校验、注入 `ToolContext`、同步/异步调用、序列化和异常处理。        | Validates arguments, injects context, dispatches sync/async handlers, serializes results, and handles errors. |
| `mcp_adapter.py` | 从活动 TaskBridge 会话加载 MCP 工具，规范化名称并验证输入。            | Loads MCP tools from the active TaskBridge session, normalizes names, and validates inputs.                   |
| `llm_adapter.py` | 将 Registry 转为 Chat Completions 兼容工具格式。                       | Converts Registry entries into Chat Completions-compatible tool definitions.                                  |
| `catalog.py`     | 从实际加载的工具定义生成或检查 `docs/tool_catalog.md`。                | Generates or checks `docs/tool_catalog.md` from the loaded tool definitions.                                  |
| `errors.py`      | 定义工具定义错误、工具不存在等统一异常。                               | Defines common tool-definition and lookup exceptions.                                                         |

### 2.4 工具定义和注册契约 / Tool Definition and Registration Contract

- `@tool` 仅作标记；默认使用函数名，也可显式指定唯一工具名。 / `@tool` marks a callable; the function name is the default tool name, with an optional explicit unique name.
- 参数类型由 Type Hints 定义，参数描述由 Docstring `Args:` 提供，返回说明由 `Returns:` 提供。 / Type hints define parameter types; `Args:` documents parameters; `Returns:` documents output.
- **WarningFix v1.5 起，每个函数参数都必须有非空 `Args` 描述，包括 Harness 注入的 `ToolContext`。** / **Since WarningFix v1.5, every function parameter must have a non-empty `Args` description, including the Harness-injected `ToolContext`.**
- `ToolContext` 由 Executor 注入，不进入 LLM 输入 Schema，也不允许模型在参数 JSON 中自行提供。 / The Executor injects `ToolContext`; it is excluded from the LLM input schema and cannot be supplied by the model.
- Python 工具输入通过 Pydantic 严格校验；MCP 输入按服务提供的 JSON Schema 校验。 / Python inputs are strictly validated with Pydantic; MCP inputs are validated against the server-provided JSON Schema.
- 同步函数在线程中执行，异步函数直接 `await`；任务取消向上传播，普通异常转为 `ToolResult`。 / Sync handlers run in a worker thread, async handlers are awaited; cancellation propagates and ordinary exceptions become `ToolResult`.
- 任务文件 I/O 通过 `context.session` 访问 TaskBridge；不要假设 Agent 容器与 Task 容器共享文件系统。 / Task-file I/O uses `context.session` and TaskBridge; do not assume the Agent and Task containers share a filesystem.

### 2.5 ToolContext 与执行位置 / ToolContext and Execution Location

最终 Catalog 中 58 个工具声明了 TaskBridge 会话注入，65 个工具不需要注入会话。这里的“TaskBridge 会话注入”**不表示 Python 函数本身运行在 Task 容器**：Python handler 仍由 Agent 侧 Executor 调用；当它使用 `context.session` 时，具体文件读写或命令执行由 TaskBridge 在任务侧完成。`bash` 是典型例子：工具包装器使用 session，实际 Bash 命令在任务容器中执行。

The final catalog marks 58 tools as requiring an injected TaskBridge session and 65 as not requiring it. “TaskBridge session injected” **does not mean the Python handler itself runs inside the Task container**. The handler is dispatched by the Agent-side Executor; operations performed through `context.session` are carried out by TaskBridge on the task side. `bash` is a typical example: the wrapper uses the session, while the actual command runs in the Task container.

### 2.6 MCP 接入边界 / MCP Integration Boundary

MCP server 列表来自当前任务会话。Adapter 当前支持设计文档规定的 Streamable HTTP 接口，初始化并列举服务工具后注册；对外名称采用 `mcp_<server>_<original_name>` 规则并清洗冲突字符。单个服务不可用或单个定义无效时记录日志并跳过，不应阻断其他工具。MCP 工具是动态任务能力，不写入静态 Python Catalog。

MCP server descriptors come from the active task session. The adapter supports the Streamable HTTP transport specified in the design baseline, initializes each server, lists its tools, and registers them. Exposed names follow `mcp_<server>_<original_name>` with sanitization for invalid characters. An unavailable server or invalid tool definition is logged and skipped without blocking other tools. MCP tools are task-specific dynamic capabilities and are not written into the static Python catalog.

------------------------------------------------------------------------

## 3. 工具能力总览 / Capability Inventory

### 3.1 分类与数量 / Categories and Counts

|  \# | 工具类别 / Category | 数量 / Count | 中文能力范围 | English scope |
|----:|---------------------|-------------:|--------------|---------------|

01 \| 基础执行与任务 I/O / Core execution and task I/O \| **3** \| TaskBridge 任务容器命令及文件接口。 \| Task-container command and file operations through TaskBridge. \|  
02 \| 结构化数据处理 / Structured data processing \| **7** \| JSON、CSV、XML、统计与 ZIP 交付物处理。 \| JSON, CSV, XML, statistics, and ZIP deliverable handling. \|  
03 \| 工程文档处理 / Engineering document processing \| **16** \| PDF、Word、Excel、规范和邮件的读取、检索、编辑与生成。 \| Read, search, edit, and generate PDF, Word, Excel, specification, and email artifacts. \|  
04 \| CAD/BIM 与空间协调 / CAD/BIM and spatial coordination \| **16** \| DXF、IFC、二维/三维几何、网络、定位、路由与点云。 \| DXF/IFC, 2D/3D geometry, networks, positioning, routing, and point-cloud registration. \|  
05 \| 栅格图像分析 / Raster image analysis \| **3** \| 图纸裁剪区检查、连通域提取和符号模板候选匹配。 \| Drawing-crop inspection, connected-component extraction, and candidate symbol-template matching. \|  
06 \| 电气、电力、光伏与电缆 / Electrical, power, PV, and cables \| **12** \| 馈线、短路、发电机、光伏、电缆热分析、牵引、沟槽和照明。 \| Feeders, faults, generators, PV, cable thermal analysis, pulling, trench takeoff, and lighting. \|  
07 \| 水力、排水、冷却与热排放 / Hydraulics, drainage, cooling, and heat rejection \| **11** \| 管道水力、明渠、调蓄、堰流、冷却水化学、冷机/冷却塔和气象分箱。 \| Pipe hydraulics, open channels, detention storage, weirs, cooling-water chemistry, chiller/tower screening, and weather bins. \|  
08 \| 声学、景观与场地环境 / Acoustics, landscape, and site environment \| **3** \| 噪声传播、树木/遮荫和景观灌溉需求。 \| Sound propagation, tree/canopy checks, and landscape irrigation demand. \|  
09 \| CFD、火灾模拟与验证 / CFD, fire simulation, and validation \| **7** \| LES 网格与时间控制、OpenFOAM 字典、环境基准、阈值和模型误差。 \| LES mesh/time controls, OpenFOAM dictionaries, ambient basis, threshold crossings, and model error. \|  
10 \| 岩土、基础与土方 / Geotechnical, foundations, and earthworks \| **15** \| 填土压实、承载力、沉降、基础数量、基坑土压力及锚固。 \| Compaction, bearing capacity, settlement, footing quantities, excavation pressure, and anchors. \|  
11 \| 结构、屋面与横隔板 / Structural, roof, and diaphragm systems \| **10** \| 屋面荷载、钢承板、剪力横隔板、膜单元、墙肢和风荷载传递。 \| Roof loads, steel deck, shear diaphragms, membrane elements, wall piers, and wind-load transfer. \|  
12 \| 工程量、估算与成本 / Takeoff, estimating, and cost \| **7** \| BOM、估算行核对、保证金、发布成本、施工汇总和全寿命成本。 \| BOM, estimate reconciliation, bond, issue cost, construction rollup, and life-cycle cost. \|  
13 \| 临时工程与施工设备 / Temporary works and construction equipment \| **3** \| 起重机站位、脚手架和支撑体系目录筛选。 \| Crane-position, scaffold, and shoring-catalog screening. \|  
14 \| 优化与施工排程 / Optimization and scheduling \| **6** \| 装箱、基础方案、电缆组合及工作包资源排程。 \| Bundling, foundation-program, cable-program, and work-package resource scheduling. \|  
15 \| 工程验证与证据核查 / Engineering verification and evidence \| **4** \| CSV 交付校验、依赖影响、试验矩阵和设备目录身份核查。 \| CSV deliverable validation, dependency impact, test matrices, and equipment catalog identity checks. \|

**合计 / Total** \| \| **123** \| \| \|

### 3.2 按代码族统计 / Top-Level Package Counts

| Python 包 / Package  | 工具数 / Tools | 说明 / Description                                                                         |
|----------------------|---------------:|--------------------------------------------------------------------------------------------|
| `tools.builtin`      |              3 | 原 Minimal Agent 的任务命令与文件工具 / Original task command and file tools               |
| `tools.data`         |              7 | 结构化数据和归档 / Structured data and archives                                            |
| `tools.document`     |             16 | 工程文档读写、检索与编辑 / Engineering document read/write, search, and editing            |
| `tools.cad_bim`      |             16 | CAD/BIM、几何、路由和空间协调 / CAD/BIM, geometry, routing, and spatial coordination       |
| `tools.image`        |              3 | 栅格图像分析 / Raster image analysis                                                       |
| `tools.engineering`  |             68 | 专业工程计算与校核 / Discipline-specific engineering calculations and checks               |
| `tools.optimization` |              6 | 离散优化与施工排程 / Discrete optimization and scheduling                                  |
| `tools.verification` |              4 | 数据、依赖、试验及目录证据验证 / Data, dependency, test, and catalog evidence verification |
| **合计 / Total**     |        **123** |                                                                                            |

### 3.3 工具执行上下文 / Tool Session Requirements

| Catalog 标记 / Catalog label | 数量 / Count | 解释 / Interpretation                                                                                                                                                      |
|------------------------------|-------------:|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `TaskBridge 会话注入`        |           58 | 工具需要 `ToolContext`，用于任务文件、命令或会话日志等操作 / Tool declares `ToolContext` for task-file, command, or session-log operations                                 |
| `Agent Python`               |           65 | 不需要注入 TaskBridge 会话；通常处理明确传入的数据并返回确定性结果 / No injected TaskBridge session; typically processes explicit inputs and returns deterministic results |

### 3.4 工具能力的定位 / What the Inventory Represents

**中文。** 123 个工具并不等于 123 个完整工程设计系统。工具大多是有明确输入、明确计算边界和明确返回值的原子能力。上层 LLM 仍需从任务文件中提取条件、判断采用何种设计依据、组合工具、解释异常和组织交付物。工具描述中明确写出的“不支持”内容是能力边界，不应在使用时忽略。

**English.** The 123 tools are not 123 complete engineering-design systems. Most are bounded capabilities with explicit inputs, computational scope, and outputs. The LLM still has to extract project conditions, select the governing design basis, compose tools, interpret exceptions, and assemble deliverables. Limitations stated in tool descriptions are part of the contract and must not be ignored.

------------------------------------------------------------------------

## 4. 123 个工具分类说明 / Catalog of 123 Tools

> 本章给出中文能力摘要、Catalog 中的英文功能描述、源码模块和会话依赖。参数类型、默认值、约束、JSON Schema 与返回字段以自动生成的 `docs/tool_catalog.md` 为准；本章不是 Schema 的替代品。  
> This chapter provides a Chinese capability summary, the English catalog description, source module, and session dependency. Parameter types, defaults, constraints, JSON Schema, and return fields are authoritative in the generated `docs/tool_catalog.md`; this chapter does not replace the schema catalog.

### 01. 基础执行与任务 I/O / Core execution and task I/O — 3 个工具 / tools

**中文范围：** TaskBridge 任务容器命令及文件接口。  
**English scope:** Task-container command and file operations through TaskBridge.

### `bash`

- **中文能力：** 在任务容器中执行 Bash 命令；单次命令有 120 秒限制。
- **English:** Run a bash command inside the task container (120 s limit).
- **模块 / Module：** `tools.builtin`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_file`

- **中文能力：** 通过 TaskBridge 读取任务容器中的文本文件。
- **English:** Read a text file in the task container.
- **模块 / Module：** `tools.builtin`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `write_file`

- **中文能力：** 通过 TaskBridge 在任务容器创建或覆盖文本文件，并创建父目录。
- **English:** Create or overwrite a text file in the task container; create parent folders.
- **模块 / Module：** `tools.builtin`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 02. 结构化数据处理 / Structured data processing — 7 个工具 / tools

**中文范围：** JSON、CSV、XML、统计与 ZIP 交付物处理。  
**English scope:** JSON, CSV, XML, statistics, and ZIP deliverable handling.

### `inspect_json`

- **中文能力：** 检查 JSON 顶层类型、大小，以及对象键或数组元素类型样例。
- **English:** Inspect the top-level structure of a JSON file without returning all its values.
- **模块 / Module：** `tools.data.json_tools`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `preview_csv`

- **中文能力：** 预览 UTF-8 CSV 的表头和限定数量的数据行。
- **English:** Preview a UTF-8 CSV file with its header and a limited number of rows.
- **模块 / Module：** `tools.data.csv_tools`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `calculate_statistics`

- **中文能力：** 计算非空数值样本的数量、最小值、最大值、均值、中位数和样本标准差。
- **English:** Calculate basic descriptive statistics for a nonempty numeric sample.
- **模块 / Module：** `tools.data.statistics`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `create_zip_archive`

- **中文能力：** 将明确指定的任务文件打包为 ZIP；不自动发现文件或隐式打包目录。
- **English:** Create a ZIP deliverable from explicitly named task files. Does not discover files or include directories implicitly. Existing destination is overwritten only after all inputs are read and ZIP creation succeeds.
- **模块 / Module：** `tools.data.archive`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `aggregate_csv`

- **中文能力：** 按精确键字段分组，以 Decimal 精确累加指定数值列并统计记录数；不推断过滤或语义去重。
- **English:** Group CSV records by exact key fields, sum specified numeric columns with decimal arithmetic, and count records. Use to reconcile location counts, quantities or cost subtotals; no filtering or semantic deduplication is inferred.
- **模块 / Module：** `tools.data.tabular`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `write_csv_rows`

- **中文能力：** 按明确列顺序和数据行写出 UTF-8 CSV，并在写入前校验行宽；不补造缺失值。
- **English:** Write a UTF-8 CSV deliverable with explicit columns and rows, preserving quoting and field order. Validates row width before writing; does not invent missing values.
- **模块 / Module：** `tools.data.tabular`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_xml_records`

- **中文能力：** 按元素标签读取 XML 记录，保留属性和直接子字段；不支持 DTD 或外部实体。
- **English:** Read XML records by element tag, preserving attributes and direct child fields, for review logs, regulation exports and other structured XML. No DTD or external entity support.
- **模块 / Module：** `tools.data.xml_tools`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 03. 工程文档处理 / Engineering document processing — 16 个工具 / tools

**中文范围：** PDF、Word、Excel、规范和邮件的读取、检索、编辑与生成。  
**English scope:** Read, search, edit, and generate PDF, Word, Excel, specification, and email artifacts.

### `read_pdf_pages`

- **中文能力：** 按页提取 PDF 文本，提供页码、分页和有界输出。
- **English:** Extract PDF text with page numbers and bounded output. Use for standards, letters and reports.
- **模块 / Module：** `tools.document.pdf`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `search_pdf_text`

- **中文能力：** 在 PDF 文本中进行不区分大小写的字面关键词检索，并返回页码与片段；不是语义检索或 OCR。
- **English:** Find literal case-insensitive keywords in PDF text, with page references and excerpts; not semantic search or OCR.
- **模块 / Module：** `tools.document.pdf`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `inspect_excel`

- **中文能力：** 列出 XLSX/XLSM 工作表、可见性及报告的行列尺寸。
- **English:** List worksheets and reported dimensions in an XLSX or XLSM file before reading ranges.
- **模块 / Module：** `tools.document.excel`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_excel_range`

- **中文能力：** 读取限定矩形范围的 Excel 单元格，保留原始行号和列字母；不编辑或重算。
- **English:** Read a bounded rectangular Excel range, with original row numbers and column letters. Does not edit or recalculate.
- **模块 / Module：** `tools.document.excel`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `create_docx`

- **中文能力：** 根据提供的内容创建 Word 文档；不自动编造内容，也不负责模板修改。
- **English:** Create a new Word document for letters, memos or reports from supplied content. Overwrites the specified DOCX path; does not invent content or edit templates.
- **模块 / Module：** `tools.document.word`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_docx_blocks`

- **中文能力：** 按文档顺序读取 Word 正文段落和表格，保留块索引与段落样式。
- **English:** Read Word body paragraphs and tables in document order, preserving block indices and paragraph styles.
- **模块 / Module：** `tools.document.word`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_spec_guide`

- **中文能力：** 读取 SpecsIntact SEC XML，转为带编号的可编辑块，并保留设计注释、机构选项和未解决括号供人工审查。
- **English:** Read SpecsIntact SEC XML into numbered editable blocks. Designer notes, agency choices and unresolved brackets remain visible for explicit review. Both unit systems are retained. Tables are flattened to text; complex list numbering needs review.
- **模块 / Module：** `tools.document.specifications`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `write_spec_docx`

- **中文能力：** 基于原始 SEC 指南按明确范围编辑并生成项目规范 DOCX；不自动决定工程选项或保证删除后重新编号正确。
- **English:** Create a project specification DOCX by preserving unedited guide paragraphs and applying explicit range edits to the original SEC guide. Designer notes are excluded. Does not automatically resolve engineering alternatives or renumber after deletions; review literal headings, lists, tables and citations before delivery.
- **模块 / Module：** `tools.document.specifications`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `write_xlsx_table`

- **中文能力：** 创建 XLSX，或在简单数据工作簿中新增、追加、替换命名表格工作表；不将字符串当作公式。
- **English:** Create a new XLSX or add, append or replace a named table sheet in an existing simple data workbook. Header is row 1; numeric values stay numeric and strings are literal, never formulas. Other worksheets are retained by openpyxl, but complex Excel objects and cached formula values may not survive a round trip.
- **模块 / Module：** `tools.document.workbook_writer`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_pdf_annotations`

- **中文能力：** 读取 PDF 实际批注对象，包括作者、日期、颜色、图层、几何和 ID；不推断审批，也不修改图纸。
- **English:** Read actual PDF annotation objects, including review author, date, color, layer, geometry and ID. Does not infer approval or modify the drawing.
- **模块 / Module：** `tools.document.pdf_review`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_pdf_text_positions`

- **中文能力：** 定位 PDF 页面或图纸中的可搜索文本片段，辅助人工识别标注、标题栏和引用位置。
- **English:** Locate searchable text fragments in a drawing or PDF page to assist manual callout, title-block and reference interpretation.
- **模块 / Module：** `tools.document.pdf_review`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `edit_docx_template`

- **中文能力：** 按原文和块索引填充或修改简单 Word 模板段落，尽量保留样式、布局、未改内容、页眉页脚和表格。
- **English:** Fill or revise simple top-level Word template paragraphs by exact original text and block index from read_docx_blocks. Preserve the original document, paragraph styles, layout, untouched runs, headers, footers and tables; replacements inherit the first affected run’s formatting. Reject edited rich-content paragraphs rather than destroying fields or drawings. Does not render, sign or certify documents.
- **模块 / Module：** `tools.document.template_editor`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_eml_message`

- **中文能力：** 读取本地 EML 邮件的 MIME 标头和分页正文，优先纯文本；不执行 HTML 或获取远程内容。
- **English:** Read a local EML correspondence file, including decoded MIME headers and paginated body. Prefer plain text, fall back to raw HTML without executing or retrieving remote content. Keep quoted correspondence in original order; do not infer authenticity, approval or authority from headers.
- **模块 / Module：** `tools.document.email_reader`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `lookup_discrete_xlsx`

- **中文能力：** 从 Excel 表中按精确分类值及独立的向上/向下数值档位查找离散组合；不插值或越界外推。
- **English:** Read a bounded worksheet table and select exact categorical matches plus independent next-higher or next-lower numeric axes. Suitable for manufacturer tables forbidding interpolation. No extrapolation above the maximum for next-higher or below minimum for next-lower; missing combinations and duplicate matching records are reported rather than guessed.
- **模块 / Module：** `tools.document.table_lookup`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `write_xlsx_formulas`

- **中文能力：** 向现有工作簿写入明确的普通 Excel 公式，并可按相对引用向下填充；不计算公式。
- **English:** Write explicit ordinary Excel formulas into an existing workbook, optionally filling each formula down with translated relative references. Supports a small allowlist of arithmetic and common lookup/aggregate functions with internal A1 references only. No external workbook links, volatile functions, macros, or evaluation. Existing workbook formatting is retained where openpyxl supports it. This is an explicit opt-in separate from literal table writing.
- **模块 / Module：** `tools.document.formula_editor`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `search_xlsx_cells`

- **中文能力：** 跨工作簿单元格（可选隐藏工作表）查找设备 ID、型号和项目名等字面证据；不把子串命中视为已核实匹配。
- **English:** Locate literal equipment IDs, model numbers, project names or other evidence across workbook cells, including hidden worksheets if selected. Search never treats a substring as a verified equipment match; use exact mode for exact text. Source workbook is not modified.
- **模块 / Module：** `tools.document.workbook_search`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 04. CAD/BIM 与空间协调 / CAD/BIM and spatial coordination — 16 个工具 / tools

**中文范围：** DXF、IFC、二维/三维几何、网络、定位、路由与点云。  
**English scope:** DXF/IFC, 2D/3D geometry, networks, positioning, routing, and point-cloud registration.

### `inspect_dxf`

- **中文能力：** 检查 DXF 图纸的图层、布局、块定义、实体数量和声明单位。
- **English:** Inspect a DXF drawing’s layers, layouts, block definitions, entity counts and declared units before querying geometry.
- **模块 / Module：** `tools.cad_bim.dxf`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `query_dxf_entities`

- **中文能力：** 按图层、实体类型或布局读取 DXF 文字标签及基础几何，并保留句柄和坐标。
- **English:** Read DXF text labels and basic geometry by layer/type/layout, retaining handles and coordinates for drawing interpretation.
- **模块 / Module：** `tools.cad_bim.dxf`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `check_site_layout`

- **中文能力：** 按调用方提供的地块、禁建区、退界、面积、长宽比、重叠和间距规则检查建筑平面布局。
- **English:** Check candidate planar building footprints against caller-supplied parcel, exclusions, setbacks, area, aspect, overlaps and separations. Use separately for each phase with the active footprints. Does not infer requirements from prose.
- **模块 / Module：** `tools.cad_bim.geometry`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `route_planar_path`

- **中文能力：** 在二维地块内通过可见性图和 Dijkstra 搜索短路径中心线；采用保守障碍缓冲，不是完整道路设计。
- **English:** Find a short straight-segment centreline inside a planar parcel using a visibility graph and Dijkstra search. Uses conservative mitred obstacle buffers; boundary touching is allowed. Not a road design or turning-radius solver. For a road, supply half the width plus desired safety margin as clearance; a frontage endpoint needs boundary_clearance_m=0.
- **模块 / Module：** `tools.cad_bim.geometry`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_planar_network`

- **中文能力：** 检查二维网络的几何连通、线段长度、点连接距离、禁区冲突和工程量；不推断图语义或道路规则。
- **English:** Check one network type at a time: geometric connectivity, segment lengths, point connection distances, exclusion conflicts and quantities. Joins are based on minimum distance between whole polylines, not only endpoints. Corridor area uses flat caps and mitred joins. To assess a phase, supply only active lines. No graph semantics, common-bus exceptions, turning radii or road frontage exceptions are inferred.
- **模块 / Module：** `tools.cad_bim.networks`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `create_ifc_site_model`

- **中文能力：** 生成含建筑实体、楼层和属性集的轻量 IFC4 场地体量模型；网络图数据以 JSON 嵌入，不等同于实体管线模型。
- **English:** Generate a small raw IFC4 STEP site massing model with SI metre units, one project/site, true extruded IfcBuilding solids, storeys, and identity property sets. The default DCD property-set names match the published site-layout interchange convention; network/graph data are embedded JSON, not physical road or cable solids. Validates supplied input structure, not design feasibility or IFC tessellation. Writes via TaskBridge; no BIM library is needed in the task container. Remote write failure may leave a partial file.
- **模块 / Module：** `tools.cad_bim.ifc`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `locate_plan_points`

- **中文能力：** 将给定点定位到参考多边形和网格区间，并按距离查找最近参考折线；可选跨图纸仿射变换。
- **English:** Locate supplied points in reference polygons and grid intervals, and find nearest reference polylines by distance. Optional affine transform maps coordinates across sheets. Does not infer walls, grid coordinates, mounting, condition precedence or semantic device identity from drawings.
- **模块 / Module：** `tools.cad_bim.plan_locations`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `check_rectilinear_network_3d`

- **中文能力：** 检查三维正交路线与实体/禁区盒、其他线段、入口连通、覆盖、设备邻近和跨专业间距。
- **English:** Check axis-aligned route segments against supplied solid/exclusion boxes, other segments, entry connectivity, parallel row coverage, equipment proximity and cross-service separation. Rectangular solids use exact world boxes; circular pipe boxes are conservative. Touching is not a volume clash; overlapping by more than clash tolerance on all three axes is a clash, including same-service segments. No implicit sprinkler or building-code rules: encode forbidden regions as obstacles. Connectivity is centreline contact, not IFC ports. Bounded to 600 segments and 600 obstacle boxes.
- **模块 / Module：** `tools.cad_bim.routing3d`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `route_rectilinear_3d`

- **中文能力：** 在调用方给定的非均匀 XYZ 网格层级上，以稀疏状态 A\* 搜索有界最短三维正交中心线；不是密集体素搜索。
- **English:** Find a bounded shortest axis-aligned centreline on caller-selected nonuniform X/Y/Z levels in millimetres. A\* uses sparse state, not a dense voxel model. Each edge uses a bounded per-coordinate obstacle index before exact box intersection; touching is blocked. Use conservative half extents including insulation and clearance on all axes. Only supplied levels plus endpoints are searched; no solution on this lattice does not prove physical infeasibility. Route one branch at a time.
- **模块 / Module：** `tools.cad_bim.routing3d`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `write_ifc_extrusion_script`

- **中文能力：** 写出独立 IFC4 建模 Python 脚本，使用调用方提供的字面数据创建拉伸实体；需在任务容器中运行并验证。
- **English:** Write a standalone Python IFC4 authoring script into the task container. Embeds only caller-supplied literal data and builds one project/site/building/storey with rectangular or circular extruded IfcElement solids, explicit IFC classes, profile orientation and scalar property sets. Project length units are mm; no SI-matrix conversion is needed. Runtime imports only stdlib and task-provided IfcOpenShell and performs EXPRESS validation before writing IFC to argv\[1\] or default_output. This is a generic solid model scaffold, not automatic task reconstruction, clash validation, ports, material layers, hollow pipes, or a guarantee of task-specific class/pset contract. Use task Bash to run and verify it.
- **模块 / Module：** `tools.cad_bim.ifc_script`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `rank_equipment_offsets`

- **中文能力：** 对整组设备盒允许的 XY 平移候选进行排序，保持相对位置和 Z，不自动推断有效偏移或修改模型。
- **English:** Rank explicitly allowed XY translations of an entire group of equipment boxes. Preserve relative positions, dimensions and Z. Reject overlapping solids and boxes outside optional rectangular bounds. Rank feasible candidates by off-grid anchor count, summed grid deviation, translation distance, then XY coordinates; grid alignment is a soft preference, never overrides a clash. The anchor is each box’s lower XY corner. Caller must derive valid candidate offsets and forbidden areas from drawings; this does not reposition individual bays, infer facing or modify a model. No proof of feasibility beyond tested offsets.
- **模块 / Module：** `tools.cad_bim.layout_offsets`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_mep_clearances`

- **中文能力：** 检查喷淋头、设备与 MEP 服务之间的竖向净距、服务间距及按标高拆分的中心线长度；不构成完整消防规范认证。
- **English:** Report sprinkler-to-service and equipment-to-service vertical clearance, pairwise service separation and centreline length split by elevation. Uses conservative world-axis solid boxes including caller-specified insulation. Sprinkler checks consider segments at or below the deflector within its square plan neighborhood; equipment checks consider segments extending above its top within the expanded footprint. Negative clearance means crossing the reference elevation. Service pair clearance is the maximum edge gap across X/Y/Z for each pair (separation on at least one axis), then the minimum across pairs. Length is split at finished floor and floor plus clear height, including vertical segments; does not certify headroom or all fire-code rules. Optional task-side JSON stores full target details without consuming model context.
- **模块 / Module：** `tools.cad_bim.mep_diagnostics`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `query_ifc_entities`

- **中文能力：** 无需 IfcOpenShell，按实体类型或 STEP ID 检查 IFC STEP 文本记录；不解释语义或验证 IFC Schema。
- **English:** Inspect text IFC STEP records by entity type or ID without IfcOpenShell. Handles multiline simple records and quoted semicolons. Useful for following placements, quantities, property sets and unit references; does not interpret their meaning or validate IFC schema.
- **模块 / Module：** `tools.cad_bim.ifc_query`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `write_dxf_schedule`

- **中文能力：** 从 CSV 生成简单 DXF 模型空间合同表，保留列顺序并为每行生成文字实体。
- **English:** Generate a simple DXF model-space contract schedule from a CSV, preserving column order and one TEXT entity per row. Includes title/project/sheet identification, horizontal row rules and optional abbreviation notes. No drawing template, paper-space viewport or plotting certification; caller reviews fit and applicable drawing standards.
- **模块 / Module：** `tools.cad_bim.dxf_table`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `register_ply_survey`

- **中文能力：** 将二进制 PLY 点云与测量控制点进行刚体旋转/平移配准，并可统计墙面窄切片点数；不使用机器学习。
- **English:** Register a binary little-endian vertex-only PLY scan in feet to surveyed reflective control points. Fit proper rigid rotation and translation with unknown target order, reject ambiguous or inaccurate fits, optionally count points in narrow vertical wall slices along the building axes. No point-cloud library or machine learning needed.
- **模块 / Module：** `tools.cad_bim.point_cloud`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_ifc_property_sets`

- **中文能力：** 读取 IFC 实例属性集和标量属性并保留 STEP ID，同时识别直接洞口—主体 void 关系；不解释几何或推断单位。
- **English:** Collect direct instance IFC property sets and scalar properties with source STEP IDs. Also identifies direct opening-to-parent void relations. Does not evaluate geometry or infer units; unsupported property types are preserved as raw text.
- **模块 / Module：** `tools.cad_bim.ifc_properties`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 05. 栅格图像分析 / Raster image analysis — 3 个工具 / tools

**中文范围：** 图纸裁剪区检查、连通域提取和符号模板候选匹配。  
**English scope:** Drawing-crop inspection, connected-component extraction, and candidate symbol-template matching.

### `find_image_components`

- **中文能力：** 在图像裁剪区查找有界的连通深色像素区域，用于定位图例标记或候选符号；不是语义识别。
- **English:** Find bounded connected dark-ink components in an image crop. Use to locate legend marks, inspect candidate symbol sizes or separate small marks from drawing lines. Coordinates refer to original image pixels.
- **模块 / Module：** `tools.image.raster`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `inspect_image_region`

- **中文能力：** 检查栅格图像尺寸和选定区域的近似 ASCII 明暗图；不是 OCR。
- **English:** Inspect raster dimensions and an approximate ASCII darkness map of a selected crop. Useful for locating drawing details or checking a symbol in a text-only agent; not OCR.
- **模块 / Module：** `tools.image.raster`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `match_image_symbols`

- **中文能力：** 使用调用方选定的符号模板和归一化二值相关匹配图纸符号；结果是候选数量，需人工复核歧义和图纸规则。
- **English:** Search a raster drawing using caller-selected symbol crops and normalized binary template correlation, with scale/rotation options and same-label overlap suppression. Counts are candidates only: review ambiguous overlaps, unmatched symbols, note-only devices, revision and match-line rules independently.
- **模块 / Module：** `tools.image.raster`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 06. 电气、电力、光伏与电缆 / Electrical, power, PV, and cables — 12 个工具 / tools

**中文范围：** 馈线、短路、发电机、光伏、电缆热分析、牵引、沟槽和照明。  
**English scope:** Feeders, faults, generators, PV, cable thermal analysis, pulling, trench takeoff, and lighting.

### `calculate_room_photometry`

- **中文能力：** 根据 LM-63 Type C 配光表计算矩形房间维持照度，采用双线性插值、直接照度和简化均匀反射模型。
- **English:** Compute maintained illuminance of a rectangular room with one luminaire type, using downward Type C LM-63 candela tables (TILT=NONE, rotational, quadrant, bilateral or full-circle horizontal data). Uses bilinear interpolation, cosine inverse-square direct illuminance and a simplified uniform interreflection model from area-weighted reflectance and unused luminous flux. Not a full radiosity or obstruction model.
- **模块 / Module：** `tools.engineering.photometry`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `calculate_radial_faults`

- **中文能力：** 计算单电源径向网络的对称三相金属性短路电流；不是电弧闪络、不平衡故障或保护配合求解器。
- **English:** Calculate symmetrical three-phase bolted short-circuit current for a single-source radial network at nominal prefault voltage. Complex impedance is referred across voltage changes; optional arithmetic motor contribution is propagated upstream only through equal-voltage branches. Not an arc-flash, unbalanced-fault, meshed-network or protection coordination solver.
- **模块 / Module：** `tools.engineering.electrical`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_generator_steps`

- **中文能力：** 按给定简化暂态电压跌落和线性恢复模型，校验发电机阶跃负载序列；不优化序列，也不替代制造商暂态仿真。
- **English:** Validate an explicit generator step-load sequence using a supplied simplified subtransient voltage dip and linear recovery model. Each load appears exactly once; mandatory first-step loads and steady-state capacity are checked. Does not optimize sequences or replace manufacturer transient simulation.
- **模块 / Module：** `tools.engineering.electrical`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `evaluate_feeder_options`

- **中文能力：** 按载流量、电压降和导管填充率评估三相馈线候选，并按规则优先选择已安装管路。
- **English:** Evaluate three-phase lagging-power-factor feeder selections against ampacity, voltage drop and raceway fill. One equal-length parallel set per raceway. Prefer the installed raceway if any option fits; otherwise identify the smallest larger supplied raceway by interior area. No embedded conductor catalog or electrical-code judgement.
- **模块 / Module：** `tools.engineering.electrical`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_cable_heat_balance`

- **中文能力：** 按明确的导管、埋地管道或日照托盘热模型计算导体载流量，并受端子额定值限制。
- **English:** Calculate per-conductor ampacity under explicit raceway, buried duct or solar-exposed tray heat models; cap by supplied termination rating. Duct mutual rise and tray total current-carrying conductor count must describe the complete proposed installation, not the individual circuit alone. No regulatory tables or automatic material eligibility.
- **模块 / Module：** `tools.engineering.cable_thermal`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_duct_mutual_heating`

- **中文能力：** 按半空间镜像距离对数模型计算多根导管间互热温升，不含自身发热。
- **English:** Compute mutual temperature rise of ducts using the half-space image-distance logarithmic model, excluding self-heating. Each occupied duct carries its actual operating current per set, not rated ampacity. Reserved ducts cannot be assigned new loads; their existing heat, if known, may be included explicitly.
- **模块 / Module：** `tools.engineering.cable_thermal`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `screen_cable_candidates`

- **中文能力：** 按给定修正载流量、电压降、阻抗、材料/端子限制、接地导体放大、填充率及价格筛选电缆候选。
- **English:** Screen explicit conductor/parallel-set candidates using supplied corrected ampacity, voltage-drop load, impedance, material/termination limits, proportional copper EGC upsizing, fill/jam ratio and installed prices. Raceway selects the smallest permitted size at or above reference, duct uses exactly one supplied existing duct size, tray reports total outside diameters. Does not calculate thermal coupling or upstream voltage budget; caller must verify each complete assignment. No built-in code table.
- **模块 / Module：** `tools.engineering.cable_options`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_cable_pull`

- **中文能力：** 按直线摩擦和弯头绞盘模型计算三根单芯电缆双向牵引力；只覆盖给定水平等效模型。
- **English:** Evaluate a three-single-conductor cable pull in both directions with a straight friction and bend capstan model. Conduit configuration and weight correction depend on local inside diameter. Non-conduit roller sections use unit weight correction and T/R at bends. Only the supplied horizontal-equivalent model is calculated; vertical gravity, dynamic loads, intermediate pulling equipment and different cable arrangements require separate evaluation.
- **模块 / Module：** `tools.engineering.mv_conveyance`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_trench_takeoff`

- **中文能力：** 计算电缆沟截面工程量，包括混凝土、砂、开挖、回填、钢筋、隔块、路面、降水和支护长度。
- **English:** Calculate uniform trench cross-section quantities, including concrete net of ducts, sand, excavation, backfill, reinforcement, spacers, pavement, dewatering and shield lengths. Shared physical quantities are allocated equally to each participating circuit. Caller must split routes wherever geometry, pavement, protection, groundwater or sharing changes. Does not select regulatory requirements or model manholes and bores.
- **模块 / Module：** `tools.engineering.mv_conveyance`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_pv_string_design`

- **中文能力：** 复核连接至同一逆变器的相同光伏组串电流，区分 STC 电流、短路电流和设计电流，并按给定温度系数修正。
- **English:** Recalculate identical PV strings connected to one inverter across one or more inputs. Distinguish STC operating current, raw short-circuit current and multiplied design current. Compare aggregate and optional input-specific equipment ratings; do not assume design current and manufacturer short-circuit rating have the same basis. Linear temperature correction uses caller-supplied module coefficients and cell temperatures, not ambient temperatures unless justified.
- **模块 / Module：** `tools.engineering.pv_strings`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `reconcile_feeder_capacity`

- **中文能力：** 按调用方确认的发布日期净额规则，将已发布馈线余量与仍有效的排队新增容量核对；不是潮流或热稳定研究。
- **English:** Reconcile a published feeder headroom figure with surviving active queue additions using a caller-confirmed publication-date netting rule. This is straight-line nameplate accounting, not a power-flow, thermal, voltage or protection study. Use one deduplicated current snapshot, not a concatenation of historical exports. Entries before publication are not deducted again; same-day, undated or unresolved entries require evidence. Never infer withdrawals, reassignment, changed nameplate, eligibility or physical headroom from a missing row or status label. Apply only where the published methodology explicitly permits this approximation.
- **模块 / Module：** `tools.engineering.hosting_capacity`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `audit_interval_load_window`

- **中文能力：** 按指定本地时钟窗口审查完整日历月份的馈线最小间隔负荷，并与铭牌容量比较；不插值、不平均、不调整夏令时。
- **English:** Audit a feeder’s observed minimum interval load within a specified daily local-clock window and compare it with a requested nameplate capacity. Use the complete calendar months immediately before the review month. Never substitute an overnight minimum, a planning-study minimum or hourly data for a required 15-minute record. No interpolation, averaging or DST adjustment: duplicate local times and off-cadence data are rejected; missing timestamps and invalid loads are disclosed. Optional shorter-period mode uses the longest continuous complete whole-day run within the target months, but requires caller confirmation that no better data are available. Only the specified minimum-load screen is evaluated, not overall approval.
- **模块 / Module：** `tools.engineering.interval_load`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 07. 水力、排水、冷却与热排放 / Hydraulics, drainage, cooling, and heat rejection — 11 个工具 / tools

**中文范围：** 管道水力、明渠、调蓄、堰流、冷却水化学、冷机/冷却塔和气象分箱。  
**English scope:** Pipe hydraulics, open channels, detention storage, weirs, cooling-water chemistry, chiller/tower screening, and weather bins.

### `calculate_pipe_hydraulics`

- **中文能力：** 计算单段满流圆管的容积、平均流速、雷诺数、Darcy-Weisbach 摩阻及局部损失；不含静扬程和设备损失。
- **English:** Calculate full circular pipe volume, mean velocity, Reynolds number, Darcy-Weisbach friction and minor head losses for a single segment. No static lift or equipment losses included.
- **模块 / Module：** `tools.engineering.hydraulics`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `interpolate_curve`

- **中文能力：** 对工程表格曲线进行分段线性插值；不进行外推。
- **English:** Piecewise linear interpolation of tabulated engineering curves, e.g. pump head versus flow; never extrapolates.
- **模块 / Module：** `tools.engineering.curves`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_open_channel`

- **中文能力：** 按 Manning 均匀流公式校核棱柱形明渠，并通过有界二分法求正常水深；不含回水、水跃、冲刷或护砌设计。
- **English:** Screen a straight prismatic trapezoidal (including rectangular or triangular) open channel with steady uniform Manning flow in US customary units. Solve normal depth by at most 80 bisection steps within supplied bank depth. No backwater, hydraulic jump, local scour or riprap sizing.
- **模块 / Module：** `tools.engineering.drainage`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_stage_storage`

- **中文能力：** 按高程—面积等高线的平均端面积法重算累计调蓄容积；不外推，也不进行暴雨演算。
- **English:** Recompute cumulative detention storage by average-end-area integration of elevation/area contours. Compare published cumulative volumes without silently replacing them. Assume linear area variation between contours; no extrapolation or storm routing.
- **模块 / Module：** `tools.engineering.drainage`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_hydrograph_storage`

- **中文能力：** 按入流和出流过程线的体积守恒核算峰值蓄水，并与可用容量比较；不求解出流曲线或水位调节演算。
- **English:** Audit a supplied inflow/outflow hydrograph by conservation of volume. Compute peak storage and compare against optional available capacity. Does not solve outlet rating or level-pool routing; negative computed storage indicates inconsistent inputs, not zero-clamped storage.
- **模块 / Module：** `tools.engineering.drainage`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_weir_capacity`

- **中文能力：** 按给定公式校核矩形自由出流堰流量，并区分设计暴雨超高和紧急溢流水头。
- **English:** Screen a rectangular free-discharge weir using Q = C L H^1.5, with H approximated by water elevation minus crest (negligible approach velocity head). Keep design-storm freeboard separate from emergency-overflow head. No submerged-flow correction, routing, erosion design or code approval.
- **模块 / Module：** `tools.engineering.drainage`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `build_weather_scenarios`

- **中文能力：** 从 NOAA LCD 单站观测构建年度干球/湿球温度分箱，不填补缺失值。
- **English:** Build annual dry/wet-bulb bins from NOAA LCD station observations, filtering report types FM-15/FM-16 and selecting one station. Use numeric complete dry/wet pairs, no gap filling; percentile convention is linear interpolation of order statistics. Pressure mean uses numeric station pressure for complete pairs with pressure available.
- **模块 / Module：** `tools.engineering.weather_bins`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `read_idf_objects`

- **中文能力：** 提取指定 EnergyPlus IDF 对象及可选冷机 EIR 曲线引用；不充当完整 IDD 校验器。
- **English:** Extract named EnergyPlus IDF objects and optionally the three EIR chiller curve references. Preserve ordered fields (including blanks), not a complete IDD validator. Supports literal IDF records, quoted fields and comments; never executes macros or includes.
- **模块 / Module：** `tools.engineering.idf_data`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `describe_heat_rejection_model`

- **中文能力：** 返回受限稳态冷却系统模型的 JSON Schema，供热排放仿真工具使用。
- **English:** Return the JSON schema of the bounded steady-state cooling-plant model for simulate_heat_rejection.
- **模块 / Module：** `tools.engineering.cooling_plant`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `simulate_heat_rejection`

- **中文能力：** 按年度气象分箱和选定设计工况评估冷却塔/冷机/水泵候选；结果写入 JSON 文件，不把完整结果塞入模型上下文。
- **English:** Evaluate supplied cooling tower/chiller/pump candidates over annual bins and separate sizing points. Bounded steady-state EIR/YorkCalc screening with a saturated-exit water balance and optional explicit loss factor. This is not a full EnergyPlus simulation or proof of design feasibility. It uses actual WB for outlet temperature and clamps WB and water ratio for correlation evaluation, reporting envelope violations. Complete scenario results are written to JSON, not returned in the model context.
- **模块 / Module：** `tools.engineering.cooling_plant`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `check_cooling_water_cycles`

- **中文能力：** 按 Puckorius Scaling Index 和非抑制硅限制校核浓缩倍数；其他盐类及现场约束需单独评估。
- **English:** Check cycles of concentration using the Practical (Puckorius) Scaling Index, constant circulating alkalinity, and a non-inhibited silica limit. Compute the maximum COC supported by those two limits only; other salts and site constraints must be evaluated separately. Formula pHs=9.3+A+B-C-D, pHeq=1.465 log10(alkalinity)+4.54, PSI=2 pHs-pHeq. B is linearly interpolated, never extrapolated.
- **模块 / Module：** `tools.engineering.cooling_chemistry`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### 08. 声学、景观与场地环境 / Acoustics, landscape, and site environment — 3 个工具 / tools

**中文范围：** 噪声传播、树木/遮荫和景观灌溉需求。  
**English scope:** Sound propagation, tree/canopy checks, and landscape irrigation demand.

### `calculate_screened_sound`

- **中文能力：** 计算点声源自由场球面扩散及接收点声能叠加，并按给定实体屏障视线遮挡计入一次固定插入损失；不含绕射、大气和地面修正。
- **English:** Calculate free-field spherical spreading of point sound sources and energetic summation at each receiver. Credit one fixed insertion loss when the 3D sightline crosses a supplied solid screen (not per screen). Also reports blocked sightlines for screening studies; rerun with actual eye/source heights for visibility. No diffraction, atmospheric or ground correction.
- **模块 / Module：** `tools.engineering.acoustics`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_frontage_canopy`

- **中文能力：** 按各独立临街界面核算树木数量，并单独检查遮荫面积目标；数值通过不证明种植位置可行或法规批准。
- **English:** Check street tree counts per independently measured frontage, rounding each requirement up before summing. Separately check a shade-area target using caller-provided canopy diameters or externally measured canopy area. Numeric counts alone do not prove feasible planting locations or regulatory approval.
- **模块 / Module：** `tools.engineering.landscape`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `compare_landscape_water_demand`

- **中文能力：** 比较两个明确景观方案的年度灌溉需求，保留分项和 Decimal 未取整总量。
- **English:** Compare annual irrigation demand for two explicit landscape scenarios. Separate area-based gross application from per-tree allowances; preserve all other lines explicitly in each scenario. Use unrounded Decimal totals and do not silently change turf to drip irrigation or assume a tree count revision covers other landscape changes.
- **模块 / Module：** `tools.engineering.landscape`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### 09. CFD、火灾模拟与验证 / CFD, fire simulation, and validation — 7 个工具 / tools

**中文范围：** LES 网格与时间控制、OpenFOAM 字典、环境基准、阈值和模型误差。  
**English scope:** LES mesh/time controls, OpenFOAM dictionaries, ambient basis, threshold crossings, and model error.

### `assess_les_resolution`

- **中文能力：** 按热释放率和调用方限值计算 LES 羽流特征直径及网格分辨率指标；不把分辨率等同于物理验证或收敛。
- **English:** Calculate heat-release-based plume diameter D-star and LES resolution criteria using caller-supplied limits. Distinguish numerical TKE fraction from evidence of an adequate averaging window and probe location. Do not apply Richardson/GCI to LES or treat resolution as physical validation or a new-run acceptance.
- **模块 / Module：** `tools.engineering.cfd_review`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `derive_plume_time_controls`

- **中文能力：** 按给定经验羽流频率关系推导瞬态采样控制；不从稳态迭代步数推断物理周期。
- **English:** Apply the caller-supplied empirical plume frequency law f = C/sqrt(D), and calculate bounded transient sampling controls. Do not infer a physical period from steady iteration numbers or treat this correlation as proof of convergence. Use an independently reported or measured physical oscillation period/frequency, not an iteration interval.
- **模块 / Module：** `tools.engineering.cfd_review`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `project_solver_wallclock`

- **中文能力：** 按明确给定的求解器耗时基准线性外推运行时间；不运行 CFD，也不预测 I/O 或认证实际耗时。
- **English:** Linearly scale an explicitly supplied solver wall-clock projection basis and expose its conditional applicability. A scalar Courant estimate U\*dt/dx is a screening calculation, not the actual maximum face-flux Courant number. This tool does not run CFD, predict I/O or certify actual runtime.
- **模块 / Module：** `tools.engineering.cfd_review`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `compare_foam_dictionaries`

- **中文能力：** 将 OpenFOAM 字典顶层字面条目与参考项及明确覆盖项比较；不解析 include、宏、代码或嵌套块。
- **English:** Compare top-level literal OpenFOAM dictionary entries against a reference plus explicit caller-selected overrides. Does not evaluate includes, variables, macros or code, and does not interpret or compare nested blocks. Intended for simple controlDict time-control audits; not a full OpenFOAM parser.
- **模块 / Module：** `tools.engineering.foam_dictionary`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `analyze_threshold_crossings`

- **中文能力：** 对采样 CSV 时间序列查找首次包含式阈值穿越，按分段线性插值计算穿越时间和原始通道值；不外推。
- **English:** Find first inclusive threshold crossings in a sampled CSV time series using piecewise linear interpolation, not the first sample beyond the limit. Compare criteria and interpolate requested raw channels at the earliest crossing. No extrapolation; a criterion already met at the initial sample is left-censored. All selected measurement columns must have the same units. Supports initial hash-comment lines before the header.
- **模块 / Module：** `tools.engineering.validation`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `calculate_validation_error`

- **中文能力：** 计算模型误差、相对参考值的验收带及独立不确定度平方和开方；不认证试验或模型有效性。
- **English:** Compute signed model error S-D, percentage-of-reference acceptance band, and root-sum-square uncertainty for independent absolute components. Compare unrounded values; provide separately rounded reporting values and the inclusive allowable prediction interval. Does not authenticate a test, certify a rating, or establish model validity for other conditions.
- **模块 / Module：** `tools.engineering.validation`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `compare_les_ambient_basis`

- **中文能力：** 在热释放率、重力和网格尺寸不变时，比较参考与替代环境状态的 D-star 和 D-star/dx。
- **English:** Compare D-star and D-star/dx for explicit reference and alternative ambient states at unchanged heat release, gravity and cell size. Use measured/specified density or derive density from absolute pressure and temperature with an ideal-gas approximation. At constant dry-air pressure and cp, rho\*T is constant, so a temperature change alone does not change D-star when density is updated consistently. Never infer site pressure, humidity or actual CFD boundary conditions from a location name.
- **模块 / Module：** `tools.engineering.les_ambient`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### 10. 岩土、基础与土方 / Geotechnical, foundations, and earthworks — 15 个工具 / tools

**中文范围：** 填土压实、承载力、沉降、基础数量、基坑土压力及锚固。  
**English scope:** Compaction, bearing capacity, settlement, footing quantities, excavation pressure, and anchors.

### `check_fill_compaction`

- **中文能力：** 按调用方提供的室内击实曲线逐项复核现场干密度和含水率；数值通过不等于工程验收。
- **English:** Recalculate each field density test against a caller-supplied laboratory compaction curve. Check dry density AND moisture independently, without averaging or rounding before comparison. A numerical pass is not an acceptance decision: material correspondence must be independently established and testing coverage, procedures and release requirements reviewed separately.
- **模块 / Module：** `tools.engineering.compaction`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_fill_lift_coverage`

- **中文能力：** 按规范限值检查每层填筑的试验频率、记录厚度和设备碾压遍数；不认证空间覆盖或最终放行。
- **English:** Check per-lift testing frequency, recorded thickness and equipment passes against explicit specification limits. Do not pool tests across lifts, count retest attempts as new locations, or infer that a logged report proves acceptance. Does not certify spatial coverage, test procedure or engineering release.
- **模块 / Module：** `tools.engineering.compaction`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_primary_settlement`

- **中文能力：** 按分层一维固结模型计算即时与主固结沉降，并按给定应力历史选择压缩模型；不推断差异沉降或验收结论。
- **English:** Calculate one-dimensional primary consolidation by layer using base-10 compression indices. Select the normally consolidated approximation only if justified by the governing record, or explicitly use the recompression/virgin stress-history model. Separately report immediate and primary settlement. No differential settlement, creep, bearing or approval conclusion is inferred.
- **模块 / Module：** `tools.engineering.settlement`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_strain_settlement`

- **中文能力：** 按给定 Schmertmann 型应变影响积分计算沉降；影响系数、模量和修正系数必须有设计依据。
- **English:** Reproduce a supplied Schmertmann-type strain-influence integration: S=C1*C2*q*sum(Iz*dz/Es). Influence factors, moduli and correction factors must come from a justified design basis; no automatic choice of soil model or influence depth.
- **模块 / Module：** `tools.engineering.settlement`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `estimate_consolidation_time`

- **中文能力：** 按 Terzaghi 一维固结理论估算均质层达到平均固结度所需时间，并明确排水路径和 cv 单位换算。
- **English:** Estimate Terzaghi one-dimensional average degree-of-consolidation times for a homogeneous layer under instantaneous constant load. Convert cv explicitly, use Hdr=H or H/2, and standard approximate Tv(U) relations. Do not use elapsed time as proof of settlement completion under staged loading.
- **模块 / Module：** `tools.engineering.settlement`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `summarize_settlement_monitoring`

- **中文能力：** 按实际日期汇总累计沉降和区间速率，比较初期与近期不重叠窗口；不作未来预测或稳定保证。
- **English:** Summarize observed cumulative settlement and interval rates using actual dates. Normalize downward motion to positive and compare equal-count, non-overlapping initial and recent windows for the latest worst downward point. No future projection, stabilization guarantee or adjacent-footing inference.
- **模块 / Module：** `tools.engineering.settlement`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_footing_bearing`

- **中文能力：** 按给定或指定规范表格方法评估排水条件下基础承载力，并考虑有效覆土、地下水及分层边界。
- **English:** Evaluate drained general bearing-capacity equations using either supplied factors or three centered vertical-load methods (Terzaghi, Meyerhof, Brinch Hansen). Automatic methods use UFC 3-220-20 Tables 5-5, 5-6 and 5-8 with rectangular Terzaghi shape interpolation; use only for level ground and concentric vertical loading. Integrate effective surcharge to footing base and average effective unit weight over one width beneath it, including groundwater and layer boundaries. Select the least net allowable capacity. For level ground and effective footing dimensions; no automatic local shear or layered failure mechanism check.
- **模块 / Module：** `tools.engineering.foundations`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_footing_quantities`

- **中文能力：** 计算独立矩形基础混凝土、双向钢筋采购量和含工作面及放坡的土方量。
- **English:** Calculate concrete, two-direction steel pay quantity and isolated rectangular excavation with working room and sloping sides. Uses exact prism integration; reports dewatering duration separately because it may be a shared site charge.
- **模块 / Module：** `tools.engineering.foundations`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_layered_footing_settlement`

- **中文能力：** 按 2V:1H 应力扩散和分层中点积分计算弹性沉降，可选计入碎石桩处理区。
- **English:** Calculate layered elastic settlement by 2V:1H stress spreading and midpoint integration. Optional aggregate pier zone replaces upper-zone compression with FHWA GEC13 top-of-pier stress / stiffness and integrates only below it. No presumptive soil modulus or treatment design is inferred.
- **模块 / Module：** `tools.engineering.foundations`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_footing_rc_section`

- **中文能力：** 按均布向上净压力校核矩形钢筋混凝土基础的悬臂弯曲、单向剪切、冲切和受弯。
- **English:** Screen a centered rectangular reinforced concrete footing under uniform upward factored net pressure. Checks cantilever strips, interior column punching at d/2, and singly reinforced rectangular flexure. Shear stress coefficients and reduction factors must be selected by the engineer under the governing criteria; no automatic code compliance, eccentricity, development length or edge-column check.
- **模块 / Module：** `tools.engineering.foundations`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_wall_footing_stability`

- **中文能力：** 按分别给定的控制荷载组合校核墙基滑移、合力偏心和抗浮。
- **English:** Check sliding, resultant eccentricity and uplift for separately supplied governing load combinations. Width is in the overturning direction. Forces must include the appropriate effective weights and water effects; passive resistance must be justified independently.
- **模块 / Module：** `tools.engineering.foundations`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_anchored_wall_toe`

- **中文能力：** 按分层被动土压力积分筛查嵌入墙转动稳定及锚杆需求；不证明被动土压力已动员或整体结构安全。
- **English:** Screen embedded wall rotation and anchor demand by integrating layer-specific uniform net passive resistance below excavation base. For an explicitly undrained clay layer use 4su - base total overburden (no negative passive credit; reject if negative, requiring separate driving-load analysis). Other strata require independent net pressure or remain uncredited. No proof of mobilization, seepage stability, full wall equilibrium or structural adequacy.
- **模块 / Module：** `tools.engineering.excavation`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_confined_base_heave`

- **中文能力：** 按残余饱和隔水土塞自重抵抗承压含水层底部扬压力，检查基底隆起；不含侧摩阻或结构压重。
- **English:** Check the weight-only stability of a residual saturated confining plug against confined aquifer uplift at its underside. Use absolute elevations in a common datum, not shallow water-table depth. No credit for side shear or structural ballast; no pump sizing, hydraulic gradient or excavation approval.
- **模块 / Module：** `tools.engineering.excavation`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `check_tieback_bond_geometry`

- **中文能力：** 将直线倾斜锚固段映射至实际水平土层，分层计算浆体—地层极限粘结承载力。
- **English:** Map a straight inclined ground anchor bond zone through actual horizontal strata and compute layer-specific ultimate grout-to-ground bond capacity. Layer coverage or bond stress unknown is never silently substituted from another stratum. Does not verify anchor failure wedge, group effects, installation, testing or permanent-work conflicts.
- **模块 / Module：** `tools.engineering.excavation`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `integrate_layered_wall_pressure`

- **中文能力：** 积分分层排水土压力及差异静水压力，计算竖向墙体分段合力和相对锚点力矩；不是渗流分析。
- **English:** Integrate layered drained earth pressure plus differential hydrostatic pressure on a vertical exposed wall. Effective vertical stress derives from total soil weight minus retained pore pressure; use caller’s K and optional cohesion term -2c sqrt(K), with tension cut off at zero. Exact piecewise-linear force and signed moment about an anchor. This is a hydrostatic scenario, not a seepage solution; coefficients and head profile must be justified.
- **模块 / Module：** `tools.engineering.excavation`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### 11. 结构、屋面与横隔板 / Structural, roof, and diaphragm systems — 10 个工具 / tools

**中文范围：** 屋面荷载、钢承板、剪力横隔板、膜单元、墙肢和风荷载传递。  
**English scope:** Roof loads, steel deck, shear diaphragms, membrane elements, wall piers, and wind-load transfer.

### `map_roof_load_cells`

- **中文能力：** 将雪荷载、障碍物漂移、风吸力和横隔板荷载依据映射到矩形屋面网格；采用项目给定规则，不是通用规范实现。
- **English:** Map rectangular roof cells to balanced snow, triangular obstruction drifts and C&C uplift; compute snow, velocity pressure and bounded diaphragm force basis. Uses the supplied project-specific US customary drift rule (0.43 fetch<sup>(1/3)(pg+10)</sup>1/4 - 1.5, windward factor 0.75, triangular truncation); not a general ASCE code implementation. Treats all four winds independently, groups obstructions by scenario, and excludes cells intersecting framed openings. No averaging across a cell. No load on the bare opening; obstructions are not automatically openings.
- **模块 / Module：** `tools.engineering.roof_deck`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `screen_roof_deck_options`

- **中文能力：** 按目录截面属性筛选连续钢承板的弯曲、支座反力、挠度、横隔板剪力及板材拉穿能力。
- **English:** Screen locally loaded continuous steel deck candidates using catalogue section properties, allowable bending and end reaction, live/snow deflection, factored nominal diaphragm shear and sheet pull-over. Assumes uniform worst-cell loads and caller-specified moment/reaction/deflection coefficients for the actual span condition. The nominal diaphragm strength and G’ must come from the applicable catalogue; no interpolation of attachment tables. Does not check global load redistribution, support pull-out, connection interaction, stock or final detailing. Cost is area-proportional screening, not exact boundary fastener takeoff.
- **模块 / Module：** `tools.engineering.roof_deck`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `analyze_shear_diaphragm`

- **中文能力：** 求解有界线弹性矩形网格平面横隔板，包含纯剪切板、轴向杆件、周边 EA 和离散支撑弹簧；不是通用有限元模型。
- **English:** Solve a bounded linear elastic in-plane rectangular-grid diaphragm, with pure constant shear panels, axial joist/girder bars, added perimeter EA and discrete braced-frame springs. Supports area or edge force entry and signed plan couples. Not a general finite-element model. Re-run for each changed stiffness zoning; local strength must be checked independently. Panel values may be effective G prime or equal-depth series strips; a missing strip conservatively removes whole panel, so explicitly derive effective values for other hole models. Does not automatically model local opening-frame members or stress concentrations.
- **模块 / Module：** `tools.engineering.diaphragm`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `audit_roof_deck_zones`

- **中文能力：** 根据屋面荷载网格审查钢承板分区覆盖、重叠、孔洞、边界连接、允许铺设形式、交期和面积，并计算紧固件 BOM。
- **English:** Audit rectangular modular roof deck zones against a map_roof_load_cells JSON file. Checks exact active-cell coverage, overlapping rectangles, hole exclusion, consistent repeated zone IDs, whole-zone boundary attachment minima, permitted patterns, lead time and optional stock area. Computes area-based fastener BOM and cost with separate zone/rectangle/gage/pattern setup costs. Optionally produces simple model-space DXF of valid geometry. Not a local capacity or global diaphragm analysis; run those separately. No optimization claim.
- **模块 / Module：** `tools.engineering.deck_zones`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `condense_precast_wall_segments`

- **中文能力：** 将连接的预制墙板凝聚到共同屋面侧移，恢复节点剪力、墙板底弯矩和轴力，考虑弯曲与剪切柔度。
- **English:** Condense jointed fixed-base cantilever wall panels onto a common roof lateral translation; recover unit-load joint shear, panel base moment and axial force including flexural and shear flexibility. Supports partial-height openings by scaling EI and GA but not EA. Does not model foundation flexibility, connector yielding or out-of-plane response.
- **模块 / Module：** `tools.engineering.wall_segments`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `analyze_membrane_diaphragm`

- **中文能力：** 求解四节点平面应力膜单元、轴向杆件和离散墙弹簧，可比较半刚性与放大刚性膜工况；不自动判断设计合规。
- **English:** Solve rectangular four-node plane-stress membrane elements with axial bars and discrete wall springs, for semi-rigid and scaled rigid membrane cases. Explicit nodal forces or mass-proportional forces and torsion; absent cells represent openings. No external FEA dependency. Caller builds the mesh, distributes wall stiffness and mass, and separately computes flexible-envelope and orthogonal demands.
- **模块 / Module：** `tools.engineering.membrane`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `calculate_flexible_diaphragm_beam`

- **中文能力：** 按简支柔性横隔板理想化计算集中荷载、均布线荷载、截面剪力/弯矩、剪流和弦杆力。
- **English:** Calculate a simply supported flexible diaphragm idealization from signed point and uniform line loads. Returns both sides of each cut at concentrated forces, section mean shear flow using supplied net depth, and chord force from bending moment divided by net depth. No accidental torsion in this idealization. Caller supplies direction-specific mass load, effective net section depth, cut coordinates and separate wall self-inertia.
- **模块 / Module：** `tools.engineering.flexible_beam`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_wind_patch_transfer`

- **中文能力：** 计算立面分区风压及屋面/墙底简支反力，计入女儿墙力臂；不自动加入内压或作规范审批。
- **English:** Compute gross facade patch pressures and simple-span roof/base reactions including parapet lever action. Applies caller-specified exposure, elevation, pressure/load factors; torsion uses projected factored resultant. No internal pressure added; caller confirms its cancellation. CSV patch IDs use panel-band convention.
- **模块 / Module：** `tools.engineering.wind_wall`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `check_independent_wall_panels`

- **中文能力：** 根据洞口条带生成独立悬臂墙肢，并可结合横隔板结果检查连接和稳定需求；不考虑墙肢间剪力传递。
- **English:** Generate independent cantilever piers from opening strips; optionally check panel connection and stability demands from structured diaphragm results. No panel-to-panel shear transfer, gross panel weight, signed pier shear summed per panel before envelope. Caller supplies allowable basis and all vendor limits.
- **模块 / Module：** `tools.engineering.wind_wall`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `solve_structured_diaphragm`

- **中文能力：** 采用紧凑带状 Cholesky 求解正交各向异性 Q4 横隔板网格，支持扭转、剪力恢复、相对位移及平衡检查。
- **English:** Solve one structured square-mesh orthotropic Q4 diaphragm with independent wall piers, chord bars and uniform inward-normal wall-line loads. Uses compact banded Cholesky instead of a dense matrix. Supports area-weighted torsion, station shear recovery, support-relative displacement and signed equilibrium. Run separate mesh levels for convergence; no automatic design optimization.
- **模块 / Module：** `tools.engineering.structured_diaphragm`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 12. 工程量、估算与成本 / Takeoff, estimating, and cost — 7 个工具 / tools

**中文范围：** BOM、估算行核对、保证金、发布成本、施工汇总和全寿命成本。  
**English scope:** BOM, estimate reconciliation, bond, issue cost, construction rollup, and life-cycle cost.

### `calculate_assembly_bom`

- **中文能力：** 按组件类型和条件计算零件数量、价格档位、备品及整箱采购量；不负责判定工程组件是否合规。
- **English:** Calculate required parts per assembly type/condition, select each item’s price band using its total REQUIRED quantity, and calculate purchased units with spare stock and whole-carton rounding. Separates attributed work cost from procurement value. Caller must determine compliant assemblies and price bands from actual documents; does not select or validate engineering assemblies.
- **模块 / Module：** `tools.engineering.bom`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `calculate_revised_bond`

- **中文能力：** 替换未取整工程总价中的一个范围小计，应用明确给定的预备金并向上取整最终保证金。
- **English:** Replace one scope subtotal in an unrounded construction total, apply explicitly supplied allowances, and ceiling-round the final bond. No default schedule percentages; fixed and owner-carried/excluded allowances are not automatically converted to percentages.
- **模块 / Module：** `tools.engineering.estimating`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `reconcile_estimate_items`

- **中文能力：** 将调用方匹配的估算行与发布费率表核对，保留实际或未匹配既有金额，并补入已知费率的遗漏范围。
- **English:** Reconcile caller-matched estimate rows against a published rate schedule. Retain original carried amount for Actual or unmatched existing items; include omitted scope at known rates. No automatic matching, unit conversion, approval, or inference of missing quantities. All amounts use one currency.
- **模块 / Module：** `tools.engineering.estimating`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `summarize_reach_lengths`

- **中文能力：** 按明确桩号和取整规则汇总管线等线性工程量，检查同一线位桩号区间重叠及测量长度差异。
- **English:** Group pipe or other linear takeoff lengths with explicit stationing and ceiling policy. Detect overlapping station ranges on the same alignment and compare measured lengths to station differences. No automatic drawing interpretation, station equations or unit conversion.
- **模块 / Module：** `tools.engineering.estimating`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_issue_cost`

- **中文能力：** 按明确的计划和费率表重算图纸/文件发布制作成本及日历延误；不作工程或法律判断。
- **English:** Recompute drawing/document issue production costs and calendar delay from an explicitly supplied plan and rate schedule. No engineering or legal decisions are made.
- **模块 / Module：** `tools.engineering.issue_cost`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_life_cycle_cost`

- **中文能力：** 按年末经常性费用、延迟投用、更换和直线残值计算不变价全寿命成本。
- **English:** Calculate constant-dollar life-cycle cost using end-of-year recurring costs, delayed occupancy, replacement and straight-line salvage. For published cumulative UPV factors, subtract the construction-period factor from the study-period factor; never shift the published base year.
- **模块 / Module：** `tools.engineering.life_cycle`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `calculate_construction_rollup`

- **中文能力：** 按明确顺序计算施工估算加成、加权利润和分级保证金；不内置价格或规范数据库。
- **English:** Compute sequential construction estimate markups, weighted profit and graduated surety premium. Bond is calculated on the selected programme’s total before bond, then the same effective bond rate applies to every alternative. SIOH is calculated on contract cost plus contingency. All rates and selection flags are explicit; no price or standards database. Use the stated order only where supported by the governing estimate basis.
- **模块 / Module：** `tools.engineering.construction_cost`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### 13. 临时工程与施工设备 / Temporary works and construction equipment — 3 个工具 / tools

**中文范围：** 起重机站位、脚手架和支撑体系目录筛选。  
**English scope:** Crane-position, scaffold, and shoring-catalog screening.

### `screen_crane_positions`

- **中文能力：** 按给定起重机半径/能力曲线及架空线路径向禁区筛选站位；不替代吊装策划或电气安全控制。
- **English:** Screen crane standing positions against a user-supplied radius/capacity chart and radial exclusion limit for an overhead line. No capacity extrapolation beyond chart maximum; conservative first chart capacity inside minimum radius. Does not replace lift planning or electrical safety controls.
- **模块 / Module：** `tools.engineering.temporary_works`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `screen_scaffold_options`

- **中文能力：** 按简化平台荷载、立杆荷载、承载力、连墙间距、端部悬挑和构件数量筛选目录脚手架系统。
- **English:** Screen supported scaffold catalogue systems for simplified platform load, leg load, bearing, tie spacing, end overhang and component quantities. Assumes a straight two-leg frame run, uniformly distributed loads, working platforms at caller-selected levels, and guardrails on outer side and ends. Not a qualified scaffold design or complete safety compliance check.
- **模块 / Module：** `tools.engineering.temporary_works`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `screen_shoring_options`

- **中文能力：** 按分担设计荷载、伸长和构件成本筛选方格支撑目录方案，并估算施工侧向需求和临时斜撑数量。
- **English:** Screen square-grid shoring catalogue options by tributary design load, extension and component cost; calculate construction lateral demand and temporary brace count. Area-based post counts are minimum takeoff estimates, not an engineered layout.
- **模块 / Module：** `tools.engineering.temporary_works`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### 14. 优化与施工排程 / Optimization and scheduling — 6 个工具 / tools

**中文范围：** 装箱、基础方案、电缆组合及工作包资源排程。  
**English scope:** Bundling, foundation-program, cable-program, and work-package resource scheduling.

### `check_schedule_resources`

- **中文能力：** 检查设备和班组的独占资源重叠，并按日分配均匀活动工程量；不负责优化进度或验证依赖。
- **English:** Check exclusive equipment/crew overlaps and allocate uniform activity quantities across calendar days. Does not optimize schedules or verify dependencies.
- **模块 / Module：** `tools.optimization.schedule`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `pack_indivisible_groups`

- **中文能力：** 将不可拆分的组装入容量受限的包裹，先用 FFD，再可选使用有界分支定界改进。
- **English:** Minimize the number of capacity-limited bundles of indivisible groups. Starts with first-fit decreasing and optionally improves it by bounded branch-and-bound; never splits groups.
- **模块 / Module：** `tools.optimization.bundling`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `optimize_foundation_program`

- **中文能力：** 在给定离散基础候选、相邻差异沉降约束和共用施工设备条件下，动态规划选择最低成本方案。
- **English:** Choose minimum-cost supplied discrete footing candidates with common pad scenarios, adjacent differential settlement constraints, and shared rig mobilization. Dynamic programming on the ordered foundation line, followed by campus DP on improved-pad count. This is not geometry generation, and optimality is limited to explicitly supplied feasible candidates and assumptions.
- **模块 / Module：** `tools.optimization.foundation_program`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `audit_resource_packages`

- **中文能力：** 独立复核固定偏移的工作包计划，检查前置关系、释放日期、每日资源上限及空闲期预留资源。
- **English:** Replay a complete fixed-offset work-package programme independently of the scheduling heuristic, checking precedence, release dates, daily resource caps and reservations during idle periods. Missing packages are rejected.
- **模块 / Module：** `tools.optimization.resource_programme`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `schedule_resource_packages`

- **中文能力：** 通过有界多优先级串行排程生成可行固定偏移工作包计划；不是全局最优调度器。
- **English:** Build a complete feasible fixed-offset work-package programme by bounded multi-priority serial scheduling. Daily renewable resources include crane hours, crews, stock, protected zones, and space reserved during idle/cure intervals. Not a global optimizer. All constraints are explicit; no engineering rules are inferred.
- **模块 / Module：** `tools.optimization.resource_programme`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `optimize_cable_program`

- **中文能力：** 在共享加性约束、规格标准化和数量折扣下，以有界分支定界最小化离散电缆组合成本。
- **English:** Minimize installed cost of discrete candidate groups under shared additive limits, distinct-size standardization and an all-conductor quantity discount. Exactly one choice per group; combine thermally coupled circuits and duct assignments into a single composite group with verified internal feasibility. Model each cumulative voltage-drop path as a separate additive limit, adding upstream contribution to every dependent path (omit upstream contributions where reset is required). Model tray total OD, duct exclusivity and other additive limits explicitly. No automatic electrical constraint inference or nonlinear thermal search. Bounded branch-and-bound with an optimistic discounted lower bound; never reports optimality when budget exhausted.
- **模块 / Module：** `tools.optimization.cable_program`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### 15. 工程验证与证据核查 / Engineering verification and evidence — 4 个工具 / tools

**中文范围：** CSV 交付校验、依赖影响、试验矩阵和设备目录身份核查。  
**English scope:** CSV deliverable validation, dependency impact, test matrices, and equipment catalog identity checks.

### `validate_csv`

- **中文能力：** 校验 CSV 的精确表头、行宽、有限数值及可选复合键唯一性；只报告问题，不修改文件。
- **English:** Validate a UTF-8 comma-separated deliverable: exact headers (case-insensitive), row width, finite numeric fields, and optional composite-key uniqueness. Reports errors without altering the file.
- **模块 / Module：** `tools.verification.csv_validation`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

### `trace_dependency_impact`

- **中文能力：** 沿反向引用跨专业或文件递归查找变更影响对象；循环安全，引用关系必须由调用方提供。
- **English:** Find all objects affected by a change, following reverse references transitively across disciplines or files. Cycles are safe; references must be supplied by the caller, not guessed.
- **模块 / Module：** `tools.verification.dependencies`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `audit_test_matrix`

- **中文能力：** 按指定日期将资产/试验要求与明确转录的试验记录对照，独立检查处置状态和数值限值；不推断批准。
- **English:** Compare required asset/test pairs against explicitly transcribed test records as of a stated date. Check reported disposition and numerical limits independently. Do not infer approval from a passing test, silently choose among retests, or count undated/future evidence as current. All requirements, limits, sources and asset identities must be established by the caller.
- **模块 / Module：** `tools.verification.test_matrix`  
- **会话依赖 / Session dependency：** 无需注入 TaskBridge 会话（本地/Agent 侧 Python 计算）

### `audit_catalog_membership`

- **中文能力：** 将已安装设备身份与明确选定的正式目录正文行精确比对，可进行历史版本对照；不推断兼容、豁免或投运许可。
- **English:** Audit exact installed equipment identities against explicitly selected formal catalog body rows, with optional historical comparison. Do not search front matter, annotations or superseded references as current listings. No fuzzy matching, inferred firmware compatibility, waiver disposition or operating permission. This tool cannot establish which sites are in scope or whether the installed inventory and catalog edition are authoritative.
- **模块 / Module：** `tools.verification.catalog_membership`  
- **会话依赖 / Session dependency：** 需要 Harness 注入 TaskBridge 会话

------------------------------------------------------------------------

## 5. 典型工具链 / Representative Toolchains

> 以下是基于现有工具能力整理的参考组合，不代表系统已经实现自动工作流编排。每一步仍需要 LLM 根据任务资料和证据决定是否调用。  
> The following are reference compositions of existing tools, not prebuilt autonomous workflows. The LLM must still decide which steps are applicable based on task documents and evidence.

### 5.1 工程文档审查与交付 / Engineering Document Review and Delivery

1.  读取资料：`read_pdf_pages`、`search_pdf_text`、`read_pdf_annotations`、`read_pdf_text_positions`、`read_docx_blocks`、`inspect_excel`、`read_excel_range`、`read_eml_message`、`read_xml_records`。  
    Read source material using the PDF, Word, Excel, email, and XML readers.
2.  查找证据：`search_xlsx_cells`、`lookup_discrete_xlsx`、`trace_dependency_impact`、`audit_test_matrix`。  
    Locate literal evidence, discrete catalog values, change impacts, and test records.
3.  生成交付：`create_docx`、`edit_docx_template`、`write_spec_docx`、`write_xlsx_table`、`write_xlsx_formulas`、`write_csv_rows`、`create_zip_archive`。  
    Produce the requested report, specification, workbook, CSV, or archive.
4.  边界：工具读取和定位证据，不会自动判断文件是否权威、文件是否为最新版本或意见是否已批准。  
    Boundary: readers locate evidence; they do not automatically establish document authority, current revision status, or approval.

### 5.2 场地、CAD/BIM 与 MEP 路由 / Site, CAD/BIM, and MEP Routing

1.  图纸理解：`inspect_dxf`、`query_dxf_entities`、`inspect_image_region`、`find_image_components`、`match_image_symbols`、`locate_plan_points`。  
    Inspect drawing structure, text, image regions, symbol candidates, and plan coordinates.
2.  场地/网络约束：`check_site_layout`、`check_planar_network`、`rank_equipment_offsets`。  
    Check footprints, network geometry, and explicitly allowed equipment-group offsets.
3.  路径和净距：`route_planar_path`、`route_rectilinear_3d`、`check_rectilinear_network_3d`、`check_mep_clearances`。  
    Search 2D/3D routes and check supplied obstacles, clearances, and connectivity.
4.  输出模型：`create_ifc_site_model`、`write_ifc_extrusion_script`、`read_ifc_property_sets`、`query_ifc_entities`。  
    Create or inspect IFC deliverables and their property records.
5.  边界：路线搜索只覆盖调用方提供的网格层级和障碍物；没有找到路线不等于物理空间中绝对无解；符号匹配只产生候选，不等于已核实工程量。  
    Boundary: route search is limited to supplied grid levels and obstacles; failure on that lattice does not prove physical infeasibility; symbol matching produces candidates, not verified takeoff quantities.

### 5.3 电气、光伏与电缆 / Electrical, PV, and Cable Engineering

1.  馈线和电气筛选：`evaluate_feeder_options`、`calculate_radial_faults`、`check_generator_steps`、`reconcile_feeder_capacity`。  
    Screen feeders, calculate radial fault current, validate generator step loads, and reconcile published headroom.
2.  电缆热与候选：`screen_cable_candidates`、`calculate_cable_heat_balance`、`calculate_duct_mutual_heating`、`optimize_cable_program`。  
    Screen conductor candidates, ampacity, duct mutual heating, and bounded discrete cable programs.
3.  敷设与输出：`calculate_cable_pull`、`calculate_trench_takeoff`、`write_dxf_schedule`。  
    Estimate pulling forces and trench quantities, then create a simple DXF schedule.
4.  光伏：`check_pv_string_design`、`audit_interval_load_window`、`audit_catalog_membership`、`audit_test_matrix`。  
    Check PV string currents, interval-load screens, equipment catalog identity, and test evidence.
5.  边界：多个工具只实现其描述中的单项筛选或计算，不自动构成完整并网审批、保护配合、潮流或电气规范审查。  
    Boundary: individual tools perform only their documented screens; they do not collectively constitute interconnection approval, protection coordination, power-flow analysis, or a complete code review.

### 5.4 水力、排水与冷却 / Hydraulics, Drainage, and Cooling

1.  管路与曲线：`calculate_pipe_hydraulics`、`interpolate_curve`。  
    Calculate a single pipe segment and interpolate supplied equipment curves.
2.  排水与调蓄：`calculate_open_channel`、`calculate_stage_storage`、`check_hydrograph_storage`、`check_weir_capacity`。  
    Screen open-channel flow, storage curves, hydrograph volume balance, and weir capacity.
3.  冷却系统：`build_weather_scenarios`、`read_idf_objects`、`describe_heat_rejection_model`、`simulate_heat_rejection`、`check_cooling_water_cycles`、`calculate_life_cycle_cost`。  
    Prepare weather bins, inspect IDF inputs, screen cooling-plant candidates and water chemistry, and compare life-cycle cost.
4.  边界：冷却系统模型为受限稳态筛选，不等于完整 EnergyPlus 模拟；水力和排水工具不自动完成回水、洪水演算或规范批准。  
    Boundary: the cooling model is a bounded steady-state screen, not a full EnergyPlus simulation; hydraulic/drainage tools do not automatically perform backwater, flood routing, or regulatory approval.

### 5.5 岩土、基础与基坑支护 / Geotechnical, Foundations, and Excavation Support

1.  土体和沉降：`check_fill_compaction`、`check_fill_lift_coverage`、`calculate_primary_settlement`、`calculate_strain_settlement`、`estimate_consolidation_time`、`summarize_settlement_monitoring`。  
    Recalculate compaction records, lift coverage, settlement, consolidation time, and monitoring trends.
2.  基础设计：`calculate_footing_bearing`、`calculate_layered_footing_settlement`、`check_footing_rc_section`、`check_wall_footing_stability`、`calculate_footing_quantities`、`optimize_foundation_program`。  
    Evaluate bearing, settlement, reinforced-concrete sections, stability, quantities, and bounded foundation-program choices.
3.  基坑/锚固：`integrate_layered_wall_pressure`、`check_anchored_wall_toe`、`check_confined_base_heave`、`check_tieback_bond_geometry`。  
    Integrate layered earth/water pressure and screen wall toe, base-heave, and tieback bond conditions.
4.  边界：地层参数、设计标准、地下水、荷载组合和安全系数必须由工程师/任务证据提供；工具不会自动选择地质模型或批准设计。  
    Boundary: soil parameters, design standards, groundwater, load combinations, and safety factors must be supplied from engineering evidence; tools do not autonomously select the geotechnical model or approve the design.

### 5.6 结构、屋面与横隔板 / Structural, Roof, and Diaphragm Analysis

1.  屋面荷载和钢承板：`map_roof_load_cells`、`screen_roof_deck_options`、`audit_roof_deck_zones`。  
    Map roof load cells, screen deck candidates, and audit deck-zone coverage and fastening quantities.
2.  风荷载路径：`calculate_wind_patch_transfer`、`check_independent_wall_panels`、`solve_structured_diaphragm`。  
    Transfer façade patch loads, derive independent wall piers, and solve the structured diaphragm model.
3.  地震/膜/柔性横隔板：`analyze_shear_diaphragm`、`analyze_membrane_diaphragm`、`calculate_flexible_diaphragm_beam`、`condense_precast_wall_segments`。  
    Analyze in-plane shear, membrane behavior, flexible-beam idealization, and condensed precast wall segments.
4.  测量配准：`register_ply_survey`。  
    Register PLY scan coordinates to survey control points.
5.  边界：结构求解工具具有明确的网格、边界、单元、材料和荷载假设；数值收敛不等于设计合规或完整的结构体系验证。  
    Boundary: structural solvers have explicit mesh, boundary, element, material, and load assumptions; numerical convergence does not establish code compliance or complete system validation.

### 5.7 CFD/火灾模拟验证 / CFD and Fire-Simulation Review

`compare_foam_dictionaries` → `compare_les_ambient_basis` → `assess_les_resolution` → `derive_plume_time_controls` → `project_solver_wallclock` → `analyze_threshold_crossings` → `calculate_validation_error`。

This chain compares explicit solver settings and ambient assumptions, screens LES resolution and sampling controls, projects a supplied runtime basis, and analyzes sampled test/model results. It does not run CFD or certify physical validity by itself.

### 5.8 估算、施工与资源 / Estimating, Construction, and Resources

`aggregate_csv` / `calculate_assembly_bom` → `reconcile_estimate_items` → `calculate_revised_bond` / `calculate_issue_cost` / `calculate_construction_rollup` → `pack_indivisible_groups` → `schedule_resource_packages` → `audit_resource_packages`。

该组合用于工程量归并、BOM、费率核对、成本汇总、离散打包和计划复核。成本费率、数量、资源约束和工作包依赖必须由调用方明确提供；排程可行不代表全局最优。

This composition supports quantity aggregation, BOM, rate reconciliation, cost rollups, discrete bundling, and schedule verification. Rates, quantities, resource limits, and package dependencies must be explicit inputs; a feasible schedule is not necessarily globally optimal.

------------------------------------------------------------------------

## 6. 29 个任务与工具映射 / Task-to-Tool Mapping

本节按 `29_tasks_overview.md` 的 Task 01–29 顺序列出每题新增的工具。起始 Tool System v1.0 提供 6 个基础工具（3 个 Minimal Agent 内置工具 + 3 个通用数据工具）；29 个任务累计新增 117 个工具，最终达到 123 个。工具可能服务于后续多个任务，因此此表表示“首次引入任务”，不表示工具只能用于该题。

This section follows the Task 01–29 order in `29_tasks_overview.md` and lists tools first introduced for each task. The initial Tool System v1.0 supplied six baseline tools (three Minimal Agent built-ins plus three generic data tools). The 29 tasks added 117 tools, reaching 123. A tool may be reused by later tasks; the table identifies its first-introduction task, not its exclusive use.

| Task | 中文任务 / Chinese task          | English task title                                                      | Domain                 | Added | Cumulative | Tools introduced                                                                                                                                                                               |
|-----:|----------------------------------|-------------------------------------------------------------------------|------------------------|------:|-----------:|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
|   01 | 社区太阳能反送电送电日期回复     | Reply on a community solar site’s backfeed energization date            | Electrical engineering |     6 |         12 | `create_docx`, `inspect_excel`, `read_docx_blocks`, `read_excel_range`, `read_pdf_pages`, `search_pdf_text`                                                                                    |
|   02 | 冷却水冲洗与钝化计划             | Flushing and passivation of a data hall’s process cooling water         | Mechanical engineering |     7 |         19 | `calculate_pipe_hydraulics`, `check_schedule_resources`, `create_zip_archive`, `inspect_dxf`, `interpolate_curve`, `query_dxf_entities`, `validate_csv`                                        |
|   03 | 数据中心场地 IFC 模型            | Feasible data-center site design as an IFC model                        | Civil engineering      |     5 |         24 | `calculate_screened_sound`, `check_planar_network`, `check_site_layout`, `create_ifc_site_model`, `route_planar_path`                                                                          |
|   04 | 数据大厅设备工程量清单           | Device takeoff and priced bill of materials for a data hall             | Electrical engineering |     7 |         31 | `aggregate_csv`, `calculate_assembly_bom`, `find_image_components`, `inspect_image_region`, `locate_plan_points`, `match_image_symbols`, `write_csv_rows`                                      |
|   05 | 数据大厅 MEP 无碰撞路由          | Clash-free MEP routing through a data hall                              | Mechanical engineering |     3 |         34 | `check_rectilinear_network_3d`, `route_rectilinear_3d`, `write_ifc_extrusion_script`                                                                                                           |
|   06 | 偏移结构网格下的 MEP 路由        | Clash-free MEP routing through a data hall on an offset structural grid | Mechanical engineering |     2 |         36 | `check_mep_clearances`, `rank_equipment_offsets`                                                                                                                                               |
|   07 | Division 26 电气项目规范         | Division 26 project specifications for an Army facility                 | Electrical engineering |     8 |         44 | `calculate_radial_faults`, `calculate_room_photometry`, `check_generator_steps`, `evaluate_feeder_options`, `query_ifc_entities`, `read_spec_guide`, `write_spec_docx`, `write_xlsx_table`     |
|   08 | 紧急溢洪道校核                   | Emergency spillway check behind a plan-check comment                    | Civil engineering      |     4 |         48 | `calculate_open_channel`, `calculate_stage_storage`, `check_hydrograph_storage`, `check_weir_capacity`                                                                                         |
|   09 | 工程师估算复核                   | Engineer’s estimate checked before a bond conversation                  | Civil engineering      |     3 |         51 | `calculate_revised_bond`, `reconcile_estimate_items`, `summarize_reach_lengths`                                                                                                                |
|   10 | EOR 审查意见修订                 | Issue an engineer-of-record review’s corrections to two bid packages    | Structural engineering |     6 |         57 | `calculate_issue_cost`, `pack_indivisible_groups`, `read_pdf_annotations`, `read_pdf_text_positions`, `read_xml_records`, `trace_dependency_impact`                                            |
|   11 | 填土压实验收                     | Acceptance of slab-on-grade fill compaction testing                     | Civil engineering      |     3 |         60 | `check_fill_compaction`, `check_fill_lift_coverage`, `edit_docx_template`                                                                                                                      |
|   12 | 火灾模拟不收敛处理               | Disposition of a non-converging fire-simulation solve                   | Mechanical engineering |     4 |         64 | `assess_les_resolution`, `compare_foam_dictionaries`, `derive_plume_time_controls`, `project_solver_wallclock`                                                                                 |
|   13 | 火灾模拟与试验验证备忘录         | Validation memo for a fire-resistance simulation against its test       | Mechanical engineering |     2 |         66 | `analyze_threshold_crossings`, `calculate_validation_error`                                                                                                                                    |
|   14 | 建筑独立基础沉降验证             | Settlement verification of a building block’s spread footings on clay   | Civil engineering      |     4 |         70 | `calculate_primary_settlement`, `calculate_strain_settlement`, `estimate_consolidation_time`, `summarize_settlement_monitoring`                                                                |
|   15 | 数据园区基础方案选择             | Spread footings or aggregate piers for six data-campus building pads    | Civil engineering      |     6 |         76 | `calculate_footing_bearing`, `calculate_footing_quantities`, `calculate_layered_footing_settlement`, `check_footing_rc_section`, `check_wall_footing_stability`, `optimize_foundation_program` |
|   16 | 既有占用楼层上方框架延伸施工方案 | Method package for a frame extension over an occupied floor             | Civil engineering      |     5 |         81 | `audit_resource_packages`, `schedule_resource_packages`, `screen_crane_positions`, `screen_scaffold_options`, `screen_shoring_options`                                                         |
|   17 | 冷却系统热排放替换全寿命成本     | Life-cycle cost of a condenser-water heat rejection replacement         | Mechanical engineering |     6 |         87 | `build_weather_scenarios`, `calculate_life_cycle_cost`, `check_cooling_water_cycles`, `describe_heat_rejection_model`, `read_idf_objects`, `simulate_heat_rejection`                           |
|   18 | 景观图纸修订                     | Street-tree revision worked into a landscape resubmittal                | Civil engineering      |     3 |         90 | `check_frontage_canopy`, `compare_landscape_water_demand`, `read_eml_message`                                                                                                                  |
|   19 | LES 网格分辨率依据               | Mesh-resolution basis for an LES fire case                              | Mechanical engineering |     1 |         91 | `compare_les_ambient_basis`                                                                                                                                                                    |
|   20 | 低压电缆选型                     | Low-voltage wire schedule with voltage drop and duct-bank ampacity      | Electrical engineering |     5 |         96 | `calculate_cable_heat_balance`, `calculate_duct_mutual_heating`, `optimize_cable_program`, `screen_cable_candidates`, `write_dxf_schedule`                                                     |
|   21 | 中压电缆输送与敷设研究           | Conveyance study for a 13.8 kV site distribution                        | Electrical engineering |     5 |        101 | `calculate_cable_pull`, `calculate_construction_rollup`, `calculate_trench_takeoff`, `lookup_discrete_xlsx`, `write_xlsx_formulas`                                                             |
|   22 | 光伏系统投运许可备忘录           | Permission-to-operate memo for an office complex’s PV system            | Electrical engineering |     3 |        104 | `audit_test_matrix`, `check_pv_string_design`, `search_xlsx_cells`                                                                                                                             |
|   23 | 馈线容量预申请回复               | Response to a pre-application request for feeder capacity               | Electrical engineering |     1 |        105 | `reconcile_feeder_capacity`                                                                                                                                                                    |
|   24 | 屋面钢承板设计                   | Roof deck design for gravity and lateral loads                          | Structural engineering |     4 |        109 | `analyze_shear_diaphragm`, `audit_roof_deck_zones`, `map_roof_load_cells`, `screen_roof_deck_options`                                                                                          |
|   25 | 地震横隔板剪力分析               | Seismic diaphragm shears and shear-wall loads                           | Structural engineering |     4 |        113 | `analyze_membrane_diaphragm`, `calculate_flexible_diaphragm_beam`, `condense_precast_wall_segments`, `register_ply_survey`                                                                     |
|   26 | 基坑支护设计验证                 | Verification of a revised shoring design ahead of an excavation         | Civil engineering      |     4 |        117 | `check_anchored_wall_toe`, `check_confined_base_heave`, `check_tieback_bond_geometry`, `integrate_layered_wall_pressure`                                                                       |
|   27 | 太阳能补充并网审查               | Supplemental interconnection review memo for a solar project            | Electrical engineering |     1 |        118 | `audit_interval_load_window`                                                                                                                                                                   |
|   28 | 太阳能见证试验包                 | Witness-test scope and schedule for municipal solar arrays              | Electrical engineering |     1 |        119 | `audit_catalog_membership`                                                                                                                                                                     |
|   29 | 风荷载横隔板剪力分析             | Roof diaphragm shears and shear-wall loads for wind                     | Structural engineering |     4 |        123 | `calculate_wind_patch_transfer`, `check_independent_wall_panels`, `read_ifc_property_sets`, `solve_structured_diaphragm`                                                                       |

### 6.1 任务覆盖观察 / Observations from Task Coverage

- 工具建设并非严格按专业目录一次性规划，而是围绕任务暴露出的资料处理和工程计算缺口逐题扩展。 / The library was not created from a fixed discipline taxonomy; it expanded task by task as document and engineering gaps emerged.
- 文档、CAD/BIM、数据处理工具具有跨任务复用性；部分工程校核工具更专用于特定计算边界。 / Document, CAD/BIM, and data tools are broadly reusable; some engineering checks are specialized to narrow calculation scopes.
- Task 24–29 显著补充了屋面、横隔板、岩土支护、馈线证据和风荷载结构路径能力。 / Tasks 24–29 added substantial roof, diaphragm, excavation-support, feeder-evidence, and wind-load-path capabilities.
- 首次引入关系不等于完整任务解法；一个任务可能同时依赖原有工具、MCP 工具和人工/LLM 判断。 / First-introduction mapping is not a complete task solution; a task may combine existing tools, MCP tools, and LLM/human engineering judgment.

------------------------------------------------------------------------

## 7. 算法与计算方法 / Algorithms and Computational Methods

以下列出源码和工具描述明确支持的主要方法，不将工具包装成通用求解器。

The following methods are explicitly supported by the source code or tool descriptions. The tools should not be interpreted as general-purpose solvers.

| 方法 / Method                                                    | 对应工具 / Tools                                                                | 说明与边界 / Scope and boundary                                                                                                                                                                                        |
|------------------------------------------------------------------|---------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 工程公式与解析计算 / Engineering equations                       | Electrical, hydraulics, drainage, foundations, settlement, cooling, cable tools | 公式、单位和设计依据由输入明确提供；工具通常不自动选择规范条文或设计参数。 / Equations, units, and design basis are explicit inputs; tools generally do not select code provisions or design parameters automatically. |
| 分段线性插值 / Piecewise linear interpolation                    | `interpolate_curve`, `analyze_threshold_crossings`                              | 不外推；重复横坐标或越界输入按工具约定处理。 / No extrapolation; duplicate abscissas and out-of-range inputs are handled explicitly.                                                                                   |
| 数值积分 / Numerical integration                                 | Drainage storage, layered settlement, wall pressure, flexible diaphragm         | 按给定分层、区间或采样数据进行积分；不能替代缺失的物理边界条件。 / Integrates supplied layers, intervals, or samples; cannot replace missing physical boundary conditions.                                             |
| 二分搜索 / Bisection                                             | `calculate_open_channel`                                                        | 在调用方给定的边界内求正常水深，设有迭代上限。 / Solves normal depth within caller-supplied bounds with an iteration cap.                                                                                              |
| 可见性图 + Dijkstra / Visibility graph + Dijkstra                | `route_planar_path`                                                             | 二维平面路径搜索；采用保守缓冲，不是车辆转弯半径设计。 / 2D planar path search with conservative buffers; not a vehicle turning-radius design.                                                                         |
| 稀疏状态 A\* / Sparse-state A\*                                  | `route_rectilinear_3d`                                                          | 在给定非均匀坐标层级上搜索，不构造密集三维体素。 / Searches supplied nonuniform coordinate levels without a dense 3D voxel grid.                                                                                       |
| 连通域与模板相关 / Connected components and template correlation | `find_image_components`, `match_image_symbols`                                  | 图像候选定位；结果需要人工复核，不自动成为已核实工程量。 / Candidate image localization; results require review and are not verified takeoff by themselves.                                                            |
| 刚体配准与 SVD / Rigid registration with SVD                     | `register_ply_survey`                                                           | 以控制点估计旋转和平移，不包含尺度变化；要求控制点几何条件良好。 / Estimates rotation and translation from controls without scale; control geometry must be adequate.                                                  |
| Q4 膜单元与 Cholesky / Q4 membrane elements and Cholesky         | `analyze_membrane_diaphragm`                                                    | 平面应力膜单元、杆件与弹簧组装；网格和荷载由调用方提供。 / Assembles plane-stress membrane elements, bars, and springs; mesh and loads are caller-supplied.                                                            |
| 带状 Cholesky / Banded Cholesky                                  | `solve_structured_diaphragm`                                                    | 使用紧凑带状存储求解结构化横隔板；有 DOF、带宽、矩阵存储和工况预算。 / Uses compact band storage for a structured diaphragm model with explicit DOF, bandwidth, storage, and case budgets.                             |
| 动态规划 / Dynamic programming                                   | `optimize_foundation_program`                                                   | 对已提供的离散候选和场景进行成本选择；不生成几何，也不搜索未给出的候选。 / Selects among supplied discrete candidates and scenarios; does not generate geometry or invent candidates.                                  |
| 分支定界 / Branch and bound                                      | `pack_indivisible_groups`, `optimize_cable_program`                             | 有搜索预算；预算耗尽时必须保留可行解与未证明最优的状态。 / Search is budgeted; budget exhaustion must preserve the incumbent and avoid a false optimality claim.                                                       |
| 串行资源排程 / Serial resource scheduling                        | `schedule_resource_packages`                                                    | 以显式优先级和资源约束构造可行计划，不声称全局最优。 / Builds a feasible plan from explicit priorities and resource limits; does not claim global optimality.                                                          |
| 证据规则与精确匹配 / Evidence rules and exact matching           | `audit_test_matrix`, `audit_catalog_membership`, `trace_dependency_impact`      | 只对调用方提供的来源、身份和引用执行规则校验；不做模糊推断或权威性裁定。 / Applies rules to supplied sources, identities, and references; does not perform fuzzy inference or determine authority.                     |

------------------------------------------------------------------------

## 8. 运行环境、依赖与资源约束 / Runtime, Dependencies, and Resource Constraints

### 8.1 Python 与模型配置 / Python and Model Configuration

- `submission.yaml` 指定 Python 3.12 虚拟环境。 / `submission.yaml` provisions a Python 3.12 virtual environment.
- 当前提交配置中的模型标识为 `gemini/gemini-3.6-flash`。 / The current submission model identifier is `gemini/gemini-3.6-flash`.
- Python 工具不自行调用第二个模型、远程 AI 服务或 GPU 推理；工程计算由本地确定性代码执行。 / Python tools do not invoke a second model, remote AI service, or GPU inference; engineering computations are performed by local deterministic code.

### 8.2 requirements.txt 固定依赖 / Pinned Runtime Dependencies

| 依赖 / Package           | 固定版本 / Pinned version | 主要用途 / Main use                                                                |
|--------------------------|--------------------------:|------------------------------------------------------------------------------------|
| `openai`                 |                    3.26.1 | OpenAI-compatible 模型 API 客户端 / OpenAI-compatible model API client             |
| `websockets`             |                    15.0.1 | TaskBridge/WebSocket 通信依赖 / TaskBridge/WebSocket transport dependency          |
| `pydantic`               |                    2.13.5 | Python 工具输入模型和严格参数校验 / Python tool input models and strict validation |
| `jsonschema`             |                    4.26.0 | MCP 工具输入 Schema 校验 / MCP input-schema validation                             |
| `pypdf`                  |                     5.9.0 | PDF 文本与批注读取 / PDF text and annotation access                                |
| `openpyxl`               |                     3.1.5 | XLSX/XLSM 工作簿读写 / XLSX/XLSM workbook access                                   |
| `python-docx`            |                     1.2.0 | DOCX 文档处理 / DOCX processing                                                    |
| `ezdxf`                  |                     1.4.4 | DXF 图纸读取与生成 / DXF reading and generation                                    |
| `shapely`                |                     2.1.2 | 二维几何和空间关系 / 2D geometry and spatial predicates                            |
| `Pillow`                 |                    12.3.0 | 栅格图像基础处理 / Raster image primitives                                         |
| `opencv-python-headless` |                 4.13.0.92 | 无 GUI 图像处理和模板匹配 / Headless image processing and template matching        |

`requirements.txt` 未单独固定 NumPy；文件注释说明其由 OpenCV/ezdxf 依赖链提供。实际部署仍应以目标环境解析出的完整依赖锁定结果为准。

`requirements.txt` does not pin NumPy directly; its comment states that NumPy is supplied through the OpenCV/ezdxf dependency chain. Deployment should still be validated against the fully resolved dependency set in the target environment.

### 8.3 资源控制方式 / Resource-Bounding Techniques

- 对路径搜索、候选组合、矩阵规模、数据行数、输出字节数和分页设置显式上限。 / Explicit caps are used for path search, candidate combinations, matrix size, row counts, output bytes, and pagination.
- 优先采用稀疏状态、局部索引、分批读取、分页输出和任务端文件落盘。 / Prefer sparse states, local indexes, chunked reads, paginated output, and task-side file outputs.
- 大结果优先写入任务文件，只向模型返回摘要、路径、数量和关键诊断。 / Large results are written to task files; the model receives summaries, paths, counts, and key diagnostics.
- 同步 Python handler 在线程中执行，但不能依靠线程取消强制终止任意同步算法。 / Sync handlers run in a worker thread, but thread cancellation cannot forcibly terminate arbitrary synchronous work.
- Agent 容器和 Task 容器资源及依赖必须分开核对。 / Agent-container and Task-container resources and dependencies must be assessed separately.

------------------------------------------------------------------------

## 9. 测试与代码质量 / Testing and Code Quality

### 9.1 最终测试基线 / Final Test Baseline

从 Minimal Agent 连续应用 ToolSystem v1.0、Task 01–29 和 WarningFix v1.0–v1.5 后，重建源码并运行：

After applying ToolSystem v1.0, Task 01–29, and WarningFix v1.0–v1.5 to Minimal Agent, the reconstructed source was tested with:

``` bash
python -W error -m unittest discover -s tests/tool_system -q
python -m tool_system.catalog --check
```

结果为 **205 项测试、203 项通过、2 项跳过、0 项失败**；`catalog --check` 通过。两项跳过均为可选 IFC 运行库/独立解析器未安装：`test_generated_script_native_ifc` 和 `test_optional_ifc_parser_and_mesh`。本次重建环境的测试解释器为 Python 3.13.5；提交配置目标为 Python 3.12。另有 v1.4 的 WSL 静态审计环境记录为 Python 3.12.16。

The result was **205 tests, 203 passed, 2 skipped, and 0 failed**; `catalog --check` passed. Both skips require optional IFC runtime/parser packages: `test_generated_script_native_ifc` and `test_optional_ifc_parser_and_mesh`. The reconstruction test runtime used Python 3.13.5, while the submission targets Python 3.12. The v1.4 WSL static-audit environment recorded Python 3.12.16.

### 9.2 Docstring 契约 / Docstring Contract

WarningFix v1.5 将 Docstring 参数说明提升为注册时强制契约：123 个工具的 903 个函数参数均有非空 `Args` 描述，其中 58 个 `ToolContext` 注入参数也必须说明用途、注入机制及不可由 LLM 提供。新增 `tests/tool_system/test_docstring_contract.py` 防止遗漏回归。

WarningFix v1.5 made parameter documentation a registration-time contract: all 903 parameters across the 123 tools have non-empty `Args` descriptions. The 58 injected `ToolContext` parameters must also document their purpose, injection mechanism, and the fact that the LLM must not supply them. `tests/tool_system/test_docstring_contract.py` protects this contract against regression.

### 9.3 最后一次静态审计 / Last Static Audit

用户决定在 WarningFix v1.5 后不再开展静态审计。因此，以下数据是 **v1.4 的最后一次静态审计结果，不代表 v1.5 重新审计结果**：

The user decided not to run another static audit after WarningFix v1.5. Therefore, the following figures are the **last static-audit results from v1.4 and are not a re-audit of v1.5**:

| 检查器 / Checker | v1.4 最后审计 / Last v1.4 result | 说明 / Notes                                                                                                                                              |
|------------------|---------------------------------:|-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| Ruff core        |                            **0** | 基础规则无诊断 / No core-rule findings                                                                                                                    |
| Ruff additional  |                           **28** | 12 个文件；包括中文/英文标点、可变默认值、泛型写法和动态属性等规则 / 12 files; punctuation, mutable defaults, generic syntax, and dynamic-attribute rules |
| Pyright Standard |                            **4** | 全部是测试文件中缺少可选 `ifcopenshell` / `ifcopenshell.geom` 导入 / All are missing optional imports in tests                                            |
| Pyright Strict   |                        **6,289** | 主要为 Unknown 类型、缺少参数类型、缺少泛型参数等严格模式诊断 / Mostly unknown types, missing parameter types, and missing type arguments                 |

Standard 与 Strict 诊断不能相加；Strict 会重复包含部分 Standard 问题。Strict 诊断数量不等于运行时错误数。v1.5 的重点是 Docstring 注册契约和测试回归，按用户决定没有再运行 Ruff/Pyright。

Standard and Strict diagnostics must not be added together; Strict overlaps with some Standard findings. Strict diagnostic count is not a runtime-error count. v1.5 focused on the docstring registration contract and regression tests; Ruff/Pyright were not rerun, by user decision.

------------------------------------------------------------------------

## 10. 版本演进 / Development and Version History

### 10.1 Patch 序列 / Patch Sequence

| 阶段 / Stage                        | Patch             | 内容 / Purpose                                                                                                                                                                                |
|-------------------------------------|-------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 工具系统基线 / Tool-system baseline | `ToolSystem_v1.0` | 建立 Registry、Decorator、Schema、Loader、Executor、MCP/LLM Adapter 和初始 6 个工具。 / Introduced the core tool-system modules and initial six tools.                                        |
| 任务扩展 / Task expansion           | `Task01`–`Task29` | 每题按实际缺口增加工具、测试、bootstrap 模块清单和 Catalog。 / Added task-driven tools, tests, bootstrap entries, and catalog updates.                                                        |
| 第一轮维护 / Maintenance            | `WarningFix_v1.0` | 清理首轮警告并完善核心类型契约。 / Removed initial warnings and strengthened core typing contracts.                                                                                           |
| 第二轮维护 / Maintenance            | `WarningFix_v1.1` | 补充 TaskBridge/MCP 类型及异常响应处理。 / Improved TaskBridge/MCP typing and malformed-response handling.                                                                                    |
| 第三轮维护 / Maintenance            | `WarningFix_v1.2` | 按真实静态诊断修复运行代码和测试类型问题。 / Fixed runtime and test typing issues based on static diagnostics.                                                                                |
| 第四轮维护 / Maintenance            | `WarningFix_v1.3` | 定向处理残余 Standard 类型诊断。 / Targeted remaining Standard type diagnostics.                                                                                                              |
| 第五轮维护 / Maintenance            | `WarningFix_v1.4` | 继续清理 Ruff 扩展规则和馈线测试类型问题。 / Further cleaned Ruff additional rules and feeder-test typing.                                                                                    |
| 最终维护 / Final maintenance        | `WarningFix_v1.5` | 补齐 57 个缺失的 context 参数说明，强化注册校验并新增 Docstring 契约测试。 / Added 57 missing context descriptions, strengthened registration validation, and added docstring-contract tests. |

合计 36 份 Patch：1 份 Tool System 基线 + 29 份任务 Patch + 6 份 WarningFix Patch。WarningFix 阶段不增加 Python 工具数量，最终仍为 123。

There are 36 patches in total: one Tool System baseline, 29 task patches, and six WarningFix patches. WarningFix patches did not increase the Python tool count; the final count remains 123.

### 10.2 两份既有管理文档 / Existing Management Documents

| 文档 / Document              | 用途 / Purpose                                                                                                                                                 | 更新规则 / Update rule                                                                               |
|------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------|
| `docs/tool_system_design.md` | 架构、注册、Schema、执行和开发规范。 / Architecture, registration, schemas, execution, and development rules.                                                  | 架构或契约变化时更新。 / Update when architecture or contracts change.                               |
| `docs/tool_catalog.md`       | 从真实 Registry 生成的工具参数、Schema、描述、返回说明和会话依赖。 / Generated tool descriptions, parameters, schemas, return notes, and session dependencies. | 新增、修改或删除工具后运行 Catalog 生成器。 / Regenerate after tool additions, changes, or removals. |

本总结是第三份说明性文档，不替代以上两份管理文档。`tool_system_summary.md` 总结能力和研发结果；`tool_catalog.md` 仍是工具接口事实来源。

This summary is a third explanatory document and does not replace the two management documents. `tool_system_summary.md` summarizes capabilities and development results; `tool_catalog.md` remains the interface source of truth.

------------------------------------------------------------------------

## 11. 能力边界与风险 / Capability Boundaries and Risks

1.  **输入证据依赖 / Evidence dependency:** 工具只处理调用方明确提供的数据、参数、规则和引用；不会自动确认来源文件权威性、版本优先级或事实完整性。 / Tools operate on explicitly supplied data, parameters, rules, and references; they do not independently establish source authority, revision precedence, or evidentiary completeness.
2.  **不等于工程审批 / Not engineering approval:** 数值通过、求解收敛或候选可行，不自动等于规范符合、设计批准、许可或投运。 / A numerical pass, solver convergence, or feasible candidate does not automatically mean code compliance, design approval, permitting, or permission to operate.
3.  **模型范围受限 / Bounded models:** 多个工具采用单段、单场景、简化边界或调用方给定系数；不能外推为完整系统模型。 / Many tools use a single segment, scenario, simplified boundary, or caller-supplied coefficient; they must not be generalized into full-system models.
4.  **候选识别需复核 / Candidate detection needs review:** 图像符号匹配、OCR-like raster inspection 和部分几何候选定位不构成自动确认的工程量。 / Symbol matching, raster inspection, and geometric candidate location do not constitute verified takeoff quantities.
5.  **优化受搜索预算约束 / Optimization is budget-bounded:** 分支定界和离散优化只对给定候选、约束和预算有效；预算耗尽时不得声称已证明最优。 / Branch-and-bound and discrete optimization apply only to supplied candidates, constraints, and budgets; optimality must not be claimed after budget exhaustion.
6.  **文件与容器隔离 / Container separation:** Agent 与 Task 容器不应被假设为共享路径、依赖或内存；任务文件操作通过 TaskBridge。 / Agent and Task containers must not be assumed to share paths, dependencies, or memory; task-file operations go through TaskBridge.
7.  **输出为文本优先 / Text-first outputs:** 当前 Harness 对模型主要提供文本/结构化文本；二进制资源不直接转成模型可读的多模态输入。 / The current Harness primarily returns text and structured text; binary resources are not automatically converted into multimodal model inputs.
8.  **无动态工具筛选 / No dynamic tool filtering:** 当前完整工具列表可能带来上下文和工具选择成本；语义检索或按任务过滤尚未实施。 / The complete tool list may incur context and tool-selection costs; semantic retrieval and task-specific filtering are not implemented.
9.  **可选 IFC 验证缺口 / Optional IFC validation gap:** 两项 IFC 测试因可选原生运行库/解析器未安装而跳过；不能把这两项跳过解释为 IFC 端到端验证已通过。 / Two IFC tests are skipped without optional native runtime/parser packages; the skips do not establish end-to-end IFC validation.

------------------------------------------------------------------------

## 12. 下一阶段建议 / Recommendations for the Next Phase

本章是规划建议，不表示相关能力已经实现。

This chapter contains recommendations, not claims about already implemented functionality.

### 12.1 从“工具数量”转向“工具使用质量” / Shift from Tool Count to Tool-Use Quality

- 建立任务级调用日志指标：工具选择正确率、参数校验失败率、成功率、耗时、输出截断率和重试次数。 / Track task-level tool-selection accuracy, validation failures, success rate, latency, output clipping, and retries.
- 对典型任务建立端到端回归样例，分别检查最终交付物和关键中间证据。 / Create end-to-end regression cases for representative tasks, checking both deliverables and intermediate evidence.
- 对高复用工具建立稳定的输入样例、边界样例和失败样例。 / Maintain stable normal, boundary, and failure cases for high-reuse tools.

### 12.2 控制模型工具上下文 / Control Tool Context

- 在保持当前全量暴露基线的前提下，先统计每轮工具 Schema Token 占用和模型拒绝/误选情况。 / Measure per-turn schema token cost and model rejection/mis-selection before changing the current full-exposure baseline.
- 若确有必要，再设计显式、可审计的工具分组或任务级筛选；不要未经评估就引入动态发现。 / Only if evidence justifies it, design explicit and auditable tool groups or task-level filtering; do not introduce dynamic discovery without evaluation.

### 12.3 建立工程证据链 / Build Engineering Evidence Chains

- 让工具输出携带来源文件、页码/单元格/实体 ID、单位、计算假设和适用边界。 / Preserve source file, page/cell/entity IDs, units, assumptions, and applicability boundaries in tool outputs.
- 将“计算结果”“证据状态”“工程判断”“审批状态”分开表达。 / Separate computed result, evidence state, engineering judgment, and approval state.
- 优先扩展通用能力，不按任务编号硬编码答案或评分逻辑。 / Extend reusable capabilities rather than hard-coding task IDs, answers, or grading logic.

### 12.4 性能与可靠性 / Performance and Reliability

- 对耗时计算设置显式工作预算和可观测进度；对大文件使用分页和任务端文件输出。 / Apply explicit work budgets and observable progress to expensive computations; use pagination and task-side files for large artifacts.
- 记录工具级耗时、输入规模和输出规模，识别真正的性能瓶颈。 / Record tool latency, input size, and output size to identify real bottlenecks.
- 对 MCP 服务不可用、Schema 不兼容和输出截断建立可诊断状态。 / Expose diagnosable states for unavailable MCP servers, schema incompatibility, and clipped outputs.

------------------------------------------------------------------------

## 13. 附录 / Appendices

### Appendix A. 工具快速索引 / Quick Tool Index

完整工具清单按第 4 章的 15 个能力类别排列。以下列出名称索引，便于检索：

The complete catalog is organized by the 15 capability categories in Chapter 4. The following index lists all tool names for quick lookup:

| Tool | Tool | Tool | Tool |
|------|------|------|------|

`bash` \| `read_file` \| `write_file` \| `inspect_json` \|  
`preview_csv` \| `calculate_statistics` \| `read_pdf_pages` \| `search_pdf_text` \|  
`inspect_excel` \| `read_excel_range` \| `create_docx` \| `read_docx_blocks` \|  
`inspect_dxf` \| `query_dxf_entities` \| `calculate_pipe_hydraulics` \| `interpolate_curve` \|  
`check_schedule_resources` \| `validate_csv` \| `create_zip_archive` \| `check_site_layout` \|  
`route_planar_path` \| `check_planar_network` \| `create_ifc_site_model` \| `calculate_screened_sound` \|  
`find_image_components` \| `inspect_image_region` \| `match_image_symbols` \| `aggregate_csv` \|  
`write_csv_rows` \| `locate_plan_points` \| `calculate_assembly_bom` \| `check_rectilinear_network_3d` \|  
`route_rectilinear_3d` \| `write_ifc_extrusion_script` \| `rank_equipment_offsets` \| `check_mep_clearances` \|  
`read_spec_guide` \| `write_spec_docx` \| `write_xlsx_table` \| `query_ifc_entities` \|  
`calculate_room_photometry` \| `calculate_radial_faults` \| `check_generator_steps` \| `evaluate_feeder_options` \|  
`calculate_open_channel` \| `calculate_stage_storage` \| `check_hydrograph_storage` \| `check_weir_capacity` \|  
`calculate_revised_bond` \| `reconcile_estimate_items` \| `summarize_reach_lengths` \| `read_pdf_annotations` \|  
`read_pdf_text_positions` \| `read_xml_records` \| `trace_dependency_impact` \| `pack_indivisible_groups` \|  
`calculate_issue_cost` \| `check_fill_compaction` \| `check_fill_lift_coverage` \| `edit_docx_template` \|  
`assess_les_resolution` \| `derive_plume_time_controls` \| `project_solver_wallclock` \| `compare_foam_dictionaries` \|  
`analyze_threshold_crossings` \| `calculate_validation_error` \| `calculate_primary_settlement` \| `calculate_strain_settlement` \|  
`estimate_consolidation_time` \| `summarize_settlement_monitoring` \| `calculate_footing_bearing` \| `calculate_footing_quantities` \|  
`calculate_layered_footing_settlement` \| `check_footing_rc_section` \| `check_wall_footing_stability` \| `optimize_foundation_program` \|  
`audit_resource_packages` \| `schedule_resource_packages` \| `screen_crane_positions` \| `screen_scaffold_options` \|  
`screen_shoring_options` \| `build_weather_scenarios` \| `read_idf_objects` \| `calculate_life_cycle_cost` \|  
`describe_heat_rejection_model` \| `simulate_heat_rejection` \| `check_cooling_water_cycles` \| `read_eml_message` \|  
`check_frontage_canopy` \| `compare_landscape_water_demand` \| `compare_les_ambient_basis` \| `calculate_cable_heat_balance` \|  
`calculate_duct_mutual_heating` \| `screen_cable_candidates` \| `optimize_cable_program` \| `write_dxf_schedule` \|  
`calculate_cable_pull` \| `calculate_trench_takeoff` \| `lookup_discrete_xlsx` \| `calculate_construction_rollup` \|  
`write_xlsx_formulas` \| `search_xlsx_cells` \| `check_pv_string_design` \| `audit_test_matrix` \|  
`reconcile_feeder_capacity` \| `map_roof_load_cells` \| `screen_roof_deck_options` \| `analyze_shear_diaphragm` \|  
`audit_roof_deck_zones` \| `condense_precast_wall_segments` \| `analyze_membrane_diaphragm` \| `register_ply_survey` \|  
`calculate_flexible_diaphragm_beam` \| `check_anchored_wall_toe` \| `check_confined_base_heave` \| `check_tieback_bond_geometry` \|  
`integrate_layered_wall_pressure` \| `audit_interval_load_window` \| `audit_catalog_membership` \| `calculate_wind_patch_transfer` \|  
`check_independent_wall_panels` \| `solve_structured_diaphragm` \| `read_ifc_property_sets` \| \|

### Appendix B. 源码目录索引 / Source Directory Index

``` text
ple-engineer-agent/
├── serve.py                       # Agent loop / Agent 主循环
├── taskbridge.py                  # TaskBridge protocol and MCP client
├── submission.yaml                # model and Python 3.12 runtime declaration
├── requirements.txt               # pinned runtime dependencies
├── docs/
│   ├── tool_system_design.md      # architecture and developer contract
│   ├── tool_catalog.md            # generated 123-tool interface catalog
│   └── tool_system_summary.md     # this bilingual summary
├── tool_system/
│   ├── types.py                   # ToolSession / ToolContext / ToolSpec / ToolResult
│   ├── decorator.py               # @tool
│   ├── schema.py                  # docstring + type hints → schema
│   ├── registry.py                # ToolRegistry
│   ├── loader.py                  # explicit module loader
│   ├── executor.py                # validation and dispatch
│   ├── mcp_adapter.py             # TaskBridge MCP adapter
│   ├── llm_adapter.py             # model-facing tool format
│   ├── catalog.py                 # generated catalog
│   └── errors.py                  # common errors
└── tools/
    ├── builtin.py
    ├── bootstrap.py
    ├── data/
    ├── document/
    ├── cad_bim/
    ├── image/
    ├── engineering/
    ├── optimization/
    └── verification/
```

### Appendix C. 关键命令 / Key Commands

``` bash
# Run the complete tool-system test suite
.venv/bin/python -W error -m unittest discover -s tests/tool_system -v

# Verify that the generated catalog matches the current registry
.venv/bin/python -m tool_system.catalog --check

# Regenerate the catalog after adding or changing tools
.venv/bin/python -m tool_system.catalog

# Compile project Python files
.venv/bin/python -W error -m compileall -q -f serve.py taskbridge.py tool_system tools tests
```

### Appendix D. 事实来源与口径 / Source Files and Counting Basis

本总结基于以下本地项目资料重建与核对：

This summary was reconstructed and checked against the following local project materials:

- `minimal-agent.zip` — Minimal Agent baseline.
- `PLE-EngineerAgent_ToolSystem_v1.0.patch` — initial Tool System implementation.
- `PLE-EngineerAgent_Task01.patch` through `PLE-EngineerAgent_Task29.patch` — 29 task-driven increments.
- `PLE-EngineerAgent_WarningFix_v1.0.patch` through `PLE-EngineerAgent_WarningFix_v1.5.patch` — six maintenance increments.
- Final reconstructed `docs/tool_system_design.md` and generated `docs/tool_catalog.md`.
- `29_tasks_overview.md` and `task_cards.jsonl` — task names, domains, declared resources, and MCP configuration metadata.
- `PLE_StaticAudit_v1.4.zip` — last static-audit report, before v1.5.

**Source-of-truth rule:** Tool names, module paths, descriptions, session dependencies, and count come from the final reconstructed generated Catalog. Task order and task-to-tool first-introduction mapping come from the 29 task overview and incremental Catalog snapshots. Runtime and dependency claims come from `submission.yaml`, `requirements.txt`, and the final design document. Where a property was not established by these sources, it is described as a limitation or recommendation rather than an implemented feature.

**事实口径：** 工具名称、模块路径、描述、会话依赖及数量来自最终重建源码生成的 Catalog；任务顺序和首次引入映射来自 29 题概览及逐题 Catalog 快照；运行时与依赖来自 `submission.yaml`、`requirements.txt` 和最终设计文档。资料未能证明的能力仅作为限制或建议，不写成已实现功能。

------------------------------------------------------------------------

*文档版本 / Document version: 1.0*  
*基线 / Baseline: Task 29 + WarningFix v1.5*  
*统计日期 / Inventory date: 2026-12-03*
