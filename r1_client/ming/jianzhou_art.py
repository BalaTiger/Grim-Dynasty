"""Original valley homesteads, hill forts and forest clearings, Y up.
Models use the same local feet as their navigation footprints. The positive
Z face is south, including the offset door of each three-bay house.
"""
from math import pi,cos,sin
from random import Random
from functools import lru_cache
from .models import Mesh,STONE,TILE,WOOD,BRICK,DARK,GOLD,WHITE
from .liao_art import brace,standard,horse,roof,tower,CREAM,BLUE,PINE,REED,OAK,CHAR,ROPE

BARK=0x563722
RUSH=0xbd904d
ADOBE=0xd8b484
MOSS=0x748142
KINDS=set('谷畦 木寨墙 草垛院 晒鱼棚 木排 口袋房 皮货铺 马棚 谷仓楼 关市残墙 炭窑 山砦 望火台 破盾垒 鹰架 井栏 伐木场 猎屋 参棚 树蜜桶 水碓 铁匠棚 路木'.split())
FARMS={'口袋房','草垛院','谷仓楼','井栏','水碓','铁匠棚','皮货铺','马棚'}
FORTS={'木寨墙','山砦','望火台','破盾垒','关市残墙'}

def thatch(m,x,z,y,w,d,rise,tint=RUSH):
    # Staggered overhanging reed courses with dark binding and ridge poles.
    for side in (-1,1):
        a=x+side*(w*.5-.49)
        m.faces.append((((a,y,z-d*.5),(a,y+rise,z),(a,y,z+d*.5)),OAK,3))
        def p(u,t,delta=0):
            return (x+w*.5*u,y+rise*(t*.86+t*t*.14)+delta,z+side*d*.5*(1-t))
        for i in range(4):
            t=i/4
            c=(0x986733,tint,0xc39b5a,tint)[i] if tint==RUSH else tint
            m.quad(p(-1,t),p(1,t),p(1,t+.25,-.1),p(-1,t+.25,-.1),c,7)
            m.quad(p(-1,t,-.19),p(1,t,-.19),p(1,t),p(-1,t),0x76522c)
        for i in range(7):
            u=i/3-1
            brace(m,p(u,0,.04),p(.95*u,1,.05),.102,BARK)
        brace(m,p(-1,0,-.2),p(1,0,-.2),.19,BARK)
    m.box(x,y+rise,z,w+.36,.31,.48,0x8f673a,3)

def house(m,x,z,w=9,d=5,wood=False):
    front=z+d/2
    m.box(x,0,z,w+.62,.41,d+.66,0x826f59,1)
    m.box(x,.38,z,w,2.91,d,0x9e693c if wood else ADOBE,3 if wood else 0)
    for i in range(4):
        u=x+w*(i/3-.5)
        for side in (-1,1):m.box(u,.28,z+side*d/2,.2,3.1,.25,BARK)
    m.box(x,3.09,front,w+.09,.23,.35,PINE)
    for f in (-1,0):
        u=x+f*w/3
        m.box(u,1.04,front+.12,w*.262,1.68,.19,PINE)
        m.box(u,1.21,front+.22,w*.226,1.33,.055,0xffdb98)
        for i in (-1,0,1):m.box(u+w*.058*i,1.21,front+.26,.065,1.34,.07,BARK)
        m.box(u,1.85,front+.27,w*.24,.095,.075,OAK)
    u=x+w/3
    m.box(u,.36,front+.1,1.74,2.43,.22,CHAR)
    m.box(u,.42,front+.24,1.39,2.22,.12,OAK,3)
    m.box(u,.03,front+.67,2,.32,1.08,STONE,1)
    m.box(u+.42,1.46,front+.34,.16,.19,.12,GOLD)
    thatch(m,x,z,3.42,w+1.37,d+1.69,2.57 if w>8 else 2.02)
    # Freestanding west chimney with low connecting flue.
    x-=w*.5+1.12
    m.box(x+.57,.08,z,1.37,.53,.91,BRICK,1)
    m.round(x,0,z,.55,5.12,0x826447,.38,8)
    m.round(x,5.12,z,.49,.4,CHAR,.45,8)
    m.lamp(u-.88,2.28,front+.46)

def fence(m,x,z,n):
    for i in range(n+1):m.round(x+i-n/2,-.13,z,.106,1.6,BARK,.086,5)
    for y in (.46,1.1):m.box(x,y,z,n+.26,.14,.14,OAK)

def stack(m,x,z,s=1):
    m.round(x,.04,z,1.5*s,1.5*s,0xc59641,1.67*s,10)
    m.round(x,1.54*s,z,1.88*s,1.8*s,0xd3ab54,.28*s,10)
    m.round(x,3.18*s,z,.096,.6*s,BARK,.08,5)
    for i in range(8):
        a=pi*i*.25
        brace(m,(x+1.7*s*cos(a),1.74*s,z+1.7*s*sin(a)),(x,3.47*s,z),.085,OAK)

def loft(m,x,z):
    for i in (-2.1,2.1):
        for j in (-1.56,1.56):
            m.round(x+i,-.1,z+j,.26,1.98,PINE,.21,6)
            m.round(x+i,1.41,z+j,.48,.24,STONE,.4,7)
    m.box(x,1.8,z,5.74,.27,4.54,PINE,3)
    for i in range(7):
        m.box(x,2.07+i*.33,z,5.1+.35*(i%2),.31,3.9,OAK if i%2 else 0xae7741,3)
    m.box(x,2.07,z+2,1.48,1.85,.18,PINE,3)
    thatch(m,x,z,4.44,6.47,5.17,1.74)
    for u in (-.51,.51):brace(m,(x+u,0,z+3.7),(x+u,2,z+2.2),.14,OAK)
    for i in range(5):m.box(x,.2+i*.4,z+3.54-i*.3,1.3,.14,.16,ROPE)

def timbers(m,x,z,n,raft=False):
    for i in range(n):
        u=x+.71*(i-(n-1)*.5)
        end=z+2.55+(i*7%3)*.22
        m.box(u,.11,(end+z-2.7)/2,.69,.62,end-z+2.7,0x89512b if i%2 else 0xa16939,3)
        m.box(u,.19,end,.52,.46,.06,0xe7b46c)
    for v in (-1.9,1.9):
        m.box(x,.74,z+v,n*.75,.23,.29,ROPE if raft else PINE)
    if not raft:
        for u in (-1,1):m.round(x+u*(n*.36+.12),0,z,.15,1.36,PINE,.13,6)

def well(m,x,z):
    m.round(x,0,z,1.55,1.14,0x827562,1.47)
    m.round(x,1.14,z,1.63,.22,STONE,1.66)
    m.round(x,1.36,z,1.19,.04,0x203431,1.19)
    for u in (-1.82,1.82):m.box(x+u,0,z,.26,3.33,.26,OAK)
    m.box(x,2.36,z,4.43,.32,.34,BARK)
    m.round(x,1.4,z,.055,1.14,ROPE,.053,5)
    m.round(x+1.74,.05,z+1.17,.35,.59,OAK,.47)
    thatch(m,x,z,3.36,4.95,3.42,1.18)

def drying(m,x,z,fish=False):
    for u in (-2.54,2.54):m.round(x+u,0,z,.123,2.83,PINE,.1,5)
    m.box(x,2.51,z,5.73,.18,.19,OAK)
    for i in range(8 if fish else 4):
        u=x-2.14+(.61 if fish else 1.36)*i
        m.box(u,1.98,z,.06,.57,.06,ROPE)
        if fish:
            m.round(u,1.1,z,.043,.73,0xc9ccba,.2,6,.57)
            m.round(u,1.83,z,.2,.34,0x80938c,.05,6,.57)
            m.round(u,2.13,z,.05,.21,WHITE,.19,5,.57)
        else:
            c=(CREAM,0x9e4726,0xe2a657,0x715141)[i]
            m.quad((u-.43,2.13,z),(u+.43,2.13,z),(u+.54,.76,z+.2),(u-.48,.59,z+.21),c)

def shed(m,x,z,w,d,cloth=None,canvas=False):
    for u in (-.43,.43):
        for v in (-.4,.4):m.box(x+u*w,0,z+v*d,.24,3.19,.24,PINE)
    if cloth:roof(m,x,z,3.15,w,d,1.54,cloth,canvas=canvas)
    else:thatch(m,x,z,3.15,w,d,1.54)
    m.box(x,0,z-d*.38,w*.9,2.13,.22,OAK,3)
    m.box(x,2.84,z+d*.38,w,.23,.35,BARK)

def kiln(m,x,z):
    m.round(x,0,z,2.44,2.02,0x805139,2.07,12)
    m.round(x,2,z,2.07,1.73,0x71503b,.78,12)
    m.round(x,3.7,z,.76,.8,CHAR,.56)
    m.box(x,.1,z+2.21,1.68,1.55,.41,CHAR)
    m.box(x,.19,z+2.43,1.17,.23,.09,0xe26a2f)
    for s in (-1,1):m.box(x+s,.02,z+2.18,.44,1.8,.76,BRICK,1)

def rampart(m,x,z,n,h):
    m.box(x,0,z,n,h,2.71,0x786952,1)
    for i in range(n):
        u=x+i-(n-1)/2
        for a in (-.25,.25):
            m.round(u+a,h,z,.29,2.33,BARK,.24,5)
            m.round(u+a,h+2.33,z,.24,.59,ROPE,0,5)
    m.box(x,h+.63,z,n,.29,.74,CHAR)
    m.box(x,h+1.88,z,n,.19,.74,OAK)

@lru_cache(None)
def site(kind):
    m=Mesh()
    if kind=='路木':
        m.round(0,-1,0,.33,5.84,BARK,.21,7)
        for h,s in ((3,1),(4,-1)):
            m.box(.61*s,h,0,2.18,.52,.23,ROPE,3)
            m.box(1.3*s,h,0,.47,.58,.25,BLUE)
        m.block(0,0,.8,.8)
    elif kind=='谷畦':
        for row in range(7):
            x=row*1.81-5.4
            m.box(x,0,0,1.28,.28,9.4,0x684428,5)
            for i in range(8):
                v=i*1.1-3.88
                h=1.33+.28*sin(i+row*3)
                m.round(x,.2,v,.49,h,0x8b943b,.08,4)
                m.round(x,h,v,.15,.62,0xdeaa45,.06,5)
        fence(m,0,4.75,12)
    elif kind=='木寨墙':
        rampart(m,0,-1,13,2.04)
        for u in (-4,4):brace(m,(u,0,2.34),(u,3.66,-.7),.37,OAK)
    elif kind=='口袋房':
        house(m,.53,-1.03,9.7,5.38)
        fence(m,-2.48,4.61,7)
        for u in (-4.4,-3.4,-2.4):
            m.round(u,.02,2.98,.42,.84,0x67412a,.51,7)
            m.round(u,.86,2.98,.55,.15,CHAR,.44,7)
    elif kind in ('草垛院','谷仓楼'):
        loft(m,-2.69,-1.59)
        for x,z,s in ((2.91,-2.24,1.22),(4.73,.52,.88),(1.41,1.06,.85)):
            if kind=='草垛院':stack(m,x,z,s)
            else:m.box(x,.1,z,1.84,1.52,2.26,OAK,3)
        fence(m,3.22,4.36,6)
    elif kind=='井栏':
        well(m,-1,0)
        fence(m,-1,-3.67,10)
        stack(m,4,-1,.91)
        for x in (-5,4):m.round(x,0,3,.46,.78,OAK,.59)
    elif kind in ('皮货铺','马棚','晒鱼棚'):
        market=kind=='皮货铺'
        shed(m,-1,-1.26,9.51,5.92,BLUE if market else None)
        if kind=='马棚':
            horse(m,-2,.18,0x93552b)
            horse(m,3.7,2,0xefe2c2,-1)
            fence(m,-2,4.08,8)
        else:
            drying(m,-2,2.83,not market)
            for x,z in ((3,3),(4.44,2.21),(5.14,3.65)):
                m.round(x,0,z,.67,1.18,OAK,.79,8)
                m.round(x,1.17,z,.8,.1,ROPE,.79,8)
            if market:standard(m,5,-1,0,0xb37523,True)
    elif kind=='木排':
        timbers(m,-2.94,.1,9,True)
        timbers(m,3.64,-.6,6,True)
        for x in (1.12,5.86):m.round(x,0,3.56,.25,1.53,BARK,.19,7)
        brace(m,(1,1,3.67),(6.12,2.02,-4.67),.17,ROPE)
        m.box(-3,.78,-1,2.5,1.15,1.9,OAK,3)
    elif kind in ('山砦','望火台'):
        if kind=='山砦':
            rampart(m,0,-2.51,13,2.94)
            for s in (-1,1):m.palisade(6*s,1,6,False)
            m.box(0,0,0,5.3,4.27,4.15,0x75614d,1)
            for u in (-2.48,2.48):
                for v in (-2,2):m.round(u,4.16,v,.22,3.04,PINE,.19)
            m.box(0,4.34,2,5.14,.81,.3,BARK,3)
            thatch(m,0,0,7.19,7.31,5.88,2.36,0x945b31)
            standard(m,-4.43,1.98,1.6)
        else:
            tower(m,-1.5,-.68)
            m.round(4.14,0,1,1.73,1.5,0x6b6557,1.37)
            for i in range(7):
                a=i*2*pi/7
                brace(m,(4.14+1.14*cos(a),1.52,1+1.14*sin(a)),(4.14,3.84,1),.28,CHAR)
    elif kind=='关市残墙':
        for i in range(9):
            h=(3.6,4.64,3.27,1.77,.58,.24,1.2,2,1.68)[i]
            m.box(i*1.47-5.88,0,-2,1.52,h,2.88,BRICK,1)
        for i in range(5):m.round(-5+2*i,0,1+(i%2),1.21,.83,0x706856,.61,5)
        fence(m,3.4,3.49,5)
    elif kind=='破盾垒':
        for i in range(9):
            x,z=i*1.38-5.5,(i%3)*1.6-2.7
            brace(m,(x-1,.03,z),(x+.54,1.34+i%3,z+.2),.26,CHAR)
            m.round(x,0,z+1,.82,.69,0x6b5140,.5,6)
        for x in (-4,1,4):
            m.round(x,.12,3,1.08,.33,CHAR,.8)
            m.round(x,.45,3,.72,.18,0x905331,.61)
            m.round(x,.61,3,.3,.19,BRICK,.08)
    elif kind in ('伐木场','炭窑','铁匠棚'):
        timbers(m,4,0,6)
        if kind=='伐木场':
            for x,z in [(-5,2),(-2,3),(-3,-1),(-.5,-2.9),(-5.3,-3)]:
                m.round(x,-.08,z,.69,1.14,BARK,.52,7)
                m.round(x,1.06,z,.47,.07,0xe4b877,.47,7)
            brace(m,(-5,1,2),(-3.8,2.47,2),.17,OAK)
            m.box(-5,1.25,2,.47,.54,.24,BRICK)
        elif kind=='铁匠棚':
            shed(m,-2,-1.6,7.97,5.31,CHAR)
            kiln(m,-3.15,-1.95)
            m.box(-1,0,3,1.26,1.06,1.06,BARK)
            m.box(-1,1.06,3,1.96,.44,.98,0x45403c)
        else:kiln(m,-2.71,-.79)
    elif kind=='水碓':
        house(m,-1.7,-.64,6.48,4.96,True)
        x=4.34
        m.box(x,.1,0,.84,2.95,.64,PINE)
        for i in range(14):
            a=i*pi/7
            def rim(t):return x,2.68+2.42*cos(t),2.42*sin(t)
            brace(m,(x,2.71,0),rim(a),.17,OAK)
            brace(m,rim(a),rim(a+pi/7),.23,BARK)
            u,y,v=rim(a)
            m.box(u,y,v,2.45,.26,.53,ROPE,3)
        m.box(.3,4.7,-3.54,11,.37,.88,OAK,3)
    elif kind=='鹰架':
        for s in (-1,1):
            brace(m,(s*2.65,0,-1),(s*.86,6.1,-1),.36,OAK)
            brace(m,(s*1.71,0,2),(s*.86,5,-1),.24,PINE)
        m.box(0,6,-1,6.49,.29,.4,PINE)
        m.round(.52,6.3,-1,.48,1.12,CHAR,.34,6)
        m.round(.54,7.31,-1,.33,.4,CREAM,.25,6)
        m.box(.5,7.41,-.66,.14,.12,.34,GOLD)
        drying(m,-2.69,2.64)
    elif kind in ('猎屋','参棚','树蜜桶'):
        if kind=='猎屋':
            house(m,.51,-1.62,7,4.35,True)
            drying(m,-1.71,3.28)
        else:
            shed(m,-2,-1.5,7.97,5.34,0x907049)
            if kind=='参棚':
                for i in range(4):
                    x=i*2.7-4.6
                    for v in (-.52,.52):m.box(x+v,0,2,.14,.89,2,OAK)
                    m.box(x,.87,2,2.48,.15,2.23,0xb68d56,3)
                    for j in range(7):
                        brace(m,(x-.85+j*.27,.98,1.32),(x-.62+j*.23,.98,2.32),.12,CREAM)
            else:
                for u,v in ((-4,2),(-1,2),(2,2),(4.46,-.48),(4.5,2.48)):
                    m.round(u,0,v,.83,1.67,OAK,.74)
                    m.round(u,1.67,v,1.08,.79,REED,.21)
                    m.box(u,.44,v+.77,.61,.21,.19,CHAR)
    else:raise KeyError(kind)
    return m

def gallery(m,style,s,h):
    # Clear the whole six-unit upper walkway, including under the lintel.
    x=10*s
    if style=='鹰崖栈':
        for u in (7,13):
            for t in (-1,1):
                m.round(u*s,-.19,3.36*t,.23,h+2.12,BARK,.17,6)
                brace(m,(u*s,.17,3.3*t),(s*(u-3),h-.57,3.3*t),.28,OAK)
        standard(m,8*s,3.3,h,0xe2cba1,True)
        return
    for t in (-1,1):
        z=t*3.51
        if style=='夹山门':
            m.box(x,0,z,6.2,h+.2,1.44,0x736c60,1)
            for j in range(-4,5):
                m.round(x+.61*j,h,z,.33,2.13,BARK,.29,6)
                m.round(x+.61*j,h+2.13,z,.29,.87,0xb18b54,0,6)
        for a in (-1.85,1.85):
            m.round(x+a,0,z,.24,h+4.13,PINE,.2,6)
            brace(m,(x+a,h+2.27,z),(x,h+3.91,z),.19,OAK)
    m.box(x,h+3.77,0,4.74,.33,7.8,OAK,3)
    if style=='夹山门':
        thatch(m,x,0,h+4.14,6.94,8.79,2.42,0x80462d)
        standard(m,s*6.83,3.51,h,BLUE if s<0 else 0xa26b2d)
    else:
        roof(m,x,0,h+4.13,5.82,8.5,1.83,0x956f42)
        for t in (-1,1):m.lamp(x,h+2.57,3.61*t)

def precinct(place):
    m=Mesh()
    fushun=place.name=='抚顺'
    old=place.name=='赫图阿拉'
    def place_model(k,x,z):
        m.faces.extend(([(a+x,h,b+z) for a,h,b in pts],c,mat) for pts,c,mat in site(k).faces)
        m.enclosure(x,z,14,10.5)
    if fushun:m.bridge(0,-6,False,True)
    for s in (-1,1):
        # Wide ring road around the curtain wall remains clear on all sides.
        if fushun:
            m.wall(22*s,-18,22)
            m.wall(34*s,-2,30,False)
            m.hall(24*s,-18,7,5,'fort',3.87)
            place_model('皮货铺' if s<0 else '马棚',16*s,7)
            place_model('关市残墙',30*s,-32)
        else:
            m.palisade(s*32,0,36,False)
            rampart(m,20*s,-17,24,2.68 if old else 4.32)
            m.block(20*s,-17,24,3)
            if old:
                # The well court between the houses and the inner gate.
                m.palisade(42*s,-3,56,False)
                m.palisade(29*s,32,26)
                m.palisade(29*s,-37,25)
                m.hall(14*s,-16,8,6,'fort',4.72)
                place_model('口袋房' if s>0 else '谷仓楼',22*s,6)
                if s<0:
                    well(m,-8,7)
                    m.block(-8,7,5,4)
                else:
                    standard(m,8,7,0,0xc88a20)
                    m.block(8,7,.54,.54)
            else:
                tower(m,24*s,-15)
                m.block(24*s,-15,7,7)
                place_model('山砦' if s<0 else '望火台',20*s,7)
            place_model('猎屋' if not old else '口袋房',25*s,-28)
        for i in range(3):
            x=s*(18+i*9)
            if i==2 or (i==0 and old):
                m.tree(x,0,39,1.48,'pine',Random(x))
            else:
                house(m,x,39,7.08,4.61,not old)
                m.block(x,39,9.9,6.24)
    if old:
        # Raised octagonal timber council hall. Dark eaves and carved ridge
        # beams contrast with the higher, gilded skyline of the new capital.
        m.round(0,0,-29,10.73,1.07,STONE,10.65,8)
        m.round(0,1.07,-29,6.86,5.32,0x913822,6.86,8)
        for i in range(8):
            a=i*pi/4
            x,z=8.7*cos(a),-29+8.7*sin(a)
            m.round(x,1.01,z,.36,5.53,0x822b19,.32,8)
            m.box(x,6.28,z,1.31,.62,1.31,0x366360)
            m.lamp(x,4.88,z)
            brace(m,(x*1.29,7.08,-29+(z+29)*1.29),(0,11.19,-29),.24,ROPE)
        m.round(0,6.82,-29,11.46,.34,PINE,11.55,8)
        m.round(0,7.16,-29,11.59,3.94,TILE,.43,8)
        m.round(0,11,-29,.68,1.57,GOLD,.14,8)
        m.box(0,1.07,-22.33,4.06,4.51,.35,BARK,3)
        for s in (-1,1):m.box(1.04*s,3.29,-22,1.59,1.91,.33,0xc78d43,3)
        m.block(0,-29,21.6,21.6)
    elif fushun:
        shed(m,0,-29,16.23,7.8,0x895335)
        for s in (-1,1):drying(m,4*s,-25)
        m.block(0,-29,16,9)
    else:
        rampart(m,0,-32,23,3.87)
        m.hall(0,-30,13,8,'fort',3.81)
        m.box(0,0,-30,14,3.9,9,0x7a6853,1)
        m.block(0,-30,24,10)
        for s in (-1,1):standard(m,9*s,-32,6)
    return m

@lru_cache(None)
def yard(kind,i):
    m=Mesh()
    if kind in FORTS:
        if i==0:rampart(m,0,0,6,1.57)
        elif i==1:timbers(m,0,0,5)
        else:
            fence(m,0,-1.93,5)
            horse(m,0,.38,0x9c633b)
    elif kind in FARMS:
        if i==0:stack(m,0,0,1.08)
        elif i==1:
            m.box(0,0,0,4.8,2.1,3.21,0xb88654,3)
            thatch(m,0,0,2.18,5.8,4.43,1.54)
            m.box(1,0,1.66,1.24,1.91,.2,PINE)
        else:
            drying(m,0,0)
            m.box(0,0,-1.35,4.69,.87,.78,OAK,3)
    elif kind=='晒鱼棚':drying(m,0,0,True)
    elif kind in ('木排','伐木场','炭窑'):timbers(m,0,0,6,True)
    else:return None
    return m

def grove(m,x,h,z,rng,size,wet):
    # Irregular crowns and white trunks along the burns, deeper shades on
    # the fir ridges. Branch sockets follow the crown, not the flat road.
    from .models import BARK as bark_map
    s=size
    species=rng.random()
    def spray(u,y,v,r,col,pine):
        # Alternate leaf sprays on each fork, without drawing from the
        # placement RNG shared with neighbouring trees and blockers.
        for j in range(7):
            a=j*2.4+y
            dx,dz=r*cos(a),r*sin(a)
            p=(u+.64*dx,y+.26*r*sin(j*4.3),v+.64*dz)
            m.beam((u,y-.25*r,v),p,.051*s,trunk,.017*s,3,bark_map)
            for k in (-1,0,1):
                m.shoot(p,a+.89*k,r*(.65+.14*cos(j+k)),
                        (.08 if pine else .32)*r+.32*r*sin(j+k),col,pine)
            m.shoot(p,a+.42,r*.51,.58*r,col,pine)
    if species<(.11 if wet else .41):
        trunk=BARK
        m.beam((x,h-.77,z),(x,h+6.69*s,z),.34*s,trunk,.084*s,8,bark_map)
        for i,col in enumerate((0x184238,0x235744,0x32654a,0x4d7852)):
            r=(2.29-.39*i)*s
            y=h+(1.74+i*1.14)*s
            u,v=x+rng.uniform(-.27,.27)*s,z+rng.uniform(-.24,.24)*s
            spray(u,y+.74*s,v,r,col,True)
            spray(u,y+1.34*s,v,r*.83,col,True)
    else:
        birch=species<.76
        trunk=0xcfc8b1 if birch else 0x513422
        m.beam((x,h-.55,z),(x,h+6.51*s,z),.25*s if birch else .38*s,trunk,.097*s,9,bark_map)
        if birch:
            for i in range(4):
                y=h+(i+.34+rng.random()*.51)*s
                m.round(x,y,z,(.27-i*.018)*s,.11*s,CHAR,(.27-i*.018)*s,5)
        shades=rng.choice([(0x537437,0x77983f,0xa2ae4c),(0x989034,0xbf9b33,0xe1b846),
                           (0x566a2d,0x839042,0xa7af56)] if birch else
                          [(0x325630,0x507231,0x78933d),(0x6a5923,0xb76221,0xd08230)])
        a0=rng.random()*pi
        for i in range(5):
            a=a0+i*2.44
            r=s*rng.uniform(1.12,1.69)*(1 if birch else 1.27)
            d=rng.uniform(1.05,1.81)*s if i<4 else 0
            u,v=x+d*cos(a),z+d*sin(a)
            y=h+(3.65+.63*i+(.44 if birch else 0))*s
            if i<4:brace(m,(x,y-1.76*s,z),(u,y+.19*s,v),.15*s,trunk)
            spray(u,y,v,r,shades[i//3],False)
            spray(u,y+.51*r,v,r*.91,shades[1+i//3],False)
    m.block(x,z,.76*s,.76*s)
