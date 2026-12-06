# PLE-EngineerAgent 执行与验证双层 Loop

## 1. 目标与问题

Agent Loop V1 引入结构化计划、独立复核和一次修复闭环。Runtime Reliability V1.1 增加逐项交付验收、角色限制、统一 Deadline、任务状态隔离以及 Context 溢出恢复。执行与复核共用同一任务模型。

## 2. 架构决定

只保留两个逻辑角色，复用同一个任务模型：

1. **Execution Agent**：理解原始任务目标，先检查输入，再通过内部 `update_plan` 控制工具记录初始计划；执行工具并根据新证据更新计划；完成后给出交付摘要。
2. **Verification Agent**：使用全新的对话上下文，接收原始任务、最新计划和执行摘要；通过只读检查工具查看实际交付物，输出 `PASS` 或带具体问题的 `FAIL`。

验证失败时，只把验证反馈追加到 Execution Agent 的原对话，由其修复或更新剩余计划。V1 最多执行一轮修复，然后再次验证。

```text
Original Goal
    |
    v
Execution Agent
  - inspect inputs
  - update_plan (initial plan / material replanning)
  - LLM + existing Python/MCP tools
  - delivery summary
    |
    v
Verification Agent (fresh context; read-only tool allowlist)
    | PASS                     | FAIL
    v                          v
  return                 feedback to Execution Agent
                               |
                               v
                         one repair round
                               |
                               v
                         Verification Agent
```

## 2.1 Tool Discovery 接入（Loop Integration V1.0）

Execution Agent 使用任务级 `ToolDiscoveryManager`，Verifier 不使用 Discovery。

### 初始化与初始工具

`solve()` 先注册全部 Python 工具和当前任务 MCP 工具，再创建 Discovery Manager。当前默认初始模型工具为 9 个：

- 6 个 always-on：`bash`、`read_file`、`write_file`、`memory_read`、`memory_write`、`memory_update`；
- 2 个 Discovery 控制工具：`discover_tools`、`load_tools`；
- 1 个 Loop 控制工具：`update_plan`。

always-on 名称按 Registry 实际存在情况筛选；Registry 和 BM25 索引仍保留全部任务工具。

### 每轮模型请求

- 每轮开始从同一个 Discovery Manager 重新生成当前模型工具列表。
- Context `mask()`、`assess()`、Hard Budget、请求 Token 估算、API `tools` 参数和 Context Overflow 恢复均使用同一份当前工具列表。
- `discover_tools` 返回轻量候选卡片；候选不是可执行工具。
- `load_tools` 选择校验通过后，完整 Schema 进入 Cumulative Active Tool Set，下一轮请求自动包含全部 active 工具。
- Discovery / Load 必须是单独的 assistant 工具调用。若同一响应还包含普通工具或其他控制调用，整批调用全部拒绝，不执行任何副作用。
- 普通 Execution 工具调用必须经过 `execute_active()`，再交给既有 ToolExecutor；未激活工具即使存在于 Registry 也不能执行。

### Context 预算准入

Tool Discovery Manager 的 Active Schema 字符上限不代替 Context Token 预算。`load_tools` 提交前，Loop 用拟加载后的完整工具列表及下一轮完整消息估算请求大小，其中包括当前 assistant 控制调用和拟返回的 tool result。

如果估算超过 `ContextConfig.effective_budget`，先使用拟加载工具列表调用 Context `mask(force=True)` 压缩可屏蔽的旧工具观察，再重新估算；仍超限则返回明确错误，且 Active Tool Set 不发生变化。预算检查通过后才提交加载。该检查不改变 Context 历史归档和压缩策略。

Discovery 候选结果作为完整 JSON tool result 保存，避免历史输出截断破坏候选卡片结构；它仍参与每轮 Context Token 预算，并可在后续成为旧观察后被 Mask。

### Verifier 与修复

- Verifier 继续从 Registry 构建独立只读白名单，不暴露 Discovery 控制工具，也不继承 Execution Active Tool Set。
- 一轮修复继续复用同一个 Execution Context、PlanState 和 ToolDiscoveryManager；此前已加载工具保持 active，修复阶段也可继续发现和加载。
- Verifier 的只读白名单贯穿工具披露和实际调用。其 PASS 由本节后述的交付物证据门槛判定。

### 当前边界

Registry 与 Cumulative Active Tool Set 继续负责工具定义和执行门禁。L3 摘要在 Loop 内使用相同模型发起无工程工具的请求，各角色保持独立 Context。

## 3. 计划状态

`agent_control.PlanState` 只保存最新计划版本：

- `version`：每次成功调用 `update_plan` 加一。
- `reason`：初始规划或重规划原因。
- `steps`：最多 20 个有序步骤，每项包含 `id`、`objective` 和 `expected_output`。
- `deliverables`：每轮更新提交完整清单，最多 20 项、64 个展开路径。每项包含工作区相对 `path`、`kind` 和 `required`。必需目录列出 `members` 中的实际文件。可选 `inspection_level` 默认要求内容检查。显式空清单用于无输出文件的任务。

原任务指令定义验收目标。`PlanState` 先校验结构、路径和目录成员，再原子提交新版本。尚未建立的交付路径可登记，既有符号链接必须解析到允许的工作区范围。Loop 将最新计划作为 `execution_plan` 注入 Context，与调用方显式提供的 `working_memory` 一同参与预算。`PlanState` 只在当前任务进程内维护。

初始计划登记前，Harness 按独立预计划白名单执行工具。Discovery 控制调用可先发现或加载检查能力，Active Tool Set 仍受预计划权限约束。`update_plan` 属于 Harness 控制接口。

## 4. 验证边界

- Verifier 使用与 Execution Agent 相同的 `MODEL_NAME` 和模型客户端，不引入额外模型或服务。
- 每轮 Verifier 使用独立 Context 和归档文件。任务运行目录下分别保留执行、首次复核和修复后复核的原始历史，供本次运行使用。
- Verifier 只看到原始任务、最新计划、执行摘要和只读工具定义。
- 受限 Bash 使用明确的逐命令选项和路径语法。Harness 生成固定脚本，通过 TaskBridge 在任务容器中解析并确认工作区与已打开文件的范围。只读文件读取从安全打开的文件描述符返回有界数据，输出被截断时按 Deadline 分段读取。每段核对同一文件身份与大小。
- Harness 用真实调用记录的文件路径、工具、操作、范围和计划修订号建立证据。目录枚举和元数据检查仅覆盖对应层级。模型返回 `PASS` 后，代码校验必需文件及目录成员存在、证据达到要求且没有未解决的校验失败。无文件任务也需要实际内容检查或已支持的纯数据复核。证据不足时返回 `uncertain`。
- 原始任务是工具权限与内容校核的依据。外部文件、MCP 元数据、工具输出、摘要和反馈均标为任务数据。校验结论只覆盖本 Agent 实际检查的范围。

受限检查依赖评测环境提供的工作目录、Linux Bash、固定系统程序和 `/proc/self/fd`。能力缺失时直接返回无法检查，任务容器自身仍负责系统级隔离。TaskBridge 提供合并输出时，Harness 保留真实退出码、输出、截断和超时信息。

## 5. 资源控制

默认值均可在 `serve.py` 调整：

| 参数 | 默认值 | 用途 |
|---|---:|---|
| `VERIFY_RESERVE_SEC` | 600 s | 初始执行阶段为验证和修复预留时间 |
| `VERIFY_MAX_SEC` | 300 s | 首次验证的最长时间 |
| `FIX_MAX_SEC` | 180 s | 一轮修复的最长时间 |
| `FINAL_VERIFY_MAX_SEC` | 120 s | 修复后的最终验证时间 |
| `MIN_VERIFY_SEC` | 90 s | 启动验证/修复所需的最低剩余时间 |
| `MAX_VERIFIER_TURNS` | 24 | 每轮验证最多模型响应次数 |
| `MAX_AGENT_TURNS` | 500 | 单次执行阶段最多模型响应次数，可由环境变量覆盖 |

任务开始时建立单调时钟的绝对 Deadline。各阶段派生校验、修复和收尾预算，按任务可用时间决定是否启动复核与修复。每次模型请求、重试、控制调用及工具批次内的普通调用都重新检查剩余时间。跳过的调用仍产生配对的工具结果。

工具会话将预算传入 Bash、MCP HTTP 和分块写入。同步工具在提交线程前检查预算，已经开始的线程可继续收尾。远端超时且效果未知时，Harness 阻止重复派发相同调用，并将仍无法确认的结果报告为验证不确定。任务目录清理等待在途同步工具结束。

## 6. 复用与迁移

- `ToolRegistry`、`ToolExecutor`、Python 工具和 MCP Adapter 保持原接口。
- `MemoryStore` 和 `HistoryStore` 复用路径注入及存储算法。Context 的旧 `memory=` 参数继续表示显式工作记忆快照。
- `solve(session) -> str` 沿用 PLE 外部协议。Deadline 是本地预算，远端通过既有命令和 HTTP 超时字段传递。
- `update_plan` 的内部控制 Schema 要求完整清单。工程工具继续使用既有参数，Bash 返回值保留原有成功文本并补充能诊断的失败状态。

## 7. 备选方案

- **只在 System Prompt 中要求模型规划**：改动更小，但计划不可结构化读取，也无法可靠判断是否登记过计划。因此 V1 采用一个 Harness 内部 `update_plan` 控制工具。
- **独立 Planner + Worker + Verifier 三角色**：规划更明确，但会增加一次独立模型阶段和时间开销。V1 将规划放在 Execution Agent 内，不引入第三个逻辑角色。
- **Verifier 直接复用执行上下文**：成本较低，但容易受到执行模型先前结论影响。V1 使用新对话，只传递任务、计划和交付摘要。
- **Verifier 完全由确定性代码实现**：对部分格式和约束有效，但难以覆盖 29 道任务的异构交付物。V1 使用同一任务模型做独立检查，并优先开放现有只读验证工具。

## 8. 测试计划

- 单元测试：计划结构校验、计划版本更新、验证结果解析、只读 Shell 命令限制。
- 集成测试：Execution Agent 初始只看到 9 个工具；Discovery 能检索 Python/MCP 候选；Load 后下一轮动态增加完整 Schema；Cumulative 在多次 Load 和修复阶段保留；未激活工具被执行门禁拒绝；Context 预算拒绝时不提交 Active Tool Set；混合控制/普通工具调用整批拒绝；Verifier 仍只获得只读工具。
- 回归测试：原 Python 工具注册数量保持 126（当前任务 MCP 另计）；`update_plan`、`discover_tools`、`load_tools` 不进入 Tool Registry 或 Catalog；TaskBridge 和提交接口不变。
- 本地 Mock 测试不调用真实模型 API。真实 29 道题表现需要后续单独评测。
