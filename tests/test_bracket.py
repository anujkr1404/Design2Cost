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

def test_preview_has_uniform_planar_color_and_true_edges():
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
    assert len(fig.data[1].x)>30

def test_finish_is_visual_only():
    from design2cost.engine import preview
    p=Path(__file__).resolve().parents[1]/"data/motor_mount_bracket.pdf"
    b,_=read_design(p.read_bytes()); solid=construct(b)
    steel=preview(solid,"Satin steel",False)
    blue=preview(solid,"Anodized blue",True)
    assert steel.data[0].facecolor!=blue.data[0].facecolor
    assert steel.data[0].x==blue.data[0].x
    assert steel.data[0].i==blue.data[0].i
    assert steel.layout.scene.xaxis.visible is False
    assert blue.layout.scene.xaxis.visible is True
