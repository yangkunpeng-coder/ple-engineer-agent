# SPDX-FileCopyrightText: 2022-present deepset GmbH <info@deepset.ai>
# SPDX-License-Identifier: Apache-2.0
# Adapted and modified for PLE-EngineerAgent; see THIRD_PARTY_NOTICES.md.

"""Dependency-free BM25L index adapted from Haystack's InMemoryDocumentStore.

The BM25L IDF and term-frequency equations follow deepset Haystack's current
``InMemoryDocumentStore._score_bm25l`` implementation. This module removes
Haystack's DocumentStore/runtime dependencies and operates on token lists.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class BM25DocumentStats:
    """Precomputed term frequencies and token count for one document."""

    freq_token: Counter[str]
    doc_len: int


class BM25LIndex:
    """In-memory BM25L index for a fixed collection of tokenized documents.

    Parameters mirror Haystack's BM25L defaults: ``k1=1.5``, ``b=0.75`` and
    ``delta=0.5``. The index is intentionally immutable after construction;
    PLE rebuilds it from the task-scoped ToolRegistry when the tool set changes.
    """

    def __init__(
        self,
        tokenized_documents: Sequence[Sequence[str]],
        *,
        k1: float = 1.5,
        b: float = 0.75,
        delta: float = 0.5,
    ) -> None:
        if not math.isfinite(k1) or k1 <= 0:
            raise ValueError("k1 must be a finite positive number")
        if not math.isfinite(b) or not 0 <= b <= 1:
            raise ValueError("b must be between 0 and 1")
        if not math.isfinite(delta) or delta < 0:
            raise ValueError("delta must be a finite non-negative number")

        self.k1 = float(k1)
        self.b = float(b)
        self.delta = float(delta)
        self._documents = [
            BM25DocumentStats(Counter(tokens), len(tokens))
            for tokens in tokenized_documents
        ]
        self._document_frequency: Counter[str] = Counter()
        for document in self._documents:
            self._document_frequency.update(set(document.freq_token))

        self.document_count = len(self._documents)
        total_length = sum(document.doc_len for document in self._documents)
        self.average_document_length = (
            total_length / self.document_count if self.document_count else 0.0
        )

    def get_scores(self, query_tokens: Sequence[str]) -> list[float]:
        """Return one raw BM25L score per indexed document."""
        if not self._documents or self.average_document_length <= 0:
            return [0.0] * len(self._documents)

        # Preserve query order while avoiding repeated terms receiving duplicate
        # weight, matching Haystack's per-token IDF dictionary behavior.
        unique_query_tokens = list(dict.fromkeys(token for token in query_tokens if token))
        if not unique_query_tokens:
            return [0.0] * len(self._documents)

        idf: dict[str, float] = {}
        for token in unique_query_tokens:
            document_frequency = self._document_frequency.get(token, 0)
            idf[token] = (
                math.log((self.document_count + 1.0) / (document_frequency + 0.5))
                if document_frequency
                else 0.0
            )

        scores: list[float] = []
        for document in self._documents:
            score = 0.0
            if document.doc_len:
                normalization = (
                    1.0 - self.b
                    + self.b * document.doc_len / self.average_document_length
                )
                for token, token_idf in idf.items():
                    if token_idf <= 0.0:
                        continue
                    term_frequency = document.freq_token.get(token, 0)
                    # Current Haystack BM25L semantics: delta is a lower bound
                    # only for query terms that actually occur in this document.
                    if term_frequency == 0:
                        continue
                    ctd = term_frequency / normalization
                    term_weight = (1.0 + self.k1) * (ctd + self.delta) / (
                        self.k1 + ctd + self.delta
                    )
                    score += token_idf * term_weight
            scores.append(score)
        return scores

    def search(
        self,
        query_tokens: Sequence[str],
        *,
        top_k: int = 10,
    ) -> list[tuple[int, float]]:
        """Return ``(document_index, score)`` pairs in descending score order.

        Documents with no matching indexed terms are omitted rather than
        returned as arbitrary zero-score candidates.
        """
        if not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer")
        scores = self.get_scores(query_tokens)
        query_terms = {token for token in query_tokens if token}
        ranked = sorted(
            (
                (index, score)
                for index, score in enumerate(scores)
                if score > 0.0
                and query_terms.intersection(self._documents[index].freq_token)
            ),
            key=lambda item: item[1],
            reverse=True,
        )
        return ranked[:top_k]
