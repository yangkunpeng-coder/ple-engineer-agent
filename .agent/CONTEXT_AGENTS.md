# CONTEXT_AGENTS.md — Context System 专项开发规范

> 修改 `context_system/`、Context 接口或 `serve.py` 中的上下文装配前，必须阅读根目录 `AGENTS.md` 与 `docs/context_system_design.md`。涉及 Memory 和工具接口时同时遵守 `.agent/MEMORY_AGENTS.md`、`.agent/TOOL_AGENTS.md`。本文件是研发规范，不是比赛任务提示词。

## 1. 职责边界

- Context System 管理当前模型可见信息；任务正确性优先于 Token 节省。独立提供归档、预算、固定保护、三级压缩及上下文组装能力。
- Memory System 管理 Markdown 工作记忆，Tool System 管理工具。Context 不改写 MEMORY.md、不执行工具、不引入新 LLM 工具或隐式依赖。
- 正式 Agent Loop 尚未设计；摘要调用、强制 Memory Checkpoint、Memory 加载时机、模型重试和任务结束策略归未来 Loop。禁止在本模块直接调用 LLM 或引入额外模型/智能体、数据库及检索服务。
- `serve.py` 仅接入现有必要接口；不得提前重构 Loop、TaskBridge、工具注册或模型适配策略。

## 2. 原始历史与信息保护

- `runtime/context/history.jsonl` 每次任务初始化重置，只追加收到的原始消息；先归档再截断，禁止压缩覆盖原始记录。Active Context 和摘要在内存中。`runtime/` 不进入 Git 或比赛构建环境，不跨任务共享。
- 原始记录范围以 SDK/工具实际返回为准；不得宣称可恢复未返回的数据。容量默认 256 MiB，权限 0600，归档失败/超限显式报错。不得在日志中打印完整记录或主动采集凭据。
- 固定完整保留 System Prompt、Task Instruction；完整保留调用方提供的最新 Memory Snapshot。近期完整交互优先保留，单次超长结果仍可截断；首次 memory_read 结果不得被 L1 截断。历史 memory_read 结果可按普通旧观察处理。
- 不做动态保护标记、复杂重要性算法、主动检索工具或引用索引。内部按 ID 读取仅供摘要、调试和测试。
- 摘要与 Memory 数据不得覆盖原始任务指令。重要工程事实保留数值、单位、来源、适用条件、未知信息和验证范围；摘要不能保证语义无损。

## 3. 预算与压缩

- 默认 64K 输入软预算、16K 近期预算、8K 单结果估算上限、4096 摘要预算，85% 触发、60% 目标。均为实验参数，不代表实际模型窗口；工具 Schema、指令、记忆、历史和协议开销计入输入。
- 硬预算为扣除输出/推理与安全余量后的输入限制，未知时不臆造；估算通过真实 prompt usage 校准。不得将估算称为精确 Token 数；已知超硬限不发送。
- 依次采用 Truncation、Masking、Summarization。前两者零模型调用；不为了达到软目标而强行删除受保护信息，不无限压缩。
- L1 先归档再截断；L2 保留工具调用/配对，只屏蔽旧工具结果；L3 基于原始归档的完整旧交互组及上次摘要准备有界请求。摘要非空、覆盖范围和版本有效、在预算内且降低输入占用才提交；失败保留原状态。
- 历史视图不拆散 assistant/tool 交互组；保留 Thought Signature、供应商扩展字段与原始工具调用 ID，禁止简单按消息数截断。构建请求校验协议完整性，保留现有 `marked()` 缓存处理。

## 4. 测试和文档

- 新增/修改行为必须有预算边界、归档、保护、压缩、协议、摘要失败及任务隔离测试；模型 API 使用 mock/fake。不得消耗实际 API Token 进行普通回归测试。
- 更新 `docs/context_system_design.md` 和 `AGENTS.md`。不手工修改生成的工具 Catalog；本阶段工具数量保持 126。
- 运行专项/全量回归、编译检查、Catalog 检查和 `git diff --check`。报告实际通过、跳过、未验证项，禁止宣称真实 PLE 得分已提高。
- 当前只接通 L1/L2；L3 摘要接口及 Memory Snapshot 组装可测试，正式 Loop 尚未调度。不得把未来能力写成已自动运行的实现。
