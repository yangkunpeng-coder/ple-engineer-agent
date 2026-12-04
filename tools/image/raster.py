"""Raster drawing diagnostics and caller-supplied symbol template matching."""
import asyncio
import csv
import io
from pathlib import PurePosixPath
from typing import Annotated

import cv2
import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult

Box = tuple[int, int, int, int]
Threshold = Annotated[int, Field(ge=0, le=254)]


def _gray(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.width * im.height > 40_000_000:
            raise ValueError('Image exceeds 40 million pixels; crop in task container first')
        if im.mode in ('RGBA', 'LA') or 'transparency' in im.info:
            rgba = im.convert('RGBA')
            background = Image.new('RGBA', rgba.size, 'white')
            background.alpha_composite(rgba)
            im = background
        return np.array(im.convert('L'))


def _region(gray, box):
    h, w = gray.shape
    x0, y0, x1, y1 = box or (0, 0, w, h)
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError('Region must be [left,top,right,bottom] inside the image')
    return gray[y0:y1, x0:x1], x0, y0


def _inspect(data, box, threshold, columns, rows):
    gray = _gray(data)
    roi, x, y = _region(gray, box)
    ink = (roi <= threshold).astype(np.float32)
    # Area averaging represents the fraction of dark pixels in each cell.
    cells = cv2.resize(ink, (min(columns, roi.shape[1]), min(rows, roi.shape[0])), interpolation=cv2.INTER_AREA)
    palette = ' .:+#@'
    preview = [''.join(palette[min(5, int(v*5+0.5))] for v in row) for row in cells]
    return {'width': gray.shape[1], 'height': gray.shape[0], 'region': [x,y,x+roi.shape[1],y+roi.shape[0]],
            'dark_fraction': round(float(ink.mean()),6), 'text_preview': '\n'.join(preview),
            'note':'Approximate darkness preview, not OCR or a visual image; x rightwards, y downwards, original pixels.'}


@tool
async def inspect_image_region(path: str, context: ToolContext, region: Box | None = None,
                               threshold: Threshold = 160,
                               columns: Annotated[int, Field(ge=8,le=100)] = 60,
                               rows: Annotated[int, Field(ge=4,le=60)] = 30) -> dict | ToolResult:
    """Inspect raster dimensions and an approximate ASCII darkness map of a selected crop. Useful for locating drawing details or checking a symbol in a text-only agent; not OCR.

    Args:
        path: Task image path, e.g. PNG or JPEG, within the TaskBridge single-read limit.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        region: Optional [left,top,right,bottom] in original pixels, right/bottom exclusive; defaults to full image.
        threshold: Grayscale values at or below this value are treated as dark ink.
        columns: Maximum ASCII preview columns.
        rows: Maximum ASCII preview rows.

    Returns:
        Original dimensions, crop coordinates, dark fraction and a bounded text raster preview.
    """
    try:
        return await asyncio.to_thread(_inspect, await context.session.read_file(path), region, threshold, columns, rows)
    except ValueError as exc:
        return ToolResult(False,str(exc))


def _components(data, region, threshold, min_area, max_area, min_size, max_size, close_px, offset, limit):
    gray = _gray(data)
    roi, ox, oy = _region(gray, region)
    ink = (roi <= threshold).astype(np.uint8)
    if close_px > 1:
        ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((close_px,close_px),np.uint8))
    count, labels, stats, centers = cv2.connectedComponentsWithStats(ink, connectivity=8)
    del labels
    records = []
    for i in range(1,count):
        x,y,w,h,area = map(int,stats[i])
        if min_area <= area <= max_area and min_size <= min(w,h) and max(w,h) <= max_size:
            records.append({'x':x+ox,'y':y+oy,'width':w,'height':h,'area':area,
                            'cx':round(float(centers[i,0])+ox,2),'cy':round(float(centers[i,1])+oy,2)})
    records.sort(key=lambda r:(r['y'],r['x']))
    page = records[offset:offset+limit]
    return {'count':len(records),'components':page,'next_offset':offset+len(page) if offset+len(page)<len(records) else None,
            'note':'Connected ink components, not device counts; touching marks merge and disconnected symbols may split.'}


@tool
async def find_image_components(path: str, context: ToolContext, region: Box | None = None,
                                threshold: Threshold = 160,
                                min_area: Annotated[int, Field(ge=1)] = 20,
                                max_area: Annotated[int, Field(ge=1)] = 10000,
                                min_size: Annotated[int, Field(ge=1)] = 3,
                                max_size: Annotated[int, Field(ge=1)] = 150,
                                close_px: Annotated[int, Field(ge=1,le=9)] = 1,
                                offset: Annotated[int, Field(ge=0)] = 0,
                                limit: Annotated[int, Field(ge=1,le=60)] = 40) -> dict | ToolResult:
    """Find bounded connected dark-ink components in an image crop. Use to locate legend marks, inspect candidate symbol sizes or separate small marks from drawing lines. Coordinates refer to original image pixels.

    Args:
        path: Task raster image path.
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        region: Optional [left,top,right,bottom] crop; right/bottom exclusive.
        threshold: Maximum grayscale intensity counted as foreground.
        min_area: Minimum foreground component pixel area.
        max_area: Maximum foreground component pixel area.
        min_size: Minimum bounding box width and height in pixels.
        max_size: Maximum bounding box width and height in pixels.
        close_px: Morphological closing kernel size; 1 disables closing; larger sizes can join separate ink strokes.
        offset: Component pagination offset, sorted top-to-bottom then left-to-right.
        limit: Maximum components returned per call.

    Returns:
        Total filtered component count, bounding boxes, centroids and continuation offset; not a semantic count.
    """
    if min_area > max_area or min_size > max_size:
        return ToolResult(False,'Minimum bounds must not exceed maximum bounds')
    try:
        return await asyncio.to_thread(_components, await context.session.read_file(path), region, threshold, min_area,max_area,min_size,max_size,close_px,offset,limit)
    except ValueError as exc:
        return ToolResult(False,str(exc))


class SymbolTemplate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    label: str = Field(min_length=1,max_length=80,description='Caller-assigned symbol identifier')
    region: Box = Field(description='Template crop [left,top,right,bottom] in template image; include the whole symbol but no other marks')


def _iou(a,b):
    inter = max(0,min(a['x']+a['width'],b['x']+b['width'])-max(a['x'],b['x'])) * max(0,min(a['y']+a['height'],b['y']+b['height'])-max(a['y'],b['y']))
    return inter/(a['width']*a['height']+b['width']*b['height']-inter)


def _match(plan_data, template_data, templates, region, threshold, min_score, scales, rotations, overlap, max_candidates):
    plan = _gray(plan_data)
    legend = _gray(template_data)
    roi, ox, oy = _region(plan,region)
    ink = (roi <= threshold).astype(np.uint8)*255
    if ink.size * len(templates)*len(scales)*len(rotations)>650_000_000:
        raise ValueError('Search budget exceeded; split the search region or template batch')
    all_hits=[]
    limited=[]
    for spec in templates:
        crop,_,_ = _region(legend,spec.region)
        pattern=(crop<=threshold).astype(np.uint8)*255
        if min(pattern.shape)<3 or max(pattern.shape)>300 or not pattern.any() or pattern.all():
            raise ValueError('Template must contain both foreground and background, and measure 3 to 300 pixels per side')
        hits=[]
        usable_variants=0
        for rotation in rotations:
            rotated=np.rot90(pattern,rotation//90).copy()
            for scale in scales:
                w,h=max(3,round(rotated.shape[1]*scale)),max(3,round(rotated.shape[0]*scale))
                if h>ink.shape[0] or w>ink.shape[1]:
                    continue
                resized=cv2.resize(rotated,(w,h),interpolation=cv2.INTER_NEAREST)
                if not resized.any() or resized.all():
                    continue
                usable_variants+=1
                scores=cv2.matchTemplate(ink,resized,cv2.TM_CCOEFF_NORMED)
                # Peak extraction before nonmaximum suppression; avoid returning every nearby pixel.
                peaks=(scores>=min_score)&(scores>=cv2.dilate(scores,np.ones((3,3),np.uint8)))
                yy,xx=np.nonzero(peaks)
                if len(xx)>max_candidates:
                    limited.append(spec.label)
                    vals=scores[yy,xx]
                    idx=np.argpartition(vals,-max_candidates)[-max_candidates:]
                    yy,xx=yy[idx],xx[idx]
                for y,x in zip(yy,xx, strict=True):
                    hits.append({'label':spec.label,'x':int(x)+ox,'y':int(y)+oy,'width':w,'height':h,
                                 'cx':round(float(x)+ox+w/2,2),'cy':round(float(y)+oy+h/2,2),
                                 'score':round(float(scores[y,x]),5),'scale':scale,'rotation':rotation})
                del scores,peaks
        if not usable_variants:
            raise ValueError(f"No usable template variant fits the search region for {spec.label}")
        # Spatial binning avoids quadratic comparisons across distant matches.
        kept=[]; buckets={}; cell=32
        def cells(r, cell: int = cell):
            return [(i,j) for i in range(r['x']//cell,(r['x']+r['width']-1)//cell+1)
                          for j in range(r['y']//cell,(r['y']+r['height']-1)//cell+1)]
        for hit in sorted(hits,key=lambda r:(-r['score'],r['y'],r['x'],r['scale'],r['rotation'])):
            keys=cells(hit)
            neighbors={i for key in keys for i in buckets.get(key,[])}
            if any(_iou(hit,kept[i])>overlap for i in neighbors):
                continue
            if len(kept)>=max_candidates:
                limited.append(spec.label); break
            for key in keys: buckets.setdefault(key,[]).append(len(kept))
            kept.append(hit)
        all_hits.extend(kept)
    # Cross-label conflicts are flagged, never silently resolved to a device type.
    bins={}
    for i,hit in enumerate(all_hits):
        keys=[(x,y) for x in range(hit['x']//32,(hit['x']+hit['width']-1)//32+1)
                    for y in range(hit['y']//32,(hit['y']+hit['height']-1)//32+1)]
        neighbors={j for key in keys for j in bins.get(key,[])}
        hit['ambiguous']=False
        for j in neighbors:
            other=all_hits[j]
            if other['label']!=hit['label'] and _iou(hit,other)>overlap:
                hit['ambiguous']=other['ambiguous']=True
        for key in keys: bins.setdefault(key,[]).append(i)
    all_hits.sort(key=lambda r:(r['label'],r['y'],r['x']))
    return all_hits,sorted(set(limited))


@tool
async def match_image_symbols(path: str, template_path: str,
                              templates: Annotated[list[SymbolTemplate],Field(min_length=1,max_length=24)],
                              context: ToolContext, region: Box | None = None,
                              threshold: Threshold = 160,
                              min_score: Annotated[float,Field(ge=0.1,le=1,allow_inf_nan=False)] = 0.8,
                              scales: Annotated[list[Annotated[float,Field(ge=0.25,le=4,allow_inf_nan=False)]],Field(min_length=1,max_length=5)] | None = None,
                              rotations: Annotated[list[Annotated[int,Field(ge=0,le=270,multiple_of=90)]],Field(min_length=1,max_length=4)] | None = None,
                              overlap: Annotated[float,Field(gt=0,lt=1,allow_inf_nan=False)] = 0.3,
                              max_candidates: Annotated[int,Field(ge=1,le=2000)] = 500,
                              offset: Annotated[int,Field(ge=0)] = 0,
                              limit: Annotated[int,Field(ge=1,le=35)] = 25,
                              output_csv: str | None = None) -> dict | ToolResult:
    """Search a raster drawing using caller-selected symbol crops and normalized binary template correlation, with scale/rotation options and same-label overlap suppression. Counts are candidates only: review ambiguous overlaps, unmatched symbols, note-only devices, revision and match-line rules independently.

    Args:
        path: Task plan image path.
        template_path: Task image containing reference symbols, usually a legend.
        templates: Unique labels and template crop boxes in the reference image.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        region: Optional plan search crop [left,top,right,bottom], in original pixels.
        threshold: Maximum grayscale intensity counted as dark ink in both images.
        min_score: Minimum normalized correlation; calibrate on known marks before using counts.
        scales: Optional template scale factors; defaults to [1.0].
        rotations: Counterclockwise template rotations in degrees, multiples of 90; defaults to [0].
        overlap: Bounding-box intersection-over-union above which same-label hits merge or different labels are flagged.
        max_candidates: Per-label and per-variant candidate cap; any cap hit marks results incomplete.
        offset: Offset into sorted match list, for bounded text pagination.
        limit: Maximum candidate records returned to the LLM per call.
        output_csv: Optional task CSV path for all candidate records, including ambiguous flags; overwrites existing file, not either input.

    Returns:
        Candidate counts by label, ambiguous count, cap warnings, paginated coordinates and scores; optionally a full candidate CSV. Never an exact or verified takeoff.
    """
    if len({t.label for t in templates})!=len(templates):
        return ToolResult(False,'Template labels must be unique')
    if output_csv and (not output_csv.lower().endswith('.csv') or PurePosixPath(output_csv) in (PurePosixPath(path),PurePosixPath(template_path))):
        return ToolResult(False,'Output must be a distinct CSV path')
    try:
        data=await context.session.read_file(path)
        ref=data if path==template_path else await context.session.read_file(template_path)
        hits,limited=await asyncio.to_thread(_match,data,ref,templates,region,threshold,min_score,scales or [1.0],rotations or [0],overlap,max_candidates)
    except ValueError as exc:
        return ToolResult(False,str(exc))
    if output_csv:
        stream=io.StringIO(newline=''); writer=csv.DictWriter(stream,fieldnames=['label','x','y','width','height','cx','cy','score','scale','rotation','ambiguous'])
        writer.writeheader(); writer.writerows(hits)
        await context.session.write_file(output_csv,stream.getvalue())
    page=hits[offset:offset+limit]
    return {'candidate_counts':{t.label:sum(h['label']==t.label for h in hits) for t in templates},
            'ambiguous_count':sum(h['ambiguous'] for h in hits),'candidate_limit_hit_labels':limited,
            'complete_within_search_settings':not limited,'matches':page,'next_offset':offset+len(page) if offset+len(page)<len(hits) else None,
            'output_csv':output_csv,'note':'Candidates only. Not OCR or verified device quantities; check false positives, missing marks and cross-sheet overlaps.'}
