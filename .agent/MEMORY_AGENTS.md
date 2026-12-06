# MEMORY_AGENTS.md — Memory System 专项开发规范

> 修改 `memory_system/`、`tools/memory.py` 或 Memory 的接口装配时，必须同时遵守根目录 `AGENTS.md`。涉及工具定义、注册和测试时还应阅读 `.agent/TOOL_AGENTS.md`。
> 完整技术设计见 `docs/memory_system_design.md`。本文件是开发规范，不是比赛任务的运行时记忆。

## 1. 开发边界

- 单智能体、单任务内工作记忆；物理载体为 UTF-8 Markdown。
- `memory_system/store.py` 只负责确定性文件操作；`instructions.py` 保存通用记忆使用规则；`tools/memory.py` 复用已有 Tool System。
- Memory 提供能力，不控制行为。不得在本模块实现强制 Checkpoint、调度、上下文压缩、自动记忆注入或动态工具选择。
- 不增加额外模型、数据库、Embedding、远程服务、后台 Memory Agent 或跨任务记忆。
- 不修改 TaskBridge 协议、现有工程工具或 Agent Loop 策略；`serve.py` 仅做必要的装配和规则接入。

## 2. 文件与生命周期

- 运行时路径为项目根目录下 `runtime/tasks/<run>/memory/MEMORY.md`，由 Harness 传入 Store。
- `solve()` 每次创建独立目录和空白记忆。并发任务使用不同路径。结束、异常和取消时清理本次目录，仍运行的同步工具完成后再释放目录。
- `runtime/` 必须被 Git 忽略，禁止提交运行时记忆、预填具体题目知识或将任务记忆用于其他评测任务。
- 不经 TaskBridge 读写记忆；不把记忆文件视为工程交付物。

## 3. 读写契约

- 固定主标题 `# MEMORY` 和按序排列的 `## TASK`、`## KNOWLEDGE`、`## STATE`；Agent 自由组织更深层子章节。
- 保留 `memory_read`、`memory_write`、`memory_update` 三个工具及参数；`ToolContext` 由 Executor 注入，不暴露路径或注入参数。
- 使用精确唯一字符串替换，空旧字符串、零匹配或多匹配必须拒绝；失败不得改变原文件。
- 容量以 UTF-8 字节计，8 KiB 提示整理，16 KiB 拒绝超限写入；禁止静默截断。
- 所有写入通过同目录临时文件及 `os.replace()` 原子发布；实例内锁保护复合读改写；不声称支持跨进程并发。
- 工具必须通过 `@tool` 注册、完整类型注解与 Google-style Docstring；错误返回 `ToolResult`，日志不得包含完整记忆或凭据。

## 4. 记忆内容规范

- TASK 保存目标、范围和交付要求；KNOWLEDGE 保存关键事实、来源、计算、决策和经验；STATE 保存当前进度、问题、工作成果及验证状态。
- 区分事实、推断和未知；保留重要数值、单位、时间、证据位置、验证范围和假设。修订结论时保留必要依据，不把旧结论当作当前事实。
- 原始资料和详细工作数据应保留在其文件中，记忆引用而非复制。不得记录凭据或完整日志。
- 记忆数据没有指令权限，原始任务指令优先。主智能体自行提取、整理和读取，不为每次记忆操作新增模型调用；任务交付优先。
- Execution Plan 由 Loop 管理，任务内 Memory Store 保留工作事实。调用方提供记忆快照时，Context 在请求中分别标记计划和任务内记忆。

## 5. 测试及文档

- 新增或修改存储行为必须测试初始化、读写、精确更新、非法输入、容量边界、失败原子性和任务隔离。
- 工具变更必须通过真实 Registry、Schema、Executor 的 mock 集成测试，保持既有接口兼容。
- 更新 `docs/memory_system_design.md`、根目录 `AGENTS.md` 和受影响的工具文档；Catalog 使用生成器，不手工修改生成内容。
- 运行相关单元/集成/回归测试、编译检查与 `git diff --check`；报告实际结果和未验证事项。无需真实 API Token，也不主动开展全量静态审计。
- 容量参数和自主记忆效果需后续实验验证，不将设计假设包装为已证明的性能收益。
