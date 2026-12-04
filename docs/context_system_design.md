# Context System V1.0 技术设计

**定位：** PLE 单智能体长程任务的上下文管理基础模块。

**状态：** V1.0 基础能力实现；摘要模型调用、Memory 注入时机及正式 Agent Loop 尚未实现。参数和竞赛收益尚未经过真实任务验证。

## 1. 第一性原理与目标

LLM 的每次 API 推理依赖当前可见信息，而上下文容量、注意力和计算资源有限。Context System 的目标是在这些约束下提供足够、准确、相关且低冗余的信息，以任务正确性和实际交付为优先，不以压缩比例为最终目标。PLE Score、API 成本与执行稳定性需要通过对照实验验证。

设计原则：重要信息保护优先于压缩；确定性压缩优先于额外模型调用；压缩不覆盖原始历史；保留模型消息协议；系统复杂度必须由实际收益证明。

## 2. 系统边界

Tool System 提供工具能力；Memory System 提供主智能体自主维护的 Markdown 工作记忆；Context System 管理当前模型输入；未来 Agent Loop 负责统一调度。三个系统通过明确接口装配，不形成循环依赖。

```text
Raw History (JSONL)     Memory System (Markdown, caller supplies snapshot)
          |                         |
          +------------+------------+
                       v
                Context Manager
     Protection + Budget + Truncation/Masking/Summary
                       |
                       v
                 Active Context
                       |
                       v
            Agent Loop / Model Adapter (future)
```

本模块不调用模型 API，不执行工程工具，不自行决定 Memory Checkpoint，不自动写 MEMORY.md，不新增 LLM 工具，不实现主动历史检索、动态保护标记、复杂评分、Embedding 或向量数据库。沿用现有 Tool System 和 Memory V1.0，工具数保持 126。

## 3. 目录和存储

```text
context_system/
├── __init__.py        # 公开接口
├── history.py         # 原始历史归档
├── budget.py          # 配置、Token 估算和预算状态
├── compression.py     # 截断、交互组协议、摘要规则
└── manager.py         # 信息保护、压缩状态、摘要提交、上下文组装
runtime/
├── memory/MEMORY.md   # 已有，Memory System 管理
└── context/history.jsonl
```

Raw History 保存 Harness 实际收到的原始消息和 ToolResult.to_text() 输出（在 Context System 截断前）。供应商 SDK 或工具上游已丢弃的数据无法恢复。初始化时重置，按接收顺序追加 JSONL，每行包含内部递增 `id` 和原始 `message`；归档保留模型扩展字段、未规范化的工具参数和最终回复。API 参数规范化、时间提示和缓存标记只影响输入视图。API 请求失败、usage、工具 Schema 和实际发送的完整请求不是归档事件的一部分。归档不意味着保存模型未返回的内部推理。

Active Context 和滚动 History Summary 存于 Python 内存；压缩只修改该视图。归档不作为 LLM 的常规输入，不提供历史检索工具。内部按 ID 读取仅用于摘要构造、调试和测试，不构建主动检索策略。截断/屏蔽标记中的 ID 是调试引用，不表示模型拥有按 ID 恢复工具。

路径在 Agent Container 项目 `runtime/` 内，已由 `.gitignore` 排除；不可进入比赛提交或跨任务复用。历史文件权限 0600，默认容量 256 MiB（初始资源保护参数，非实测最佳值）；写入失败或超限显式报错，不静默删除或无归档压缩。文件由调用方在每次任务开始时初始化；仅支持单任务顺序写入，不承诺进程崩溃恢复、同路径并发或容器销毁后持久化。归档可能包含敏感工程数据，禁止输出完整记录到普通日志或主动记录凭据。

## 4. 信息保护与组装

| 优先级 | 信息 | 策略 |
|---|---|---|
| P0 | System Prompt、原始 Task Instruction | 固定保留，不裁剪 |
| P1 | 调用方显式提供的最新 Memory Snapshot | 完整保留，不被压缩修改 |
| P2 | 近期交互 | 优先完整保留；单次超长输出仍受 L1 限制 |
| P3 | 较早交互、History Summary | 主要压缩对象 |

以上是按信息来源执行的固定保留策略，不建立动态标记或语义重要性分类器。首次进入上下文时 `memory_read` 的返回值完整保留（Memory V1.0 的 16 KiB 上限仍适用）；较早的 memory_read 工具结果属于普通历史，可被屏蔽。独立 Memory Snapshot 则不参与压缩。Context System 不自动判断某个工程事实的重要性，不保证尚未写入 Memory 的事实一定进入后续摘要。

`build(memory=...)` 构造系统指令、原始任务指令、摘要及最新记忆数据、剩余交互，返回独立副本；摘要及记忆作为明确标注的任务数据（不是系统指令）注入。原始任务指令始终完整且优先。工具定义由调用方通过 API 的 `tools` 参数传入，不写成普通消息，但纳入 Token 预算。当前接口兼容 OpenAI chat messages；保留所有未移除的 assistant 消息和供应商扩展字段。已完成的 assistant tool_calls 及其全部 tool results 为一个不可拆分的交互组；拒绝孤立结果、重复/不匹配 ID 或未完成组进入模型请求。`marked()` 缓存标记仍由原入口处理。

## 5. 预算管理

| 配置 | 默认 | 含义 |
|---|---:|---|
| context_budget | 64,000 | 全部输入的软预算（含工具定义） |
| recent_budget | 16,000 | 近期完整交互优先保留预算 |
| tool_output_limit | 8,000 | 单次工具输出估算 Token 上限 |
| summary_budget | 4,096 | 摘要输出估算 Token 上限 |
| compact_threshold | 0.85 | 压缩触发比例 |
| compact_target | 0.60 | 压缩目标比例 |
| hard_input_budget | None | 已扣除输出/推理预留和安全余量的模型输入硬预算 |

所有数值均为初始实验配置。64K 不是 Gemini 或其他模型的真实窗口。模型硬限制由调用方配置；当前入口读取可选 `CONTEXT_HARD_INPUT_BUDGET`，不得直接填模型总窗口而不考虑输出预算。有效预算为软预算与已配置硬预算的较小者。64K 有效预算下，触发为 54,400，目标为 38,400 Token。

本地近似计数将完整消息与实际工具定义序列化，ASCII 约 3 字符/Token，其他字符约 2 UTF-8 字节/Token，并加入固定及逐消息/工具协议开销。通过实际 `usage.prompt_tokens` 对当次发送请求的原始估算比值进行保守校准，含缓存输入；不使用 completion_tokens 校准输入。估算不是精确 tokenizer，不能保证供应商一定接受请求。已知估算超硬限的请求不得提交，未知真实窗口时保留供应商 400 溢出的处理。

软目标不强迫删除固定信息或近期完整组。若不可压缩部分过大，返回明确状态；达到目标前保持压缩需求，即使占用已经低于触发阈值。不无限重复压缩。状态：NORMAL / MASK_REQUIRED / SUMMARY_REQUIRED / TARGET_UNREACHABLE / OVERFLOW。

## 6. 三级压缩

### L1 — Truncation

每次工具结果进入历史时先完整归档，再依据单次结果预算保留首尾并添加中间截断标记。Python 确定性操作，零模型调用。对内存读取有上述例外，绝不截断磁盘上的 MEMORY.md。不能根据截断推断未显示内容。

### L2 — Observation Masking

达到预算触发条件后，优先将较早的长工具结果替换为简短归档标记；保留工具调用、调用 ID、结果消息角色和配对。近期完整组优先保留，至少保留最新一组（其体积可能超过近期软预算）。已屏蔽结果不再重复屏蔽。目标为有效预算的 60%，如果没有可进一步屏蔽的内容但目标未达成，则评估是否需要摘要。旧观察的状态或细节可能被屏蔽，原始结果仍保留在归档。API 明确上下文溢出时可 `force=True` 进行进一步安全屏蔽；没有可用空间就返回失败，不反复执行原工具。零模型调用。

### L3 — History Summarization

L2 不足以满足目标时，由未来 Agent Loop 调用 `prepare_summary()`，获取一次有界摘要请求（无工程工具）。待摘要历史为近期保护范围之前的完整交互组前缀，从原始归档获取而不是只总结屏蔽占位符；摘要输入自身也受预算限制。可分批处理；若首组超限，尝试有明确标记的工具结果首尾裁剪，仍不能容纳则返回 None，不静默删除。

摘要是滚动更新：上一份摘要 + 新选取的旧历史 -> 新摘要。固定提示包含 Progress、Constraints、Key Findings、Decisions、Artifacts、Open Issues、Next Steps；保留精确工程数值、单位、来源、假设、时间有效性、当前结论及验证范围。模型输出仍可能遗漏或出错，不能宣称语义无损。

`apply_summary(plan, summary)` 验证计划版本、覆盖前缀、完整交互组、近期保护、摘要非空、输出预算及实际输入视图缩减后，才提交新摘要并移除对应有效历史。无效、过期、超预算、未减少上下文或失败的摘要不得覆盖旧状态；归档始终不变。覆盖校验保证结构完整性，不证明摘要的工程正确性。摘要模型调用由未来 Loop 调度，本阶段不额外发起请求；当前 `serve.py` 仅报告需要摘要的状态。

## 7. 模块接口

| 接口 | 职责 |
|---|---|
| `HistoryStore(path, max_bytes)` | 有界本地归档，初始化、追加、内部按 ID 读取 |
| `ContextConfig(...)` | 预算及阈值，校验初始参数 |
| `ContextManager(history, config)` | 独立任务上下文状态 |
| `initialize(system, task)` | 重置任务并固定保护原始指令 |
| `record(message, active_message=..., preserve_result=..., include=...)` | 先归档，再生成/截断独立视图；可记录仅归档的最终消息 |
| `assess(tools, memory=None)` | 返回估算占用、状态、触发及目标 |
| `mask(tools, memory=None, force=False)` | 屏蔽旧工具观察并返回修改数量 |
| `observe_usage(raw_estimate, prompt_tokens)` | 校准实际请求的预算估算 |
| `prepare_summary(input_budget=None)` | 构建有界摘要请求与覆盖计划 |
| `apply_summary(plan, summary)` | 原子式提交有效历史压缩（先验证后替换内存状态） |
| `build(memory=None)` | 组装有效上下文、协议检查、返回独立消息副本 |
| `read_history(record_id)` | 内部读原始历史，不注册 LLM 工具 |

## 8. 现有 serve.py 的最小接入

使用现有 `solve()`、模型客户端、ToolExecutor、MCP 和任务收尾流程。不创建正式 Loop package，不改变工具执行顺序、模型输出预算、API 重试/退避和模型兼容逻辑。初始化 Context Manager，替换旧 `clip()` / `shorten()`，记录原始助手消息及工具结果；参数 JSON 规范化仍用于发送视图。每次请求前执行确定性 Masking、预算评估、协议组装和缓存标记；记录实际 usage。400 上下文溢出仅尝试安全屏蔽可用旧结果。

当前临时入口不自动加载 MEMORY.md、不调度强制 Checkpoint、不发起摘要模型调用。`build(memory=latest_snapshot)` 与摘要计划/提交接口供未来 Loop 使用。因而本版本的在线行为只有 L1/L2，L3 和独立 Memory Snapshot 保护可独立测试但尚未在真实任务执行链自动启用。软预算达不到而仍在硬限制内时，现有入口可继续执行并报告状态；硬限制估算超限或供应商拒绝且无可屏蔽信息时显式失败。正式 Loop 阶段应结合任务剩余时间、模型配置和交付优先级处理这些状态，不在 Context System 中设计调度策略。

## 9. 测试与验收

单元测试使用合成消息：归档/重置/容量、UTF-8、截断、屏蔽、固定指令和 Memory 快照保护、近期保护、多工具协议及 Thought Signature、预算含 Schema、校准、硬限制、摘要原始证据/滚动更新及失效计划/超限/无收益拒绝。模拟 `serve.solve` 检查实际工具结果与归档独立、原始非法工具参数与发送规范化、最终消息归档、完整 Memory 读取和既有接口。运行全量回归、工具 Catalog 与编译检查，全部无需真实模型 API。

后续实验以当前 Tool + Memory 为基线，在相同模型、工具集、任务、时间预算下比较归档/截断、Masking、L3 摘要的增量效果。统计官方得分、累计输入输出 Token（含摘要）、峰值上下文、API 成本、重复工具调用和完成时间。只用允许的任务资料，严禁跨评测任务共享数据；不把本地测试等同于官方评分。

## 10. 不在 V1.0 范围

历史主动检索工具、引用索引、语义检索、动态保护接口、重要性评分、动态工具选择、额外模型服务、多智能体、正式 Agent Loop/Checkpoint/摘要调度、运行时跨任务恢复。以上仅在真实任务收益证明后另行设计。
