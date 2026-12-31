"""Niuzhuang backwater and the occupied military farms, local south is +Z."""
from math import sin,cos,pi
from .models import Mesh,TILE,STONE,WOOD,BRICK
from .liao_art import OAK,PINE,ROPE,BLUE,CREAM,REED,CHAR,brace,standard,roof,horse
from . import haizhou,liaobei_art as nb,youtun_art as yt
from . import textiles

EARTH=0xb39066
LIME=0xd7cab1
RUST=0x8b4231
SLATE=0x47505a
STRAW=0xe2c676
FORTS=set('改栅敌台 落旗石门 覆木烽墩 废砖窑'.split())
FARMS=set('丈田绳桩 残屯界碑 田闸 弃犁'.split())
KINDS=FORTS|FARMS|set('柳渠磨坊 柳条院 草苫农舍 旗丁长屋 柳编车 河鱼排 鱼篓棚 折篷渡船 验粮台 箭棚 换防马棚'.split())
GATES=set(haizhou.STYLES.values())

def willow(m,x,y,z,size,seed):
    def p(u,h,v):return x+u*size,y+h*size,z+v*size
    m.round(x,y-.77,z,.56*size,3.36*size+.77,0x5a422d,.42*size,7)
    for i in range(6):
        a=seed+i*2.4
        r=1.56+.96*(i%2)
        h=5.8+.49*(i%3)
        u,v=r*cos(a),r*sin(a)
        c=(0x64742f,0x868b40,0x8b963c)[i%3]
        brace(m,p(0,2.35,0),p(u,h,v),.47*size,OAK)
        m.round(*p(u,h-.38,v),2.21*size,1.81*size,c,1.02*size,7,.93)
        for j in range(9):
            b=j*pi*2/9
            radius=1.86+.32*sin(i+b)
            dx,dz=cos(b)*radius,sin(b)*radius
            end=h-2.45-.93*cos(j*4.22+i)
            m.quad(p(u+dx-.36,h+.16,v+dz),p(u+dx+.36,h+.16,v+dz),
                   p(u+1.21*dx+.27,end,v+1.27*dz),p(u+1.21*dx-.09,end-.6,v+1.27*dz),c)
    m.block(x,z,1.19*size,1.19*size)

def wattle(m,x,z,length):
    for i in range(7):
        u=x+length*(i/6-.5)
        m.round(u,0,z,.118,1.65+.13*sin(i),PINE,.09,6)
    for j in range(8):
        for i in range(6):
            u=x+length*(i/6-.5)
            d=.12 if (i+j)%2 else -.12
            brace(m,(u,.2+j*.159,z+d),(u+length/6,.2+j*.159,z-d),.135,EARTH if j%2 else OAK)

def house(m,x,z,w,d,kind):
    flag=kind=='旗丁长屋'
    m.box(x,0,z,w+.34,.49,d+.41,STONE,1)
    m.box(x,.48,z,w,3.46,d,OAK if flag else LIME,3 if flag else 0)
    front=z+d/2
    for i in (-1,0,1):
        u=x+i*.314*w
        m.box(u,.69 if not i else 1.45,front+.06,w*.206,2.64 if not i else 1.58,.18,PINE)
        if i:
            m.box(u,1.61,front+.17,w*.181,1.27,.11,CREAM if flag else 0x63605a)
            for k in range(-2,3):m.box(u+k*w*.036,1.57,front+.24,.07,1.34,.08,WOOD)
            m.box(u,2.37,front+.26,w*.2,.08,.1,PINE)
        for s in (-1,1):
            m.round(u+s*.15*w,.35,front+.12,.12,3.6,WOOD,.11,6)
    m.box(x,.09,front+.52,w*.25,.42,.92,STONE)
    if flag:
        for i in range(7):m.box(x,.61+i*.48,z,w+.34,.13,d+.11,PINE,3)
        m.roof(x,3.92,z,w+1.28,d+1.57,2.18,SLATE)
    else:
        roof(m,x,z,3.91,w+1.12,d+1.31,2.41,REED)
        for i in range(22):
            u=x+(i/21-.5)*(w+1.05)
            brace(m,(u,6.23,z),(u,3.75+.16*sin(i),front+.69),.11,STRAW)
    m.round(x+w*.37,0,z-d*.36,.42,6.76,BRICK,.34,6)
    m.round(x+w*.37,6.69,z-d*.36,.45,.31,CHAR,.42,6)

def wheel(m,x,y,z,r,sides):
    for s in (-1,1):
        def pt(i):return x+r*cos(i*2*pi/sides),y+r*sin(i*2*pi/sides),z+.59*s
        for i in range(sides):
            brace(m,pt(i),pt(i+1),.17,PINE)
            if not i%2:brace(m,(x,y,z+.59*s),pt(i),.12,ROPE)
            if s==1:
                a,b,c=pt(i)
                m.box(a,b-.09,z,.29,.31,1.45,OAK)
    m.box(x,y-.19,z,.42,.42,2.32,PINE)

def farm(m,kind):
    if kind=='田闸':
        m.box(0,.02,0,12.6,.39,5.41,0x649c92,4)
        for t in (-1,1):
            m.box(0,0,t*3.24,13,.96,1.35,EARTH)
            m.box(-2.6,0,2.36*t,.55,3.12,.56,PINE)
            brace(m,(-2.6,2.88,2.42*t),(1,.37,2.61*t),.28,OAK)
        m.box(-2.6,1.35,0,.36,2.16,4.39,OAK,3)
        wheel(m,2.64,2.42,0,2.13,14)
        return
    for i in range(-3,4):
        m.box(i*1.82,0,0,1.12,.18,9.51,0x87583c)
        for j in range(7):
            v=j*1.45-4.33
            if abs(i)>1:nb.harvest(m,i*1.82,.16,v,1.42+.32*cos(i*j),i+j)
            else:m.round(i*1.82,.13,v,.09,.43,REED,.05,4)
    if kind=='丈田绳桩':
        for t in (-1,1):
            for u in (-5.61,0,5.61):
                m.box(u,.14,t*3.91,.26,2.21,.27,WOOD)
                m.box(u,1.66,t*3.91,.28,.32,.31,BLUE)
            brace(m,(-5.61,1.44,t*3.91),(5.61,1.44,t*3.91),.09,CREAM)
            brace(m,(5.61*t,1.44,-3.91),(5.61*t,1.44,3.91),.09,CREAM)
        for i in range(13):m.box(0,.76+i*.33,0,.24,.33,.26,CHAR if i%2 else CREAM)
        m.box(0,4.67,0,2.74,.76,.37,BLUE)
        brace(m,(-2,.17,-3.94),(0,4.59,0),.14,OAK)
    elif kind=='残屯界碑':
        m.box(0,0,0,3.24,.74,2.44,STONE,1)
        m.box(0,.74,0,1.77,3.36,.81,0x97907d)
        m.box(0,4.1,0,2.21,.46,1.04,STONE)
        for i in range(4):m.box(0,1.28+i*.64,.427,.49,.33,.07,0x554839)
        # The old red marker lies broken in the adjoining strip.
        m.box(-2.22,.21,1.17,.36,.36,5.28,RUST)
        m.box(-2.22,.2,-1.45,.91,.56,.74,STONE)
        brace(m,(-1.55,.3,1.55),(1.52,3.4,.73),.42,WOOD)
        m.box(2.36,0,.47,.26,3.14,.36,OAK)
        m.box(2.36,2.04,.47,.29,.69,.39,BLUE)
    else:
        for t in (-1,1):
            brace(m,(-3.6,.3,t*2.11),(4.63,1.82,t*1.04),.26,PINE)
            brace(m,(-3.53,.39,t*2.04),(-5.9,2.41,t*2.8),.22,WOOD)
        m.box(-2.8,.32,0,.68,.48,5.33,OAK)
        for i in range(7):m.box(-2.43,.2,i*.73-2.24,1.06,.31,.37,SLATE)
        wattle(m,-1,-3.98,9.74)

def occupied(m,kind):
    # Grey masonry with a newer, dark timber parapet let into its breach.
    if kind=='改栅敌台':
        nb.damaged(m,0,.73,[3.9,4.36,3.29,2.3,2.11,1.7,2.68,4.25,4.34],4.26)
        nb.stakes(m,0,2.45,11,3.78,2.18)
        for s in (-1,1):
            for t in (-1,1):
                m.round(s*3.4,1.55,-.46+t*2.31,.27,6.38,OAK,.22)
            brace(m,(s*3.42,2.28,2.24),(-s*3.4,5.9,2.24),.23,PINE)
        m.box(0,5.99,-.48,8.3,.44,5.88,WOOD,3)
        roof(m,0,-.48,8.27,9.54,6.27,2.38,0x544231)
        standard(m,4.92,2.05,3.71,BLUE)
    elif kind=='落旗石门':
        for s in (-1,1):
            m.box(s*3,0,0,2.2,4.6,2.49,BRICK,1)
            m.box(s*3,4.52,0,2.63,.47,2.84,STONE)
            m.box(s*3,1.18,1.34,.38,3.65,.22,RUST)
        m.box(0,4.8,0,8.94,.68,2.34,STONE)
        m.roof(0,5.46,0,9.86,3.91,1.93,TILE)
        nb.stakes(m,0,1.74,9,2.43)
        brace(m,(-5,.17,3.76),(2.61,3.87,2.11),.21,RUST)
        m.quad((-4,.76,3.49),(-2.62,1.45,3.16),(-2.17,.09,4.41),(-4.85,.1,4.24),0x87382c,textiles.CANVAS)
    elif kind=='覆木烽墩':
        for i in range(4):m.round(0,i*1.75,0,5.37-i*.58,1.8,BRICK,4.91-i*.58,8,.82)
        for s in (-1,1):
            nb.stakes(m,0,s*2.16,10,1.33,7.04)
            m.round(s*2.29,6,-.95,.23,4.66,PINE,.22)
        roof(m,0,-.27,10.53,6.71,6.11,1.58,REED)
        standard(m,0,0,6.91,nb.OCHRE)
    else:
        m.round(0,0,0,5.14,4.36,0x834a31,2.41,14,.76)
        m.round(0,4.29,0,2.45,.94,0x713f2c,2.22,14,.76)
        m.round(0,5.23,0,1.76,.07,CHAR,1.76,14,.76)
        m.box(0,0,3.37,2.57,2.26,1.44,BRICK,1)
        m.box(0,.05,4.13,1.71,1.71,.16,CHAR)
        for j in range(7):m.box(-4+j*1.34,0,-3.86,1.06,.7+(j%3)*.32,1.65,RUST,1)


def fishery(m,kind):
    if kind=='河鱼排':
        for z in (-2.1,2.25):
            for x in (-5,0,5):
                m.round(x,0,z,.18,3.62,OAK,.16,6)
                brace(m,(x,.12,z-1.2),(x,2.58,z),.19,PINE)
            m.box(0,3.31,z,11.49,.18,.18,PINE)
            for i in range(14):
                x=(i-6.5)*.72
                y=1.44+.43*sin(i+z)
                brace(m,(x,3.29,z),(x,y,z),.05,ROPE)
                m.round(x,y,z,.17,.83,0xbab3a0,.32,6,.49)
                m.round(x,y+.83,z,.32,.46,SLATE,.05,6,.49)
                m.quad((x-.31,y-.43,z),(x+.31,y-.43,z),(x+.11,y,z),(x-.11,y,z),STONE)
    elif kind=='鱼篓棚':
        yt.awning(m,-1.27,-.84,9.68,6.43,3.28)
        wattle(m,-1.27,-3.85,9.38)
        for j in range(7):
            x,z=(j%4)*2.25-2.2,(j//4)*3.31-.27
            m.round(x,.02,z,.8,1.37,EARTH,1.07,9)
            m.round(x,1.39,z,1.07,.81,REED,.48,9)
            m.round(x,2.18,z,.45,.05,CHAR,.43,9)
            for i in range(4):m.round(x,.3+i*.31,z,.9+.061*i,.1,WOOD,.91+.061*i,9)
    else:
        # A split hull beached on the abandoned ferry landing.
        for i in range(-5,6):
            width=2.14-.048*i*i
            m.box(i,.09,0,1.05,.29,width*2,WOOD,3)
            for t in (-1,1):
                m.box(i,.28,t*width,1.04,.96+.04*i*i if t<0 or abs(i)>2 else .21,.26,PINE)
        for u in (-3,0,3):m.box(u,.72,0,.53,.21,3.78,EARTH)
        for t in (-1,1):
            brace(m,(-4,1,-1.53*t),(-4,3.28,0),.19,OAK)
            m.quad((-4,3.28,0),(-1.77,2.19,.9),(-1,1.02,2.78*t),(-4,1,1.53*t),REED)
        brace(m,(-2,.29,4.58),(5,1.96,-2.21),.19,PINE)
        brace(m,(-2.1,.27,4.63),(-.85,.56,3.54),.42,OAK)

def site(kind):
    m=Mesh()
    if kind in FORTS:occupied(m,kind)
    elif kind in FARMS:farm(m,kind)
    elif kind=='柳渠磨坊':
        house(m,-2.84,-1.66,5.72,4.14,kind)
        m.box(3.4,.04,1.46,6.54,.37,5.32,0x5e938a,4)
        for t in (-1,1):m.box(3.4,0,1.46+t*2.63,6.55,.69,.52,STONE,1)
        wheel(m,3.35,2.89,1.75,2.56,18)
        m.box(3.35,2.71,0,.5,.46,5.79,OAK)
        for t in (-1,1):brace(m,(3.35+t*2,0,-1.17),(3.35,3.27,-1.17),.32,PINE)
        yt.basket(m,-4.6,0,2.7,1.03)
    elif kind in ('柳条院','草苫农舍','旗丁长屋'):
        house(m,0,-1.53,10,5,kind)
        if kind=='旗丁长屋':
            nb.stakes(m,-3.87,3.54,11,2.26)
            standard(m,4.6,3.44)
            nb.rack(m,1.55,3.36)
        else:
            wattle(m,-3.66,4.59,5.71)
            wattle(m,4.3,4.59,4.16)
            for i in range(3):
                if kind=='柳条院':yt.basket(m,2.23+1.68*i,0,2.92,.78)
                else:m.round(-2.1-i*1.6,0,2.98,.87,2.53+.33*sin(i),STRAW,.24)
    elif kind=='柳编车':
        for t in (-1,1):
            wheel(m,-1.61,1.39,t*2.06,1.33,10)
            brace(m,(-3.7,1.83,t*1.63),(6,.41,t*1.24),.19,PINE)
        m.box(-1.5,1.46,0,6.6,.32,3.62,OAK,3)
        for u in (-3.71,-1.47,.78):yt.basket(m,u,1.78,0,1.09)
    elif kind=='验粮台':
        m.box(0,0,0,12.35,.89,8.43,STONE,1)
        m.box(0,.89,0,11.87,.22,8.04,OAK,3)
        for t in (-1,1):
            m.box(2*t,1.09,-.51,.34,4.91,.39,PINE)
            for j in range(3):yt.basket(m,4.46*t,1.11,2.4*(j-1),1.05)
            for u in (-1,1):brace(m,(2.41*t,4.32,.6),(2.41*t+u*1.1,2.68,.6),.077,CREAM)
            m.round(2.41*t,2.43,.6,1.37,.34,OAK,1.43)
        m.box(0,5.69,-.51,5.13,.39,.51,WOOD)
        m.box(0,4.27,.6,6.83,.24,.27,RUST)
        brace(m,(0,5.89,-.51),(0,4.39,.6),.15,ROPE)
        standard(m,4.98,-3.71,1.07,nb.OCHRE)
    elif kind=='箭棚':
        yt.awning(m,-2.8,-1.72,7.52,5.61,3.79,SLATE)
        for z in (-1.75,2.9):nb.rack(m,-2.8,z)
        for x,z in ((2.13,-1.7),(4.73,2.68)):
            for t in (-1,1):brace(m,(x+t*1.47,0,z-.89),(x,3.57,z),.22,OAK)
            for i,c in enumerate((STRAW,RUST,LIME,RUST)):
                r=1.62-i*.44
                for j in range(16):
                    def pt(k):return x+cos(k*pi/8)*r,2.69+sin(k*pi/8)*r,z+.05*i
                    m.quad((x,2.69,z+.05*i),pt(j),pt(j+1),(x,2.69,z+.05*i),c)
    elif kind=='换防马棚':
        yt.awning(m,0,-1.38,12.53,6.33,4.61,REED)
        wattle(m,0,-3.94,11.18)
        horse(m,-2.98,-1.23,0x834625)
        horse(m,2.93,.26,0x493124,-1)
        m.box(0,.73,2.87,8.08,.24,1.52,OAK)
        m.box(0,.96,2.87,7.8,.19,1.33,STRAW)
        for t in (-1,1):m.box(t*3.17,0,2.87,.34,.76,1.17,PINE)
    elif kind in ('河鱼排','鱼篓棚','折篷渡船'):fishery(m,kind)
    else:raise KeyError(kind)
    return m

def gate(m,style,h):
    if style=='西柳分水廊':
        for t in (-1,1):
            for i in range(-2,3):
                m.round(i*5,h,t*3.13,.23,4.22,PINE,.21)
                if i:m.box(i*5,h+2.74,t*3.13,.31,.46,.31,RUST)
            m.box(0,h+4.11,t*3.13,21.7,.44,.46,WOOD,3)
            # A narrow stone-lined headrace fits the non-walkable strip
            # under each ramp, clear of the carriageway and both landings.
            m.box(12.4*t,.08,3.92*t,12.1,.39,2.11,0x579e99,4)
            for j in (-1,1):
                m.box(12.4*t,-.25,(3.92+j*1.09)*t,12.23,.96,.31,STONE,1)
                for i in range(8):
                    m.box((7.12+i*1.51)*t,.68,(3.92+j*1.09)*t,1.4,.19,.41,BRICK,1)
            wheel(m,t*9.42,2.8,3.92*t,2.52,18)
            for u in (-1,1):
                brace(m,(9.42*t+2.41*u,0,4.69*t),(9.42*t,3.02,4.69*t),.27,PINE)
            m.box(0,h+3.92,3.48*t,4.38,1.07,.22,RUST)
        roof(m,0,0,h+4.51,23,8.38,2.33,REED)
    elif style=='屯仓石券':
        for t in (-1,1):
            m.box(0,h-.72,3.14*t,3.15,.95,.35,STONE)
            for u in (-1,1):
                m.box(u*6.92,h,t*3.33,.9,4.34,1.09,BRICK,1)
                m.box(u*6.92,h+4.3,t*3.33,1.34,.37,1.56,STONE)
                m.box(u*6.92,h+2.63,t*3.94,.49,.9,.16,RUST)
            m.box(0,h+4.61,t*3.28,15.7,.38,.43,OAK)
            for i in (-1,1):
                brace(m,(i*4,h+4.62,t*3.32),(i*4,h+2.52,t*3.3),.11,ROPE)
                yt.basket(m,i*4,h+1.2,t*3.75,.78)
            standard(m,9.28*t,3.16*t,h,nb.OCHRE,True)
        m.roof(0,h+4.93,0,16.94,8.46,2.22,TILE)
    else:
        for t in (-1,1):
            m.box(-6.69,h,3.4*t,2.73,5.21,1.29,BRICK,1)
            m.box(-6.69,h+5.14,3.4*t,3.13,.39,1.61,STONE)
            m.box(-6.69,h+1.34,4.13*t,.51,3.41,.19,RUST)
            nb.stakes(m,7.2,t*3.28,18,3.77,h)
            for j in (-1,1):
                m.box(7.2+3.91*j,h,t*3.31,.41,4.51,.41,OAK)
                brace(m,(7.2+3.71*j,h+.44,t*3.6),(7.2-3.71*j,h+3.67,t*3.6),.32,WOOD)
            standard(m,9*t,3.81*t,h+2.7,BLUE if t>0 else nb.OCHRE)
        m.box(-6.69,h+5.44,0,4.37,.44,8.63,WOOD)
        m.roof(-6.69,h+5.83,0,6.42,9.26,2.67,TILE)
        m.box(6.9,h+4.49,0,8.52,.42,7.61,PINE,3)
        roof(m,6.9,0,h+4.85,9.31,8.47,2.09,0x594432)
