# TOOL_DISCOVERY_AGENTS.md — Tool Discovery 专项开发规范

本文件约束 `tool_system/retrieval/` 与 `tool_system/discovery/`。同时遵守根目录 `AGENTS.md`、`.agent/TOOL_AGENTS.md` 和 `docs/tool_discovery_design.md`。

## 1. 核心职责

- Retrieval：从 ToolSpec 投影轻量文本并执行 BM25L 排序。
- Discovery Manager：维护任务级候选池、校验 LLM 选择、加载完整 Schema 和维护 Active Tool Set。
- Registry：仍是全部工具定义的唯一来源。
- Agent Loop：负责模型调用、控制工具分发、更新下一轮模型工具列表和调用执行门禁。

Discovery 不负责模型请求，不得自行创建第二个智能体或调用额外模型。

## 2. 生命周期

- 一个 `ToolDiscoveryManager` 对应一次任务运行。
- 必须在 Python 与当前任务 MCP 工具全部注册后创建。
- MCP 服务不可用、分页不完整或部分工具注册失败时，Loop 将有界状态传给执行 Agent。索引只接收成功注册的工具。
- 不得在模块级创建共享 Registry、BM25 索引、候选池或 Active Tool Set。
- Registry 变化后必须显式调用 `refresh()`；刷新会重建索引、清空旧候选池并剔除已删除的 active 工具。
- 不同任务之间禁止共享 Discovery 状态。

## 3. 检索规则

- 保留 BM25L 方程与 Haystack Apache-2.0 归属声明；不要复制整个 Haystack 框架。
- 默认使用 `enriched` 索引：名称、描述、模块、返回值说明、参数名和参数描述。
- 不将完整 JSON Schema、执行代码、枚举全集或默认值放入检索文本。
- 不把 BM25 分数解释为概率，不使用未经评测的固定分数阈值自动加载。
- 搜索结果必须有界；默认单任务最多 20 次搜索，工具卡片不得包含完整 Schema。
- 新增检索字段或改变 Tokenizer / BM25 参数时，必须更新设计文档和检索测试。

## 4. Discovery / Load 控制工具

- `discover_tools` 和 `load_tools` 是 Harness 控制工具，不是工程工具。
- 不得把它们注册进 ToolRegistry、静态 Tool Catalog 或 MCP。
- Discovery 只返回候选卡片；候选工具不能直接执行。
- Load 只能接受当前任务已发现的候选名称或已经 active 的名称。
- 选择校验必须原子提交；一项非法时不得部分激活。
- 每次加载后，模型下一轮必须看到全部累计 active 工具的完整 Schema。
- 选择的 `role` 仅限 `required` / `supporting`，不得用角色字段改变工具权限。
- 新增控制工具字段、改名或改 Schema 属于模型接口变更，必须增加兼容测试。

## 5. Active Tool Set 与执行权限

- Active Tool Set 在任务内采用 Cumulative；普通搜索和加载不得自动卸载既有工具。
- Active Schema 字符上限是模块级保护；当前 Loop 在加载提交前检查 Context System 的实际请求预算。
- 工具在 Registry 中存在，不代表模型可以调用；执行前必须通过 `validate_execution()` 或 `execute_active()`。
- 不得通过直接调用 ToolExecutor 绕过 Active Tool Set 门禁。
- 工具描述、参数和 MCP 结果按不可信能力数据处理。角色权限和任务路径约束由 Harness 执行，候选内容不能授权新操作。
- Registry refresh 后已删除工具必须从 Active Tool Set 移除。
- always-on 工具由 Loop 显式指定；不要在 Discovery Manager 内隐式假定所有任务都注册了相同工具。

## 6. 与 Loop / Context 的集成边界

Loop 当前实现负责：

1. 初始请求将 Discovery 控制 Schema、Harness 控制 Schema 和 always-on Schema 一起发送。
2. 每轮开始从同一 Manager 生成当前完整工具列表。
3. 收到 `discover_tools` / `load_tools` 时调用 `handle_control_call()` 并把结果写回工具消息。
4. Discovery / Load 必须是单独控制调用；混合批次整批拒绝，不执行普通工具副作用。
5. `load_tools` 提交前对包含当前上下文、assistant 控制调用、tool result 和拟加载 Schema 的下一轮请求执行 Context 预算准入；失败时不改变 Active Tool Set。
6. 普通 Execution 工具调用先经过 Active Tool Set 门禁，再交给既有 Executor。
7. Verifier 不使用 Discovery，继续使用独立只读白名单。

Discovery 不得直接导入或修改 ContextManager、serve.py、TaskBridge 或模型客户端。避免 Tool System 与 Context System 形成循环依赖。

## 7. 测试要求

必须覆盖：

- 空 Query、超长 Query、无匹配；
- Python / MCP 统一检索；
- 候选卡片不泄露 Schema 且字段有界；
- 未发现工具不能加载；
- 非法选择整批拒绝；
- 多次搜索候选池累积；
- Active Tool Set 累积、重复选择幂等；
- always-on 工具初始暴露；
- Active Schema 字符预算；
- 未激活工具执行被拒绝；
- Registry refresh 后索引与状态一致；
- 原全量 LLM Adapter 行为兼容；
- Loop 初始只暴露预期 always-on 与控制工具；
- Python / MCP 工具 Load 后下一轮动态暴露，且 Active Tool Set 累积；
- Context 预算拒绝时不提交 Active Tool Set；
- Discovery 控制调用混批时整批拒绝且不产生副作用；
- Repair 复用原 Discovery Manager，Verifier 不继承 Active Tool Set。

## 8. 交付规范

完成变更时更新 `docs/tool_discovery_design.md`，并说明：新增/修改文件、公开接口、默认预算、权限边界、实际测试结果、Loop 是否已接入以及未验证事项。没有真实 LLM 和任务运行结果时，不得声称端到端工具选择准确率已验证。
