from __future__ import annotations

import math
import unittest

from pydantic import BaseModel

from tool_system.registry import ToolRegistry
from tool_system.retrieval import BM25LIndex, ToolRetriever, tokenize
from tool_system.types import ToolSpec


class TokenizerTests(unittest.TestCase):
    def test_splits_snake_case_camel_case_and_letter_digit_boundaries(self) -> None:
        tokens = tokenize("route_rectilinear3D IFCModel 13.8kV")
        self.assertIn("route", tokens)
        self.assertIn("rectilinear", tokens)
        self.assertIn("3", tokens)
        self.assertIn("d", tokens)
        self.assertIn("ifc", tokens)
        self.assertIn("model", tokens)
        self.assertIn("13.8", tokens)
        self.assertIn("k", tokens)
        self.assertIn("v", tokens)

    def test_supports_cjk_queries_without_external_tokenizer(self) -> None:
        tokens = tokenize("管道流速计算")
        self.assertIn("管道", tokens)
        self.assertIn("道流", tokens)
        self.assertIn("流速", tokens)
        self.assertIn("计算", tokens)
        japanese = tokenize("配管流速")
        self.assertIn("配管", japanese)
        korean = tokenize("배관유속")
        self.assertIn("배관", korean)

    def test_empty_input_returns_no_tokens(self) -> None:
        self.assertEqual(tokenize(""), [])
        self.assertEqual(tokenize("   !!!"), [])


class BM25LTests(unittest.TestCase):
    def test_ranks_documents_by_matching_terms(self) -> None:
        index = BM25LIndex([
            ["pipe", "flow", "flow"],
            ["pipe", "pressure"],
            ["cable", "voltage"],
        ])
        flow_results = index.search(["flow"], top_k=3)
        pressure_results = index.search(["pressure"], top_k=3)
        self.assertEqual(flow_results[0][0], 0)
        self.assertEqual(pressure_results[0][0], 1)

    def test_repeated_query_terms_do_not_duplicate_weight(self) -> None:
        index = BM25LIndex([["pipe", "flow"], ["pipe", "pressure"]])
        once = index.get_scores(["pipe", "flow"])
        repeated = index.get_scores(["pipe", "flow", "flow"])
        self.assertEqual(once, repeated)

    def test_unknown_query_terms_return_no_results(self) -> None:
        index = BM25LIndex([["pipe", "flow"], ["cable", "voltage"]])
        self.assertEqual(index.search(["unmatched"], top_k=5), [])

    def test_search_omits_documents_with_zero_query_term_overlap(self) -> None:
        index = BM25LIndex([["pipe", "flow"], ["cable", "voltage"]])
        results = index.search(["pipe"], top_k=5)
        self.assertEqual([document_id for document_id, _ in results], [0])
        scores = index.get_scores(["pipe"])
        self.assertEqual(scores[1], 0.0)

    def test_empty_corpus_and_empty_documents_are_safe(self) -> None:
        self.assertEqual(BM25LIndex([]).search(["pipe"]), [])
        self.assertEqual(BM25LIndex([[], []]).search(["pipe"]), [])

    def test_scores_follow_haystack_bm25l_formula(self) -> None:
        index = BM25LIndex([["pipe"], ["pipe", "flow"]])
        scores = index.get_scores(["pipe"])
        n_docs = 2
        df = 2
        avgdl = 1.5
        idf = math.log((n_docs + 1.0) / (df + 0.5))
        ctd = 1.0 / (1.0 - 0.75 + 0.75 * 1.0 / avgdl)
        expected = idf * (1.0 + 1.5) * (ctd + 0.5) / (1.5 + ctd + 0.5)
        self.assertAlmostEqual(scores[0], expected)

    def test_invalid_parameters_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            BM25LIndex([["pipe"]], k1=0)
        with self.assertRaises(ValueError):
            BM25LIndex([["pipe"]], b=1.1)
        with self.assertRaises(ValueError):
            BM25LIndex([["pipe"]], delta=-0.1)

    def test_top_k_must_be_positive(self) -> None:
        index = BM25LIndex([["pipe"]])
        with self.assertRaises(ValueError):
            index.search(["pipe"], top_k=0)


class ToolRetrieverTests(unittest.TestCase):
    def _registry(self) -> ToolRegistry:
        registry = ToolRegistry()
        registry.register(ToolSpec(
            name="calculate_pipe_hydraulics",
            description="Calculate pipe flow velocity and pressure loss.",
            input_schema={
                "type": "object",
                "properties": {
                    "flow_gpm": {"type": "number", "description": "Flow rate in gallons per minute."},
                    "inside_diameter_in": {"type": "number", "description": "Internal pipe diameter."},
                    "segments": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "wall_roughness_ft": {
                                    "type": "number",
                                    "description": "Absolute internal wall roughness in feet.",
                                },
                            },
                        },
                    },
                },
            },
            source="python",
            handler=lambda **_: None,
            input_model=BaseModel,
            metadata={
                "module": "tools.engineering.hydraulics",
                "returns": "Calculated flow velocity, pressure loss and Reynolds number.",
            },
        ))
        registry.register(ToolSpec(
            name="screen_cable_candidates",
            description="Screen conductor candidates for ampacity and voltage drop.",
            input_schema={
                "type": "object",
                "properties": {
                    "design_current_a": {"type": "number", "description": "Design current in amperes."},
                },
            },
            source="python",
            handler=lambda **_: None,
            input_model=BaseModel,
            metadata={"module": "tools.engineering.electrical"},
        ))
        return registry

    def test_enriched_index_can_retrieve_parameter_terms(self) -> None:
        registry = self._registry()
        retriever = ToolRetriever.from_registry(registry, mode="enriched")
        results = retriever.search("pipe internal diameter flow rate", top_k=2)
        self.assertTrue(results)
        self.assertEqual(results[0].name, "calculate_pipe_hydraulics")
        nested = retriever.search("absolute internal wall roughness", top_k=2)
        self.assertTrue(nested)
        self.assertEqual(nested[0].name, "calculate_pipe_hydraulics")

    def test_baseline_index_uses_name_and_description_only(self) -> None:
        registry = self._registry()
        baseline = ToolRetriever.from_registry(registry, mode="name_description")
        enriched = ToolRetriever.from_registry(registry, mode="enriched")
        self.assertEqual(baseline.tool_count, 2)
        self.assertEqual(enriched.search("internal diameter", top_k=2)[0].name,
                         "calculate_pipe_hydraulics")
        self.assertEqual(baseline.search("internal diameter", top_k=2), [])

    def test_search_returns_lightweight_cards_not_schema(self) -> None:
        retriever = ToolRetriever.from_registry(self._registry())
        result = retriever.search("pipe flow", top_k=1)[0]
        card = result.to_card()
        self.assertIn("name", card)
        self.assertIn("parameters", card)
        self.assertIn("returns", card)
        self.assertTrue(card["parameters"])
        self.assertIn("description", card["parameters"][0])
        self.assertNotIn("input_schema", card)
        self.assertNotIn("properties", card)

    def test_tool_card_bounds_parameter_details(self) -> None:
        from tool_system.retrieval.retriever import ToolSearchResult

        result = ToolSearchResult(
            name="wide_tool",
            description="A wide tool.",
            module="tools.example",
            source="python",
            returns="Done.",
            score=1.0,
            parameter_names=tuple(f"field_{index}" for index in range(20)),
            parameter_descriptions=tuple(f"Description {index}." for index in range(20)),
        )
        card = result.to_card()
        self.assertEqual(len(card["parameters"]), 12)
        self.assertEqual(card["omitted_parameter_count"], 8)

    def test_empty_query_returns_empty_list(self) -> None:
        retriever = ToolRetriever.from_registry(self._registry())
        self.assertEqual(retriever.search("  "), [])

    def test_duplicate_tool_names_are_rejected(self) -> None:
        spec = ToolSpec("same", "description", {"type": "object"}, "mcp")
        with self.assertRaises(ValueError):
            ToolRetriever([spec, spec])


if __name__ == "__main__":
    unittest.main()
