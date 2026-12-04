# PLE-EngineerAgent：执行与验证双层 Loop（V1）

## 1. 目标与问题

当前 `serve.py` 已有完整的模型调用、Python/MCP 工具调度、Context 和 Memory 接入，但任务完成主要由模型不再返回工具调用来判断。缺少显式计划记录，也缺少与执行对话隔离的交付物复核。

V1 的目标是在不重写现有 Tool、Context、Memory 和 TaskBridge 的前提下，加入最小的目标导向计划控制，以及独立的最终验证和一次修复闭环。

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

## 3. 计划状态

`agent_control.PlanState` 只保存最新计划版本：

- `version`：每次成功调用 `update_plan` 加一。
- `reason`：初始规划或重规划原因。
- `steps`：最多 20 个有序步骤，每项包含 `id`、`objective` 和 `expected_output`。

原始任务指令始终是固定目标。计划是当前求解路线，可以调整；它不取代任务要求，也不自动证明步骤已经完成。Harness 在每次 Execution Agent 模型请求中通过现有 Context 的连续性快照接口注入最新计划，避免计划只存在于可被压缩的旧对话中。`PlanState` 仅在当前 `solve()` 进程内存中维护，不支持进程重启后恢复。

在初始计划建立前，只允许使用只读检查工具；任何任务变更工具调用都会被拒绝并要求先登记计划。`update_plan` 是 Harness 内部控制工具，不注册进 Python Tool Registry，不会增加 MCP 或工具 Catalog 数量。

## 4. 验证边界

- Verifier 使用与 Execution Agent 相同的 `MODEL_NAME` 和模型客户端，不引入额外模型或服务。
- Verifier 使用独立 `ContextManager` 和 `verification_history.jsonl`，不读取执行 Agent 的中间推理和完整工具历史。
- Verifier 只看到原始任务、最新计划、执行摘要和只读工具定义。
- 只读工具按明确名称白名单提供；`bash` 额外经过简单命令白名单检查，拒绝 shell 组合、重定向、命令替换和常见写操作参数。
- Verifier 不调用 `write_file`、Memory 写工具或 MCP 工具。
- Verifier 必须至少成功检查一个交付物，才接受 `PASS`。无法检查或输出格式不明确时按 `uncertain` 处理，不视为通过。
- 验证结论是 Agent 侧复核，不等同于 PLE 官方 Evaluator、隐藏测试、工程审批或专业签章。

只读 Shell 规则是保守的命令白名单，不是通用操作系统沙箱。它降低了误修改风险，但不能替代任务容器自身的隔离。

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

任务剩余时间较短时，自动减少预留时间或跳过验证；不会为了启动验证而无限延长任务。模型 API 重试受任务截止时间和当前阶段截止时间共同限制。

## 6. 复用与迁移

- `ToolRegistry`、`ToolExecutor`、Python 工具和 MCP Adapter 保持原接口。
- `ContextManager`、`HistoryStore` 和 `MemoryStore` 保持原接口；执行历史和验证历史分开归档。
- `taskbridge.Session`、`solve(session) -> str` 和 `submission.yaml` 的外部运行协议不变。
- 不新增 Python 依赖，不增加模型，不修改工具 Schema 或 Catalog。

## 7. 备选方案

- **只在 System Prompt 中要求模型规划**：改动更小，但计划不可结构化读取，也无法可靠判断是否登记过计划。因此 V1 采用一个 Harness 内部 `update_plan` 控制工具。
- **独立 Planner + Worker + Verifier 三角色**：规划更明确，但会增加一次独立模型阶段和时间开销。V1 将规划放在 Execution Agent 内，不引入第三个逻辑角色。
- **Verifier 直接复用执行上下文**：成本较低，但容易受到执行模型先前结论影响。V1 使用新对话，只传递任务、计划和交付摘要。
- **Verifier 完全由确定性代码实现**：对部分格式和约束有效，但难以覆盖 29 道任务的异构交付物。V1 使用同一任务模型做独立检查，并优先开放现有只读验证工具。

## 8. 测试计划

- 单元测试：计划结构校验、计划版本更新、验证结果解析、只读 Shell 命令限制。
- 集成测试：Execution Agent 登记计划并调用现有 Python/MCP 工具；Verifier 只获得只读工具；验证失败反馈给执行层，修复后重新验证通过。
- 回归测试：原工具注册数量保持 126；内部 `update_plan` 不进入 Tool Registry 或 Catalog；TaskBridge 和提交接口不变。
- 本地 Mock 测试不调用真实模型 API。真实 29 道题表现需要后续单独评测。
