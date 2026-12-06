# Tool Discovery V1.0 + Agent Loop Integration V1.0 实施报告

## 1. 交付范围

在已通过测试的 Tool Retrieval V0.1 / Tool Discovery V1.0 基础上，完成 `serve.py` Agent Loop 接入。保留现有 Execution / Verification 双层 Loop，不增加模型、智能体或第三方依赖。

已实现：

- 任务级 BM25L 索引同时覆盖全部 Python 工具和当前任务 MCP 工具；
- Execution Agent 初始暴露 6 个 always-on、2 个 Discovery 控制和 1 个 `update_plan` 控制工具（当前默认合计 9 个）；
- `discover_tools` 返回轻量候选卡片；候选卡片作为完整 JSON tool result 归档，避免截断破坏结构；
- `load_tools` 只允许从当前任务已发现候选中选择，校验失败整批拒绝；
- Load 成功后下一轮动态暴露全部 Cumulative Active Tool Set 完整 Schema；
- 普通 Execution 工具调用必须经过 Active Tool Set 执行门禁；
- Discovery / Load 必须单独调用；与普通或其他控制调用混批时整批拒绝，不执行任何副作用；
- Load 提交前，Loop 将拟加载 Schema、当前上下文、assistant 控制调用和 tool result 一起进行 Context Token 预算准入；必要时先 Mask 旧观察，仍超预算则拒绝，且 Active Tool Set 不改变；
- 每轮 Context `mask()`、`assess()`、Hard Budget、Token 估算、API 工具列表和 Overflow 恢复均使用同一份动态工具列表；
- 一轮修复复用原 Execution Context、PlanState 和 ToolDiscoveryManager，已加载工具继续保留；
- Verifier 不使用 Discovery，继续使用独立只读白名单；
- `ToolDiscoveryManager.load()` 增加可选准入回调，默认不改变原有独立 API 调用行为。

## 2. 主要修改文件

```text
serve.py
  - 任务初始化 Discovery Manager
  - 每轮动态生成模型工具列表
  - Discovery / Load 控制调用分发
  - 混合调用批次整批拒绝
  - Active Tool Set 执行门禁
  - Context 加载前预算准入
  - Repair 复用同一个 Discovery Manager

tool_system/discovery/contracts.py
  - 新增 ToolLoadAdmissionRejected

tool_system/discovery/manager.py
  - load() 支持提交前 admission_check
  - 预算检查通过后才提交 Active Tool Set
  - 构造拟加载状态下的完整模型工具列表

tool_system/discovery/__init__.py
  - 导出 ToolLoadAdmissionRejected

tests/test_tool_discovery.py
  - 测试准入拒绝原子性和成功提交

tests/tool_system/test_agent_integration.py
  - 测试初始 9 工具、Python/MCP Discovery、动态 Schema、Cumulative、执行门禁
  - 测试 Context 预算拒绝
  - 测试 Discovery 与普通工具混批时不执行副作用
  - 测试 Repair 复用 Active Tool Set

docs/
  - 更新 Tool Discovery、Tool System、Agent Loop、Context 和 Retrieval 设计说明
```

## 3. 固定运行行为

| 项目 | 当前行为 |
|---|---|
| 初始工具 | 6 always-on + 2 Discovery controls + 1 update_plan |
| Discovery Top-K | 10 |
| 检索 | Haystack BM25L 方程适配实现 |
| 选择 | 同一个主 LLM 在正常 Loop 轮次中选择 |
| 加载 | Registry 完整 Schema 按需加载 |
| Active Tool Set | Cumulative，任务内保留 |
| 执行权限 | 普通 Execution 工具先经过 Active 门禁 |
| Load 预算 | Context `effective_budget` 准入；失败不提交 |
| Discovery 混批 | 整批拒绝，不执行任何调用 |
| Verifier | 独立只读白名单，不继承 Active Tool Set |
| Repair | 复用同一个 Discovery Manager |
| 依赖 | 不新增第三方 Python 依赖 |

## 4. 验证结果

在交付基线完整项目上运行：

```text
291 passed, 2 skipped, 177 subtests passed
```

其中新增 / 扩展集成覆盖：

- 初始模型请求只包含 9 个默认工具；
- Python 工具 `calculate_statistics` 与 MCP 工具 `mcp_apps_echo` 可分别发现、加载；
- Load 后下一轮工具 Schema 数量动态增加，且先前 Active 工具继续保留；
- Registry 中已注册但未加载的工具被 Active 门禁拒绝；
- Context 预算拒绝大 Schema 加载时，Active Tool Set 保持为空；
- Discovery 控制调用与 `write_file` 混批时，整批拒绝且文件未写入；
- 验证失败进入 Repair 后，之前加载的工具仍出现在 Execution 请求中；
- Verifier 不接收 Discovery 控制工具、MCP 工具或写工具。

此前 Tool Discovery V1.0 的 126 Python 工具索引和 BM25 29 任务离线评测仍保留。此次测试不调用真实主模型 API。

## 5. 依赖与兼容性

- 未修改 `requirements.txt`。
- 不引入 BM25S、rank_bm25 或整个 Haystack。
- `to_llm_tools(registry)` 仍保留全量 Schema 转换能力，Verifier 继续使用只读白名单过滤。
- `ToolExecutor` 核心实现、ToolRegistry 数据模型、Python / MCP 工具业务 Schema、TaskBridge 协议、Memory 存储格式和 `submission.yaml` 外部入口不变。
- Discovery / Load 控制工具不注册进 Registry 或静态 Tool Catalog。

## 6. 未验证事项与边界

- 未使用真实主 LLM 对 29 道任务执行 Query 生成、候选选择和工具加载端到端评测。
- 未测量真实任务的 Token 节省比例、总调用轮次和任务完成质量。
- 未在真实 PLE 任务容器 / MCP 网关上完成比赛运行验证。
- Context L3 摘要自动调度仍未接入；本次只接入动态工具列表预算和 Load 准入。
- 6 个 always-on 工具是当前默认配置，若 Registry 未来调整，应继续按注册情况筛选并更新测试。

因此，本报告证明 Loop 与 Discovery 的离线集成和 Mock 交互通过，不代表真实 LLM 工具选择准确率或 PLE 任务得分已验证。
