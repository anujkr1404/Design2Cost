from pathlib import Path
import math
import pytest
import cadquery as cq
from design2cost.drawing import Enclosure, DrawingError, read_drawing, make_sample
from design2cost.engine import construct, estimate, Rates, export, preview

DATA=Path(__file__).resolve().parents[1]/"data"
def parse(name): return read_drawing((DATA/name).read_bytes())

def test_complete():
    spec,evidence=parse("enclosure_complete.pdf")
    assert (spec.width,spec.depth,spec.height,spec.thickness)==(120,80,40,2)
    assert evidence["verified_holes"]==4
    assert evidence["validated_views"]==["Top","Front","Right"]
    assert evidence["vector_paths"]>8

def test_alternate():
    spec,_=parse("enclosure_alternate.pdf")
    assert (spec.width,spec.depth,spec.height,spec.thickness,spec.material)==(160,90,45,2.5,"Aluminium")
    assert construct(spec).val().isValid()

def test_incomplete():
    with pytest.raises(DrawingError,match="THICKNESS"):
        parse("enclosure_incomplete.pdf")

def test_conflicting():
    with pytest.raises(DrawingError,match="placement"):
        parse("enclosure_conflicting.pdf")

def test_not_pdf():
    with pytest.raises(DrawingError):
        read_drawing(b"not a PDF")

def test_invalid_holes():
    with pytest.raises(DrawingError):
        Enclosure(hole_inset_x=1).validate()

def test_real_solid_and_volume():
    spec,_=parse("enclosure_complete.pdf")
    s=construct(spec)
    shape=s.val()
    assert shape.isValid()
    assert len(s.solids().vals())==1
    assert shape.BoundingBox().xlen==pytest.approx(120)
    assert shape.BoundingBox().ylen==pytest.approx(80)
    assert shape.BoundingBox().zlen==pytest.approx(40)
    expected=120*80*40-116*76*38-4*math.pi*2.5**2*2
    assert shape.Volume()==pytest.approx(expected,rel=1e-7)
    # Hole center is not solid; neighboring material is solid.
    for x,y in spec.centers:
        assert not shape.isInside(cq.Vector(x,y,1),1e-7)
    assert shape.isInside(cq.Vector(0,0,1),1e-7)
    assert not shape.isInside(cq.Vector(0,0,20),1e-7)

def test_cost_and_repricing():
    spec,_=parse("enclosure_complete.pdf")
    solid=construct(spec)
    c=estimate(spec,solid,Rates(85))
    expected=spec.expected_volume/1e9*7850
    assert c["net_kg"]==pytest.approx(expected)
    assert c["material_kg"]==pytest.approx(expected*1.1)
    assert c["sheet_area_m2"]==pytest.approx(spec.expected_volume/2/1e6)
    assert c["total"]==pytest.approx(round(sum(r["Cost (INR)"] for r in c["rows"]),2))
    new=estimate(spec,solid,Rates(100))
    assert new["total"]>c["total"]

def test_cad_export_roundtrip(tmp_path):
    spec,_=parse("enclosure_complete.pdf")
    solid=construct(spec)
    step=export(solid,"step")
    assert b"ISO-10303-21" in step
    path=tmp_path/"roundtrip.step"
    path.write_bytes(step)
    restored=cq.importers.importStep(str(path)).val()
    assert restored.isValid()
    assert restored.Volume()==pytest.approx(solid.val().Volume(),rel=1e-7)
    assert len(export(solid,"stl"))>500

def test_plot_uses_cad_mesh():
    spec,_=parse("enclosure_complete.pdf")
    fig=preview(construct(spec))
    assert len(fig.data[0].i)>100
    assert len(fig.data[0].x)>100

def test_unseen_dimensions(tmp_path):
    sample=tmp_path/"new.pdf"
    make_sample(sample,Enclosure(width=150,depth=105,height=50,thickness=3,hole_diameter=7,hole_inset_x=20,hole_inset_y=18))
    spec,_=read_drawing(sample.read_bytes())
    assert (spec.width,spec.depth,spec.height,spec.thickness)==(150,105,50,3)
    assert construct(spec).val().Volume()==pytest.approx(spec.expected_volume)
