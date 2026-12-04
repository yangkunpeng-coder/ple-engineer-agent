"""Bounded steady-state heat-rejection screening, with explicit equipment curves.

Independent engineering approximation to the adopted EIR/York model; no EnergyPlus runtime.
Temperature correlation inputs are Celsius, water reporting is Fahrenheit/gpm.
"""
import asyncio
import json
import math
from bisect import bisect_left
from collections import Counter
from typing import Annotated
from pydantic import BaseModel,ConfigDict,Field
from tool_system.decorator import tool
from tool_system.types import ToolContext,ToolResult

Num=Annotated[float,Field(allow_inf_nan=False,ge=-1e9,le=1e9)]
Pos=Annotated[float,Field(allow_inf_nan=False,gt=0,le=1e9)]
Fraction=Annotated[float,Field(allow_inf_nan=False,gt=0,le=1)]
Count=Annotated[int,Field(ge=1,le=24)]
Name=Annotated[str,Field(min_length=1,max_length=80)]
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')

class Curve(Strict):
    coefficients: list[Num]=Field(min_length=3,max_length=6)
    x_bounds: tuple[Num,Num]
    y_bounds: tuple[Num,Num]|None=None
    output_bounds: tuple[Num,Num]|None=None

    def value(self, x: float, y: float | None = None) -> float:
        a,b=self.x_bounds
        if a>b: raise ValueError('Reversed curve x limits')
        x=min(b,max(a,x)); c=self.coefficients
        if self.y_bounds is None and len(c) in (3,4):
            v=sum(k*x**i for i,k in enumerate(c))
        elif self.y_bounds is not None and len(c)==6 and y is not None:
            a,b=self.y_bounds
            if a>b: raise ValueError('Reversed curve y limits')
            y=min(b,max(a,y)); v=c[0]+c[1]*x+c[2]*x*x+c[3]*y+c[4]*y*y+c[5]*x*y
        else: raise ValueError('Expected quadratic/cubic or biquadratic curve')
        if self.output_bounds is not None:
            a,b=self.output_bounds
            if a>b: raise ValueError('Reversed curve output limits')
            v=min(b,max(a,v))
        if not math.isfinite(v): raise ValueError('Nonfinite curve value')
        return v

class Chiller(Strict):
    count: Count
    reference_kw: Pos
    cop: Pos
    chilled_water_f: Num
    min_cws_f: Num
    max_cws_f: Num
    min_flow_gpm: Pos
    max_flow_gpm: Pos
    min_plr: Fraction
    max_plr: Annotated[float,Field(ge=1,le=2)]
    min_unload_plr: Fraction
    capft: Curve
    eirft: Curve
    eirfplr: Curve
    power_to_condenser: Fraction=1

class Pump(Strict):
    reference_gpm: Pos
    static_head_ft: Annotated[float,Field(ge=0,le=10000)]
    friction_head_ft: Annotated[float,Field(ge=0,le=10000)]
    pump_efficiency: Fraction
    motor_efficiency: Fraction

class Tower(Strict):
    nominal_gpm: Pos
    min_gpm: Pos
    max_gpm: Pos
    full_fan_kw: Pos
    full_air_cfm: Pos
    min_air_ratio: Fraction
    free_convection_fraction: Fraction
    york_coefficients: list[Num]=Field(min_length=27,max_length=27)
    wet_bulb_bounds_c: tuple[Num,Num]
    range_bounds_c: tuple[Pos,Pos]
    approach_bounds_c: tuple[Pos,Pos]
    water_ratio_bounds: tuple[Pos,Pos]
    max_liquid_gas_ratio: Pos
    fan_curve: Curve|None=None

class Design(Strict):
    id: Name
    tower: Tower
    cells: Count
    total_flow_gpm: Pos
    floor_f: Num
    offset_f: Annotated[float,Field(ge=0,le=100)]
    cycles: Annotated[float,Field(gt=1,le=30)]
    drift_percent: Annotated[float,Field(ge=0,le=1)]

class Scenario(Strict):
    wet_bulb_f: Annotated[float,Field(ge=-100,le=150)]
    dry_bulb_f: Annotated[float,Field(ge=-100,le=180)]
    hours: Annotated[float,Field(ge=0,le=10000)]=0
    load_tons: Annotated[float,Field(ge=0,le=100000)]|None=None
    count: int|None=None
    forced_chillers: Count|None=None
    forced_cells: Count|None=None
    full_speed: bool=False

class Model(Strict):
    chiller: Chiller
    pump: Pump
    pressure_pa: Annotated[float,Field(ge=40000,le=110000)]|None=None
    designs: list[Design]=Field(min_length=1,max_length=20)
    load_curve: list[tuple[Num,Num]]=Field(default_factory=list,max_length=200)
    hold_load_curve_endpoints: bool=False
    scenarios: list[Scenario]=Field(default_factory=list,max_length=2000)
    sizing_points: list[Scenario]=Field(default_factory=list,max_length=4)
    loss_factor_per_f: Annotated[float,Field(gt=0,le=.01)]|None=None


def _c(f: float) -> float: return (f-32)/1.8

def _psat(t: float) -> float:
    k=t+273.15
    if k<=0: raise ValueError('Invalid absolute temperature')
    if t<.01:
        return math.exp(-5674.5359/k+6.3925247-.009677843*k+6.2215701e-7*k*k+2.0747825e-9*k**3-9.484024e-13*k**4+4.1635019*math.log(k))
    return math.exp(-5800.2206/k+1.3914993-.048640239*k+4.1764768e-5*k*k-1.4452093e-8*k**3+6.5459673*math.log(k))

def _sat_w(t: float, p: float) -> float:
    v=_psat(t)
    if v>=p: raise ValueError('Saturation exceeds barometric pressure')
    return .62198*v/(p-v)

def _h(t: float, w: float) -> float: return 1004.84*t+max(w,1e-5)*(2500940+1858.95*t)

def _evap(db: float, wb: float, p: float, air_cfm: float, heat_kw: float) -> float:
    if air_cfm<=0 or heat_kw<=0: return 0.0
    d,w=_c(db),_c(wb); ws=_sat_w(w,p)
    wi=((2501-2.381*w)*ws-(d-w))/(2501+1.805*d-4.186*w)
    if wi<0:
        v=_psat(d)*.0001; wi=.62198*v/(p-v)
    mass=air_cfm*.00047194745*p/(287*(d+273.15)*(1+1.6077687*max(wi,1e-5)))
    hout=_h(w,ws)+heat_kw*1000/mass
    lo=w; hi=90.0
    while _psat(hi)>=p: hi-=1
    if hi<=lo or _h(hi,_sat_w(hi,p))<hout: raise ValueError('Outlet saturation solve outside physical bounds')
    for _ in range(42):
        mid=(lo+hi)/2
        if _h(mid,_sat_w(mid,p))<hout: lo=mid
        else: hi=mid
    tout=(lo+hi)/2; wo=_sat_w(tout,p)
    t=max(4,(d+tout)/2); rho=1000*(1-(t+288.9414)/(508929.2*(t+68.12963))*(t-3.9863)**2)
    return max(0,mass*(wo/(1+wo)-wi/(1+wi))/rho)*15850.323141


def _approach(t: Tower, wb: float, range_f: float, wr: float, air: float) -> float:
    # YorkCalc coefficient order: liquid/gas exponent, range exponent, WB exponent.
    a,b=t.wet_bulb_bounds_c; x=min(b,max(a,_c(wb))); r=range_f/1.8; lg=wr/air
    xp=(1,x,x*x); rp=(1,r,r*r); lp=(1,lg,lg*lg)
    return 1.8*sum(t.york_coefficients[i*9+j*3+k]*lp[i]*rp[j]*xp[k] for i in range(3) for j in range(3) for k in range(3))


def _check_model(m: Model, d: Design) -> None:
    c=m.chiller;t=d.tower
    if not c.min_cws_f<c.max_cws_f or not c.min_flow_gpm<=c.max_flow_gpm or not t.min_gpm<=t.max_gpm: raise ValueError('Invalid equipment limits')
    if not t.free_convection_fraction<t.min_air_ratio: raise ValueError('Free convection fraction must be smaller than minimum fan ratio')
    for a,b in (t.wet_bulb_bounds_c,t.range_bounds_c,t.approach_bounds_c,t.water_ratio_bounds):
        if a>b: raise ValueError('Reversed tower model limits')
    if not 0<c.min_plr<=c.min_unload_plr<=c.max_plr: raise ValueError('Invalid PLR parameters')
    if not 0<d.total_flow_gpm/c.count<=100000: raise ValueError('Unreasonable per-chiller flow')


def _interp(curve: list[tuple[float, float]], x: float, hold: bool = False) -> float:
    if len(curve)<2: raise ValueError('Supply load_tons or at least two load-curve points')
    xs=[p[0] for p in curve]; i=bisect_left(xs,x)
    if i<len(xs) and xs[i]==x:return curve[i][1]
    if i==0 or i==len(xs):
        if hold:return curve[0 if i==0 else -1][1]
        raise ValueError('Load curve does not cover scenario dry bulb')
    x0,y0=curve[i-1];x1,y1=curve[i];return y0+(y1-y0)*(x-x0)/(x1-x0)


def _point(m: Model, d: Design, s: Scenario, pressure: float, curve: list[tuple[float, float]]) -> dict:
    c,t,pump=m.chiller,d.tower,m.pump
    wb,db=s.wet_bulb_f,s.dry_bulb_f
    if db<wb: raise ValueError('Dry bulb below wet bulb')
    tons=s.load_tons if s.load_tons is not None else _interp(curve,db,m.hold_load_curve_endpoints)
    if tons<0:raise ValueError('Negative cooling load')
    base=dict(wet_bulb_f=wb,dry_bulb_f=db,hours=s.hours,load_tons=tons)
    if tons==0:
        return dict(**base,chillers_on=0,cells_on=0,flow_gpm=0,water_flow_ratio=0,air_flow_ratio=0,fan_plr=0,range_f=0,cws_f=None,cwr_f=None,approach_f=None,chiller_kw=0,fan_kw=0,pump_kw=0,total_kw=0,heat_rejection_btuh=0,evaporation_gpm=0,drift_gpm=0,blowdown_gpm=0,makeup_gpm=0,loss_factor_makeup_gpm=0 if m.loss_factor_per_f else None,loss_factor_blowdown_gpm=0 if m.loss_factor_per_f else None,loss_factor_evaporation_gpm=0 if m.loss_factor_per_f else None,violations=[])
    load=tons*3.516852842; flow_per=d.total_flow_gpm/c.count
    target=max(d.floor_f,wb+d.offset_f,c.min_cws_f)
    if (s.forced_chillers and s.forced_chillers>c.count) or (s.forced_cells and s.forced_cells>d.cells): raise ValueError('Forced equipment count exceeds installed count')
    def chiller(n: int, cws: float) -> tuple[float, float, float, float]:
        cap=c.reference_kw*c.capft.value(_c(c.chilled_water_f),_c(cws))
        if cap<=0:raise ValueError('Nonpositive chiller capacity')
        raw=load/(n*cap); plr=min(raw,c.max_plr); cycling=min(1,plr/c.min_plr); operating=max(plr,c.min_unload_plr)
        kw=n*cap/c.cop*c.eirft.value(_c(c.chilled_water_f),_c(cws))*c.eirfplr.value(operating)*cycling
        if kw<0: raise ValueError('Negative chiller input')
        delivered=min(load,n*cap*c.max_plr)
        false=max(0,n*cap*operating*cycling-delivered)
        heat=delivered+false+kw*c.power_to_condenser
        return cap,raw,kw,heat
    def full(n: int, ncell: int) -> tuple[float, float]:
        flow=n*flow_per; wr=flow/ncell/t.nominal_gpm
        # Use clamped water ratio for numerical evaluation but flag any out-of-envelope operation.
        wr_eval=min(t.water_ratio_bounds[1],max(t.water_ratio_bounds[0],wr))
        def rhs(cws: float) -> float:
            _,_,_,heat=chiller(n,cws); ran=heat*3412.141633/(500*flow)
            return wb+_approach(t,wb,ran,wr_eval,1)
        # Fixed bracket with bounded bisection, no invented convergence.
        lo=wb-20;hi=max(wb+120,c.max_cws_f+50)
        if lo-rhs(lo)>0 or hi-rhs(hi)<0:raise ValueError('Full-speed temperature root not bracketed')
        for _ in range(32):
            mid=(lo+hi)/2
            if mid-rhs(mid)<0:lo=mid
            else:hi=mid
        return (lo+hi)/2,wr_eval
    def stage(n: int) -> tuple[int, float, float, float, float, float, int, float]:
        flow=n*flow_per
        ncell=s.forced_cells or d.cells
        effective_min=max(t.min_gpm,t.nominal_gpm*t.water_ratio_bounds[0])
        if s.forced_cells is None:
            while ncell>1 and flow/ncell<effective_min:ncell-=1
        cws_full,wr_eval=full(n,ncell)
        cws=cws_full if s.full_speed else max(target,cws_full)
        cap,raw,kw,heat=chiller(n,cws)
        # Smallest count based on available capacity alone, not max PLR.
        needed=min(c.count,max(1,math.ceil(load/cap-1e-10)))
        return ncell,cws,cap,raw,kw,heat,needed,wr_eval
    if s.forced_chillers:
        n=s.forced_chillers; state=stage(n); consistent=True
    else:
        state=None;consistent=False
        n=c.count
        for n in range(1,c.count+1):
            trial=stage(n)
            if trial[6]==n:
                state=trial;consistent=True;break
        if state is None:n=c.count;state=stage(n)
    ncell,cws,cap,raw,kw,heat,_needed,wr_eval=state
    flow=n*flow_per; wr=flow/ncell/t.nominal_gpm; ran=heat*3412.141633/(500*flow); cwr=cws+ran
    air=1.;plr=1.;fan_fraction=1.
    if not s.full_speed and cws>=target-1e-6:
        # Fixed hot-water inlet: solve tower range at full and min fan speed.
        def outlet(speed: float) -> float:
            lo=0.;hi=t.range_bounds_c[1]*1.8
            def f(r: float) -> float:return wb+_approach(t,wb,r,wr_eval,speed)+r-cwr
            if f(lo)>=0:return cwr
            if f(hi)<=0:return cwr-hi
            for _ in range(28):
                mid=(lo+hi)/2
                if f(mid)<0:lo=mid
                else:hi=mid
            return cwr-(lo+hi)/2
        on=outlet(1);off=cwr-t.free_convection_fraction*(cwr-on)
        if off<=cws:
            air=t.free_convection_fraction;plr=0.;fan_fraction=0.
        else:
            minimum=outlet(t.min_air_ratio)
            if minimum<cws and off>minimum:
                plr=max(0,min(1,(off-cws)/(off-minimum)))
                air=plr*t.min_air_ratio+(1-plr)*t.free_convection_fraction
                fan_fraction=plr*(t.fan_curve.value(t.min_air_ratio) if t.fan_curve else t.min_air_ratio**3)
            elif on<=cws+1e-5:
                lo=t.min_air_ratio;hi=1.
                for _ in range(30):
                    mid=(lo+hi)/2
                    if wb+_approach(t,wb,ran,wr_eval,mid)>cws:lo=mid
                    else:hi=mid
                air=(lo+hi)/2;fan_fraction=t.fan_curve.value(air) if t.fan_curve else air**3
    fan=ncell*t.full_fan_kw*max(0,fan_fraction)
    head=pump.static_head_ft+pump.friction_head_ft*(flow_per/pump.reference_gpm)**2
    pump_kw=n*flow_per*head/3960/pump.pump_efficiency*.7457/pump.motor_efficiency
    evap=_evap(db,wb,pressure,ncell*t.full_air_cfm*air,heat)
    drift=d.total_flow_gpm*ncell/d.cells*d.drift_percent/100*air
    blow=max(0,evap/(d.cycles-1)-drift)
    loss=None if m.loss_factor_per_f is None else m.loss_factor_per_f*flow*ran
    loss_blow: float | None = None
    loss_makeup: float | None = None
    if loss is not None:
        loss_blow=max(0,loss/(d.cycles-1)-drift)
        loss_makeup=loss+drift+loss_blow
    violations: list[str] = []
    def check(condition: bool, label: str) -> None:
        if not condition:violations.append(label)
    def between(x: float, b: tuple[float, float]) -> bool:return b[0]-1e-7<=x<=b[1]+1e-7
    check(consistent,'staging_inconsistent');check(raw<=c.max_plr+1e-7,'chiller_load_limit')
    check(between(cws,(c.min_cws_f,c.max_cws_f)),'chiller_cws_limit');check(between(flow_per,(c.min_flow_gpm,c.max_flow_gpm)),'chiller_flow_limit')
    check(between(flow/ncell,(t.min_gpm,t.max_gpm)),'cell_flow_limit');check(between(wr,t.water_ratio_bounds),'water_ratio_limit')
    check(between(ran/1.8,t.range_bounds_c),'range_limit');check(between((cws-wb)/1.8,t.approach_bounds_c),'approach_limit');check(wr/air<=t.max_liquid_gas_ratio+1e-7,'liquid_gas_limit')
    return dict(**base,chillers_on=n,cells_on=ncell,flow_gpm=flow,water_flow_ratio=wr,air_flow_ratio=air,fan_plr=plr,range_f=ran,cws_f=cws,cwr_f=cwr,approach_f=cws-wb,chiller_kw=kw,fan_kw=fan,pump_kw=pump_kw,total_kw=kw+fan+pump_kw,heat_rejection_btuh=heat*3412.141633,evaporation_gpm=evap,drift_gpm=drift,blowdown_gpm=blow,makeup_gpm=evap+drift+blow,loss_factor_makeup_gpm=loss_makeup,loss_factor_blowdown_gpm=loss_blow,loss_factor_evaporation_gpm=loss,available_chiller_capacity_tons=n*cap/3.516852842,violations=violations)


def _simulate(m: Model, scenarios: list[Scenario], pressure: float) -> list[dict]:
    if len({d.id for d in m.designs})!=len(m.designs):raise ValueError('Duplicate design IDs')
    if not scenarios or len(scenarios)>2000 or len(m.designs)*(len(scenarios)+len(m.sizing_points))*m.chiller.count>45000:raise ValueError('Scenario/staging work budget exceeded')
    if not 40000<=pressure<=110000:raise ValueError('Invalid station pressure')
    if any(s.hours<=0 or s.forced_cells or s.forced_chillers or s.full_speed for s in scenarios):raise ValueError('Annual scenario bins must have positive hours and normal staging')
    if any(s.hours!=0 for s in m.sizing_points):raise ValueError('Sizing points must have zero annual hours')
    curve=sorted(m.load_curve)
    if len(set(x for x,_y in curve))!=len(curve) or any(y<0 for _x,y in curve):raise ValueError('Invalid load curve')
    results=[]
    for d in m.designs:
        _check_model(m,d)
        rows=[_point(m,d,s,pressure,curve) for s in scenarios]
        sizing=[_point(m,d,s,pressure,curve) for s in m.sizing_points]
        violations=Counter(v for r in rows+sizing for v in r['violations'])
        summary: dict = dict(id=d.id,hours=math.fsum(r['hours'] for r in rows),violations=dict(violations),peak_coincident_kw=max(r['total_kw'] for r in rows),sizing_points=sizing)
        for k in ('chiller_kw','fan_kw','pump_kw','total_kw','evaporation_gpm','drift_gpm','blowdown_gpm','makeup_gpm','loss_factor_evaporation_gpm','loss_factor_blowdown_gpm','loss_factor_makeup_gpm'):
            summary[k.replace('_kw','_kwh').replace('_gpm','_kgal')]=None if rows[0][k] is None else math.fsum(r[k]*r['hours'] for r in rows)*(0.06 if k.endswith('_gpm') else 1)
        for k in ('makeup_gpm','blowdown_gpm','loss_factor_makeup_gpm','loss_factor_blowdown_gpm'):
            summary['peak_24h_'+k.replace('_gpm','_gal')]=None if rows[0][k] is None else max(r[k] for r in rows)*1440
        results.append(dict(summary=summary,scenarios=rows))
    return results

@tool
async def simulate_heat_rejection(model_path: str, output_path: str, context: ToolContext,
                                  weather_path: str|None=None) -> dict|ToolResult:
    """Evaluate supplied cooling tower/chiller/pump candidates over annual bins and separate sizing points. Bounded steady-state EIR/YorkCalc screening with a saturated-exit water balance and optional explicit loss factor. This is not a full EnergyPlus simulation or proof of design feasibility. It uses actual WB for outlet temperature and clamps WB and water ratio for correlation evaluation, reporting envelope violations. Complete scenario results are written to JSON, not returned in the model context.

    Args:
        model_path: Task JSON file (max 2 MiB). Use describe_heat_rejection_model for full JSON schema: chiller, pump, designs, load_curve, optional scenarios, sizing_points, pressure_pa, loss_factor_per_f. Curve coefficients must come from approved equipment data, in EnergyPlus order and Celsius for temperature curves. York coefficients are 27 terms ordered by liquid/gas exponent, range exponent, then WB exponent. Annual bins use normal staging, sizing points may force chiller/cell counts and full_speed. Loss factor is fraction of circulating flow per degree F, not percent.
        output_path: New task JSON file for each candidate summary and complete annual rows, distinct from model and weather inputs.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        weather_path: Optional JSON from build_weather_scenarios; supplies scenarios and station pressure if absent in model. Load curve must cover bin dry-bulb midpoints unless hold_load_curve_endpoints is explicitly true, or specify explicit scenario load_tons in model instead. Do not supply both sources of annual scenarios.

    Returns:
        Candidate counts, annual energy/water/peak demand summaries, counts of numeric and validity violations, and full JSON output path. Sizing points are excluded from annual rollups. Candidate ordering is not a global optimization. Peak 24h values are worst-bin rates times 1440, not reconstructed calendar days. Missing optional loss-factor outputs are null; zero-load temperature is undefined.
    """
    try:
        if output_path in (model_path,weather_path):raise ValueError('Output must differ from inputs')
        raw=await context.session.read_file(model_path)
        if len(raw)>2*1024*1024:raise ValueError('Model JSON exceeds budget')
        m=Model.model_validate_json(raw,strict=True);scenarios=m.scenarios;pressure=m.pressure_pa
        if weather_path:
            if scenarios:raise ValueError('Use one scenario source')
            raw=await context.session.read_file(weather_path)
            if len(raw)>1024*1024:raise ValueError('Weather JSON exceeds budget')
            w=json.loads(raw);scenarios=[Scenario.model_validate(x,strict=True) for x in w['scenarios']]
            if pressure is None:pressure=float(w['pressure_pa'])
        if pressure is None:raise ValueError('Station pressure is required')
        results=await asyncio.to_thread(_simulate,m,scenarios,pressure)
        data=json.dumps({'results':results},allow_nan=False,separators=(',',':'))
        if len(data)>9_000_000:raise ValueError('Output exceeds budget; reduce candidates per call')
        await context.session.write_file(output_path,data)
        summaries=[{k:v for k,v in r['summary'].items() if k!='sizing_points'} for r in results]
        return dict(output_path=output_path,candidate_count=len(results),scenario_count=len(scenarios),summaries=summaries,model_schema_note='Use describe_heat_rejection_model for full input schema')
    except (ValueError,KeyError,TypeError,OverflowError,ZeroDivisionError) as e:return ToolResult(False,str(e)[:500])

@tool
def describe_heat_rejection_model() -> dict:
    """Return the JSON schema of the bounded steady-state cooling-plant model for simulate_heat_rejection.

    Returns:
        Model schema including chiller EIR curves, pump, tower candidates, load curve, scenario and sizing point fields. All equipment data and validity limits must be provided by the caller.
    """
    return Model.model_json_schema()
