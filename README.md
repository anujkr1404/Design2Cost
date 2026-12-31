# Design2Cost AI — local proof of concept

A deterministic engineering demo: **vector PDF → validated dimensions and geometry → parametric 3D CAD → material quantities → indicative manufacturing cost**. This is phase one, before introducing Generative AI, agents, arbitrary CAD files, or scanned-drawing OCR.

## Run locally

Requires Python 3.11 or 3.12 and [uv](https://docs.astral.sh/uv/). On the first run from this directory:

```bash
uv run --locked streamlit run app.py --server.port 8502
```

Open http://localhost:8502. No API keys or online service are needed.

## Test the hypothesis

- Complete synthetic drawing: 120 × 80 × 40 mm, 2 mm mild steel, four 5 mm diameter holes with 15 mm X/Y edge insets. Three orthographic vector views and visible dimension labels.
- Alternate drawing: 160 × 90 × 45 mm, 2.5 mm aluminium, four 6 mm holes. The model and cost are recalculated rather than fixed to the first sample.
- Incomplete drawing: missing thickness, so no model or cost is generated.
- Conflicting drawing: an actual vector hole is offset from its labeled location; the validation gate rejects it.
- **Unknown material (test)**: complete bracket PDF with a material grade absent from the catalog. CAD and feature measurements still work; weight and total remain unknown. Enter a density and price in section 5 to complete the illustrative estimate.
- **Missing slot length (test)**: bracket PDF omits SLOT LENGTH; CAD and cost are blocked.
- **Missing material label (test)**: bracket PDF omits MATERIAL; the app requests a corrected drawing.
- **Missing bending rate (test)**: complete original bracket with the separate incomplete process-rate JSON preset. CAD and the one-bend count are valid; known subtotal ₹285.63, but no total until the user supplies a bend rate. Enter ₹25/bend for the original illustrative ₹310.63. Switching to the normal sample does not inherit the intentionally blank rate.


Select the sample or upload a compatible one-page PDF. Rotate and zoom the real CAD tessellation. Enable **Hover to measure edges and cutouts** in the CAD section and hover over a highlighted edge for its actual CAD length or a circular hole's diameter and radius, or a slot's overall length, width and end radius. All dimensions are in millimeters; values come from exact solid topology, not screen pixels. Disable the overlay for an uncluttered preview. Inspect extracted evidence, edit the material and manufacturing rate catalogs in section 5, and download STEP, STL or JSON evidence report. No automatic external data transmission.

## Pipeline

```mermaid
flowchart LR
    A[Vector PDF] --> B[PyMuPDF annotation and path extraction]
    B --> C{3 views and hole geometry match?}
    C -->|No| D[Request corrected or complete drawing]
    C -->|Yes| E[CadQuery solid construction]
    E --> F{Volume and bounds match?}
    F -->|Yes| G[Plotly interactive mesh and CAD export]
    F -->|No| D
    E --> H[Material and cost engine]
    H --> I[Cost and evidence report]
```

The parser intentionally supports the documented drawing convention only: visible WIDTH, DEPTH, HEIGHT, THICKNESS, HOLE DIAMETER, HOLE INSET X, HOLE INSET Y, HOLE COUNT and MATERIAL labels; three navy rectangular views, one blue interior wall rectangle and four teal circular base holes. A common scale is derived from the annotated width and checked against all three views, wall thickness, hole size and position. PDF paths are independently checked; labels alone cannot generate the CAD model.

CAD uses a rectangular solid minus its interior and four base through-holes. The bounding box, validity and exact volume are checked against an independent formula: W×D×H − (W−2t)×(D−2t)×(H−t) − nπr²t. For geometry, all dimensions are mm. Volume / thickness approximates net sheet area; volume × density gives net weight. Waste adjusts purchased weight. Cutting length approximates a cross blank perimeter plus hole perimeters. Rates are editable example INR amounts, not actual quotes.

## Technology

Python, uv, PyMuPDF, CadQuery/OpenCascade, Plotly (real 3D browser interaction), Streamlit, pandas, pytest. Plotly replaces a separate PyVista integration in this demo; no LLM has been connected.

## Verification

```bash
uv run --locked pytest -q
```

Automated tests cover extraction, alternate and novel dimensions, missing and contradictory data, true solid volumes and holes, cost recomputation, STEP round trip, STL export and real mesh generation.

## Limits and next stage

The square-corner idealized enclosure is **not manufacturing-ready**. Bend radius, flat patterns, bend allowances, corner reliefs, joining, tolerances, tooling, coating, verified supplier rates and tax are missing. Arbitrary technical drawing reconstruction is not solved by this constrained demo. After confirming the core workflow, expand format support and validated feature recognition, then integrate configurable LLMs and scoped agent tools with human review. No claims of AI accuracy, full auto reconstruction, or live quotations yet.

## Second design: motor mounting bracket

The meeting-ready default is now an L-profile mounting bracket (140 × 100 × 90 mm, 6 mm mild steel) with a central 38 mm circular motor opening, four 7 mm face mounting holes, two 32 × 10 mm slotted base holes and one 90° idealized bend. Its separate vector drawing contains front, top and right profiles; labeled dimensions are cross-checked against the drawn outlines, circles, slots and L-profile. The CAD kernel creates a real solid, subtracts the seven openings, and verifies volume and envelope against independent calculations. Select the original enclosure sample whenever needed.

The bracket's cost model uses a rectangular idealized blank perimeter plus hole and slot perimeters, one bend, material weight and editable shop-rate assumptions. Both geometries are explicitly limited to the synthetic, documented drawing conventions. This is not a general mechanical CAD reconstruction engine or a structural/load analysis tool.


## Editable costing catalogs and incomplete estimates

In section 5, edit the material catalog (exact material/grade name, density, INR/kg, and source) and the manufacturing-rate table (laser cutting INR/mm, bending INR/bend, and setup/labour INR/job). Defaults are illustrative, not sourced quotations. Enter your own approved prices and reference. Changes are session-local; the JSON report records the rate inputs and source columns.

A supported vector drawing with a new material still reconstructs its geometry. The app adds an empty matching material record; until its density and/or price is supplied, the corresponding weight/cost remains unknown. A missing, nonfinite, invalid or ambiguous required rate is never replaced by zero. An explicit zero rate is valid for a waived charge. The known subtotal is displayed separately and the complete estimate is withheld until the required inputs are available.

The enclosure uses four idealized bends and the supported L bracket one, verified against their design-family profiles. Arbitrary bend recognition, welds, bought-in components and surface finishing are not supported yet. Those need validated geometry or a user-approved process/quantity schedule before costing. No AI or external price service is used in this stage.
