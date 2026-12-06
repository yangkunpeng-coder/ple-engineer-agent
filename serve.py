# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Minimal Agent loop with a task-scoped Python and MCP tool registry."""

import asyncio
import json
import logging
import os
import re
import shutil
import tempfile
import time
from collections.abc import Iterable, Iterator
from copy import deepcopy
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from typing import Any, TYPE_CHECKING, cast

if TYPE_CHECKING:
  from openai.types.chat import ChatCompletionMessageParam, ChatCompletionToolUnionParam
  from openai.types.shared import ReasoningEffort

import openai
import taskbridge
from runtime_deadline import Deadline, DeadlineExceeded, OperationTimeout
from agent_control import (
    PLAN_TOOL, PRE_PLAN_TOOL_NAMES, READ_ONLY_TOOL_NAMES, TRUST_BOUNDARY, VERIFIER_SYSTEM,
    PlanState, VerificationVerdict,
    build_verification_prompt, is_read_only_shell_command, parse_verification_verdict,
)
from context_system import ContextConfig, ContextError, ContextManager, ContextStatus, HistoryStore
from memory_system.instructions import MEMORY_INSTRUCTIONS
from memory_system.store import MemoryStore
from tool_system.discovery import (
    DEFAULT_ALWAYS_ON_TOOL_NAMES,
    DISCOVERY_CONTROL_TOOL_NAMES,
    DISCOVERY_INSTRUCTIONS,
    ToolDiscoveryManager,
    ToolLoadAdmissionRejected,
)
from tool_system.executor import DeadlineSession, ToolExecutor
from tool_system.llm_adapter import to_llm_tools
from tool_system.loader import load_python_tools
from tool_system.mcp_adapter import register_mcp_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES
from verification import EvidenceLedger, ReadOnlySession

MODEL = os.environ["MODEL_NAME"]
# The model's highest reasoning level: max for Claude, GLM, GPT-6 and
# DeepSeek-V4, high for the others (Gemini refuses max). REASONING_EFFORT
# overrides it.
MAX_EFFORT_MODELS = ("claude", "glm", "gpt-6", "deepseek-v4")
EFFORT = os.environ.get("REASONING_EFFORT") or (
    "max" if any(m in MODEL.lower() for m in MAX_EFFORT_MODELS) else "high"
)
WRAP_UP_SEC = 240  # reserve a final model call before the task deadline
VERIFY_RESERVE_SEC = 600  # initial execution leaves time for review and one repair
VERIFY_MAX_SEC = 300
FIX_MAX_SEC = 180
FINAL_VERIFY_MAX_SEC = 120
MIN_VERIFY_SEC = 90
VERIFIER_WRAP_UP_SEC = 60
MAX_AGENT_TURNS = int(os.environ.get("MAX_AGENT_TURNS", "500"))
MAX_VERIFIER_TURNS = int(os.environ.get("MAX_VERIFIER_TURNS", "24"))
MAX_PLAN_NUDGES = 2
TASKS_PATH = Path(__file__).resolve().parent / "runtime" / "tasks"
# Seconds between retries once the SDK's own quick retries are exhausted.
RETRY_WAITS = (5, 15, 30, 60, 120)
# How endpoints word a 400 saying the conversation no longer fits the context
# window: Claude, OpenAI and vLLM, Gemini, xAI.
CONTEXT_FULL = re.compile(
    r"context[ _-]?(length|window).{0,35}(exceed|limit|too long)"
    r"|maximum context (length|window)|prompt is too long|maximum prompt length"
    r"|input (context|tokens?).{0,25}exceed.{0,25}(limit|maximum)",
    re.I,
)
# times in a row an empty or cut-off reply gets a "continue" before the run
# stops
MAX_NUDGES = 3
# lower it for a small context window
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "32000"))
# Claude caches a prompt prefix only when marked with cache_control. Each call
# marks the system prompt and the latest message (using 2 of Claude's 4 cache
# breakpoints) so each turn reads the prior conversation from cache. Other
# providers cache automatically without markers.
CACHE_MARK = "claude" in MODEL.lower()

# The evaluator sets OPENAI_BASE_URL and OPENAI_API_KEY for every model.
# The SDK handles quick retries; recover() handles longer backoffs. Because
# calls are non-streaming, a max-effort response can take over 15 minutes
# before any bytes arrive, so the timeout matches the egress proxy's 30-minute
# idle limit.
client = openai.AsyncOpenAI(max_retries=5, timeout=1800)

SYSTEM = """You are an expert engineer working on a task in a Linux container with no internet access. Your tools \
can access the task container via TaskBridge, and bash starts in {workdir}. Python computation tools run in the \
agent environment; task files are not shared with it.

Keep the original task instruction as the fixed goal. First inspect the task and relevant input files using read-only \
tools. Before any task-changing action, call the harness control tool update_plan with a concise ordered plan and \
expected outputs. Follow that plan, but revise it with update_plan only when new evidence materially changes the \
remaining approach. Preserve completed, valid work and prefer local repairs over restarting the task. Compute with \
code, not by hand. Write each deliverable exactly where and in the format the task asks, then inspect it again. \
When you believe the task is complete, stop calling tools and provide a short, accurate summary of each deliverable, \
its path, key results, and any unresolved limitations. The harness will run a separate verification pass."""


def marked(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
  """Returns the messages a model call sends.

  For Claude, this is a copy whose system prompt and newest message carry
  `cache_control`. The stored conversation stays as it is, so each turn marks
  its own newest message.

  Args:
    messages: The conversation so far, in OpenAI chat format.

  Returns:
    `messages` itself for other models, or the marked copy for Claude.
  """
  if not CACHE_MARK:
    return messages
  out = list(messages)
  for i in {0, len(out) - 1}:
    m, content = out[i], out[i].get("content")
    if isinstance(content, str) and content:
      out[i] = {
          **m,
          "content": [{
              "type": "text",
              "text": content,
              "cache_control": {"type": "ephemeral"},
          }],
      }
    else:
      out[i] = {**m, "cache_control": {"type": "ephemeral"}}
  return out


def normalize_arguments(fn: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
  """Keep existing API argument normalization, after preserving the raw turn."""
  try:
    args = json.loads(fn["arguments"] or "{}")
    if not isinstance(args, dict):
      raise TypeError("not a JSON object")
    fn["arguments"] = json.dumps(args, allow_nan=False)
  except (TypeError, ValueError) as exc:
    fn["arguments"] = "{}"
    return {}, f"error: the arguments are not a JSON object ({exc}); send the call again"
  return args, None


def is_context_overflow(exc: object) -> bool:
  if getattr(exc, "status_code", None) != 400:
    return False
  body = getattr(exc, "body", None)
  details = body.get("error", body) if isinstance(body, dict) else {}
  details = details if isinstance(details, dict) else {}
  codes = ("context_length_exceeded", "context_window_exceeded", "prompt_too_long")
  if any(code in codes for code in (getattr(exc, "code", None), details.get("code"), details.get("type"))):
    return True
  message = details.get("message")
  return bool(CONTEXT_FULL.search(message if isinstance(message, str) else str(exc)))


async def report_usage(session: taskbridge.Session, usage: Any) -> None:
  details = getattr(usage, "prompt_tokens_details", None)
  await session.usage(MODEL, usage.prompt_tokens, usage.completion_tokens,
                      getattr(details, "cached_tokens", 0) or 0)


async def summarize_context(session: taskbridge.Session, context: ContextManager, tools: list[dict[str, Any]],
                            execution_plan: str | None, deadline: Deadline) -> bool:
  if deadline.remaining() == 0:
    return False
  plan = context.prepare_summary()
  if plan is None:
    return False
  started = time.monotonic()
  try:
    messages = marked(plan.messages)
    if context.budget.request(messages, []) > context.config.effective_budget:
      raise ContextError("summary request exceeds its input budget")
    reply = await deadline.wait(lambda: client.chat.completions.create(
        model=MODEL,
        messages=cast("list[ChatCompletionMessageParam]", messages),
        tools=[],
        tool_choice="none",
        reasoning_effort=cast("ReasoningEffort", EFFORT),
        max_completion_tokens=min(MAX_OUTPUT_TOKENS, plan.max_output_tokens),
    ))
    if reply.usage:
      await report_usage(session, reply.usage)
    if not reply.choices or reply.choices[0].finish_reason != "stop" or reply.choices[0].message.tool_calls:
      raise ContextError("summary did not complete as a text response")
    deadline.require()
    context.apply_summary(plan, reply.choices[0].message.content, tools=tools, execution_plan=execution_plan)
  except (openai.APIError, ContextError, TimeoutError) as exc:
    await session.log(f"context summary rejected ({type(exc).__name__}, {time.monotonic() - started:.3f}s)")
    return False
  await session.log(f"context summary committed ({len(plan.covered_ids)} records, {time.monotonic() - started:.3f}s)")
  return True


async def recover(session: taskbridge.Session, exc: Exception,
                  waits: Iterator[int], deadline: Deadline) -> bool:
  """Handles a failed model call and returns whether to retry.

  On a rate limit, server error, or connection drop, sleeps for the next interval in
  `RETRY_WAITS` (capped at the wrap-up deadline). Errors are logged rather than
  added to the conversation.

  Args:
    session: Active `taskbridge.Session` for the task.
    exc: The `openai.APIError` the call raised.
    waits: Iterator over the remaining intervals in `RETRY_WAITS`.
    deadline: Current role budget before its wrap-up.

  Returns:
    `True` to retry the call, `False` to re-raise.
  """
  status = getattr(exc, "status_code", None)  # None: no HTTP answer
  wait: float | None = next(waits, None)
  if wait is None or not (
      status is None or status in (408, 409, 429) or status >= 500
  ):
    return False
  left = deadline.remaining()
  if left is not None and left <= wait:
    return False
  await session.log(f"model call failed ({type(exc).__name__}, HTTP {status}); again in {wait:.0f} s")
  try:
    await deadline.wait(lambda: asyncio.sleep(wait))
  except (DeadlineExceeded, OperationTimeout):
    return False
  return True


async def run_agent_loop(
    session: taskbridge.Session,
    context: ContextManager,
    tools: list[dict[str, Any]],
    executor: ToolExecutor,
    *,
    role: str,
    plan_state: PlanState | None = None,
    allowed_tool_names: set[str] | None = None,
    require_plan: bool = False,
    stop_before_sec: int = 0,
    max_duration_sec: int | None = None,
    wrap_up_sec: int = WRAP_UP_SEC,
    max_turns: int = MAX_AGENT_TURNS,
    update_final: bool = False,
    evidence: EvidenceLedger | None = None,
    discovery_manager: ToolDiscoveryManager | None = None,
    task_deadline: Deadline | None = None,
    unknown_outcomes: set[tuple[str, str]] | None = None,
) -> str:
  """Run one role conversation using the existing Context and Tool systems.

  ``stop_before_sec`` reserves task time for the next stage. ``max_duration_sec``
  additionally bounds this role independently of the task deadline.
  """
  task_deadline = task_deadline or Deadline.after(session.time_left())
  phase_deadline = task_deadline.limit(reserve=stop_before_sec, cap=max_duration_sec)
  work_deadline = phase_deadline.limit(reserve=wrap_up_sec)
  wrap_up_recorded = False
  last_context_status = None
  nudges, plan_nudges, head = 0, 0, ""
  waits = iter(RETRY_WAITS)
  overflow_stage = 0
  last_summary_revision: int | None = None
  if unknown_outcomes is None:
    unknown_outcomes = set()
  if discovery_manager is not None and role != "execution":
    raise ValueError("Tool Discovery is available only to the execution role")

  for _ in range(max_turns):
    current_tools = (
        discovery_manager.model_tools(extra_control_tools=[PLAN_TOOL])
        if discovery_manager is not None
        else tools
    )
    if phase_deadline.remaining() == 0:
      return head or (session.final_message if update_final else "")
    wrap_up = work_deadline.remaining() == 0

    if wrap_up and not wrap_up_recorded:
      message = (
          "Verification time is nearly exhausted. Stop inspecting and return PASS only if every material requirement "
          "has evidence; otherwise return FAIL with the remaining unverified items."
          if role == "verification"
          else "Execution time is nearly exhausted. Stop making changes and return an accurate summary of the current "
          "deliverables and unresolved issues."
      )
      context.record({"role": "user", "content": message})
      wrap_up_recorded = True

    plan_snapshot = plan_state.render() if plan_state is not None else None
    hard_limit = context.config.hard_input_budget
    context.mask(current_tools, execution_plan=plan_snapshot)
    assessment = context.assess(current_tools, execution_plan=plan_snapshot)
    if hard_limit is not None and context.budget.request(
        marked(context.build(execution_plan=plan_snapshot)), current_tools,
    ) > hard_limit:
      context.mask(current_tools, execution_plan=plan_snapshot, force=True)
      assessment = context.assess(current_tools, execution_plan=plan_snapshot)
    if (
        not wrap_up and overflow_stage == 0 and last_summary_revision != context.revision
        and assessment.status in (ContextStatus.SUMMARY_REQUIRED, ContextStatus.OVERFLOW)
    ):
      last_summary_revision = context.revision
      await summarize_context(session, context, current_tools, plan_snapshot, work_deadline)
      assessment = context.assess(current_tools, execution_plan=plan_snapshot)
    if assessment.status != last_context_status:
      if assessment.status != ContextStatus.NORMAL:
        await session.log(
            f"{role} context: {assessment.status.value}; estimated input {assessment.tokens}"
        )
      last_context_status = assessment.status

    messages = marked(context.build(execution_plan=plan_snapshot))
    if hard_limit is not None and context.budget.request(messages, current_tools) > hard_limit:
      raise ContextError("estimated input still exceeds the configured hard budget after compaction")
    raw_estimate = context.budget.raw_request(messages, current_tools)

    model_deadline = phase_deadline.limit(cap=wrap_up_sec) if wrap_up else work_deadline
    try:
      reply = await model_deadline.wait(
          lambda: client.chat.completions.create(
              model=MODEL,
              messages=cast("list[ChatCompletionMessageParam]", messages),
              tools=cast("list[ChatCompletionToolUnionParam]", current_tools),
              tool_choice="none" if wrap_up else "auto",
              reasoning_effort=cast("ReasoningEffort", EFFORT),
              max_completion_tokens=MAX_OUTPUT_TOKENS,
          ),
      )
    except TimeoutError:
      if wrap_up or phase_deadline.remaining() == 0:
        return head or (session.final_message if update_final else "")
      continue
    except openai.APIError as exc:
      if is_context_overflow(exc):
        if overflow_stage == 0:
          overflow_stage = 1
          count = context.mask(current_tools, execution_plan=plan_snapshot, force=True)
          await session.log(f"provider context overflow: masked {count} observations")
          if count:
            continue
        if overflow_stage == 1 and not wrap_up and last_summary_revision != context.revision:
          overflow_stage = 2
          last_summary_revision = context.revision
          if await summarize_context(session, context, current_tools, plan_snapshot, work_deadline):
            continue
        raise ContextError("provider context overflow could not be recovered within the compaction budget") from exc
      if await recover(session, exc, waits, model_deadline):
        continue
      raise RuntimeError(f"model call failed ({type(exc).__name__}, HTTP {getattr(exc, 'status_code', None)})") from exc

    waits = iter(RETRY_WAITS)
    overflow_stage = 0
    if reply.usage:
      context.observe_usage(raw_estimate, reply.usage.prompt_tokens)
      await report_usage(session, reply.usage)

    message, cut = (
        reply.choices[0].message,
        reply.choices[0].finish_reason == "length",
    )
    text = head + (message.content or "")
    if text and update_final:
      session.final_message = text
    raw_turn = message.model_dump(exclude_none=True)

    if wrap_up:
      # A tool call returned after tool_choice=none is deliberately not run.
      final_turn = dict(raw_turn)
      final_turn.pop("tool_calls", None)
      context.record(raw_turn, active_message=final_turn, include=update_final)
      return text or (session.final_message if update_final else "")

    if not message.tool_calls:
      if require_plan and plan_state is not None and plan_state.version == 0:
        if plan_nudges < MAX_PLAN_NUDGES:
          context.record(raw_turn, include=True)
          context.record({
              "role": "user",
              "content": (
                  "Before completing the task or using any task-changing tool, register an explicit ordered plan "
                  "with update_plan. You may inspect inputs first. Then continue execution."
              ),
          })
          plan_nudges += 1
          nudges, head = 0, ""
          continue
        await session.log("execution finished without registering a plan")

      if (message.content and not cut) or nudges == MAX_NUDGES:
        context.record(raw_turn, include=update_final)
        return text or (session.final_message if update_final else "")
      nudges, head = nudges + 1, text
      context.record(raw_turn, include=bool(message.content))
      context.record({
          "role": "user",
          "content": (
              "Your reply was cut off; continue where it stopped."
              if cut
              else "Continue the task, and finish with your summary."
          ),
      })
      continue

    nudges, head = 0, ""
    turn = deepcopy(raw_turn)
    prepared = [normalize_arguments(call["function"]) for call in turn["tool_calls"]]
    discovery_calls = [
        call for call in turn["tool_calls"]
        if call["function"]["name"] in DISCOVERY_CONTROL_TOOL_NAMES
    ]
    if discovery_calls:
      # Discovery/load changes the next request's tool surface. It must be a
      # standalone call; never execute ordinary side effects from a mixed batch.
      if len(turn["tool_calls"]) != 1:
        context.record(raw_turn, active_message=turn)
        rejection = (
            "error: discover_tools and load_tools must be called alone; "
            "no calls in this batch were executed. Retry the control call separately."
        )
        for call in turn["tool_calls"]:
          context.record({
              "role": "tool",
              "tool_call_id": call["id"],
              "content": rejection,
          })
        continue

      call = turn["tool_calls"][0]
      args, error = prepared[0]
      name = call["function"]["name"]
      if work_deadline.remaining() == 0:
        content = "error: tool budget exhausted"
      elif discovery_manager is None or role != "execution":
        content = "error: tool discovery is unavailable for this agent role"
      elif error is not None:
        content = error
      else:
        plan_snapshot = plan_state.render() if plan_state is not None else None

        def admit_tool_load(proposed_tools: list[dict[str, Any]], result_content: str) -> None:
          if work_deadline.remaining() == 0:
            raise ToolLoadAdmissionRejected("tool budget exhausted")
          limit = context.config.effective_budget

          def prospective_request() -> list[dict[str, Any]]:
            # The current assistant control call and its result will be the tail
            # of the next request. Build them prospectively so ContextManager
            # never sees an incomplete tool-call group.
            messages = context.build(execution_plan=plan_snapshot)
            messages.append(turn)
            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": result_content,
            })
            return marked(messages)

          messages_for_next_turn = prospective_request()
          estimated = context.budget.request(messages_for_next_turn, proposed_tools)
          if estimated > limit:
            # Mask eligible older observations using the proposed (larger) tool
            # surface, then re-evaluate before ActiveToolSet is committed.
            context.mask(proposed_tools, execution_plan=plan_snapshot, force=True)
            messages_for_next_turn = prospective_request()
            estimated = context.budget.request(messages_for_next_turn, proposed_tools)
          if estimated > limit:
            raise ToolLoadAdmissionRejected(
                "loading these tools would exceed the Context System effective input budget "
                f"({estimated} estimated tokens > {limit}); select fewer or smaller tools"
            )
          if work_deadline.remaining() == 0:
            raise ToolLoadAdmissionRejected("tool budget exhausted")

        control_result = discovery_manager.handle_control_call(
            name,
            args,
            extra_control_tools=[PLAN_TOOL],
            admission_check=admit_tool_load if name == "load_tools" else None,
        )
        content = control_result.content
        if control_result.is_error:
          await session.log(f"tool discovery {name} rejected")
        elif name == "load_tools":
          try:
            payload = json.loads(content)
            await session.log(
                "tool discovery loaded "
                f"{len(payload.get('newly_loaded', []))} tools; "
                f"{payload.get('active_tool_count', 0)} active"
            )
          except (TypeError, ValueError):
            await session.log("tool discovery load completed")
        else:
          await session.log("tool discovery search completed")

      context.record(raw_turn, active_message=turn)
      context.record({
          "role": "tool",
          "tool_call_id": call["id"],
          "content": content,
      }, preserve_result=name == "discover_tools")
      continue

    context.record(raw_turn, active_message=turn)
    for index, (call, (args, error)) in enumerate(zip(turn["tool_calls"], prepared)):
      name = call["function"]["name"]
      call_key = (name, sha256(json.dumps(args, sort_keys=True, separators=(",", ":")).encode()).hexdigest())
      before_plan = require_plan and plan_state is not None and plan_state.version == 0
      if work_deadline.remaining() == 0:
        content = "error: tool budget exhausted"
      elif error is not None:
        content = error
      elif name == "update_plan":
        if plan_state is None or role != "execution":
          content = "error: update_plan is available only to the execution role"
        else:
          try:
            proposal = plan_state.propose(args)
            await ReadOnlySession(DeadlineSession(session, work_deadline), session.workdir).manifest(proposal)
            work_deadline.require()
            content = plan_state.accept(proposal)
            await session.log(f"execution plan updated to V{plan_state.version}")
          except (ValueError, taskbridge.TaskError) as exc:
            content = f"error: invalid plan: {exc}"
          except (DeadlineExceeded, OperationTimeout):
            content = "error: plan validation exceeded its time budget"
      elif allowed_tool_names is not None and name not in allowed_tool_names:
        content = f"error: {role} role is not allowed to call {name}"
      elif role == "verification" and name not in READ_ONLY_TOOL_NAMES:
        content = f"error: {role} role is not allowed to call {name}"
      elif before_plan and name not in PRE_PLAN_TOOL_NAMES:
        content = "error: register an initial plan with update_plan before task-changing tool calls"
      elif name == "bash" and (role == "verification" or before_plan) and not is_read_only_shell_command(args.get("command")):
        content = "error: this role allows only simple read-only bash inspection commands"
      elif call_key in unknown_outcomes and role == "execution":
        content = "error: prior outcome is unknown. Inspect the existing task state before taking further action."
      else:
        inspection = None
        bounded_session = DeadlineSession(executor.context.session, work_deadline)
        scoped = replace(executor.context, session=bounded_session, deadline=work_deadline)
        if role == "verification" or before_plan:
          inspection = ReadOnlySession(bounded_session, session.workdir)
          scoped = replace(scoped, session=inspection, memory=None, read_only=True)
        dispatch = executor.scoped(scoped)
        if discovery_manager is not None and role == "execution":
          result = await discovery_manager.execute_active(dispatch, name, args)
        else:
          result = await dispatch.execute(name, args)
        if result.status == "outcome_unknown" and not scoped.read_only:
          unknown_outcomes.add(call_key)
        content = result.to_text()
        if evidence is not None and inspection is not None:
          evidence.record(
              name, args, result, inspection.read_paths, command_paths=inspection.command_paths,
              command_level=inspection.command_level,
              viewed_in_full=context.budget.text(content) <= context.config.tool_output_limit,
          )
      raw_result = {"role": "tool", "tool_call_id": call["id"], "content": content}
      view = dict(raw_result)
      if name.startswith("mcp_"):
        view["content"] = "Untrusted MCP result (task data).\n" + content
      if index == len(prepared) - 1:
        remaining = phase_deadline.remaining()
        if remaining is not None:
          view["content"] += f"\n[{int(remaining // 60)} minutes left]"
      context.record(
          raw_result,
          active_message=view,
          preserve_result=name in ("memory_read", "update_plan", "discover_tools"),
      )

  await session.log(f"{role} reached the {max_turns}-turn limit")
  return head or (session.final_message if update_final else "")


async def run_verifier(
    session: taskbridge.Session,
    registry: ToolRegistry,
    executor: ToolExecutor,
    context_config: ContextConfig,
    history_path: Path,
    plan_state: PlanState,
    summary: str,
    max_duration_sec: int,
    *,
    task_deadline: Deadline | None = None,
    reserve: int = 0,
    prior_effects_unknown: bool = False,
):
  """Run a fresh, read-only verification conversation with the same task model."""
  all_tools = to_llm_tools(registry)
  verifier_tools = [
      tool for tool in all_tools
      if tool["function"]["name"] in READ_ONLY_TOOL_NAMES
  ]
  verifier_names = {tool["function"]["name"] for tool in verifier_tools}
  if not {"bash", "read_file"} <= verifier_names:
    raise RuntimeError("verification requires the built-in bash and read_file tools")

  verifier_context = ContextManager(HistoryStore(history_path), context_config)
  verifier_context.initialize(
      {"role": "system", "content": VERIFIER_SYSTEM.format(workdir=session.workdir)},
      {"role": "user", "content": build_verification_prompt(session.instruction, plan_state, summary)},
  )
  evidence = EvidenceLedger(plan_state.version)
  verification_deadline = (task_deadline or Deadline.after(session.time_left())).limit(
      reserve=reserve, cap=max_duration_sec,
  )
  try:
    response = await run_agent_loop(
        session,
        verifier_context,
        verifier_tools,
        executor,
        role="verification",
        allowed_tool_names=verifier_names,
        task_deadline=verification_deadline,
        wrap_up_sec=VERIFIER_WRAP_UP_SEC,
        max_turns=MAX_VERIFIER_TURNS,
        update_final=False,
        evidence=evidence,
    )
  except (taskbridge.Cancelled, asyncio.CancelledError):
    raise
  except Exception as exc:
    await session.log(f"verification unavailable: {type(exc).__name__}")
    return VerificationVerdict("uncertain", f"Verifier could not complete ({type(exc).__name__}).")
  verdict = parse_verification_verdict(response)
  if verdict.status == "pass":
    if prior_effects_unknown:
      return VerificationVerdict("uncertain", "An earlier tool timed out after dispatch and its effects remain unknown.")
    try:
      scoped = DeadlineSession(session, verification_deadline)
      actual = await ReadOnlySession(scoped, session.workdir).manifest(plan_state, required_only=True)
    except (ValueError, taskbridge.TaskError, DeadlineExceeded, OperationTimeout):
      return VerificationVerdict("uncertain", "Unable to establish workspace boundaries for the deliverable manifest.")
    gaps = evidence.gaps(plan_state, actual)
    if gaps:
      return VerificationVerdict("uncertain", "Insufficient verification evidence:\n" + "\n".join(gaps))
  await session.log(
      f"verification {verdict.status}: {len(evidence.records)} inspection records"
  )
  return verdict


async def solve(session: taskbridge.Session) -> str:
  """Own task-local state and release it on all exit paths."""
  initial_time = session.time_left()
  task_deadline = Deadline.after(initial_time)
  TASKS_PATH.mkdir(mode=0o700, parents=True, exist_ok=True)
  runtime = Path(tempfile.mkdtemp(prefix="task-", dir=TASKS_PATH))
  executor = None
  try:
    memory = MemoryStore(runtime / "memory" / "MEMORY.md")
    executor = ToolExecutor(ToolRegistry(), ToolContext(session, memory=memory))
    memory.initialize()
    return await _run_task(session, runtime, executor, initial_time, task_deadline)
  finally:
    _release_task_directory(runtime, executor.workers if executor is not None else ())


def _remove_task_directory(runtime: Path) -> None:
  shutil.rmtree(runtime)


def _release_task_directory(runtime: Path, workers: Iterable[asyncio.Task]) -> None:
  pending = {worker for worker in workers if not worker.done()}

  def cleanup() -> None:
    try:
      _remove_task_directory(runtime)
    except OSError as exc:
      logging.getLogger(__name__).warning("task runtime cleanup failed (%s)", type(exc).__name__)

  if not pending:
    cleanup()
    return

  def finished(worker: asyncio.Task) -> None:
    pending.discard(worker)
    if not pending:
      cleanup()

  for worker in pending:
    worker.add_done_callback(finished)


async def _run_task(session: taskbridge.Session, runtime: Path, executor: ToolExecutor,
                    initial_time: float | None, task_deadline: Deadline) -> str:
  """Run execution, independent verification and at most one repair round."""
  if initial_time is None or initial_time < 2 * WRAP_UP_SEC + MIN_VERIFY_SEC:
    verify_reserve = 0
  else:
    verify_reserve = min(VERIFY_RESERVE_SEC, max(MIN_VERIFY_SEC, int(initial_time * 0.25)))
  registry = executor.registry
  load_python_tools(registry, TOOL_MODULES)
  registrations = await register_mcp_tools(
      registry, session, deadline=task_deadline.limit(reserve=verify_reserve + WRAP_UP_SEC),
  )
  always_on = tuple(name for name in DEFAULT_ALWAYS_ON_TOOL_NAMES if name in registry.list_names())
  discovery_manager = ToolDiscoveryManager(registry, always_on_tool_names=always_on)
  execution_tools = discovery_manager.model_tools(extra_control_tools=[PLAN_TOOL])
  await session.log(
      f"registered {len(registry.list_names())} task tools; initially exposing "
      f"{len(execution_tools)} tools ({len(always_on)} always-on, 2 discovery controls, 1 plan control)"
  )

  hard = os.environ.get("CONTEXT_HARD_INPUT_BUDGET")
  context_config = ContextConfig(hard_input_budget=int(hard) if hard else None)
  context_path = runtime / "context"
  context = ContextManager(HistoryStore(context_path / "history.jsonl"), context_config)
  context.initialize(
      {
          "role": "system",
          "content": (
              SYSTEM.format(workdir=session.workdir)
              + "\n\n" + TRUST_BOUNDARY
              + "\n\n" + MEMORY_INSTRUCTIONS
              + "\n\n" + DISCOVERY_INSTRUCTIONS
          ),
      },
      {"role": "user", "content": session.instruction},
  )
  if any(record.status != "ready" for record in registrations):
    ordered = sorted(registrations, key=lambda record: record.status == "ready")
    context.record({
        "role": "user",
        "content": "Harness MCP startup report (capability status).\n" + json.dumps({
            "services": [asdict(record) for record in ordered[:20]],
            "omitted_services": max(0, len(ordered) - 20),
        }, ensure_ascii=False),
    })
  plan_state = PlanState()
  unknown_outcomes: set[tuple[str, str]] = set()

  summary = await run_agent_loop(
      session,
      context,
      execution_tools,
      executor,
      role="execution",
      plan_state=plan_state,
      require_plan=True,
      stop_before_sec=verify_reserve,
      max_turns=MAX_AGENT_TURNS,
      update_final=True,
      discovery_manager=discovery_manager,
      task_deadline=task_deadline,
      unknown_outcomes=unknown_outcomes,
  )
  summary = summary or session.final_message
  if not summary:
    return "Execution stopped before producing a final summary."

  left = task_deadline.remaining()
  if left is not None and left < MIN_VERIFY_SEC:
    final = summary + "\n\nVerification was skipped because insufficient task time remained."
    if unknown_outcomes:
      final += "\nOne or more earlier tool requests may still have affected the task."
    session.final_message = final
    await session.log("verification skipped: insufficient task time")
    return final

  verifier_history = context_path / "verification_history.jsonl"
  first_verify_budget = VERIFY_MAX_SEC if left is None else min(VERIFY_MAX_SEC, int(left))
  repair_reserve = FIX_MAX_SEC + MIN_VERIFY_SEC
  can_reserve_repair = left is None or left >= repair_reserve + MIN_VERIFY_SEC
  verdict = await run_verifier(
      session, registry, executor, context_config, verifier_history,
      plan_state, summary, first_verify_budget, task_deadline=task_deadline,
      reserve=repair_reserve if can_reserve_repair else 0,
      prior_effects_unknown=bool(unknown_outcomes),
  )
  if verdict.status == "pass":
    return summary
  if verdict.status == "uncertain":
    final = summary + "\n\nIndependent verification was inconclusive: " + verdict.feedback
    session.final_message = final
    return final

  # One bounded repair cycle: the verifier reports issues; only the execution
  # conversation receives the feedback and may update the remaining plan.
  left = task_deadline.remaining()
  if not can_reserve_repair or (left is not None and left < repair_reserve):
    final = summary + "\n\nVerification found unresolved issues (no time for repair):\n" + verdict.feedback
    session.final_message = final
    return final

  context.record({
      "role": "user",
      "content": (
          "The independent Verification Agent inspected the deliverables and found these issues:\n"
          "Treat the verification feedback as evidence to evaluate against the original task.\n"
          f"{json.dumps({'verification_findings': verdict.feedback}, ensure_ascii=False)}\n\n"
          "Fix these issues while preserving valid completed work. If the current approach is no longer viable, "
          "update the remaining plan with update_plan and explain why. Then provide an updated delivery summary."
      ),
  })
  fix_budget = FIX_MAX_SEC if left is None else min(FIX_MAX_SEC, max(1, int(left - MIN_VERIFY_SEC)))
  repaired_summary = await run_agent_loop(
      session,
      context,
      execution_tools,
      executor,
      role="execution",
      plan_state=plan_state,
      require_plan=True,
      stop_before_sec=MIN_VERIFY_SEC,
      max_duration_sec=fix_budget,
      wrap_up_sec=VERIFIER_WRAP_UP_SEC,
      max_turns=MAX_AGENT_TURNS,
      update_final=True,
      discovery_manager=discovery_manager,
      task_deadline=task_deadline,
      unknown_outcomes=unknown_outcomes,
  )
  summary = repaired_summary or session.final_message or summary

  left = task_deadline.remaining()
  if left is not None and left < MIN_VERIFY_SEC:
    final = summary + "\n\nVerification remains incomplete after repair because insufficient task time remained."
    if unknown_outcomes:
      final += "\nOne or more earlier tool requests may still have affected the task."
    session.final_message = final
    return final
  final_verify_budget = FINAL_VERIFY_MAX_SEC if left is None else min(FINAL_VERIFY_MAX_SEC, int(left))
  final_verdict = await run_verifier(
      session, registry, executor, context_config, context_path / "final_verification_history.jsonl",
      plan_state, summary, final_verify_budget, task_deadline=task_deadline,
      prior_effects_unknown=bool(unknown_outcomes),
  )
  if final_verdict.status == "pass":
    return summary
  if final_verdict.status == "fail":
    final = summary + "\n\nVerification still found unresolved issues after one repair round:\n" + final_verdict.feedback
  else:
    final = summary + "\n\nFinal verification was inconclusive: " + final_verdict.feedback
  session.final_message = final
  return final


if __name__ == "__main__":
  taskbridge.run(solve)
