# Context System V1.0 技术设计

**定位：** PLE 单智能体长程任务的上下文管理基础模块。

**状态**　Runtime Reliability V1.1 已接入 L1/L2/L3 调度、供应商上下文溢出恢复与动态 Schema 预算准入。强制 Checkpoint 和自动 Memory 注入保留为后续功能。参数和竞赛收益需要真实任务验证。

## 1. 第一性原理与目标

LLM 的每次 API 推理依赖当前可见信息，而上下文容量、注意力和计算资源有限。Context System 的目标是在这些约束下提供足够、准确、相关且低冗余的信息，以任务正确性和实际交付为优先，不以压缩比例为最终目标。PLE Score、API 成本与执行稳定性需要通过对照实验验证。

设计原则：重要信息保护优先于压缩；确定性压缩优先于额外模型调用；压缩不覆盖原始历史；保留模型消息协议；系统复杂度必须由实际收益证明。

## 2. 系统边界

Tool System 提供工具能力；Memory System 提供主智能体自主维护的 Markdown 工作记忆；Context System 管理当前模型输入；Agent Loop 负责统一调度。三个系统通过明确接口装配，不形成循环依赖。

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
 Agent Loop / Model Adapter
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
runtime/tasks/<run>/
├── memory/MEMORY.md
└── context/
    ├── history.jsonl
    ├── verification_history.jsonl
    └── final_verification_history.jsonl
```

Raw History 保存 Harness 实际收到的原始消息和 ToolResult.to_text() 输出（在 Context System 截断前）。供应商 SDK 或工具上游已丢弃的数据无法恢复。初始化时重置，按接收顺序追加 JSONL，每行包含内部递增 `id` 和原始 `message`；归档保留模型扩展字段、未规范化的工具参数和最终回复。API 参数规范化、时间提示和缓存标记只影响输入视图。API 请求失败、usage、工具 Schema 和实际发送的完整请求不是归档事件的一部分。归档不意味着保存模型未返回的内部推理。

Active Context 和滚动 History Summary 存于 Python 内存；压缩只修改该视图。归档不作为 LLM 的常规输入，不提供历史检索工具。内部按 ID 读取仅用于摘要构造、调试和测试，不构建主动检索策略。截断/屏蔽标记中的 ID 是调试引用，不表示模型拥有按 ID 恢复工具。

路径属于 Agent Container 中本次运行的私有目录，已被 `.gitignore` 排除。每个历史文件权限为 0600，默认容量 256 MiB，写入失败或超限会显式报错。执行与两次复核各使用独立文件。正常结束、异常或取消时清理本次运行目录。归档可能包含敏感工程数据，普通日志只记录有界状态。

## 4. 信息保护与组装

| 优先级 | 信息 | 策略 |
|---|---|---|
| P0 | System Prompt、原始 Task Instruction | 固定保留，不裁剪 |
| P1 | 最新 Execution Plan 与调用方显式提供的 Memory Snapshot | 各自完整保留，参与预算 |
| P2 | 近期交互 | 优先完整保留；单次超长输出仍受 L1 限制 |
| P3 | 较早交互、History Summary | 主要压缩对象 |

以上是按信息来源执行的固定保留策略，不建立动态标记或语义重要性分类器。首次进入上下文时 `memory_read` 的返回值完整保留（Memory V1.0 的 16 KiB 上限仍适用）；较早的 memory_read 工具结果属于普通历史，可被屏蔽。独立 Memory Snapshot 则不参与压缩。Context System 不自动判断某个工程事实的重要性，不保证尚未写入 Memory 的事实一定进入后续摘要。

`build(memory=..., execution_plan=...)` 返回独立输入视图。连续性数据使用 `execution_plan`、`working_memory` 和 `history_summary` 字段，原始任务与系统规则仍具权威性。实际工具定义进入 Token 预算。保留未压缩的 assistant 消息、供应商扩展字段、`tool_call_id` 配对和 `marked()` 缓存标记。收尾阶段收到的所有原始助手字段都会写入归档，发送视图去除未执行的工具调用。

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

L2 无法满足目标时，Loop 调用 `prepare_summary()` 生成有界请求。待摘要历史为近期保护范围之前的完整交互组前缀，取自原始归档。摘要模型复用当前任务模型并禁用工具。请求和输出受摘要预算及当前阶段 Deadline 约束。

摘要是滚动更新：上一份摘要 + 新选取的旧历史 -> 新摘要。固定提示包含 Progress、Constraints、Key Findings、Decisions、Artifacts、Open Issues、Next Steps；保留精确工程数值、单位、来源、假设、时间有效性、当前结论及验证范围。模型输出仍可能遗漏或出错，不能宣称语义无损。

`apply_summary(plan, summary)` 核对 revision、覆盖前缀、完整交互组、近期保护和摘要输出预算，并用当轮工具和连续性快照检查输入是否缩小。通过后才提交摘要。失败时旧摘要、输入历史和原始归档保持可用。Loop 对同一历史 revision 限制摘要尝试次数，记录耗时及实际模型 usage。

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
| `apply_summary(plan, summary, tools=..., execution_plan=...)` | 按当前请求验证实际缩减并提交压缩 |
| `build(memory=None, execution_plan=None)` | 组装有效上下文、协议检查、返回独立消息副本 |
| `read_history(record_id)` | 内部读原始历史，不注册 LLM 工具 |

## 8. serve.py 的 Context 调度与失败恢复

正常路径先截断单次观察，再屏蔽旧观察，必要时启动摘要并重新评估。工具加载前估算拟加载 Schema 和连续性数据构成的完整下一轮请求。若估算仍超过已知硬上限，结束恢复并报告失败。达不到软目标但仍能构造可接受请求时，允许保留现有交互继续。

明确的供应商 Overflow 先强制 L2，有可用缩减时重试一次，再尝试一次 L3 恢复。普通 400 使用已有错误分类，过期或失败的摘要不提交。恢复只重试模型请求，工程工具调用的原始结果继续使用。工作记忆仍由现有记忆工具自主维护。

## 9. 测试与验收

单元测试使用合成消息：归档/重置/容量、UTF-8、截断、屏蔽、固定指令和 Memory 快照保护、近期保护、多工具协议及 Thought Signature、预算含 Schema、校准、硬限制、摘要原始证据/滚动更新及失效计划/超限/无收益拒绝。模拟 `serve.solve` 检查实际工具结果与归档独立、原始非法工具参数与发送规范化、最终消息归档、完整 Memory 读取和既有接口。运行全量回归、工具 Catalog 与编译检查，全部无需真实模型 API。

后续实验以当前 Tool + Memory 为基线，在相同模型、工具集、任务、时间预算下比较归档/截断、Masking、L3 摘要的增量效果。统计官方得分、累计输入输出 Token（含摘要）、峰值上下文、API 成本、重复工具调用和完成时间。只用允许的任务资料，严禁跨评测任务共享数据；不把本地测试等同于官方评分。

## 10. 不在 V1.0 范围

历史主动检索工具、引用索引、语义检索、动态保护接口、重要性评分、动态工具选择、额外模型服务、多智能体、正式 Agent Loop/Checkpoint/摘要调度、运行时跨任务恢复。以上仅在真实任务收益证明后另行设计。
