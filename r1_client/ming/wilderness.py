"""Deterministic geometry shared by streaming, area detection and the atlas.
Only the longitudinal station is linear. Collision, art and minimap all use
the same paths in world space. Nothing is seeded from the camera position.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, cos, hypot, sin
from random import Random
from .world import LAND, RIDGES, geo, island, PLACES
from .regions import PATHS, nearby, distance_to
from .frontier import PLANS
from .crossings import field_spans, cells, TOWNS, Span
from . import jingtong as jt, liao

# Palette id, transverse excursion, typical relief, route geometry, destinations.
STYLES={
 '堤':(10,34,12,'沙洲 汊口 双堤','柳亭 水车 鱼架 粮仓'),
 '原':(11,39,16,'牧野 故道 村落','驿亭 窑场 井亭 牌坊'),
 '林':(12,48,19,'故道 谷地 村落','井亭 山寺 驿亭 塔'),
 '岭':(13,61,29,'盘山 绝壁 谷地','山寺 烽台 山亭 塔'),
 '塬':(14,49,24,'冲沟 台塬 绝壁','窑场 井亭 边营'),
 '塞':(15,41,22,'烽堡 军屯 谷地','炮垒 烽台 边营 瞭楼'),
 '海':(16,36,15,'盐湾 军屯 双堤','盐场 鱼架 瞭楼 粮仓'),
 '沙':(17,52,18,'沙梁 烽堡 台塬','井亭 烽台 边营'),
 '圩':(18,31,10,'圩田 汊口 双堤','柳亭 水车 稻田 鱼架'),
 '梯':(19,57,26,'梯田 盘山 冲沟','山亭 稻田 山寺 水车'),
 '峰':(20,54,32,'峰丛 盘山 绝壁','山亭 塔 井亭 山寺'),
 '茶':(21,46,20,'茶坡 梯田 谷地','山亭 山寺 井亭 柳亭'),
 '松':(22,45,20,'烽堡 牧野 故道','边营 烽台 瞭楼'),
}
def style(x,z):
    a,b=geo(x,z)
    if b>36 and a<105.6:return '沙'
    if b>39 and a>=119:return '松'
    if 34.8<b<40.5 and 105.6<a<113.4:return '塬'
    if b<20.35 or b<23.5 and 112<a<116 or a>118.8 and b<27.5:return '海'
    if b<28.9 and 104<a<111.2:return '峰'
    if 28.4<b<31.8 and 103.45<a<105:return '圩'
    if b<29.1 and a<104:return '梯'
    if min(distance_to(l,x,z) for l in RIDGES)<1080:return '岭'
    if b<28.8 or 28.8<b<30.25 and 117<a<120:return '茶'
    if b<33.3 and a>110.6:return '圩'
    if b<33.8 and a<109.9:return '梯'
    if b>39.9:return '塞'
    if b>35 and a>117.3:return '林'
    return '原'

def generated(r):
    rng=Random(r.x*137+r.z*307+PLACES[r.b].x*23+PLACES[r.b].z)
    main,trails,pools,hills,styles=[],[],[],[],[]
    length=r.length
    for i,zone in enumerate(r.zones):
        lo=i*length/len(r.zones)
        hi=(i+1)*length/len(r.zones)
        k=style(*r.point((lo+hi)*.5/length))
        styles.append(k)
        _,bend,height,choices,models=STYLES[k]
        lo=max(lo,min(61,length*.35))
        hi=min(hi,length-min(61,length*.35))
        span=hi-lo
        if span<16:continue
        sign=rng.choice((-1,1))
        amp=min(bend,span*.35)*rng.uniform(.78,1.18)
        form=rng.choice(choices.split())
        def at(t,v):return (lo+t*span,v*sign)
        def pool(t,v,w,d):pools.append((*at(t,v),w,d))
        def hill(t,v,w,d,h):hills.append((*at(t,v),w,d,h))
        def branch(a,b,*pts):
            trails.append(('',rng.choice(models.split()),lo+a*span,
                           [at(t,v) for t,v in pts],None if b is None else lo+b*span))
        # Broad bends with a different number, placement and amplitude of
        # extrema in each reach. The return path can cross several extrema.
        count=max(1,round(span/rng.uniform(76,145)))
        for j in range(count):
            main.append(at((j+rng.uniform(.32,.68))/count,(-1)**j*amp*rng.uniform(.58,1)))
        if span<65:continue
        t=rng.uniform(.22,.39)
        u=rng.uniform(.63,.81)
        off=rng.uniform(43,77)
        if form in ('圩田','汊口','双堤','沙洲'):
            pool(t,1,span*.047,114)
            pool(u,3,span*.053,89)
            if form=='圩田':
                for v in (-1,1):pool(.5,v*35,span*.15,16)
                branch(.08,.92,(.21,-58),(.73,-65),(.87,-44))
                branch(.14,.85,(.28,59),(.65,72))
            elif form=='沙洲':
                branch(.03,.91,(.27,-off),(.54,-85),(.8,-53))
                branch(.41,None,(.44,49),(.56,83))
            else:
                branch(.05,.55,(.16,-off),(.43,-off*.86))
                branch(.5,.96,(.6,off),(.88,off*.8))
                if form=='汊口':pool(.5,-81,span*.18,28)
        elif form in ('绝壁','盘山','梯田','茶坡','峰丛'):
            if form=='盘山' and span>208:
                main[-count:]=[at(a,b*amp) for a,b in ((.13,.5),(t,.94),(.47,.32),
                                (.40,-.39),(.55,-1),(.68,-.76),(.79,.30),(.89,.55))]
            hill(.39,0,span*.16,42,height)
            hill(.79,-39,span*.14,36,height*.94)
            branch(.04,.88,(.14,-45),(t,-94),(.56,-104),(u,-78))
            if form in ('峰丛','绝壁'):
                branch(.87,None,(.81,42),(.69,82),(.54,76))
                hill(.54,42,31,36,height)
                if form=='峰丛':pool(.24,-47,31,18)
            else:
                branch(.49,.96,(.59,57),(u,83),(.88,68))
                if form=='梯田':pool(.51,92,40,18)
        elif form in ('台塬','冲沟','谷地','沙梁','盐湾'):
            hill(t,-14,span*.12,44,height)
            hill(u,18,span*.11,37,height*.88)
            branch(.1,.79,(.16,-54),(.35,-off-19),(.51,-52),(.68,-67))
            if form=='盐湾':pool(.6,80,span*.43,54)
            elif form=='冲沟':hill(.56,60,22,71,-17)
            elif form=='沙梁':pool(.38,-53,24,16)
            else:branch(.81,None,(.89,42),(.8,91))
        else:
            hill(t,0,span*.13,38,height)
            branch(.03,.58,(.16,-59),(t,-off-11),(.48,-40))
            if form in ('烽堡','军屯','村落'):
                branch(.33,.95,(.42,52),(u,off+16),(.83,48))
                hill(u,21,46,33,height)
            elif form=='牧野':pool(u,25,34,24)
            else:branch(.7,None,(.73,-61),(.91,-79))
        if span>245 and rng.random()<.67:
            mark,model,a,pts,b=trails[-1]
            s,v=pts[0]
            direction=1 if v>0 else -1
            trails.append(('',rng.choice(models.split()),(s,v),
                           [(s-22,v+direction*23),(s+9,v+direction*43)],None))
    if (r.a,r.b)==('京师','密云'):
        # The eastern fork of this switchback would land inside the separate
        # hand-shaped temple precinct of the Tongzhou level.
        trails[0]=('', '烽台', 93,[(142,-92),(225,-108),(291,-79)],330)
    if not trails:
        # Adjacent towns: use a path outside their common forecourt.
        trails.append(('',rng.choice(('井亭','驿亭')),length*.33,
                       [(length*.36,64),(length*.52,84),(length*.67,65)],length*.67))
    return styles,main,trails,pools,hills

@dataclass
class Trail:
    name:str
    model:str
    points:list
    dead:bool
    @property
    def target(self):
        return self.points[-1 if self.dead else len(self.points)//2]

@dataclass
class Plan:
    key:tuple
    styles:list
    main:list
    trails:list
    pools:list
    hills:list
    def point(self,s):
        return interpolate(self.main,s)
    def style(self,s):
        r=PATHS[self.key]
        return self.styles[r.section(min(1,max(0,s/r.length)))]

def interpolate(line,s):
    # Choose the first encounter on a switchback.
    for a,b in zip(line,line[1:]):
        if a[0]<=s<=b[0]:
            return s,a[1]+(b[1]-a[1])*(s-a[0])/max(.0001,b[0]-a[0])
    return line[-1]

def world(r,pt):
    return r.point(pt[0]/r.length,pt[1])

def skirt(r,line,obstacle,width,depth):
    """Route around a town apron or the envelope of a raised approach.
    Coordinates shared with a lower through road can exit along its axis.
    """
    def local(p):return obstacle.local(*world(r,p))
    def position(q):
        x,z=obstacle.point(*q)
        x,z=x-r.x,z-r.z
        return x*r.dx+z*r.dz,z*r.dx-x*r.dz
    def crosses(a,b):
        lo,hi=0.,1.
        for x,y,size in zip(a,b,(width-.01,depth-.01)):
            if abs(x-y)<1e-6:
                if abs(x)>=size:return False
                continue
            u,v=(-size-x)/(y-x),(size-x)/(y-x)
            lo,hi=max(lo,min(u,v)),min(hi,max(u,v))
        return lo<hi
    def outside(p):
        u,v=local(p)
        if abs(u)>=width or abs(v)>=depth:return p
        if abs(u)*depth>abs(v)*width:u=width if u>=0 else -width
        else:v=depth if v>=0 else -depth
        return position((u,v))
    line=[outside(pt) for pt in line]
    corners=[(-width,-depth),(-width,depth),(width,depth),(width,-depth)]
    result=[line[0]]
    for a,b in zip(line,line[1:]):
        x,y=local(a),local(b)
        if crosses(x,y):
            def paths():
                for i,c in enumerate(corners):
                    if crosses(x,c):continue
                    for step in (-1,1):
                        route=[c]
                        for k in range(3):
                            if not crosses(route[-1],y):
                                yield route
                                break
                            route.append(corners[(i+step*(k+1))%4])
            def length(nodes):
                return sum(hypot(v-s,w-t) for (v,w),(s,t) in zip([x]+nodes,nodes+[y]))
            result.extend(position(p) for p in min(paths(),key=length))
        result.append(b)
    return result

@lru_cache(None)
def plan(key):
    r=PATHS[key]
    n=r.length
    styles,road,branches,pools,hills=PLANS[key] if key in PLANS else generated(r)
    # Keep original causeways inside the playable coastline. Close to the
    # frontier a single reach can be bounded on both sides by water.
    near_edge=any(min(a,c)-190-n<=r.x<=max(a,c)+190+n and
                  min(b,d)-190-n<=r.z<=max(b,d)+190+n
                  for poly in LAND for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]))
    def clip(pt):
        if not near_edge:return pt
        s,v=pt
        while abs(v)>1 and island(world(r,(s,v)))<0:v*=.7
        return (s,v)
    locks=[]
    bounds=set()
    for i in range(ceil(n/125)):
        centre=r.point((i+.5)/ceil(n/125))
        for town in cells(TOWNS,*centre,245):
            if town.name not in key and r.projection(*town.xy)[1]<207:
                bounds.add(Span(town.x,town.z,1.,0.,"town"))
        for span in cells(field_spans(),*centre,240):
            bounds.add(span)
            t,d=r.projection(span.x,span.z)
            if d<2 and not any(abs(t*n-a)<1 for a,b in locks):
                upper=abs(span.c*r.dx+span.s*r.dz)>.98
                locks.append((t*n,43 if upper else 35 if span.kind=="cliff" and key not in PLANS else 20))
    apron=min(max(62,52/max(abs(r.dx),abs(r.dz))),n*.35)
    main=[(0,0),(apron,0)]+[clip(p) for p in road if apron<p[0]<n-apron]+[(n-apron,0),(n,0)]
    for s,radius in locks:
        before=[p for p in main if p[0]<s-radius-7]
        after=[p for p in main if p[0]>s+radius+7]
        main=before+[(s-radius,0),(s+radius,0)]+after
    obstacles=[]
    if key not in PLANS:
        for span in sorted(bounds,key=lambda m:(m.x,m.z)):
            w,d=(54,54) if span.kind=='town' else (39,29 if span.kind=='cliff' else 12)
            t,gap=r.projection(span.x,span.z)
            if gap>153+w:continue
            obstacles.append((span,w,d))
            if gap>2 or span.kind=='town':
                main=skirt(r,main,span,w,d)
    def join(s):return s if isinstance(s,tuple) else interpolate(main,s)
    trails=[]
    for name,model,start,pts,end in branches:
        line=[join(start),*pts]
        if end is not None:line.append(join(end))
        line=[clip(p) for p in line]
        for span,w,d in obstacles:
            if min(abs(pt[0]-r.projection(span.x,span.z)[0]*n) for pt in line)>250:continue
            for j,at in ((0,start),(-1,end)):
                if at is None or isinstance(at,tuple):continue
                def clear(pt):
                    u,v=span.local(*world(r,pt))
                    return abs(u)>=w or abs(v)>=d
                if not clear(line[j]):
                    choices=(interpolate(main,at+delta*sign) for delta in range(2,126,2)
                             for sign in (-1,1) if 0<at+delta*sign<n)
                    line[j]=next(pt for pt in choices if clear(pt))
            line=skirt(r,line,span,w,d)
        trails.append(Trail(name,model,line,end is None))
    return Plan(key,styles,main,trails,pools,hills)

def grade(x,z):
    bonus=0
    for a,b,h in SUMMITS.get((x//32,z//32),()):
        t=((x-a)**2+(z-b)**2)/132**2
        if t<1:bonus=max(bonus,h*(1-t)**2)
    return max(.65,6.2+4.6*sin(.017*x+.012*z)+3.7*cos(.017*z-.010*x))+bonus

# Build a sparse spatial hash. The hot query only checks local segments,
# even on trunks thousands of units long.
TRACKS={}
FEATURES={}
SPOTS={}
WIDE_ROADS=liao.yizhou.KEYS+liao.youtun.KEYS+liao.haizhou.KEYS+liao.qianshan.KEYS+liao.beilu.KEYS+liao.xifeng.KEYS
SUMMITS={}
SCOURS={}
STREAMS={}
CLEARINGS={}
def index(table,entry,x,z,w,d):
    for i in range(int((x-w)//32),int((x+w)//32)+1):
        for j in range(int((z-d)//32),int((z+d)//32)+1):
            table.setdefault((i,j),[]).append(entry)
def segment(a,b,width,key,trail):
    x,z=a
    u,v=b[0]-x,b[1]-z
    if u*u+v*v<.001:return
    index(TRACKS,(x,z,u,v,1/(u*u+v*v),width,key,trail),
          x+u*.5,z+v*.5,abs(u)*.5+29,abs(v)*.5+29)

@lru_cache(1)
def prepare():
    for name,width,river in liao.channels(PATHS):
        for (x,z),(a,b) in zip(river,river[1:]):
            u,v=a-x,b-z
            # Bank distance feeds both the terrain and the survey renderer.
            index(STREAMS,(x,z,u,v,1/(u*u+v*v),width,name),
                  x+u*.5,z+v*.5,abs(u)*.5+width+96,abs(v)*.5+width+96)
    for key,r in PATHS.items():
        if key==jt.KEY:continue
        p=plan(key)
        for line,trail in [(p.main,None)]+[(b.points,b) for b in p.trails]:
            prev=world(r,line[0])
            for pt in line[1:]:
                cur=world(r,pt)
                segment(prev,cur,2.35 if trail else 4.1,key,trail)
                prev=cur
        for path in liao.approaches(key,r.length):
            for a,b in zip(path,path[1:]):
                segment(world(r,a),world(r,b),2.35,key,None)
        for branch in p.trails:
            x,z=world(r,branch.target)
            index(SPOTS,(x,z,key,branch),x,z,26,26)
            if key==liao.beilu.BRIDGE and branch.name=='凌水浮梁':
                # The winch sits on the far bank. Both halves of the deck
                # should show the crossing name before reaching the winch.
                a,b,v=liao.beilu.PONTOON
                for s in (a+10,b-10):
                    u,w=world(r,(s,v))
                    index(SPOTS,(u,w,key,branch),u,w,26,26)
            # Give each outer building the same title as its courtyard.
            if key in WIDE_ROADS:
                for u,v,_ in liao.COURTS.get(branch.name,()):
                    a,b=round(x)+u,round(z)+v
                    index(SPOTS,(a,b,key,branch),a,b,26,26)
            if branch.name in liao.COURTS:
                index(CLEARINGS,(x,z,branch.model in ('山砦','补墙墩','接防仓','叠石马面','破券台')),x,z,79,79)
            if branch.model in ('山寺','山亭','塔','烽台','瞭楼','木望楼','砖墩','白塔','猎棚','残墩','山砦','鹰架','望火台','松岗哨','残敌楼','猎屋') and p.style(branch.target[0]) in '岭梯峰塞松塬林':
                index(SUMMITS,(x,z,11 if branch.name else 8),x,z,132,132)
        for f in (*[f[:4] for f in p.pools],*p.hills):
            s,v,w,d,*h=f
            x,z=world(r,(s,v))
            margin=4 if h else 95
            index(FEATURES,(x,z,r.dx,r.dz,1/w,1/d,h[0] if h else 0),
                  x,z,abs(r.dx)*w+abs(r.dz)*d+margin,abs(r.dz)*w+abs(r.dx)*d+margin)
        for f in p.pools:
            if len(f)==5:
                s,v,a,b,depth=f
                x,z=world(r,(s,v))
                index(SCOURS,(x,z,r.dx,r.dz,a,b,depth),x,z,a+b,a+b)
    x,z=PLACES['镇江堡'].xy
    landing=[(x+u,z+v) for u,v in liao.yalu.RIVER_WALK]
    for a,b in zip(landing,landing[1:]):segment(a,b,3.1,liao.yalu.RIVER,None)
    x,z=PLACES['旅顺口'].xy
    pier=[(x+u,z+v) for u,v in liao.south.QUAY]
    for a,b in zip(pier,pier[1:]):segment(a,b,3.2,liao.south.JIN,None)
    # A clear verge connects every approach to the south gate.
    for x,z in (p.xy for p in PLACES.values()):
        corners=[(x-51,z-51),(x+51,z-51),(x+51,z+51),(x-51,z+51)]
        for a,b in zip(corners,corners[1:]+corners[:1]):segment(a,b,3,None,None)
        segment((x,z+43),(x,z+51),4,None,None)
    return True

@lru_cache(100000)
def track(x,z):
    best=30
    link=None
    for edge in TRACKS.get((x//32,z//32),()):
        a,b,u,v,inv,w,_,_=edge
        dx,dz=x-a,z-b
        t=(dx*u+dz*v)*inv
        if t>0:
            if t>1:t=1
            dx-=t*u
            dz-=t*v
        d=(dx*dx+dz*dz)**.5-w
        if d<best:best,link=d,edge
    return best,link

@lru_cache(100000)
def features(x,z):
    relief=0.
    water=5.
    for a,b,u,v,iw,id_,h in FEATURES.get((x//32,z//32),()):
        dx,dz=x-a,z-b
        t=((dx*u+dz*v)*iw)**2+((dz*u-dx*v)*id_)**2
        if h:
            if t<1:relief+=h*(1-t)**1.38
        else:
            # This lower bound on distance to the ellipse is continuous and
            # 1-Lipschitz, including where a long pool leaves a hash bucket.
            along,side=abs(dx*u+dz*v),abs(dz*u-dx*v)
            edge=max((t**.5-1)/max(iw,id_),along-1/iw,side-1/id_)
            water=min(water,1+edge/24)
    for a,b,u,v,inv,w,_ in STREAMS.get((x//32,z//32),()):
        dx,dz=x-a,z-b
        t=min(1,max(0,(dx*u+dz*v)*inv))
        water=min(water,1+(hypot(dx-t*u,dz-t*v)-w)/24)
    return relief,water

def scour(x,z):
    # Local erosion under tidal inlets. Vanishes at the bank.
    h=0.
    for a,b,u,v,w,d,depth in SCOURS.get((x//32,z//32),()):
        dx,dz=x-a,z-b
        h+=depth*max(0,1-((dx*u+dz*v)/w)**2-((dz*u-dx*v)/d)**2)
    return h

def discovery(x,z,key):
    # Outer buildings can be beyond the trail lookup radius. Adjacent
    # yards can overlap, so use the nearest centre or building.
    best=22**2
    found=(None,None)
    for a,b,k,branch in SPOTS.get((x//32,z//32),()):
        if key is None:
            if k not in WIDE_ROADS or branch.name not in liao.COURTS:continue
        elif key!=k:continue
        d=(x-a)**2+(z-b)**2
        if d>=best:continue
        if k not in WIDE_ROADS:return k,branch
        best,found=d,(k,branch)
    return found

def destination(x,z,key):
    return discovery(x,z,key)[1]

def profile(x,z,key):
    if key and key!=jt.KEY:
        r=PATHS[key]
        return plan(key).style((x-r.x)*r.dx+(z-r.z)*r.dz)
    return None

@lru_cache(4096)
def anchor(i,j):
    x,z=i*64,j*64
    r=min(nearby(x,z),key=lambda r:r.projection(x,z)[1],default=None)
    return (profile(x,z,(r.a,r.b)) if r else None) or style(x,z)

def terrain(x,z):
    return anchor((x+32)//64,(z+32)//64)

def relief(x,z):
    i,j=x//64,z//64
    a,b,c,d=anchor(i,j),anchor(i+1,j),anchor(i,j+1),anchor(i+1,j+1)
    extra,pool=features(x,z)
    if a==b==c==d:return shoulder(x,z,a,extra),pool
    u,v=jt.smooth(x/64-i),jt.smooth(z/64-j)
    f={k:shoulder(x,z,k,extra) for k in {a,b,c,d}}
    return ((f[a]*(1-u)+f[b]*u)*(1-v)+(f[c]*(1-u)+f[d]*u)*v),pool

def shoulder(x,z,kind,relief):
    # Broad, eroded contours. Mountain fingers, sunken loess washes, dune
    # crests and rice terraces use different cross sections.
    a=sin(x*.056+z*.022+1.4*cos(.046*z))
    b=cos(z*.059-x*.037+1.1*sin(.042*x))
    noise=.46*sin(x*.21+z*.071)*cos(.13*z)
    if kind in '堤圩':h=3.2+3*a+2.3*b
    elif kind=='沙':h=5+5*sin(x*.055+1.4*cos(.051*z))+1.4*b
    elif kind=='塬':h=13-20*max(0,1-abs(a+.42*b)*1.7)**1.5
    elif kind=='峰':h=1+26*max(0,1-.76*(a*a+b*b))**2
    elif kind=='海':h=2+4*a+2*b
    else:h=STYLES[kind][2]*(.34+.26*a+.31*b)
    if kind in '梯茶圩':h+=.83*sin(h*1.95)
    return min(33,h+relief)+noise
