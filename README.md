<!--
PLE-EngineerAgent README
Keep project facts and evaluation scope aligned with the source documentation.
-->

<div align="center">
  <h1>PLE-EngineerAgent</h1>
  <p><strong>面向复杂工程任务的 Agent Harness</strong></p>
  <p>动态工具发现 · 任务级工作记忆 · 上下文预算管理 · 独立交付验证</p>
  <p><strong>简体中文</strong> | <a href="README_EN.md">English</a></p>
  <p>
    <a href="#项目概览">项目概览</a> ·
    <a href="#系统架构">系统架构</a> ·
    <a href="#核心设计">核心设计</a> ·
    <a href="#快速开始">快速开始</a> ·
    <a href="#技术文档">技术文档</a>
  </p>
  <p>
    <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
    <img src="https://img.shields.io/badge/Python%20Tools-126-2F855A" alt="126 Python tools">
    <img src="https://img.shields.io/badge/Tool%20Retrieval-BM25L-6B46C1" alt="BM25L tool retrieval">
    <img src="https://img.shields.io/badge/Integration-TaskBridge%20%2B%20MCP-475569" alt="TaskBridge and MCP">
  </p>
</div>

---

## 项目概览

PLE-EngineerAgent 是一个面向 **Physical-Engineering's Last Exam（PLE）** 的 Python Agent Harness，用于探索如何让 Agent 在复杂、长程、具有明确工程约束和交付要求的任务中更可靠地工作。

模型负责理解任务、制定计划和解释结果；Python/MCP 工具负责边界明确的工程计算、数据处理与检查；Harness 负责工具发现与授权、任务记忆、上下文管理、运行时预算，以及对最终交付物的独立验证。

项目基于 PLE Minimal Agent 扩展，通过 TaskBridge 与任务容器交互，读取工程资料、调用任务 MCP 服务，并将交付物写入指定工作区。

### 项目概况

<p align="center">
  <img src="./docs/images/tables/zh-01-project-overview.svg" width="780" alt="项目概况：126 个 Python 工具、29 个评测样本、93.1% HitRate@5、76.6% MRR@10">
</p>

<details>
<summary>查看原始表格（可复制）</summary>

<table align="center">
  <tbody>
    <tr>
      <td align="center" width="25%"><h2>126</h2><strong>Python 工具</strong><br><sub>当前 Registry</sub></td>
      <td align="center" width="25%"><h2>29</h2><strong>评测样本</strong><br><sub>离线检索任务</sub></td>
      <td align="center" width="25%"><h2>93.1%</h2><strong>HitRate@5</strong><br><sub>增强索引 · 原始查询</sub></td>
      <td align="center" width="25%"><h2>76.6%</h2><strong>MRR@10</strong><br><sub>增强索引 · 原始查询</sub></td>
    </tr>
  </tbody>
</table>

</details>

> **评测范围说明：** 后两项来自离线 BM25L 工具检索评测。相关工具标签由人工整理，实验验证的是候选检索效果，不代表 LLM 工具选择效果、端到端任务完成率或官方 PLE 成绩。详见 [BM25L 评测报告](docs/tool_retrieval_bm25_report.md)。

### 核心能力

- **动态工具发现：** 从 Python/MCP 工具集中检索候选，由主 LLM 进行语义选择，再按需加载完整 Schema。
- **任务级工作记忆：** 将任务目标、关键工程事实、决策和进度保存在独立的 Markdown 记忆中。
- **上下文预算管理：** 原始历史独立归档，通过截断、屏蔽和摘要分层控制模型输入。
- **独立交付验证：** 使用新上下文和只读检查能力验证交付物，并在时间允许时进行一轮修复。

## 系统架构

PLE-EngineerAgent 将任务执行、工具能力、连续性管理和交付验收组织在同一个 Harness 中。

- **Execution Agent** 负责任务理解、计划维护、工具调用和交付物生成。
- **Tool / Memory / Context System** 分别管理工具能力、任务连续性信息和模型可见上下文。
- **Verification Agent** 使用独立上下文和受限只读工具检查实际交付物。
- **Runtime Control** 统一约束工具权限、上下文预算、阶段 Deadline 和验证证据。

## 核心设计

### 1. Tool System：动态发现、按需加载与执行授权

工具系统将 **工具注册、候选发现、Schema 加载和实际执行** 分开管理，避免每轮模型请求都暴露全部工具定义。

**工作流程**

1. **Registry：** 显式加载 Python 工具，并注册当前任务可用的 MCP 工具；完整定义保存在任务级 Registry。
2. **Discovery：** 本地 BM25L 根据轻量检索文本返回候选工具卡片。
3. **LLM Selection：** 主 LLM 阅读候选卡片，根据当前工程需求选择工具。
4. **Schema Loading：** `load_tools` 校验选择，并将完整 JSON Schema 加入累计 Active Tool Set。
5. **Execution Guard：** 普通工具调用在执行前检查 Active Tool Set，再交给既有 Executor。

**设计特点**

- 当前 Execution Agent 初始请求默认暴露 6 个常驻工具、2 个 Discovery 控制工具和 1 个计划控制工具。
- 工具发现和加载使用正常 Agent Loop 交互，不引入额外模型或独立智能体。
- Python 工具与当前任务 MCP 工具进入统一发现流程。
- 拟加载 Schema 会计入下一轮上下文预算；预算检查不通过时，不提交 Active Tool Set 变更。
- 未激活工具即使存在于 Registry，也不能绕过执行门禁直接调用。

**离线检索结果**

<p align="center">
  <img src="./docs/images/tables/zh-02-retrieval-metrics.svg" width="780" alt="BM25L 离线检索结果：基线索引与增强索引的 HitRate@5 和 MRR@10 对比">
</p>

<details>
<summary>查看原始表格（可复制）</summary>

<table>
  <thead>
    <tr><th align="left">指标</th><th align="center">基线索引</th><th align="center">增强索引</th><th align="center">变化</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle">HitRate@5</td><td align="center" valign="middle">82.8%</td><td align="center" valign="middle"><strong>93.1%</strong></td><td align="center" valign="middle">+10.3 个百分点</td></tr>
    <tr><td align="left" valign="middle">MRR@10</td><td align="center" valign="middle">62.6%</td><td align="center" valign="middle"><strong>76.6%</strong></td><td align="center" valign="middle">+14.0 个百分点</td></tr>
  </tbody>
</table>

</details>

增强索引在工具名称和描述之外，增加模块名及 JSON Schema 中的参数名称、参数描述。以上对比使用 29 个任务标题与摘要作为查询；人工改写的 Discovery 查询属于单独的模拟实验，不是实际 LLM 输出。

进一步阅读：[Tool System 设计](docs/tool_system_design.md) · [Tool Discovery 设计](docs/tool_discovery_design.md) · [Tool Retrieval 设计](docs/tool_retrieval_design.md) · [实现报告](docs/tool_discovery_implementation_report.md) · [BM25L 评测报告](docs/tool_retrieval_bm25_report.md)

### 2. Memory System：面向单次任务的工作记忆

Memory System 保存跨执行步骤仍有复用价值的信息，减少上下文裁剪后重复读取、重复计算和决策不一致。

记忆文件采用固定的三个主章节：

<p align="center">
  <img src="./docs/images/tables/zh-03-memory-sections.svg" width="780" alt="任务记忆文件 TASK、KNOWLEDGE、STATE 三个章节及其保存内容">
</p>

<details>
<summary>查看原始表格（可复制）</summary>

<table>
  <thead>
    <tr><th align="left">章节</th><th align="left">保存内容</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><code>TASK</code></td><td align="left" valign="middle">任务目标、范围、强制要求和交付标准</td></tr>
    <tr><td align="left" valign="middle"><code>KNOWLEDGE</code></td><td align="left" valign="middle">工程事实、数值与单位、来源、假设、决策和失败经验</td></tr>
    <tr><td align="left" valign="middle"><code>STATE</code></td><td align="left" valign="middle">当前进度、工作文件、交付物、验证状态和下一步行动</td></tr>
  </tbody>
</table>

</details>

**实现机制**

- 主 LLM 通过 `memory_read`、`memory_write` 和 `memory_update` 管理记忆。
- 局部更新要求旧文本精确且唯一匹配，文件通过原子替换发布。
- 记忆达到 8 KiB 时提示整理，超过 16 KiB 时拒绝写入，不自动截断。
- 大批量原始资料和详细计算结果保留在工作文件中，记忆记录关键结论及其出处。
- 每次 `solve()` 使用独立运行目录；当前设计不提供跨任务长期记忆。

**与 Context System 的区别**

<p align="center">
  <img src="./docs/images/tables/zh-04-memory-vs-context.svg" width="780" alt="Memory 与 Context 系统的管理对象和核心职责对比">
</p>

<details>
<summary>查看原始表格（可复制）</summary>

<table>
  <thead>
    <tr><th align="left">系统</th><th align="left">管理对象</th><th align="left">核心职责</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle">Memory</td><td align="left" valign="middle">工程事实、决策和任务状态</td><td align="left" valign="middle">保存后续步骤可复用的信息</td></tr>
    <tr><td align="left" valign="middle">Context</td><td align="left" valign="middle">模型请求中的消息与工具定义</td><td align="left" valign="middle">管理当前输入、预算和历史压缩</td></tr>
  </tbody>
</table>

</details>

进一步阅读：[Memory System 设计](docs/memory_system_design.md)

### 3. Context System：分层压缩与上下文恢复

Context System 将原始历史归档与模型当前输入视图分离。系统先保存原始消息，再根据预算构建本轮上下文；压缩只改变输入视图，不覆盖原始归档。

<p align="center">
  <img src="./docs/images/tables/zh-05-context-levels.svg" width="780" alt="Context System 的 L1 Truncation、L2 Masking、L3 Summarization 分层压缩机制">
</p>

<details>
<summary>查看原始表格（可复制）</summary>

<table>
  <thead>
    <tr><th align="left">层级</th><th align="left">机制</th><th align="left">作用</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><strong>L1 · Truncation</strong></td><td align="left" valign="middle">单次工具结果截断</td><td align="left" valign="middle">超长结果保留首尾并标记中间省略部分</td></tr>
    <tr><td align="left" valign="middle"><strong>L2 · Masking</strong></td><td align="left" valign="middle">旧观察屏蔽</td><td align="left" valign="middle">将较早的工具结果替换为简短归档标记</td></tr>
    <tr><td align="left" valign="middle"><strong>L3 · Summarization</strong></td><td align="left" valign="middle">历史摘要</td><td align="left" valign="middle">在 L2 不足以满足预算时，复用当前任务模型总结较早交互</td></tr>
  </tbody>
</table>

</details>

**关键约束**

- System Prompt 和原始任务指令固定保留；最新计划和显式 Memory Snapshot 完整保留并参与预算。
- 实际发送的工具 Schema 也计入上下文预算。
- 保留工具调用与结果的 `tool_call_id` 配对及供应商消息扩展字段。
- 摘要提交前检查历史版本、覆盖范围和输入缩减效果；摘要并不保证语义无损。
- 对供应商明确报告的上下文溢出，Loop 可在预算内进一步压缩并限次恢复。

进一步阅读：[Context System 设计](docs/context_system_design.md)

### 4. Agent Loop：执行、独立验证与有限修复

Agent Loop 采用两个逻辑角色，并复用同一个任务模型：

1. **Execution Agent：** 检查输入，登记结构化计划和交付物清单，执行工具并生成交付物摘要。
2. **Verification Agent：** 使用全新上下文和独立只读工具白名单，检查实际交付物。
3. **Repair：** 验证失败且剩余时间允许时，将具体反馈交回执行角色，最多进行一轮修复。
4. **Final Verification：** 修复后再次进行独立验证，并返回验证状态和交付摘要。

![Agent Loop：任务执行、独立复核与一次修复流程](docs/images/agent-loop.svg)

**交付验收不只依赖模型自述。** Harness 会结合实际工具调用记录，检查必需路径、目录成员、文件内容检查深度和计划修订号。只有证据达到要求且不存在未解决的检查失败时，才接受 `PASS`；证据不足时报告无法判定。

任务执行、验证、修复和收尾共享统一 Deadline。模型请求与工具调用前都会重新检查剩余时间；远端调用超时且执行效果未知时，Harness 阻止相同调用被重复派发。

进一步阅读：[Agent Loop 设计](docs/agent_loop_design.md)

## 快速开始

### 环境要求

- Linux 或 WSL Ubuntu
- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- 本地回归测试使用模拟模型响应；真实模型与 MCP 联调需要相应服务配置

### 安装依赖

在仓库根目录执行：

~~~bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
uv pip install --python .venv/bin/python pytest
~~~

### 运行本地检查

~~~bash
.venv/bin/python -B -m pytest -q -p no:cacheprovider
.venv/bin/python -B -m tool_system.catalog --check
~~~

本地回归测试覆盖工具权限、计划与交付验收证据、Context 溢出恢复和 Deadline。缺少可选依赖 `ifcopenshell` 时，两个原生 IFC 测试会跳过。

### 复现工具检索评测

~~~bash
report_dir="$(mktemp -d)"
.venv/bin/python -B scripts/evaluate_tool_retrieval.py --output "$report_dir/tool-retrieval.md"
~~~

报告写入临时目录。评测样本位于 [tool_retrieval_eval.json](tests/fixtures/tool_retrieval_eval.json)。

## 接入 PLE 任务环境

评测端通过 WebSocket 建立任务会话，并提供任务指令、工作区、时间限制和当前任务可用的 MCP 服务。Harness 通过 TaskBridge 与任务容器交互，将交付物写入指定路径。

模型服务通过环境变量配置：

<p align="center">
  <img src="./docs/images/tables/zh-06-environment-variables.svg" width="780" alt="PLE 任务环境变量及用途说明">
</p>

<details>
<summary>查看原始表格（可复制）</summary>

<table>
  <thead>
    <tr><th align="left">环境变量</th><th align="left">用途</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><code>MODEL_NAME</code></td><td align="left" valign="middle">传给模型 API 的模型标识</td></tr>
    <tr><td align="left" valign="middle"><code>OPENAI_BASE_URL</code></td><td align="left" valign="middle">兼容 OpenAI Chat Completions 的模型服务地址</td></tr>
    <tr><td align="left" valign="middle"><code>OPENAI_API_KEY</code></td><td align="left" valign="middle">模型服务凭据</td></tr>
    <tr><td align="left" valign="middle"><code>PORT</code></td><td align="left" valign="middle">WebSocket 服务端口，默认 <code>8765</code></td></tr>
    <tr><td align="left" valign="middle"><code>CONTEXT_HARD_INPUT_BUDGET</code></td><td align="left" valign="middle">可选；已扣除输出和推理预留后的输入 Token 硬上限</td></tr>
  </tbody>
</table>

</details>

启动 Harness：

~~~bash
.venv/bin/python serve.py
~~~

服务启动后等待评测任务。评测模型、依赖安装和服务入口以 [submission.yaml](submission.yaml) 为准。

## 项目结构

~~~text
ple-engineer-agent/
├── serve.py                  # Agent 运行入口与 Loop 调度
├── taskbridge.py             # PLE 任务通信协议
├── agent_control.py          # 计划与交付物清单
├── verification.py           # 只读检查与交付验收
├── runtime_deadline.py       # 统一 Deadline 管理
├── tool_system/              # 工具类型、Registry、Discovery 与 Executor
├── tools/                    # 内置工具、记忆工具与工程工具
├── memory_system/            # 任务级工作记忆
├── context_system/           # 原始历史、预算与上下文压缩
├── tests/                    # 单元、集成和检索评测测试
└── docs/                     # 架构设计、评测报告与工具目录
~~~

## 技术文档

<p align="center">
  <img src="./docs/images/tables/zh-07-document-index.svg" width="780" alt="PLE-EngineerAgent 技术文档索引及内容说明">
</p>

<details>
<summary>查看原始表格（可复制）</summary>

<table>
  <thead>
    <tr><th align="left">文档</th><th align="left">内容</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><a href="docs/tool_system_design.md">Tool System</a></td><td align="left" valign="middle">工具定义、注册、Schema、执行与 MCP 接入</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_discovery_design.md">Tool Discovery</a></td><td align="left" valign="middle">BM25L 候选检索、LLM 选择、按需加载与执行门禁</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_retrieval_design.md">Tool Retrieval</a></td><td align="left" valign="middle">检索文本构造与 BM25L 检索设计</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_discovery_implementation_report.md">Tool Discovery Implementation Report</a></td><td align="left" valign="middle">Discovery 实现与集成记录</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_retrieval_bm25_report.md">BM25L Retrieval Evaluation</a></td><td align="left" valign="middle">离线检索指标、逐任务结果与实验限制</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/memory_system_design.md">Memory System</a></td><td align="left" valign="middle">记忆格式、存储接口和工具契约</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/context_system_design.md">Context System</a></td><td align="left" valign="middle">历史归档、预算管理和 L1/L2/L3 压缩</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/agent_loop_design.md">Agent Loop</a></td><td align="left" valign="middle">执行、验证、修复、权限和 Deadline</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_catalog.md">Python Tool Catalog</a></td><td align="left" valign="middle">自动生成的 Python 工具清单</td></tr>
  </tbody>
</table>

</details>

开发与维护约定见 [AGENTS.md](AGENTS.md)。

## 第三方来源与许可

本项目基于 PLE Minimal Agent 扩展，基线文件保留原版权声明。BM25L 适配自 deepset Haystack。第三方归属和授权信息见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 与 [Apache License 2.0](LICENSES/Apache-2.0.txt)。
