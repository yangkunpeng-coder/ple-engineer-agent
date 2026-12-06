#!/usr/bin/env python3
"""Evaluate PLE BM25 retrieval against a small, manually curated task set."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tool_system.loader import load_python_tools  # noqa: E402
from tool_system.registry import ToolRegistry  # noqa: E402
from tool_system.retrieval import ToolRetriever  # noqa: E402
from tools.bootstrap import TOOL_MODULES  # noqa: E402


def _metric_rows(cases: list[dict[str, Any]], retriever: ToolRetriever, *, query_field: str) -> tuple[dict[str, float], list[dict[str, Any]], list[float]]:
    query_times: list[float] = []
    evaluated: list[dict[str, Any]] = []
    for case in cases:
        started = time.perf_counter()
        results = retriever.search(case[query_field], top_k=20)
        query_times.append((time.perf_counter() - started) * 1000.0)
        ranked_names = [result.name for result in results]
        expected = set(case["expected_tools"])
        if not expected:
            raise ValueError(f"No expected tools for {case['task_id']}")
        evaluated.append({
            "task_id": case["task_id"],
            "expected": sorted(expected),
            "ranked": ranked_names,
            "scores": {result.name: result.score for result in results},
        })

    def recall_at(k: int) -> float:
        values = []
        for case in evaluated:
            expected = set(case["expected"])
            hits = expected.intersection(case["ranked"][:k])
            values.append(len(hits) / len(expected))
        return statistics.mean(values) if values else 0.0

    def precision_at(k: int) -> float:
        values = []
        for case in evaluated:
            expected = set(case["expected"])
            top = case["ranked"][:k]
            values.append(len(expected.intersection(top)) / len(top) if top else 0.0)
        return statistics.mean(values) if values else 0.0

    def hit_rate_at(k: int) -> float:
        values = []
        for case in evaluated:
            expected = set(case["expected"])
            values.append(1.0 if expected.intersection(case["ranked"][:k]) else 0.0)
        return statistics.mean(values) if values else 0.0

    reciprocal_ranks = []
    for case in evaluated:
        expected = set(case["expected"])
        rank = next((i + 1 for i, name in enumerate(case["ranked"][:10]) if name in expected), None)
        reciprocal_ranks.append(1.0 / rank if rank else 0.0)

    metrics = {
        "recall_at_5": recall_at(5),
        "recall_at_10": recall_at(10),
        "recall_at_20": recall_at(20),
        "precision_at_5": precision_at(5),
        "precision_at_10": precision_at(10),
        "hit_rate_at_5": hit_rate_at(5),
        "hit_rate_at_10": hit_rate_at(10),
        "hit_rate_at_20": hit_rate_at(20),
        "mrr_at_10": statistics.mean(reciprocal_ranks) if reciprocal_ranks else 0.0,
        "query_ms_mean": statistics.mean(query_times) if query_times else 0.0,
        "query_ms_p95": sorted(query_times)[min(len(query_times) - 1, int(0.95 * len(query_times)))] if query_times else 0.0,
    }
    return metrics, evaluated, query_times


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def render_report(registry: ToolRegistry, cases: list[dict[str, Any]]) -> str:
    modes = ("name_description", "enriched")
    query_fields = ("query", "discovery_query")
    outputs: dict[str, tuple[dict[str, float], list[dict[str, Any]], float]] = {}
    retrievers: dict[str, ToolRetriever] = {}
    for mode in modes:
        started = time.perf_counter()
        retrievers[mode] = ToolRetriever.from_registry(registry, mode=mode)
        build_ms = (time.perf_counter() - started) * 1000.0
        for query_field in query_fields:
            key = f"{mode}:{query_field}"
            metrics, evaluated, _ = _metric_rows(cases, retrievers[mode], query_field=query_field)
            outputs[key] = (metrics, evaluated, build_ms)

    lines = [
        "# PLE Tool Retrieval BM25 原型评测报告",
        "",
        "> 本报告由 `python scripts/evaluate_tool_retrieval.py` 自动生成。",
        "> 评测只验证 BM25 初步检索，不包含 LLM 重排、工具加载或任务执行。",
        "",
        "## 1. 测试范围",
        "",
        f"- Python 工具数量：{len(registry.get_all())}",
        f"- 任务样本数量：{len(cases)}",
        "- 检索算法：Haystack BM25L 方程适配版（k1=1.5, b=0.75, delta=0.5）",
        "- 运行时 `ToolRetriever.search()` 默认 Top-K：10；本次评测额外取 Top 20，以同时计算 Recall/HitRate@5、@10、@20。",
        "- 不使用 Embedding、GPU、外部 BM25 包或额外 LLM 调用。",
        "- 原始查询：每个任务卡片的标题 + 摘要。",
        "- Discovery 查询：人工编写的精简工程关键词，用于模拟主 LLM 将任务意图转成工具搜索词；不是实际模型调用结果。",
        "",
        "### 标签说明",
        "",
        "每个任务的 `expected_tools` 是根据任务标题/摘要与当前工具说明人工整理的**候选能力标签**，不是比赛运行轨迹，也不是经裁判验证的唯一正确工具集。因此指标用于比较两种索引文本构造方式，不应解释为正式任务成功率。",
        "",
        "## 2. 汇总指标",
        "",
        "| 指标 | 原始查询 / 基线 | 原始查询 / 增强 | Discovery 查询 / 基线 | Discovery 查询 / 增强 |",
        "|---|---:|---:|---:|---:|",
    ]
    metric_labels = [
        ("Recall@5", "recall_at_5", _pct),
        ("Recall@10", "recall_at_10", _pct),
        ("Recall@20", "recall_at_20", _pct),
        ("Precision@5", "precision_at_5", _pct),
        ("Precision@10", "precision_at_10", _pct),
        ("HitRate@5", "hit_rate_at_5", _pct),
        ("HitRate@10", "hit_rate_at_10", _pct),
        ("HitRate@20", "hit_rate_at_20", _pct),
        ("MRR@10", "mrr_at_10", _pct),
        ("平均检索耗时", "query_ms_mean", lambda x: f"{x:.3f} ms"),
        ("P95 检索耗时", "query_ms_p95", lambda x: f"{x:.3f} ms"),
    ]
    for label, key, formatter in metric_labels:
        values = [
            outputs[f"{mode}:{query_field}"][0][key]
            for query_field in query_fields
            for mode in modes
        ]
        lines.append(f"| {label} | " + " | ".join(formatter(value) for value in values) + " |")

    lines.extend([
        "",
        "## 3. 索引构建耗时",
        "",
        f"- 名称 + 描述：{outputs['name_description:query'][2]:.3f} ms",
        f"- 增强索引：{outputs['enriched:query'][2]:.3f} ms",
        "",
        "## 4. 逐任务结果",
        "",
        "| 任务 | 参考工具标签 | 基线 Top 5 | 增强 Top 5 |",
        "|---|---|---|---|",
    ])
    base_by_id = {row["task_id"]: row for row in outputs["name_description:discovery_query"][1]}
    rich_by_id = {row["task_id"]: row for row in outputs["enriched:discovery_query"][1]}
    for case in cases:
        base = base_by_id[case["task_id"]]
        rich = rich_by_id[case["task_id"]]
        lines.append(
            f"| `{case['task_id']}` | {', '.join(case['expected_tools'])} | "
            f"{', '.join(base['ranked'][:5]) or '—'} | {', '.join(rich['ranked'][:5]) or '—'} |"
        )

    lines.extend([
        "",
        "## 5. 结果解释与限制",
        "",
        "1. 名称 + 描述模式用于复现 Haystack SearchableToolset 当前构建索引时的文本字段；其源码使用 `tool.name + tool.description`。",
        "2. 增强模式额外加入模块名，以及 JSON Schema 中的嵌套参数名称和参数描述；不把完整 JSON Schema 送入索引。",
        "3. BM25 分数是排序分数，不是概率或置信度；不能直接用固定分数阈值决定是否自动加载。",
        "4. 原始查询直接使用任务标题和摘要；Discovery 查询由人工改写成精简工程关键词，用来模拟 LLM 搜索词。两者都不是实际模型调用。",
        "5. Discovery 查询由人工根据任务意图改写，用来模拟 LLM 产生专业搜索词；它不是实际 LLM 生成结果，也不能据此推断模型 query planning 的成功率。",
        "6. 目前没有 LLM 重排评测，也没有比赛运行轨迹作为工具选择真值。下一轮应以真实工具调用轨迹修订标签，再比较 BM25 Top-K 与主 LLM 重排。",
        "7. 中文分词采用轻量字符 unigram/bigram，不是专业中文分词器；当前工具描述和任务卡片以英文为主。",
        "",
        "## 6. 复现命令",
        "",
        "```bash",
        "python scripts/evaluate_tool_retrieval.py --output docs/tool_retrieval_bm25_report.md",
        "python -m pytest -q tests/test_tool_retrieval.py",
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "tests/fixtures/tool_retrieval_eval.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "docs/tool_retrieval_bm25_report.md",
    )
    args = parser.parse_args()

    cases = json.loads(args.dataset.read_text(encoding="utf-8"))
    registry = ToolRegistry()
    load_python_tools(registry, TOOL_MODULES)
    available_names = {spec.name for spec in registry.get_all()}
    for case in cases:
        missing = set(case["expected_tools"]) - available_names
        if missing:
            raise SystemExit(f"{case['task_id']} references unknown tools: {sorted(missing)}")

    report = render_report(registry, cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(f"tools={len(registry.get_all())} tasks={len(cases)} output={args.output}")


if __name__ == "__main__":
    main()
