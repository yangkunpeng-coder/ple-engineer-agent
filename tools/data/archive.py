"""Package explicitly selected task files into a ZIP using TaskBridge."""
import asyncio
import io
from pathlib import PurePosixPath
from typing import Annotated
import zipfile
from pydantic import BaseModel, Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

class ArchiveMember(BaseModel):
    path: str = Field(min_length=1, description="Source file path in the task container")
    name: str = Field(min_length=1,max_length=240, description="Relative archive member name, with forward slashes")


def _pack(members):
    output = io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name, data in members:
            z.writestr(name,data)
    return output.getvalue()


@tool
async def create_zip_archive(path: str, files: Annotated[list[ArchiveMember],Field(min_length=1,max_length=100)],
                             context: ToolContext) -> dict | ToolResult:
    """Create a ZIP deliverable from explicitly named task files. Does not discover files or include directories implicitly. Existing destination is overwritten only after all inputs are read and ZIP creation succeeds.

    Args:
        path: Destination ZIP path in the task container; must end in .zip.
        files: Source paths and relative archive member names. Each source is subject to TaskBridge's single-read limit; total uncompressed input is capped at 40 MiB.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.

    Returns:
        Destination path, bytes written and archive member names. A failed remote write can leave a partial output.
    """
    if not path.lower().endswith('.zip'):
        return ToolResult(False,"Destination must end in .zip")
    names=set()
    for f in files:
        parts=f.name.split('/')
        if any(p in ('','.','..') for p in parts) or '\\' in f.name or ':' in f.name or any(ord(c)<32 for c in f.name):
            return ToolResult(False,"Archive names must be safe relative POSIX paths")
        if f.name.casefold() in names:
            return ToolResult(False,"Duplicate archive member name")
        names.add(f.name.casefold())
        if PurePosixPath(f.path)==PurePosixPath(path):
            return ToolResult(False,"Destination cannot also be an input file")
    members=[]
    total=0
    for f in files:
        data=await context.session.read_file(f.path)
        total+=len(data)
        if total>40*1024*1024:
            return ToolResult(False,"Total source data exceeds 40 MiB; use task-container archive commands for larger files")
        members.append((f.name,data))
    result=await asyncio.to_thread(_pack,members)
    count=await context.session.write_file(path,result)
    return {'path':path,'bytes_written':count,'members':[f.name for f in files],'uncompressed_bytes':total}
