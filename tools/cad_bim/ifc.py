"""Small IFC4 STEP writer for extruded site massing; no native BIM dependency."""
import asyncio
import json
import math
import uuid
from datetime import datetime, UTC
from typing import Annotated
from pydantic import Field
from shapely.geometry.polygon import orient
from tools.cad_bim.geometry import GeometryModel, Id, Ring, Number, polygon, line, unique, fail
from tools.cad_bim.networks import NetworkLine, NetworkGraph, validate_graph
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


class SiteBuilding(GeometryModel):
    id: Id = Field(description="Unique building ID, also used in the graph")
    type: Id = Field(description="Program or use classification")
    polygon: Ring = Field(description="Simple footprint vertices in world metres; no holes")
    top_z_m: Number = Field(description="Top of solid above grade, zero allowed for below-grade works")
    base_z_m: Number = Field(default=0, description="Base elevation of solid in metres; must be below top")
    phase: Annotated[int, Field(ge=1,le=100)] = Field(default=1, description="Construction phase")
    storeys: Annotated[int, Field(ge=0,le=100)] = Field(default=1, description="Number of actual IfcBuildingStorey entities; use zero for non-storeyed works if permitted")


_ALPHABET="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def _guid():
    # IFC's 22-character base-64 encoding of the unsigned 128-bit UUID.
    n=uuid.uuid4().int
    return "'"+"".join(_ALPHABET[(n>>shift)&63] for shift in range(126,-1,-6))+"'"


def _text(value):
    # STEP strings use doubled apostrophes and X2 UTF-16 hex escapes for
    # non-ASCII/control characters. Encode backslash as well to avoid directives.
    out=[]
    for c in value:
        if c=="'": out.append("''")
        elif 32<=ord(c)<=126 and c!="\\": out.append(c)
        else: out.append("\\X2\\"+c.encode("utf-16-be").hex().upper()+"\\X0\\")
    return "'"+"".join(out)+"'"


def _real(x):
    if not math.isfinite(x): raise ValueError("IFC coordinates and quantities must be finite")
    s=format(x,'.17g').upper()
    if 'E' in s:
        a,b=s.split('E');return (a if '.' in a else a+'.')+'E'+b
    return s if '.' in s else s+'.'


def _list(items): return '('+','.join(items)+')'


class _Step:
    def __init__(self): self.rows=[]
    def add(self,kind,*args):
        ref=f'#{len(self.rows)+1}'
        self.rows.append(ref+'='+kind+'('+','.join(args)+');')
        return ref
    def point(self,coords): return self.add('IFCCARTESIANPOINT',_list(_real(x) for x in coords))
    def aggregate(self,parent,children):
        if children: self.add('IFCRELAGGREGATES',_guid(),'$','$','$',parent,_list(children))
    def props(self,obj,name,values):
        props=[self.add('IFCPROPERTYSINGLEVALUE',_text(key),'$',value,'$') for key,value in values]
        pset=self.add('IFCPROPERTYSET',_guid(),'$',_text(name),'$',_list(props))
        self.add('IFCRELDEFINESBYPROPERTIES',_guid(),'$','$','$',_list([obj]),pset)
    def render(self):
        date=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%S')
        return ('ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION((\'ViewDefinition[DesignTransferView]\'),\'2;1\');\n'
                +"FILE_NAME('site.ifc','"+date+"',(''),(''),'PLE-EngineerAgent','PLE-EngineerAgent','');\n"
                +"FILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"+'\n'.join(self.rows)+'\nENDSEC;\nEND-ISO-10303-21;\n').encode('ascii')


def _build(name, buildings, networks, graph, layout_pset_name, network_pset_name):
    unique(buildings);unique(networks)
    if layout_pset_name==network_pset_name: raise ValueError("Property set names must be distinct")
    for n in networks:
        line(n.geom)
        if n.type=='road' and not n.width_m: raise ValueError("Road network requires positive width_m")
    if graph is None:
        if networks: raise ValueError("Supply graph when embedding networks")
        graph=NetworkGraph(nodes=[b.id for b in buildings],edges=[])
    validate_graph(graph,networks,[b.id for b in buildings])
    if network_pset_name=='DCD_Networks':
        by_id={n.id:n for n in networks}
        for e in graph.edges:
            if e.type in ('power_feed','utility_feed') and (e.via is None or by_id[e.via].type!='mv_power'):
                raise ValueError("DCD power edges must reference an mv_power line")
    s=_Step()
    metre=s.add('IFCSIUNIT','*','.LENGTHUNIT.','$','.METRE.')
    area=s.add('IFCSIUNIT','*','.AREAUNIT.','$','.SQUARE_METRE.')
    volume=s.add('IFCSIUNIT','*','.VOLUMEUNIT.','$','.CUBIC_METRE.')
    units=s.add('IFCUNITASSIGNMENT',_list([metre,area,volume]))
    origin=s.point((0,0,0));z=s.add('IFCDIRECTION','(0.,0.,1.)');x=s.add('IFCDIRECTION','(1.,0.,0.)')
    axis=s.add('IFCAXIS2PLACEMENT3D',origin,z,x)
    context=s.add('IFCGEOMETRICREPRESENTATIONCONTEXT','$',"'Model'",'3','1.E-5',axis,'$')
    body=s.add('IFCGEOMETRICREPRESENTATIONSUBCONTEXT',"'Body'","'Model'",'*','*','*','*',context,'$','.MODEL_VIEW.','$')
    project=s.add('IFCPROJECT',_guid(),'$',_text(name),'$','$','$','$',_list([context]),units)
    site_placement=s.add('IFCLOCALPLACEMENT','$',axis)
    site=s.add('IFCSITE',_guid(),'$',_text(name+' site'),'$','$',site_placement,'$','$','.ELEMENT.','$','$','$','$','$')
    s.aggregate(project,[site]);refs=[];metrics=[]
    for b in buildings:
        p=orient(polygon(b.polygon),sign=1.0)
        depth=b.top_z_m-b.base_z_m
        if depth<=1e-8: raise ValueError("Building top must exceed base elevation")
        if b.storeys>1 and b.top_z_m<=max(0,b.base_z_m): raise ValueError("Multi-storey solid must have positive above-grade height")
        # IFC polylines use repeated first point reference to close the profile.
        coords=list(p.exterior.coords)[:-1]
        if any(math.dist(a,c)<1e-8 for a,c in zip(coords,coords[1:]+coords[:1], strict=True)): raise ValueError("Footprint has duplicate or near-duplicate vertices")
        points=[s.point(pt) for pt in coords]
        curve=s.add('IFCPOLYLINE',_list([*points, points[0]]))
        profile=s.add('IFCARBITRARYCLOSEDPROFILEDEF','.AREA.','$',curve)
        pos=s.add('IFCAXIS2PLACEMENT3D',s.point((0,0,b.base_z_m)),z,x)
        solid=s.add('IFCEXTRUDEDAREASOLID',profile,pos,z,_real(depth))
        shape=s.add('IFCSHAPEREPRESENTATION',body,"'Body'","'SweptSolid'",_list([solid]))
        rep=s.add('IFCPRODUCTDEFINITIONSHAPE','$','$',_list([shape]))
        placement=s.add('IFCLOCALPLACEMENT',site_placement,axis)
        building=s.add('IFCBUILDING',_guid(),'$',_text(b.id),'$','$',placement,rep,'$','.ELEMENT.','$','$','$')
        refs.append(building);storeys=[]
        first=max(0,b.base_z_m) if b.top_z_m>=0 else b.base_z_m
        for i in range(b.storeys):
            elevation=first+i*(b.top_z_m-first)/max(1,b.storeys)
            if not b.base_z_m<=elevation<=b.top_z_m: raise ValueError("Storey elevation outside solid")
            storey_axis=s.add('IFCAXIS2PLACEMENT3D',s.point((0,0,elevation)),z,x)
            storey_placement=s.add('IFCLOCALPLACEMENT',placement,storey_axis)
            storeys.append(s.add('IFCBUILDINGSTOREY',_guid(),'$',_text(f'{b.id}_S{i+1}'),'$','$',storey_placement,'$','$','.ELEMENT.',_real(elevation)))
        s.aggregate(building,storeys)
        gfa=p.area*b.storeys
        values=[('LayoutId','IFCTEXT('+_text(b.id)+')'),('LayoutType','IFCTEXT('+_text(b.type)+')'),
                ('Phase',f'IFCINTEGER({b.phase})'),('HeightM','IFCREAL('+_real(b.top_z_m)+')')]
        if b.storeys: values.append(('GrossFloorAreaM2','IFCREAL('+_real(gfa)+')'))
        s.props(building,layout_pset_name,values)
        metrics.append({'id':b.id,'area_m2':p.area,'top_z_m':b.top_z_m,'storeys':b.storeys,'gfa_m2':gfa})
    s.aggregate(site,refs)
    payload=json.dumps({'networks':[n.model_dump(mode='json',exclude_none=True) for n in networks],
                        'graph':graph.model_dump(mode='json',exclude_none=True)},ensure_ascii=True,allow_nan=False,separators=(',',':'))
    s.props(site,network_pset_name,[('json','IFCTEXT('+_text(payload)+')')])
    return s.render(),metrics


@tool
async def create_ifc_site_model(path: str, name: Id,
                                buildings: Annotated[list[SiteBuilding], Field(min_length=1,max_length=40)],
                                context: ToolContext,
                                networks: Annotated[list[NetworkLine],Field(max_length=60)] | None = None,
                                graph: NetworkGraph | None = None,
                                layout_pset_name: Id = 'DCD_Layout',
                                network_pset_name: Id = 'DCD_Networks') -> dict | ToolResult:
    """Generate a small raw IFC4 STEP site massing model with SI metre units, one project/site, true extruded IfcBuilding solids, storeys, and identity property sets. The default DCD property-set names match the published site-layout interchange convention; network/graph data are embedded JSON, not physical road or cable solids. Validates supplied input structure, not design feasibility or IFC tessellation. Writes via TaskBridge; no BIM library is needed in the task container. Remote write failure may leave a partial file.

    Args:
        path: Destination IFC file in task container; must end in .ifc. Overwrites existing file after generation succeeds.
        name: Project name.
        buildings: Program buildings with exterior world-coordinate footprints, vertical extents, phases and storey counts. For an at-grade top of zero set a negative base elevation.
        context: Harness-injected context for writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        networks: Optional road/utility centreline records, widths and phase tags; provide graph when nonempty.
        graph: Graph nodes including all building IDs and typed connectivity edges; omitted only for a building-only model.
        layout_pset_name: Identity property-set name on each building.
        network_pset_name: JSON network property-set name on site.

    Returns:
        Destination path, bytes written, building areas/heights/storeys/GFA and network count. Geometry is not independently tessellated; external IFC parser validation is recommended.
    """
    if not path.lower().endswith('.ifc'): return ToolResult(False,'Destination must end in .ifc')
    try:
        data,metrics=await asyncio.to_thread(_build,name,buildings,networks or [],graph,layout_pset_name,network_pset_name)
    except ValueError as exc: return fail(exc)
    if len(data)>5*1024*1024: return ToolResult(False,'IFC exceeds 5 MiB output limit')
    count=await context.session.write_file(path,data)
    return {'path':path,'bytes_written':count,'buildings':metrics,'network_count':len(networks or []),'schema':'IFC4','validation':'Input checks only; not independently tessellated'}
