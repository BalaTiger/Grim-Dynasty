"""Static siege scars in town-local coordinates. The original yards own collision."""
from functools import lru_cache
from math import cos, sin, pi
from random import Random

from . import liao
from . import textiles
from .models import Mesh, BRICK, STONE, TILE, WOOD

# Locations are chosen in the existing precincts. A duplicate granary on
# the north side of Youtun survives. The temple and the ferry stay open.
YARDS={
    '右屯':{(-21,4):'覆瓦廒房',(20,-13):'焚廒'},
    '义州':{(20,7):'布匹铺',(-21,7):'边市秤棚'},
    '金州卫':{(-21,-34):'烧仓',(-21,8):'空炮台'},
    '镇江堡':{(-21,-34):'火毁栅屋',(-21,8):'江防楼'},
}
CHAR=0x302621
ASH=0x51453a
SHARDS=(0x635d54,0x44413c,0x897866,0x85452e,0x3a3530,0xa99b83,0x485053)

@lru_cache(None)
def strikes(name):
    if not liao.ALL_TOWNS.get(name,('',))[0].startswith(liao.MARCH):
        return ()
    rng=Random('breach/'+name)
    # Yard fires spill through the fences towards the street. The other
    # strikes form a broken line through the crossroads and south approach.
    hits=[(x*.81,z,12.) for x,z in YARDS.get(name,())]
    for z in (-17,-4,6,16,31):
        hits.append((rng.uniform(-4,4),z+rng.uniform(-2,2),rng.uniform(4.6,7.7)))
    for x in (-9,9):
        hits.append((x,rng.uniform(-3,3),rng.uniform(4.8,7.8)))
    return tuple(hits)

def intensity(name,x,z):
    """Three bits of local severity. Zero leaves only everyday street wear."""
    hits=strikes(name)
    if not hits:return 0
    distance=min(((x-u)**2+(z-v)**2)/(r*r) for u,v,r in hits)
    return round(max(2.,min(7.,7.8-6.*distance)))

def fragment(m,rng,x,y,z,s):
    # Tapered, tilted, split masonry with the lower rim buried in the bed.
    angle=rng.random()*pi
    u,v=cos(angle)*s,sin(angle)*s
    h=rng.uniform(.27,.59)*s
    c=rng.choice(SHARDS)
    base=[(x+u*a-v*b,y-.02,z+u*b+v*a) for a,b in
          ((-1,-.42),(.73,-.57),(1,.31),(-.58,.55))]
    top=[(x+(a-x)*.88,y+h*rng.uniform(.62,1.21),z+(b-z)*.88) for a,_,b in base]
    m.quad(*top,c,1)
    for j in range(4):
        m.quad(base[j-1],base[j],top[j],top[j-1],c,1)

def loose_slate(m,rng,x,z,s):
    """Broken slate lifted above the height field, with a chipped bevel."""
    count=rng.randrange(4,8)
    angle=rng.uniform(0,2*pi)
    width=rng.uniform(.41,.84)
    height=rng.uniform(.18,.47)*s
    color=rng.choice((0x6e6860,0x524941,0x495050,0x827465,0x6b6056))
    rim=[]
    for j in range(count):
        a=2*pi*(j+rng.uniform(-.24,.24))/count
        u=cos(a)*s*rng.uniform(.79,1.04)
        v=sin(a)*s*width
        dx=u*cos(angle)-v*sin(angle)
        dz=u*sin(angle)+v*cos(angle)
        h=height*(.89+.37*u/s+rng.uniform(-.15,.15))
        bevel=rng.uniform(.64,.88)
        rim.append(((x+dx,-.03,z+dz),(x+dx,h*.66,z+dz),
                    (x+dx*bevel,h,z+dz*bevel)))
    for j,(a,b,c) in enumerate(rim):
        d,e,f=rim[j-1]
        m.quad(d,a,b,e,0x393631,1)
        m.quad(e,b,c,f,color if j%3 else 0x958773,1)
    m.faces.append((tuple(q[2] for q in rim),color,1))

def scatter(m,name):
    """Small loose debris follows the same strikes as the material mask."""
    rng=Random('spall/'+name)
    for u,v,r in strikes(name):
        for _ in range(8):
            a=rng.random()*2*pi
            d=r*rng.uniform(.16,.71)
            cx,cz=u+cos(a)*d,v+sin(a)*d
            for _ in range(rng.randint(3,9)):
                x,z=cx+rng.gauss(0,.47),cz+rng.gauss(0,.36)
                loose_slate(m,rng,x,z,rng.uniform(.046,.189))
            if rng.random()<.44:
                dx,dz=cos(a)*.81,sin(a)*.81
                m.beam((cx-dx,.061,cz-dz),(cx+dx,.034,cz+dz),.079,CHAR,.024,4,3)

def streamer(m,rng,x,y,z):
    # Ragged remnant of the battery's colours, still attached to the crossbar.
    m.beam((x,y,z),(x-.62,y+5.79,z),.114,CHAR,.071,6,3)
    m.box(x-.62,y+5.41,z,2.68,.12,.15,WOOD)
    textiles.hanging(m,x-1.78,y+5.42,z+.07,2.31,2.98,0x903423,textiles.REMNANT)
    # Preserve the previous sequence for the surrounding debris.
    for _ in range(14):rng.random()

def battery(m,rng):
    from .liao_art import cart
    # Broken embrasure with a low fan of fallen masonry around a burnt cart.
    for i,h in enumerate((5.13,4.8,3.8,3.5,2.17,1.78,.43,.39,.66,1.37,2.5,3.2,3.87)):
        u=(i-6)*.92
        m.box(u,0,-3.01,.92,h,2.56,BRICK,1)
        if h>3.5:m.box(u,h,-3.2,.69,.77,1.61,STONE,1)
        for j in range(3):
            fragment(m,rng,u+rng.uniform(-.24,.24),h,rng.uniform(-3.84,-2.28),.31)
    for i in range(6):
        m.box(-5.39,0,-1.48+.82*i,1.29,4.81-.58*i,.82,BRICK,1)
    cart(m,-1.71,1.61,True)
    streamer(m,rng,-4.64,4.69,-2.28)
    for j in range(6):
        m.beam((5.36-j*.81,2.37-j*.39,-2.),(3.75-j*.36,.08,3.01-j*.54),
               .23,CHAR,.084,5,3)
    for _ in range(152):
        fragment(m,rng,rng.uniform(-.81,5.66),0,rng.uniform(-1.99,3.95),rng.uniform(.19,.68))

def stockade(m,rng):
    from .liao_art import cart
    for i in range(31):
        u=(i-15)*.37
        h=.42+rng.uniform(.56,.95)*abs(u-1.04)
        m.beam((u,0,-3.37),(u+.07,h,-3.37),.193,CHAR,.167,5,3)
        if i%3==0:
            m.beam((u,h*.88,-3.37),(u*.63,.175,1.47),.163,ASH,.095,4,3)
    for i in range(13):
        x=-5.51
        m.box(x,0,-3+i*.44,.4,rng.uniform(1.77,3.79),.47,CHAR,3)
    cart(m,.7,2.34,True)
    for _ in range(91):
        fragment(m,rng,rng.uniform(-4.82,5.19),0,rng.uniform(-2.76,2.15),rng.uniform(.15,.58))

def roof(m,rng,y,split,shade):
    """Rafters either carry courses of curved tile or end in broken tails."""
    ridge=y+2.28
    m.box((split-5.9)/2,ridge-.17,0,split+6.54,.32,.32,STONE,1)
    for side in (-1,1):
        def slope(x,t):
            up=2.28*(.44*t+.56*t*t)+.42*(abs(x)/6.3)**5*(1-t)
            return (x,y+up,side*4.17*(1-t))
        for i in range(31):
            x=-6.2+i*.4
            if x>split+1.7:break
            intact=x<split-.74
            # A diagonal tear across a roof plane follows the rafter ends.
            remain=1. if intact else max(0.,min(1.,(split+.38-x)*.59+rng.uniform(-.2,.26)))
            if remain>0:
                for j in range(5):
                    a,b=1.-j*.2,max(1.-remain,1.-(j+1)*.2)
                    if a<=b:break
                    m.quad(slope(x,a),slope(x+.4,a),slope(x+.4,b),slope(x,b),
                           shade if intact else ASH,2)
                    m.beam(slope(x,a),slope(x,b),.047,0x485154,n=4,material=2)
            if remain==1.:
                m.beam(slope(x,0),slope(x+.4,0),.105,WOOD,n=4)
            if i%2==0 and x<split+.61:
                t=0 if intact else max(0,1.-remain-rng.uniform(.18,.74))
                tip=list(slope(x,t))
                tip[1]-=.15 if intact else rng.uniform(.28,1.06)
                m.beam((x,ridge-.14,0),tip,.116,WOOD if intact else CHAR,.083,5,3)
        m.beam((-5.69,y-.18,side*3.12),(split+.28,y-.18,side*3.12),.22,CHAR,n=5,material=3)
        m.beam((split,y-.18,side*3.12),(split+3.61,y-3.1,side*2.41),.18,CHAR,.12,5,3)
        m.beam((-5.98,ridge,0),slope(-6.2,0),.126,STONE,n=5,material=2)
    m.box(-5.96,ridge,.0,.32,.5,.37,STONE,1)

def wreck(name,kind,x,z):
    """Return a replacement only for the specified building in a taken yard."""
    if not strikes(name) or YARDS.get(name,{}).get((x,z))!=kind:return None
    rng=Random(f'{name}/{kind}/{x}/{z}')
    m=Mesh()
    if kind=='空炮台':
        battery(m,rng)
        return m
    if kind=='火毁栅屋':
        stockade(m,rng)
        return m
    tower=kind=='江防楼'
    market=kind in ('布匹铺','边市秤棚')
    split={'覆瓦廒房':-.23,'布匹铺':.86,'江防楼':-.8,'焚廒':-3.29}.get(kind,-2.1)
    floor=.32 if market else .64
    if tower:
        # Stepped river battery with its upper storey breached on one side.
        floor=5.28
        for j in range(6):
            m.box(0,j*.88,0,12.7-j*.47,.82 if j==5 else .88,9.42-j*.51,BRICK if j%2 else 0x625b50,1)
        for i in range(-5,6):
            m.box(i*.93,floor,-3.43,.81,1.14 if i<0 else rng.uniform(.23,.77),.6,BRICK,1)
            if i<=-1 or i>3:
                m.box(i*.99,floor,3.78,.72,rng.uniform(.82,1.39),.67,BRICK,1)
        streamer(m,rng,-4.33,floor,4.05)
    m.box(0,floor-.65,0,11.91,.65,8.37,0x66584b,1)
    eave=floor+(3.46 if market else 4.25)
    # Ragged stepped break through the rear wall, surviving gable and sill.
    for i in range(16):
        u=-5.25+.7*i
        h=eave-floor-.13 if u<split else min(eave-floor,.4+abs(u-2.26)*rng.uniform(.47,.94))
        m.box(u,floor,-3.16,.70,h,.57,BRICK if u<split else ASH,1)
        if u>=split:
            m.box(u-.12,floor+h,-3.19,.43,.19,.44,rng.choice(SHARDS),1)
    for side in (-1,1):
        for j in range(9):
            h=eave-floor+.94-.29*abs(j-4) if side<0 else .45+rng.random()*1.47
            m.box(5.39*side,floor,(j-4)*.69,.43,h,.69,BRICK if side<0 else ASH,1)
    for u in (-5.21,split,2.58,5.18):
        for v in (-2.93,2.93):
            top=eave if u<=split else floor+rng.uniform(.65,2.65)
            m.round(u,floor,v,.33,.37,STONE,.32)
            m.beam((u,floor+.29,v),(u,top,v),.246,0x713b27 if u<split else CHAR,.19,7,3)
            if u<=split:
                m.box(u,top-.48,v,.71,.39,.69,WOOD)
        if u<=split:
            m.beam((u,eave-.31,-3.29),(u,eave-.31,3.29),.211,WOOD,n=5,material=3)
            m.box(u,eave-.29,0,.32,2.51,.36,CHAR,3)
    if kind=='边市秤棚':
        # Collapsed reed canopy caught on the surviving weighing post.
        for j in range(15):
            u=-5.81+j*.54
            def sag(a,b):
                return a,eave+.61-.58*abs(b)/4.12-.84*max(0,a-split),b
            v=rng.uniform(2.46,4.05)
            m.quad(sag(u,-3.75),sag(u+.54,-3.75),sag(u+.54,v),sag(u,v),0x977248,7)
            m.beam(sag(u,-3.75),sag(u,v),.075,WOOD,n=4,material=3)
        m.beam((4.6,0,3.4),(3.98,4.47,3.11),.15,CHAR,n=6,material=3)
        m.beam((1.81,2.91,3.15),(5.89,4.61,3.15),.098,WOOD,n=5,material=3)
        m.beam((1.81,2.91,3.15),(1.81,1.38,3.15),.035,ASH)
        m.round(1.81,1.12,3.15,.46,.29,0x5b5044,.69)
    else:
        roof(m,rng,eave,split,0x235454 if kind=='布匹铺' else TILE)
    if market:
        # A few surviving bolts of cloth or sacks identify the shattered shop.
        for i,c in enumerate((0x903e34,0xb39751,0x244d58,0x887964)):
            u=-4.43+i*1.19
            m.box(u,floor,2.52,1.17,1.04,2.61,WOOD,3)
            if kind=='布匹铺':
                m.box(u,floor+1.04,2.76,1.05,.13,2.45,c,7)
                m.box(u,floor+.43,3.93,1.05,.69,.1,c,7)
            else:m.round(u,floor+1.04,2.51,.59,.83,0x906849,.43,8)
    elif not tower:
        for i in range(3):
            m.round(-4.13+i*1.58,floor,.66,.83,1.38,0x74543b,.61,8)
        for j in range(10):
            u=-4.85+.36*j
            if u>=split:break
            m.box(u,floor,2.89,.35,1.85,.19,0x713722,3)
            m.box(u,floor+1.83,2.9,.12,1.63,.15,WOOD,3)
            m.box(u,floor+3.37,2.89,.35,.75,.19,CHAR,3)
    # A folded piece of roof, loose courses and beams lie across the breach.
    for i in range(9):
        u=(.58 if not tower else -.26)+i*.44
        v=rng.uniform(1.77,3.26)
        a=(u,floor+.14,v)
        b=(u-.93,floor+(1.58 if not tower else .68),-1.71)
        m.beam(a,b,.14,CHAR,n=5,material=3)
        if i%4!=1:
            m.quad(a,b,(b[0]+.44,b[1],b[2]),(u+.44,a[1],v),0x404244,2)
    if not tower:
        m.beam((split,eave+1.69,0),(4.21,floor+.38,2.76),.23,CHAR,.142,5,3)
    m.beam((5.41,floor+1.43,-1.76),(1.06,floor+.23,3.68),.225,ASH,.11,5,3)
    for _ in range(132):
        fragment(m,rng,rng.uniform(split,5.32),floor,rng.uniform(-3.46,3.78),rng.uniform(.14,.59))
    # Face the breach towards the street, within the unchanged fenced yard.
    if x>0:m.faces=[([(-u,h,v) for u,h,v in reversed(face)],c,t) for face,c,t in m.faces]
    return m
