"""Fortification profiles. All game dimensions are compressed, see 城防与水系.md."""
from dataclasses import dataclass
from functools import lru_cache
from .city_design import plan, approaches
from .world import PLACES
from .waterways import cuts, berth

@dataclass(frozen=True)
class Defence:
    works:str
    x:float
    north:float
    south:float
    high:float
    depth:float
    face:int
    tower:int
    basis:str='分区推定'

# Site-specific evidence is separated from the art direction and playable
# dimensions. None of these numbers are measurements in historical units.
SITES={
    '崖州':Defence('砖石小城',28,-41,-5,3.52,1.69,0x996f59,1,'明代三门及城周，长宽参照古城范围'),
    '苏州府':Defence('水陆并门',51,-51,49,6.52,3.8,0x666864,1,'古城范围与盘门水陆并列'),
    '西安府':Defence('厚壁府城',52,-48,46,8.06,5.7,0x626365,2,'明城遗存尺度'),
    '平遥':Defence('六门商城',46,-48,46,6.29,3.4,0x79736b,1,'古城六门与遗存尺度'),
    '京师':Defence('京城宫垣',46,-46,46,6,6,0x9c5443,2,'御道局部'),
    '南京':Defence('留都宫垣',46,-46,46,6.86,6,0x756963,2,'四重城垣中的宫城局部'),
    '宁远':Defence('方形卫城',46,-46,46,6.64,6,0x686564,1,'明卫城近方形'),
    '大同府':Defence('重镇',48,-48,48,7.96,10,0x6b6a65,2,'明城墙遗存与修复资料'),
    '广宁':Defence('卫城',46,-48,48,6.88,7,0x736c66,1,'明代砖石卫城，南北较长'),
    '嘉峪关':Defence('黄土关城',46,-46,46,6.27,6,0xab7948,1,'关城夯土与土坯'),
}
PALETTE={
    '西陲':0xab8153,'北山':0x87745e,'北地':0x827b72,'岭南':0x956b56,
    '琼南':0x976652,'闽地':0x86594a,'江南':0x6c706b,'江湖':0x797671,
    '南丘':0x7f7668,'滇岭':0x856956,'山地':0x7c7366,'蜀中':0x807266,'辽东':0x696666,
}

@lru_cache(None)
def profile(n):
    if n in SITES:return SITES[n]
    p=PLACES[n]
    q=plan(p)
    face=PALETTE[q.land]
    traffic=approaches()[n]
    count=len(traffic)
    if p.kind in ('jin','fort'):
        from .city_wall import gate_style
        wood=p.kind=='jin' and (gate_style(n) in ('通远木门','岫岩寨栅') or n in ('萨尔浒','赫图阿拉','牛庄'))
        if wood:typ,h='木栅寨',4.47
        elif n in ('山海关','锦州','宣府','大同府','辽阳','沈阳'):typ,h='重镇',6.9
        elif q.role=='烽台' or n.endswith(('所','堡','山','河','岛')):typ,h='边堡',5.26
        elif q.role=='瓮城':typ,h='关隘',6.35
        else:typ,h='卫城',5.74
        ex=47 if typ in ('重镇','关隘') else 46
        ez=47 if typ=='重镇' else 45 if typ in ('边堡','木栅寨') else 46
        return Defence(typ,ex,-ez,ez,round(h+.09*min(6,count),2),2*ez-86,face,2 if typ=='重镇' else 1)
    # Ungated farmsteads, mountain hamlets and trading strands remain open.
    if n in ('澳门','月港','厦门') or (not n.endswith(('府','州')) and n not in ('无锡','上海','景德镇','曲阜')):
        return Defence('开放街区',0,0,0,0,0,face,0)
    if q.role in ('竹楼','坡寨','驿寨') and not n.endswith('府'):
        return Defence('山寨街区',0,0,0,0,0,face,0)
    major=n in ('杭州府','开封府','广州府','福州府','南昌府','太原府','武昌府','成都府','大理府','云南府','济南府','长沙府')
    rank=3 if major else 2 if n.endswith('府') else 1 if q.busy else 0
    compact=q.land in ('山地','滇岭','南丘','北山')
    dx=sum(abs(t) for t,_ in traffic)/max(count,1)
    x=45+rank+round(3*dx)
    north=44.5+rank+round(3*(1-dx))
    south=45+rank+min(3,count*.6)
    if compact:north-=2.5
    works='沿江城垣' if berth(p) else '山城' if compact else '夯土城垣' if q.land=='西陲' else '府城' if rank>=2 else '州县城垣'
    return Defence(works,x,-north,south,round(3.6+.84*rank+.13*min(count,6),2),
                   round(1.87+.49*rank+.05*count,2),face,2 if major else 1 if rank else 0)

def openings(p,east,sign):
    """Pairs of jambs. A quay has no crossbar over its shipping lane."""
    if p.name=='崖州':
        if east:return [(-22,-14,'门')] if sign>0 else [(-24,-16,'门')]
        return [(-4.5,4.5,'门')] if sign>0 else []
    if p.name=='通州' and east and sign<0:
        # The graded Jing–Tong approach ends at local (-47,-7).
        return [(-13,1,'门')]
    if east and p.name=='平遥':return [(-22,-13,'门'),(14,23,'门')]
    dock=berth(p)
    if east and dock and sign==dock.side:
        return sorted([(dock.z-dock.width/2-.44,dock.z+dock.width/2+.44,'埠'),
                       (-25,-14,'门') if dock.z>0 else (14,25,'门')])
    if not east:
        for u,v,dx,dz in cuts(p)[1]:
            if dz==sign:
                half=5.4 if u else 4.4
                a=1 if u else 7
                return [(u-half,u+half,'水'),(a,a+11,'门')]
    return [(-5.5,5.5,'门')]

def surround(m,p):
    from .models import STONE,WOOD,TILE
    if p.kind in ('fort','jin','capital'):return
    d=profile(p.name)
    if not d.high:return
    h,th=d.high,d.depth
    small=p.name=='崖州'
    cap=0xa1856b if small else 0x999080
    for east in (False,True):
        for sign in (-1,1):
            axis=d.x*sign if east else d.south if sign>0 else d.north
            lo,hi=(d.north+th/2,d.south-th/2) if east else (-d.x-th/2,d.x+th/2)
            def point(u,v=0):return (axis+sign*v,u) if east else (u,axis+sign*v)
            def box(u,y,w,height,depth,tone,offset=0,mat=1):
                x,z=point(u,offset)
                m.box(x,y,z,depth if east else w,height,w if east else depth,tone,mat)
            def curtain(a,b):
                length=b-a
                u=(a+b)*.5
                box(u,-.32,length,h+.32,th,d.face)
                box(u,-.1,length-.043,.7,th+.26,STONE)
                box(u,h,length-.07,.28,th+.24,cap)
                x,z=point(u)
                m.block(x,z,th if east else length,length if east else th)
                n=max(1,round(length/(3.62 if small else 2.46 if d.tower else 3.15)))
                for k in range(n):
                    v=a+(k+.5)*length/n
                    box(v,h+.28,min(length/n*.59,1.65),.57 if small else .92,.66,d.face,th/2-.28)
            start=lo
            for a,b,kind in openings(p,east,sign):
                curtain(start,a)
                start=b
                u=(a+b)*.5
                if kind=='埠':
                    for v in (a-.79,b+.79):
                        box(v,0,1.55,h+.76,th+.62,STONE)
                        box(v,h+.76,1.76,.25,th+.84,cap)
                    continue
                # Lower springing at the abutments, high crown in the fairway.
                rise=min(h-2.71,.74 if small else 1.58)
                def arch(t,dy,offset):
                    x,z=point(a+t*(b-a),offset)
                    return x,h-.38-rise*(2*t-1)**2+dy,z
                # Jointed arch ring on both faces. The intrados follows
                # the same curve, with no stepped boxes hanging in midair.
                for i in range(20):
                    l,r=i/20,(i+1)/20
                    m.quad(arch(l,0,-th/2),arch(l,0,th/2),arch(r,0,th/2),
                           arch(r,0,-th/2),0x585048,1)
                    for j in (-1,1):
                        face=j*th/2
                        def crown(t):
                            x,z=point(a+t*(b-a),face)
                            return x,h+.02,z
                        m.quad(arch(l,0,face),arch(r,0,face),crown(r),crown(l),d.face,1)
                        v=face+j*.067
                        m.quad(arch(l+.001,0,v),arch(r-.001,0,v),
                               arch(r-.001,.342,v),arch(l+.001,.342,v),
                               cap if i%3 else STONE,1)
                for v in (a-.28,b+.28):
                    box(v,0,.55,h-.24-rise,th+.17,cap)
                    box(v,h-.55-rise,.75,.26,th+.31,STONE)
                box(u,h+.02,b-a,.33,th+.15,cap)
                if kind=='水':
                    for v in (a-.19,b+.19):box(v,.05,.36,h+.93,.43,WOOD,th/2+.16,3)
                    box(u,h+.87,b-a+1.15,.35,.43,WOOD,th/2+.16,3)
                    for i in range(4):
                        box(u,h-.19+i*.265,b-a-.12,.255,.17,0x69492d,th/2+.14,3)
                    for k in (-1,1):
                        box(u+k*(b-a)*.31,h-.25,.17,1.07,.13,0x373932,th/2+.26,3)
                    continue
                if east or sign<0 or not d.tower:
                    box(u,h+.35,b-a,.53,.52,d.face,th/2-.24)
                    continue
                # Modest open gate shed at Yazhou. Major seats get an
                # enclosed upper gallery and a second roof.
                top=h+.35
                w=b-a
                for k in range(d.tower):
                    r=2.21 if small else 3.07
                    depth=th+1.15
                    for j in (-1,1):
                        for v in (-.45,-.15,.15,.45):
                            m.round(u+w*v,top,axis+j*(depth*.5-.36),.18,r,WOOD,.148,7)
                        box(u,top+r-.21,w+.62,.31,.34,WOOD,j*(depth*.5-.36),3)
                        if k:
                            for i in range(-2,3):
                                box(u+i*w*.155,top+.89,.72,1.09,.14,0x41372d,j*(depth*.5-.42),3)
                        elif not small:
                            for v in (-.32,.32):
                                box(u+w*v,top+.15,w*.22,.91,.29,WOOD,j*(depth*.5-.4),3)
                    if k:box(u,top,w*.84,r-.24,depth-.9,0x743f33)
                    m.roof(u,top+r+.1,axis,w+2.03,depth+1.81,1.41 if small else 2.07,TILE,cap)
                    top+=r+1.21
                    w*=.8
            curtain(start,hi)


@lru_cache(None)
def approaches_to_gates(p):
    d=profile(p.name)
    if not d.high:return ()
    if p.kind in ('capital','fort','jin'):
        from .city_wall import FOUR_WAYS
        gates=[(False,d.south,0,5)]
        if p.kind=='capital':gates.append((True,d.x,0,4))
        if p.name in FOUR_WAYS:gates.extend(((True,d.x,0,4),(True,-d.x,0,4),(False,d.north,0,4)))
        return tuple(gates)
    return tuple((east,d.x*sign if east else d.north if sign<0 else d.south,(a+b)/2,(b-a)/2-.68)
        for east in (True,False) for sign in (-1,1)
        for a,b,kind in openings(p,east,sign) if kind=='门')

def apron(p,x,z):
    for east,axis,mid,width in approaches_to_gates(p):
        u,v=(x,z) if east else (z,x)
        t=(u-axis)*(1 if axis>0 else -1)
        if -18<=t<=9 and abs(v-mid)<=width-.09*abs(t):return True
    return False
