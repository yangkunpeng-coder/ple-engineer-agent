"""Task-local append-only JSONL archive of received messages."""
import json
import os
from pathlib import Path

DEFAULT_ARCHIVE_LIMIT = 256 * 1024 * 1024


class HistoryError(RuntimeError):
    """The archive cannot safely accept or return a record."""


class HistoryStore:
    def __init__(self, path: Path, max_bytes: int = DEFAULT_ARCHIVE_LIMIT):
        if max_bytes <= 0:
            raise ValueError("archive limit must be positive")
        self.path = path
        self.max_bytes = max_bytes
        self._offsets: list[int] = []
        self._size = 0
        self._ready = False

    def initialize(self) -> None:
        """Reset only at the start of a new task; no cross-run recovery."""
        self._ready = False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        self._offsets.clear()
        self._size = 0
        self._ready = True

    def append(self, message: dict) -> int:
        if not self._ready:
            raise HistoryError("archive is not initialized")
        record_id = len(self._offsets) + 1
        try:
            data = (json.dumps({"id": record_id, "message": message},
                               ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')
        except (TypeError, ValueError, UnicodeError) as exc:
            raise HistoryError("message is not valid JSON/UTF-8") from exc
        if self._size + len(data) > self.max_bytes:
            raise HistoryError("task history archive capacity exceeded")
        try:
            with self.path.open('r+b') as handle:
                handle.seek(self._size)
                try:
                    if handle.write(data) != len(data):
                        raise OSError("short archive write")
                    handle.flush()
                except OSError:
                    handle.seek(self._size)
                    handle.truncate()
                    raise
        except OSError as exc:
            # Do not append to a possibly damaged archive or claim it succeeded.
            self._ready = False
            raise HistoryError("history archive write failed") from exc
        self._offsets.append(self._size)
        self._size += len(data)
        return record_id

    def read(self, record_id: int) -> dict:
        """Internal exact record lookup; not exposed as an LLM tool."""
        if not self._ready or type(record_id) is not int or not 1 <= record_id <= len(self._offsets):
            raise HistoryError("invalid or unavailable history record")
        try:
            with self.path.open('rb') as handle:
                handle.seek(self._offsets[record_id - 1])
                record = json.loads(handle.readline())
            if record['id'] != record_id:
                raise ValueError("record ID mismatch")
            return record['message']
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HistoryError("history archive read failed") from exc
