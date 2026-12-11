<!--
PLE-EngineerAgent README
Keep project facts and evaluation scope aligned with the source documentation.
-->

<div align="center">
  <h1>PLE-EngineerAgent</h1>
  <p><strong>Agent Harness for Complex Engineering Tasks</strong></p>
  <p>Dynamic Tool Discovery · Task-Scoped Working Memory · Context Budgeting · Independent Deliverable Verification</p>
  <p><a href="README.md">简体中文</a> | <strong>English</strong></p>
  <p>
    <a href="#overview">Overview</a> ·
    <a href="#system-architecture">Architecture</a> ·
    <a href="#core-design">Core Design</a> ·
    <a href="#quick-start">Quick Start</a> ·
    <a href="#technical-documentation">Documentation</a>
  </p>
  <p>
    <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
    <img src="https://img.shields.io/badge/Python%20Tools-126-2F855A" alt="126 Python tools">
    <img src="https://img.shields.io/badge/Tool%20Retrieval-BM25L-6B46C1" alt="BM25L tool retrieval">
    <img src="https://img.shields.io/badge/Integration-TaskBridge%20%2B%20MCP-475569" alt="TaskBridge and MCP">
  </p>
</div>

---

## Overview

PLE-EngineerAgent is a Python Agent Harness for **Physical-Engineering's Last Exam (PLE)**. It explores reliable agent execution of complex, long-horizon tasks with explicit engineering constraints and deliverable requirements.

The model understands tasks, maintains plans and interprets results. Python/MCP tools perform bounded engineering computations, data processing and checks. The Harness manages tool discovery and authorization, task memory, context, runtime budgets and independent deliverable verification.

Built on PLE Minimal Agent, the project interacts with the task container through TaskBridge to read engineering materials, invoke task MCP services and write deliverables to the designated workspace.

### Project at a Glance

<p align="center">
  <img src="./docs/images/tables/en-01-project-overview.svg" width="780" alt="Project overview: 126 Python tools, 29 evaluation samples, 93.1% HitRate at 5 and 76.6% MRR at 10">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table align="center">
  <tbody>
    <tr>
      <td align="center" width="25%"><h2>126</h2><strong>Python Tools</strong><br><sub>Current Registry</sub></td>
      <td align="center" width="25%"><h2>29</h2><strong>Evaluation Samples</strong><br><sub>Offline retrieval tasks</sub></td>
      <td align="center" width="25%"><h2>93.1%</h2><strong>HitRate@5</strong><br><sub>Enhanced index · original queries</sub></td>
      <td align="center" width="25%"><h2>76.6%</h2><strong>MRR@10</strong><br><sub>Enhanced index · original queries</sub></td>
    </tr>
  </tbody>
</table>

</details>

> **Evaluation scope:** The last two metrics come from offline BM25L tool retrieval. Relevant-tool labels were curated manually. The experiment evaluates candidate retrieval, not LLM tool selection, end-to-end task success or official PLE scores. See the [BM25L evaluation report](docs/tool_retrieval_bm25_report.md).

### Key Capabilities

- **Dynamic tool discovery:** Retrieve candidate Python/MCP tools, let the main LLM select relevant tools, and load complete schemas on demand.
- **Task-scoped working memory:** Store task objectives, engineering facts, decisions and progress in a separate Markdown memory file.
- **Context budgeting:** Archive original history separately and control model inputs through truncation, masking and summarization.
- **Independent deliverable verification:** Inspect actual deliverables with a fresh context and read-only tools; allow one repair round when time permits.

## System Architecture

PLE-EngineerAgent integrates task execution, tool capabilities, continuity management and deliverable acceptance in one Harness.

<p align="center">
  <img src="./docs/images/tables/en-02-architecture-components.svg" width="780" alt="System architecture components and their responsibilities">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table>
  <thead>
    <tr><th align="left">Component</th><th align="left">Responsibility</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><strong>Execution Agent</strong></td><td align="left" valign="middle">Understand tasks, maintain plans, invoke tools and create deliverables.</td></tr>
    <tr><td align="left" valign="middle"><strong>Tool / Memory / Context System</strong></td><td align="left" valign="middle">Manage tool capabilities, task continuity information and model-visible context, respectively.</td></tr>
    <tr><td align="left" valign="middle"><strong>Verification Agent</strong></td><td align="left" valign="middle">Inspect actual deliverables using an independent context and restricted read-only tools.</td></tr>
    <tr><td align="left" valign="middle"><strong>Runtime Control</strong></td><td align="left" valign="middle">Enforce tool permissions, context budgets, phase deadlines and verification evidence requirements.</td></tr>
  </tbody>
</table>

</details>

## Core Design

### 1. Tool System: Dynamic Discovery, On-Demand Loading and Execution Authorization

The Tool System separates tool registration, candidate discovery, schema loading and actual execution, avoiding exposure of all tool definitions in every model request.

**Workflow**

1. **Registry:** Explicitly load Python tools and register available task MCP tools; keep complete definitions in a task-scoped Registry.
2. **Discovery:** Local BM25L retrieves lightweight candidate cards from searchable tool text.
3. **LLM Selection:** The main LLM selects tools according to current engineering requirements.
4. **Schema Loading:** `load_tools` validates selections and adds complete JSON schemas to the cumulative Active Tool Set.
5. **Execution Guard:** Check ordinary tool calls against the Active Tool Set before dispatching them to the existing Executor.

**Design features**

- The initial Execution Agent request exposes six always-on tools, two Discovery control tools and one plan control tool by default.
- Discovery and loading use normal Agent Loop interactions, without an additional model or separate agent.
- Python and task MCP tools share the discovery pipeline.
- Prospective schemas count toward the next request's context budget; changes to the Active Tool Set are not committed if the budget check fails.
- Tools present in the Registry but not activated cannot bypass the execution guard.

**Offline retrieval results**

<p align="center">
  <img src="./docs/images/tables/en-03-retrieval-metrics.svg" width="780" alt="Offline BM25L retrieval results comparing baseline and enhanced indexes">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table>
  <thead>
    <tr><th align="left">Metric</th><th align="center">Baseline Index</th><th align="center">Enhanced Index</th><th align="center">Change</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle">HitRate@5</td><td align="center" valign="middle">82.8%</td><td align="center" valign="middle"><strong>93.1%</strong></td><td align="center" valign="middle">+10.3 pp</td></tr>
    <tr><td align="left" valign="middle">MRR@10</td><td align="center" valign="middle">62.6%</td><td align="center" valign="middle"><strong>76.6%</strong></td><td align="center" valign="middle">+14.0 pp</td></tr>
  </tbody>
</table>

</details>

The enhanced index adds module names and parameter names/descriptions from JSON schemas to tool names and descriptions. This comparison uses 29 original task titles and summaries as queries. Manually rewritten Discovery queries form a separate simulated experiment and are not actual LLM outputs. pp denotes percentage points.

Further reading: [Tool System](docs/tool_system_design.md) · [Tool Discovery](docs/tool_discovery_design.md) · [Tool Retrieval](docs/tool_retrieval_design.md) · [Implementation Report](docs/tool_discovery_implementation_report.md) · [BM25L Evaluation](docs/tool_retrieval_bm25_report.md)

### 2. Memory System: Task-Scoped Working Memory

The Memory System preserves information useful across execution steps, reducing repeated reading, repeated computation and inconsistent decisions after context compression.

The memory file has three fixed sections:

<p align="center">
  <img src="./docs/images/tables/en-04-memory-sections.svg" width="780" alt="Task memory TASK, KNOWLEDGE and STATE sections and their contents">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table>
  <thead>
    <tr><th align="left">Section</th><th align="left">Content</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><code>TASK</code></td><td align="left" valign="middle">Task objectives, scope, mandatory requirements and acceptance criteria</td></tr>
    <tr><td align="left" valign="middle"><code>KNOWLEDGE</code></td><td align="left" valign="middle">Engineering facts, values and units, sources, assumptions, decisions and lessons from failed attempts</td></tr>
    <tr><td align="left" valign="middle"><code>STATE</code></td><td align="left" valign="middle">Progress, working files, deliverables, verification status and next actions</td></tr>
  </tbody>
</table>

</details>

**Implementation**

- The main LLM manages memory using `memory_read`, `memory_write` and `memory_update`.
- Partial updates require an exact, unique match of the old text; files are published using atomic replacement.
- At 8 KiB the system prompts for consolidation; writes above 16 KiB are rejected rather than automatically truncated.
- Large source materials and detailed calculations stay in working files; memory retains key conclusions and their provenance.
- Every `solve()` uses a separate run directory. The current design does not provide cross-task long-term memory.

**Memory vs. Context**

<p align="center">
  <img src="./docs/images/tables/en-05-memory-vs-context.svg" width="780" alt="Memory and Context systems compared by managed information and responsibility">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table>
  <thead>
    <tr><th align="left">System</th><th align="left">Managed Information</th><th align="left">Responsibility</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle">Memory</td><td align="left" valign="middle">Engineering facts, decisions and task state</td><td align="left" valign="middle">Preserve reusable information for later steps</td></tr>
    <tr><td align="left" valign="middle">Context</td><td align="left" valign="middle">Messages and tool definitions in model requests</td><td align="left" valign="middle">Manage current input, budgets and history compression</td></tr>
  </tbody>
</table>

</details>

Further reading: [Memory System Design](docs/memory_system_design.md)

### 3. Context System: Layered Compression and Context Recovery

The Context System separates the original history archive from the active model input view. It archives original messages before constructing a budgeted request. Compression changes the input view without overwriting the archive.

<p align="center">
  <img src="./docs/images/tables/en-06-context-levels.svg" width="780" alt="Context System L1 truncation, L2 masking and L3 summarization mechanisms">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table>
  <thead>
    <tr><th align="left">Level</th><th align="left">Mechanism</th><th align="left">Purpose</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><strong>L1 · Truncation</strong></td><td align="left" valign="middle">Individual tool-result truncation</td><td align="left" valign="middle">Retain the beginning and end of oversized results, marking omitted content</td></tr>
    <tr><td align="left" valign="middle"><strong>L2 · Masking</strong></td><td align="left" valign="middle">Older observation masking</td><td align="left" valign="middle">Replace older tool results with compact archive markers</td></tr>
    <tr><td align="left" valign="middle"><strong>L3 · Summarization</strong></td><td align="left" valign="middle">History summarization</td><td align="left" valign="middle">Reuse the task model to summarize earlier interactions when L2 is insufficient</td></tr>
  </tbody>
</table>

</details>

**Key constraints**

- Keep the system prompt and original task instruction fixed; preserve the latest plan and explicit Memory Snapshot in full and count them toward the budget.
- Count the actual transmitted tool schemas toward the context budget.
- Preserve tool call/result pairing by `tool_call_id` and provider-specific message extensions.
- Validate history revision, coverage and input-size reduction before accepting summaries; semantic losslessness is not guaranteed.
- For explicitly reported provider context overflows, the Loop can compress further and recover within limited retries and budget.

Further reading: [Context System Design](docs/context_system_design.md)

### 4. Agent Loop: Execution, Independent Verification and Bounded Repair

The Agent Loop uses two logical roles sharing the same task model:

1. **Execution Agent:** Inspect inputs, register a structured plan and deliverable list, execute tools and summarize deliverables.
2. **Verification Agent:** Inspect actual deliverables with a fresh context and independent read-only tool allowlist.
3. **Repair:** If verification fails and time permits, return specific feedback to the execution role for at most one repair round.
4. **Final Verification:** Verify the repaired deliverables independently and return verification status and a deliverable summary.

![Agent Loop: execution, independent verification and one repair round](docs/images/agent-loop.svg)

**Acceptance is grounded in actual tool evidence, not only model self-reports.** The Harness checks required paths, directory members, depth of file-content inspection and plan revision against actual tool records. It accepts `PASS` only when evidence requirements are satisfied and no unresolved check failure remains; insufficient evidence results in an inconclusive outcome.

Execution, verification, repair and finalization share a unified deadline. Remaining time is checked before model requests and tool calls. If a remote call times out with unknown effects, the Harness prevents duplicate dispatch of the same call.

Further reading: [Agent Loop Design](docs/agent_loop_design.md)

## Quick Start

### Requirements

- Linux or WSL Ubuntu
- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Local regression tests use mocked model responses; real model and MCP integration requires corresponding services.

### Install Dependencies

From the repository root:

~~~bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
uv pip install --python .venv/bin/python pytest
~~~

### Run Local Checks

~~~bash
.venv/bin/python -B -m pytest -q -p no:cacheprovider
.venv/bin/python -B -m tool_system.catalog --check
~~~

Local regression tests cover tool authorization, plans and deliverable acceptance evidence, context overflow recovery and deadlines. Two native IFC tests are skipped if the optional dependency `ifcopenshell` is unavailable.

### Reproduce Tool Retrieval Evaluation

~~~bash
report_dir="$(mktemp -d)"
.venv/bin/python -B scripts/evaluate_tool_retrieval.py --output "$report_dir/tool-retrieval.md"
~~~

The report is written to a temporary directory. Evaluation samples are in [tool_retrieval_eval.json](tests/fixtures/tool_retrieval_eval.json).

## PLE Task Integration

The evaluation service establishes a task session over WebSocket, supplying task instructions, workspace, time limit and available MCP services. The Harness interacts with the task container through TaskBridge and writes deliverables to designated paths.

<p align="center">
  <img src="./docs/images/tables/en-07-environment-variables.svg" width="780" alt="PLE task integration environment variables and their purposes">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table>
  <thead>
    <tr><th align="left">Environment Variable</th><th align="left">Purpose</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><code>MODEL_NAME</code></td><td align="left" valign="middle">Model identifier passed to the model API</td></tr>
    <tr><td align="left" valign="middle"><code>OPENAI_BASE_URL</code></td><td align="left" valign="middle">OpenAI Chat Completions-compatible model service URL</td></tr>
    <tr><td align="left" valign="middle"><code>OPENAI_API_KEY</code></td><td align="left" valign="middle">Model service credential</td></tr>
    <tr><td align="left" valign="middle"><code>PORT</code></td><td align="left" valign="middle">WebSocket service port, default <code>8765</code></td></tr>
    <tr><td align="left" valign="middle"><code>CONTEXT_HARD_INPUT_BUDGET</code></td><td align="left" valign="middle">Optional hard input-token limit after output/reasoning reserves</td></tr>
  </tbody>
</table>

</details>

Start the Harness:

~~~bash
.venv/bin/python serve.py
~~~

The service waits for evaluation tasks. See [submission.yaml](submission.yaml) for the evaluation model, dependency installation and service entry point.

## Repository Structure

~~~text
ple-engineer-agent/
├── serve.py                  # Agent entry point and Loop scheduling
├── taskbridge.py             # PLE task communication protocol
├── agent_control.py          # Plan and deliverable manifest
├── verification.py           # Read-only checks and deliverable acceptance
├── runtime_deadline.py       # Unified deadline management
├── tool_system/              # Tool types, Registry, Discovery and Executor
├── tools/                    # Built-in, memory and engineering tools
├── memory_system/            # Task-scoped working memory
├── context_system/           # History archive, budgets and compression
├── tests/                    # Unit, integration and retrieval evaluation tests
└── docs/                     # Designs, evaluation reports and tool catalog
~~~

## Technical Documentation

The linked design documents are primarily in Chinese.

<p align="center">
  <img src="./docs/images/tables/en-08-document-index.svg" width="780" alt="Technical documentation index and descriptions">
</p>

<details>
<summary>Show source table (copyable)</summary>

<table>
  <thead>
    <tr><th align="left">Document</th><th align="left">Content</th></tr>
  </thead>
  <tbody>
    <tr><td align="left" valign="middle"><a href="docs/tool_system_design.md">Tool System</a></td><td align="left" valign="middle">Tool definitions, registration, schemas, execution and MCP integration</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_discovery_design.md">Tool Discovery</a></td><td align="left" valign="middle">BM25L candidate retrieval, LLM selection, loading and execution guards</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_retrieval_design.md">Tool Retrieval</a></td><td align="left" valign="middle">Retrieval text construction and BM25L design</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_discovery_implementation_report.md">Tool Discovery Implementation Report</a></td><td align="left" valign="middle">Discovery implementation and integration</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_retrieval_bm25_report.md">BM25L Retrieval Evaluation</a></td><td align="left" valign="middle">Offline metrics, per-task results and evaluation limitations</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/memory_system_design.md">Memory System</a></td><td align="left" valign="middle">Memory format, storage interfaces and tool contracts</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/context_system_design.md">Context System</a></td><td align="left" valign="middle">History archive, budgets and L1/L2/L3 compression</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/agent_loop_design.md">Agent Loop</a></td><td align="left" valign="middle">Execution, verification, repair, permissions and deadlines</td></tr>
    <tr><td align="left" valign="middle"><a href="docs/tool_catalog.md">Python Tool Catalog</a></td><td align="left" valign="middle">Automatically generated Python tool list</td></tr>
  </tbody>
</table>

</details>

Development and maintenance conventions: [AGENTS.md](AGENTS.md).

## Third-Party Sources and Licensing

This project extends PLE Minimal Agent and retains original copyright notices in baseline files. BM25L is adapted from deepset Haystack. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [Apache License 2.0](LICENSES/Apache-2.0.txt) for third-party attribution and licensing information.
