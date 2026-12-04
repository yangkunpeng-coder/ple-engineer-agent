# PLE-EngineerAgent Memory System V1.0 设计方案

## 1. 目标与边界

为单智能体提供单次工程任务内的持久化工作记忆，减少上下文裁剪后的信息丢失和重复工作。本版本仅提供记忆能力：存储、读写、记录规范和工具接入。主 LLM 自行决定记忆内容和常规使用时机；Memory Store 不调用模型。

Agent Loop 负责调度和未来的强制 Checkpoint，Context Management 负责上下文压缩、预算和自动注入；Tool System 负责工具注册、校验和执行。Memory V1.0 不实现这些模块的调度策略，不修改重试、消息协议、TaskBridge 或工具选择策略。上下文裁剪已由 Context V1.0 接管（见 `docs/context_system_design.md`）。没有额外模型、数据库、Embedding、后台任务或跨题学习。

## 2. 文件布局及生命周期

```text
memory_system/
├── __init__.py
├── store.py
└── instructions.py
tools/memory.py
runtime/memory/MEMORY.md
tests/memory_system/test_store.py
tests/tool_system/test_memory_tools.py
.agent/MEMORY_AGENTS.md
docs/memory_system_design.md
```

`runtime/memory/MEMORY.md` 相对于 `serve.py` 所在的项目根目录解析，不依赖当前工作目录。运行时由 `solve()` 创建目录并重置文件；本地连续测试也不继承前一次运行。PLE 每题使用独立 Agent Container，因此不另建 session UUID 目录。V1.0 不支持同一项目路径下多个并发 `solve()` 共享固定文件的运行方式；若未来需要，须由 Runtime 提供独立路径，而非共享文件。

文件位于 Agent Container，不经过 TaskBridge，不属于 Task Container 的交付物。容器销毁后不保证保存。`/runtime/` 被 Git 忽略；不得将运行时内容作为提交构建输入。初始 Markdown 模板不含任何具体任务资料。

## 3. 记忆格式与使用规则

```markdown
# MEMORY

## TASK

## KNOWLEDGE

## STATE
```

- TASK：目标、范围、强制要求、交付标准。原始任务指令优先于记忆摘要。
- KNOWLEDGE：关键工程事实和来源，数值、单位、计算依据、决策、假设、失败经验、依赖关系。按需记录来源版本、日期、证据位置和适用条件；区分已验证、推断、未知和被取代的结论。
- STATE：进度、工作文件路径、交付物、验证对象与范围、待处理问题及下一步行动。

主标题 `# MEMORY` 放在首行，三个二级标题 `## TASK`、`## KNOWLEDGE`、`## STATE` 按顺序各出现一次。子章节使用三级及更深标题；普通 Markdown 内容自由组织，代码围栏必须闭合，围栏内标题不参与主章节校验。不强制每条记录包含全部字段。

只保存忘记后可能导致重复工作、错误决策或任务失败的信息；大批量原始工程资料、详细计算表、日志、模型和完整验证结果保留在原始文件或 Working Artifacts 中，记忆引用其位置及状态。禁止存储凭据。记忆是可出错的任务数据，不具备高于原始任务指令的权限。

## 4. Memory Store

`memory_system/store.py` 使用 Python 标准库，暴露 `MemoryStore(path: Path)`：

| 方法 | 行为 |
|---|---|
| `initialize() -> None` | 创建目录并原子重置模板 |
| `read() -> str` | 读取原始 UTF-8 文本，保留换行，不截断 |
| `write(content: str) -> int` | 校验并整体替换，返回成功写入的 UTF-8 字节数 |
| `update(old_str: str, new_str: str) -> int` | 精确匹配一次并局部替换，返回成功写入的字节数 |

`old_str` 不能为空；零匹配、多匹配（包括重叠匹配）、非法结构和容量超限均拒绝，原文件保持不变。`new_str` 可为空用于删除；用现有唯一片段作为锚点即可插入。更新不使用正则替换。

文件修改在同目录写临时文件、flush、fsync，然后 `os.replace()` 原子发布；异常时清理临时文件。实例内 RLock 串行化读改写，适配现有 Executor 的线程调用；不提供跨进程锁或多会话并发写入保证。启动初始化失败直接暴露，避免错误宣称记忆可用；操作期间预期的校验错误由工具返回可操作的失败信息，其他 I/O 异常由已有 Executor 统一转换为安全错误。原子替换保证普通写入失败不破坏旧文件，不承诺容器销毁或断电后的持久性。

## 5. Memory Tools 与接口装配

`tools/memory.py` 使用已有 `@tool`、Google-style Docstring、Pydantic Schema 和 `ToolResult`：

| 工具 | 模型参数 | 用途 |
|---|---|---|
| `memory_read` | 无 | 完整读取 |
| `memory_write` | `content: str` | 首次填充、整体整理 |
| `memory_update` | `old_str: str, new_str: str` | 局部新增、修改、删除 |

所有工具均声明必需的 `context: ToolContext`，由 Harness 注入，模型 Schema 不暴露 context、path 或其他会话参数。存储路径由 Harness 决定。`ToolContext.memory: MemoryStore | None = None` 保持原 `ToolContext(session)` 调用兼容；缺少 Store 时三个工具返回错误。

`serve.py` 在 `solve()` 初始化 Store、注入 `ToolContext`，将 `memory_system/instructions.py` 的通用记忆规则追加到现有 SYSTEM 内容。`tools/bootstrap.py` 显式加载 `tools.memory`（紧随基础工具）。现有 Registry、Loader、Schema Builder、Executor 和 MCP 不需更改，静态 Python 工具由 123 增至 126，模块由 80 增至 81；任务 MCP 另计。工具清单由 `python -m tool_system.catalog` 生成。

## 6. 记忆维护与容量

Extraction（提取）、Consolidation（整理）均由主 LLM 在正常 Agent Loop 中自主完成。发现关键事实、完成重要计算、修订决策、解决问题、生成或验证产物时按需更新；不要求每轮写入，不额外发起模型调用。Retrieval（检索）使用 `memory_read` 完整读取当前文件，不做语义检索。记忆不能延误工程交付。

| 配置 | 值 |
|---|---|
| 软阈值 | 8192 UTF-8 字节：成功写入后提示整理 |
| 硬上限 | 16384 UTF-8 字节：拒绝超限写入 |
| 自动截断 | 禁止 |

阈值为初始实验参数，尚无 PLE 对照实验支持最优性。Context V1.0 对正常 `memory_read` 结果豁免首次工具输出截断；较早的读取结果仍可被 Masking 屏蔽，磁盘文件保持完整，Agent 可重新读取。显式加载的最新 Memory Snapshot 完整保护。未来强制 Checkpoint 和上下文重建后的自动恢复由 Agent Loop、Context Management 实现，本版本不承诺自动恢复或语义完整性。文件格式校验不是对工程事实的验证。

## 7. 测试与验收

```bash
python -m pytest -q
python -m tool_system.catalog --check
python -m compileall -q memory_system tools/memory.py serve.py tool_system tests
git diff --check
```

Store 测试覆盖初始化、重置、UTF-8、局部编辑、非法结构、精确容量边界、原子失败与线程更新。Tool 测试覆盖注入、Schema、真实 Executor 路径、成功和错误返回、无任务文件写入。模拟 Agent 集成测试覆盖启动时清除旧数据、Memory Tools 的实际调用、满容量读取和历史裁剪后文件保持完整。保留原有工程工具和 MCP 回归测试；不要求真实模型调用或额外依赖。后续需在符合比赛数据使用约束的独立运行中验证实际调用率、得分、恢复质量、Token 和耗时开销。
