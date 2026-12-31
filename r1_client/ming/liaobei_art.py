"""Occupied garrisons and autumn farmland of the northern Liaodong road."""
from math import sin,cos,pi
from random import Random
from functools import lru_cache
from .models import Mesh,BRICK,STONE,TILE,WOOD,DARK,WHITE,GOLD,JADE
from .liao_art import (brace,standard,horse,cart,roof,OAK,BLUE,PINE,ROPE,
                       CHAR,REED,FELT,CREAM)
from .jianzhou_art import BARK,shed,thatch,fence,stack,kiln
from .liaobei import SPANS,CLIFF,SOUTH,NORTH

SLATE=0x5b635e
IRON=0x353b3c
RUST=0x9f502e
EARTH=0x98704a
OCHRE=0xc48c25
FORTS={'残敌楼','补墙墩','栅墙','拒马隙','接防仓','陷炮','松岗哨'}
FARMS={'碾场','屯粮院','高粱田','牛犁','马草垛'}
KINDS=FORTS|FARMS|set('渡棚 弓马院 驿马栏 旗帐院 绞盘架 断舟 盐车 锻坊 关市棚'.split())
TOWN_GATES={'铁岭':'卫城门','开原':'旧关城'}
GATES=set(SPANS.values())|set(TOWN_GATES.values())

def damaged(m,x,z,heights,depth=2.41):
    # A jagged brick outline interrupted by blocks of tamped earth.
    for i,h in enumerate(heights):
        u=x+(i-(len(heights)-1)/2)*1.38
        adjacent=(heights[i-1] if i else -.3,heights[i+1] if i+1<len(heights) else -.3)
        m.box(u,-.3,z,1.38,h+.3,depth,BRICK if i%3 else SLATE,1,joined_x=adjacent)
        # Bed the cap into the brick without raising its top.
        m.box(u,h-.03,z,1.41,.21,depth+.11,STONE,1)
        if h>=3.7:m.box(u,h+.16,z,.88,.79,depth*.8,BRICK,1)
        if h<2.7:
            for t in (-1,1):
                m.box(u+.33*t,0,z+depth*.5+.48,1,.36+(i%2)*.44,.84,0x827665,1)

def stakes(m,x,z,n,h=3.38,y=0):
    for i in range(n):
        u=x+.48*(i-.5*(n-1))
        t=h-.08*(i%3)
        m.round(u,y,z,.253,t,PINE,.225,5)
        m.round(u,y+t,z,.225,.72,ROPE,0,5)
    for k in (.32,.83):m.box(x,y+h*k,z,.49*n,.18,.71,OAK,3)

def rack(m,x,z):
    for side in (-1,1):
        brace(m,(x-1.74*side,0,z-.68),(x-1.74*side,1.79,z+.68),.19,OAK)
        brace(m,(x-1.74*side,0,z+.68),(x-1.74*side,1.79,z-.68),.19,OAK)
    m.box(x,1.21,z,4.72,.24,.22,PINE)
    for i in range(6):
        u=x+i*.53-1.3
        brace(m,(u,.08,z-.68),(u,2.75,z+.74),.11,OAK)
        m.round(u,2.65,z+.72,.14,.61,IRON,0,5)

def banner(m,x,z,y=0,blue=True):
    standard(m,x,z,y,BLUE if blue else OCHRE)
    for s in (-1,1):
        brace(m,(x+s*.88,y,z),(x,y+2.3,z),.13,PINE)

def hoist(m,x,z):
    for d in (-1,1):
        m.round(x+d*1.11,0,z,.24,3.04,PINE,.2,6)
        brace(m,(x+d*2.12,0,z),(x+d*1.11,2.55,z),.19,OAK)
    m.box(x,1.76,z,3.7,.63,.62,OAK,3)
    for i in range(8):
        a=i*pi/4
        brace(m,(x+1.93,1.76,z),(x+1.93,1.76+1.55*cos(a),z+1.55*sin(a)),.11,ROPE)
        m.box(x-.81+i*.22,1.34,z,.1,.84,.79,ROPE)
    brace(m,(x,1.57,z),(x,.06,z+3.5),.11,ROPE)

def tent(m,x,z):
    m.round(x,0,z,3.22,2.54,FELT,3.01,12,.93)
    m.round(x,2.54,z,3.28,1.77,CREAM,.38,12,.93)
    m.round(x,2.38,z,3.25,.22,BLUE,3.32,12,.93)
    m.round(x,4.27,z,.39,.54,OCHRE,.12)
    m.box(x,0,z+2.8,1.44,2.23,.26,PINE)
    for i in (-1,1):
        brace(m,(x+2.76*i,2.43,z+1),(x+3.67*i,.06,z+1.84),.09,ROPE)

def harvest(m,x,y,z,height,seed):
    # Crossed leaves and a drooping sorghum panicle. Also used on contour
    # lines in the open fields, where a single stem doesn't block travel.
    c=(0x869334,0x727d24,0xa79433)[seed%3]
    m.quad((x-.075,y,z),(x+.071,y,z),(x+.17,y+height,z),(x+.087,y+height,z),c)
    for s in (-1,1):
        u,v=x+.12+s*.52,z+s*.26
        m.quad((x,y+.31*height,z),(x+s*.34,y+.84*height,z-.12),
               (u,y+.58*height,v),(x+s*.33,y+.65*height,z+.12),c)
    m.round(x+.14,y+height-.12,z,.14,height*.27,
            (0xb35628,0x963822,0xe19f38)[seed%3],.052,4)

def ox(m,x,z):
    for i in (-1,1):
        for k in (-1,1):
            m.round(x+.88*i,0,z+.42*k,.16,1.43,PINE,.21,5)
    m.round(x,1.08,z,1.05,1.16,0x794025,1.43,8,.49)
    m.round(x,2.23,z,1.42,.44,0x955330,1.02,8,.49)
    m.box(x+1.47,1.43,z,.96,.95,.84,0x6b3621)
    m.box(x+1.97,1.32,z,.57,.41,.88,0xceb691)
    for k in (-1,1):
        brace(m,(x+1.57,2.2,z),(x+1.54,2.45,z+k*.74),.17,CREAM)
        brace(m,(x+1.54,2.45,z+k*.74),(x+1.79,2.82,z+k*.91),.12,CREAM)
        brace(m,(x+1.06,2.31,z+k*.81),(x-4.51,.21,z+k*.22),.11,ROPE)
    m.box(x+.99,2.36,z,.21,.25,2,OAK)
    brace(m,(x-4.5,.11,z),(x-5.76,1.93,z),.23,OAK)
    m.box(x-4.7,.04,z,1.1,.22,.7,IRON)

@lru_cache(None)
def site(kind):
    m=Mesh()
    if kind in ('补墙墩','残敌楼','松岗哨'):
        damaged(m,0,-2.74,[3.96,3.96,3.3,2.77,1.36,.82,.64,2.84,3.76])
        m.box(-2.5,0,-.14,5.92,4.78,4.76,SLATE,1)
        m.box(-2.5,4.76,-.14,6.22,.44,5.05,STONE,1)
        for i in range(3):m.box(-4.62+i*2.08,5.18,2.04,1.27,.94,.56,BRICK,1)
        for x in (-4.25,-2.4,-.72):m.box(x,2.58,2.28,.26,.96,.11,CHAR)
        if kind=='残敌楼':
            damaged(m,-3,-1.59,[3.13,6.32,7.27,5.78],1.48)
            brace(m,(-5.63,.04,4),(-.84,5.8,1.94),.35,CHAR)
            for i in range(6):m.round(1.44+i*.76,.06,2+.9*cos(i),.95,.85,SLATE,.61,5)
        else:
            stakes(m,2.75,-1.14,14,3.7)
            banner(m,-2.67,-.52,5.14,kind=='补墙墩')
            for i in (1.4,4.77):brace(m,(i,0,1.4),(i,3.36,-.81),.26,OAK)
            if kind=='松岗哨':rack(m,3,2.72)
            else:m.box(3.2,.12,2.91,3.14,1.52,1.9,OAK,3)
    elif kind in ('栅墙','拒马隙'):
        damaged(m,0,-2.65,[4.2,4.2,3.7,1.82,.91,.76,1.43,3.7,4])
        if kind=='栅墙':
            stakes(m,1,-.87,21)
            for u in (-3,1,4):brace(m,(u,.04,2.39),(u,2.76,-.6),.32,OAK)
        else:
            for u in (-4,1):
                m.box(u,1.11,2,4.6,.3,.32,PINE)
                for i in (-1.6,0,1.6):
                    for t in (-1,1):brace(m,(u+i,0,2+t),(u+i,2.44,2-t),.22,OAK)
    elif kind=='陷炮':
        damaged(m,0,-3,[2.61,3.31,2.73,1.4,.69,.37,1.26,1.98])
        m.cannon(-2.67,1.23)
        cart(m,1.52,1.97,True)
        for i in range(5):m.round(i-3,.07,3.95,.41,.53,IRON,.24,6)
    elif kind in ('屯粮院','接防仓'):
        m.box(-1.56,0,-1.35,8.36,3.45,4.42,0xac8862,1)
        for u in (-4.79,-1.57,1.62):m.box(u,.15,.91,1.81,2.74,.24,OAK,3)
        m.roof(-1.56,3.69,-1.35,10.12,6.32,1.94,TILE,STONE)
        if kind=='接防仓':
            stakes(m,4.6,-2.67,8)
            banner(m,4.52,-.28)
            rack(m,3,3.11)
        else:stack(m,4.38,1.79,1.11)
        for i in range(4):
            m.round(-4.48+i*1.38,0,2.65,.74,1.12,0xcaa369,.61)
            m.round(-4.48+i*1.38,1.1,2.65,.6,.29,ROPE,.28)
    elif kind=='高粱田':
        for i in range(10):
            u=-5.84+i*1.26
            m.box(u,0,0,.93,.16,9.42,EARTH,5)
            for j in range(9):harvest(m,u,.16,j-4,1.34+.36*sin(i+j),j+2*i)
    elif kind in ('碾场','牛犁','马草垛'):
        for i in range(3):stack(m,-4.47+i*3.85,-2.4,1.04+.16*(i%2))
        if kind=='碾场':
            m.round(-1,0,1.95,2.48,.57,STONE,2.48,12)
            m.round(-1,.54,1.95,1.76,.74,BRICK,1.72,12)
            m.box(1.63,1.28,1.95,6.84,.19,.3,OAK)
            fence(m,-4,4.24,4)
        elif kind=='牛犁':ox(m,1.5,2.42)
        else:
            cart(m,-1.5,1.97)
            fence(m,0,4.67,12)
    elif kind in ('弓马院','驿马栏'):
        fence(m,0,-3.67,12)
        horse(m,-3,.02,0x6c381e)
        if kind=='弓马院':
            rack(m,-2,3.43)
            for i in (1,4):
                m.round(i,0,-1,.14,2.73,OAK,.13,6)
                for j,c in enumerate((REED,CREAM,RUST)):
                    m.box(i,1.12+j*.28,-1+.12*j,2.09-j*.56,2.09-j*.56,.21,c)
        else:
            horse(m,2.35,1.84,0xd1b286,-1)
            fence(m,-1,4,10)
            m.box(2,0,-2.52,5,.87,1.22,OAK,3)
    elif kind=='旗帐院':
        tent(m,-1.64,-.51)
        stakes(m,0,-4.13,26,2.41)
        banner(m,4.52,.85,0,False)
        rack(m,-1,3.56)
    elif kind in ('绞盘架','渡棚','断舟'):
        if kind=='绞盘架':
            hoist(m,-1,-.2)
            for i in range(5):m.box(3.1+i*.65,0,0,.63,.51,7.84,OAK,3)
        else:
            for s in (-1,1):
                m.box(-1,.38,2.84+s,7.22,.64,.26,OAK,3)
                brace(m,(-4.52,.64,2.84+s),(-6.2,1.36,2.84),.29,WOOD)
            for i in range(6):m.box(-4.21+i*1.24,.19,2.84,1.1,.25,2.14,BARK if i%2 else OAK)
            if kind=='渡棚':
                shed(m,-1,-1.59,8.77,4.83)
                hoist(m,3.78,-.93)
            else:brace(m,(-5.36,.1,-3.51),(2.15,1.13,3.94),.34,CHAR)
    elif kind=='盐车':
        cart(m,-1.61,.72)
        for i in range(4):m.round(-4+i*2.25,0,-2.22,.97,1.51,CREAM,.63)
    elif kind=='锻坊':
        shed(m,-2,-1.37,8.46,5.9,SLATE)
        kiln(m,-2,-1.82)
        rack(m,3.95,.76)
        m.box(-1,0,3,1.89,1.12,1.19,BARK)
        m.box(-1,1.09,3,2.34,.48,1.13,IRON)
    elif kind=='关市棚':
        m.stall(-3,-1,BLUE)
        m.stall(3,-1,0x946027)
        for i in range(6):m.box(-4.6+1.79*i,0,2.73,1.48,1+i%2*.45,1.37,OAK,3)
    else:raise KeyError(kind)
    return m

def inset(m,kind,x,z):
    obj=site(kind)
    m.faces.extend(([(a+x,h,b+z) for a,h,b in pts],c,t) for pts,c,t in obj.faces)
    m.enclosure(x,z,13.6,10.15)

def gate(m,style,h):
    """The old brick causeway carries the patrol walk. Lintels are above
    the upper picking plane. Courtyard blocks sit outside both ramp toes."""
    if style==CLIFF:
        for s in (-1,1):
            for t in (-1,1):
                brace(m,(s*12,.1,t*2.56),(s*5.1,h-.67,t*2.56),.3,OAK)
                m.round(s*11,h,t*3.13,.21,3.73,PINE,.19,7)
                m.box(s*11,h+2.36,t*3.12,.15,.46,1.05,ROPE)
            m.box(s*11,h+3.48,0,.41,.39,7.13,PINE)
            standard(m,s*8,-3.21,h,BLUE,True)
        return
    # Qinghe retains only a stump on the west end. A timber trestle,
    # paired knee braces and a guard screen span the breach. Keep the
    # whole six-unit central deck uncluttered for the patrol route.
    if style==SPANS[NORTH]:
        for t in (-1,1):
            for i,height in enumerate((h,h-.4,h-1.2,h-2.1,2.35,1.2)):
                m.box(7.1+i*1.37,0,3.57*t,1.37,height,1.52,BRICK,1)
                m.box(7.1+i*1.37,height,3.57*t,1.47,.18,1.6,STONE,1)
            for u in (-12.55,-7.45):
                m.round(u,-.21,3.46*t,.33,h+4.85,PINE,.27,7)
                brace(m,(u,1.08,3.5*t),(u+4.71,h-.33,3.5*t),.33,OAK)
            stakes(m,-10,t*3.54,13,2.35,h)
            m.box(-10,h+4.15,3.52*t,6.35,.33,.4,BARK)
            brace(m,(-12.55,h+2.48,3.52*t),(-10,h+4.14,3.52*t),.26,OAK)
            brace(m,(10,.6,3.16*t),(6,h-.48,3.16*t),.25,BARK)
        thatch(m,-10,0,h+4.43,7.86,8.45,2.23,0x98663b)
        standard(m,-6.63,-3.56,h,BLUE)
        standard(m,7.34,3.38,h,OCHRE,True)
    intact=-1 if style in ('卫城门',SPANS[SOUTH]) else 1
    for s in (() if style==SPANS[NORTH] else (-1,1)):
        x=10*s
        # The gatehouse on one flank survived. The opposite side retains
        # soot, unfinished masonry and exposed poles set against the parapet.
        for t in (-1,1):
            z=3.45*t
            m.box(x,-.25,z,6.95,h+.24,1.37,SLATE,1)
            m.box(x,h-.06,z,7.16,.27,1.51,STONE,1)
            for i in (-2,0,2):
                if i*s>0 or s==intact:m.box(x+i,h+.19,z,1.26,1.19,1.15,BRICK,1)
            if s==intact:
                for u in (-2.48,2.48):
                    m.round(x+u,h+.21,z,.24,3.41,0x773629,.22,7)
                    m.box(x+u,h+3.26,z,.93,.35,.92,OAK)
                m.box(x,h+3.49,z,6,.21,.43,BARK)
                m.box(x,h+2.31,z+t*.36,2.6,.92,.24,IRON)
                m.box(x,h+2.3,z+t*.51,2.54,.094,.08,GOLD)
            else:
                stakes(m,x,z+.53*t,12,2.13,h)
                for u in (-2.46,2.46):
                    m.round(x+u,0,z+t*.84,.19,h+2.93,OAK,.17,6)
                brace(m,(x-2.6,.2,z+t*.83),(x+2.61,h+1.6,z+t*.83),.22,ROPE)
                m.box(x,h-.62,z+t*.87,6.01,.25,.36,OAK)
        if s==intact:
            m.box(x,h+3.54,0,5.93,.45,7.93,BARK,3)
            m.roof(x,h+4.18,0,8.91,9.26,2.44,TILE,0x9f957a)
        standard(m,x-s*3.23,-3.86,h,BLUE if s<0 else OCHRE)
    # A narrow gate plaque on both sides of the lower passage.
    for t in (-1,1):
        m.box(0,h-.4,t*3.11,5,.72,.25,PINE)
        for u in (-1.78,1.78):m.box(u,h-.39,t*3.27,.26,.68,.08,OCHRE)
    if style not in SPANS.values():return
    if style==SPANS[SOUTH]:
        # Yilu has a rear granary yard cut through by the through road.
        # A former stable on the other side has become a banner camp.
        for s in (-1,1):
            m.wall(27*s,19,23,False)
            m.wall(17*s,30,20)
            stakes(m,17*s,29,40,1.57,3.86)
        inset(m,'接防仓',-16,17)
        inset(m,'旗帐院',16,17)
        rack(m,-14,8)
        m.block(-14,8,5,1.94)
        # Forward breastworks frame the earth ditch on either side.
        for s in (-1,1):
            damaged(m,s*15.7,-11.3,[2.5,2.5,1.44,.96,1.38,1.87,2.33])
            m.block(s*15.7,-11.3,10,4.29)
            stakes(m,s*22,-11,6,2.37)
            m.block(s*22,-11,3.3,.93)
        cart(m,15,-17)
        m.block(16,-17,7.32,3.32)
        m.cannon(-14.45,-16.21)
    else:
        # The second fort has lost its west wing. The remaining ditch is
        # crossed via the outer path. Both diagonal shortcuts stay open.
        damaged(m,-18,17,[4,4,3.1,.9,.52,.66,1.2,3.83,3.88])
        m.block(-18,17,13.1,4.12)
        m.wall(24,18,19,False)
        stakes(m,16,27,35)
        m.block(16,27,17.33,.97)
        inset(m,'弓马院',15.7,15.45)
        inset(m,'陷炮',-16.5,-16.8)
        banner(m,-17,15)

def pagoda(m,x,z):
    # White octagonal masonry over a grey socle, thirteen closely spaced
    # eaves. The tower is deliberately smaller than the historical original.
    for y,r,h,c,t in [(0,5.53,.95,SLATE,5.31),(.95,5.37,.45,STONE,4.71),
                      (1.4,4.63,1.56,BRICK,4.63),(2.96,4.9,.5,STONE,4.13),
                      (3.46,4.12,4.94,WHITE,3.91)]:
        m.round(x,y,z,r,h,c,t,8)
    for i in range(8):
        a=i*pi/4
        u,v=cos(a),sin(a)
        m.round(x+u*4,3.47,z+v*4,.21,4.83,STONE,.21,6)
        b=a+pi/8
        m.round(x+3.62*cos(b),4.31,z+3.62*sin(b),.68,2.32,0x80705f,.49,7)
    for i in range(13):
        y,r=8.4+i*.87,5.31-i*.222
        m.round(x,y,z,r,.43,TILE,r-.88,8)
        m.round(x,y+.43,z,r-.9,.46,WHITE,r-.91,8)
    m.round(x,19.7,z,1.61,1.93,SLATE,.41)
    m.round(x,21.44,z,.27,1.93,IRON,.09,6)
    for i in range(4):m.round(x,21.48+i*.32,z,.57-i*.074,.19,ROPE,.4-i*.069)
    m.block(x,z,11.37,11.37)

def precinct(place):
    m=Mesh()
    tieling=place.name=='铁岭'
    if place.bridge:m.bridge(0,-6,False,False)
    for s in (-1,1):
        m.wall(s*34,-1,38,False)
        if (s==1)==tieling:
            m.wall(s*21,-20,26)
            m.hall(s*24,-20,9,6,'fort',3.93)
        else:
            damaged(m,s*24,-20,[4,4,3.7,3.1,1,.6,.73,2,3.57,3.92,4])
            m.block(s*24,-20,15.6,4.61)
            stakes(m,s*15,-17,29,3.46)
            m.block(s*15,-17,14.62,1.01)
        standard(m,s*9,-18,0,BLUE if s<0 else OCHRE)
        m.block(s*9,-18,.75,.75)
        inset(m,'接防仓' if tieling else '关市棚',s*18,-33)
        inset(m,'高粱田' if tieling else '盐车',s*36,-33)
        inset(m,'驿马栏' if s<0 else '锻坊',s*31,36)
        m.tree(s*40,0,38,1.16,'pine',Random(92))
    if tieling:
        inset(m,'旗帐院',-17,8)
        inset(m,'弓马院',20,8)
        inset(m,'屯粮院',0,-33)
    else:
        pagoda(m,-21,7.18)
        inset(m,'旗帐院',19,8)
        inset(m,'关市棚',-19,-7.5)
        inset(m,'接防仓',19,-7.5)
        m.hall(0,-32,12,7,'town',0,2)
    return m
