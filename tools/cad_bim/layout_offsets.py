"""Bounded, deterministic candidate translations for groups of equipment."""
import math
from typing import Annotated

from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolResult
from tools.cad_bim.routing3d import Box3D, Coord, Gap, Size, EPS, _valid_box, _overlap

XY = tuple[Coord, Coord]


@tool
def rank_equipment_offsets(
    moving: Annotated[list[Box3D], Field(min_length=1, max_length=150)],
    fixed: Annotated[list[Box3D], Field(max_length=300)],
    candidate_offsets_mm: Annotated[list[XY], Field(min_length=1, max_length=81)],
    grid_origin_mm: XY,
    grid_pitch_mm: tuple[Size, Size],
    grid_tolerance_mm: Gap = 0.01,
    clash_tolerance_mm: Gap = 0,
    bounds: Box3D | None = None,
    max_box_tests: Annotated[int, Field(ge=1, le=1000000)] = 250000,
) -> dict | ToolResult:
    """Rank explicitly allowed XY translations of an entire group of equipment boxes. Preserve relative positions, dimensions and Z. Reject overlapping solids and boxes outside optional rectangular bounds. Rank feasible candidates by off-grid anchor count, summed grid deviation, translation distance, then XY coordinates; grid alignment is a soft preference, never overrides a clash. The anchor is each box's lower XY corner. Caller must derive valid candidate offsets and forbidden areas from drawings; this does not reposition individual bays, infer facing or modify a model. No proof of feasibility beyond tested offsets.

    Args:
        moving: Equipment boxes to translate together, world coordinates in mm.
        fixed: Stationary obstacles, including forbidden regions if appropriate, in mm.
        candidate_offsets_mm: Explicit permitted horizontal translations, including zero if permitted.
        grid_origin_mm: World XY origin of the reference grid in mm.
        grid_pitch_mm: Positive grid spacing in X and Y in mm.
        grid_tolerance_mm: Maximum per-axis deviation counted as aligned.
        clash_tolerance_mm: Positive overlap must exceed this on all axes to count as a clash.
        bounds: Optional enclosing rectangular solid; all moved boxes must remain inside. Use fixed exclusions for nonrectangular areas.
        max_box_tests: Cap on exact overlap tests including internal group checks.

    Returns:
        Status ranked, no_feasible_offset or budget_exhausted, best tested feasible offset, first 10 ranked feasible candidates, rejection summary and work counter. A budget-exhausted result is not a complete ranking.
    """
    try:
        if len({b.id for b in moving+fixed}) != len(moving)+len(fixed):
            raise ValueError('Duplicate moving/fixed box IDs')
        original = [_valid_box(b) for b in moving]
        stationary = [_valid_box(b) for b in fixed]
        boundary = _valid_box(bounds) if bounds else None
        offsets = sorted(set(candidate_offsets_mm))
        tests = 0
        feasible = []
        rejected = {'internal_clash': 0, 'outside_bounds': 0, 'fixed_clash': 0}
        evaluated = 0
        examples = []

        def overlaps(a, b):
            nonlocal tests
            if tests >= max_box_tests:
                raise InterruptedError
            tests += 1
            return min(_overlap(a,b)) > clash_tolerance_mm+EPS

        def result(status):
            ranked = sorted(feasible, key=lambda r: (r['off_grid_boxes'], r['total_grid_deviation_mm'],
                                                     r['movement_mm'], r['offset_mm']))
            return dict(status=status, best_tested=ranked[0] if ranked else None,
                        feasible_count=len(ranked), candidates=ranked[:10], rejected=rejected,
                        rejection_examples=examples, evaluated_offsets=evaluated,
                        candidate_count=len(offsets), box_tests=tests)

        def reject(offset, reason, **details):
            rejected[reason] += 1
            if len(examples) < 10:
                examples.append(dict(offset_mm=offset, reason=reason, **details))

        try:
            # A uniform translation cannot fix an internal clash.
            for i, a in enumerate(original):
                for j in range(i):
                    if overlaps(a, original[j]):
                        rejected['internal_clash'] = len(offsets)
                        evaluated = len(offsets)
                        examples.append(dict(reason='internal_clash', a=moving[i].id, b=moving[j].id))
                        return result('no_feasible_offset')
            for offset in offsets:
                dx,dy = offset
                shifted = [((lo[0]+dx,lo[1]+dy,lo[2]),(hi[0]+dx,hi[1]+dy,hi[2])) for lo,hi in original]
                outside = next((i for i,(lo,hi) in enumerate(shifted) if boundary and
                                any(lo[k]<boundary[0][k]-EPS or hi[k]>boundary[1][k]+EPS for k in range(3))),None)
                if outside is not None:
                    reject(offset,'outside_bounds',box=moving[outside].id)
                    evaluated += 1
                    continue
                collision = next(((i,j) for i,a in enumerate(shifted) for j,b in enumerate(stationary)
                                  if overlaps(a,b)),None)
                if collision is not None:
                    i,j=collision
                    reject(offset,'fixed_clash',box=moving[i].id,obstacle=fixed[j].id)
                else:
                    off = 0; deviation = 0.0; worst=0.0
                    for lo,_ in shifted:
                        # Distance to nearest grid line, including negative world coordinates.
                        gaps=[]
                        for k in range(2):
                            r=(lo[k]-grid_origin_mm[k]) % grid_pitch_mm[k]
                            gaps.append(min(r,grid_pitch_mm[k]-r))
                        worst=max(worst,*gaps);deviation+=sum(gaps)
                        off += max(gaps)>grid_tolerance_mm+EPS
                    feasible.append(dict(offset_mm=offset,off_grid_boxes=off,
                                         total_grid_deviation_mm=deviation,max_grid_deviation_mm=worst,
                                         movement_mm=math.hypot(dx,dy)))
                evaluated += 1
        except InterruptedError:
            return result('budget_exhausted')
        return result('ranked' if feasible else 'no_feasible_offset')
    except ValueError as exc:
        return ToolResult(False,str(exc))
