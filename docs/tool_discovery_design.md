# PLE-EngineerAgent Tool Discovery V1.0

- 状态：Discovery 独立模块 V1.0 已实现；Agent Loop Integration V1.0 已接入 `serve.py`，离线集成测试通过；真实主 LLM 29 题端到端评测待执行
- 基础：Tool Retrieval V0.1（Haystack BM25L 方程适配版）
- 决策：BM25 初步检索 + 主 LLM 语义选择 + 完整 Schema 按需加载
- 适用范围：单智能体、单任务、当前任务 Registry（Python + 当前任务 MCP）
- 依赖：不新增第三方 Python 依赖，不增加模型或独立智能体
- 实施与测试记录：[tool_discovery_implementation_report.md](tool_discovery_implementation_report.md)

## 1. 目标

当前 Tool Registry 保存完整的 Python 和 MCP 工具定义。将全部 Schema 放进每次模型请求会产生不必要的上下文开销，也会让语义相近的工程工具同时出现在模型面前。

Tool Discovery V1.0 将“发现工具”和“执行工具”分开：

1. Registry 仍然保存当前任务所有可用工具及完整 Schema。
2. BM25L 从轻量检索文本中找出少量候选工具。
3. 主 LLM 阅读候选工具卡片，判断哪些工具真正覆盖当前任务的工程需求。
4. Tool Loader 只把 LLM 选中的工具完整 Schema 加入 Active Tool Set。
5. 已加载工具在当前任务内累积保留，不因后续搜索而自动卸载。

核心原则：**BM25 负责召回候选，主 LLM 负责工程语义选择，Loader 负责披露完整 Schema，Executor 负责执行。**

## 2. 范围与非目标

### 2.1 本模块负责

- 从当前任务 Registry 自动构建 BM25L 检索索引。
- 同时检索 Python 工具和当前任务已注册的 MCP 工具。
- 提供 `discover_tools`、`load_tools` 两个 Harness 控制工具 Schema。
- 将 BM25 结果转换为有长度上限的轻量工具卡片。
- 校验 LLM 的工具选择，拒绝加载未发现或已不在 Registry 中的工具。
- 按需生成完整模型 Schema，并维护任务级 Cumulative Active Tool Set。
- 提供执行前 Active Tool 检查接口，防止绕过发现/加载直接执行未激活工具。
- 提供 Registry 变化后的显式索引刷新接口。

### 2.2 本模块不负责

- 不负责调用 LLM。Discovery Query 生成和语义重排由现有主 LLM 在正常 Agent Loop 请求中完成。
- 不增加 Planner、Reranker Agent 或第二个模型。
- 不修改 Python 工具、MCP 工具的业务实现和输入 Schema。
- 不替代 Registry、Executor、Context System、Memory System 或 TaskBridge。
- 不决定任务计划，不执行工程工具，不负责工具结果压缩。
- Discovery 子模块本身不负责调度 Agent Loop；当前运行时接入由 `docs/agent_loop_design.md` 中的 Loop Integration V1.0 负责。

## 3. 总体架构

```text
Task startup
    |
    +--> load Python tools
    +--> register current-task MCP tools
    |
    v
ToolRegistry (all full ToolSpec definitions)
    |
    v
ToolDiscoveryManager
    |
    +--> Runtime search projection --> BM25L Retriever
    |
    +--> ActiveToolSet (cumulative)
    |
    +--> discover_tools / load_tools control schemas

Initial model tools:
    discover/load controls + update_plan + 6 always-on tools
    |
    v
LLM calls discover_tools(query)
    |
    v
BM25L Top 10 --> lightweight candidate cards
    |
    v
Main LLM semantic selection
    |
    v
LLM calls load_tools(selected candidates)
    |
    v
validate selection --> load full JSON Schemas
    |
    v
Updated model tools:
    discovery controls + Harness controls + all active full schemas
    |
    v
Next normal model request --> ordinary tool calls
    |
    v
ActiveToolSet execution guard --> existing ToolExecutor
```

### 3.1 模型调用次数

没有额外的独立 LLM 调用：

- 主 LLM 在正常对话中单独发起 `discover_tools`，Harness 返回候选卡片。
- 主 LLM 在后续正常对话中单独调用 `load_tools`，Harness 更新下一轮的完整工具 Schema 列表。
- Discovery / Load 控制调用不得与普通工程工具调用打包；加载后必须等下一轮模型请求拿到完整 Schema，再调用新工具。
- 选中工具的实际调用仍由原 Agent Loop 发起。

因此，工具发现会占用正常的模型交互轮次和 Token，但不创建额外智能体或后台模型请求。

## 4. 任务生命周期

### 4.1 初始化

调用顺序必须是：

1. 创建任务级 `ToolRegistry`。
2. 加载 `TOOL_MODULES` 中的 Python 工具。
3. 通过 TaskBridge 注册当前任务可用的 MCP 工具。
4. 创建 `ToolDiscoveryManager(registry, ...)`。
5. 按 Loop 决策指定 always-on 工具及其他 Harness 控制工具。

Manager 在本任务 Python 和 MCP 注册结束后创建。索引使用成功注册的工具。MCP 服务不可用、分页不完整或有定义被拒绝时，Loop 将有界的可用性和注册状态报告给模型。

### 4.2 初始模型工具集

当前 `serve.py` 的 Execution Agent 初始请求默认暴露 9 个工具：6 个 always-on、2 个 Discovery 控制工具和 1 个 `update_plan` 控制工具。always-on 名称按当前 Registry 实际注册情况筛选。

初始请求只暴露：

- `discover_tools`：搜索轻量候选卡片。
- `load_tools`：从已发现候选中选择并加载完整 Schema。
- Loop 显式传入的 Harness 控制工具，例如 `update_plan`。
- Loop 显式指定的 always-on 工具。

推荐 always-on 工具名称定义在 `DEFAULT_ALWAYS_ON_TOOL_NAMES`：`bash`、`read_file`、`write_file`、`memory_read`、`memory_write`、`memory_update`。Manager 不会自动假定这些工具一定存在；调用方只应传入当前 Registry 中实际注册的名称。

其他工程工具（包括 MCP）默认不进入初始模型工具列表，但仍留在 Registry 和 BM25 索引中。

### 4.3 Discovery

LLM 以单独的控制工具调用发起搜索，不要与普通工程工具调用放在同一个 assistant 响应中。

```json
{"query": "cooling water flushing pipe flow velocity pressure loss"}
```

Manager 执行 BM25L 检索，默认 `top_k=10`，返回轻量候选卡片。卡片包括：

- 工具名称、描述、模块、来源；
- 返回值说明；
- 最多 12 个顶层参数名及参数描述；
- 超出显示上限时的 `omitted_parameter_count`。

单卡片字段有长度限制。候选卡片不包含完整 `input_schema`、嵌套 Schema、执行代码或 BM25 分数。BM25 分数不是概率，V1.0 不使用固定分数阈值自动加载。

一次搜索无结果时返回 `no_matches`，不伪造候选。LLM 可以改用同义工程术语重新搜索；不应重复发送等价查询。

### 4.4 LLM 语义选择与加载

LLM 只能从已经返回的候选卡片中选择工具。每项选择包含：

- `name`：候选卡片中的精确工具名称；
- `role`：`required` 或 `supporting`；
- `reason`：可选的简短任务相关理由。

单次最多加载 10 个工具。Manager 校验：

- 输入是非空数组；
- 名称唯一、格式正确；
- role 合法；
- 新工具必须在本任务已发现候选池中；
- 工具仍然存在于当前 Registry；
- 选择不会超过累计 Active Schema 字符预算。

验证采用原子提交：只要有一项不合法，整批都不加载。已经激活的工具可以重复选择；重复选择不会重复添加，必要时可将角色从 supporting 提升为 required。

加载成功后，Manager 返回更新后的模型工具列表。下一轮请求应包含全部 Active Tool Set 的完整 Schema，而不是只包含刚刚新加载的工具。Loop 必须在下一次模型请求前更新工具列表；不能在同一个 assistant 响应中执行刚刚才加载、模型生成该响应时尚未见过 Schema 的工具调用。

### 4.5 执行

Discovery 控制调用由 Manager 的 `handle_control_call()` 处理；普通工程工具仍由原 `ToolExecutor` 执行。

当前 Loop 中，普通 Execution 工具执行必须先通过 `ToolDiscoveryManager.execute_active()` 检查。Registry 中存在不代表模型已获准调用：只有 Active Tool Set 中的工具才可由执行 Agent 调用。`discover_tools` / `load_tools` 必须作为单独工具调用；若与其他调用混批，整批拒绝，不执行任何副作用。

Verifier 继续使用现有只读工具白名单，不通过 Discovery 扩大权限，也不因执行 Agent 的 Active Tool Set 而放宽只读限制。

## 5. 索引与检索配置

### 5.1 检索算法

- 算法：适配自 Haystack InMemoryDocumentStore 的 BM25L 评分方程。
- 默认参数：`k1=1.5`、`b=0.75`、`delta=0.5`。
- Tokenizer：Unicode NFKC、大小写归一化、snake_case / kebab-case / camelCase / acronym / 字母数字边界拆分；CJK 使用轻量字符 unigram + bigram。
- 不使用 Embedding、GPU、向量数据库、远程检索服务或外部 BM25 包。

### 5.2 索引字段

默认 `index_mode="enriched"`，从 `ToolSpec` 自动提取：

- 工具名称和描述；
- Python 模块或 MCP Server；
- 返回值说明（存在时）；
- JSON Schema 顶层和嵌套参数名称、参数描述。

不把完整 JSON Schema、枚举全集、默认值、约束表达式或执行代码纳入 BM25 文档。

### 5.3 默认预算

| 项目 | 默认值 | 说明 |
|---|---:|---|
| BM25 Top-K | 10 | 每次 Discovery 返回最多 10 张卡片 |
| 最大 Query 长度 | 2,000 字符 | 超限拒绝 |
| 单任务搜索次数 | 20 | 超限拒绝，避免重复发现循环 |
| 单次加载数 | 10 | 防止一次选择无限膨胀 |
| 卡片参数数 | 12 | 超出数量显示省略计数 |
| 参数描述 | 140 字符 | 单参数摘要上限 |
| 工具描述 | 500 字符 | 单工具摘要上限 |
| 返回说明 | 160 字符 | 单工具摘要上限 |
| 累计 Active Schema | 100,000 字符 | 序列化完整 Schema 的本地保护上限 |

累计 Schema 上限是模块级保护，不等于模型 Token 预算。当前 Loop 在 `load_tools` 提交前使用 Context System 对完整消息与拟加载工具列表执行请求预算准入；不能只依赖字符上限。每轮 Context `mask()`、`assess()`、Hard Budget 和 API 请求也都使用当前动态工具列表。

## 6. 状态管理与刷新

所有状态只属于一个 `ToolDiscoveryManager` 实例，也就是一次任务运行：

- BM25 索引：当前 Registry 的不可变快照；
- Discovered Pool：本任务所有搜索结果的候选名称集合，跨多次搜索累积；
- Active Tool Set：已加载完整 Schema 的工具集合，Cumulative；
- Search ID：任务内递增编号，用于诊断。

新搜索不会清空之前的候选池，避免 LLM 搜索多个子问题后无法选择早先发现的候选。

如果 Registry 在任务运行期间发生变化（新增用 `register()`，删除用 `unregister()`），调用 `refresh()`：

1. 重新构建 BM25 索引；
2. 清空旧候选池，要求对变更后的目录重新 Discovery；
3. 从 Active Tool Set 移除已不在 Registry 的工具；
4. 保留仍然存在的 active 名称；
5. 后续模型 Schema 从 Registry 重新生成，确保使用当前定义。

通常比赛任务的工具注册在初始化阶段一次完成，不需要运行期间刷新。不同任务必须创建不同 Manager，禁止跨任务共享候选池或 Active Tool Set。

## 7. 模块与接口

```text
tool_system/
├── retrieval/                  # V0.1 BM25L 与检索文本投影
│   ├── bm25.py
│   ├── tokenizer.py
│   └── retriever.py
├── discovery/                   # V1.0 工具发现与按需加载
│   ├── __init__.py
│   ├── active.py                # Cumulative Active Tool Set
│   ├── contracts.py             # Discovery / Selection / Load 数据契约
│   ├── manager.py               # 检索、选择校验、加载、执行门禁
│   └── tools.py                 # discover_tools / load_tools Schema 与指令
├── llm_adapter.py               # 单工具及全量工具 Schema 转换
├── registry.py                  # 完整定义的唯一来源
└── executor.py                  # 既有工具执行器
```

### 7.1 核心 API

```python
from tool_system.discovery import (
    DEFAULT_ALWAYS_ON_TOOL_NAMES,
    ToolDiscoveryManager,
)

always_on = [name for name in DEFAULT_ALWAYS_ON_TOOL_NAMES if name in registry.list_names()]
discovery = ToolDiscoveryManager(registry, always_on_tool_names=always_on)

# 初始模型工具：发现/加载控制 + 其他 Harness 控制 + always-on Schema
model_tools = discovery.model_tools(extra_control_tools=[PLAN_TOOL])

# discover_tools 控制调用
batch = discovery.discover("pipe flow pressure loss")
model_payload = batch.to_model_payload()

# load_tools 控制调用
loaded = discovery.load([
    {"name": "calculate_pipe_hydraulics", "role": "required", "reason": "Pipe hydraulic calculation."}
])
model_tools = discovery.model_tools(extra_control_tools=[PLAN_TOOL])

# 普通工程工具执行必须经过 active gate
result = await discovery.execute_active(executor, tool_name, arguments)
```

在 Loop 中处理控制调用时，可使用 `handle_control_call(name, arguments, extra_control_tools=[PLAN_TOOL], admission_check=...)`：

- `discover_tools` 返回候选卡片文本，不改变模型工具列表；
- `load_tools` 返回加载状态，并在 `updated_tools` 中提供下一轮完整工具列表；`admission_check` 在 Active Tool Set 提交前执行；
- 错误通过 `is_error=True` 和结构化错误文本返回，不提交部分选择或预算不允许的工具。

`to_llm_tools(registry)` 保持旧行为，仍可将全部 Registry 工具转换为模型 Schema，供当前 Loop / Verifier 和兼容调用方使用。`to_llm_tools_for_names()` 用于按名称生成有序子集。

## 8. 安全与权限边界

- `discover_tools`、`load_tools` 是 Harness 控制工具，不注册进 `ToolRegistry`，不计入工程工具 Catalog，不经过 `ToolExecutor`。
- 候选卡片不等于可执行权限；未加载工具即使存在于 Registry，也必须被 Active Tool Set 执行门禁拒绝。
- LLM 不可通过 `load_tools` 加载未发现的任意 Registry 工具。
- Registry 是完整工具定义的唯一来源；模型不能提供或修改 JSON Schema。
- MCP 只索引当前 TaskBridge Session 实际注册的定义；不访问其他任务或外部服务器。
- Discovery 只决定可见性，不改变 Python / MCP 工具自身权限、输入校验、Verifier 白名单或 TaskBridge 沙箱。
- 工具描述、参数描述及 MCP 元数据属于不可信能力数据。模型请求对 MCP 描述标注来源，原始 ToolSpec 仍供 BM25 检索。角色权限与实际执行路径由 Harness 校验。

## 9. 失败语义

| 情况 | 行为 |
|---|---|
| 空 Query / 超长 Query | 返回明确输入错误，不检索 |
| BM25 无匹配 | 返回 `no_matches`，不填充零分工具 |
| 达到单任务搜索上限 | 返回明确错误，不继续检索 |
| 选择不存在的候选 | 整批拒绝，不激活任何工具 |
| 重复名称 / 非法 role / 多余字段 | 整批拒绝 |
| Registry 已删除工具 | 拒绝加载，提示 refresh 并重新搜索 |
| Active Schema 字符预算超限 | 整批拒绝，不驱逐已有 active 工具 |
| Context effective budget 超限 | Loop 先尝试 Mask 旧观察；仍超限则拒绝 Load，Active Tool Set 不变 |
| Discovery / Load 与其他工具调用混批 | Loop 整批拒绝，不执行任何调用 |
| 执行未激活工具 | Active 门禁返回错误，不调用 Executor |
| Registry 更新 | 显式 refresh，重建索引并清理失效状态 |

不使用 BM25 分数阈值判断工具是否“足够相关”；由主 LLM 在候选卡片中做语义选择。若候选集不包含必要能力，LLM 可用不同工程术语重新搜索；仍无结果时应报告能力缺口，不得编造工具。

## 10. 与现有系统的关系

| 现有模块 | V1.0 关系 |
|---|---|
| ToolRegistry | 不改变；仍保存所有完整 ToolSpec |
| Tool Loader / MCP Adapter | 不改变；必须先完成注册再建立 Discovery Manager |
| BM25 Retrieval V0.1 | 直接复用，不引入第二套算法 |
| LLM Adapter | 增加单工具和按名称子集转换；原全量接口保持兼容 |
| ToolExecutor | 核心实现不变；Execution Loop 通过 Discovery Manager 的 Active 门禁后调用 |
| Context System | 核心存储与压缩策略不变；每轮使用当前动态工具列表估算请求，加载前执行预算准入 |
| Memory System | 不改变；当前 6 个 always-on 中包含三个 memory_* 工具 |
| Agent Loop | 已接入 Discovery 控制调用、动态工具列表、预算准入和 Active 执行门禁 |
| Verifier | 继续使用独立只读白名单，不使用执行 Agent 的 Discovery 状态 |

**当前实现状态：** `tool_system/discovery/` 已具备独立 API、控制工具 Schema、选择验证、Schema 加载、Cumulative Active Tool Set、刷新和执行门禁。`serve.py` 已在 Execution Agent 运行路径中接入动态发现；Verifier 仍全程使用独立只读白名单。真实主 LLM 的工具选择准确率和 29 道任务 Token / 完成质量对比仍待端到端评测。

## 11. 测试与验收

V1.0 模块测试覆盖：

- 控制工具 Schema 与 Registry / Catalog 隔离；
- Python 与 MCP 工具统一检索；
- 空查询、无匹配、超长查询；
- 候选卡片不含完整 Schema 且字段有界；
- 只允许加载已发现工具，整批原子校验；
- Required / Supporting、重复选择和累计激活；
- 完整 Schema 按 Registry 当前定义生成；
- always-on 工具和其他 Harness 控制工具；
- Active Schema 字符预算；
- 未激活工具执行门禁；
- Registry refresh 和候选池失效；
- 旧 `to_llm_tools(registry)` 行为兼容；
- Loop 初始工具集、Python / MCP 动态加载和 Cumulative 暴露；
- Context 预算拒绝时 Active Tool Set 不变；
- Discovery 与普通工具混批整批拒绝；
- Repair 复用 Discovery 状态，Verifier 保持独立只读。

建议命令：

```bash
.venv/bin/python -m pytest -q tests/test_tool_retrieval.py tests/test_tool_discovery.py
.venv/bin/python -m pytest -q
.venv/bin/python -m tool_system.catalog --check
.venv/bin/python -W error -m compileall -q -f tool_system tests
```

离线单元与集成测试不证明真实 LLM 在 29 道比赛任务中的工具选择准确率。仍需使用真实主模型和真实任务进行 Query 生成、候选选择、Token 成本及任务完成质量端到端评测。

## 12. 版本决策

V1.0 固定以下默认值与行为：

| 项目 | 决定 |
|---|---|
| 检索 | Haystack BM25L 适配实现 |
| 索引模式 | `enriched` |
| Top-K | 10 |
| Discovery Query | 主 LLM 生成，英文工程术语 |
| 重排 | 同一个主 LLM 语义选择，不新增 Agent |
| 单次加载上限 | 10 |
| Active Tool Set | Cumulative，不自动卸载 |
| Active Schema 本地上限 | 100,000 字符 |
| 初始 always-on | 由 Loop 显式指定，默认建议 6 个基础工具 |
| 第三方 BM25 依赖 | 无 |
| Loop 改造 | 已通过独立 Loop Integration V1.0 接入 `serve.py` |
