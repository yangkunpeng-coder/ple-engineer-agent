"""Bounded, atomic Markdown storage in the Agent container."""
import os
from pathlib import Path
import re
import tempfile
from threading import RLock

SOFT_LIMIT_BYTES = 8 * 1024
HARD_LIMIT_BYTES = 16 * 1024
TEMPLATE = "# MEMORY\n\n## TASK\n\n## KNOWLEDGE\n\n## STATE\n"
_SECTIONS = ["TASK", "KNOWLEDGE", "STATE"]


class MemoryStoreError(ValueError):
    """Safe, actionable memory-operation failure (no task content in errors)."""


def _validate(content: str) -> bytes:
    """Validate the bounded UTF-8 Markdown and its three main sections."""
    try:
        data = content.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise MemoryStoreError("memory must be valid UTF-8 text") from exc
    if len(data) > HARD_LIMIT_BYTES:
        raise MemoryStoreError(
            f"memory exceeds {HARD_LIMIT_BYTES} UTF-8 bytes; read and consolidate it first"
        )
    # Only headings outside Markdown fenced code blocks count. Subheadings
    # and ordinary prose are unrestricted; the three H2s are the contract.
    headings: list[str] = []
    fence: str | None = None
    for line in content.splitlines():
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if match:
            marker, tail = match.groups()
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence) and not tail.strip():
                fence = None
            continue
        if fence is None:
            heading = re.fullmatch(r" {0,3}##[ \t]+(.+?)[ \t]*", line)
            if heading:
                headings.append(heading.group(1))
    if (not content.splitlines() or content.splitlines()[0] != "# MEMORY"
            or headings != _SECTIONS or fence is not None):
        raise MemoryStoreError(
            "use # MEMORY followed by ## TASK, ## KNOWLEDGE, ## STATE exactly once in order; "
            "use deeper subheadings and close fenced code blocks"
        )
    return data


class MemoryStore:
    """Own one task's memory file; callers explicitly initialize at task start.

    The path is supplied only by the harness. One instance is shared by tools
    in the task; a lock serializes read/modify/write across executor threads.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = RLock()

    def initialize(self) -> None:
        """Reset to the empty template, including on a repeated local run."""
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._replace(_validate(TEMPLATE))

    def read(self) -> str:
        """Read the exact text, without truncation or newline conversion."""
        with self._lock:
            return self.path.read_bytes().decode("utf-8")

    def write(self, content: str) -> int:
        """Replace the full document; return the committed UTF-8 byte count."""
        with self._lock:
            data = _validate(content)
            self._replace(data)
            return len(data)

    def update(self, old_str: str, new_str: str) -> int:
        """Replace exactly one literal occurrence; reject ambiguous edits."""
        with self._lock:
            if not old_str:
                raise MemoryStoreError("old_str must not be empty")
            content = self.read()
            first = content.find(old_str)
            if first < 0:
                raise MemoryStoreError("old_str not found; read the current memory first")
            # Detect overlapping matches as well as disjoint matches.
            if content.find(old_str, first + 1) >= 0:
                raise MemoryStoreError("old_str matches more than once; use a unique longer excerpt")
            return self.write(content[:first] + new_str + content[first + len(old_str):])

    def _replace(self, data: bytes) -> None:
        """Publish a complete file atomically; failed writes keep the old file."""
        temp: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, prefix=".memory-", delete=False) as handle:
                temp = Path(handle.name)
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, self.path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
