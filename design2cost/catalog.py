"""Editable, explicit rates; never infer unknown prices or material grades."""
import math
from .engine import MATERIALS, Rates

MATERIAL_NAME="Material / grade"
DENSITY="Density (kg/m³)"
PRICE="Price (INR/kg)"
SOURCE="Rate source"
OPERATION="Operation"
UNIT="Unit"
RATE="Rate (INR)"
PROCESS_DEFAULTS=[
    {OPERATION:"Laser cutting estimate",UNIT:"mm",RATE:.08,SOURCE:"Illustrative demo"},
    {OPERATION:"Bending",UNIT:"bend",RATE:25.,SOURCE:"Illustrative demo"},
    {OPERATION:"Setup / labour",UNIT:"job",RATE:100.,SOURCE:"Illustrative demo"},
]

def material_defaults(material):
    rows=[{MATERIAL_NAME:name,DENSITY:float(density),PRICE:float(price),SOURCE:"Illustrative demo"}
          for name,(density,price) in MATERIALS.items()]
    if material.strip().casefold() not in {row[MATERIAL_NAME].casefold() for row in rows}:
        rows.append({MATERIAL_NAME:material,DENSITY:None,PRICE:None,SOURCE:"Missing — enter verified data"})
    return rows

def number_or_none(value,*,positive=False):
    if value is None or isinstance(value,bool):
        return None
    try: n=float(value)
    except (ValueError,TypeError): return None
    if not math.isfinite(n) or (n<=0 if positive else n<0):
        return None
    return n

def unique_record(rows,key,name):
    matches=[r for r in rows if isinstance(r.get(key),str) and r[key].strip().casefold()==name.strip().casefold()]
    if len(matches)!=1:
        return {}
    return matches[0]

def resolve_rates(material,materials,processes,waste):
    row=unique_record(materials,MATERIAL_NAME,material)
    density=number_or_none(row.get(DENSITY),positive=True)
    price=number_or_none(row.get(PRICE))
    def process(name,unit):
        r=unique_record(processes,OPERATION,name)
        return number_or_none(r.get(RATE)) if r.get(UNIT)==unit else None
    return Rates(price,process("Laser cutting estimate","mm"),process("Bending","bend"),
                 process("Setup / labour","job"),waste),density
