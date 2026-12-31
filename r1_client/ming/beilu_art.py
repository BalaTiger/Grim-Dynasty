"""Field works, post inns and garrison architecture for the two Ming roads."""
from math import pi,sin,cos
from . import beilu, liaonan_art as port
from .models import Mesh,TILE,WOOD,VERMILION,STONE,BRICK,GOLD
from .liao_art import standard,brace,roof,cart,horse,CREAM,ROPE,CHAR,REED,PINE,OAK,BLUE
FORTS=set('火池烟墩 空心敌楼 箭窗楼 三孔水关'.split())
FARMS={'杏果晒院'}
KINDS=FORTS|FARMS|set('红漆驿舍 火器车 军匠炉 拒马道 隐旗棚 鸟铳架 桥头绞盘 游骑棚 药材铺 行军锅'.split())
GATES={name for rows in beilu.SPANS.values() for name,*_ in rows}
ASH=0x555652
LIME=0xd5c5a6
RUST=0x932e22
INK=0x25303b

def parapet(m,x,y,z,w,d):
    for t in (-1,1):
        m.box(x,y,z+t*(d-.54)*.5,w,.55,.58,STONE,1)
        m.box(x+t*(w-.54)*.5,y,z,.58,.55,d,STONE,1)
        # Sink the merlons slightly into the coping along both axes.
        for i in range(5):
            m.box(x+(i-2)*(w-1.1)/4,y+.52,z+t*(d-.54)*.5,1.06,.89,.56,BRICK,1)
        for i in (-1,0,1):
            m.box(x+t*(w-.54)*.5,y+.52,z+i*(d-1.1)/4,.56,.89,1.06,BRICK,1)

def watch(m,kind):
    if kind=='三孔水关':
        m.box(0,.03,.42,12.6,.12,8.87,0x31726b)
        for i in range(4):
            x=-5.55+3.7*i
            m.box(x,0,0,1.37,4.7,5.87,BRICK,1)
            m.box(x,.03,0,1.7,1,7.52,STONE,1)
        for x in (-3.7,0,3.7):
            for i in range(7):
                a=x+i*.35-1.05
                h=3.53-(i-3)**2*.106
                m.box(a,h,0,.38,4.83-h,5.91,BRICK,1)
                m.box(a,h-.24,0,.38,.27,6.21,LIME)
                m.round(a,.1,.86,.083,h,INK,.083,5)
                brace(m,(a,.19,2.16),(a+.2,.19,3.2+.4*sin(i)),.064,0xb7d6b4)
        m.box(0,4.76,0,12.93,.45,6.26,STONE,1)
        parapet(m,0,5.17,0,12.8,6.2)
        m.box(0,5.18,0,4.6,2.83,3.77,BRICK,1)
        m.roof(0,7.96,0,6.71,5.66,1.85)
        standard(m,4.6,1.6,5.17,VERMILION,True)
        return
    for i in range(7):
        m.box(0,.71*i,0,10.95-.27*i,.74,9.8-.26*i,STONE if i<2 else BRICK,1)
    m.box(0,4.94,0,9.8,.39,8.84,LIME,1)
    if kind=='火池烟墩':
        parapet(m,0,5.3,0,9.78,8.79)
        for x in (-2.47,1.83):
            m.round(x,5.29,.49,1.51,.76,ASH,1.83,10)
            m.round(x,6.04,.49,1.59,.16,CHAR,1.36,10)
            for i in range(8):
                a=pi*i/4
                brace(m,(x+cos(a)*1.27,6.14,.5+sin(a)*1.27),(x-.49*cos(a),7.28+.33*sin(i),.5),.38,OAK)
        standard(m,-3,-2.57,5.32,VERMILION)
        return
    levels=2 if kind=='箭窗楼' else 1
    for row in range(levels):
        y=5.3+3.51*row
        # Hollow, with three real arrow windows on each face and floor.
        for t in (-1,1):
            for i in range(4):
                m.box(t*4.23,y,(i-1.5)*2.38,.72,3.51,1.24,BRICK,1)
                m.box((i-1.5)*2.64,y,t*3.66,1.36,3.51,.72,BRICK,1)
            for i in (-1,0,1):
                for bottom,h in ((0,1.02),(2.77,.74)):
                    m.box(t*4.23,y+bottom,i*2.38,.74,h,1.18,BRICK,1)
                    m.box(i*2.64,y+bottom,t*3.66,1.33,h,.74,BRICK,1)
        m.box(0,y+3.43,0,9.74,.17,8.59,LIME,1)
    top=5.39+levels*3.51
    parapet(m,0,top,0,9.54,8.48)
    if levels==1:
        m.box(0,top,0,5.12,2.88,4.08,BRICK,1)
        m.roof(0,top+2.81,0,7.86,6.45,1.96)
    standard(m,-4.86,-.36,5.3,RUST,True)

def post(m,kind):
    inn=kind=='红漆驿舍'
    color=RUST if inn else 0x6a442a
    m.box(0,0,-.8,12.42,.52,7.54,STONE,1)
    m.box(0,.52,-1.59,10.7,4.19,4.92,LIME,1)
    for x in (-4,0,4):
        m.box(x,.58,.91,2.3,3.54,.21,color,3)
        if x:
            m.box(x,1.73,1.04,1.99,2.15,.14,CREAM)
            for t in range(-2,3):m.box(x+t*.33,1.73,1.15,.081,2.12,.07,color)
    for x in [-5.33,-1.66,1.66,5.33]:
        m.round(x,.51,2.34,.23,4.19,color,.2)
    m.roof(0,4.65,-.57,12.68,8.54,2.59,TILE,color)
    m.box(0,3.95,2.65,3.63,.98,.14,INK)
    for x in [-.99,0,.99]:m.box(x,4.14,2.76,.45,.55,.12,GOLD)
    if inn:
        for x in (-3.71,3.71):m.lamp(x,3.61,2.67)
        for x in (-5,-2.7,2.7,5):
            m.round(x,0,4.07,.24,1.58,PINE,.21)
            m.round(x,1.21,4.07,.27,.22,ROPE,.27)
        m.box(0,.02,3.39,3.47,.28,1.22,STONE)
    else:
        for i in range(5):
            x=-4.76+2.39*i
            m.box(x,.06,3.58,2.17,1.06,1.71,OAK,3)
            for j in range(5):
                m.round(x+.65*cos(j*4),1.1,3.6+.42*sin(j*4),.39,.3,
                        (0xb46e21,0x798431,0x933839,0xb79853,0x536728)[i],.22,7)

def yard(m,kind):
    if kind=='桥头绞盘':
        for x in (-3.75,3.75):
            m.box(x,0,0,1.24,3.96,1.27,PINE,3)
            m.box(x-.1,0,0,2.23,.45,2.37,STONE)
            for i in range(6):
                a=i*pi/3
                brace(m,(x,2.67,.76),(x,2.67+2.08*cos(a),.76+2.08*sin(a)),.23,WOOD)
        m.box(0,2.32,0,10.34,.65,.66,WOOD)
        for i in range(15):
            x=-2.65+i*.38
            for j in range(8):
                def end(t):return x,2.65+cos(t*pi/4),sin(t*pi/4)
                brace(m,end(j),end(j+1),.32,ROPE)
        port.coil(m,-1.74,.21,3.42,1.36)
        standard(m,5,-3.67,0,VERMILION)
    elif kind=='火器车':
        for t in (-1,1):
            cart(m,-1.34,2.28*t)
            for i in range(3):
                z=t*2.28+(i-1)*.6
                brace(m,(-4.31,2.68,z),(.66,1.92,z),.44,INK)
                brace(m,(-4.39,2.69,z),(-4,2.63,z),.51,ASH)
        standard(m,4.7,-2.31,0,RUST,True)
    elif kind=='拒马道':
        for z in (-2,2):
            m.box(0,1.12,z,11.9,.36,.4,PINE,3)
            for i in range(6):
                x=-5+i*2
                for t in (-1,1):
                    brace(m,(x,.03,z-1.4*t),(x,2.83,z+1.73*t),.29,OAK)
                    brace(m,(x,2.83,z+1.73*t),(x,3.11,z+2.06*t),.17,INK)
    elif kind=='杏果晒院':
        for x in (-4,0,4):
            m.round(x,-.26,-2,.41,4.39,OAK,.16)
            for i in range(5):
                u,v=x+1.24*cos(i*4),-2+1.16*sin(i*4)
                m.round(u,2.78+.35*(i%3)+.053*i,v,1.5,2.19,0x63742d if i%2 else 0x829246,.71,7)
                for j in range(5):
                    m.round(u+.93*cos(j*5),2.76,v+.94*sin(j*5),.195,.33,0xed982d,.15,7)
            m.box(x,.06,2.58,3.42,.76,3.23,WOOD,3)
            for i in range(7):
                for j in range(6):m.round(x-1.32+i*.44,.82,1.55+j*.42,.21,.23,0xde8d2b,.16,5)
    else:
        hidden=kind=='隐旗棚'
        for x in (-4.12,4.12):
            for z in (-3,1):m.round(x,0,z,.21,3.54,OAK,.18)
        roof(m,0,-1,3.4,10.63,6.25,1.82,0x625533 if hidden else REED)
        if kind=='军匠炉':
            m.round(-1.6,0,-1.2,2.13,2.44,BRICK,1.87,9)
            m.round(-1.6,2.42,-1.2,1.63,.13,0xff7825,1.44)
            m.round(-1.6,2.5,-2.23,.81,4.15,ASH,.62,7)
            m.box(2.52,.03,.7,3.23,1.2,2.14,OAK)
            for i in range(4):m.box(2.4,1.24+i*.13,1.12,2.4,.12,.58,INK)
            cart(m,-1.3,3.25)
        elif kind=='行军锅':
            for x in (-2.63,2.63):
                m.round(x,.02,-1,1.58,.85,BRICK,1.64,10)
                m.round(x,.87,-1,1.07,.91,INK,1.83,10)
                m.round(x,1.76,-1,1.71,.14,0xbfa876,1.61,10)
                for t in range(4):m.round(x-.8+.52*t,.04,3,.33,1.59,WOOD,.27)
        elif kind=='鸟铳架':
            for z in (-1.54,2.64):
                for x in (-4,4):m.box(x,.01,z,.35,2.89,.34,PINE)
                m.box(0,2.1,z,9,.29,.32,PINE)
                for i in range(8):
                    x=-3.22+i*.93
                    brace(m,(x,.03,z+.91),(x,1.57,z+.33),.22,OAK)
                    brace(m,(x,1.57,z+.33),(x,3.5,z-.45),.15,INK)
        else:
            horse(m,-1.92,-1.17,0x593829,1.19)
            horse(m,.17,2.68,0x894d34)
            for i in range(4):m.round(-4.71,.02,-2+i*1.6,.21,2.2,PINE,.18)
            standard(m,4.65,2.79,0,BLUE if hidden else RUST,hidden)

def site(kind):
    m=Mesh()
    if kind in FORTS:watch(m,kind)
    elif kind in ('红漆驿舍','药材铺'):post(m,kind)
    else:yard(m,kind)
    return m

def gate(m,style,h):
    # Keep a clear deck and full-height opening below each span.
    if style=='牛山石券':
        for t in (-1,1):
            for i in range(-3,4):
                x=i*3.95
                m.round(x,h,3.08*t,.27,1.91,STONE,.22)
                m.round(x,h+1.91,3.08*t,.38,.55,LIME,.12,8)
        return
    timber=style in ('温榆分水廊','松坳药栈')
    if timber:
        for t in (-1,1):
            for i in range(-3,4):
                x=4.1*i
                m.round(x,h,3.08*t,.21,4.04,OAK,.17)
                for k in (-1,1):
                    brace(m,(x,h+2.63,t*3.08),(x+1.27*k,h+3.93,t*3.08),.15,PINE)
            m.box(0,h+3.87,3*t,27,.28,.35,WOOD)
            if style=='温榆分水廊':
                m.box(t*9,h+1.57,3.18,5.32,1.51,.24,RUST,3)
                m.lamp(t*6.3,h+3.1,3.45)
            else:
                for i in range(4):m.box(t*9+i-1.5,h+1.1,3.06,.98,1.54,.2,OAK,3)
        if style=='温榆分水廊':m.roof(0,h+4.07,0,27.72,8.04,2.14)
        else:roof(m,0,0,h+4,26.95,7.57,2.1,PINE)
        return
    for t in (-1,1):
        for k in (-1,1):
            for i in range(6):
                m.box(k*(1.16+i*2.24),h+1.12,t*3.14,1.34,.76,.63,BRICK,1)
            standard(m,k*12.47,t*3.08,h,VERMILION,True)
    if style=='红螺隘关':
        for x in (-9.15,9.15):
            for t in (-1,1):m.box(x,h,t*3.05,5.72,4.59,.69,BRICK,1)
            m.roof(x,h+4.59,0,7.95,8.12,2.36)
    elif style=='塔山隘口':
        for t in (-1,1):
            for x in (-8.15,8.15):
                for j in (-1,1):
                    brace(m,(x+j,h+1.97,t*2.41),(x+j,h+2.12,t*5.62),.55,CHAR)
        m.box(0,h+3.99,0,7.76,.71,7.76,RUST)
        for x in (-3,3):
            for t in (-1,1):m.round(x,h,t*3.17,.31,4.28,PINE,.25)
    else:
        # The narrow Chao water gate has a two-storey brick fighting tower.
        tall=style=='卧虎关墙'
        for t in (-1,1):
            m.box(0,h,3.12*t,12.38,4.54,.66,BRICK,1)
            for i in range(5):m.box((i-2)*2.48,h+2.26,3.47*t,.69,1.39,.14,INK)
            m.box(0,h+4.21,3.56*t,4.29,.94,.19,RUST)
        m.box(0,h+4.51,0,13.05,.46,7.84,LIME,1)
        if tall:
            parapet(m,0,h+4.93,0,12.95,7.83)
            m.box(0,h+4.92,0,7.86,3.14,5.62,BRICK,1)
            m.roof(0,h+8.05,0,10.45,7.87,2.72)
        else:m.roof(0,h+4.95,0,14.63,9.38,2.88)
