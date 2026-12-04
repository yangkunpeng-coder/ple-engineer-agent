"""Approximate input budget including tool schemas and protocol overhead."""
from dataclasses import dataclass
from enum import Enum
import json
import math


class ContextStatus(str, Enum):
    NORMAL = 'normal'
    MASK_REQUIRED = 'mask_required'
    SUMMARY_REQUIRED = 'summary_required'
    TARGET_UNREACHABLE = 'target_unreachable'
    OVERFLOW = 'overflow'


@dataclass(frozen=True)
class ContextConfig:
    context_budget: int = 64_000
    recent_budget: int = 16_000
    tool_output_limit: int = 8_000
    summary_budget: int = 4_096
    compact_threshold: float = .85
    compact_target: float = .60
    # Actual input ceiling, AFTER reserving output/reasoning and safety margin.
    # None means unknown; do not guess the provider's physical window.
    hard_input_budget: int | None = None

    def __post_init__(self):
        for value in (self.context_budget, self.recent_budget, self.tool_output_limit, self.summary_budget):
            if type(value) is not int or value <= 0:
                raise ValueError('token budgets must be positive integers')
        if self.hard_input_budget is not None and (type(self.hard_input_budget) is not int or self.hard_input_budget <= 0):
            raise ValueError('hard_input_budget must be a positive integer')
        if not 0 < self.compact_target < self.compact_threshold <= 1:
            raise ValueError('require 0 < target < threshold <= 1')

    @property
    def effective_budget(self) -> int:
        return min(self.context_budget, self.hard_input_budget or self.context_budget)

    @property
    def trigger(self) -> int:
        return max(1, int(self.effective_budget * self.compact_threshold))

    @property
    def target(self) -> int:
        return max(1, int(self.effective_budget * self.compact_target))


class TokenBudget:
    """Heuristic, not a provider tokenizer; calibrate against actual prompt usage."""
    def __init__(self, config: ContextConfig):
        self.config = config
        self.factor = 1.0

    @staticmethod
    def raw_text(text: str) -> int:
        # Approximate ASCII at 3 chars/token, non-ASCII at 2 UTF-8 bytes/token.
        ascii_count = len(text) if text.isascii() else sum(c.isascii() for c in text)
        non_ascii_bytes = len(text.encode('utf-8')) - ascii_count
        return math.ceil(ascii_count / 3 + non_ascii_bytes / 2)

    def text(self, text: str) -> int:
        return math.ceil(self.raw_text(text) * self.factor)

    def raw_request(self, messages: list[dict], tools: list[dict]) -> int:
        data = json.dumps({'messages': messages, 'tools': tools}, ensure_ascii=False,
                          separators=(',', ':'), allow_nan=False)
        return 16 + 8 * len(messages) + 8 * len(tools) + self.raw_text(data)

    def request(self, messages: list[dict], tools: list[dict]) -> int:
        return math.ceil(self.raw_request(messages, tools) * self.factor)

    def observe(self, raw_estimate: int, prompt_tokens: int) -> None:
        # Conservative monotone adjustment within this task; cached tokens are
        # still part of the prompt. Never use completion tokens here.
        if raw_estimate > 0 and prompt_tokens > 0:
            self.factor = max(self.factor, prompt_tokens / raw_estimate)
