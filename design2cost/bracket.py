"""Second explicitly supported geometry family: bent motor mounting bracket."""
from dataclasses import dataclass, asdict
import math
import re
import pymupdf as fitz
import cadquery as cq
from .drawing import DrawingError, OUTER, INNER, HOLE, DIM, _color_match, _close

SLOT=(.62,.23,.72)
TITLE="MOTOR MOUNT BRACKET"
FIELDS={"WIDTH":"width","DEPTH":"depth","HEIGHT":"height","THICKNESS":"thickness",
        "MOTOR OPENING":"opening","BOLT DIAMETER":"bolt_diameter","BOLT SPACING X":"bolt_spacing_x",
        "BOLT SPACING Z":"bolt_spacing_z","SLOT LENGTH":"slot_length","SLOT WIDTH":"slot_width",
        "SLOT SPACING X":"slot_spacing_x","SLOT INSET":"slot_inset"}

@dataclass(frozen=True)
class Bracket:
    width: float=140
    depth: float=100
    height: float=90
    thickness: float=6
    opening: float=38
    bolt_diameter: float=7
    bolt_spacing_x: float=64
    bolt_spacing_z: float=40
    slot_length: float=32
    slot_width: float=10
    slot_spacing_x: float=90
    slot_inset: float=38
    material: str="Mild steel"

    def validate(self):
        if any(not math.isfinite(getattr(self,a)) or not 0<getattr(self,a)<=1000 for a in FIELDS.values()):
            raise DrawingError("Bracket dimensions must be positive and at most 1000 mm.")
        w,d,h,t=self.width,self.depth,self.height,self.thickness
        if t>=min(w/2,d/2,h/2) or not self.material.strip() or len(self.material)>100:
            raise DrawingError("Invalid thickness or missing material specification.")
        rb=self.bolt_diameter/2; ro=self.opening/2
        if ro>=min(w/2,(h-t)/2) or self.bolt_spacing_x/2+rb>=w/2 or self.bolt_spacing_z/2+rb>=(h-t)/2:
            raise DrawingError("Upright holes intersect the boundary.")
        if min(self.bolt_spacing_x,self.bolt_spacing_z)<=2*rb or math.hypot(self.bolt_spacing_x/2,self.bolt_spacing_z/2)<=ro+rb:
            raise DrawingError("Upright holes overlap.")
        if not self.slot_length>self.slot_width or self.slot_spacing_x<=self.slot_width or self.slot_spacing_x/2+self.slot_width/2>=w/2 or not self.slot_length/2<self.slot_inset<d-t-self.slot_length/2:
            raise DrawingError("Base slots overlap each other or intersect the outer edge or upright.")
        return self

    @property
    def hole_centers(self):
        z=(self.height+self.thickness)/2
        return [(0,z,self.opening)]+[(a*self.bolt_spacing_x/2,z+b*self.bolt_spacing_z/2,self.bolt_diameter) for a in (-1,1) for b in (-1,1)]
    @property
    def slot_centers(self):
        return [(a*self.slot_spacing_x/2, -self.depth/2+self.slot_inset) for a in (-1,1)]
    @property
    def expected_volume(self):
        w,d,h,t=self.width,self.depth,self.height,self.thickness
        hole_area=sum(math.pi*(dia/2)**2 for _,_,dia in self.hole_centers)
        slot_area=(self.slot_length-self.slot_width)*self.slot_width+math.pi*(self.slot_width/2)**2
        return t*(w*d+w*(h-t)-hole_area-2*slot_area)
    @property
    def cutting_mm(self):
        return 2*(self.width+self.depth+self.height-self.thickness)+sum(math.pi*dia for _,_,dia in self.hole_centers)+2*(2*(self.slot_length-self.slot_width)+math.pi*self.slot_width)

def _capsule(page,cx,cy,length,width):
    # A vertical stadium with two straight sides and four circular cubic quadrants.
    k=.5522847498307936
    r=width/2; half=(length-width)/2
    top=cy-half; bot=cy+half
    p=fitz.Point
    sh=page.new_shape()
    sh.draw_line(p(cx-r,top),p(cx-r,bot))
    sh.draw_bezier(p(cx-r,bot),p(cx-r,bot+k*r),p(cx-k*r,bot+r),p(cx,bot+r))
    sh.draw_bezier(p(cx,bot+r),p(cx+k*r,bot+r),p(cx+r,bot+k*r),p(cx+r,bot))
    sh.draw_line(p(cx+r,bot),p(cx+r,top))
    sh.draw_bezier(p(cx+r,top),p(cx+r,top-k*r),p(cx+k*r,top-r),p(cx,top-r))
    sh.draw_bezier(p(cx,top-r),p(cx-k*r,top-r),p(cx-r,top-k*r),p(cx-r,top))
    sh.finish(color=SLOT,width=1.3,closePath=True)
    sh.commit()

def make_bracket(path,spec=Bracket(),omit=None,wrong_slot=False):
    spec.validate()
    w,d,h,t=spec.width,spec.depth,spec.height,spec.thickness
    s=min(1.7,255/w,155/d,155/h)
    doc=fitz.open(); p=doc.new_page(width=842,height=595)
    p.draw_rect(fitz.Rect(30,27,812,568),color=OUTER,width=.8)
    p.insert_text((50,59),"DESIGN2COST / MOTOR MOUNT BRACKET",fontsize=19,color=OUTER)
    p.insert_text((50,79),"Orthographic drawing | PoC-002 | Units: mm | 90-degree idealized sheet bend",fontsize=10,color=DIM)
    def rect(x,y,a,b,col=OUTER):
        p.draw_rect(fitz.Rect(x,y,x+a*s,y+b*s),color=col,width=1.4)
    fx,fy=55,125
    p.insert_text((fx,109),"FRONT VIEW / MOTOR FACE",fontsize=11,color=OUTER)
    rect(fx,fy,w,h)
    for x,z,dia in spec.hole_centers:
        p.draw_circle(fitz.Point(fx+(w/2+x)*s,fy+(h-z)*s),dia*s/2,color=HOLE,width=1.3)
    p.draw_line(fitz.Point(fx,fy+(h-t)*s),fitz.Point(fx+w*s,fy+(h-t)*s),color=INNER,width=.9)
    tx,ty=55,345
    p.insert_text((tx,329),"TOP VIEW / SLOTTED BASE",fontsize=11,color=OUTER)
    rect(tx,ty,w,d)
    # Rear upright occupies the top edge of the plan view.
    p.draw_line(fitz.Point(tx,ty+t*s),fitz.Point(tx+w*s,ty+t*s),color=INNER,width=.9)
    for i,(x,y) in enumerate(spec.slot_centers):
        _capsule(p,tx+(w/2+x+(3 if wrong_slot and i==0 else 0))*s,ty+(d/2-y)*s,spec.slot_length*s,spec.slot_width*s)
    sx,sy=410,345
    p.insert_text((sx,329),"RIGHT VIEW / L PROFILE",fontsize=11,color=OUTER)
    poly=[(0,h),(d,h),(d,0),(d-t,0),(d-t,h-t),(0,h-t),(0,h)]
    # This is a closed profile with a vertical leg at the back (right).
    p.draw_polyline([fitz.Point(sx+x*s,sy+y*s) for x,y in poly],color=OUTER,width=1.4)
    p.draw_rect(fitz.Rect(390,101,790,305),color=(.75,.80,.87),fill=(.96,.98,1),width=.8)
    p.insert_text((405,120),"DIMENSION & MATERIAL SCHEDULE",fontsize=12,color=OUTER)
    fields=[(label,f"{getattr(spec,attr):g} mm") for label,attr in FIELDS.items()]+[("MATERIAL",spec.material)]
    for idx,(label,val) in enumerate(fields):
        col=idx//7; row=idx%7
        if label!=omit:
            p.insert_text((405+193*col,141+23*row),f"{label}: {val}",fontsize=9.5,color=OUTER)
    p.insert_text((50,530),"Teal: central circular opening + 4 bolt holes. Purple: 2 elongated base slots. Navy: outer profiles.",fontsize=9,color=DIM)
    p.insert_text((50,547),"Concept geometry only. Real bend radius, relief, fastener fit, loads, tolerances and tooling require engineering review.",fontsize=9,color=DIM)
    doc.save(path);doc.close()

def read_bracket(data):
    try: doc=fitz.open(stream=data,filetype="pdf")
    except Exception as e: raise DrawingError("Could not read PDF.") from e
    with doc:
        if len(data)>10*1024*1024 or doc.needs_pass or len(doc)!=1:
            raise DrawingError("Upload an unlocked single-page PDF under 10 MB.")
        p=doc[0]; txt=p.get_text(); values={};missing=[]
        for label,field in FIELDS.items():
            m=re.findall(r"^"+re.escape(label)+r":\s*([0-9]+(?:\.[0-9]+)?)\s*mm\s*$",txt,re.M)
            if len(m)!=1: missing.append(label)
            else: values[field]=float(m[0])
        m=re.findall(r"^MATERIAL:\s*([^\n]+)\s*$",txt,re.M)
        if len(m)!=1: missing.append("MATERIAL")
        else: values["material"]=m[0].strip()
        if missing: raise DrawingError("Missing or ambiguous bracket labels: "+", ".join(missing))
        b=Bracket(**values).validate()
        paths=p.get_drawings()
        def bycolor(color):
            return [q for q in paths if _color_match(q.get("color"),color)]
        outlines=[q["rect"] for q in bycolor(OUTER) if abs(q.get("width",0)-1.4)<.1 and len(q["items"])==1 and q["items"][0][0]=="re"]
        if len(outlines)!=2: raise DrawingError("Expected front and top rectangular vector views.")
        front,top=sorted(outlines,key=lambda r:r.y0)
        s=front.width/b.width
        if s<=0: raise DrawingError("Invalid view scale.")
        for name,r,w,h in (("front",front,b.width,b.height),("top",top,b.width,b.depth)):
            if not (_close(r.width/s,w) and _close(r.height/s,h)): raise DrawingError(f"{name} view conflicts with dimensions.")
        side=[q for q in bycolor(OUTER) if abs(q.get("width",0)-1.4)<.1 and len(q["items"])==6 and all(i[0]=="l" for i in q["items"])]
        if len(side)!=1: raise DrawingError("Missing six-edge side L-profile.")
        r=side[0]["rect"]
        expected=[(0,b.height),(b.depth,b.height),(b.depth,0),(b.depth-b.thickness,0),(b.depth-b.thickness,b.height-b.thickness),(0,b.height-b.thickness)]
        observed=[((it[1].x-r.x0)/s,(it[1].y-r.y0)/s) for it in side[0]["items"]]
        for x,y in expected:
            if not any(_close(x,ox) and _close(y,oy) for ox,oy in observed):
                raise DrawingError("Side profile conflicts with dimensions or thickness.")
        holes=[q["rect"] for q in bycolor(HOLE) if len(q["items"])==4 and all(i[0]=="c" for i in q["items"])]
        slots=[q["rect"] for q in bycolor(SLOT) if sum(i[0]=="l" for i in q["items"])==2 and sum(i[0]=="c" for i in q["items"])==4]
        if len(holes)!=5 or len(slots)!=2: raise DrawingError("Expected 5 circular openings and exactly 2 vector slots.")
        observed_holes=[((r.x0+r.x1-front.x0-front.x1)/(2*s),b.height-((r.y0+r.y1)/2-front.y0)/s,r.width/s,r.height/s) for r in holes]
        for x,z,dia in b.hole_centers:
            match=next((j for j,(ox,oz,ow,oh) in enumerate(observed_holes) if _close(x,ox) and _close(z,oz) and _close(dia,ow) and _close(dia,oh)),None)
            if match is None: raise DrawingError("Front hole location or diameter conflicts with annotations.")
            observed_holes.pop(match)
        observed_slots=[((r.x0+r.x1-top.x0-top.x1)/(2*s), (top.y0+top.y1-r.y0-r.y1)/(2*s),r.width/s,r.height/s) for r in slots]
        for x,y in b.slot_centers:
            match=next((j for j,(ox,oy,ow,oh) in enumerate(observed_slots) if _close(x,ox) and _close(y,oy) and _close(b.slot_width,ow) and _close(b.slot_length,oh)),None)
            if match is None: raise DrawingError("Slot position or size conflicts with annotations.")
            observed_slots.pop(match)
        return b,{"design":"Motor mount bracket","vector_paths":len(paths),"scale_points_per_mm":round(s,4),"validated_views":["Front","Top","Right"],"verified_holes":5,"verified_slots":2,"dimension_schedule":asdict(b)}

def construct_bracket(b):
    b.validate()
    w,d,h,t=b.width,b.depth,b.height,b.thickness
    base=cq.Workplane("XY").box(w,d,t,centered=(True,True,False))
    leg=cq.Workplane("XY").box(w,t,h,centered=(True,True,False)).translate((0,d/2-t/2,0))
    solid=base.union(leg)
    for x,z,dia in b.hole_centers:
        hole=cq.Workplane("XZ",origin=(0,d/2+.1,0)).center(x,z).circle(dia/2).extrude(t+.2)
        solid=solid.cut(hole)
    for x,y in b.slot_centers:
        hole=cq.Workplane("XY").center(x,y).slot2D(b.slot_length,b.slot_width,90).extrude(t+.2)
        solid=solid.cut(hole)
    v=solid.val(); bb=v.BoundingBox()
    if not v.isValid() or len(solid.solids().vals())!=1 or any(abs(a-e)>1e-5 for a,e in zip((bb.xlen,bb.ylen,bb.zlen),(w,d,h))) or not math.isclose(v.Volume(),b.expected_volume,rel_tol=1e-7):
        raise DrawingError("Bracket CAD failed solid, geometry or volume verification.")
    return solid

def read_design(data):
    # Dispatch only explicitly labeled supported families.
    try:
        with fitz.open(stream=data,filetype="pdf") as doc:
            if doc.needs_pass or len(doc)!=1: raise DrawingError("Upload an unlocked single-page vector PDF.")
            is_bracket=TITLE in doc[0].get_text()
    except DrawingError: raise
    except Exception as e: raise DrawingError("Could not read this PDF.") from e
    if is_bracket: return read_bracket(data)
    from .drawing import read_drawing
    return read_drawing(data)
