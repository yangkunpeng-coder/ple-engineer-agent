"""Transitive dependency impact analysis from explicitly supplied references."""
from collections import deque, defaultdict
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from tool_system.decorator import tool

ID = Annotated[str, Field(min_length=1,max_length=64)]


class Reference(BaseModel):
    model_config = ConfigDict(extra='forbid')
    dependent: ID = Field(description='Object that refers to or depends on the target')
    target: ID = Field(description='Referenced object whose change propagates to the dependent')


@tool
def trace_dependency_impact(objects: Annotated[list[ID],Field(min_length=1,max_length=500)],
                            references: Annotated[list[Reference],Field(max_length=3000)],
                            changed: Annotated[list[ID],Field(min_length=1,max_length=500)],
                            offset: Annotated[int,Field(ge=0)] = 0,
                            limit: Annotated[int,Field(ge=1,le=50)] = 40) -> dict:
    """Find all objects affected by a change, following reverse references transitively across disciplines or files. Cycles are safe; references must be supplied by the caller, not guessed.

    Args:
        objects: Complete list of unique known object or sheet IDs.
        references: Directed edges from dependent to target. Both IDs must appear in objects.
        changed: IDs initially changed; each must appear in objects.
        offset: Detail offset for identical input graph and changed IDs.
        limit: Maximum detail records per call; total count covers the full closure.

    Returns:
        Total impacted count, initial count, transitive count, and paged records with a shortest witness parent and root. A null parent marks an initial change.
    """
    known=set(objects)
    if len(known)!=len(objects) or len(set(changed))!=len(changed) or not set(changed)<=known:
        raise ValueError('Duplicate object/root IDs or unknown root')
    reverse=defaultdict(set)
    for edge in references:
        if edge.dependent not in known or edge.target not in known:
            raise ValueError('Reference includes an unknown object')
        reverse[edge.target].add(edge.dependent)
    seen: dict[str, tuple[str | None, str, int]] = {r:(None,r,0) for r in sorted(changed)}
    queue=deque(seen)
    while queue:
        target=queue.popleft()
        _,root,depth=seen[target]
        for dependent in sorted(reverse[target]):
            if dependent not in seen:
                seen[dependent]=(target,root,depth+1)
                queue.append(dependent)
    if offset>len(seen):
        raise ValueError('Offset exceeds impact count')
    rows=[{'object':k,'because_target_changed':v[0],'root':v[1],'depth':v[2]} for k,v in seen.items()]
    out=rows[offset:offset+limit]
    end=offset+len(out)
    return {'known_objects':len(objects),'impacted_count':len(seen),'initial_count':len(changed),
            'transitive_count':len(seen)-len(changed),'records':out,'next_offset':end if end<len(seen) else None}
