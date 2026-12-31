from pathlib import Path
import json
from dataclasses import asdict
import pandas as pd
import streamlit as st
from design2cost.drawing import render_pdf, DrawingError
from design2cost.bracket import Bracket, read_design
from design2cost.engine import construct, preview, export, estimate, Rates, MATERIALS

ROOT=Path(__file__).parent
st.set_page_config(page_title="Design2Cost AI | Engineering PoC",page_icon="📐",layout="wide")
st.markdown("""<style>
.stApp {background:#F3F6FA; color:#17283D;}
.hero{background:linear-gradient(115deg,#14263F,#28577A);border-radius:18px;padding:26px;color:white;margin-bottom:18px;}
.hero h1{color:white;margin:0;} .hero p{color:#E3EDF8;margin-bottom:0;}
[data-testid="stMetric"]{background:#fff;border:1px solid #CFDAE6;border-top:3px solid #2B6C9C;border-radius:12px;padding:15px;box-shadow:0 4px 12px rgba(20,44,70,.045);}
</style><div class="hero"><small>ENGINEERING INTELLIGENCE / PROOF OF CONCEPT</small><h1>Design2Cost AI</h1><p>From validated technical drawing to interactive CAD and explainable manufacturing estimate.</p></div>""",unsafe_allow_html=True)
st.info("DEMO • deterministic CAD and cost calculations. No LLM or supplier APIs. Supported format: labeled orthographic vector PDFs for open-top enclosures and L-shaped motor mounting brackets.")
with st.sidebar:
    st.header("1 · Input drawing")
    choice=st.radio("Source",["Motor mount bracket","Complete sample","Alternate sample","Incomplete sample","Conflicting geometry sample","Upload PDF"])
    mapping={"Motor mount bracket":"motor_mount_bracket.pdf","Complete sample":"enclosure_complete.pdf","Alternate sample":"enclosure_alternate.pdf","Incomplete sample":"enclosure_incomplete.pdf","Conflicting geometry sample":"enclosure_conflicting.pdf"}
    if choice=="Upload PDF":
        upload=st.file_uploader("Single-page vector PDF",type=["pdf"],max_upload_size=10)
        if upload is None: st.stop()
        content=upload.getvalue()
        filename=upload.name
    else:
        filename=mapping[choice]
        content=(ROOT/"data"/filename).read_bytes()
    st.download_button("Download input PDF",content,filename,mime="application/pdf")
    st.caption("Only the documented drawing convention is supported. Missing or inconsistent geometry blocks generation.")
try:
    spec,evidence=read_design(content)
    solid=construct(spec)
except DrawingError as err:
    st.error(str(err))
    st.caption("No CAD model or cost estimate was generated. Correct the vector drawing and upload it again.")
    try: st.image(render_pdf(content),caption=filename)
    except Exception: pass
    st.stop()
bracket=isinstance(spec,Bracket)
features="1 circular motor opening, 4 bolt holes and 2 slots" if bracket else "4 circular base holes"
st.success(f"Validated: 3 orthographic views, {features}, dimensions, CAD solid validity and independent volume check.")
st.subheader("2 · Original drawing")
st.image(render_pdf(content),caption=filename,width="stretch")
with st.expander("Inspect extracted drawing evidence"):
    st.json(evidence)
st.subheader("3 · Reconstructed CAD")
axes_col, measure_col=st.columns(2)
show_axes=axes_col.checkbox("Show measurement axes",value=True)
show_measurements=measure_col.checkbox("Hover to measure edges and cutouts",value=True)
st.caption("Hover along a blue measurement edge to see its exact CAD length, hole diameter/radius, or slot length/width. Turn measurements off for the clean model view.")
st.plotly_chart(preview(solid,show_axes,show_measurements),width="stretch",config={"plotGlPixelRatio":3})
a,b=st.columns(2)
a.download_button("Download editable-geometry STEP",export(solid,"step"),"motor_mount_bracket.step" if bracket else "enclosure.step")
b.download_button("Download STL mesh",export(solid,"stl"),"motor_mount_bracket.stl" if bracket else "enclosure.stl")
st.caption("Rotate, zoom and inspect the true tessellated CAD solid. STEP contains precise editable geometry, not the original feature history.")
st.subheader("4 · Geometry and material")
cols=st.columns(4)
feature_label="Openings & slots" if bracket else "Mounting holes"
feature_value="5 holes + 2 slots" if bracket else f"4 × Ø{spec.hole_diameter:g} mm"
for c,k,v in zip(cols,["Overall dimensions","Thickness",feature_label,"Material"],[f"{spec.width:g} × {spec.depth:g} × {spec.height:g} mm",f"{spec.thickness:g} mm",feature_value,spec.material]):
    c.metric(k,v)
if bracket:
    st.caption(f"Motor opening Ø{spec.opening:g} mm · Bolt holes Ø{spec.bolt_diameter:g} mm · Mount slots {spec.slot_length:g} × {spec.slot_width:g} mm · One 90° bend")
st.subheader("5 · Manufacturing estimate")
st.caption("Illustrative editable INR rates, not current supplier quotes. One part; excludes taxes, overhead, welding/joining, tooling tolerances and finishing.")
with st.sidebar:
    st.header("2 · Illustrative rates")
    material=st.number_input("Material (INR/kg)",min_value=0.,value=float(MATERIALS[spec.material][1]),key=f"material_{spec.material}")
    laser=st.number_input("Laser cutting (INR/mm)",min_value=0.,value=.08,step=.01)
    bend=st.number_input("Bend (INR/operation)",min_value=0.,value=25.)
    setup=st.number_input("Setup and labour (INR/job)",min_value=0.,value=100.)
    waste=st.number_input("Additional material waste (%)",min_value=0.,max_value=100.,value=10.)
rates=Rates(material,laser,bend,setup,waste)
cost=estimate(spec,solid,rates)
metrics=st.columns(4)
metrics[0].metric("Net sheet area",f"{cost['sheet_area_m2']:.5f} m²")
metrics[1].metric("Net weight",f"{cost['net_kg']:.3f} kg")
metrics[2].metric("Material with waste",f"{cost['material_kg']:.3f} kg")
metrics[3].metric("Estimated total",f"₹{cost['total']:,.2f}")
st.dataframe(pd.DataFrame(cost["rows"]),hide_index=True,width="stretch")
st.warning("Square-corner idealization. Sheet area is solid volume / thickness; cutting uses an approximate flat blank perimeter and relevant hole/slot paths. Real manufacturing requires bend allowance, corner reliefs, joint design, tolerances and verified shop rates.")
report={"drawing":filename,"specification":asdict(spec),"validation":evidence,"rates":asdict(rates),"estimate":cost,"limitations":"Concept model and illustrative rates, not manufacturing-ready CAD or supplier quotation."}
st.download_button("Download cost and evidence report",json.dumps(report,indent=2),"design2cost-report.json",mime="application/json")
