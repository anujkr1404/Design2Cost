from pathlib import Path
from design2cost.drawing import make_sample, Enclosure
data=Path(__file__).parent/"data"
data.mkdir(exist_ok=True)
make_sample(data/"enclosure_complete.pdf")
make_sample(data/"enclosure_incomplete.pdf",omit="THICKNESS")
make_sample(data/"enclosure_conflicting.pdf",wrong_geometry=True)
make_sample(data/"enclosure_alternate.pdf",Enclosure(width=160,depth=90,height=45,thickness=2.5,hole_diameter=6,material="Aluminium"))
from design2cost.bracket import make_bracket, Bracket
make_bracket(data/"motor_mount_bracket.pdf")
make_bracket(data/"bracket_unknown_material.pdf",Bracket(material="Stainless steel 304"))
make_bracket(data/"bracket_missing_slot_length.pdf",omit="SLOT LENGTH")
make_bracket(data/"bracket_missing_material.pdf",omit="MATERIAL")
import json
from design2cost.catalog import PROCESS_DEFAULTS, RATE, SOURCE
missing_rates=[dict(row) for row in PROCESS_DEFAULTS]
missing_rates[1][RATE]=None
missing_rates[1][SOURCE]="Missing — supply shop rate"
(data/"rates_missing_bending.json").write_text(json.dumps(missing_rates,indent=2)+"\n")
print("Created eight genuine vector PDFs and one incomplete process rate sample in data/.")
