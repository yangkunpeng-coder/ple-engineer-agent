"""Monotonic budgets shared by the task, phases and individual operations."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import monotonic
from typing import TypeVar

T = TypeVar("T")


class DeadlineExceeded(TimeoutError):
    """There was insufficient time to start the operation."""


class OperationTimeout(TimeoutError):
    """The local wait ended after an operation was started."""

    def __init__(self, *, outcome_unknown: bool = False):
        super().__init__("operation timed out")
        self.outcome_unknown = outcome_unknown


@dataclass(frozen=True)
class Deadline:
    when: float | None

    @classmethod
    def after(cls, seconds: float | None) -> Deadline:
        return cls(None if seconds is None else monotonic() + seconds)

    def limit(self, *, reserve: float = 0, cap: float | None = None) -> Deadline:
        end = None if self.when is None else self.when - reserve
        if cap is not None:
            local_end = monotonic() + cap
            end = local_end if end is None else min(end, local_end)
        return Deadline(end)

    def remaining(self) -> float | None:
        return None if self.when is None else max(0.0, self.when - monotonic())

    def require(self) -> float | None:
        remaining = self.remaining()
        if remaining == 0:
            raise DeadlineExceeded("operation budget exhausted")
        return remaining

    def wire_timeout(self, cap: int) -> int:
        remaining = self.require()
        seconds = cap if remaining is None else min(cap, int(remaining))
        if seconds < 1:
            raise DeadlineExceeded("insufficient budget for the bridge's one-second minimum")
        return seconds

    async def wait(self, operation: Callable[[], Awaitable[T]], /, *,
                   outcome_unknown: bool = False) -> T:
        timeout = asyncio.timeout(self.require())
        try:
            async with timeout:
                return await operation()
        except TimeoutError as exc:
            if timeout.expired():
                raise OperationTimeout(outcome_unknown=outcome_unknown) from exc
            raise
