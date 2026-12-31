"""Layered walkways and silhouettes for the Ming road network, Y up."""
from functools import lru_cache
from math import sin, cos, pi
from random import Random
from .models import Mesh, TILE, GOLD, BRICK, JADE, STONE, VERMILION, WOOD, DARK, WHITE
from .crossings import Span
from .scale import RAIL_TOP, POST_TOP
from .city_wall import circuit,HEIGHT
from . import beilu_art as ba
from . import xifeng_art as xa
from . import liao_art, jianzhou_art as ja, liaobei_art as nb, liaonan_art as port, yalu_art as ya, yizhou_art as yi, youtun_art as yt, haizhou_art as hz, qianshan_art as qs

@lru_cache(None)
def walkway(kind,style=None,town=''):
    if kind in HEIGHT:return circuit(kind,style,town)
    span=Span(0,0,1,0,kind)
    m=Mesh()
    if kind=='bridge':
        m.bridge(0,0)
        return m
    cliff=kind=='cliff'
    roofed=kind=='gallery' and style not in yi.GATES and style not in yt.GATES and style not in hz.GATES and style not in qs.GATES and style not in ba.GATES and style not in xa.GATES or style=='苇栈'
    timber=kind in ('cliff','gallery') or style in ('苇栈','木关','旗门','马市栈','夹山门','鹰崖栈')
    if style in nb.GATES:timber=style==nb.SPANS[nb.NORTH]
    if style in port.GATES:timber=style in port.TIMBER
    if style in ya.GATES:timber=style in ya.TIMBER
    if style in yt.GATES:timber=style in yt.TIMBER
    if style in yi.GATES:timber=style in yi.TIMBER
    slab=WOOD if timber else 0x8e8c7c
    trim=0xc99b61 if timber else 0xc7bfa5
    h=span.high
    # These quads are the shared source of render, click, and Recast geometry.
    for i in range(-span.length,span.length):
        a,b=span.height(i),span.height(i+1)
        top=((i,a,-3),(i,a,3),(i+1,b,3),(i+1,b,-3))
        m.deck.append(top)
        m.quad(*top,slab,3 if timber else 1)
        for s in (-1,1):
            z=3*s
            def beam(lo,hi,color):
                # Slightly batter the exposed slab edge over the brick spandrel.
                # The upper lip still meets the original deck along its full span.
                lip=z+.047*s if not timber and lo<0 else z
                m.quad((i,a+lo,lip),(i+1,b+lo,lip),(i+1,b+hi,z),(i,a+hi,z),color)
            beam(-.57,.02,slab)
            if not timber and abs(i+.5)>6:
                m.quad((i,a,z),(i+1,b,z),(i+1,-.23,z),(i,-.23,z),BRICK,1)
            beam(.54,.72,trim)
            m.beam((i,a+RAIL_TOP-.07,z),(i+1,b+RAIL_TOP-.07,z),.07,trim,n=6)
            if i%2==0:
                # Seat the railing post through the plank, preserving its cap.
                m.box(i,a-.035,z,.232,POST_TOP-.055,.232,slab)
                m.box(i,a+POST_TOP-.1,z,.287,.1,.287,trim)
                if not timber:
                    m.box(i,a,z,1.22,1.04,.46,BRICK,1)
                    m.box(i,a+1.03,z,1.31,.164,.53,trim)
            if abs(i+.5)<6 and not timber:
                # Stepped stone arch and keystone, well above the lower path.
                def arch(x,t):return (x,h-.58-1.8*(x/6)**4-t,z)
                m.quad((i,a,z),(i+1,b,z),arch(i+1,0),arch(i,0),BRICK,1)
                m.quad(arch(i,0),arch(i+1,0),arch(i+1,.36),arch(i,.36),trim if i%2==0 else STONE)
                if s==1:
                    c,d=arch(i,.36),arch(i+1,.36)
                    m.quad(c,d,(d[0],d[1],-3),(c[0],c[1],-3),BRICK,1)
    for s in (-1,1):
        if timber:
            # Only the central bay has a passage. Tie the side piles
            # together near grade, below the existing diagonal braces.
            for t in (-1,1):
                for y in (.36,.92):
                    m.box(17.5*s,y,t*2.87,21.8,.2,.22,WOOD,3)
            for y in (.36,.92):m.box(s*6.69,y,0,.24,.2,5.85,WOOD,3)
            for u in range(7,31,3):
                y=span.height(u)
                m.box(s*u,y-.7,0,.46,.6,6.55,WOOD,3)
                for t in (-1,1):
                    m.round(u*s,-.4,t*2.5,.34,y+.23,WOOD,.27)
                    m.box(u*s,-.3,t*2.5,1.03,.85,1.04,STONE,1)
                    if u<28:
                        k=span.height(u+3)
                        z=t*2.55
                        m.quad((u*s,.4,z),((u+3)*s,k-.25,z),((u+3)*s,k-.62,z),(u*s,.0,z),0xb48659)
            m.box(0,h-.69,2.6*s,16,.58,.48,WOOD,3)
        else:
            m.box(10*s,-.2,0,7.9,h+.17,5.89,BRICK,1)
            m.box(s*6.48,-.3,0,.96,h-.3,6.52,STONE,1)
            m.box(10*s,h-.62,0,7.96,.57,6.38,trim,1)
        if style in xa.GATES or style in ba.GATES or style in nb.GATES or style==nb.CLIFF or style in port.GATES or style in ya.GATES or style in yi.GATES or style in yt.GATES or style in hz.GATES or style in qs.GATES:continue
        if style in ('马市栈','夹山门','鹰崖栈'):
            ja.gallery(m,style,s,h)
        elif style=='残关':
            for i in range(3):
                m.box(s*(8+i*2),h,-3.07,1.79,.7+(i%2),1.1,0x5a534a,1)
            liao_art.brace(m,(s*11,h,-3),(s*8,h+3,-3.2),.24,liao_art.CHAR)
        elif style in ('木关','旗门','苇栈'):
            for t in (-1,1):
                for dx in (-1,0,1):
                    m.round(10*s+dx,-.21,3.35*t,.48,h+1.92,WOOD,.39,6)
                    m.round(10*s+dx,h+1.71,3.35*t,.39,.82,0xba915a,0,6)
            if style!='苇栈':
                liao_art.standard(m,s*6.9,-3.21,h,liao_art.BLUE if s<0 else 0xb7761b)
                if style=='旗门':
                    m.box(10*s,h+3.88,0,.62,.64,7.9,WOOD,3)
                    for t in (-1,1):m.round(10*s,h,3.35*t,.21,4.24,WOOD,.2)
                    m.roof(10*s,h+4.35,3.35,3.5,2.5,1.05,JADE,GOLD)
                    m.roof(10*s,h+4.35,-3.35,3.5,2.5,1.05,JADE,GOLD)
                    m.box(s*10,h+3.58,0,.7,.9,3.1,liao_art.BLUE)
            else:liao_art.standard(m,s*13.1,-3.25,h,short=True)
        elif kind=='pass':
            for t in (-1,1):
                x,z=10*s,t*3.25
                m.box(x,-.2,z,3.12,h+.24,1.94,WOOD if timber else BRICK,3 if timber else 1)
                m.box(x,h,z,3.48,.4,2.3,trim)
                for dx in (-1.17,1.17):
                    m.round(x+dx,h+.4,z,.18,2.52,VERMILION if not timber else WOOD,.16)
                m.roof(x,h+3.12,z,4.85,3.35,1.19,TILE,STONE)
                m.lamp(x,h+1.51,z+t*.72)
            m.flag(6*s,-3.27,timber,h)
            for t in (-1,1):
                m.lamp(5.48*s,h-3.1,3.24*t)
        elif cliff:
            m.flag(9*s,-3.33,False,h)
        elif kind=='junction':
            m.flag(7*s,3.23,False,h)
    if style in nb.GATES or style==nb.CLIFF:nb.gate(m,style,h)
    if style in port.GATES:port.gate(m,style,h)
    if style in ya.GATES:ya.gate(m,style,h)
    if style in yt.GATES:yt.gate(m,style,h)
    if style in qs.GATES:qs.gate(m,style,h)
    if style in ba.GATES:ba.gate(m,style,h)
    if style in xa.GATES:xa.gate(m,style,h)
    if style in hz.GATES:hz.gate(m,style,h)
    if style in yi.GATES:yi.gate(m,style,h)
    if roofed:
        for u in (-12,-8,-4,0,4,8,12):
            for s in (-1,1):
                m.round(u,h,2.85*s,.19,4,VERMILION,.17)
                m.lamp(u,h+2.52,3.36*s)
            m.box(u,h+3.4,0,.36,.43,7.46,WOOD)
        if style=='苇栈':liao_art.roof(m,0,0,h+4.2,27,8.25,1.7,liao_art.REED)
        else:m.roof(0,h+4.2,0,27,8.25,2.25,TILE,WHITE)
    if cliff and style not in xa.GATES and style not in qs.GATES and style not in yi.GATES and style not in ya.GATES and style not in port.GATES and style not in ('鹰崖栈',nb.CLIFF):
        # Projecting rock shelves leave the ramps open at both ends.
        rng=Random(492)
        for s in (-1,1):
            for t in (-1,1):
                for i in range(8):
                    u=s*rng.uniform(14,29)
                    v=t*rng.uniform(10,16)
                    y=rng.uniform(8,19)
                    r=rng.uniform(3.6,6.1)
                    col=rng.choice((0x6b685e,0x837e68,0x625f55,0x585858))
                    m.round(u,-6,v,r,y+4,col,r*.73,6)
                    m.round(u,y-2,v,r*.73,2,0x627145,r*.46,6)
                    if i%3==0:m.tree(u,y,v,1.08,'pine',rng)
                    m.block(u,v,r*1.5,r*1.5)
    return m

def stele(m,x,z,quarter):
    m.box(x,-.3,z,1.96,.68,1.58,BRICK,1)
    m.box(x,.38,z,1.58,.33,1.24,STONE,1)
    m.box(x,.71,z,1.18,3.28,.91,WHITE)
    m.box(x,4,z,1.52,.28,1.16,STONE)
    m.round(x,4.25,z,.66,.52,STONE,.3,6)
    for s in (-1,1):
        m.box(x,1,z+s*.47,.86,2.68,.055,VERMILION)
        m.box(x+s*.60,1,z,.06,2.68,.64,VERMILION)
        for j in range(quarter or 1):
            m.box(x,3.08-j*.66,z+s*.52,.62,.22,.06,GOLD)
            m.box(x+s*.65,3.08-j*.66,z,.06,.22,.49,GOLD)
    m.block(x,z,1.96,1.58)

@lru_cache(None)
def monument(kind,quarter):
    if kind in xa.KINDS:return xa.site(kind)
    if kind in ba.KINDS:return ba.site(kind)
    if kind in qs.KINDS:return qs.site(kind)
    if kind in hz.KINDS:return hz.site(kind)
    if kind in yt.KINDS:return yt.site(kind)
    if kind in yi.KINDS:return yi.site(kind)
    if kind in ya.KINDS:return ya.site(kind)
    if kind in port.KINDS:return port.site(kind)
    if kind in nb.KINDS:return nb.site(kind)
    if kind in ja.KINDS:return ja.site(kind)
    if kind in liao_art.KINDS:return liao_art.outpost(kind)
    m=Mesh()
    rng=Random(626)
    if kind=='碑':
        stele(m,0,0,quarter)
        m.flag(-1.26,0)
    elif kind=='牌坊':
        for i in (-2,-1,1,2):
            x=3.1*i
            h=5.3 if abs(i)==2 else 7.4
            m.box(x,0,0,1.42,.86,1.65,STONE,1)
            m.block(x,0,1.42,1.65)
            m.round(x,.84,0,.39,h,VERMILION,.34)
            for y in (1.15,h-.18,h+.2):m.box(x,y,0,.95,.24,.91,GOLD)
        for i in (-1,0,1):
            x,h,w=i*4.65,6.6 if i else 8.6,3.8 if i else 7.55
            m.box(x,h-1.54,0,w,1.42,.67,VERMILION)
            m.box(x,h-1.3,0,w*.74,.95,.73,JADE)
            for j in (-1,0,1):m.box(x+j*w*.19,h-1.07,0,.41,.46,.77,GOLD)
            m.roof(x,h,0,w+1.5,3.15,1.23,TILE,GOLD)
    elif kind=='水车':
        # Sixteen paddles on a wooden rim beside an irrigated paddy.
        m.field(0,0,rng)
        for s in (-1,1):
            m.box(0,.1,s*1.46,.47,4.67,.57,WOOD)
            m.box(0,4.41,s*1.46,1.5,.36,.61,GOLD)
        m.box(0,4.3,0,.51,.51,4.1,WOOD)
        for j in range(16):
            a,b=j*pi/8,(j+1)*pi/8
            def polar(t,r,z):return cos(t)*r,4.28+sin(t)*r,z
            for z in (-.86,.86):
                m.quad(polar(a,3.8,z),polar(b,3.8,z),polar(b,3.49,z),polar(a,3.49,z),WOOD)
                inner=z*.96
                m.quad(polar(a,.16,inner),polar(a,3.69,inner),polar(a+.057,3.69,inner),polar(a+.22,.16,inner),0xa77b46)
            m.quad(polar(a,3.14,-1),polar(a,3.14,1),polar(a,4.15,1),polar(a,4.15,-1),0xaf8557)
    elif kind in ('烽台','瞭楼'):
        for j in range(4):
            m.box(0,j*2,0,8.25-j*.69,2.02,7.1-j*.5,BRICK,1)
        m.box(0,8,0,7.25,.45,6.75,STONE)
        for s in (-1,1):
            for i in range(-3,4,2):
                m.box(i,8.4,3*s,1.04,1.26,.65,BRICK,1)
                m.box(3*s,8.4,i,.65,1.26,1.04,BRICK,1)
        if kind=='瞭楼':m.hall(0,0,5,4,'pavilion',8.5)
        m.flag(2,0,False,8.5)
        m.flag(-2,2,False,8.5)
        m.block(0,0,8.5,7.5)
    elif kind=='炮垒':
        m.palisade(0,-3.6,11)
        for side in (-1,1):
            m.flag(5*side,-3)
            m.cannon(2.75*side,1)
            m.box(side*5.2,0,1,1.15,1.2,6,BRICK,1)
            m.block(side*5.2,1,1.15,6)
        m.block(0,-1,1.86,.75)
        for j in range(3):
            for i in range(3-j):
                m.round(i*.59+j*.3-.6,j*.49,-1,.34,.57,DARK,.22)
    elif kind=='井亭':
        m.block(0,0,4.4,4.2)
        for i in range(12):
            a=i*pi/6
            m.box(1.65*cos(a),0,1.65*sin(a),.92,1.24,.92,STONE,1)
        for s in (-1,1):m.round(s*2,1,0,.18,3,WOOD,.18)
        m.roof(0,4,0,6,4.7,1.75)
        m.box(0,2.4,0,.1,1.8,.1,GOLD)
        m.round(0,1.6,0,.56,.87,WOOD,.66)
        m.willow(-4,2,rng)
    elif kind=='山寺':
        m.hall(0,-1,9,6,'town',0,2)
        for s in (-1,1):
            m.lamp(3*s,3.2,2.5)
            m.round(4*s,.1,3,.39,2.3,STONE,.28)
            m.block(4*s,3,.8,.8)
        m.round(0,0,3,1.1,1.1,DARK,1.42)
        m.block(0,3,2.84,2.84)
    elif kind=='窑场':
        m.block(0,-.4,12.4,7.6)
        m.block(-1.45,3.7,6.6,1.5)
        for x in (-3,3):
            m.round(x,0,-1,3.2,3.5,0x965733,2.24,10)
            m.round(x,3.5,-1,2.24,1.5,0x985534,.84)
            m.round(x,5,-1,.8,3,BRICK,.62)
            m.box(x,0,1.8,1.5,1.81,1.2,0x2f1f18)
        for j in range(4):m.box(j*1.7-4,0,3.7,1.5,1+j*.2,1.33,0xb26a41,1)
    elif kind=='粮仓':
        m.block(0,-.75,12.1,4.5)
        m.block(-2,3,5.84,1.5)
        for x in (-4,0,4):
            m.round(x,0,-1,2,4.3,0xbc8650,1.95,12)
            for y in (.4,1.9,3.6):m.round(x,y,-1,2.04,.16,WOOD,2.04,12)
            m.round(x,4.3,-1,2.5,2.1,0x705437,.11,12)
            m.box(x,1,1,.94,1.9,.09,WOOD)
        for x in (-4,-2,0):m.box(x,0,3,1.84,1.22,1.5,WOOD,3)
    elif kind in ('盐场','鱼架'):
        m.block(0,0,12,8.4)
        m.boundary(0,.2,0,12,8.4,reed=True)
        for j in (-1,1):
            m.box(0,.02,j*2.2,12,.23,3.96,WOOD,3)
            m.box(0,.24,j*2.2,11.6,.05,3.63,0x70968d,4)
            for x in (-4,0,4):
                if kind=='盐场':m.round(x,.28,j*2.2,1.62,1.86,0xede4cd,.25)
                else:
                    for s in (-1,1):m.round(x+s*1.6,0,j*2.2,.14,3.48,WOOD,.13)
                    m.box(x,3.1,j*2.2,3.6,.15,.14,WOOD)
                    for i in range(5):
                        m.round(x-1.2+i*.6,1.58,j*2.2,.12,1.48,0xd4bb7c,.26,5)
    elif kind=='塔':m.pagoda(0,0,5)
    elif kind=='边营':m.camp(0,0)
    elif kind=='稻田':m.field(0,0,rng)
    else:
        m.hall(0,0,8.4,6.1,'pavilion')
        if kind=='柳亭':m.willow(5,2,rng)
        else:m.flag(-5,1)
    if kind!='碑':
        stele(m,5.7,3.9,quarter)
    return m
