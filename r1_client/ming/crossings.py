"""Permanent two-level crossings and route markers in absolute coordinates."""
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, hypot
from .world import PLACES, RIVERS, LAND
from .regions import PATHS, nearby, distance_to
from . import jingtong as jt, liao
from .city_wall import CityWall,gate_style

@dataclass(frozen=True)
class Span:
    x: int
    z: int
    c: float
    s: float
    kind: str

    def local(self,x,z):
        a,b=x-self.x,z-self.z
        return a*self.c+b*self.s, b*self.c-a*self.s

    def point(self,u,v):
        return (self.x+u*self.c-v*self.s,self.z+u*self.s+v*self.c)

    @property
    def length(self):
        return 22 if self.kind=='bridge' else 32

    @property
    def high(self):
        return {'bridge':5,'cliff':8,'stockade':5}.get(self.kind,6)

    @property
    def flat(self):
        return 8 if self.kind=='bridge' else 14

    def height(self,u):
        return self.high*max(0,min(1,(self.length-abs(u))/(self.length-self.flat)))

    def covers(self,x,z):
        u,v=self.local(x,z)
        return abs(u)<=self.length+.001 and abs(v)<=3.001

    @lru_cache(1024)
    def ground_boxes(self):
        # Local axes. Bridge foundations reach to 4.925 on either side.
        # An outdoor ramp only needs its parapet and a guard at the toe.
        if not self.field:return ((-22,-5,-6,5),(6,-5,22,5))
        pads=[]
        for sign in (-1,1):
            def strip(a,b,v,w):
                u,t=(a,b) if sign>0 else (-b,-a)
                pads.append((u,v,t,w))
            strip(6,31.5,-3.5,3.5)
            if self.kind=='pass':strip(8,12,-4.25,4.25)
            for edge in (-3,3):
                strip(27,32.25,edge-.5,edge+.5)
        return tuple(pads)

    def cuts_ground(self,x,z):
        u,v=self.local(x,z)
        return any(a<=u<c and b<=v<d for a,b,c,d in self.ground_boxes())

    @property
    def field(self):
        return self.kind in ('cliff','pass','gallery','junction')

def city_spans(p):
    if p.bridge:
        yield Span(p.x,p.z-6,1.,0.,'bridge')
    if p.kind in ('capital','fort','jin'):
        kind={'capital':'palace','fort':'wall','jin':'stockade'}[p.kind]
        yield CityWall(p.x,p.z,kind,gate_style(p.name),p.name)

@dataclass(frozen=True)
class Mark:
    x: int
    z: int
    kind: str
    quarter: int
    road: tuple
    t: float
    camp: str | None = None

def cells(index,x,z,r):
    for i in range(int((x-r)//128),int((x+r)//128)+1):
        for j in range(int((z-r)//128),int((z+r)//128)+1):
            for item in index.get((i,j),()):
                if max(abs(item.x-x),abs(item.z-z))<=r:
                    yield item

def put(index,item):
    index.setdefault((item.x//128,item.z//128),[]).append(item)

TOWNS={}
for p in PLACES.values():
    put(TOWNS,p)

def corners(x,z,lines,margin):
    for line in lines:
        for (a,b),(c,d) in zip(line,line[1:]):
            if min(a,c)-margin<=x<=max(a,c)+margin and min(b,d)-margin<=z<=max(b,d)+margin:
                if distance_to(((a,b),(c,d)),x,z)<margin: return True
    return False

def bank_segments(lines):
    # Thousands of marker candidates query the same shorelines. Bin only
    # nearby segments, keeping the exact segment test and placement order.
    bins={}
    for line in lines:
        for (x,z),(u,v) in zip(line,line[1:]):
            for i in range((min(x,u)-32)//512,(max(x,u)+32)//512+1):
                for j in range((min(z,v)-32)//512,(max(z,v)+32)//512+1):
                    bins.setdefault((i,j),[]).append(((x,z),(u,v)))
    return bins

@lru_cache(None)
def field_spans():
    out={}
    # Town aprons, water and overlapping ramps cannot be sacrificed for a
    # crossing. Ground remains the through route even when the deck is occupied.
    def place(x,z,c,s,kind,roads):
        x,z=round(x/2)*2,round(z/2)*2
        if any(cells(TOWNS,x,z,131)) or any(cells(out,x,z,148)): return
        if corners(x,z,RIVERS.values(),64) or corners(x,z,[p+[p[0]] for p in LAND],64): return
        if any(r not in roads and r.projection(x,z)[1]<47 for r in nearby(x,z)):return
        put(out,Span(x,z,c,s,kind))

    # At a real intersection align the ramps to the upper road. Both roads
    # remain continuous. Keep highly oblique junctions at grade.
    roads=list(PATHS.values())
    for i,r in enumerate(roads):
        for q in roads[i+1:]:
            det=r.dx*q.dz-r.dz*q.dx
            if abs(det)<.87: continue
            x,z=q.x-r.x,q.z-r.z
            a=(x*q.dz-z*q.dx)/det
            b=(x*r.dz-z*r.dx)/det
            if 135<a<r.length-135 and 135<b<q.length-135:
                place(*r.point(a/r.length),q.dx,q.dz,'junction',(r,q))

    for r in roads:
        if r.length<315: continue
        key=r.a,r.b
        crossings=liao.xifeng.SPANS.get(key) or liao.beilu.SPANS.get(key) or liao.qianshan.SPANS.get(key) or liao.haizhou.SPANS.get(key) or liao.youtun.SPANS.get(key) or liao.yizhou.SPANS.get(key) or liao.yalu.SPANS.get(key) or liao.south.SPANS.get(key)
        if crossings:
            for _,kind,station,offset,*_ in crossings:
                place(*r.point(station/r.length,offset),r.dz,-r.dx,kind,(r,))
            continue
        if key in liao.north.SPANS:
            for name,(station,offset),_ in liao.north.crossings(key,r.length):
                place(*r.point(station/r.length,offset),r.dz,-r.dx,'cliff' if offset else 'pass',(r,))
            continue
        if key in liao.east.SPANS:
            place(*r.point(.5),r.dz,-r.dx,'cliff' if key==liao.east.SUZI else 'pass',(r,))
            continue
        # On longer ridge routes, one high shelf per mountain section.
        for t in [.5]+[(i+.5)/len(r.zones) for i in range(len(r.zones))
                       if abs((i+.5)/len(r.zones)-.5)*r.length>400 and i%3==1]:
            kind=r.zones[r.section(t)][1]
            if kind=='山岭': style='cliff'
            elif t!=.5 or r.mode!='驿路':continue
            elif kind in ('辽野','沙碛'):style='pass'
            elif kind=='水乡':style='gallery'
            else:style='pass' if (r.a,r.b)==('京师','通州') or (r.x+r.z)%6==0 else 'junction'
            for offset in (0,-44,44):
                t1=t+offset/r.length
                x,z=r.point(t1)
                if any(cells(out,x,z,155)): break
                place(x,z,r.dz,-r.dx,style,(r,))
                if any(cells(out,x,z,4)): break
    return out

@lru_cache(None)
def milestones():
    out={}
    spans=field_spans()
    from . import wilderness as wild
    wild.prepare()
    rivers=bank_segments(RIVERS.values())
    coast=bank_segments(p+[p[0]] for p in LAND)
    for key,r in PATHS.items():
        if key==jt.KEY:
            for name,x,z,*_ in jt.SITES:
                put(out,Mark(jt.X+x,jt.Z+z,name,0,key,x/jt.END))
            continue
        plan=wild.plan(key)
        def place(origin,kind,quarter=0,side=1,camp=None):
            s,v=origin
            small=kind in ('碑','断碑','旗标','路木')
            size=8 if small else 16
            bank=kind in ('晒鱼棚','木排','水碓','渡棚','断舟','缆桩','挂网架','破舟','舢板棚','筏屋','晒网院','鱼梁','芦棚哨船','舟粮垛')
            choices=[]
            for offset in (size,size+5,size+10,size+16):
                for ds,dv in ((0,side),(0,-side),(-1,0),(1,0),(-.8,side*.8),(.8,-side*.8)):
                    t=(s+ds*offset)/r.length
                    x,z=map(round,r.point(t,v+dv*offset))
                    if any(cells(TOWNS,x,z,55 if small else 62)) or any(cells(out,x,z,19)):continue
                    if any(cells(spans,x,z,48)):continue
                    clearance=3 if small else 11
                    if wild.track(x,z)[0]<clearance or wild.features(x,z)[1]<1.16:continue
                    cell=x//512,z//512
                    if corners(x,z,rivers.get(cell,()),clearance+7) or corners(x,z,coast.get(cell,()),clearance):continue
                    if jt.local(x,z) and jt.weight(x-jt.X,z-jt.Z)>.01:continue
                    mark=Mark(x,z,kind,quarter,key,t,camp)
                    if bank:
                        distance=(wild.features(x,z)[1]-1)*24
                        choices.append((abs(distance-8)+.2*offset,mark))
                    else:
                        put(out,mark)
                        return True
            if choices:
                put(out,min(choices,key=lambda q:q[0])[1])
                return True
        for trail in plan.trails:
            court=liao.COURTS.get(trail.name)
            if court:
                x,z=map(round,wild.world(r,trail.target))
                for u,v,kind in court:
                    a,b=x+u,z+v
                    put(out,Mark(a,b,kind,0,key,r.projection(a,b)[0],trail.name))
            else:place(trail.target,trail.model,camp=trail.name)
        if key==liao.yalu.RIVER:
            x,z=PLACES['镇江堡'].xy
            for u,v,kind in liao.yalu.WHARF:
                put(out,Mark(x+u,z+v,kind,0,key,1.))
        count=4*max(1,ceil(r.length/570))
        for i in range(1,count):
            q=i*4//count if i*4%count==0 else 0
            s=r.length*i/count
            k=plan.style(s)
            models=wild.STYLES[k][-1].split()
            kind=models[(q-1)%len(models)] if q or i%3==0 else '碑'
            for ds in (0,28,-28,55,-55):
                selected=liao.roadside(key,(s+ds)/r.length,i,kind)
                if 55<s+ds<r.length-55 and place(plan.point(s+ds),selected,q,1 if i%2 else -1):break
        if r.length<200 and not any(m.road==key for m in cells(out,r.x,r.z,235)):
            # A few border settlements share a single narrow apron.
            for side in (-1,1):
                if place((r.length*.5,side*60),'碑',2,side):break
    return out
