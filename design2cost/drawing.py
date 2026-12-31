"""Read a deliberately constrained, labeled orthographic vector-PDF format."""
from dataclasses import dataclass, asdict
import math
import re
from pathlib import Path

import pymupdf as fitz

OUTER = (.10, .20, .35)
INNER = (.12, .42, .65)
HOLE = (.02, .56, .50)
DIM = (.42, .45, .50)

class DrawingError(ValueError):
    """Unsupported, incomplete or inconsistent drawing; don't fabricate geometry."""

@dataclass(frozen=True)
class Enclosure:
    width: float = 120
    depth: float = 80
    height: float = 40
    thickness: float = 2
    hole_diameter: float = 5
    hole_inset_x: float = 15
    hole_inset_y: float = 15
    material: str = "Mild steel"
    hole_count: int = 4

    def validate(self):
        nums = (self.width, self.depth, self.height, self.thickness,
                self.hole_diameter, self.hole_inset_x, self.hole_inset_y)
        if not all(math.isfinite(x) and 0 < x <= 1000 for x in nums):
            raise DrawingError("Dimensions must be positive and at most 1000 mm.")
        if self.hole_count != 4:
            raise DrawingError("This PoC supports exactly four symmetric base holes.")
        t = self.thickness
        if t >= min(self.width/2, self.depth/2, self.height):
            raise DrawingError("Thickness leaves no interior cavity.")
        r = self.hole_diameter/2
        if not (t+r < self.hole_inset_x < self.width/2-r and
                t+r < self.hole_inset_y < self.depth/2-r):
            raise DrawingError("Holes overlap a wall or another hole.")
        if self.material not in {"Mild steel", "Aluminium"}:
            raise DrawingError("Unsupported material; use Mild steel or Aluminium.")
        return self

    @property
    def centers(self):
        return [(a*(self.width/2-self.hole_inset_x),
                 b*(self.depth/2-self.hole_inset_y)) for a in (-1,1) for b in (-1,1)]

    @property
    def expected_volume(self):
        w,d,h,t = self.width,self.depth,self.height,self.thickness
        return w*d*h-(w-2*t)*(d-2*t)*(h-t)-self.hole_count*math.pi*(self.hole_diameter/2)**2*t

FIELDS = {
    "WIDTH": "width", "DEPTH": "depth", "HEIGHT": "height",
    "THICKNESS": "thickness", "HOLE DIAMETER": "hole_diameter",
    "HOLE INSET X": "hole_inset_x", "HOLE INSET Y": "hole_inset_y",
}

def make_sample(path: Path, spec=Enclosure(), omit=None, wrong_geometry=False):
    """Create an original vector engineering illustration; no raster or hidden metadata."""
    spec.validate()
    doc=fitz.open()
    p=doc.new_page(width=842,height=595)
    p.draw_rect(fitz.Rect(32,30,810,565),color=OUTER,width=.8)
    p.insert_text((52,63),"DESIGN2COST / OPEN-TOP SHEET-METAL ENCLOSURE",fontsize=17,color=OUTER)
    p.insert_text((52,82),"Orthographic drawing | PoC-001 | Units: mm | square-corner idealization",fontsize=10,color=DIM)
    s=min(1.7,240/spec.width,140/spec.depth,100/spec.height)
    def rect(x,y,w,h,col=OUTER):
        p.draw_rect(fitz.Rect(x,y,x+w*s,y+h*s), color=col,width=1.4)
    w,d,h,t=spec.width,spec.depth,spec.height,spec.thickness
    x,y=65,145
    p.insert_text((x,125),"TOP VIEW",fontsize=12,color=OUTER)
    rect(x,y,w,d)
    rect(x+t*s,y+t*s,w-2*t,d-2*t,INNER)
    for i,(cx,cy) in enumerate(spec.centers):
        if wrong_geometry and i==0: cx+=3
        p.draw_circle(fitz.Point(x+(w/2+cx)*s,y+(d/2-cy)*s),spec.hole_diameter*s/2,color=HOLE,width=1.3)
    p.insert_text((x,y+d*s+18),f"{w:g} x {d:g} mm | 4 base holes",fontsize=10,color=DIM)
    p.insert_text((65,355),"FRONT VIEW",fontsize=12,color=OUTER)
    rect(65,375,w,h)
    p.draw_line(fitz.Point(65,375+(h-t)*s),fitz.Point(65+w*s,375+(h-t)*s),color=INNER,width=.8)
    p.insert_text((65,375+h*s+18),f"{w:g} x {h:g} mm",fontsize=10,color=DIM)
    p.insert_text((355,355),"RIGHT VIEW",fontsize=12,color=OUTER)
    rect(355,375,d,h)
    p.draw_line(fitz.Point(355,375+(h-t)*s),fitz.Point(355+d*s,375+(h-t)*s),color=INNER,width=.8)
    p.insert_text((355,375+h*s+18),f"{d:g} x {h:g} mm",fontsize=10,color=DIM)
    p.draw_rect(fitz.Rect(440,108,787,325), color=(.75,.80,.87),fill=(.96,.98,1),width=.8)
    p.insert_text((455,132),"DIMENSION & MATERIAL SCHEDULE",fontsize=13,color=OUTER)
    fields=[(k,f"{getattr(spec,attr):g} mm") for k,attr in FIELDS.items()]+[
        ("HOLE COUNT",str(spec.hole_count)),("MATERIAL",spec.material)]
    for i,(label,value) in enumerate(fields):
        if label!=omit:
            p.insert_text((455,153+18*i),f"{label}: {value}",fontsize=11,color=OUTER)
    p.insert_text((52,510),"Legend: navy = external silhouette; blue = inner wall; teal = circular base holes.",fontsize=10,color=DIM)
    p.insert_text((52,529),"Hole insets measured from the corresponding outer edges. Open top; four uniform walls.",fontsize=9,color=DIM)
    p.insert_text((52,547),"Concept drawing only: bends, joins, tolerances and fabrication tooling are not specified.",fontsize=9,color=DIM)
    doc.save(path)
    doc.close()

def _color_match(a,b):
    return a is not None and len(a)==3 and all(abs(x-y)<.015 for x,y in zip(a,b))

def _close(actual,expected,tolerance=.25):
    return abs(actual-expected)<=tolerance

def read_drawing(content: bytes):
    if len(content)>10*1024*1024:
        raise DrawingError("PDF exceeds the 10 MB PoC upload limit.")
    try:
        doc=fitz.open(stream=content,filetype="pdf")
    except Exception as e:
        raise DrawingError("Could not read this PDF.") from e
    with doc:
        if doc.needs_pass or len(doc)!=1:
            raise DrawingError("Upload an unlocked single-page vector PDF.")
        p=doc[0]
        text=p.get_text()
        values={}
        missing=[]
        for label,attr in FIELDS.items():
            matches=re.findall(r"^"+re.escape(label)+r":\s*([0-9]+(?:\.[0-9]+)?)\s*mm\s*$",text,re.M)
            if not matches: missing.append(label)
            elif len(matches)!=1: raise DrawingError(f"Ambiguous {label}.")
            else: values[attr]=float(matches[0])
        for label,attr,pattern in (("HOLE COUNT","hole_count",r"\d+"),("MATERIAL","material",r"[^\n]+")):
            matches=re.findall(r"^"+label+r":\s*("+pattern+r")\s*$",text,re.M)
            if not matches: missing.append(label)
            elif len(matches)!=1: raise DrawingError(f"Ambiguous {label}.")
            else: values[attr]=int(matches[0]) if attr=="hole_count" else matches[0].strip()
        if missing:
            raise DrawingError("Missing dimensions or material: "+", ".join(missing)+". Supply a complete drawing.")
        spec=Enclosure(**values).validate()
        paths=p.get_drawings()
        if not paths:
            raise DrawingError("No vector paths; scanned drawings are not supported in this PoC.")
        def paths_for(color):
            return [d for d in paths if _color_match(d.get("color"),color)]
        # Outer view rectangles use 1.4pt stroke, unlike page/title border.
        outlines=[d["rect"] for d in paths_for(OUTER) if abs(d.get("width",0)-1.4)<.1 and len(d["items"])==1 and d["items"][0][0]=="re"]
        if len(outlines)!=3:
            raise DrawingError("Expected three external vector-view rectangles.")
        top,front,right=sorted(outlines,key=lambda r:(round(r.y0,1),r.x0))
        scale=top.width/spec.width
        if scale<=0:
            raise DrawingError("Invalid drawing scale.")
        for name,rect,w,h in (("top",top,spec.width,spec.depth),("front",front,spec.width,spec.height),("right",right,spec.depth,spec.height)):
            if not (_close(rect.width/scale,w) and _close(rect.height/scale,h)):
                raise DrawingError(f"{name.title()} view geometry conflicts with the stated dimensions.")
        inner=[d["rect"] for d in paths_for(INNER) if len(d["items"])==1 and d["items"][0][0]=="re"]
        if len(inner)!=1:
            raise DrawingError("Expected a single top-view inner wall rectangle.")
        i=inner[0]
        for actual in ((i.x0-top.x0)/scale,(i.y0-top.y0)/scale,(top.x1-i.x1)/scale,(top.y1-i.y1)/scale):
            if not _close(actual,spec.thickness):
                raise DrawingError("Inner wall geometry conflicts with wall thickness.")
        circles=[d["rect"] for d in paths_for(HOLE) if len(d["items"])==4 and all(it[0]=="c" for it in d["items"])]
        if len(circles)!=spec.hole_count:
            raise DrawingError("Hole count conflicts with the vector geometry.")
        expected=sorted(spec.centers)
        observed=[]
        for c in circles:
            if not (_close(c.width/scale,spec.hole_diameter) and _close(c.height/scale,spec.hole_diameter)):
                raise DrawingError("Hole diameter conflicts with the vector geometry.")
            observed.append(((c.x0+c.x1-top.x0-top.x1)/(2*scale),
                             (top.y0+top.y1-c.y0-c.y1)/(2*scale)))
        # Avoid ordering instability for identical X values; match each point uniquely.
        remaining=observed.copy()
        for ex,ey in expected:
            match=next((j for j,(x,y) in enumerate(remaining) if _close(x,ex) and _close(y,ey)),None)
            if match is None:
                raise DrawingError("Hole placement conflicts with the stated insets.")
            remaining.pop(match)
        evidence={"vector_paths":len(paths),"scale_points_per_mm":round(scale,4),
                  "validated_views":["Top","Front","Right"],"verified_holes":len(circles),
                  "dimension_schedule":asdict(spec)}
        return spec,evidence

def render_pdf(content: bytes):
    with fitz.open(stream=content,filetype="pdf") as d:
        return d[0].get_pixmap(matrix=fitz.Matrix(1.6,1.6),alpha=False).tobytes("png")
