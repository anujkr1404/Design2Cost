# Design2Cost AI — engineering proof of concept

**Local, deterministic vector-PDF-to-CAD reconstruction and manufacturing cost estimation.** Upload a supported, dimensioned engineering drawing; validate its annotations against its vector geometry; reconstruct a true 3D solid; inspect the measurements; and estimate the material and shop-operation cost from editable rates.

This is the tested **phase-one proof of concept**, not a general CAD conversion or quoting system. There are no LLM, agent, search or supplier API calls in this release. All example drawings and prices are synthetic or illustrative.

![Design2Cost AI overview](docs/screenshots/01-overview.png)

The dashboard shows the input selector, scope, validation status and the original drawing. This entire demo runs locally.

## Contents

- [Quick start](#quick-start)
- [Supported input and outputs](#supported-input-and-outputs)
- [User manual](#user-manual)
- [Sample scenarios](#sample-scenarios)
- [Architecture and data flow](#architecture-and-data-flow)
- [Calculation methodology](#calculation-methodology)
- [Technology stack](#technology-stack)
- [Project structure and testing](#project-structure-and-testing)
- [Limitations and proposed next stage](#limitations-and-proposed-next-stage)

## Quick start

Requires Python 3.11 or 3.12, Git and [uv](https://docs.astral.sh/uv/). Clone the private repository using an authorized GitHub account:

```bash
git clone https://github.com/anujkr1404/Design2Cost-AI.git
cd Design2Cost-AI
uv run --locked streamlit run app.py --server.port 8502
```

Open **http://localhost:8502**. The last command installs the locked Python dependencies and launches Streamlit. No API key, cloud account, paid service or separate CAD installation is required. The demo includes the original sample PDFs.

To run the same demo again, use the final command above. To stop the server, press Ctrl+C in the terminal. This is a local demonstration, not a hosted public deployment.

## Supported input and outputs

| Direction | Format | Scope |
|---|---|---|
| Input | Vector PDF only | One unlocked page, up to 10 MB, supported labeled orthographic drawing conventions; dimensions in mm |
| Output | STEP | Exact reconstructed solid geometry, not original CAD feature history |
| Output | STL | Tessellated 3D mesh |
| Output | JSON | Drawing name, extracted specification, validation evidence, catalog rates, quantities, itemized cost and limitations |

The two supported design families are:

- **Open-top rectangular enclosure**: three rectangular orthographic views, wall thickness, four symmetric circular base holes.
- **L-shaped motor mounting bracket**: front, top and right profiles, one circular motor opening, four bolt holes, two elongated mounting slots, and an idealized 90° bend.

Arbitrary PDF layouts, scanned PDFs, DWG/DXF/STEP/STL imports, assemblies and non-mm notation are not supported in this version. A PDF exported from AutoCAD is usable only if its layout and vector conventions match the supported examples.

## User manual

### 1. Select the drawing and costing settings

Use the left sidebar to select a sample or choose **Upload PDF**. Download the sample PDF to inspect its source. Set **Additional material waste (%)** to the desired allowance (default 10%). The allowance changes purchased material quantity, not the CAD model.

### 2. Inspect the original drawing and validation evidence

![Original drawing](docs/screenshots/02-original-drawing.png)

The app reads the labeled dimensions and actual vector paths rather than guessing from a raster image. Expand **Inspect extracted drawing evidence** to inspect the parsed result and verified geometry. Missing or contradictory required dimensions block CAD generation.

![Extracted drawing evidence](docs/screenshots/03-extracted-evidence.png)

### 3. Reconstruct and inspect the 3D CAD

![Reconstructed CAD](docs/screenshots/04-reconstructed-cad.png)

Rotate or zoom. Toggle **Show measurement axes** for coordinate scales and **Hover to measure edges and cutouts** for length, hole diameter/radius and slot dimensions. The measurements come from exact CAD topology, not screen pixels. Disable the hover overlay for the plain gray model. Download STEP or STL from the buttons below the viewer.

### 4. Review geometry and material

![Geometry and material](docs/screenshots/05-geometry-and-material.png)

The cards show the full part envelope, thickness, openings and material. Additional feature dimensions appear below. The default bracket measures 140 × 100 × 90 mm, with 6 mm thickness, one Ø38 mm opening, four Ø7 mm bolt holes and two 32 × 10 mm slots.

### 5. Edit the rates and review the manufacturing estimate

![Editable rate catalogs](docs/screenshots/06-rate-catalogs.png)

In **Edit material and manufacturing rate tables**, edit material/grade, density (kg/m³), price (INR/kg) and source. The process table includes laser cutting (INR/mm), bending (INR/bend), setup/labour (INR/job) and rate source. Sample rates are not live market quotes. Entries apply to the current browser session; the downloaded report retains them. An explicit zero means a waived charge; a blank means unknown.

![Itemized manufacturing estimate](docs/screenshots/07-cost-estimate.png)

Review the net sheet area, net weight, material quantity including waste, total and itemized operation table. Download the **cost and evidence report** to retain the assumptions, validation and result as JSON.

### 6. Handle missing information

![Incomplete bending-rate estimate](docs/screenshots/08-incomplete-cost.png)

If a required price or density is missing, valid CAD still appears. The app shows the known subtotal separately and withholds the full estimate. For **Missing bending rate (test)**, enter an illustrative ₹25/bend in the process table to restore the normal ₹310.63 estimate.

![Rejected incomplete vector drawing](docs/screenshots/09-invalid-drawing.png)

If a required drawing annotation is missing or conflicts with actual vector geometry, the application reports the issue instead of generating unsupported CAD or an estimate. Correct the source PDF and upload it again.

## Sample scenarios

| Sidebar sample | Expected behavior |
|---|---|
| Motor mount bracket (default) | Valid 7-opening bracket, ₹310.63 using the default illustrative rates |
| Complete sample | 120 × 80 × 40 mm, 2 mm mild steel enclosure; ₹297.19 using defaults |
| Alternate sample | 160 × 90 × 45 mm, 2.5 mm aluminium enclosure; recalculated geometry and estimate |
| Incomplete sample | Missing thickness: CAD and cost blocked |
| Conflicting geometry sample | Incorrect vector hole position: CAD and cost blocked |
| Unknown material (test) | Stainless steel 304 absent from catalog; CAD valid, missing density and price; enter 7,930 kg/m³ and ₹180/kg as **illustrative test values** |
| Missing slot length (test) | Required SLOT LENGTH absent: CAD and cost blocked |
| Missing material label (test) | MATERIAL absent: corrected drawing required |
| Missing bending rate (test) | Geometry valid, rate blank, known subtotal ₹285.63; full total withheld |

All source PDFs are included in `data/`. The missing bending rate scenario reuses the valid bracket and loads a separate JSON rate preset. The generator `generate_samples.py` recreates these synthetic files.

## Architecture and data flow

```mermaid
flowchart TD
  A[Vector PDF from sample or upload] --> B[PyMuPDF: extract text and vector paths]
  B --> C{Known drawing family and consistent measurements?}
  C -->|No| D[Reject with specific issue]
  C -->|Yes| E[CadQuery and OpenCascade: construct solid]
  E --> F{Valid single solid, bounds and independent volume checks?}
  F -->|No| D
  F -->|Yes| G[Plotly: 3D model and exact CAD edge measurements]
  F -->|Yes| H[Deterministic material and operation quantities]
  G --> I[STEP and STL exports]
  J[Editable material and process catalogs] --> K{Required density and prices available?}
  H --> K
  K -->|Missing| L[Known subtotal and missing-input warnings]
  K -->|Complete| M[Itemized illustrative estimate]
  L --> N[JSON report]
  M --> N
```

### Drawing validation and reconstruction

- The enclosure parser expects WIDTH, DEPTH, HEIGHT, THICKNESS, HOLE DIAMETER, HOLE INSET X/Y, HOLE COUNT and MATERIAL. Three outer vector rectangles, the inner wall rectangle and four hole circles are validated independently against the labels.
- The bracket parser requires width, depth, height, thickness, motor opening, bolt diameter and X/Z spacing, slot length, width, spacing and inset, and material. It verifies both rectangular projections, the actual six-edge L-shaped side profile, five circular openings and two capsule-shaped slots.
- A scale derived from the labeled width is checked against all views, wall dimensions and feature locations. CadQuery uses Boolean cuts and validates the solid, dimensional envelope and volume independently of the mesh.
- Exact CAD edges and opening wire topology supply hover measurements; tessellation is for visualization and STL, not the source of physical calculations.

## Calculation methodology

| Quantity | Calculation / unit |
|---|---|
| Net volume | CAD solid volume (mm³), independently checked |
| Net sheet area | Volume / thickness / 1,000,000 (m²), approximate idealized net sheet area |
| Net weight | Volume / 1,000,000,000 × density (kg) |
| Material with waste | Net weight × (1 + waste % / 100) |
| Material cost | Material with waste × INR/kg |
| Laser cutting | Estimated unfolded-profile perimeter plus cutout perimeters × INR/mm |
| Bending | Verified design-family assumption: bracket 1, enclosure 4 × INR/bend |
| Setup/labour | One job × editable INR/job |
| Total | Sum of rounded itemized costs; withheld if required inputs are missing |

The enclosure volume formula is W×D×H − (W−2t)×(D−2t)×(H−t) − nπr²t. The bracket formula combines two perpendicular plate regions without double-counting their overlap, then subtracts circular holes and both capsule-shaped slot volumes.

Illustrative defaults: mild steel 7,850 kg/m³ at ₹85/kg; aluminium 2,700 kg/m³ at ₹260/kg; cutting ₹0.08/mm, bending ₹25/bend, setup/labour ₹100/job and 10% waste. These are not certified material values or quotations.

## Technology stack

| Technology | Purpose |
|---|---|
| Python / uv | Application, locked dependencies, local execution |
| PyMuPDF | Vector PDF paths, text extraction, drawing rendering |
| CadQuery / OpenCascade | Parametric solid modeling, Boolean geometry, exact dimensions and export |
| Plotly | Interactive 3D model and hover measurements |
| Streamlit | Dashboard, input and editable calculations |
| pandas | Rate catalogs and itemized result tables |
| pytest / Streamlit AppTest | Numeric regressions, invalid inputs, application smoke tests |
| Mermaid | Architecture documentation |

## Project structure and testing

```text
Design2Cost-AI/
├── app.py                  # Streamlit application
├── design2cost/
│   ├── drawing.py           # Enclosure PDF generation / validation
│   ├── bracket.py           # Bracket PDF generation / validation
│   ├── engine.py            # CAD, measurements, exports and costing
│   └── catalog.py           # Explicit material and process-rate matching
├── data/                   # Synthetic vector PDFs and rate preset
├── docs/screenshots/       # Actual local dashboard captures
├── tests/                  # Geometry, cost and UI regressions
├── generate_samples.py
├── .streamlit/config.toml   # Theme
├── pyproject.toml
└── uv.lock
```

Run the complete offline test suite:

```bash
uv run --locked pytest -q
```

**Verified: 23 tests passed locally.** Coverage includes both design families, novel dimensions, incomplete/conflicting drawings, solid validity and volume, hole locations, STEP round trip, STL, preview geometry and hover measurements, price edits, unknown materials, missing/zero rates and Streamlit input scenarios. There is no claim of general industrial drawing accuracy.

## Limitations and proposed next stage

The current models use idealized square-corner bends and do not provide production-ready bend allowances, flat patterns, reliefs, joining, tolerances, validated tooling, coating or structural/load analysis. The cost estimate excludes tax, overhead, real supplier quotes and unsupported operations. No arbitrary PDF, native CAD, scanned image, assembly or general bend-recognition support is claimed.

A sensible next stage is AI-assisted interpretation of unfamiliar **vector PDF** layouts, notes and symbols: generate a structured candidate interpretation with evidence, then validate it against deterministic drawing geometry and ask for human confirmation where uncertain. Rates should come from approved catalogs or verified quotations. AI would assist with interpretation and ambiguity, not replace the CAD kernel or exact costing calculations. This is a future plan, not implemented functionality.
