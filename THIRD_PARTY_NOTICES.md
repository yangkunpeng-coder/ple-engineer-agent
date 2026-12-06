# Third-party notices

## Haystack BM25L algorithm adaptation

The BM25L scoring equations and document-statistics approach in
`tool_system/retrieval/bm25.py` are adapted from deepset Haystack's
`InMemoryDocumentStore` implementation:

- Project: https://github.com/deepset-ai/haystack
- Source file: `haystack/document_stores/in_memory/document_store.py`
- License: Apache License 2.0
- Copyright: 2022-present deepset GmbH

The PLE implementation is an adaptation, not a copy of the full Haystack
DocumentStore. Haystack's storage, Document abstractions, filtering,
serialization, embedding retrieval, and async execution dependencies are not
included. The BM25L code has been reshaped to index token sequences and rank
PLE ToolSpec projections. The tokenizer and ToolSpec projection are PLE code.

A copy of the Apache License 2.0 is included in `LICENSES/Apache-2.0.txt`.
