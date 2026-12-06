# PLE Tool Retrieval V0.1（BM25 核心模块）

- 状态：BM25 检索核心已实现，由 Tool Discovery V1.0 复用；Tool Discovery 已通过 Loop Integration V1.0 接入 Execution Agent

## 1. 目标与边界

本文记录 BM25 Retrieval V0.1 的算法与检索投影边界。V0.1 本身只提供独立检索能力；候选选择、Schema 加载和 Active Tool Set 在 Tool Discovery V1.0 中实现，并已由 Loop Integration V1.0 接入 Execution Agent。

目标：

- 在当前任务级 `ToolRegistry` 上建立内存 BM25L 索引。
- 从工具定义自动投影轻量检索文本，不维护第二份手工 Catalog。
- 支持 Haystack 风格基线与 PLE 增强索引的对比。
- 返回轻量工具卡片，不返回完整 JSON Schema。

V0.1 不包含 LLM 语义选择、自动加载和 Active Tool Set；这些能力由 `docs/tool_discovery_design.md` 中的 V1.0 实现，并已通过 `docs/agent_loop_design.md` 中的 Loop Integration V1.0 接入运行时。

## 2. 参考实现

BM25L 的 IDF、长度归一化和词频权重公式参考 deepset Haystack：

- `haystack/document_stores/in_memory/document_store.py`
- `haystack/tools/searchable_toolset.py`
- `SearchableToolset` 当前将 `tool.name` 与 `tool.description` 拼接成 BM25 文档；默认 `top_k=3`。
- Haystack v3.3.0 的发布说明修正了 BM25L/BM25Plus：`delta` 只作用于文档中实际出现的查询词，零交集文档不再占用 Top-K。PLE 按此较新的语义实现，而不是沿用更早版本的正分基线行为。

PLE 不引入 Haystack 依赖。只适配 BM25L 的统计结构与评分方程，去掉 DocumentStore、Document、过滤器、序列化、向量检索和异步执行等无关依赖。许可证及归属见 `THIRD_PARTY_NOTICES.md` 和 `LICENSES/Apache-2.0.txt`。

## 3. 检索文本

两种索引模式用于同一批任务对比：

### 3.1 `name_description`

仅包含：

- 工具名称
- 工具描述

该模式用于复现 Haystack SearchableToolset 当前的检索文本构造方式。

### 3.2 `enriched`

在基线基础上增加：

- 工具所属 Python 模块；MCP 工具使用 MCP Server 名称
- Python 工具的返回值说明（如果存在）
- JSON Schema 顶层和嵌套参数名称
- 参数描述

不纳入完整 JSON Schema、枚举全集、默认值、约束表达式或执行代码。嵌套字段提取限制为深度 5、最多 256 个字段片段，避免极端 Schema 膨胀。

## 4. Tokenizer

不增加第三方分词依赖。Tokenizer 进行 Unicode NFKC 归一化、大小写归一化，并拆分：

- `snake_case`
- `kebab-case`
- `camelCase` 与 acronym 边界
- 字母/数字边界（例如 `IFC4`、`13.8kV`）
- 中文等 CJK 连续字符（字符 unigram + bigram）

当前任务卡片与工具描述以英文为主；CJK 分词只作为轻量兼容，不宣称达到专业中文分词质量。

## 5. BM25L 参数

沿用 Haystack 当前 BM25L 默认值：

- `k1 = 1.5`
- `b = 0.75`
- `delta = 0.5`

索引在构造时一次性计算：每篇文档的词频、文档长度、语料平均长度和词项文档频率。检索时只计算查询词的 IDF 和每篇文档的 BM25L 得分。遵循 Haystack 3.3.0 之后的修正：`delta` 下限只作用于文档中实际出现的查询词，缺失词项贡献 0；无查询词交集的文档不会进入结果。

索引是不可变对象。当前每个任务启动时从 Registry 构建一次；Registry 变化时重新构建。126 个工具不需要独立搜索服务、GPU、Embedding 或外部 BM25 包。

## 6. API

```python
retriever = ToolRetriever.from_registry(registry, mode="enriched")
results = retriever.search("pipe flow pressure loss", top_k=10)
```

`ToolSearchResult` 仅包含名称、描述、模块、来源、返回值摘要和顶层参数名/描述。它不包含 `input_schema`，从而确保发现阶段只披露摘要。卡片中的工具描述和参数描述有长度上限，避免单张卡片过大。

## 7. 评测方法

`tests/fixtures/tool_retrieval_eval.json` 使用 29 个工程任务卡片的标题与摘要作为查询，比较：

- Haystack 基线：名称 + 描述
- PLE 增强索引：名称 + 描述 + 参数 + 模块

报告 Recall@5、Recall@10、Precision@5、Precision@10、HitRate@5、HitRate@10、MRR@10、索引构建耗时和检索耗时。

重要限制：`expected_tools` 是根据任务标题/摘要与工具说明人工整理的候选能力标签，不是实际工具调用轨迹或裁判确认的唯一正确集合。结果仅用于相对比较索引字段，不可解释为正式任务成功率。后续应使用真实任务运行轨迹完善标签。

## 8. V0.1 初步评测结论

在 29 个任务卡片上，原始标题/摘要查询下，增强索引的 HitRate@5 为 93.1%（名称+描述基线为 82.8%），MRR@10 为 76.6%（基线为 62.6%），Recall@20 为 82.2%（基线为 75.2%）；但 Recall@10 略低于基线（70.7% 对 72.6%）。在人工编写的 Discovery 关键词查询下，两种索引的 Recall@10 均为 100%，基线 Recall@5 略高（96.4% 对 95.7%）。

因此 V0.1 将 `enriched` 作为默认索引模式，因为它能检索参数术语，且原始任务文本测试中的首个相关工具命中率更好；这只是原型默认值，不能视为已证明它在真实 LLM 搜索词下全面优于基线。详细结果见 `docs/tool_retrieval_bm25_report.md`。

## 9. 后续架构

BM25 核心现已由 [Tool Discovery V1.0](tool_discovery_design.md) 复用，完整流程确定为：

`BM25 Top-K → 主 LLM 语义选择 → Tool Loader 加载完整 Schema → Cumulative Active Tool Set`

本原型不预设 BM25 分数阈值。BM25 分数不是概率；LLM 选择和工具加载的完整接口、状态、预算与执行门禁以 Tool Discovery V1.0 设计为准，运行时接入细节见 `docs/agent_loop_design.md`。
