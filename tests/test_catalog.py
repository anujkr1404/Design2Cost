import pytest
from design2cost.catalog import material_defaults, PROCESS_DEFAULTS, resolve_rates, RATE, PRICE, DENSITY, MATERIAL_NAME
from design2cost.drawing import Enclosure, make_sample, read_drawing
from design2cost.bracket import Bracket
from design2cost.engine import estimate, construct

def compute(spec, materials=None, processes=None):
    rates,density=resolve_rates(spec.material,material_defaults(spec.material) if materials is None else materials,
        PROCESS_DEFAULTS if processes is None else processes,10)
    return estimate(spec,construct(spec),rates,density_kg_m3=density)

def test_known_and_edited_prices():
    spec=Enclosure()
    assert compute(spec)["total"]==pytest.approx(297.19)
    assert compute(Bracket())["total"]==pytest.approx(310.63)
    mats=material_defaults(spec.material)
    mats[0][PRICE]=100
    assert compute(spec,mats)["total"]>297.19

def test_unknown_material_keeps_geometry_but_withholds_total(tmp_path):
    path=tmp_path/"unknown.pdf"
    make_sample(path,Enclosure(material="Stainless steel 304"))
    spec,_=read_drawing(path.read_bytes())
    assert spec.material=="Stainless steel 304"
    cost=compute(spec)
    assert cost["total"] is None and cost["net_kg"] is None
    assert cost["known_subtotal"]>0
    mats=material_defaults(spec.material)
    mats[-1][DENSITY]=7930
    mats[-1][PRICE]=180
    assert compute(spec,mats)["total"] is not None

def test_missing_process_and_explicit_zero():
    processes=[dict(row) for row in PROCESS_DEFAULTS]
    processes[1][RATE]=None
    cost=compute(Bracket(),processes=processes)
    assert cost["total"] is None and "Bending rate" in cost["missing_inputs"]
    processes[1][RATE]=0
    assert compute(Bracket(),processes=processes)["total"]==pytest.approx(285.63)

def test_missing_price_and_duplicate_material_no_guess():
    spec=Enclosure()
    mats=material_defaults(spec.material)
    mats[0][PRICE]=float("nan")
    assert compute(spec,mats)["total"] is None
    mats=material_defaults(spec.material)
    mats.append(dict(mats[0]))
    assert compute(spec,mats)["net_kg"] is None
