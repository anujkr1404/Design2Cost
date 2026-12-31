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

def edge_measurements(solid, display_offset=0.0):
    """Read exact lengths and opening sizes from the CAD topology, not the mesh."""
    shape=solid.val()
    bounds=shape.BoundingBox()
    adjacent_faces={}
    cutouts={}
    for face in shape.Faces():
        for edge in face.Edges():
            key=edge.hashCode()
            adjacent_faces.setdefault(key,[]).append(face)
        if face.geomType()!="PLANE":
            continue
        for wire in face.innerWires():
            edges=wire.Edges()
            radii=[e.radius() for e in edges if e.geomType()=="CIRCLE"]
            if len(edges)==1 and len(radii)==1:
                r=radii[0]
                description=f"Circular opening<br>Diameter: {2*r:.2f} mm<br>Radius: {r:.2f} mm"
            elif len(edges)==4 and len(radii)==2 and all(e.geomType() in ("LINE","CIRCLE") for e in edges) and math.isclose(radii[0],radii[1],abs_tol=1e-6):
                box=wire.BoundingBox()
                dims=sorted([box.xlen,box.ylen,box.zlen],reverse=True)
                description=f"Slotted cutout<br>Overall length: {dims[0]:.2f} mm<br>Width: {dims[1]:.2f} mm<br>End radius: {radii[0]:.2f} mm"
            else:
                continue
            for edge in edges:
                cutouts[edge.hashCode()]=description
    results=[]
    for edge in shape.Edges():
        key=edge.hashCode()
        # Ignore single-face seams that are not a material boundary.
        faces=adjacent_faces.get(key,[])
        if len(faces)<2:
            continue
        length=edge.Length()
        if length<1e-7:
            continue
        kind=edge.geomType()
        label=cutouts.get(key)
        if label is None:
            if kind=="LINE":
                b=edge.BoundingBox()
                spans=(b.xlen,b.ylen,b.zlen)
                axis=max(range(3),key=lambda n: spans[n])
                names=("Overall width","Overall depth","Overall height")
                extent=(bounds.xlen,bounds.ylen,bounds.zlen)[axis]
                name=names[axis] if math.isclose(length,extent,abs_tol=1e-5) and math.isclose(length,spans[axis],abs_tol=1e-5) else "Straight edge"
                label=f"{name}<br>Length: {length:.2f} mm"
            elif kind=="CIRCLE":
                r=edge.radius()
                label=f"Circular edge<br>Radius: {r:.2f} mm<br>Diameter: {2*r:.2f} mm<br>Arc length: {length:.2f} mm"
            else:
                label=f"{kind.title()} edge<br>Length: {length:.2f} mm"
        elif label.startswith("Slotted"):
            label+=f"<br>Hovered edge length: {length:.2f} mm"
        n=max(5,min(160,math.ceil(length/1.25)+1))
        samples=[edge.positionAt(i/(n-1)) for i in range(n)]
        # Slightly lift only the visual highlight along the adjacent face normals.
        # Coincident lines and mesh triangles otherwise fight for the same depth pixels.
        points=[]
        for point in samples:
            if display_offset:
                normal=cq.Vector(0,0,0)
                for face in faces:
                    normal=normal.add(face.normalAt(point))
                if normal.Length>1e-9:
                    point=point.add(normal.normalized().multiply(display_offset))
            points.append(point.toTuple())
        results.append((points,label))
    return results

def preview(solid, show_axes=True, show_measurements=False):
    """Render exact CAD triangles with deterministic face shading.

    Browser-computed triangle normals can create exaggerated triangular lighting
    artifacts around small openings. Planar triangles now receive the same
    color, independent of their shape, and the real solid is not altered.
    """
    shape=solid.val()
    vertices, triangles=shape.tessellate(.025, .035)
    points=[v.toTuple() for v in vertices]
    x,y,z=zip(*points)
    i,j,k=zip(*triangles)
    light=(-.38,-.30,.875)
    bright, dark=(235,237,240),(75,80,87)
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
        name="Validated CAD solid",hoverinfo="skip" if show_measurements else None,hovertemplate=None if show_measurements else "X %{x:.1f} mm<br>Y %{y:.1f} mm<br>Z %{z:.1f} mm<extra></extra>"))
    if show_measurements:
        mx,my,mz,labels=[],[],[],[]
        for points,label in edge_measurements(solid,display_offset=.12):
            for xx,yy,zz in points:
                mx.append(xx); my.append(yy); mz.append(zz); labels.append(label)
            mx.append(None); my.append(None); mz.append(None); labels.append("")
        fig.add_trace(go.Scatter3d(x=mx,y=my,z=mz,mode="lines+markers",
            line=dict(color="#267AB7",width=2.5),marker=dict(color="#267AB7",size=1.3,opacity=1),
            text=labels,hovertemplate="%{text}<extra></extra>",name="CAD edge measurements",
            hoverlabel=dict(bgcolor="#14263F",font=dict(color="#FFFFFF",size=14))))
    axis=dict(visible=show_axes,showspikes=False,showbackground=False,gridcolor="#405269",zerolinecolor="#8496AB",tickfont=dict(color="#CFD9E5"),title=dict(font=dict(color="#E2EAF4")))
    fig.update_layout(height=650,margin=dict(l=0,r=0,b=0,t=0),showlegend=False,font=dict(color="#E2EAF4"),
        scene=dict(xaxis={**axis,"title":dict(text="Width (mm)",font=dict(color="#E2EAF4"))},
                   yaxis={**axis,"title":dict(text="Depth (mm)",font=dict(color="#E2EAF4"))},
                   zaxis={**axis,"title":dict(text="Height (mm)",font=dict(color="#E2EAF4"))},
                   bgcolor="#202D3E",aspectmode="data",camera=dict(eye=dict(x=.75,y=-1.85,z=1.55),projection=dict(type="perspective"))),
        paper_bgcolor="#202D3E")
    return fig

def export(solid,fmt):
    if fmt not in ("step","stl"): raise ValueError("Unsupported export")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/f"enclosure.{fmt}"
        cq.exporters.export(solid,str(p))
        return p.read_bytes()

@dataclass(frozen=True)
class Rates:
    material_per_kg: float | None
    laser_per_mm: float | None=.08
    bend_per_operation: float | None=25
    setup_labor: float | None=100
    waste_pct: float=10

_DEFAULT_DENSITY=object()

def estimate(spec,solid,rates,*,density_kg_m3=_DEFAULT_DENSITY):
    v=solid.val().Volume()
    density=MATERIALS.get(spec.material,(None,None))[0] if density_kg_m3 is _DEFAULT_DENSITY else density_kg_m3
    def valid(value,positive=False):
        return value is not None and math.isfinite(value) and (value>0 if positive else value>=0)
    if not valid(density,True):
        density=None
    net_kg=v/1e9*density if density is not None else None
    sheet_area=v/spec.thickness/1e6
    if not valid(rates.waste_pct) or rates.waste_pct>100:
        raise ValueError("Material waste must be between 0 and 100%.")
    waste_kg=net_kg*(1+rates.waste_pct/100) if net_kg is not None else None
    # Idealized cross-blank perimeter + circular base holes; an estimate, not a cut program.
    cutting_mm=spec.cutting_mm if isinstance(spec,Bracket) else 2*(spec.width+spec.depth)+8*(spec.height-spec.thickness)+spec.hole_count*math.pi*spec.hole_diameter
    bends=1 if isinstance(spec,Bracket) else 4
    assumptions=[
        ("Material incl. waste",waste_kg,"kg",rates.material_per_kg,5),
        ("Laser cutting estimate",cutting_mm,"mm",rates.laser_per_mm,3),
        ("Bending",bends,"bends",rates.bend_per_operation,0),
        ("Setup / labour",1,"job",rates.setup_labor,0),
    ]
    rows=[]; missing=[]
    if density is None:
        missing.append(f"Density for {spec.material}")
    for operation,quantity,unit,rate,precision in assumptions:
        if not valid(rate):
            missing.append(f"{operation} rate")
            rate=None
        amount=round(quantity*rate,2) if quantity is not None and rate is not None else None
        rows.append({"Operation":operation,"Quantity":round(quantity,precision) if quantity is not None else None,
            "Unit":unit,"Rate (INR)":rate,"Cost (INR)":amount,
            "Status":"Priced" if amount is not None else "Missing input"})
    subtotal=round(sum(row["Cost (INR)"] for row in rows if row["Cost (INR)"] is not None),2)
    return {"volume_mm3":v,"sheet_area_m2":sheet_area,"density_kg_m3":density,"net_kg":net_kg,"material_kg":waste_kg,
            "cutting_mm":cutting_mm,"bend_count":bends,"rows":rows,"known_subtotal":subtotal,
            "missing_inputs":missing,"total":subtotal if not missing else None}
