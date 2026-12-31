"""Vistas, exploratory courtyards, shore and two working trestles."""
from random import Random
from functools import lru_cache
from math import sin,cos,pi
from . import jingtong as j
from .landmarks import monument
from .models import Mesh, STONE, WOOD, WHITE, DARK, TILE, GOLD, WATER, VERMILION

@lru_cache(None)
def grain():
    m=Mesh()
    for i in range(14):
        t,u=i-7,i-6
        def side(v,s,k):
            return (10+s*k*(1.95-1.74*(v/7)**4),-3.84+k*(1.52+.38*(v/7)**4),v)
        for s in (-1,1):
            m.quad(side(t,s,0),side(u,s,0),side(u,s,1),side(t,s,1),WOOD,3)
        m.quad(side(t,-1,1),side(u,-1,1),side(u,1,1),side(t,1,1),0xad8854,3)
    for i in range(10):
        def canopy(k,z):return 10+1.86*cos(k*pi/10),-2.40+1.13*sin(k*pi/10),z
        m.quad(canopy(i,-4),canopy(i,1),canopy(i+1,1),canopy(i+1,-4),0x927348)
    # Mast unstepped for the trestles. Lash the spar along the cargo.
    m.beam((9.04,-2.21,-5.44),(9.04,-2.13,4.98),.11,WOOD,n=7)
    m.beam((10.71,-2.22,-5.44),(10.71,-2.15,4.98),.085,WOOD,n=7)
    return m

@lru_cache(None)
def place(name):
    m=Mesh()
    if name in ('粮栈','古槐寺'):
        temple=name=='古槐寺'
        m.hall(0,0,14,8,'town',0,1)
        if temple:
            m.roof(0,5.75,0,11,7,2.12,0x45736d,GOLD)
            m.box(0,2.5,4.24,4.6,.91,.2,VERMILION)
            for i in (-1,0,1):m.box(i,2.62,4.38,.35,.58,.2,GOLD)
            for s in (-1,1):
                m.wall(10*s,4,6)
                m.lamp(s*5,2.62,4.95)
                m.box(s*5.3,0,6,1,.95,1,STONE,1)
                m.round(s*5.3,.95,6,.74,.48,0x4c4c3d,1.12)
                m.block(s*5.3,6,1.4,1.4)
            m.tree(-11,0,-1,2.5,'maple',Random(45))
        else:
            for i in range(8):
                u,v=-7+i*1.8,-5.1
                m.round(u,0,v,.91,1.4,0xaa7943,.83,7)
                m.round(u,1.35,v,.83,.49,0xd6ae73,.12,7)
            m.block(0,-5,16,2)
    elif name=='旧埠':
        for x in (-3,1,5):
            for z in (-2.8,2.8):
                m.round(x,-6,z,.23,7,WOOD,.23)
                m.round(x,.65,z,.27,.18,GOLD,.27)
        # A moored grain boat, with a curved hull, canopy and tied-down cargo.
        m.faces.extend(grain().faces)
        # Steps below the old pier down to the unloading ledge.
        for i in range(6):
            m.box(5.2+i*.42,-.36*(i+1),2.36,.44,.27,1.72,WOOD,3)
        m.box(3.6,0,2.2,1.35,1.66,1.25,0x926641,3)
        m.block(3.6,2.2,1.35,1.25)
    elif name=='废车':
        m.box(0,.7,0,4.7,.46,2.6,WOOD,3)
        for s in (-1,1):
            m.box(0,1,s*1.32,4.58,.86,.19,0xa37b44)
            m.box(-3.4,.51,s,3,.21,.18,WOOD)
            for i in range(12):
                def p(k,r):return r*cos(k*pi/6),1.05+r*sin(k*pi/6),s*1.6
                m.quad(p(i,1),p(i+1,1),p(i+1,.71),p(i,.71),DARK)
                # Fit spokes into the inner rim without duplicating its plane.
                m.faces.append(((p(i,0),p(i,.71),p(i+.32,.71)),WOOD,0))
        m.block(0,0,5,3.5)
    elif name=='残塔':
        m.pagoda(0,0,4)
        m.wall(0,5,7)
    else:
        asset={'界碑':'碑','里碑':'碑'}.get(name,name)
        return monument(asset,{'驿亭':1,'牌坊':3,'里碑':3}.get(name,0))
    return m

def timber_bridge(p,x,z):
    m=Mesh()
    for i in range(-16,16):
        m.box(i+.5,-.3,0,.984,.3,8,0x95603d if i%3 else 0xa8784d,3)
    for s in (-1,1):
        m.box(0,-.72,s*3.32,32,.52,.54,WOOD)
        m.box(0,.95,s*3.78,32,.19,.19,0xb68451)
        m.box(0,.52,s*3.78,32,.12,.16,WOOD)
        for i in range(-16,17,4):
            if i==0:continue  # single clear central bay, beams span the two flanking bents
            m.round(i,-5,s*3.78,.25,6.45,WOOD,.22)
            m.round(i,1.3,s*3.78,.3,.22,GOLD,.28)
            if abs(i)==12:
                m.round(i,0,s*3.78,.17,3.33,WOOD,.12)
                m.lamp(i,2.21,s*3.78)
    p.add(m,x,z)
    for u in range(-16,16,2):
        if max(abs(x+u-p.cx),abs(z-p.cz))<=54:
            p.walk(((x+u,0,z-4),(x+u,0,z+4),(x+u+2,0,z+4),(x+u+2,0,z-4)))

def district(p):
    cx,cz=p.cx-j.X,p.cz-j.Z
    if abs(cx-448)<146:
        if abs(cz-94)<110:
            x,z=j.X+424,j.Z+94
            m=Mesh()
            m.box(x+5,-.35,z,10,.35,6,WOOD,3)
            p.add(m)
            if max(abs(cx-429),abs(cz-94))<50:
                for i in range(x,x+10,2):
                    for k in range(z-3,z+3,2):
                        if i>=x+6 and k>=z+1:continue
                        p.walk(((i,0,k),(i,0,k+2),(i+2,0,k+2),(i+2,0,k)))
        for z in j.BRIDGES:
            if abs(cz-z)<117:timber_bridge(p,j.X+448,j.Z+z)
        # Horizontal water plane intersects the eroded bed. Only the bridges
        # provide a navigation surface between banks.
        def shore(v,s):
            x,r=j.stream(v)
            return (j.X+x+(r+1.6)*s,j.water_level(v),j.Z+v)
        for z in range(-155,155,2):
            p.visual([shore(z,-1),shore(z+2,-1),shore(z+2,1),shore(z,1)],WATER,4)
    for name,x,z,y,w,d in j.SITES:
        if max(abs(x-cx),abs(z-cz))>125:continue
        model=place(name)
        if name=='水车':y+=.76
        m=Mesh()
        m.faces=[([(a,b+y+.08,c) for a,b,c in pts],col,t) for pts,col,t in model.faces]
        m.blocks.extend(model.blocks)
        if name in ('古槐寺','粮栈','残塔','烽台'):
            m.box(0,y-4,0,w*2,4.07,d*2,STONE,1)
        # Every site carries its own foundations. Keep the courtyards and
        # intervals between piers open, including the river arch.
        p.add(m,j.X+x,j.Z+z)
    m=Mesh()
    for a in range(max(6,(cx-110)//8),min(75,(cx+110)//8+1)):
        for b in range(max(-19,(cz-110)//8),min(20,(cz+110)//8+1)):
            rng=Random(a*77611+b*3137)
            x,z=a*8+rng.randrange(8),b*8+rng.randrange(8)
            if j.weight(x,z)<.12 or (abs(x-320)<11 and abs(z)<42):continue
            d,_,i=j.road(x,z)
            if d<j.width(i)+3.4:continue
            if any(abs(x-u)<w+2 and abs(z-v)<t+2 for _,u,v,_,w,t in j.SITES):continue
            h=p.ground(j.X+x,j.Z+z)
            if j.in_water(x,z):continue
            if h<-.9 and 400<x<483:
                for k in range(12):
                    u,v=x+rng.uniform(-1,1),z+rng.uniform(-1,1)
                    height=rng.uniform(.9,2.6)
                    m.round(u,h-.65,v,.075,height+.7,0x999449,.04,4)
                    m.round(u,h+height,v,.12,.48,0xe3c77d,.03,4)
                continue
            slope=max(abs(j.elevation(x+u,z+v)-h) for u,v in ((2,0),(-2,0),(0,2),(0,-2)))
            if slope>1.2:continue
            if rng.random()<.47:
                kind='pine' if h>12 else ('maple' if rng.random()<.57 else 'green')
                m.tree(x,h-.36,z,rng.uniform(.86,1.83),kind,rng,woodland=True)
            else:
                for k in range(8):
                    u,v=x+rng.uniform(-2,2),z+rng.uniform(-2,2)
                    m.tuft(u,p.ground(j.X+u,j.Z+v)-.16,v,.29,rng.uniform(.54,1.27),
                           rng.choice([0xa69d51,0x9d853c,0x7e8134]))
    p.add(m,j.X,j.Z)
