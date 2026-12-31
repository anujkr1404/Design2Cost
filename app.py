from pathlib import Path
import json
from dataclasses import asdict
import pandas as pd
import streamlit as st
from design2cost.drawing import render_pdf, DrawingError
from design2cost.bracket import Bracket, read_design
from design2cost.engine import construct, preview, export, estimate
from design2cost.catalog import material_defaults, PROCESS_DEFAULTS, resolve_rates, MATERIAL_NAME, DENSITY, PRICE, SOURCE, OPERATION, UNIT, RATE

ROOT=Path(__file__).parent
st.set_page_config(page_title="Design2Cost AI | Engineering PoC",page_icon="📐",layout="wide")
st.markdown("""<style>
.stApp {background:#F3F6FA; color:#17283D;}
.hero{background:linear-gradient(115deg,#14263F,#28577A);border-radius:18px;padding:26px;color:white;margin-bottom:18px;}
.hero h1{color:white;margin:0;} .hero p{color:#E3EDF8;margin-bottom:0;}
[data-testid="stMetric"]{background:#fff;border:1px solid #CFDAE6;border-top:3px solid #2B6C9C;border-radius:12px;padding:15px;box-shadow:0 4px 12px rgba(20,44,70,.045);}
/* Keep full values visible at any viewport width; Streamlit metrics otherwise ellipsize. */
[data-testid="stMetricValue"], [data-testid="stMetricValue"] > div {
    white-space:normal!important; overflow:visible!important; text-overflow:clip!important;
    overflow-wrap:anywhere; word-break:normal; line-height:1.22!important;
    font-size:clamp(1.15rem, 1.7vw, 1.8rem)!important;
}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {
    white-space:normal!important; overflow:visible!important; text-overflow:clip!important;
    overflow-wrap:anywhere;
}
[data-testid="stMetric"]{min-height:126px; height:auto!important;}
</style><div class="hero"><small>ENGINEERING INTELLIGENCE / PROOF OF CONCEPT</small><h1>Design2Cost AI</h1><p>From validated technical drawing to interactive CAD and explainable manufacturing estimate.</p></div>""",unsafe_allow_html=True)
st.info("DEMO • deterministic CAD and cost calculations. No LLM or supplier APIs. Supported format: labeled orthographic vector PDFs for open-top enclosures and L-shaped motor mounting brackets.")
with st.sidebar:
    st.header("1 · Input drawing")
    choice=st.radio("Source",["Motor mount bracket","Complete sample","Alternate sample","Incomplete sample","Conflicting geometry sample","Unknown material (test)","Missing slot length (test)","Missing material label (test)","Missing bending rate (test)","Upload PDF"])
    mapping={"Motor mount bracket":"motor_mount_bracket.pdf","Complete sample":"enclosure_complete.pdf","Alternate sample":"enclosure_alternate.pdf","Incomplete sample":"enclosure_incomplete.pdf","Conflicting geometry sample":"enclosure_conflicting.pdf","Unknown material (test)":"bracket_unknown_material.pdf","Missing slot length (test)":"bracket_missing_slot_length.pdf","Missing material label (test)":"bracket_missing_material.pdf","Missing bending rate (test)":"motor_mount_bracket.pdf"}
    if choice=="Upload PDF":
        upload=st.file_uploader("Single-page vector PDF",type=["pdf"],max_upload_size=10)
        if upload is None: st.stop()
        content=upload.getvalue()
        filename=upload.name
    else:
        filename=mapping[choice]
        content=(ROOT/"data"/filename).read_bytes()
    st.download_button("Download input PDF",content,filename,mime="application/pdf")
    scenarios={
        "Incomplete sample":"Missing thickness: block CAD and cost.",
        "Conflicting geometry sample":"Conflicting hole placement: block CAD and cost.",
        "Unknown material (test)":"Valid drawing with a material absent from the rate catalog: CAD works; weight and total are unknown until density and price are entered.",
        "Missing slot length (test)":"Missing a required slot dimension: block CAD and cost.",
        "Missing material label (test)":"Missing material specification: request a corrected drawing.",
        "Missing bending rate (test)":"Valid CAD and bend count, but bending price is blank. Enter a rate in section 5 to complete the estimate."
    }
    if choice in scenarios:
        st.info("TEST CASE: "+scenarios[choice])
    if choice=="Missing bending rate (test)":
        st.download_button("Download incomplete rate sample",(ROOT/"data"/"rates_missing_bending.json").read_bytes(),"rates_missing_bending.json",mime="application/json")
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
st.caption("Illustrative INR rates, not supplier quotations. One part; excludes taxes, overhead, welding/joining, tooling tolerances and finishing.")
with st.sidebar:
    st.header("2 · Costing settings")
    waste=st.number_input("Additional material waste (%)",min_value=0.,max_value=100.,value=10.)
    st.caption("Edit material and process rates in section 5. Blank rates are unknown, not zero.")
with st.expander("Edit material and manufacturing rate tables",expanded=True):
    st.markdown("**Material catalog**")
    st.caption(f"Drawing specifies: {spec.material}. The exact material name is matched to its density and price; no substitution is made.")
    defaults=material_defaults(spec.material)
    material_table=st.data_editor(pd.DataFrame(defaults),hide_index=True,width="stretch",num_rows="dynamic",
        key="material_catalog_"+("|".join(row[MATERIAL_NAME] for row in defaults)),
        column_config={MATERIAL_NAME:st.column_config.TextColumn(MATERIAL_NAME,width="medium"),
                       DENSITY:st.column_config.NumberColumn(DENSITY,min_value=0.,format="%.2f",width="medium"),
                       PRICE:st.column_config.NumberColumn(PRICE,min_value=0.,format="%.2f",width="medium"),
                       SOURCE:st.column_config.TextColumn(SOURCE,width="large")})
    st.markdown("**Manufacturing process rates**")
    st.caption("Rates follow the stated unit. Additional processes such as welding, coating and fasteners are not inferred by this demo.")
    missing_bend_test=choice=="Missing bending rate (test)"
    process_defaults=json.loads((ROOT/"data"/"rates_missing_bending.json").read_text()) if missing_bend_test else PROCESS_DEFAULTS
    process_table=st.data_editor(pd.DataFrame(process_defaults),hide_index=True,width="stretch",key="process_catalog_missing_bend" if missing_bend_test else "process_catalog",
        disabled=[OPERATION,UNIT],column_config={OPERATION:st.column_config.TextColumn(OPERATION,width="medium"),
          UNIT:st.column_config.TextColumn(UNIT,width="small"),RATE:st.column_config.NumberColumn(RATE,min_value=0.,format="%.2f",width="medium"),
          SOURCE:st.column_config.TextColumn(SOURCE,width="large")})
    st.caption("An explicit zero is allowed for a waived operation. Clear a rate to mark it unknown. Replace the sample source with your supplier or shop-rate reference. Edits apply to this browser session.")
material_rows=material_table.to_dict("records")
process_rows=process_table.to_dict("records")
rates,density=resolve_rates(spec.material,material_rows,process_rows,waste)
cost=estimate(spec,solid,rates,density_kg_m3=density)
metrics=st.columns(4)
metrics[0].metric("Net sheet area",f"{cost['sheet_area_m2']:.5f} m²")
metrics[1].metric("Net weight",f"{cost['net_kg']:.3f} kg" if cost["net_kg"] is not None else "Unknown")
metrics[2].metric("Material with waste",f"{cost['material_kg']:.3f} kg" if cost["material_kg"] is not None else "Unknown")
metrics[3].metric("Estimated total",f"₹{cost['total']:,.2f}" if cost["total"] is not None else "Incomplete")
if cost["missing_inputs"]:
    st.error("Incomplete estimate — supply: "+", ".join(cost["missing_inputs"])+". No complete estimate until all required inputs are provided.")
    st.info(f"Known subtotal only: ₹{cost['known_subtotal']:,.2f}. This is not a final estimate.")
st.dataframe(pd.DataFrame(cost["rows"]),hide_index=True,width="stretch",column_config={"Operation":st.column_config.TextColumn("Operation",width="medium"),"Status":st.column_config.TextColumn("Status",width="medium")})
st.caption(f"Calculated {cost['bend_count']} bend operation(s) from the supported design family. This is not general bend recognition.")
st.warning("Square-corner idealization. Sheet area is solid volume / thickness; cutting uses an approximate flat blank perimeter and relevant hole/slot paths. Real manufacturing requires bend allowance, corner reliefs, joint design, tolerances and verified shop rates.")
report={"drawing":filename,"specification":asdict(spec),"validation":evidence,"rates":asdict(rates),"estimate":cost,
        "rate_catalog":{"materials":json.loads(material_table.to_json(orient="records")),"processes":json.loads(process_table.to_json(orient="records"))},
        "limitations":"Concept model and illustrative/user-entered rates, not manufacturing-ready CAD or supplier quotation."}
st.download_button("Download cost and evidence report",json.dumps(report,indent=2,allow_nan=False),"design2cost-report.json",mime="application/json")
