"""Offline swept-volume tests. python -m ming.check_pilotage [town ...]"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from math import cos,sin,pi,ceil,floor,dist,hypot
from pathlib import Path
import json,sys
from . import waterways as ww, pilotage as pilot
from .scene import Patch,TIDE
from . import liao,landings,jingtong as jt
from .models import settlement,Mesh
from .city_wall import CityWall,circuit
from .crossings import city_spans
from .world import PLACES,island

# Conservative rectangular envelope of every vertex, including gear.
# Margin is on top of the full sweep. The vertical check includes the keel.
SIDE=.105
VERT=.115

@dataclass(frozen=True)
class Bounds:
    stern:float
    bow:float
    half:float
    keel:float
    top:float

    @property
    def length(self):return self.bow-self.stern

def bounds(vertices):
    x,y,z=zip(*vertices)
    return Bounds(min(x),max(x),max(max(z),-min(z)),min(y),max(y))

@lru_cache(None)
def measure(rig,size,lift,stowed=True):
    from .liaonan_art import vessel
    return bounds([(x*size,y*size+lift,z*size) for face,_,_ in vessel(rig,stowed).faces for x,y,z in face])

def envelope(boat):
    return measure(boat.rig,boat.size,boat.lift)

def norm(a):return (a+pi)%(2*pi)-pi

def project(box,x,z,angle,advance=0,turn=0,extra=SIDE):
    # Midpoint pose of one complete leg interval. Include translation
    # and a bound on the rotation of the furthest corner. For a circular
    # arc the centre deviates from the midpoint tangent by <= s*theta/8.
    c,s=cos(angle),sin(angle)
    tail=(box.stern+box.bow)/2
    rotation=hypot(max(-box.stern,box.bow),box.half)*abs(turn)*.5
    dx=box.length*.5+advance*.5+rotation+extra
    dz=box.half+rotation+advance*abs(turn)/8+extra
    return (x+c*tail,z+s*tail,c,s,dx,dz,abs(c)*dx+abs(s)*dz,abs(s)*dx+abs(c)*dz)

def intersect(a,b):
    x,z,c,s,l,w,m,n=a
    u,v,h,k,r,t,e,f=b
    x-=u
    z-=v
    if abs(x)>m+e or abs(z)>n+f:return False
    co=abs(c*h+s*k)
    si=abs(c*k-s*h)
    return (abs(x*c+z*s)<=l+r*co+t*si and abs(z*c-x*s)<=w+t*co+r*si and
            abs(x*h+z*k)<=r+l*co+w*si and abs(z*h-x*k)<=t+w*co+l*si)

def rect(x,z,u,v):
    dx,dz=(u-x)*.5,(v-z)*.5
    return ((x+u)*.5,(z+v)*.5,1.,0.,dx,dz,dx,dz)

def cells(box,spacing):
    x,z,_,_,_,_,dx,dz=box
    for a in range(floor((x-dx)/spacing),floor((x+dx)/spacing)+1):
        for b in range(floor((z-dz)/spacing),floor((z+dz)/spacing)+1):
            yield a,b

class Chart:
    def __init__(self,p):
        self.p=p
        self.solids={}
        self.beds={}
        self.points={}
        self.patch=None
        self.tide=TIDE

    def add(self,shape,bottom,top,label):
        for key in cells(shape,8):
            self.solids.setdefault(key,set()).add((shape,bottom,top,label))

    def mesh(self,m,label,window,offset=(0,0),angle=0):
        a,b,u,v=window
        for pts,color,mat in m.faces:
            x,y,z=zip(*pts)
            if mat==4:continue
            x0,z0=min(x)+offset[0],min(z)+offset[1]
            x1,z1=max(x)+offset[0],max(z)+offset[1]
            if x0>u or x1<a or z0>v or z1<b:continue
            if angle:
                c,s=cos(angle),sin(angle)
                a1,b1=zip(*((u*c+v*s,v*c-u*s) for u,_,v in pts))
                cx,cz=(min(a1)+max(a1))/2,(min(b1)+max(b1))/2
                L,W=(max(a1)-min(a1))/2,(max(b1)-min(b1))/2
                hull=(cx*c-cz*s+offset[0],cx*s+cz*c+offset[1],c,s,L,W,abs(c)*L+abs(s)*W,abs(s)*L+abs(c)*W)
            else:hull=rect(x0,z0,x1,z1)
            self.add(hull,min(y),max(y),label)

    def bed(self,i,j):
        # Lattice matches the loaded tile (even X, odd Z). The channel
        # contains open water; its facing is modelled separately.
        if (i,j) in self.beds:return self.beds[i,j]
        x,z=self.p.x+i,self.p.z+j
        if self.p.name in PLACES and (x,z) in ww.basin_cells(self.p):return TIDE-ww.DEPTH,None
        s=self.patch
        if s is None or max(abs(x-s.cx),abs(z-s.cz))>100:
            s=self.patch=Patch(x,z+1,survey=True)
        pts=[]
        for a,b in ((x,z),(x,z+2),(x+2,z+2),(x+2,z)):
            if (a,b) not in self.points:
                self.points[a,b]=s.ground(a,b),s.deck_samples.get((a,b))
            y,deck=self.points[a,b]
            if deck is not None:s.deck_samples[a,b]=deck
            pts.append((a,y,b))
        _,mat,_=s.terrain(x+1,z+1)
        top=s.high_deck(x,z,pts) if mat==10 else None
        if top and s.bank_piles(x,z):
            # The pile stands on a vertex shared by four tiles. Check
            # its actual footprint even at the start of a new segment.
            self.add(rect(i-.19,j-.19,i+.19,j+.19),TIDE-1.3,top[0][1],'岸桩')
        # Blue-water tiles carry no ground triangles beyond the shore.
        floor_y=max(h for _,h,_ in pts)
        if mat==4 and s.peninsula and all(island((a,b))<0 for a,_,b in pts):
            floor_y=min(floor_y,TIDE-4.)
        ceiling=min(h for _,h,_ in top)-.38 if top else None
        if self.tide==jt.WATER and not jt.in_water(i+1,j+1):floor_y=0
        self.beds[i,j]=floor_y,ceiling
        return floor_y,ceiling

    def check(self,shape,box,stats):
        keel=self.tide+box.keel
        high=self.tide+box.top
        x,z,_,_,_,_,dx,dz=shape
        # Materialise bank piles at neighbouring grid vertices first.
        for a in range(ceil((x-dx-.19)/2)*2,floor((x+dx+.19)/2)*2+1,2):
            for b in range(ceil((z-dz+.81)/2)*2-1,floor((z+dz+1.19)/2)*2,2):
                self.bed(a,b)
        hits=set()
        for key in cells(shape,8):hits.update(self.solids.get(key,()))
        for obstacle,bottom,top,name in hits:
            if top<keel-VERT or not intersect(shape,obstacle):continue
            if bottom<high+VERT:
                raise ValueError(name,tuple(round(v,2) for v in obstacle[:2]),round(bottom,2))
            stats['head']=min(stats['head'],bottom-high)
            if self.p.name=='苏州府':
                station=obstacle[1]
                if abs(station)>45 or -11<station<-1:
                    kind='gate' if abs(station)>45 else 'bridge'
                    stats[kind]=min(stats.get(kind,1000.),bottom-high)
        x,z,_,_,_,_,dx,dz=shape
        for a in range(floor((x-dx)/2)*2,floor((x+dx)/2)*2+1,2):
            for b in range(floor((z-dz+1)/2)*2-1,floor((z+dz+1)/2)*2,2):
                if not intersect(shape,rect(a,b,a+2,b+2)):continue
                bed,roof=self.bed(a,b)
                if bed>keel-VERT:raise ValueError('河床或陆地',a,b,round(bed,2))
                stats['bottom']=min(stats['bottom'],keel-bed)
                if roof is not None:
                    if roof<high+VERT:raise ValueError('外河桥底',a,b,round(roof,2))
                    stats['head']=min(stats['head'],roof-high)

def sweep(chart,legs,box,target,obstacles=(),astern=False,minimum=None,pad=SIDE):
    minimum=minimum or box.length
    stats=dict(head=1000.,bottom=1000.,radius=1000.,length=0.,steps=0)
    last=None
    for leg in legs:
        pos=leg.at(0)
        if last:
            assert dist(pos[:2],last[:2])<1e-4 and abs(norm(pos[2]-last[2]))<1e-5,(pos,last)
        if leg.bend:
            radius=leg.length/abs(leg.bend)
            assert radius>=minimum-1e-6,(radius,minimum)
            stats['radius']=min(stats['radius'],radius)
        stats['length']+=leg.length
        n=max(1,ceil(leg.length/(.28 if leg.bend else 2.)))
        for i in range(n):
            x,z,a=leg.at((i+.5)/n)
            shape=project(box,x,z,a+(pi if astern else 0.),leg.length/n,leg.bend/n,pad)
            try:
                for other in obstacles:
                    if intersect(shape,other):raise ValueError('邻泊船',other[:2])
                chart.check(shape,box,stats)
            except ValueError as e:
                raise ValueError((round(x,2),round(z,2)),*e.args) from e
        stats['steps']+=n
        last=leg.at(1)
    assert dist(last[:2],target[:2])<1e-5 and abs(norm(last[2]+pi*astern-target[2]))<1e-5,(last,target)
    return dict(**{k:round(v,3) if v!=1000 else None for k,v in stats.items()},
                astern=astern,size=[round(v,3) for v in (box.length,2*box.half,-box.keel,box.top)])

def precinct(n):
    p=PLACES[n]
    chart=Chart(p)
    d=ww.berth(p)
    window=(-21,-56,6,56) if not d else (d.rect[0]-1,d.rect[1]-1,d.rect[2]+1,d.rect[3]+1)
    chart.mesh(settlement(p,boats=False),'岸线或构件',window)
    for s in city_spans(p):
        if isinstance(s,CityWall):chart.mesh(circuit(s.kind,s.style,n),'城墙',window)
    rows=[]
    errors=[]
    boats=pilot.fleet(p)
    for i,b in enumerate(boats):
        box=envelope(b)
        others=[project(envelope(t),t.x,t.z,t.angle,extra=0.) for t in boats if t!=b]
        gap=(d.width/2-abs(b.z-d.z) if d else 5-abs(b.x+13))-1.12-box.half
        assert SIDE<gap<.6,(n,gap)
        for south in ((False,True) if n=='苏州府' else (False,)):
            try:
                legs=pilot.arrival(p,b,south=south)
                stats=sweep(chart,legs,box,(b.x,b.z,b.angle),others,south)
                if n=='苏州府' and not south:
                    # Recheck both reverse curves with progressively larger
                    # padding on all sides. Report the last passing lower bound.
                    lo,hi=SIDE,2.
                    for _ in range(11):
                        test=(lo+hi)/2
                        try:
                            sweep(chart,legs[-3:-1],box,legs[-2].at(1),others,pad=test)
                            lo=test
                        except ValueError:hi=test
                    stats['bend_margin']=floor(lo*1000)/1000
                rows.append(dict(name=n,slot=i+1,rig=b.rig,source=('南水门' if south else '北水门') if not d else '外河',
                                 gap=round(gap,3),**stats))
            except (ValueError,AssertionError) as e:
                errors.append((n,i+1,south,repr(e)))
    return rows,errors

def cargo():
    from . import jingtong_art as art
    chart=Chart(PLACES['京师'])
    chart.tide=jt.WATER
    boat=art.grain()
    old=art.place('旧埠')
    x,z,base=next((x,z,y+.08) for name,x,z,y,_,_ in jt.SITES if name=='旧埠')
    shape=bounds([(v,h+base-jt.WATER,10-u) for pts,_,_ in boat.faces for u,h,v in pts])
    fixed=Mesh()
    fixed.faces=[([(u+x,h+base,v+z) for u,h,v in pts],c,t)
                 for pts,c,t in old.faces if (pts,c,t) not in boat.faces]
    chart.mesh(fixed,'旧埠',(410,70,455,113))
    chart.add(rect(424,91,434,97),-.35,0,'旧埠主栈')
    class Capture:
        cx=cz=-200
        def add(self,m,x,z):chart.mesh(m,'木桥',(428,-50,470,78),(x,z))
    for k in jt.BRIDGES:art.timber_bridge(Capture(),448,k)
    approach=[pilot.line((448,-87),(448,68))]
    goal=(x+10,z)
    approach+=pilot.shift((448,68),(439,89),pi/2,14.45)
    approach.append(pilot.line((439,89),goal))
    return dict(name='芦湾旧埠',slot=1,rig='粮船',source='双木桥',gap=.53,
                **sweep(chart,approach,shape,(*goal,pi/2)))

def branch(name):
    from types import SimpleNamespace
    x,z,angle=landings.spot(name)
    p=SimpleNamespace(x=2*round(x/2),z=2*round(z/2),name=None)
    chart=Chart(p)
    m=Mesh()
    landings.wharf(m,name,False)
    chart.mesh(m,'栈台',(-24,-24,24,24),(-p.x,-p.z),angle)
    sign=landings.LANDINGS[name][3]
    end=(x+23.46*cos(angle)-3.8*sign*sin(angle),z+23.46*sin(angle)+3.8*sign*cos(angle))
    assert Patch(p.x,p.z,survey=True).ground(*end)>.18,(name,'悬空栈桥')
    course=landings.course(name)
    others=[project(shape,u-p.x,v-p.z,b,extra=0.) for _,_,u,v,b,_,shape in flotilla()]
    start=pilot.line((x,z),course[0].at(1)[:2])
    legs=[l.offset(-p.x,-p.z) for l in pilot.back([start,*course[1:]])]
    rig='舟' if name in ('夜渡粮滩','东江芦营','伏舟湾') else '网'
    box=measure(rig,.72,.04)
    return dict(name=name,slot=1,rig=rig,source=landings.LANDINGS[name][1],gap=round(2.25-.2965-box.half,3),
                **sweep(chart,legs,box,(x-p.x,z-p.z,angle),others))

def flotilla():
    from . import yalu_art as art
    for region in (liao.south,liao.yalu,liao.youtun):
        for i,(x,z,*rest) in enumerate(region.boats()):
            if region==liao.yalu:
                angle,rig=rest
                shape=bounds([(v,h,-u) for f,_,_ in art.craft(rig).faces for u,h,v in f])
                angle+=pi/2
            else:
                scale,angle,rig=rest
                shape=measure(rig,scale,0.,False)
            yield region,i,x,z,angle,rig,shape

def harbour(name):
    from . import yalu_art
    p=PLACES[name]
    chart=Chart(p)
    south=name=='旅顺口'
    chart.mesh(settlement(p),'埠岸',(-80,66,118,192))
    if not south:
        model=Mesh()
        yalu_art.landing(model,0,0,TIDE,tied=False)
        chart.mesh(model,'渡口',(24,87,110,180),angle=.47)
    others=[]
    for region,i,x,z,a,rig,box in flotilla():
        x-=p.x
        z-=p.z
        if region==liao.south and south and i==26 or region==liao.yalu and not south and i==10:
            target=x,z,a
            size=box
            kind=rig
        elif max(abs(x),abs(z))<230:others.append(project(box,x,z,a,extra=0.))
    x,z,a=target
    run=85 if south else -56
    route=[pilot.line((x-run*cos(a),z-run*sin(a)),(x,z))]
    return dict(name=name,slot=1,rig=kind,source='近海' if south else '鸭绿江',gap=round((4.14 if south else 2.28)-size.half,3),
                **sweep(chart,route,size,target,others,not south))

def luan(slot):
    from . import xifeng_art as art,xifeng
    from types import SimpleNamespace
    r=xifeng.axes()[xifeng.RIVER]
    s=art.ferries()[slot-1]
    def point(d):return r.point(s/r.length,xifeng.PONTOON[2]+d)
    x,z=point(art.MOORING)
    p=SimpleNamespace(x=2*round(x/2),z=2*round(z/2),name=None)
    leg=pilot.line(point(80),point(art.MOORING)).offset(-p.x,-p.z)
    chart=Chart(p)
    fixed=Mesh()
    art.ferry(fixed,omit=slot)
    chart.mesh(fixed,'滦河浮桥或邻船',(-64,-64,64,64),(-p.x,-p.z),leg.heading)
    box=bounds([(u,h-TIDE,v) for pts,_,_ in art.lighter(slot).faces for u,h,v in pts])
    return dict(name='石梯子渡',slot=slot,rig='驳船',source='滦河上游',gap=round(3.13-box.half,3),
                **sweep(chart,[leg],box,(x-p.x,z-p.z,leg.heading)))

def special():
    for slot in (1,2):yield luan(slot)
    for fn,n in [(cargo,None),(harbour,'旅顺口'),(harbour,'镇江堡')]+[(branch,n) for n in landings.LANDINGS]:
        try:yield fn(n) if n else fn()
        except (ValueError,AssertionError) as exc:
            print(n or '芦湾旧埠',repr(exc),flush=True)

def nearby_quays(chart):
    # Check anchors against other scene layers, including the shore walks.
    p=chart.p
    for name in landings.LANDINGS:
        x,z,angle=landings.spot(name)
        if dist((p.x,p.z),(x,z))<95:
            m=Mesh()
            landings.wharf(m,name)
            chart.mesh(m,name,(-70,-70,70,70),(-p.x,-p.z),angle)
    for name in ('旅顺口','镇江堡'):
        site=PLACES[name]
        if dist((p.x,p.z),(site.x,site.z+105))>182:continue
        m=Mesh()
        if name=='旅顺口':m=settlement(site)
        else:
            from . import yalu_art
            yalu_art.landing(m,0,0,TIDE)
        chart.mesh(m,name,(-76,-76,76,76),(site.x-p.x,site.z-p.z))

def open_water():
    # Anchorage vessels have no assigned quay. Check the entire footprint,
    # neighbouring anchors and a local approach in either direction.
    from types import SimpleNamespace
    allships=list(flotilla())
    assert len({(u,v) for _,_,u,v,*_ in allships})==len(allships)
    for region,i,x,z,a,kind,box in allships:
        if (region==liao.south and i==26) or (region==liao.yalu and i==10):continue
        p=SimpleNamespace(x=round(x/2)*2,z=round(z/2)*2,name=None)
        chart=Chart(p)
        nearby_quays(chart)
        others=[project(shape,u-p.x,v-p.z,b,extra=0.) for _,_,u,v,b,_,shape in allships
                if (u,v)!=(x,z) and dist((u,v),(x,z))<96]
        name=region.__name__.split('.')[-1]+str(i+1)
        x-=p.x
        z-=p.z
        failures=[]
        for direction in (1,-1):
            run=box.length*direction
            arrival=pilot.line((x-run*cos(a),z-run*sin(a)),(x,z))
            try:
                data=sweep(chart,[arrival],box,(x,z,a),others,direction<0)
                yield dict(name=name,slot=1,rig=kind,source='外水锚位',**data)
                break
            except ValueError as e:failures.append(e.args)
        else:print(name,kind,failures,flush=True)

if __name__=='__main__':
    names=sys.argv[1:] or [n for n,p in PLACES.items() if ww.berth(p) or n=='苏州府']
    rows=[]
    errors=[]
    with ProcessPoolExecutor(min(5,len(names))) as pool:
        for hits,bad in pool.map(precinct,names):
            rows.extend(hits)
            errors.extend(bad)
            for error in bad:print(*error,flush=True)
    if not sys.argv[1:]:
        assert all(pilot.fleet(PLACES[n]) for n in names)
        hand=list(special())
        offshore=list(open_water())
        if len(hand)!=5+len(landings.LANDINGS) or len(offshore)+2!=len(list(flotilla())):
            errors.append('missing landing or anchorage')
        rows.extend(hand+offshore)
        print(len({(row['name'],row['slot']) for row in rows if 'gap' in row}),'boats with berths')
        print(len(hand),'custom berths',len(offshore),'local anchorages')
    print(len(names),'towns',len(rows),'arrivals',len(errors),'failures')
    if errors:sys.exit(1)
    if not sys.argv[1:]:
        (Path(__file__).parent/'preview'/'pilotage.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),'utf8')
