from pathlib import Path
import pytest
import cadquery as cq
from design2cost.bracket import Bracket, make_bracket, read_design
from design2cost.drawing import DrawingError
from design2cost.engine import construct, estimate, Rates, export

def test_bracket_dimensions_and_cad():
    p=Path(__file__).resolve().parents[1]/"data/motor_mount_bracket.pdf"
    b,e=read_design(p.read_bytes())
    assert (b.width,b.depth,b.height,b.thickness)==(140,100,90,6)
    assert e["verified_holes"]==5 and e["verified_slots"]==2
    s=construct(b)
    v=s.val()
    assert v.Volume()==pytest.approx(b.expected_volume)
    assert v.isValid()
    for x,z,dia in b.hole_centers:
        assert not v.isInside(cq.Vector(x,b.depth/2-b.thickness/2,z),1e-7)
    for x,y in b.slot_centers:
        assert not v.isInside(cq.Vector(x,y,b.thickness/2),1e-7)
    assert v.isInside(cq.Vector(0,0,b.thickness/2),1e-7)
    c=estimate(b,s,Rates(85))
    assert c["rows"][2]["Quantity"]==1
    assert c["net_kg"]==pytest.approx(b.expected_volume/1e9*7850)
    assert b"ISO-10303-21" in export(s,"step")

def test_bracket_slot_conflict(tmp_path):
    p=tmp_path/"bad.pdf"
    make_bracket(p,wrong_slot=True)
    with pytest.raises(DrawingError,match="Slot position"):
        read_design(p.read_bytes())

def test_bracket_missing_dimensions(tmp_path):
    p=tmp_path/"bad.pdf"
    make_bracket(p,omit="THICKNESS")
    with pytest.raises(DrawingError,match="THICKNESS"):
        read_design(p.read_bytes())

def test_preview_has_uniform_planar_color():
    from design2cost.engine import preview
    p=Path(__file__).resolve().parents[1]/"data/motor_mount_bracket.pdf"
    b,_=read_design(p.read_bytes())
    fig=preview(construct(b))
    mesh=fig.data[0]
    face_indices=[n for n,(a,c,d) in enumerate(zip(mesh.i,mesh.j,mesh.k))
                  if all(abs(mesh.z[i]-b.thickness)<1e-6 for i in (a,c,d))]
    assert len(face_indices)>10
    assert len({mesh.facecolor[i] for i in face_indices})==1
    assert mesh.lighting.ambient==1 and mesh.lighting.diffuse==0
    assert len(fig.data)==1

def test_axes_are_visual_only():
    from design2cost.engine import preview
    p=Path(__file__).resolve().parents[1]/"data/motor_mount_bracket.pdf"
    b,_=read_design(p.read_bytes()); solid=construct(b)
    off=preview(solid,False)
    on=preview(solid,True)
    assert off.data[0].facecolor==on.data[0].facecolor
    assert off.data[0].x==on.data[0].x
    assert off.data[0].i==on.data[0].i
    assert off.layout.scene.xaxis.visible is False
    assert on.layout.scene.xaxis.visible is True


def test_exact_hover_measurements():
    from design2cost.engine import edge_measurements, preview
    from design2cost.drawing import Enclosure
    b=Bracket()
    solid=construct(b)
    items=edge_measurements(solid)
    labels=[label for _,label in items]
    assert any("Overall width<br>Length: 140.00 mm" in label for label in labels)
    assert any("Overall depth<br>Length: 100.00 mm" in label for label in labels)
    assert any("Radius: 19.00 mm" in label and "Diameter: 38.00 mm" in label for label in labels)
    assert any("Radius: 3.50 mm" in label and "Diameter: 7.00 mm" in label for label in labels)
    assert any("Overall length: 32.00 mm" in label and "Width: 10.00 mm" in label and "End radius: 5.00 mm" in label for label in labels)
    assert all(len(points)>=5 for points,_ in items)
    fig=preview(solid,True,True)
    assert fig.data[0].hoverinfo=="skip"
    assert len(fig.data)==2
    assert fig.data[1].hovertemplate=="%{text}<extra></extra>"
    assert len(preview(solid,True,False).data)==1
    other=edge_measurements(construct(Enclosure(hole_diameter=8)))
    assert any("Diameter: 8.00 mm" in label and "Radius: 4.00 mm" in label for _,label in other)
