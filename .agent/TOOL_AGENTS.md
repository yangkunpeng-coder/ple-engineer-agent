# TOOL_AGENTS.md — Python Tool System 专项开发规范

> 本文件只规定 PLE-EngineerAgent 的 Python 工具系统及工具实现。
> 修改工具时必须同时遵守仓库根目录的 `AGENTS.md`。
> 本文件不替代项目级 Agent Loop、Memory、Context Management、TaskBridge 和运行时规范。

## 1. 目标与适用范围

本项目通过 Python 工具库为 Agent 提供确定性工程能力。工具可以按领域拆分到一个或多个 Python 文件中，并由统一的 Tool System 加载、注册、生成 Schema 和执行。

原工具库基线为 123 个静态 Python 工具；Memory V1.0 新增三个本地记忆工具，当前为 126 个。新增、修改或删除工具后，数量和接口必须以当前源码及 Registry 实际结果为准。维护 `tools/memory.py` 时同时遵守 `.agent/MEMORY_AGENTS.md`。

本规范适用于：

- `tools/` 下的工程工具实现；
- `tool_system/` 下的 Registry、Loader、Schema Builder、Executor、MCP Adapter 和 Catalog；
- 工具系统对应的测试和接口文档。

## 2. Tool System 架构职责

保持以下职责边界，不要把所有逻辑合并到工具函数或单个管理模块中。

| 组件 | 职责 |
|---|---|
| `@tool` decorator | 标记 Python 函数为工具，保存定义元数据 |
| `ToolRegistry` | 保存工具定义、检查重名并提供查询 |
| `tools/bootstrap.py` | 通过 `TOOL_MODULES` 显式声明要加载的工具模块 |
| Loader | 导入声明的模块并将工具定义注册到 Registry |
| Schema Builder | 解析签名、类型注解和 Docstring，生成输入模型及 JSON Schema |
| Executor | 校验输入、注入 `ToolContext`、执行函数、规范化结果和处理异常 |
| MCP Adapter | 接入当前任务通过 TaskBridge 提供的 MCP 工具 |
| LLM Adapter | 将 Python / MCP 工具定义转换为模型 API 所需格式 |
| Catalog | 根据真实 Registry 生成或检查 `docs/tool_catalog.md` |

实际模块文件名以仓库当前代码为准；修改前先检查调用关系，不要因为本表而擅自移动文件。

## 3. 工具加载和注册规则

### 3.1 显式模块加载

- `tools/bootstrap.py` 中的 `TOOL_MODULES` 是 Python 工具模块的显式加载清单。
- 新增工具模块必须加入 `TOOL_MODULES`。
- 不要改成递归扫描 `tools/` 目录或依赖 import 副作用自动发现工具。
- 不要在模块导入时执行实际工程计算、文件写入、网络请求或昂贵初始化。
- Loader 应具备可预测的加载顺序和清晰的重复加载行为。

### 3.2 Registry 规则

- 工具名称必须唯一；重名应在注册阶段明确报错。删除当前任务内的工具定义使用 `unregister(name)`，并在 Registry 变化后刷新 Discovery。
- Registry 只负责管理定义，不负责动态规划、语义搜索或实际执行。
- 工具发现与按需加载由独立的 `tool_system/discovery/` 负责；不得把 BM25、LLM 选择或 Active Tool Set 状态塞进 Registry。
- Discovery 控制工具不是工程工具，不注册进 Registry、MCP 或静态 Tool Catalog。
- 不得绕过 Active Tool Set 执行门禁；具体流程见 `.agent/TOOL_DISCOVERY_AGENTS.md`。
- 工具注册失败应尽早暴露，不应等到任务运行中才出现难以定位的错误。

## 4. 工具函数定义规范

### 4.1 装饰器与名称

- 所有可被 LLM 调用的 Python 工具必须使用项目提供的 `@tool`。
- 默认工具名称优先使用函数名；只有确有必要时才显式指定名称。
- 名称使用英文 `snake_case`，表达稳定业务动作。
- 工具名是模型接口的一部分。已发布名称不要因内部重构而随意改变。
- 一个 Python 文件可以包含一个或多个强相关工具，以及不暴露给 LLM 的私有辅助函数。
- 按专业领域、数据结构和复用关系组织模块，不要为每个微小函数机械地创建独立文件。

### 4.2 函数签名与类型注解

- 所有工具参数和返回值都必须有明确类型注解。
- 不要把工具参数直接标为 `Any`；优先使用 `str`、`int`、`float`、`bool`、`Literal`、`Annotated`、`TypedDict`、Pydantic Model 或项目已有类型。
- 复杂输入应定义清晰的数据模型；适用时拒绝未声明字段。
- 不要使用 `*args`、`**kwargs` 或 positional-only 参数作为 LLM 工具接口。
- 普通参数、keyword-only 参数和默认值必须与 Schema Builder 的实际支持一致。
- 默认值决定模型参数是否必填；修改默认值属于接口行为变化，必须更新 Catalog 并补充回归测试。
- 避免过宽的联合类型和含义不清的字典结构。

### 4.3 同步与异步

- 纯计算、纯数据转换且不会执行 I/O 的工具优先使用同步 `def`。
- 需要调用异步 TaskBridge Session、异步文件/HTTP/MCP 接口时使用 `async def`。
- 不要在异步函数中使用阻塞式网络或长时间阻塞 I/O。
- 不要为了形式统一把所有函数改为 async；遵循 Executor 当前对同步和异步函数的支持方式。

## 5. Google-style Docstring 是强制注册契约

每个 `@tool` 函数必须具有完整、准确的 Google-style Docstring。

至少包括：

- 一句话功能摘要；
- `Args:`：函数签名中每一个参数均有非空、具体说明；
- `Returns:`：描述返回内容、结构、单位、状态或文件产物；
- 适用时增加 `Raises:`：说明重要异常条件。

### 5.1 Args 规则

- `Args` 必须覆盖签名中的全部参数。
- 参数名必须与函数签名完全一致。
- 不允许缺少参数、重复参数、空说明或多写不存在的参数。
- 参数说明不能只重复类型名称；应说明业务含义、单位、格式、范围、默认行为和限制。
- 复杂参数应说明关键字段及其关系；不要只写“input data”。

### 5.2 ToolContext 说明规则

`ToolContext` 虽然不会暴露给 LLM，也必须在 `Args` 中有完整说明。

说明至少包括：

1. 它由 Harness / Executor 自动注入；
2. 它提供什么会话能力，例如 TaskBridge 文件访问、命令执行或日志；
3. 它不是 LLM 工具调用参数，不由模型提供。

示例：

```python
@tool
async def read_report(path: str, context: ToolContext) -> str:
    """Read a UTF-8 report from the task container.

    Args:
        path: Task-container path of the report to read.
        context: Harness-injected TaskBridge session context used for task-side
            file access; it is not supplied in LLM tool arguments.

    Returns:
        Report text decoded as UTF-8.
    """
```

WarningFix v1.5 已将参数说明完整性提升为注册阶段校验契约。新增工具必须通过该校验；不得用空说明或无意义占位文本绕过。

## 6. ToolContext 注入和任务 I/O

- 纯计算工具不需要 `ToolContext` 时，不要为了形式统一添加它。
- 需要任务容器文件、命令或会话能力的工具可声明 `ToolContext`。
- `ToolContext` 由 Executor 注入，不得进入 LLM 输入 JSON Schema。
- LLM 不得自行传入 `ToolContext` 字段。
- 一个工具最多声明一个必需的 `ToolContext` 参数，并遵守 Schema Builder 的实际限制。
- 通过 `context.session` 使用项目定义的 Session / ToolSession Protocol；不要假设存在未声明的方法。
- 不要假设 Agent 容器与 Task 容器共享文件系统。
- 任务侧文件读写、命令执行和 MCP HTTP 访问必须通过现有 TaskBridge 会话能力完成。
- 不要在工具模块中自行创建第二个 TaskBridge Client 或绕过路径限制。
- 对文件路径、文件大小、超时、输出长度和目录范围执行必要校验。
- 任务运行时通过注入的会话执行 Deadline 和角色权限。受限角色的检查使用 TaskBridge 任务侧路径约束。同步工具需要有界输入，线程取消时由 Runtime 等待在途工作完成后清理本次本地目录。

## 7. 输入、输出与错误语义

### 7.1 输入验证

对外部输入和模型提供的参数进行校验，包括但不限于：

- 数值是否有限（拒绝不合理的 NaN / Inf）；
- 正负范围、上下限、枚举值和数量上限；
- 单位、坐标系、日期和时区格式；
- 文件路径、扩展名、大小、编码和结构；
- 数组维度、记录数量、嵌套深度和必需字段；
- 公式适用条件和工程前置假设。

不要默默把明显错误的输入转换为看似合理的值。确需默认或纠正时，必须在工具说明和返回结果中说明。

### 7.2 返回值

返回值必须符合 Executor 支持的类型，例如字符串、JSON 可序列化对象、Pydantic 对象或项目定义的 `ToolResult`。

- 返回结构应稳定且便于 LLM 解析。
- 重要数值应附带单位、状态和必要的依据。
- 大型结果优先保存为任务工作区文件，并返回路径、摘要和关键字段。
- 不要把大型 CSV、完整点云、全部 IFC 实体或超长日志直接塞进模型上下文。
- 区分成功、部分成功、无结果、验证失败和执行错误。
- 不得返回虚构的文件路径或声称文件已写入但实际上没有写入。

### 7.3 异常处理

- 对可预期输入错误提供明确、可操作的信息。
- 不要静默吞掉异常或只返回无意义的“failed”。
- 不要把所有异常都包装成成功字符串。
- 对外部库错误，可增加上下文后保留原始异常原因。
- 遵循 Executor 对异常、取消和超时的统一处理方式。
- 不得捕获并吞掉任务取消信号。
- 工具调用应保留可区分的失败、超时、截断和远端结果未知状态。副作用未确认时，通过检查现有状态取得证据，再决定后续操作。

## 8. 工程计算和算法可靠性

工程工具必须明确其计算依据和适用边界。

- 明确输入/输出单位、坐标系、符号约定、基准条件和有效范围。
- 规范版本、材料参数、设计限值、安全系数和边界条件应来自任务资料或明确输入；不得凭空补齐。
- 公式实现应保留必要来源或注释，并通过公开算例或独立计算验证。
- 对舍入、中间精度、有效数字和单位换算保持一致；不要无故改变既有规则。
- 区分计算结果、候选方案、筛选结果、证据匹配和正式合规结论。
- 没有实现完整规范判定时，不得宣称“符合规范”“已批准”或“已通过审查”。
- 对矩阵奇异、几何退化、搜索空间爆炸、迭代不收敛、溢出和空输入等情况提供明确处理。
- 数值搜索、优化、网格和矩阵计算必须设置合理规模或迭代预算。
- 优先采用轻量、确定性、可复现算法；未经批准不引入额外模型或重量级计算基础设施。

## 9. 资源和第三方依赖

- 新增依赖前先检查现有标准库和已安装包是否足够。
- 未经用户批准，不新增额外 LLM、Embedding、GPU 推理、重量级数据库、后台服务或网络下载步骤。
- 对可选依赖使用清晰的可选路径；不要把可选 IFC / CAD 依赖变成所有任务的强制依赖。
- 对大型文件、图像、点云、PDF、Excel、DXF、IFC 和数值矩阵设置合理的输入规模和内存预算。
- 优先分块、流式读取和按需提取。
- 不要在模块 import 阶段加载大型数据文件或执行昂贵计算。

## 10. 测试规范

每个新增或修改的工具至少考虑：

1. 正常输入与正常输出；
2. 边界值和空输入；
3. 非法类型、非法范围和缺失字段；
4. 外部文件缺失、格式损坏或编码错误；
5. TaskBridge / MCP 不可用、超时或返回异常；
6. 大输入、资源上限和输出裁剪；
7. 工程公开算例、已知结果或独立交叉验证。

修改注册、Schema、Executor 或 Loader 时，还应覆盖：

- 工具名冲突；
- 模块显式加载；
- 参数与 Docstring 一一对应；
- `ToolContext` 不进入 LLM Schema；
- `ToolContext` 由 Executor 注入；
- 普通参数必填/可选规则；
- 同步和异步工具执行；
- 返回值序列化及异常路径。

### 10.1 常用验证命令

在仓库根目录执行，使用项目虚拟环境：

```bash
# 工具系统回归测试
.venv/bin/python -W error -m unittest discover -s tests/tool_system -v

# 检查 Catalog 与当前 Registry 是否一致
.venv/bin/python -m tool_system.catalog --check

# 工具接口变化后重新生成 Catalog
.venv/bin/python -m tool_system.catalog

# 编译检查
.venv/bin/python -W error -m compileall -q -f \
  serve.py taskbridge.py tool_system tools tests

# 检查补丁空白错误
git diff --check
```

如果项目实际命令、测试目录或入口已变化，应先检查 `pyproject.toml`、测试目录和当前 CLI，再使用仓库真实命令；不要盲目假定以上命令永远有效。

- 新增/修改工具后，应检查 Catalog 是否变化，并确认变化符合预期。
- 不要手工编辑生成的 `docs/tool_catalog.md` 来掩盖源码接口问题。
- 用户已决定 WarningFix v1.5 后不再主动进行全量静态审计；除非用户重新明确要求，不要擅自重复完整 Ruff / Pyright 审计。
- 不得声称未实际运行的测试通过。

## 11. Catalog 和工具文档维护

三份文档各自职责不同：

| 文档 | 职责 |
|---|---|
| `docs/tool_system_design.md` | Tool System 架构、注册规则、Schema 和执行契约 |
| `docs/tool_catalog.md` | 由当前 Registry 生成的工具接口清单 |
| `docs/tool_system_summary.md` | 工具分类、工程能力、任务映射、算法和研发总结 |
| `TOOL_AGENTS.md` | Python 工具开发和维护的强制规范 |

规则：

- 工具新增、修改、删除后，运行 Catalog 生成器并检查差异。
- 仅接口变化时，不要无必要地重写整个 Summary。
- Registry、Schema、Executor、加载架构或 Tool Discovery 接口变化时更新 Design。
- 工具能力、分类、数量、任务映射发生实质变化时更新 Summary。
- Catalog 的内容必须来自实际 Registry，不得凭手工清单推测。

## 12. 修改现有工具时的兼容要求

工具名称、描述、参数名、参数类型、默认值、必填性、返回结构、异常语义和工程公式都可能影响 LLM 调用及任务结果。

修改前应确认：

- 是否改变 LLM 可见的 JSON Schema；
- 是否改变旧任务中已有调用的行为；
- 是否改变数值精度、单位、默认假设或输出格式；
- 是否引入新依赖或更高资源消耗；
- 是否需要迁移工具调用方、测试或文档。

如果接口必须改变，应明确说明变化并增加兼容测试；不要悄悄重命名或删除已发布工具。

## 13. 工具开发完成后的答复要求

完成工具研发后，报告：

1. 新增、修改或删除了哪些工具；
2. 工具名称、功能和所在模块；
3. 是否增加 `ToolContext`，以及注入用途；
4. Schema 是否变化（参数、默认值、必填性）；
5. 工程算法、单位和适用边界；
6. 新增依赖及资源影响；
7. 实际运行的测试命令和结果；
8. Catalog、Design、Summary 是否更新；
9. 未验证项和已知限制。

---

## Quick Rules

- Python 工具统一通过项目 `@tool` 注册。
- 新模块必须加入 `TOOL_MODULES`；不要递归扫描或动态发现。
- 每个参数都必须有类型注解和非空 `Args` 说明，包括 `ToolContext`。
- `ToolContext` 由 Executor 注入，不进入 LLM Schema。
- 任务侧 I/O 通过 TaskBridge Session，不假设文件系统共享。
- 明确单位、公式来源、假设、范围和算法预算。
- 输出稳定、结构化、有界；大型结果写文件并返回摘要和路径。
- 改工具后更新 Catalog 并运行相关回归测试。
- 不擅自引入额外模型、GPU 或重量级依赖。
- 不擅自重做全量静态审计。
- 同时遵守根目录 `AGENTS.md` 的项目级规则。
