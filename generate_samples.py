from pathlib import Path
from design2cost.drawing import make_sample, Enclosure
data=Path(__file__).parent/"data"
data.mkdir(exist_ok=True)
make_sample(data/"enclosure_complete.pdf")
make_sample(data/"enclosure_incomplete.pdf",omit="THICKNESS")
make_sample(data/"enclosure_conflicting.pdf",wrong_geometry=True)
make_sample(data/"enclosure_alternate.pdf",Enclosure(width=160,depth=90,height=45,thickness=2.5,hole_diameter=6,material="Aluminium"))
print("Created four genuine vector PDFs in data/.")
