"""Generate data-driven standalone IFC4 extrusion scripts, without a native Agent dependency."""
import json
from typing import Annotated, Literal
from pydantic import Field, TypeAdapter, ValidationError

from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult
from tools.cad_bim.geometry import GeometryModel, Id
from tools.cad_bim.routing3d import XYZ, Size, Coord

Text = Annotated[str, Field(max_length=300)]
Scalar = bool | int | float | Text


class ExtrudedElement(GeometryModel):
    id: Id = Field(description="Stable unique element ID and IFC tag")
    ifc_class: Annotated[str, Field(pattern=r'^Ifc[A-Za-z0-9]{1,60}$')] = Field(description="Concrete IFC4 subtype of IfcElement, e.g. IfcFurniture or IfcPipeSegment")
    name: Text = Field(description="IFC element Name")
    object_type: Text | None = Field(default=None, description="IFC ObjectType, required for USERDEFINED where applicable")
    predefined_type: Annotated[str, Field(pattern=r'^[A-Z][A-Z0-9_]{0,59}$')] | None = Field(default=None, description="Caller-selected valid enumeration of concrete IFC class; omit where not applicable")
    base_center_mm: XYZ = Field(description="World centre of the starting profile in mm; rotation is about this centre")
    axis: Literal['+X','-X','+Y','-Y','+Z','-Z'] = Field(default='+Z', description="Extrusion axis in world coordinates")
    depth_mm: Size = Field(description="Extrusion length in mm")
    rectangle_mm: tuple[Size,Size] | None = Field(default=None, description="Full dimensions of local 2-D rectangular profile; first axis is RefDirection, second is perpendicular")
    radius_mm: Size | None = Field(default=None, description="Solid circular profile radius in mm, include insulation if modelling insulated outer envelope")
    rotation_deg: Coord = Field(default=0, description="Profile rotation around extrusion axis in degrees, right-handed; for +Z rotates about footprint centre")
    property_sets: dict[Id, dict[Id, Scalar]] = Field(default_factory=dict, description="Explicit named property sets and scalar values; booleans, integers, reals and text are typed in IFC")


# Standalone source uses only Python stdlib and IfcOpenShell (no Agent modules).
# Low-level geometry coordinates are already in project mm, unlike SI placement matrices.
_RUNTIME = r'''
import json
import math
from pathlib import Path
import sys
import uuid
import ifcopenshell
import ifcopenshell.guid
import ifcopenshell.validate


def build(data):
    f = ifcopenshell.file(schema="IFC4")
    def make(kind, **kwargs):
        return f.create_entity(kind, **kwargs)
    def guid(key):
        return ifcopenshell.guid.compress(uuid.uuid5(uuid.NAMESPACE_URL, "ifc-extrusion/" + data["project"] + "/" + key).hex)
    def point(v):
        return make("IfcCartesianPoint", Coordinates=tuple(float(x) for x in v))
    def direction(v):
        return make("IfcDirection", DirectionRatios=tuple(float(x) for x in v))
    def axis3(p, z=(0,0,1), x=(1,0,0)):
        return make("IfcAxis2Placement3D", Location=point(p), Axis=direction(z), RefDirection=direction(x))
    def place(p, parent=None, z=(0,0,1), x=(1,0,0)):
        return make("IfcLocalPlacement", PlacementRelTo=parent, RelativePlacement=axis3(p,z,x))
    def aggregate(parent, child, key):
        return make("IfcRelAggregates", GlobalId=guid(key), RelatingObject=parent, RelatedObjects=[child])
    units = make("IfcUnitAssignment", Units=[
        make("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE"),
        make("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE"),
        make("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE"),
        make("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")])
    model = make("IfcGeometricRepresentationContext", ContextType="Model", CoordinateSpaceDimension=3,
                 Precision=0.00001, WorldCoordinateSystem=axis3((0,0,0)))
    body = make("IfcGeometricRepresentationSubContext", ContextIdentifier="Body", ContextType="Model",
                ParentContext=model, TargetView="MODEL_VIEW")
    project = make("IfcProject", GlobalId=guid("project"), Name=data["project"], RepresentationContexts=[model], UnitsInContext=units)
    site = make("IfcSite", GlobalId=guid("site"), Name=data["site"], ObjectPlacement=place((0,0,0)), CompositionType="ELEMENT")
    building = make("IfcBuilding", GlobalId=guid("building"), Name=data["building"],
                    ObjectPlacement=place((0,0,0),site.ObjectPlacement), CompositionType="ELEMENT")
    floor_z = data["storey_elevation_mm"]
    floor = make("IfcBuildingStorey", GlobalId=guid("storey"), Name=data["storey"], Elevation=floor_z,
                 ObjectPlacement=place((0,0,floor_z),building.ObjectPlacement), CompositionType="ELEMENT")
    aggregate(project, site, "project/site")
    aggregate(site, building, "site/building")
    aggregate(building, floor, "building/storey")
    profile_origin=make("IfcAxis2Placement2D", Location=point((0,0)))
    origin3=axis3((0,0,0)); extrusion_direction=direction((0,0,1))
    products=[]
    for e in data["elements"]:
        axis_index="XYZ".index(e["axis"][1]); sign=1 if e["axis"][0]=="+" else -1
        z=tuple(sign if i==axis_index else 0 for i in range(3))
        first=next(i for i in range(3) if i!=axis_index)
        x0=tuple(1 if i==first else 0 for i in range(3))
        y0=(z[1]*x0[2]-z[2]*x0[1],z[2]*x0[0]-z[0]*x0[2],z[0]*x0[1]-z[1]*x0[0])
        angle=math.radians(e["rotation_deg"]); c=math.cos(angle); s=math.sin(angle)
        x=tuple(c*a+s*b for a,b in zip(x0,y0))
        p=list(e["base_center_mm"]); p[2]-=floor_z
        placement=place(p,floor.ObjectPlacement,z,x)
        if e["rectangle_mm"] is not None:
            w,h=e["rectangle_mm"]
            profile=make("IfcRectangleProfileDef", ProfileType="AREA", Position=profile_origin, XDim=w, YDim=h)
        else:
            profile=make("IfcCircleProfileDef", ProfileType="AREA", Position=profile_origin, Radius=e["radius_mm"])
        solid=make("IfcExtrudedAreaSolid", SweptArea=profile, Position=origin3,
                   ExtrudedDirection=extrusion_direction, Depth=e["depth_mm"])
        shape=make("IfcShapeRepresentation", ContextOfItems=body, RepresentationIdentifier="Body",
                   RepresentationType="SweptSolid", Items=[solid])
        representation=make("IfcProductDefinitionShape", Representations=[shape])
        product=make(e["ifc_class"], GlobalId=guid("element/"+e["id"]), Name=e["name"],
                     ObjectPlacement=placement, Representation=representation, Tag=e["id"])
        if not product.is_a("IfcElement"):
            raise ValueError("Not an IfcElement: "+e["ifc_class"])
        if e["object_type"] is not None: product.ObjectType=e["object_type"]
        if e["predefined_type"] is not None: product.PredefinedType=e["predefined_type"]
        products.append(product)
        for name, values in sorted(e["property_sets"].items()):
            props=[]
            for key,value in sorted(values.items()):
                kind = ("IfcBoolean" if isinstance(value,bool) else "IfcInteger" if isinstance(value,int)
                        else "IfcReal" if isinstance(value,float) else "IfcLabel")
                props.append(make("IfcPropertySingleValue", Name=key, NominalValue=f.create_entity(kind,value)))
            pset=make("IfcPropertySet", GlobalId=guid("pset/"+json.dumps([e["id"],name])), Name=name, HasProperties=props)
            make("IfcRelDefinesByProperties", GlobalId=guid("rel/"+json.dumps([e["id"],name])),
                 RelatedObjects=[product], RelatingPropertyDefinition=pset)
    make("IfcRelContainedInSpatialStructure", GlobalId=guid("containment"), RelatedElements=products, RelatingStructure=floor)
    # Stable timestamp and UUIDs; no randomness or current-time dependence.
    f.header.file_name.time_stamp="2000-01-01T00:00:00"
    return f


def main():
    model=build(DATA)
    out=Path(sys.argv[1] if len(sys.argv)>1 else DEFAULT_OUTPUT)
    out.parent.mkdir(parents=True,exist_ok=True)
    # Validate before replacing the requested deliverable; report bounded diagnostics.
    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log,express_rules=True)
    if log.statements:
        for issue in log.statements[:20]: print(str(issue.get("message",issue))[:2000],file=sys.stderr)
        raise SystemExit(f"IFC validation reported {len(log.statements)} issue(s); output not replaced")
    model.write(str(out))
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
'''


def _source(project,site,building,storey,storey_elevation_mm,elements,default_output):
    if len({e.id for e in elements})!=len(elements): raise ValueError("Duplicate element IDs")
    nprops=0
    for e in elements:
        if (e.rectangle_mm is None)==(e.radius_mm is None): raise ValueError(f"{e.id}: supply exactly one profile")
        if e.predefined_type=="USERDEFINED" and not e.object_type: raise ValueError(f"{e.id}: USERDEFINED needs ObjectType")
        for name, props in e.property_sets.items():
            if not props: raise ValueError(f"{e.id}: empty property set {name}")
            nprops+=len(props)
    if nprops>12000: raise ValueError("Property count exceeds 12000")
    data=dict(project=project,site=site,building=building,storey=storey,storey_elevation_mm=storey_elevation_mm,
              elements=[e.model_dump(mode="json") for e in elements])
    payload=json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(',',':'))
    if len(payload)>2_000_000: raise ValueError("Embedded input exceeds 2 MB")
    # JSON is represented as a quoted Python literal, never as source expressions.
    source='"""Standalone IFC4 model with embedded caller-supplied geometry."""\nimport json\nDATA = json.loads('+repr(payload)+')\nDEFAULT_OUTPUT = '+repr(default_output)+'\n'+_RUNTIME
    compile(source,"generated_ifc_script.py","exec")
    return source


@tool
async def write_ifc_extrusion_script(path: str, project: Id, context: ToolContext,
                                     elements: Annotated[list[ExtrudedElement],Field(min_length=1,max_length=1500)] | None = None,
                                     elements_json_path: str | None = None,
                                     site: Id = "Site", building: Id = "Building", storey: Id = "Storey",
                                     storey_elevation_mm: Coord = 0, default_output: str = "output/model.ifc") -> dict | ToolResult:
    """Write a standalone Python IFC4 authoring script into the task container. Embeds only caller-supplied literal data and builds one project/site/building/storey with rectangular or circular extruded IfcElement solids, explicit IFC classes, profile orientation and scalar property sets. Project length units are mm; no SI-matrix conversion is needed. Runtime imports only stdlib and task-provided IfcOpenShell and performs EXPRESS validation before writing IFC to argv[1] or default_output. This is a generic solid model scaffold, not automatic task reconstruction, clash validation, ports, material layers, hollow pipes, or a guarantee of task-specific class/pset contract. Use task Bash to run and verify it.

    Args:
        path: Task path of generated .py script, overwritten if present.
        project: Project name.
        context: Harness-injected context for reading and writing task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        elements: Inline element specifications, up to 1500; each exactly one profile. Mutually exclusive with elements_json_path.
        elements_json_path: Task-side UTF-8 JSON file containing the same list of element specifications, up to 2 MB. Allows incremental preparation with Bash without repeating large arrays in model context.
        site: Site name.
        building: Building name.
        storey: Single storey name.
        storey_elevation_mm: Storey world elevation in mm; element base centres remain absolute world coordinates.
        default_output: IFC output path used by script if no CLI argument supplied.

    Returns:
        Script path, bytes written and element count. The script is syntax-checked but not executed by this tool.
    """
    try:
        if not path.endswith('.py'): raise ValueError("Script path must end in .py")
        if (elements is None)==(elements_json_path is None): raise ValueError("Supply exactly one of elements or elements_json_path")
        if elements_json_path is not None:
            raw=await context.session.read_file(elements_json_path)
            if len(raw)>2_000_000: raise ValueError("Element JSON exceeds 2 MB")
            elements=TypeAdapter(Annotated[list[ExtrudedElement],Field(min_length=1,max_length=1500)]).validate_json(raw,strict=True)
        if elements is None: raise ValueError("Missing element specifications")
        source=_source(project,site,building,storey,storey_elevation_mm,elements,default_output)
        count=await context.session.write_file(path,source)
        return dict(path=path,bytes=count,elements=len(elements),note="Run the script with task-provided IfcOpenShell; verify schema, geometry and task-specific requirements separately.")
    except ValidationError as exc:
        return ToolResult(False,f"Invalid element JSON ({exc.error_count()} errors); verify element schema")
    except (ValueError,TypeError) as exc: return ToolResult(False,str(exc))
