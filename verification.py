"""Task-side inspection and evidence used by the restricted agent roles."""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import json
from pathlib import PurePosixPath
import re
import shlex
from typing import TYPE_CHECKING, Literal

import taskbridge
from runtime_deadline import OperationTimeout
from tool_system.types import ToolResult, ToolSession

if TYPE_CHECKING:
    from agent_control import PlanState

LEVELS = ("existence", "metadata", "content", "structure", "complete")
MAX_DELIVERABLES = 20
MAX_MEMBERS = 64
_MAX_PATH = 512
_MAX_FILE_BYTES = 10_000_000
_MAX_READ_REQUESTS = 1024
_SPECIAL = re.compile(r"[;&|<>`$\x00-\x1f(){}~]")
_INVALID_PATH = re.compile(r"[\x00-\x1f\x7f\\*?\[\]]")


def workspace_path(value: object, *, relative: bool, allow_root: bool = False) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > _MAX_PATH or _INVALID_PATH.search(value):
        raise ValueError("invalid task path")
    path = PurePosixPath(value)
    if ".." in path.parts or value.startswith("//") or (relative and path.is_absolute()):
        raise ValueError("task path must stay within the workspace")
    if not allow_root and str(path) in (".", "/"):
        raise ValueError("expected a file or directory below the workspace root")
    return str(path)


@dataclass(frozen=True)
class Deliverable:
    path: str
    kind: Literal["file", "directory"]
    required: bool
    members: tuple[str, ...] = ()
    inspection_level: str = "content"

    def files(self) -> tuple[str, ...]:
        if self.kind == "file":
            return (self.path,)
        return tuple(f"{self.path}/{member}" for member in self.members)


def parse_deliverables(value: object) -> tuple[Deliverable, ...]:
    if not isinstance(value, list) or len(value) > MAX_DELIVERABLES:
        raise ValueError(f"deliverables must be a complete list of at most {MAX_DELIVERABLES} items")
    entries = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict) or set(item) - {"path", "kind", "required", "members", "inspection_level"}:
            raise ValueError("invalid deliverable fields")
        path = workspace_path(item.get("path"), relative=True)
        kind, required = item.get("kind"), item.get("required")
        level, members = item.get("inspection_level", "content"), item.get("members", [])
        if kind not in ("file", "directory") or not isinstance(required, bool) or level not in LEVELS:
            raise ValueError("invalid deliverable kind, required flag or inspection level")
        if not isinstance(members, list) or len(members) > MAX_MEMBERS:
            raise ValueError("invalid directory member list")
        if (kind == "file" and members) or (kind == "directory" and required and not members):
            raise ValueError("required directories must list their deliverable files")
        entry = Deliverable(path, kind, required, tuple(workspace_path(p, relative=True) for p in members), level)
        paths = (path, *entry.files()) if kind == "directory" else (path,)
        if seen.intersection(paths) or len(set(paths)) != len(paths):
            raise ValueError("duplicate deliverable path")
        seen.update(paths)
        if len(seen) > MAX_MEMBERS:
            raise ValueError("too many deliverable paths")
        entries.append(entry)
    return tuple(entries)


@dataclass(frozen=True)
class ReadOnlyCommand:
    name: str
    options: tuple[str, ...]
    paths: tuple[str, ...]
    level: str
    file_only: bool


# These commands all take only the listed switches and paths. The script uses
# trusted absolute executables and never sends a model-provided shell program.
_SIMPLE_COMMANDS = {
    "cat": ("", "complete", True),
    "ls": ("alh", "metadata", False),
    "file": ("bi", "metadata", False),
    "stat": ("", "metadata", False),
    "wc": ("lwmc", "metadata", True),
    "head": ("", "content", True),
    "tail": ("", "content", True),
    "grep": ("inFwc", "content", True),
    "rg": ("inFwc", "content", True),
    "sha256sum": ("", "metadata", True),
    "md5sum": ("", "metadata", True),
    "strings": ("", "content", True),
    "xxd": ("", "content", True),
    "od": ("", "content", True),
    "pdfinfo": ("", "metadata", True),
    "pdftotext": ("", "content", True),
    "unzip": ("", "metadata", True),
    "zipinfo": ("", "metadata", True),
}


def parse_read_only_command(command: object) -> ReadOnlyCommand:
    if not isinstance(command, str) or not command.strip() or len(command) > 2000 or _SPECIAL.search(command):
        raise ValueError("expected a simple read-only inspection command")
    tokens = shlex.split(command, posix=True)
    if not tokens:
        raise ValueError("empty command")
    name, *arguments = tokens
    # Keep the first patch's exact-name rule. A path is never a program name.
    if "/" in name or "\\" in name:
        raise ValueError("executable paths are disallowed")
    if name == "pwd" and not arguments:
        return ReadOnlyCommand("pwd", (), (), "metadata", False)
    if name == "find":
        path = arguments.pop(0) if arguments and not arguments[0].startswith("-") else "."
        options = ["-maxdepth", "2"]
        if arguments[:1] == ["-maxdepth"]:
            if len(arguments) < 2 or not re.fullmatch(r"[0-8]", arguments[1]):
                raise ValueError("unsupported find depth")
            options = arguments[:2]
            arguments = arguments[2:]
        if len(arguments) == 2 and arguments[0] == "-type" and arguments[1] in ("f", "d", "l"):
            options.extend(arguments)
        elif arguments:
            raise ValueError("unsupported find options")
        return ReadOnlyCommand(name, tuple(options), (workspace_path(path, relative=False, allow_root=True),),
                               "metadata", False)
    if name not in _SIMPLE_COMMANDS:
        raise ValueError("unsupported read-only command")
    flags, level, file_only = _SIMPLE_COMMANDS[name]
    options: list[str] = []
    if name in ("head", "tail") and arguments[:1] in (["-n"], ["-c"]):
        if len(arguments) < 2 or not re.fullmatch(r"[0-9]{1,5}", arguments[1]):
            raise ValueError("unsupported output limit")
        options, arguments = arguments[:2], arguments[2:]
    elif name == "pdftotext":
        if arguments[:1] == ["-layout"]:
            options, arguments = arguments[:1], arguments[1:]
        if len(arguments) != 2 or arguments[-1] != "-":
            raise ValueError("pdftotext must write to stdout")
        arguments = arguments[:1]
    elif name == "unzip":
        if len(arguments) != 2 or arguments[0] not in ("-l", "-p", "-z", "-Z1"):
            raise ValueError("unzip requires exactly one listing or stdout option")
        options, arguments = arguments[:1], arguments[1:]
        if options == ["-p"]:
            level = "content"
    else:
        while arguments and arguments[0].startswith("-"):
            switch = arguments.pop(0)
            if switch == "--":
                break
            if len(switch) < 2 or any(char not in flags for char in switch[1:]):
                raise ValueError("unsupported read-only command option")
            options.append(switch)
        if name in ("grep", "rg"):
            if len(arguments) < 2:
                raise ValueError("search requires a pattern and explicit file paths")
            options.extend(("-e", arguments.pop(0)))
    if not arguments and name in ("ls", "stat"):
        arguments = ["."]
    if not 1 <= len(arguments) <= 16 or any(path.startswith("-") for path in arguments):
        raise ValueError("expected explicit file or directory operands")
    if name in ("unzip", "zipinfo", "pdftotext", "pdfinfo", "xxd", "od") and len(arguments) != 1:
        raise ValueError("expected one file operand")
    paths = tuple(workspace_path(path, relative=False, allow_root=not file_only) for path in arguments)
    return ReadOnlyCommand(name, tuple(options), paths, level, file_only)


_SCOPE_SCRIPT = r"""
set -euo pipefail
fail() { printf '%s\n' 'Inspection denied or unavailable in the task workspace' >&2; exit 126; }
root=$(/usr/bin/realpath -e -- "$1") || fail
[[ -d "$root" ]] || fail
cd -P -- "$root" || fail
under_root() { [[ "$root" == / || "$1" == "$root" || "$1" == "$root/"* ]]; }
shift
"""
_OPEN_SCRIPT = _SCOPE_SCRIPT + r"""
open_scoped() {
  local resolved
  resolved=$(/usr/bin/realpath -e -- "$1") || fail
  under_root "$resolved" || fail
  [[ -f "$resolved" || ( "$2" == 0 && -d "$resolved" ) ]] || fail
  exec {fd}<"$resolved" || fail
  opened="/proc/self/fd/$fd"
  actual=$(/usr/bin/realpath -e -- "$opened") || fail
  under_root "$actual" || fail
  [[ -f "$opened" || ( "$2" == 0 && -d "$opened" ) ]] || fail
}
"""
_PROBE_SCRIPT = _SCOPE_SCRIPT + r"""
for source; do
  resolved=$(/usr/bin/realpath -m -- "$source") || fail
  under_root "$resolved" || fail
  if [[ -f "$resolved" ]]; then
    kind=file
    identity=$(/usr/bin/stat -Lc '%d:%i:%s:%y:%z' -- "$resolved") || fail
  elif [[ -d "$resolved" ]]; then
    kind=directory
    identity=-
  elif [[ -e "$resolved" ]]; then
    fail
  else
    kind=missing
    identity=-
  fi
  printf '%s\t%s\t%s\n' "$kind" "$identity" "$resolved"
done
"""
_INSPECT_SCRIPT = _OPEN_SCRIPT + r"""
program=$1
file_only=$2
option_count=$3
shift 3
options=()
while (( option_count > 0 )); do
  options+=("$1")
  shift
  option_count=$((option_count - 1))
done
if [[ "$program" == pwd ]]; then
  pwd -P
  exit
fi
inputs=()
for source; do
  open_scoped "$source" "$file_only"
  printf '%s\n' "$actual"
  inputs+=("$opened")
done
case "$program" in
  find) cd -P -- "${inputs[0]}" || fail; exec /usr/bin/find . "${options[@]}" ;;
  ls) options=(-H "${options[@]}") ;;
  file|stat) options=(-L "${options[@]}") ;;
  pdftotext) exec /usr/bin/pdftotext "${options[@]}" "${inputs[0]}" - ;;
esac
exec "/usr/bin/$program" "${options[@]}" "${inputs[@]}"
"""
_READ_SCRIPT = _OPEN_SCRIPT + r"""
open_scoped "$1" 1
identity=$(/usr/bin/stat -Lc '%d:%i:%s:%y:%z' -- "$opened") || fail
size=$(/usr/bin/stat -Lc '%s' -- "$opened") || fail
printf '%s\t%s\t%s\n' "$size" "$identity" "$actual"
if (( size <= $4 )); then
  /usr/bin/dd if="$opened" iflag=skip_bytes,count_bytes skip="$2" count="$3" status=none | /usr/bin/base64 -w0
  [[ "$identity" == "$(/usr/bin/stat -Lc '%d:%i:%s:%y:%z' -- "$opened")" ]] || fail
fi
"""


@dataclass(frozen=True)
class InspectedPath:
    path: str
    kind: Literal["file", "directory", "missing"]
    identity: str = ""


class ReadOnlySession:
    """Scope task file access and restricted Bash through the existing bridge."""

    def __init__(self, session: ToolSession, workdir: str):
        self.session = session
        self.workdir = workspace_path(workdir, relative=False, allow_root=True)
        if not PurePosixPath(self.workdir).is_absolute():
            raise ValueError("task workspace must be absolute")
        self.read_paths: list[str] = []
        self.command_paths: tuple[str, ...] = ()
        self.command_level = "metadata"

    def _absolute(self, path: str) -> str:
        absolute = PurePosixPath(self.workdir, workspace_path(path, relative=False, allow_root=True))
        if not absolute.is_relative_to(self.workdir):
            raise taskbridge.TaskError("task path is outside the workspace")
        return str(absolute)

    async def _run(self, script: str, marker: str, *args: str):
        command = shlex.join(("/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "/bin/bash",
                              "-c", script, marker, self.workdir, *args))
        try:
            response = await self.session.exec(command)
        except OperationTimeout as exc:
            raise OperationTimeout() from exc
        if response.get("timed_out") is True:
            raise OperationTimeout()
        return response

    async def probe(self, paths: list[str], *, allow_missing: bool = False) -> dict[str, InspectedPath]:
        if not paths:
            return {}
        try:
            requested = [self._absolute(path) for path in paths]
        except ValueError as exc:
            raise taskbridge.TaskError(str(exc)) from exc
        result = {}
        batches = [list(zip(paths, requested, strict=True))]
        while batches:
            batch = batches.pop()
            response = await self._run(_PROBE_SCRIPT, "ple-probe", *(absolute for _, absolute in batch))
            if response.get("exit_code") != 0:
                raise taskbridge.TaskError("could not verify workspace path boundaries")
            if response.get("truncated") and len(batch) > 1:
                middle = len(batch) // 2
                batches.extend((batch[middle:], batch[:middle]))
                continue
            lines = response.get("output", "").splitlines()
            if response.get("truncated") or len(lines) != len(batch):
                raise taskbridge.TaskError("invalid task path inspection response")
            for (path, _), line in zip(batch, lines, strict=True):
                parts = line.split("\t")
                if len(parts) != 3 or parts[0] not in ("file", "directory", "missing") or not parts[2].startswith("/"):
                    raise taskbridge.TaskError("invalid task path inspection response")
                kind, identity, resolved = parts
                if kind == "missing" and not allow_missing:
                    raise taskbridge.TaskError("task path does not exist")
                result[path] = InspectedPath(resolved, kind, identity)
        return result

    async def manifest(self, plan: PlanState, *, required_only: bool = False) -> dict[str, InspectedPath]:
        paths = await self.probe(plan.manifest_paths(required_only=required_only), allow_missing=True)
        if len({entry.path for entry in paths.values()}) != len(paths):
            raise taskbridge.TaskError("multiple deliverable paths resolve to the same entry")
        for item in plan.deliverables:
            if item.kind == "directory" and item.path in paths:
                root = PurePosixPath(paths[item.path].path)
                if any(not PurePosixPath(paths[path].path).is_relative_to(root) for path in item.files()):
                    raise taskbridge.TaskError("a deliverable file resolves outside its declared directory")
        return paths

    async def exec(self, command: str, /) -> dict:
        self.command_paths = ()
        try:
            inspection = parse_read_only_command(command)
            operands = [self._absolute(path) for path in inspection.paths]
        except ValueError as exc:
            raise taskbridge.TaskError(str(exc)) from exc
        result = await self._run(_INSPECT_SCRIPT, "ple-inspect", inspection.name,
                                 "1" if inspection.file_only else "0", str(len(inspection.options)),
                                 *inspection.options, *operands)
        if result.get("exit_code") != 0 or result.get("timed_out") or not operands:
            return result
        fields = result.get("output", "").split("\n", len(operands))
        if len(fields) != len(operands) + 1 or not all(path.startswith("/") for path in fields[:-1]):
            raise taskbridge.TaskError("invalid task inspection response")
        self.command_paths = tuple(fields[:-1])
        self.command_level = inspection.level
        return {**result, "output": fields[-1]}

    async def read_file(self, path: str, /) -> bytes:
        try:
            source = self._absolute(path)
        except ValueError as exc:
            raise taskbridge.TaskError(str(exc)) from exc
        identity = None
        content = bytearray()
        chunk_size = _MAX_FILE_BYTES
        for _ in range(_MAX_READ_REQUESTS):
            result = await self._run(_READ_SCRIPT, "ple-read", source, str(len(content)),
                                     str(chunk_size), str(_MAX_FILE_BYTES))
            if result.get("exit_code") != 0:
                raise taskbridge.TaskError("unable to read a regular file within the task workspace")
            output = result.get("output", "")
            if result.get("truncated"):
                chunk_size = min(chunk_size // 2, max(256, (len(output) - 768) * 3 // 4))
                if chunk_size < 256:
                    raise taskbridge.TaskError("bridge output limit is too small for scoped file reads")
                continue
            header, sep, encoded = output.partition("\n")
            fields = header.split("\t")
            if not sep or len(fields) != 3 or not fields[0].isdigit() or not fields[2].startswith("/"):
                raise taskbridge.TaskError("invalid scoped file read response")
            size = int(fields[0])
            if size > _MAX_FILE_BYTES:
                raise taskbridge.TaskError("file exceeds the 10 MB inspection limit")
            if identity is not None and identity != fields:
                raise taskbridge.TaskError("inspected file changed during the read")
            identity = fields
            try:
                chunk = base64.b64decode(encoded.strip(), validate=True)
            except binascii.Error as exc:
                raise taskbridge.TaskError("invalid scoped file read encoding") from exc
            if len(chunk) != min(chunk_size, size - len(content)):
                raise taskbridge.TaskError("scope-limited file read returned incomplete data")
            content.extend(chunk)
            if len(content) == size:
                self.read_paths.append(fields[2])
                return bytes(content)
        raise taskbridge.TaskError("scoped file read exceeded its request budget")

    async def write_file(self, path: str, data: bytes | str, /) -> int:
        raise taskbridge.TaskError("this role cannot write task files")

    async def log(self, text: str, /) -> None:
        await self.session.log(text)


@dataclass(frozen=True)
class InspectionEvidence:
    path: str | None
    tool: str
    operation: str
    result_ok: bool
    level: str
    plan_revision: int
    partial: bool


class EvidenceLedger:
    """Track successful operations reported by the scoped task I/O wrapper."""

    def __init__(self, plan_revision: int):
        self.plan_revision = plan_revision
        self.records: list[InspectionEvidence] = []
        self.failed_validations: set[tuple[str, str]] = set()

    def record(self, name: str, arguments: dict, result: ToolResult, read_paths: list[str], *,
               command_paths: tuple[str, ...] = (), command_level: str = "metadata",
               viewed_in_full: bool = True) -> None:
        if not result.ok:
            return
        if name not in ("bash", "read_file"):
            try:
                payload = json.loads(result.content)
            except ValueError:
                return
            if not isinstance(payload, dict) or payload.get("error"):
                return
        if name == "bash":
            paths, level = command_paths, command_level
            operation = parse_read_only_command(arguments.get("command")).name if paths else "inspect"
        elif name == "read_file":
            paths, level, operation = read_paths, "complete", "read_content"
        elif name in ("trace_dependency_impact", "audit_test_matrix"):
            paths, level, operation = (None,), "structure", "validate_task_data"
        else:
            paths = read_paths
            level = {
                "inspect_excel": "metadata", "inspect_json": "structure",
                "validate_csv": "structure", "inspect_dxf": "structure",
            }.get(name, "content")
            if name == "validate_csv":
                key = json.dumps(arguments, sort_keys=True, ensure_ascii=False)
                if payload.get("valid") is not True:
                    self.failed_validations.update((path, key) for path in paths)
                    return
                self.failed_validations.difference_update((path, key) for path in paths)
            if name == "read_pdf_pages" and self._complete_pdf_text(payload):
                level = "complete"
            operation = "inspect_" + level
        partial = result.truncated or not viewed_in_full or level == "content"
        if name == "read_file" and "\ufffd" in result.content:
            partial = True
        if level == "complete" and partial:
            level = "content"
        self.records.extend(
            InspectionEvidence(path, name, operation, True, level, self.plan_revision, partial)
            for path in dict.fromkeys(paths)
        )

    @staticmethod
    def _complete_pdf_text(payload: dict) -> bool:
        pages = payload.get("pages")
        if not isinstance(pages, list) or not pages or len(pages) != payload.get("page_count"):
            return False
        return all(
            isinstance(page, dict) and page.get("page") == number and page.get("char_offset") == 0
            and page.get("next_char_offset") is None and page.get("no_text_layer_detected") is False
            for number, page in enumerate(pages, 1)
        )

    def gaps(self, plan: PlanState, actual: dict[str, InspectedPath]) -> list[str]:
        if not plan.version or plan.version != self.plan_revision:
            return ["Missing evidence for the current plan revision."]
        required = [item for item in plan.deliverables if item.required]
        if not required:
            if self.failed_validations:
                return ["Unresolved task-content validation failure."]
            return [] if any(LEVELS.index(e.level) >= LEVELS.index("content") for e in self.records) else [
                "No successful task-content inspection for the empty manifest."
            ]
        problems: list[str] = []
        for item in required:
            target = actual.get(item.path)
            if target is None or target.kind != item.kind:
                problems.append(f"{item.path}: missing required {item.kind}")
                continue
            for path in item.files():
                found = actual.get(path)
                if found is None or found.kind != "file":
                    problems.append(f"{path}: missing required file")
                elif any(source == found.path for source, _ in self.failed_validations):
                    problems.append(f"{path}: unresolved validation failure")
                elif item.inspection_level != "existence" and not any(
                    record.path == found.path and LEVELS.index(record.level) >= LEVELS.index(item.inspection_level)
                    and (item.inspection_level != "structure" or record.tool not in ("bash", "read_file"))
                    for record in self.records
                ):
                    problems.append(f"{path}: missing {item.inspection_level} inspection")
        return problems
