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
import os
import re
import time
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any, TYPE_CHECKING, cast

if TYPE_CHECKING:
  from openai.types.chat import ChatCompletionMessageParam, ChatCompletionToolUnionParam
  from openai.types.shared import ReasoningEffort

import openai
import taskbridge
from agent_control import (
    FILE_INSPECTION_TOOL_NAMES, PLAN_TOOL, READ_ONLY_TOOL_NAMES, VERIFIER_SYSTEM,
    PlanState, VerificationVerdict,
    build_verification_prompt, is_read_only_shell_command, parse_verification_verdict,
)
from context_system import ContextConfig, ContextError, ContextManager, ContextStatus, HistoryStore
from memory_system.instructions import MEMORY_INSTRUCTIONS
from memory_system.store import MemoryStore
from tool_system.executor import ToolExecutor
from tool_system.llm_adapter import to_llm_tools
from tool_system.loader import load_python_tools
from tool_system.mcp_adapter import register_mcp_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES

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
MEMORY_PATH = Path(__file__).resolve().parent / "runtime" / "memory" / "MEMORY.md"
# Seconds between retries once the SDK's own quick retries are exhausted.
RETRY_WAITS = (5, 15, 30, 60, 120)
# How endpoints word a 400 saying the conversation no longer fits the context
# window: Claude, OpenAI and vLLM, Gemini, xAI.
CONTEXT_FULL = re.compile(
    r"context.?(length|window)|prompt is too long|maximum prompt length"
    r"|exceed[^.]{0,40}(token|context)",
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


async def recover(session: taskbridge.Session, context: ContextManager, tools: list[dict[str, Any]], exc: Exception,
                  waits: Iterator[int], until: int, phase_deadline: float | None = None) -> bool:
  """Handles a failed model call and returns whether to retry.

  On a 400 context-overflow error, masks eligible older tool results. On a rate
  limit, server error, or connection drop, sleeps for the next interval in
  `RETRY_WAITS` (capped at the wrap-up deadline). Errors are logged rather than
  added to the conversation.

  Args:
    session: Active `taskbridge.Session` for the task.
    context: The task context manager.
    tools: Actual exposed tool definitions, counted in the input budget.
    exc: The `openai.APIError` the call raised.
    waits: Iterator over the remaining intervals in `RETRY_WAITS`.
    until: Remaining task-time threshold at which the wrap-up starts.
    phase_deadline: Optional monotonic deadline for the current role stage.

  Returns:
    `True` to retry the call, `False` to re-raise.
  """
  status = getattr(exc, "status_code", None)  # None: no HTTP answer
  if status == 400 and CONTEXT_FULL.search(str(exc)):
    count = context.mask(tools, force=True)
    await session.log(f"context full: masked {count} old tool results")
    return count > 0
  wait: float | None = next(waits, None)
  if wait is None or not (
      status is None or status in (408, 409, 429) or status >= 500
  ):
    return False
  limits: list[float] = []
  left = session.time_left()
  if left is not None:
    task_window = left - until
    if task_window <= 0:
      return False
    limits.append(task_window)
  if phase_deadline is not None:
    phase_window = phase_deadline - time.monotonic()
    if phase_window <= 0:
      return False
    limits.append(phase_window)
  if limits:
    wait = min(wait, *limits)
  await session.log(
      f"model call failed ({str(exc)[:200]}); again in {wait:.0f} s"
  )
  await asyncio.sleep(wait)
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
    activity: dict[str, int] | None = None,
) -> str:
  """Run one role conversation using the existing Context and Tool systems.

  ``stop_before_sec`` reserves task time for the next stage. ``max_duration_sec``
  additionally bounds this role independently of the task deadline.
  """
  phase_deadline = time.monotonic() + max_duration_sec if max_duration_sec is not None else None
  wrap_up_recorded = False
  last_context_status = None
  nudges, plan_nudges, head = 0, 0, ""
  waits = iter(RETRY_WAITS)

  for _ in range(max_turns):
    left = session.time_left()
    phase_left = max(0.0, phase_deadline - time.monotonic()) if phase_deadline is not None else None
    usable_values = []
    if left is not None:
      usable_values.append(max(0.0, left - stop_before_sec))
    if phase_left is not None:
      usable_values.append(phase_left)
    available = min(usable_values) if usable_values else None
    wrap_up = available is not None and available <= wrap_up_sec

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
    context.mask(tools, memory=plan_snapshot)
    assessment = context.assess(tools, memory=plan_snapshot)
    if assessment.status != last_context_status:
      if assessment.status != ContextStatus.NORMAL:
        await session.log(
            f"{role} context: {assessment.status.value}; estimated input {assessment.tokens}"
        )
      last_context_status = assessment.status

    messages = context.build(memory=plan_snapshot)
    hard_limit = context.config.hard_input_budget
    if hard_limit is not None and context.budget.request(messages, tools) > hard_limit:
      context.mask(tools, memory=plan_snapshot, force=True)
      messages = context.build(memory=plan_snapshot)
      if context.budget.request(messages, tools) > hard_limit:
        raise ContextError("estimated input exceeds configured hard budget; summary scheduling not installed")
    raw_estimate = context.budget.raw_request(messages, tools)

    if available is None:
      timeout = None
    elif wrap_up:
      timeout = min(float(wrap_up_sec), available)
    else:
      timeout = max(0.0, available - wrap_up_sec)
    if timeout is not None and timeout <= 0:
      return head or (session.final_message if update_final else "")

    try:
      reply = await asyncio.wait_for(
          client.chat.completions.create(
              model=MODEL,
              messages=cast("list[ChatCompletionMessageParam]", marked(messages)),
              tools=cast("list[ChatCompletionToolUnionParam]", tools),
              tool_choice="none" if wrap_up else "auto",
              reasoning_effort=cast("ReasoningEffort", EFFORT),
              max_completion_tokens=MAX_OUTPUT_TOKENS,
          ),
          timeout,
      )
    except TimeoutError:
      if wrap_up or (phase_deadline is not None and time.monotonic() >= phase_deadline):
        return head or (session.final_message if update_final else "")
      continue
    except openai.APIError as exc:
      if await recover(
          session, context, tools, exc, waits, stop_before_sec + wrap_up_sec, phase_deadline
      ):
        continue
      raise

    waits = iter(RETRY_WAITS)
    if reply.usage:
      context.observe_usage(raw_estimate, reply.usage.prompt_tokens)
      details = getattr(reply.usage, "prompt_tokens_details", None)
      await session.usage(
          MODEL,
          reply.usage.prompt_tokens,
          reply.usage.completion_tokens,
          getattr(details, "cached_tokens", 0) or 0,
      )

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
      context.record(final_turn, include=update_final)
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
    context.record(raw_turn, active_message=turn)
    for index, (call, (args, error)) in enumerate(zip(turn["tool_calls"], prepared)):
      name = call["function"]["name"]
      if error is not None:
        content = error
      elif name == "update_plan":
        if plan_state is None or role != "execution":
          content = "error: update_plan is available only to the execution role"
        else:
          try:
            content = plan_state.update(args)
            await session.log(f"execution plan updated to V{plan_state.version}: {plan_state.reason[:200]}")
          except ValueError as exc:
            content = f"error: invalid plan: {exc}"
      elif allowed_tool_names is not None and name not in allowed_tool_names:
        content = f"error: {role} role is not allowed to call {name}"
      elif require_plan and plan_state is not None and plan_state.version == 0 and name not in READ_ONLY_TOOL_NAMES:
        content = "error: register an initial plan with update_plan before task-changing tool calls"
      elif name == "bash" and (role == "verification" or (require_plan and plan_state is not None and plan_state.version == 0)) and not is_read_only_shell_command(args.get("command")):
        content = "error: this role allows only simple read-only bash inspection commands"
      else:
        result = await executor.execute(name, args)
        content = result.to_text()
        if activity is not None and result.ok:
          activity["tool_calls"] = activity.get("tool_calls", 0) + 1
          if name in FILE_INSPECTION_TOOL_NAMES:
            activity["file_inspections"] = activity.get("file_inspections", 0) + 1
          elif name == "bash" and content.startswith("exit code 0\n"):
            command = args.get("command", "").strip().split(maxsplit=1)
            if command and command[0].rsplit("/", 1)[-1] in {
                "cat", "head", "tail", "grep", "rg", "file", "stat", "pdftotext",
                "pdfinfo", "jq", "xxd", "strings", "od", "unzip", "zipinfo",
            }:
              activity["file_inspections"] = activity.get("file_inspections", 0) + 1
      raw_result = {"role": "tool", "tool_call_id": call["id"], "content": content}
      view = dict(raw_result)
      if index == len(prepared) - 1:
        remaining = session.time_left()
        if remaining is not None:
          view["content"] += f"\n[{int(max(0.0, remaining - stop_before_sec) // 60)} minutes left]"
      context.record(
          raw_result,
          active_message=view,
          preserve_result=name in ("memory_read", "update_plan"),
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
  activity = {"tool_calls": 0, "file_inspections": 0}
  try:
    response = await run_agent_loop(
        session,
        verifier_context,
        verifier_tools,
        executor,
        role="verification",
        allowed_tool_names=verifier_names,
        max_duration_sec=max_duration_sec,
        wrap_up_sec=VERIFIER_WRAP_UP_SEC,
        max_turns=MAX_VERIFIER_TURNS,
        update_final=False,
        activity=activity,
    )
  except (taskbridge.Cancelled, asyncio.CancelledError):
    raise
  except Exception as exc:
    await session.log(f"verification unavailable: {type(exc).__name__}")
    return VerificationVerdict("uncertain", f"Verifier could not complete ({type(exc).__name__}).")
  verdict = parse_verification_verdict(response)
  if verdict.status == "pass" and activity["file_inspections"] == 0:
    return VerificationVerdict(
        "uncertain",
        "Verifier returned PASS without inspecting any deliverable; the result is not accepted.",
    )
  await session.log(
      f"verification {verdict.status}: {activity['file_inspections']} file inspections; {verdict.feedback[:800]}"
  )
  return verdict


async def solve(session: taskbridge.Session) -> str:
  """Run the execution agent, then a separate verifier with one repair round."""
  registry = ToolRegistry()
  load_python_tools(registry, TOOL_MODULES)
  await register_mcp_tools(registry, session)
  memory = MemoryStore(MEMORY_PATH)
  memory.initialize()
  executor = ToolExecutor(registry, ToolContext(session, memory=memory))
  base_tools = to_llm_tools(registry)
  execution_tools = [*base_tools, PLAN_TOOL]
  await session.log(f"registered {len(base_tools)} task tools and 1 plan control tool")

  hard = os.environ.get("CONTEXT_HARD_INPUT_BUDGET")
  context_config = ContextConfig(hard_input_budget=int(hard) if hard else None)
  context_path = MEMORY_PATH.parent.parent / "context"
  context = ContextManager(HistoryStore(context_path / "history.jsonl"), context_config)
  context.initialize(
      {
          "role": "system",
          "content": SYSTEM.format(workdir=session.workdir) + "\n\n" + MEMORY_INSTRUCTIONS,
      },
      {"role": "user", "content": session.instruction},
  )
  plan_state = PlanState()

  initial_time = session.time_left()
  if initial_time is None or initial_time < 2 * WRAP_UP_SEC + MIN_VERIFY_SEC:
    verify_reserve = 0
  else:
    verify_reserve = min(VERIFY_RESERVE_SEC, max(MIN_VERIFY_SEC, int(initial_time * 0.25)))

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
  )
  summary = summary or session.final_message
  if not summary:
    return "Execution stopped before producing a final summary."

  left = session.time_left()
  if left is not None and left < MIN_VERIFY_SEC:
    final = summary + "\n\nVerification was skipped because insufficient task time remained."
    session.final_message = final
    await session.log("verification skipped: insufficient task time")
    return final

  verifier_history = context_path / "verification_history.jsonl"
  first_verify_budget = VERIFY_MAX_SEC if left is None else min(VERIFY_MAX_SEC, int(left))
  verdict = await run_verifier(
      session, registry, executor, context_config, verifier_history,
      plan_state, summary, first_verify_budget,
  )
  if verdict.status == "pass":
    return summary
  if verdict.status == "uncertain":
    final = summary + "\n\nIndependent verification was inconclusive: " + verdict.feedback
    session.final_message = final
    return final

  # One bounded repair cycle: the verifier reports issues; only the execution
  # conversation receives the feedback and may update the remaining plan.
  left = session.time_left()
  if left is not None and left < FIX_MAX_SEC + MIN_VERIFY_SEC:
    final = summary + "\n\nVerification found unresolved issues (no time for repair):\n" + verdict.feedback
    session.final_message = final
    return final

  context.record({
      "role": "user",
      "content": (
          "The independent Verification Agent inspected the deliverables and found these issues:\n"
          f"{verdict.feedback}\n\n"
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
  )
  summary = repaired_summary or session.final_message or summary

  left = session.time_left()
  if left is not None and left < MIN_VERIFY_SEC:
    final = summary + "\n\nVerification remains incomplete after repair because insufficient task time remained."
    session.final_message = final
    return final
  final_verify_budget = FINAL_VERIFY_MAX_SEC if left is None else min(FINAL_VERIFY_MAX_SEC, int(left))
  final_verdict = await run_verifier(
      session, registry, executor, context_config, verifier_history,
      plan_state, summary, final_verify_budget,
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
