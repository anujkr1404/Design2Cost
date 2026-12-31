"""Parametric solid construction, independent numeric verification and cost estimates."""
from dataclasses import dataclass
from pathlib import Path
import tempfile
import math
import cadquery as cq
import plotly.graph_objects as go
from .drawing import Enclosure, DrawingError
from .bracket import Bracket, construct_bracket

MATERIALS={"Mild steel": (7850,85), "Aluminium": (2700,260)}

def construct(spec: Enclosure):
    if isinstance(spec, Bracket):
        return construct_bracket(spec)
    spec.validate()
    w,d,h,t=spec.width,spec.depth,spec.height,spec.thickness
    outer=cq.Workplane("XY").box(w,d,h,centered=(True,True,False))
    cavity=cq.Workplane("XY").box(w-2*t,d-2*t,h-t+.2,centered=(True,True,False)).translate((0,0,t))
    solid=outer.cut(cavity)
    for x,y in spec.centers:
        hole=cq.Workplane("XY").center(x,y).circle(spec.hole_diameter/2).extrude(t+.2)
        solid=solid.cut(hole)
    shape=solid.val()
    if not shape.isValid() or len(solid.solids().vals())!=1:
        raise DrawingError("CAD construction failed solid validity checks.")
    bounds=shape.BoundingBox()
    if any(abs(a-b)>1e-5 for a,b in zip((bounds.xlen,bounds.ylen,bounds.zlen),(w,d,h))):
        raise DrawingError("CAD bounding box does not match the drawing.")
    if not math.isclose(shape.Volume(),spec.expected_volume,rel_tol=1e-7,abs_tol=.001):
        raise DrawingError("CAD volume disagrees with the independent geometry formula.")
    return solid

def preview(solid, finish="Original teal", show_axes=True):
    """Render exact CAD triangles with deterministic face shading and true B-rep edges.

    Browser-computed triangle normals can create exaggerated triangular lighting
    artifacts around small openings. Planar triangles now receive the same
    color, independent of their shape, and the real solid is not altered.
    """
    shape=solid.val()
    vertices, triangles=shape.tessellate(.08, .06)
    points=[v.toTuple() for v in vertices]
    x,y,z=zip(*points)
    i,j,k=zip(*triangles)
    light=(-.32,-.60,.73)
    palette={"Original teal":((73,173,196),(15,65,84)), "Satin steel":((210,224,234),(84,103,120)), "Anodized blue":((91,169,239),(23,71,130)), "Graphite":((148,166,181),(47,58,75))}
    bright, dark=palette.get(finish,palette["Original teal"])
    colors=[]
    for ia,ib,ic in triangles:
        a,b,c=points[ia],points[ib],points[ic]
        u=tuple(bb-aa for aa,bb in zip(a,b)); v=tuple(cc-aa for aa,cc in zip(a,c))
        n=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
        length=math.sqrt(sum(nn*nn for nn in n))
        dot=sum(nn*ll for nn,ll in zip(n,light))/length if length>1e-12 else 0
        # Analytic lighting from geometry: same normal always receives the same color.
        shade=.18+.82*(dot+1)/2
        colors.append("rgb(%d,%d,%d)" % tuple(round(lo+(hi-lo)*shade) for hi,lo in zip(bright,dark)))
    fig=go.Figure(go.Mesh3d(x=list(x),y=list(y),z=list(z),i=list(i),j=list(j),k=list(k),
        facecolor=colors,flatshading=True,lighting=dict(ambient=1,diffuse=0,specular=0,fresnel=0),
        name="Validated CAD solid",hovertemplate="X %{x:.1f} mm<br>Y %{y:.1f} mm<br>Z %{z:.1f} mm<extra></extra>"))
    # Show topology, not triangle edges. These points are sampled from the actual
    # CAD edges, including the circular and rounded slot boundaries.
    ex=[]; ey=[]; ez=[]
    for edge in shape.Edges():
        points_on_edge,_=edge.sample(2 if edge.geomType()=="LINE" else 80)
        for p in points_on_edge:
            ex.append(p.x); ey.append(p.y); ez.append(p.z)
        ex.append(None); ey.append(None); ez.append(None)
    fig.add_trace(go.Scatter3d(x=ex,y=ey,z=ez,mode="lines",line=dict(color="#243e52",width=2),
        hoverinfo="skip",showlegend=False,visible=finish!="Original teal",name="CAD edges"))
    fig.update_layout(height=650,margin=dict(l=0,r=0,b=0,t=0),showlegend=False,
        scene=dict(xaxis=dict(title="Width (mm)",visible=show_axes,showbackground=False),
                   yaxis=dict(title="Depth (mm)",visible=show_axes,showbackground=False),
                   zaxis=dict(title="Height (mm)",visible=show_axes,showbackground=False),
                   bgcolor="rgba(0,0,0,0)" if finish=="Original teal" else "#F4F7FC",aspectmode="data",camera=dict(eye=dict(x=.75,y=-1.85,z=1.55),projection=dict(type="perspective" if finish=="Original teal" else "orthographic"))),
        paper_bgcolor="rgba(0,0,0,0)" if finish=="Original teal" else "#F4F7FC")
    return fig

def export(solid,fmt):
    if fmt not in ("step","stl"): raise ValueError("Unsupported export")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/f"enclosure.{fmt}"
        cq.exporters.export(solid,str(p))
        return p.read_bytes()

@dataclass(frozen=True)
class Rates:
    material_per_kg: float
    laser_per_mm: float=.08
    bend_per_operation: float=25
    setup_labor: float=100
    waste_pct: float=10

def estimate(spec,solid,rates):
    v=solid.val().Volume()
    density=MATERIALS[spec.material][0]
    net_kg=v/1e9*density
    sheet_area=v/spec.thickness/1e6
    waste_kg=net_kg*(1+rates.waste_pct/100)
    # Idealized cross-blank perimeter + circular base holes; an estimate, not a cut program.
    cutting_mm=spec.cutting_mm if isinstance(spec,Bracket) else 2*(spec.width+spec.depth)+8*(spec.height-spec.thickness)+spec.hole_count*math.pi*spec.hole_diameter
    bends=1 if isinstance(spec,Bracket) else 4
    rows=[
        {"Operation":"Material incl. waste","Quantity":round(waste_kg,5),"Unit":"kg","Rate (INR)":rates.material_per_kg,"Cost (INR)":round(waste_kg*rates.material_per_kg,2)},
        {"Operation":"Laser cutting estimate","Quantity":round(cutting_mm,3),"Unit":"mm","Rate (INR)":rates.laser_per_mm,"Cost (INR)":round(cutting_mm*rates.laser_per_mm,2)},
        {"Operation":"Bending","Quantity":bends,"Unit":"bends","Rate (INR)":rates.bend_per_operation,"Cost (INR)":round(bends*rates.bend_per_operation,2)},
        {"Operation":"Setup / labour","Quantity":1,"Unit":"job","Rate (INR)":rates.setup_labor,"Cost (INR)":round(rates.setup_labor,2)}
    ]
    return {"volume_mm3":v,"sheet_area_m2":sheet_area,"net_kg":net_kg,"material_kg":waste_kg,
            "cutting_mm":cutting_mm,"rows":rows,"total":round(sum(r["Cost (INR)"] for r in rows),2)}
