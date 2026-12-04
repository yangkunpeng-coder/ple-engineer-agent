"""Bounded station-record processing for annual HVAC scenario bins."""
import csv
import io
import json
import math
import re
from collections import Counter
from typing import Annotated
from pydantic import Field
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


@tool
async def build_weather_scenarios(paths: Annotated[list[str], Field(min_length=1,max_length=5)],
                                  station: str, output_path: str, context: ToolContext,
                                  dry_width_f: Annotated[float,Field(gt=0,le=30)]=5,
                                  wet_width_f: Annotated[float,Field(gt=0,le=30)]=2,
                                  annual_hours: Annotated[float,Field(gt=0,le=10000)]=8760,
                                  accept_s_flag: bool=False) -> dict | ToolResult:
    """Build annual dry/wet-bulb bins from NOAA LCD station observations, filtering report types FM-15/FM-16 and selecting one station. Use numeric complete dry/wet pairs, no gap filling; percentile convention is linear interpolation of order statistics. Pressure mean uses numeric station pressure for complete pairs with pressure available.

    Args:
        paths: Distinct UTF-8 LCD CSV paths in the task container, each at most 9.5 MB.
        station: Exact station identifier in the STATION field, including leading zeros if present.
        output_path: New JSON path in the task container for all scenario bins; must differ from input paths.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        dry_width_f: Dry bulb bin width in degrees F, edges anchored at zero.
        wet_width_f: Wet bulb bin width in degrees F, edges anchored at zero.
        annual_hours: Total representative annual hours after count scaling.
        accept_s_flag: If true, accept a numeric value followed by the LCD 's' flag; otherwise exclude it. Document this decision.

    Returns:
        Counts of accepted and rejected observations, wet bulb 1% and 0.4% exceedance, dry bulb 99.6% exceedance, mean station pressure in Pa, output JSON path and bin count. Bin dry midpoint is raised to wet midpoint if needed. No station or weather-design adder is inferred.
    """
    try:
        if len(set(paths))!=len(paths) or output_path in paths:
            raise ValueError('Distinct input and output paths required')
        bins=Counter(); stats=Counter(); dry=[]; wet=[]; pressure=[]
        def numeric(s):
            s=s.strip()
            if accept_s_flag and s.endswith('s'): s=s[:-1]
            if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)',s): return None
            v=float(s); return v if math.isfinite(v) else None
        for path in paths:
            raw=await context.session.read_file(path)
            if len(raw)>9_500_000: raise ValueError('LCD file exceeds budget')
            reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
            required={'STATION','REPORT_TYPE','HourlyDryBulbTemperature','HourlyWetBulbTemperature','HourlyStationPressure'}
            headers = reader.fieldnames
            if headers is None or not required.issubset(headers) or len(headers)>200 or len(set(headers))!=len(headers): raise ValueError('Invalid LCD header')
            for row in reader:
                stats['rows']+=1
                if stats['rows']>100000: raise ValueError('LCD row budget exceeded')
                if row['STATION']!=station or row['REPORT_TYPE'] not in ('FM-15','FM-16'):
                    stats['filtered']+=1; continue
                if None in row or any(row[k] is None for k in required): raise ValueError('Malformed LCD record')
                d=numeric(row['HourlyDryBulbTemperature']); w=numeric(row['HourlyWetBulbTemperature']); p=numeric(row['HourlyStationPressure'])
                if d is None or w is None or not -100<=w<=d<=160:
                    stats['invalid_temperature']+=1; continue
                dry.append(d); wet.append(w); bins[(math.floor(w/wet_width_f), math.floor(d/dry_width_f))]+=1
                if p is not None and 10<=p<=35: pressure.append(p*3386.389)
                else: stats['missing_pressure']+=1
                if len(bins)>2000: raise ValueError('Bin budget exceeded')
        if not dry or not pressure: raise ValueError('No usable temperature or station pressure observations')
        def quantile(values,q):
            x=sorted(values); pos=(len(x)-1)*q; i=int(pos); return x[i]+(x[min(i+1,len(x)-1)]-x[i])*(pos-i)
        rows=[]
        for (wi,di),n in sorted(bins.items()):
            w=(wi+.5)*wet_width_f; d=max(w,(di+.5)*dry_width_f)
            rows.append(dict(wet_bulb_f=w,dry_bulb_f=d,hours=n*annual_hours/len(dry),count=n))
        result=dict(station=station,accepted=len(dry),pressure_count=len(pressure),counts=dict(stats),wet_bulb_1pct_f=quantile(wet,.99),wet_bulb_04pct_f=quantile(wet,.996),dry_bulb_996pct_f=quantile(dry,.004),pressure_pa=math.fsum(pressure)/len(pressure),bin_count=len(rows),annual_hours=annual_hours,accept_s_flag=accept_s_flag)
        await context.session.write_file(output_path,json.dumps({**result,'scenarios':rows},allow_nan=False))
        return {**result,'output_path':output_path}
    except (ValueError,UnicodeError,csv.Error) as e: return ToolResult(False,str(e))
