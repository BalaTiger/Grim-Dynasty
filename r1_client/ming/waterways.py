"""Quays, channel cells and river reaches in the same coordinate system as Recast.
Town cuts have even X and odd Z edges. Only the upper bridge deck can be picked.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import hypot, sin, pi, cos, atan2, ceil
from .world import PLACES, RIVERS, LAND, island, project
from .city_design import plan

PORTS=('漕埠','江埠','河市','峡埠','海舶','海防','渔埠','漕仓')
NORTH=frozenset('宁波府 上海 福州府 厦门 胶州 温州府 雷州府 钦州 重庆府 归州 忠州 合州 德州 济宁州 武昌府 南昌府 衡州府 汉阳府 梧州府 柳州府 长沙府 岳州府 九江府 南宁府 襄阳府 肇庆府 临江府 思南府 横州 田州'.split())
TIDE=-.45
DEPTH=1.71
WET_BRIDGES=('石拱','木梁','廊桥','御桥')

@dataclass(frozen=True)
class Berth:
    side:int
    z:int
    width:int
    stop:int
    rig:str

    @property
    def start(self):return self.side*self.stop
    @property
    def rect(self):
        a,b=sorted((self.start,56*self.side))
        return a,self.z-self.width//2,b,self.z+self.width//2

@lru_cache(None)
def berth(p):
    q=plan(p)
    if p.name=='桂林府':return Berth(1,9,8,10,'舟')
    if p.name=='潼关':return Berth(1,-3,12,14,'舟')
    if p.name=='觉华岛':return Berth(-1,-7,12,8,'舟')
    if p.name=='天津卫':return Berth(-1,7,12,8,'舟')
    if p.name=='皮岛':return Berth(-1,7,16,8,'舟')
    if q.role=='椰市':return Berth(-q.side,-9,12,8,'网')
    if q.role not in PORTS:return None
    sea=q.role in ('海舶','海防','渔埠')
    rig={'海防':'军','海舶':'帆','渔埠':'网','漕仓':'帆'}.get(q.role,'舟')
    return Berth(q.side,-9 if p.name in NORTH else 9,16 if sea else 12,8,rig)

@lru_cache(None)
def cuts(p):
    """Rectangles of open water and channel mouths (origin, outward normal)."""
    rects=[]
    mouths=[]
    dock=berth(p)
    if dock:
        rects.append(dock.rect)
        mouths.append((56*dock.side,dock.z,dock.side,0))
    if p.name=='京师':
        # A right-angle bend into the western palace water gate.
        rects.extend(((-4,-15,4,3),(-56,-15,-4,-11)))
        mouths.append((-56,-13,-1,0))
    elif plan(p).bridge in WET_BRIDGES:
        # Leave a turning pocket on the town side of the arch.
        rects.append((-4,-55,4,5))
        mouths.append((0,-55,0,-1))
        if p.name=='苏州府':
            rects.extend(((-18,-1,-4,5),(-18,5,-8,55),(-8,5,-6,9)))
            mouths.append((-13,55,0,1))
        elif dock:
            # The longitudinal street on the other bank must stay open at
            # the default spawn (0,8). Offset the last part of the turn.
            rects.append((-8 if dock.side<0 else 4,-1,-4 if dock.side<0 else 8,7))
            rects.append((-10 if dock.side<0 else 8,-1,-8 if dock.side<0 else 10,3))
    return tuple(rects),tuple(mouths)

@lru_cache(None)
def basin_cells(p):
    return frozenset((p.x+i,p.z+j) for a,b,c,d in cuts(p)[0]
                     for i in range(a,c,2) for j in range(b,d,2))

def dry_underpass(p):
    return plan(p).bridge=='军用跨街楼'

def quay_walls(m,p):
    """Face only the exposed, dry-bank edges. No rim across the mouth."""
    from .models import STONE,BRICK,ROCK,WOOD
    cells=basin_cells(p)
    for i,j in sorted(cells):
        for dx,dz in ((-1,0),(1,0),(0,-1),(0,1)):
            if (i+dx*2,j+dz*2) in cells:continue
            u,v=i-p.x+1+dx,j-p.z+1+dz
            if abs(u)>=56 or abs(v)>=55:continue
            # The foundation starts below water. No strip of terrain
            # protrudes between it and the actual water mesh.
            w,d=(.35,2) if dx else (2,.35)
            m.box(u+.108*dx,TIDE-DEPTH,v+.108*dz,w,.12-TIDE+DEPTH,d,BRICK,1)
            w,d=(.51,1.969) if dx else (1.969,.51)
            tone=STONE if (i*3+j)%8 else 0x706e64
            m.box(u+.11*dx,.12,v+.11*dz,w,.116,d,tone,ROCK)
            if (u+v)%8==1 and abs(v+6)>6 and max(abs(u),abs(v))<43:
                m.round(u,.09,v,.16,.82,WOOD,.136,8)
                m.round(u,.75,v,.182,.084,0x9e7947,.185,8)

def samples(line,step=2):
    yield line[0]
    for (a,b),(u,v) in zip(line,line[1:]):
        count=ceil(hypot(u-a,v-b)/step)
        for i in range(1,count+1):
            yield a+(u-a)*i/count,b+(v-b)*i/count

@lru_cache(None)
def ship(p):
    """Rig a sail only where there is room to reach the open roadstead."""
    from . import wilderness as wild
    d=berth(p)
    if d.rig not in ('帆','军'):return d.rig
    wild.prepare()
    rivers,lanes=network()
    route=lanes[p.name,56*d.side,d.z]
    if p.name in ESTUARIES:
        route=route+[rivers[p.name+'入海口'][-1]]
    if any(wild.track(x,z)[0]<3.8 for x,z in samples(route)):return '舟'
    return d.rig

def moor(m,p,*,boats=True):
    from . import liaonan_art as art
    from .models import WOOD
    from .pilotage import fleet
    q=plan(p)
    dock=berth(p)
    if boats:
        for boat in fleet(p):boat.draw(m)
    if p.name=='苏州府':
        # Keep the head of the bend open, including the submerged steps.
        for i in range(3):
            m.box(3.98-i*.42,-1.24,.41,.41,1.38-i*.18,3.44-.11*i,0x84827a,1)
        for v in (-1.67,2.5):
            m.round(3.68,-1,v,.15,1.76,WOOD,.14,8)
            art.coil(m,3.68,.36,v,.36)
    # The outermost plank is 1.12 units from the bank. The piles sit
    # behind it. Every vessel now has a landing at its widest section.
    for i,boat in enumerate(fleet(p)):
        s=boat.bank
        def at(t,r):
            if not dock:return (-13+boat.bank*(5-r),boat.z+t)
            return boat.x+t,dock.z+s*(dock.width*.5-r)
        for j in range(-4,5):
            x,z=at(j*.58,.47)
            m.box(x,-.17,z,.56 if dock else 1.3,.29,1.3 if dock else .56,0x805538,3)
        for t in (-2.24,2.24):
            x,z=at(t,.83)
            m.round(x,-1.81,z,.15,2.55,WOOD,.135,8)
        if i==0 and q.role in ('海舶','漕仓','漕埠'):
            x,z=at(-1,-.75)
            art.derrick(m,x,z)
            m.block(x,z,3.46,1.38)

# Extra map-scale tributaries. Named places anchor the course, not the bed
# through their main squares. Coordinates of confluences are schematic.
FEEDERS={
    '沅水':('镇远府','思州府','常德府',(112.6,29.32),'岳州府'),
    '乌江':('思南府',(108.48,29.57),'涪州'),
    '锦江':('铜仁府',(109.98,27.56),(110.45,28.14),'常德府'),
    '岷江':('雅州',(103.61,29.63),'嘉定州','叙州府'),
    '嘉陵江':('合州','重庆府'),
    '北江':('韶州府',(113.04,23.7),(112.9,23.16),'广州府'),
    '东江':('惠州府',(113.81,23.04),(113.63,22.7)),
    '漓江':('桂林府','平乐府','梧州府'),
    '柳江':('柳州府','象州',(109.68,23.77),'浔州府'),
    '邕江':('南宁府','横州','浔州府'),
    '长兴水道':('安吉州','湖州府','苏州府'),
    '浙东运河':('杭州府','绍兴府','宁波府'),
    '瓯江':('处州府','温州府'),
    '都柳江支流':('黎平府',(108.95,25.77),'柳州府'),
    '湘水上游':('全州','永州府'),
    '宁远河':((109.32,18.52),'崖州'),
    '太湖水网':('苏州府','无锡'),
}
# Do not attach a coastal prefecture to a more distant inland basin just
# because the atlas has simplified the estuary into a straight coastline.
ESTUARIES=set('崖州 万州 琼州府 儋州 上海 泉州府 台州府 宁波府 漳州府 福宁州 月港 厦门 澳门 雷州府 温州府 皮岛 觉华岛 胶州 莱州府 宁海州 登州府 兴化府 廉州府 钦州 潮州府'.split())

def closest(point,lines):
    x,z=point
    nearest=float('inf'),point
    for line in lines:
        for (a,b),(c,d) in zip(line,line[1:]):
            u,v=c-a,d-b
            t=max(0,min(1,((x-a)*u+(z-b)*v)/max(1,u*u+v*v)))
            end=a+t*u,b+t*v
            nearest=min(nearest,(hypot(end[0]-x,end[1]-z),end))
    return nearest

def diversion(line,centres,radius=85):
    """Route past city aprons. Connect both approaches around the same bank."""
    for x,z in centres:
        if not any(min(a,c)-radius<x<max(a,c)+radius and min(b,d)-radius<z<max(b,d)+radius
                   for (a,b),(c,d) in zip(line,line[1:])):continue
        if closest((x,z),[line])[0]<radius:
            result=[]
            for a,b in zip(line,line[1:]):
                if closest((x,z),[(a,b)])[0]>=radius:
                    if not result:result.append(a)
                    result.append(b)
                    continue
                dx,dz=b[0]-a[0],b[1]-a[1]
                length=hypot(dx,dz)
                if length<.01:continue
                dx/=length
                dz/=length
                along=dx*(x-a[0])+dz*(z-a[1])
                off=(x-a[0])*dz-(z-a[1])*dx
                edge=max(0,radius*radius-off*off)**.5
                def at(t):return a[0]+dx*t,a[1]+dz*t
                enter,leave=at(along-edge),at(along+edge)
                if along-edge>0:
                    if not result:result.append(a)
                    result.append(enter)
                if along+edge<length:
                    if result:
                        start=atan2(result[-1][1]-z,result[-1][0]-x)
                        delta=(atan2(leave[1]-z,leave[0]-x)-start+pi)%(2*pi)-pi
                        parts=ceil(abs(delta)*4)
                        for i in range(1,parts):
                            u=start+delta*i/parts
                            result.append((x+radius*cos(u),z+radius*sin(u)))
                    result.extend((leave,b))
            if len(result)>1:line=result
    return line

def shore(point):
    _,(u,v)=closest(point,[poly+[poly[0]] for poly in LAND])
    dx,dz=u-point[0],v-point[1]
    scale=12/max(.01,hypot(dx,dz))
    return u+dx*scale,v+dz*scale

@lru_cache(1)
def skeleton():
    lines={k:list(v) for k,v in RIVERS.items()}
    for name,course in FEEDERS.items():
        lines[name]=[PLACES[key].xy if isinstance(key,str) else project(*key) for key in course]
    for n in sorted(ESTUARIES-{'觉华岛'}):
        p=PLACES[n]
        lines[n+'入海口']=[p.xy,shore(p.xy)]
    # Connections are built once, before spatial indexing. The country
    # renderer and the harbour openings use exactly the same world positions.
    centres=[p.xy for p in PLACES.values() if p.name not in ('武昌府','汉阳府') and
             (cuts(p)[1] or closest(p.xy,lines.values())[0]<85)]
    # Han and Yangtze share a single confluence between the two cities.
    # Do not push the channel out of one precinct into the other.
    for name in ('长江','汉水'):
        course=[]
        for x,z in lines[name]:
            if hypot(x-6624,z-140)>=140:course.append((x,z))
            elif name=='长江':course.extend(((6580,246),(6624,219),(6624,140),(6624,48),(6720,28)))
            else:course.extend(((6460,40),(6520,23),(6624,48),(6624,140)))
        lines[name]=course
    rivers={k:diversion(line,centres) for k,line in lines.items()}
    # Starting or ending at a city centre truncates the two rivers on
    # opposite banks after diversion. Join them around the same perimeter.
    for key,target in {
        '锦江':'沅水','邕江':'珠江','长兴水道':'运河','太湖水网':'运河',
        '运河':'钱塘江','湘江':'长江','赣江':'长江','沅水':'长江','乌江':'长江',
        '岷江':'长江','嘉陵江':'长江','北江':'珠江','漓江':'珠江','柳江':'珠江',
        '浙东运河':'宁波府入海口','瓯江':'温州府入海口','都柳江支流':'柳江',
        '湘水上游':'湘江','宁远河':'崖州入海口',
    }.items():
        line=rivers[key]
        _,end=closest(line[-1],[rivers[target]])
        # Only bend the new reach. Never move an existing confluence.
        link=diversion([line[-1],end],centres,81)
        line.extend(link[1:])
    for key in ('黄河','珠江','闽江','辽河'):
        rivers[key].append(shore(rivers[key][-1]))
    # Preserve the authored cross-street galleries and mountain cuttings.
    from .crossings import field_spans
    fields=[(s.x,s.z) for group in field_spans().values() for s in group]
    for key,line in rivers.items():
        rivers[key]=diversion(line,fields,63)
    mouths={}
    for p in PLACES.values():
        for u,v,dx,dz in cuts(p)[1]:
            a,b=p.x+u,p.z+v
            start=(a,b)
            nose=(a+dx*34,b+dz*34)
            if p.name=='觉华岛':
                mouths[(p.name,u,v)]=[start,nose,(p.x-94,p.z+61),(p.x-84,p.z+126)]
                continue
            if p.name=='京师':
                x,z=p.xy
                mouths[(p.name,u,v)]=[start,nose,(x-106,z+66),(x-32,z+135),(x+86,z+183),
                    (x+292,z+193),(x+442,z+155),(x+584,z+158),rivers["运河"][0]]
                continue
            candidates=[rivers[p.name+'入海口']] if p.name in ESTUARIES else list(rivers.values())
            _,end=closest(nose,candidates)
            route=[start,nose]
            # Go around the town instead of cutting back through buildings.
            x,z=p.xy
            if closest((x,z),[(nose,end)])[0]<81:
                start_angle=atan2(nose[1]-z,nose[0]-x)
                delta=(atan2(end[1]-z,end[0]-x)-start_angle+pi)%(2*pi)-pi
                n=ceil(abs(delta)*4)
                for k in range(1,n+1):
                    t=start_angle+delta*k/n
                    route.append((x+90*cos(t),z+90*sin(t)))
            route.append(end)
            mouths[(p.name,u,v)]=diversion(route,fields,60)
    return rivers,mouths


@lru_cache(None)
def approach(p,u,v):
    from .pilotage import round_reach
    return round_reach(skeleton()[1][p.name,u,v])

@lru_cache(1)
def network():
    from .pilotage import nodes
    rivers,lines=skeleton()
    routes={}
    for key,points in lines.items():
        name,u,v=key
        p=PLACES[name]
        if name=='苏州府' or u and berth(p):
            routes[key]=list(nodes(approach(p,u,v)))
        else:routes[key]=points
    return rivers,routes

@lru_cache(1)
def sections():
    # Only index occupied buckets, even on a very long diagonal river.
    tables={}
    rivers,mouths=network()
    from .landings import channels
    for name,line in (*rivers.items(),*mouths.items(),*channels().items()):
        if isinstance(name,tuple):
            p=PLACES[name[0]]
            dock=berth(p)
            width=dock.width/2 if dock and name[1] else 5. if name[1]==-13 else 4.
        else:width=8.5 if name in RIVERS else 6.
        for (x,z),(u,v) in zip(line,line[1:]):
            u-=x
            v-=z
            d=hypot(u,v)
            if d<.01:continue
            steps=ceil(d/70)
            edge=x,z,u,v,1/(d*d),width
            buckets=set()
            for i in range(steps+1):
                a=int((x+u*i/steps)//128)
                b=int((z+v*i/steps)//128)
                for j in (a-1,a,a+1):
                    for k in (b-1,b,b+1):buckets.add((j,k))
            for bucket in buckets:tables.setdefault(bucket,[]).append(edge)
    return tables

@lru_cache(131072)
def margin(x,z):
    best=64.
    for a,b,u,v,inv,w in sections().get((x//128,z//128),()):
        dx,dz=x-a,z-b
        t=min(1,max(0,(dx*u+dz*v)*inv))
        best=min(best,hypot(dx-u*t,dz-v*t)-w)
    return best

def urban_gate(p):
    """Wall orientation, transverse centre and opening half-width."""
    dock=berth(p)
    if dock:return dock.side,dock.z,dock.width/2
    if p.name=='京师':return -1,-13,2
    return None


@lru_cache(131072)
def frontier(x,z):
    from . import wilderness as wild
    best=64.
    for a,b,u,v,inv,w,name in wild.STREAMS.get((x//32,z//32),()):
        dx,dz=x-a,z-b
        t=min(1,max(0,(dx*u+dz*v)*inv))
        # Only cut the central run. Preserve reeds, shoals and low sandbars.
        best=min(best,hypot(dx-u*t,dz-v*t)-min(9,w*.62))
    return best

def pontoon(x,z):
    from . import liao
    # Match the authored apron as well as the boards. The road slopes
    # down naturally toward the floating deck.
    for cx,cz,region,key in ((25455,-28950,liao.youtun,liao.youtun.DELTA),
                            (17409,-25714,liao.xifeng,liao.xifeng.RIVER),
                            (22956,-29309,liao.beilu,liao.beilu.BRIDGE)):
        if max(abs(x-cx),abs(z-cz))>105:continue
        from .regions import PATHS
        r=PATHS[key]
        a,b,v=region.PONTOON
        t=(x-r.x)*r.dx+(z-r.z)*r.dz
        offset=(z-r.z)*r.dx-(x-r.x)*r.dz-v
        if a-16<t<b+16 and abs(offset)<19:return True
    return False


def ford(x,z):
    if not (27600<x<28100 and -27800<z<-27000):return False
    from . import wilderness as wild, qianshan
    return wild.track(x,z)[0]<2 and qianshan.ford_wetness(x,z)>0
