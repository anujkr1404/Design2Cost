from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_valid_and_invalid_sample_modes():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=90).run()
    assert not app.exception and len(app.success)==1
    assert any(m.label=="Overall dimensions" and m.value=="140 × 100 × 90 mm" for m in app.metric)
    app.sidebar.radio[0].set_value("Complete sample").run()
    assert not app.exception and any(m.label=="Estimated total" and m.value=="₹297.19" for m in app.metric)
    for choice in ("Alternate sample","Incomplete sample","Conflicting geometry sample","Upload PDF"):
        app.sidebar.radio[0].set_value(choice).run()
        assert not app.exception
        if choice in ("Incomplete sample","Conflicting geometry sample"):
            assert len(app.error)==1 and len(app.metric)==0
        if choice=="Alternate sample":
            assert len(app.success)==1 and any(m.value=="160 × 90 × 45 mm" for m in app.metric)


def test_incomplete_costing_and_drawing_samples():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=90).run()
    for case,detail in [("Missing slot length (test)","SLOT LENGTH"),("Missing material label (test)","MATERIAL")]:
        app.sidebar.radio[0].set_value(case).run()
        assert not app.exception
        assert len(app.error)==1 and detail in app.error[0].value
        assert not app.metric
    app.sidebar.radio[0].set_value("Unknown material (test)").run()
    assert not app.exception and len(app.success)==1
    assert any(m.label=="Net weight" and m.value=="Unknown" for m in app.metric)
    assert any(m.label=="Estimated total" and m.value=="Incomplete" for m in app.metric)
    assert any("Density for Stainless steel 304" in e.value for e in app.error)
    app.sidebar.radio[0].set_value("Missing bending rate (test)").run()
    assert not app.exception and len(app.success)==1
    assert any(m.label=="Estimated total" and m.value=="Incomplete" for m in app.metric)
    assert any("Bending rate" in e.value for e in app.error)
    assert any("₹285.63" in i.value for i in app.info)
    app.sidebar.radio[0].set_value("Motor mount bracket").run()
    assert not app.exception and not app.error
    assert any(m.label=="Estimated total" and m.value=="₹310.63" for m in app.metric)
