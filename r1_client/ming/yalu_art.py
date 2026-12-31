"""Original ridge, forest and riverside meshes. Y up, +Z faces the lane."""
from functools import lru_cache
from random import Random
from math import pi,cos,sin
from .models import Mesh,BRICK,STONE,TILE,WOOD
from .liao_art import brace,standard,roof,horse,cart,PINE,BLUE,REED,ROPE,OAK,CHAR,CREAM
from . import jianzhou_art as wood, liaobei_art as north, yalu, siege
from . import textiles

IRON=0x3c4344
RUSSET=0x932c21
BARK=0x543421
STRAW=0xc69954
FORTS=set('关垒 石砌烽墩 火毁栅屋 空马面 江防楼 苇幕炮位'.split())
FARMS={'黍田','松籽棚','蜂场'}
KINDS=FORTS|FARMS|set('驮店 鱼梁 木排场 石龛 岭茶棚 柴院 驮马列 运材橇 水桶架 筏屋 木寨仓 晒网院 东江小帐 芦棚哨船 舟粮垛 墙砖窑'.split())
GATES=set(yalu.STYLES.values())
TIMBER={'青石云栈','红松运材廊','凤凰石隘'}
TOWN_GATES={'连山关':'连山城楼','通远堡':'通远木门','凤凰城':'凤城南楼','镇江堡':'镇江残门'}

def pine(m,x,y,z,size,seed):
    # Scattered whorls expose the copper-red trunk under a layered crown.
    yaw=seed*.81
    from .models import BARK as bark_map
    m.beam((x,y-.65,z),(x,y+10.7*size,z),.39*size,0x784631,.094*size,9,bark_map)
    for i in range(4):
        h=y+(3.75+1.54*i)*size
        for t in range(4):
            a=yaw+t*pi*.5+i*.81
            c,s=cos(a),sin(a)
            reach=size*(2.09-i*.31+.36*sin(3*a))
            u,v=x+c*reach,z+s*reach
            top=h+(.31+.41*cos(a))*size
            brace(m,(x,h-.31*size,z),(u,top,v),.145*size,BARK)
            for j in (-1,0,1):
                t=.71+.27*(j==0)
                bud=(x+t*c*reach,h-.31*size+t*(top-h+.31*size),z+t*s*reach)
                m.bough(bud,a+j*1.22,(1.28-.11*i+.17*cos(a+j))*size,
                        (0x253f2c,0x2f5236,0x3b5b39,0x536637)[i])
    for j in range(8):
        m.bough((x,y+size*(9.27+j*.2),z),yaw+2.4*j,size*(1.19-.082*j),0x44663b)
    m.block(x,z,1.04*size,1.04*size)

def bank_growth(m,x,h,z,rng,wet):
    if wet:
        for i in range(16):
            u,v=x+rng.uniform(-1.81,1.81),z+rng.uniform(-1.26,1.26)
            k=rng.uniform(1.24,2.92)
            m.round(u,h-.3,v,.109,k,0x839346,.034,4)
            if i%2:brace(m,(u,h+k-.38,v),(u+.31,h+k+.29,v),.14,0xe1c781)
    else:
        for i in range(8):
            u,v=x+rng.uniform(-2.6,2.6),z+rng.uniform(-1.9,1.9)
            r=rng.uniform(.24,.92)
            # Vary the batter of adjacent rocks without consuming more RNG.
            m.round(u,h-r*.39,v,r,.68*r,rng.choice((0x847865,0x9b8f76,0xb3a28a)),
                    (.71+.13*cos(2.4*i))*r,6,.72,tilt=(.18*cos(2.4*i),.14*sin(2.4*i)))

def shingles(m,x,z,y,w,d):
    # Split-wood courses overlap down the two pitches.
    for t in (-1,1):
        for j in range(5):
            h=y+.425*j
            a=z+t*d*(.5-j*.1)
            b=z+t*d*(.4-j*.1)
            m.quad((x-w/2,h,a),(x+w/2,h,a),(x+w/2,h+.49,b),(x-w/2,h+.49,b),
                   (0x744329,0x955e39,0x805033,0xa57240,0x603c29)[j],3)
            m.box(x,h-.04,a,w+.04,.14,.21,BARK)
        for i in range(5):
            u=x+w*(i-2)*.222
            brace(m,(u,y+.06,z+t*d*.5),(u,y+2.26,z),.146,0xbb8a56)
        a=x+t*(w/2-.37)
        m.faces.append((((a,y,z-d*.5),(a,y+2.12,z),(a,y,z+d*.5)),OAK,3))
    m.box(x,y+2.14,z,w+.33,.33,.41,PINE)

def storehouse(m,x,z,raised):
    y=1.48 if raised else .18
    for i in (-1,0,1):
        for t in (-1,1):
            u,v=x+i*3.62,z+t*2.14
            m.round(u,-.17,v,.27,y+.41,PINE,.24)
            m.round(u,y-.43,v,.43,.27,STONE,.45)
    m.box(x,y,z,9.65,.35,5.68,BARK,3)
    for i in range(8):
        m.box(x,y+.35+i*.328,z,8.74+i%2*.6,.318,4.54+(.41 if not i%2 else 0),
              OAK if i%2 else 0xa26d46,3)
    for u in (-2.81,2.81):
        m.box(x+u,y+1.27,z+2.52,1.41,.99,.11,CHAR)
        for j in range(3):m.box(x+u+(j-1)*.43,y+1.27,z+2.61,.086,1,.07,STRAW)
    m.box(x,y+.34,z+2.51,1.95,2.34,.14,0x482d1b,3)
    for i in range(4):
        m.box(x,(y+.35)*i/4,z+4.36-i*.41,2.17,(y+.35)*.27,.51,STONE if not raised else OAK,1 if not raised else 3)
    shingles(m,x,z,y+3.06,10.29,6.26)
    m.lamp(x+1.34,y+2.24,z+2.97)

def rice_sacks(m,x,z,n=3):
    for i in range(n):
        k=x+i*1.48-.74*(n-1)
        m.round(k,0,z,.68,1.24,CREAM,.75,8,.87)
        m.round(k,1.24,z,.75,.38,0xdcb574,.24)
        m.round(k,1.62,z,.24,.17,PINE,.35)
        m.round(k,.32,z,.72,.1,ROPE,.73)

def timber(m,x,z,n):
    for i in range(n):
        k=x+i*.79-(n-1)*.395
        for j in range(2 if i not in (0,n-1) else 1):
            y=.39+j*.68
            m.box(k,y-.31,z,.77,.69,5.4,BARK if i%2 else OAK,3)
            m.box(k,y-.27,z+2.72,.6,.58,.07,STRAW)
    for t in (-1,1):m.box(x,1.32,z+1.72*t,n*.8,.17,.22,ROPE)

def screen(m,x,z,n,h=2):
    for i in range(n):
        u=x+.33*(i-(n-1)*.5)
        m.round(u,0,z,.19,h+.31*sin(i*5),0x8b7a3f if i%2 else 0xac9654,.096,5)
    for y in (.44,1.41):m.box(x,y,z,n*.34,.11,.45,PINE)

def fishtrap(m,x,z):
    for side in (-1,1):
        for i in range(7):
            m.round(x+side*(.6+i*.54),-.25,z+i*.48,.19,1.23+.25*(i%3),OAK,.14,5)
        brace(m,(x+side*.42,.79,z),(x+side*4.12,.83,z+3.07),.17,ROPE)
    m.round(x,0,z-.61,.69,.87,STRAW,.55,10,1.45)

@lru_cache(None)
def craft(kind):
    m=Mesh()
    if kind=='筏':
        for i in range(-4,5):
            m.box(i*.52,-.14,0,.5,.48,12.1-(i%2)*.53,OAK if i%2 else 0x623521,3)
        for z in (-4,-1.5,1.5,4):m.box(0,.32,z,4.97,.16,.28,PINE)
        m.box(0,.47,0,3.57,1.42,3.95,0x895831,3)
        brace(m,(-1.27,.86,-4.01),(2.65,.02,4.05),.16,ROPE)
        return m
    ribs=[(-6.24,.23,1.7),(-4.08,1.42,1.23),(-1,1.69,.98),(3,1.53,1.14),(5.5,.94,1.64)]
    def pt(row,t,k):
        z,w,h=row
        return t*w*(.46+.54*k),-.47+(h+.47)*k,z*(.93+.07*k)
    for a,b in zip(ribs,ribs[1:]):
        for t in (-1,1):
            for j,c in enumerate((CHAR,PINE,0x905633)):
                m.quad(pt(a,t,j/3),pt(a,t,(j+1)/3),pt(b,t,(j+1)/3),pt(b,t,j/3),c,3)
            brace(m,pt(a,t,1),pt(b,t,1),.18,STRAW)
        m.quad(pt(a,-1,.61),pt(a,1,.61),pt(b,1,.61),pt(b,-1,.61),WOOD,3)
    for r in (ribs[0],ribs[-1]):m.quad(pt(r,-1,0),pt(r,-1,1),pt(r,1,1),pt(r,1,0),PINE)
    for i in (-3,-1,2,4):m.box(0,.94,1.04*i,2.59,.14,.41,OAK)
    if kind=='篷舟':
        def arc(i,z):
            a=pi*i/10
            return cos(a)*1.59,1.15+1.79*sin(a),z
        for j in range(4):
            a,b=j*1.25-2.12,j*1.25-.87
            for i in range(10):
                m.quad(arc(i,a),arc(i+1,a),arc(i+1,b),arc(i,b),0xac8645 if j%2 else REED,7)
                brace(m,arc(i,a),arc(i+1,a),.13,BARK)
    else:
        for i in (-1,1):
            for z in (-2.54,0,2.54):
                brace(m,(i*.53,1.54,z-.5),(i*4.13,.09,z+1.85),.143,OAK)
                brace(m,(i*3.47,.28,z+1.46),(i*4.33,.04,z+2.16),.32,ROPE)
        standard(m,.65,2.71,1.1,RUSSET,True)
    return m

def vessel(m,x,y,z,angle,kind,size=1.):
    c,s=cos(angle)*size,sin(angle)*size
    for pts,color,mat in craft(kind).faces:
        m.faces.append(([(x+c*a-s*b,y+size*h,z+s*a+c*b) for a,h,b in pts],color,mat))

def site(kind):
    m=Mesh()
    if kind in ('筏屋','木寨仓'):
        storehouse(m,0,-.45,kind=='筏屋')
        if kind=='筏屋':wood.timbers(m,-4.94,1.51,3,True)
        else:rice_sacks(m,-3.54,3.55)
    elif kind=='柴院':
        wood.house(m,-.41,-1.24,8.12,4.37,True)
        wood.fence(m,-2.84,4.06,6)
        for i in range(3):m.box(-3.16,.41*i,2.86,3.91,.39,1.18,OAK,3)
    elif kind=='驮店':
        wood.house(m,0,-1.02,8.66,4.22)
        rice_sacks(m,-3.7,3.45)
        m.round(5.67,0,2,.14,6.2,BARK,.11)
        m.box(4.79,5.56,2,2.07,.14,.18,OAK)
        m.box(4.24,3.4,2,.89,2.13,.12,0x924825)
    elif kind=='驮马列':
        wood.fence(m,0,-3.69,12)
        for i,c in enumerate((PINE,0xad6743,0xa89274)):
            x,z=(-3.89+i*3.54),1.21*(i%2)-.72
            horse(m,x,z,c)
            m.box(x,1.78,z,1.49,.88,1.54,CREAM,7)
            m.box(x,1.79,z,.2,.92,1.64,WOOD)
    elif kind=='木排场':
        timber(m,-2.71,0,8)
        timber(m,4.63,.28,4)
        for x in (1.3,2.5):m.round(x,0,-2.76,.23,3.3,OAK,.16)
        brace(m,(1.21,3.28,-2.76),(4,2.75,1.73),.24,PINE)
    elif kind=='运材橇':
        for t in (-1,1):
            m.box(t*1.86,.22,0,.27,.23,8.16,PINE)
            brace(m,(t*1.86,.34,4),(t*1.86,1,4.76),.28,OAK)
            brace(m,(-2.42,.57,t*2.28),(2.42,.57,t*2.28),.37,WOOD)
        timber(m,0,0,6)
        wood.timbers(m,-4.6,0,4)
    elif kind in ('蜂场','松籽棚'):
        if kind=='松籽棚':
            wood.shed(m,0,-1.79,9.1,4.34)
            for z in (1.73,3.46):
                m.box(0,.38,z,9,.53,1.43,OAK,3)
                for i in range(-7,8):m.round(i*.55,.91,z,.26,.43,0x854526,.14,5)
        else:
            for x in (-4.4,-1.44,1.44,4.4):
                for z in (-2.13,2.13):
                    m.round(x,0,z,.83,1.84,0x985b2a,.75,9)
                    m.round(x,1.84,z,1.12,.78,0xc7a453,.21,7)
                    m.box(x,.52,z+.78,.37,.22,.1,CHAR)
    elif kind=='水桶架':
        wood.well(m,-2.31,0)
        for i in range(3):
            m.round(3.38,0,-2.62+i*2.28,.87,1.31,OAK,.74)
            m.round(3.38,1.31,-2.62+i*2.28,.68,.04,0x478a83,.68)
    elif kind=='岭茶棚':
        wood.shed(m,0,-.68,9,5)
        for x in (-2.66,2.66):
            m.box(x,0,1.27,2.7,1.32,1.61,OAK,3)
            m.box(x,.4,2.95,2.87,.29,.72,WOOD)
            m.round(x,1.32,1.27,.44,.55,IRON,.26)
    elif kind=='黍田':
        for x in range(-5,6):
            m.box(x,.01,0,.76,.13,8.7,0x875b38,5)
            for i in range(-6,7):
                h=1.36+.33*sin(2*x+i)
                m.round(x,.07,i*.66,.13,h,0x888634,.08,4)
                m.round(x,h,i*.66,.21,.41,STRAW,.09,5)
    elif kind=='石龛':
        for x,h in ((-3.7,4.97),(0,7.13),(3.7,5.24)):
            m.round(x,-.2,-1.72,2.84,h,0x78766a,1.68,7)
        m.box(0,.06,1.07,3.65,3.73,2.12,STONE,1)
        m.box(0,.84,2.25,1.52,2.35,.15,CHAR)
        m.roof(0,3.77,1.1,5.72,4.4,1.52,TILE)
        for x in (-1.66,1.66):m.lamp(x,2.01,2.62)
    elif kind in ('石砌烽墩','关垒','空马面','江防楼'):
        if kind in ('石砌烽墩','江防楼'):
            for i in range(6):
                m.box(0,i*1.15,0,8.9-i*.54,1.16,7.76-i*.49,0x635e52 if i%2 else BRICK,1)
            m.box(0,6.9,0,7.57,.6,6.71,STONE,1)
            for t in (-1,1):
                for j in range(-2,3):m.box(j*1.45,7.5,3.03*t,.92,.88,.65,BRICK,1)
            if kind=='江防楼':
                for x in (-2.37,2.37):
                    for z in (-1.88,1.88):m.round(x,7.49,z,.21,3.63,WOOD,.19)
                m.roof(0,11.12,0,9.34,8,2.36,TILE)
            else:m.round(0,7.49,0,1.78,1.24,PINE,1.95)
        elif kind=='关垒':
            north.damaged(m,0,0,[4.7,4.8,4.7,4.7,4.7,4.6,4.7,4.7])
            north.stakes(m,0,-.18,22,2.14,4.82)
            standard(m,-4.8,1.93,0,BLUE)
        else:
            north.damaged(m,0,-1,[4.2,3,1.77,1.56,.62,.39,1.65,3.2])
            m.wall(4,1.34,5,False)
            brace(m,(.39,.11,2.27),(5.68,2.37,1.2),.27,CHAR)
    elif kind=='墙砖窑':
        wood.kiln(m,-1,-.55)
        for j in range(4):m.box(4.31,j*.49,2.71,3.68,.48,2.86,BRICK,1)
    elif kind=='火毁栅屋':
        m.box(0,0,0,10,.41,6.3,0x443934,1)
        for x in (-4.2,-2,0,2,4.2):
            m.box(x,.31,-2.71,.34,2.13+cos(x),.37,CHAR)
            brace(m,(x,2.07+cos(x),-2.71),(x*.71,.57,2.48),.33,CHAR)
        cart(m,-2,2.76,True)
    elif kind=='鱼梁':
        fishtrap(m,0,-1.51)
        for x in (-5,5):m.round(x,.04,1.63,.56,2.17,OAK,.48)
    elif kind=='晒网院':
        wood.drying(m,-2,1.84,True)
        for i in range(3):m.round(4.46,0,i*1.92-2,.83,.82,ROPE,.65)
        screen(m,0,-3.57,34)
    elif kind=='舟粮垛':
        wood.shed(m,0,-1.53,9.52,4.35)
        for i in range(3):rice_sacks(m,0,3.16-i*2,6-i)
        standard(m,5.36,-1.5,.1,RUSSET,True)
    elif kind=='东江小帐':
        for x in (-2.63,2.63):
            for t in (-1,1):
                m.quad((x+t*2.23,.04,-3.7),(x+t*2.23,.04,1.56),(x,3.4,1.56),(x,3.4,-3.7),CREAM,textiles.CANVAS)
                brace(m,(x,3.44,1.56),(x+t*2.67,.05,2.78),.086,ROPE)
            brace(m,(x,0,1.62),(x,3.58,1.62),.16,OAK)
        standard(m,0,3.41,0,RUSSET,True)
        screen(m,-4.3,4.09,11)
    elif kind=='苇幕炮位':
        for x in (-1.72,1.72):m.cannon(x,0)
        screen(m,-3.19,3.23,15,1.26)
        screen(m,3.19,3.23,15,1.41)
        standard(m,-5.32,-2.11,0,RUSSET,True)
    elif kind=='芦棚哨船':
        # Shore watch and supplies. The patrol boat is on the water.
        roof(m,0,-.44,2.81,8.53,5.41,1.23,REED)
        for x in (-3,3):
            for z in (-2,1.54):m.round(x,0,z,.15,2.93,OAK,.145,7)
        rice_sacks(m,0,1.19)
        screen(m,0,-3.41,35,2.34)
    else:raise ValueError(kind)
    return m

GATES.update(TOWN_GATES.values())
TIMBER.add('通远木门')

def inset(m,kind,x,z,child=None):
    if kind in north.KINDS:
        north.inset(m,kind,x,z)
        return
    for pts,c,t in (child or site(kind)).faces:
        m.faces.append(([(a+x,h,b+z) for a,h,b in pts],c,t))
    m.enclosure(x,z,13.78,10.36)

def gate(m,style,h):
    # The abutments carry the towers. Keep the two roads and ramp toes open.
    if style in ('红松运材廊','青石云栈','凤凰石隘'):
        for s in (-1,1):
            for t in (-1,1):
                for i in range(2):
                    a,b=s*(7+6*i),s*(13+6*i)
                    brace(m,(a,.21,t*2.7),(b,h-.86-i*1.93,t*2.7),.29,PINE)
                    brace(m,(b,.21,t*2.7),(a,h-.91,t*2.7),.32,OAK)
            if style=='青石云栈':
                m.box(9*s,h+3.74,0,.49,.36,7.87,PINE)
                for t in (-1,1):
                    m.round(9*s,h,3.13*t,.24,3.91,OAK,.2)
                    m.lamp(9*s,h+2.49,3.73*t)
            elif style=='红松运材廊':
                m.box(s*11,h+2.42,0,.43,.41,12.39,PINE)
                for u in (-.93,.93):
                    brace(m,(11*s+u,h+2.31,s*5.54),(11*s+u,h-2.73,s*5.54),.13,ROPE)
                for i in range(3):m.box(s*11,h-2.84+i*.42,s*5.54,6,.39,.46,OAK if i else BARK)
            elif s==1:
                for x in (7,12.7):
                    for z in (-3.2,3.2):m.round(x,h,z,.29,4.24,PINE,.21)
                m.roof(10,h+4.14,0,9.37,8.87,2.84,TILE)
            else:standard(m,-10,3.28,h,BLUE)
        return
    ruined=style in ('虎山水门','镇江残门')
    for s in (-1,1):
        x=10*s
        if ruined and s<0:
            for i in range(5):
                m.box(-6.8-i*1.48,h,-3.14,1.39,2.49-.47*i,.91,BRICK,1)
            brace(m,(-6.43,h+3.01,-3.13),(-13.8,h+.39,-3.27),.32,CHAR)
            continue
        if style in ('栅门关墙','通远木门'):
            for t in (-1,1):
                north.stakes(m,x,t*3.21,12,2.71,h)
                m.box(x,h+2.97,t*3.24,6,.29,.54,PINE)
            for u in (-1.95,1.95):m.box(x+u,h+2.98,0,.38,.35,7.18,BARK)
            shingles(m,x,0,h+3.38,6.48,8.25)
        else:
            for t in (-1,1):
                m.box(x,h,3.24*t,6,.68,.68,STONE,1)
                for u in (-2.49,0,2.49):
                    m.round(x+u,h+.61,3.26*t,.244,3.18,PINE,.21)
                m.box(x,h+3.36,t*3.26,6.48,.44,.58,WOOD,3)
            if style in ('连山城楼','摩天岭关'):
                shingles(m,x,0,h+3.78,7.42,8.39)
            else:
                m.roof(x,h+3.8,0,8.23,8.69,2.71,TILE,STONE)
            m.lamp(x-1.31,h+2.19,3.36)
        if not ruined:standard(m,6.45*s,-3.34,h,BLUE if s==1 else 0xbc8621)
    if style=='栅门关墙':
        inset(m,'驮马列',16,-16)
        inset(m,'木寨仓',-16,-16)

def precinct(p):
    m=Mesh()
    if p.bridge:m.bridge(0,-6,timber=p.name=='连山关')
    for s in (-1,1):
        if p.name=='镇江堡':
            north.damaged(m,s*19,-22,[3.7,4.1,3.6,1.72,.57,.61,1.7,2.08,3.6,4])
            m.block(s*19,-22,14.24,4.82)
        else:
            m.wall(20*s,-21,24)
            if p.name=='通远堡':
                north.stakes(m,19*s,-21,29,3.1,3.81)
            else:m.hall(20*s,-21,9,6,'fort',3.8)
            standard(m,s*9,-19,0,BLUE)
            m.block(9*s,-19,1,1)
        m.wall(33*s,-2,38,False)
    yards={'连山关':('石砌烽墩','木寨仓','旗帐院','驮马列','关垒','岭茶棚'),
           '通远堡':('木排场','运材橇','松籽棚','驮店','木寨仓','驮马列'),
           '凤凰城':('驮店','旗帐院','木寨仓','弓马院','墙砖窑','关垒'),
           '镇江堡':('火毁栅屋','空马面','江防楼','拒马隙','筏屋','晒网院')}
    for i,kind in enumerate(yards[p.name]):
        x,z=(-1 if i%2==0 else 1)*(21 if i<4 else 31),(-34,8,36)[i//2]
        if p.name=='连山关' and i in (2,3):
            x,z=(-16,6) if i==2 else (23,9)
        inset(m,kind,x,z,siege.wreck(p.name,kind,x,z))
    if p.name=='凤凰城':
        from .city_art import sacks
        sacks(m,-9,8)
        m.wall(18,17,15)
    elif p.name=='连山关':
        from .city_art import stable
        stable(m,9,7,Random('摩天岭'),3)
        from .liao_art import tower
        tower(m,-11,17)
        m.block(-11,17,5,5)
        m.palisade(-23,17,12)
        m.palisade(20,17,18)
    return m

def landing(m,x,z,tide,*,tied=True):
    # A split-log shelter on the upper bank. The tow lines span the last
    # strip of shingle, leaving the track end free to approach the water.
    for u in (46,53):
        for v in (102,106):
            m.round(x+u,-1,z+v,.24,5.44,PINE,.18)
            m.block(x+u,z+v,.58,.58)
    roof(m,x+49.5,z+104,4.21,9.5,5.7,2.25,REED)
    m.lamp(x+53,2.82,z+106.43)
    m.box(x+49.5,1.27,z+102,7.32,.26,.74,OAK,3)
    m.block(x+49.5,z+102,7.32,.74)
    # Landing head roughly parallel to the moored canopy boat.
    for i in range(12):
        t=i*.54-2.97
        u,v=72-2.87*cos(.47)-t*sin(.47),111-2.87*sin(.47)+t*cos(.47)
        m.quad(*[(x+u+a*cos(.47)-b*sin(.47),.37,z+v+a*sin(.47)+b*cos(.47))
                     for a,b in ((-1.,-.26),(-1.,.26),(.59,.26),(.59,-.26))],OAK,3)
        if i in (1,10):m.round(x+u,-1.92,z+v,.18,2.91,OAK,.156,8)
    for j in range(14):
        m.box(x+58.7+.74*j,1.15-j*.08,z+110,.76,.26,2.07,OAK,3)
    for u,v in ((59,108),(54,117)):
        m.round(x+u,-1.34,z+v,.45,3.63,BARK,.38)
        m.block(x+u,z+v,.92,.92)
        for j in range(4):m.round(x+u,1.67+j*.118,z+v,.44,.09,ROPE,.44)
        bow=u==59
        p=(x+u,1.86,z+v)
        q=(x+(74.85 if bow else 69.54),tide+(1.68 if bow else 1.62),z+(105.49 if bow else 115.93))
        mid=((p[0]+q[0])*.5,1.14,(p[2]+q[2])*.5)
        if tied:
            brace(m,p,mid,.118,ROPE)
            brace(m,mid,q,.118,ROPE)
    for j in range(3):m.round(x+59,2.27+j*1.12,z+108,.11,1.14,OAK,.1)
    m.box(x+58,5.43,z+108,2.67,.11,.15,OAK)
    m.box(x+57.29,3.58,z+108,1.03,1.9,.13,0x42536d,7)
    m.box(x+57.29,3.84,z+108,1.05,.17,.16,CREAM,7)
