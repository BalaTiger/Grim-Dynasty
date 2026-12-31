"""蓟镇灰砖边墙、沿山栗园及滦河船户。局部模型共用 14 × 10.5 的地基。"""
from math import sin,cos,pi
from . import xifeng as route, liaonan_art as port, youtun_art as dock
from .models import Mesh,TILE,WOOD,VERMILION,STONE,BRICK,GOLD
from .liao_art import standard,brace,roof,ROPE,CHAR,REED,PINE,OAK
from .beilu_art import parapet,LIME,INK,RUST

FORTS=set('五眼敌台 谎城障墙 叠垛马面 旗鼓台'.split())
FARMS={'栗花石院','卵石渔院','栗箩行','柳篱菜畦','石墙村舍','滩柳埠'}
KINDS=FORTS|FARMS|set('城砖窑 蓟镇营房 山门钟亭 楔石架 纤绳架 放排棚 柳荫渡亭'.split())
GATES={name for rows in route.SPANS.values() for name,*_ in rows}

def embrasures(m,y,z):
    # Five openings with stone sills and shallow stepped arches.
    m.box(0,y,z,11,.95,.72,BRICK,1)
    for i in range(6):
        m.box((i-2.5)*2,y+.95,z,1,2.52,.72,BRICK,1)
    for i in range(-2,3):
        for j in (-1,0,1):
            m.box(i*2+j*.34,y+2.7-.2*abs(j),z,.35,.78+.2*abs(j),.75,BRICK,1)
        m.box(i*2,y+.85,z,1.17,.16,1,LIME,1)

def fort(m,kind):
    if kind=='谎城障墙':
        # An empty screen wall along a false approach, backed by timber rakers.
        for i in range(-4,5):
            x=i*1.43
            h=5.5+.42*(4-abs(i))
            m.box(x,0,-2,1.45,h,1.56,BRICK,1)
            m.box(x,h,-2,1.51,.22,1.73,STONE,1)
            m.box(x,h+.22,-2,.94,1.1,.97,BRICK,1)
            if i%2==0:brace(m,(x,.16,3.76),(x,h-1,-1.56),.34,PINE)
            if i%2:m.box(x,h-2,-2.79,.41,.92,.13,INK)
        standard(m,-4.36,.44,1.12,RUST)
        return
    height=2.6 if kind=='旗鼓台' else 5.4
    for i in range(6):
        m.box(0,i*height/6,0,12.7-i*.24,height/6+.01,9.7-i*.24,STONE if i<2 else BRICK,1)
    m.box(0,height,0,12.1,.33,9.18,LIME,1)
    y=height+.33
    if kind=='五眼敌台':
        for t in (-1,1):
            embrasures(m,y,t*3.78)
            m.box(t*5.17,y,0,.69,3.46,7.1,BRICK,1)
            for z in (-2,0,2):m.box(t*5.53,y+1.1,z,.08,1.44,.82,CHAR)
        y+=3.46
        m.box(0,y,0,11.83,.4,8.75,STONE,1)
        parapet(m,0,y+.4,0,11.72,8.72)
        m.box(0,y+.4,0,5.74,2.69,4.38,BRICK,1)
        m.roof(0,y+3.09,0,7.8,6.04,2.23)
        standard(m,-4.09,2.16,y+.4,VERMILION,True)
    elif kind=='叠垛马面':
        parapet(m,0,y,0,11.95,9.04)
        for i in range(3):
            m.box(0,y+i*.63,-1.41,8.97-i*.31,.65,4.56,BRICK,1)
        parapet(m,0,y+1.94,-1.41,8.37,4.5)
        standard(m,3.7,2.27,y,VERMILION)
    else:
        for x in (-4.64,4.64):standard(m,x,-1.3,y,VERMILION)
        for x in (-2.3,2.3):
            for z in (-2.,2.):m.round(x,y,z,.24,4.16,RUST,.22)
        m.roof(0,y+4.14,0,7.16,6.1,2.07)
        m.round(0,y,-.2,1.82,.41,OAK,1.82)
        m.round(0,y+.4,-.2,1.5,1.31,RUST,1.74,12)
        m.round(0,y+1.71,-.2,1.74,.36,LIME,1.53,12)
        for t in (-1,1):brace(m,(t*.21,y+2.17,0),(t*1.64,y+2.21,1.56),.13,WOOD)

def chestnut(m,x,h,z,size,angle):
    m.round(x,h-.34,z,.47*size,3.77*size+.34,PINE,.26*size,7)
    for i in range(6):
        a=i*2.4+angle
        u,v=x+cos(a)*2.48*size,z+sin(a)*2.48*size
        y=h+(4.38+i*.35)*size
        brace(m,(x,h+2.36*size,z),(u,y,v),.24*size,WOOD)
        c=(0x53692d,0x627839,0x718138,0x849448)[i%4]
        m.round(u,y-.48*size,v,2.55*size,1.99*size,c,1.64*size,7,phase=a)
        for t in (-1,1):
            m.round(u+t*.91*size,y+1.42*size,v,.82*size,.58*size,0xd2c774,.19*size,6,.46)
    m.round(x,h+6*size,z,2.72*size,1.9*size,0x819040,1.33*size)

def basket(m,x,z):
    m.round(x,0,z,.66,1.17,0x956235,.88,9)
    for j in range(3):m.round(x,.21+.41*j,z,.77+j*.084,.096,ROPE,.77+j*.084,9)
    for j in range(7):
        m.round(x+.51*cos(j*2.4),1.12,z+.51*sin(j*2.4),.27,.37,0x773b19,.16,6)

def house(m,kind):
    barracks=kind=='蓟镇营房'
    fish=kind=='卵石渔院'
    for i in range(3):
        m.box(0,i*.34,-1.5,11,.34,5.73,STONE if i%2 else BRICK,1)
    m.box(0,1,-1.5,10.4,3.26,5.52,LIME if not barracks else BRICK,1)
    for i in range(-2,3):
        x=i*2.06
        m.box(x,1 if i==0 else 1.99,1.31,1.68,2.83 if i==0 else 1.31,.17,WOOD if not i else INK)
        if i:
            for j in range(-2,3):m.box(x+j*.31,1.97,1.43,.08,1.34,.13,OAK)
    for t in (-1,1):
        m.box(t*5.31,0,2.89,.53,1.04,3.36,STONE,1)
        m.round(t*4.82,1,1.65,.18,3.38,RUST if barracks else PINE,.16)
    for i in range(3):m.box(0,i*.34,2.45-i*.39,2.41,.35,.86,STONE,1)
    if fish:
        roof(m,0,-1.52,4.23,12.31,7.08,2,REED)
        port.net(m,-3.36,3.89,3.32)
        port.coil(m,3.27,.1,3.63,1.06)
    else:
        m.roof(0,4.34,-1.41,12.43,6.88,2.42,TILE if barracks else 0x505a56)
        if barracks:
            standard(m,4.97,3.97,0,VERMILION)
            for j in range(6):
                brace(m,(-4.83+j*.54,.2,4),(-4.59+j*.54,3.45,3.46),.13,PINE)
        else:
            chestnut(m,-4.23,.11,2.66,.5,.81)
            for x in (2.3,4.2):basket(m,x,3.28)

def pavilion(m,kind):
    market=kind=='栗箩行'
    temple=kind=='山门钟亭'
    w=4.75 if market else 3.52
    m.box(0,0,-.32,2*w+1.36,.56,6.25,STONE,1)
    for t in (-1,1):
        for z in (-2.61,2.04):
            m.round(t*w,.54,z,.27,4.72,RUST if temple else WOOD,.22)
            for k in (-1,1):brace(m,(t*w,3.92,z),(t*w+k,5.08,z),.17,OAK)
        m.box(0,4.98,t*2.32-.31,2*w+1.97,.34,.33,PINE)
    if market:
        roof(m,0,-.32,5.24,12.74,7.5,1.68,0xae6944)
        m.box(0,.55,0,7.3,1.16,2.24,OAK,3)
        for x in (-3.96,-1.92,1.96,3.96):basket(m,x,3.85)
        for i in range(4):m.round(-2.63+i*1.74,1.71,0,.63,.46,0x994b21,.26,8)
    else:
        m.roof(0,5.3,-.31,10.6,7.63,2.76,TILE,RUST if temple else STONE)
        if temple:
            m.round(0,4.11,0,.16,1.3,CHAR,.16)
            m.round(0,2.1,0,1.51,2.2,0x866637,.81,12)
            m.round(0,1.87,0,1.68,.31,GOLD,1.51,12)
            for x in (-3.52,3.52):m.lamp(x,3.83,2.62)
        else:
            m.box(0,.56,-2,7.22,.77,1,WOOD,3)
            for x in (-2.33,2.33):port.coil(m,x,.06,3.99,.98)
            m.box(0,3.9,2.48,4.28,1.08,.17,RUST)
            m.lamp(0,2.95,2.61)

def workshop(m,kind):
    if kind=='城砖窑':
        for i in range(6):
            m.round(-1.73,.98*i,-.51,4.41-i*.48,1,BRICK if i%2 else 0x975940,3.97-i*.48,12)
        m.round(-1.73,5.88,-.51,1.12,2.89,BRICK,.85,8)
        m.box(-1.73,0,3.23,2.71,2.25,1.34,CHAR)
        m.round(-1.73,.07,3.94,.98,.78,0xea9535,.29,8,.61)
        for i in range(6):
            for j in range(3):m.box(4.28,i*.34,j*1.82-1.36,3.6,.32,1.77,0x996143 if (i+j)%2 else BRICK,1)
    elif kind=='楔石架':
        for t in (-1,1):
            for z in (-3.62,3.62):brace(m,(t*4.39,0,z),(t*4.39,6.1,0),.45,OAK)
        m.box(0,5.82,0,11.22,.53,.48,PINE)
        for x in (-1.72,1.72):
            brace(m,(x,6,0),(x,1.27,0),.15,ROPE)
            m.box(x,1.21,0,.22,1.49,2.63,CHAR)
        m.box(0,1.29,0,5.87,1.32,2.43,STONE,1)
        for i in range(4):m.box(-2.31+i*1.56,0,-3.41,1.52,1.26+.31*i,2.03,BRICK,1)
    elif kind=='纤绳架':
        for x in (-4.36,4.36):
            for z in (-2,2):m.round(x,0,z,.27,3.87,WOOD,.25)
            m.box(x,3.51,0,.37,.44,5.78,PINE)
        for i in range(8):
            z=(i-3.5)*.57
            for t in (-1,1):brace(m,(t*4.43,3.98,z),(0,2.8-.21*sin(i),z),.21,ROPE)
        for x in (-3,0,3):port.coil(m,x,.06,3.59,1.28)
    else:
        roof(m,0,-2.18,3.72,12.66,5.45,1.47,REED)
        for x in (-5.31,5.31):
            for z in (-4.21,-.1):m.round(x,0,z,.21,3.82,WOOD,.16)
        for i in range(10):
            z=4.11-.72*i
            brace(m,(-5.77,.41,z),(5.97-.5*sin(i),.41,z),.7,OAK if i%2 else WOOD)
        for x in (-4.63,-1.91,2.33,4.86):m.box(x,.74,.89,.23,.22,7.67,ROPE)
        port.coil(m,3.12,.99,2.81,1.11)

def riverside(m,kind):
    if kind=='滩柳埠':
        from .haizhou_art import willow
        willow(m,-2.73,.3,-.53,.77,14)
        willow(m,2.88,.3,.83,.69,7)
        for i in range(5):
            m.box(-4+i*2,0,4.09,1.98,.44,.98,STONE,1)
            if i%2==0:m.round(-4+i*2,.38,4.09,.22,1.17,PINE,.2)
        port.coil(m,.41,.09,2.37,.82)
    elif kind=='柳篱菜畦':
        for row in range(5):
            z=-3.21+row*1.62
            m.box(0,0,z,11.27,.27,1.28,0x68482c,5)
            for col in range(8):
                x=-4.87+col*1.39
                m.round(x,.26,z,.39,.63,(0x657c34,0x547134)[row%2],.62,6)
                m.round(x,.74,z,.47,.42,0xa5ae57,.25,5)
        for i in range(17):m.round(i*.74-5.92,0,-4.45,.12,1.81,OAK,.07,5)
        for y in (.62,1.18):m.box(0,y,-4.39,12.84,.23,.17,ROPE)
    else:
        m.box(-1.53,0,-1.47,8.12,3.88,5.45,0xbbab8f,1)
        m.roof(-1.53,3.94,-1.47,10.02,6.76,2.37,0x59594e)
        m.box(1.33,4,-2.8,1,2.61,.97,BRICK,1)
        m.box(1.33,6.53,-2.8,1.26,.26,1.23,STONE,1)
        m.box(-3.13,0,1.29,1.77,3.09,.21,WOOD,3)
        m.box(.35,1.32,1.29,2.27,1.52,.19,INK)
        for i in range(5):m.box(-.55+i*.46,1.34,1.41,.08,1.51,.11,OAK)
        for row in range(3):
            for i in range(7):
                m.box(5.91,.49*row,i*1.27-3.92+.43*(row%2),.83,.47,1.21,
                      (STONE,BRICK,0x897967)[(i+row)%3],1)
        for i in range(6):
            m.box(i*1.27-.92,0,4.5,1.24,.82,.72,STONE,1)
        basket(m,4.12,1.38)
        basket(m,4.12,-.57)

def site(kind):
    m=Mesh()
    if kind in FORTS:fort(m,kind)
    elif kind in ('栗花石院','卵石渔院','蓟镇营房'):house(m,kind)
    elif kind in ('山门钟亭','柳荫渡亭','栗箩行'):pavilion(m,kind)
    elif kind in ('柳篱菜畦','石墙村舍','滩柳埠'):riverside(m,kind)
    else:workshop(m,kind)
    m.block(0,0,14,10.5)
    return m

def gate(m,style,h):
    # Every post and rail sits outside the central lane of the upper deck.
    if style=='喜峰券关':
        for t in (-1,1):
            embrasures(m,h,3.13*t)
            for sign in (-1,1):
                for j in range(4):
                    m.box(sign*(6.44+2.08*j),h+1.1,t*3.12,1.1,.93,.66,BRICK,1)
                standard(m,sign*10.79,t*3.14,h,VERMILION,True)
            m.box(0,h-.93,t*3.53,4.98,1.27,.31,RUST)
            for j in (-1,0,1):m.box(j*1.29,h-.73,t*3.7,.69,.84,.08,GOLD)
        m.box(0,h+3.47,0,11.85,.32,7.57,STONE,1)
        m.roof(0,h+3.98,0,14.83,9.34,2.56)
        m.box(0,h+5.47,0,7.87,2.78,4.39,BRICK,1)
        for t in (-1,1):
            for j in (-1,0,1):m.box(j*2.47,h+6.22,t*2.21,1.31,1.41,.15,INK)
        m.roof(0,h+8.25,0,10.36,6.49,2.79)
    elif style=='三屯营门':
        for x in (-8.7,8.7):
            for z in (-3.12,3.12):
                m.box(x,h,z,6.67,3.82,.73,BRICK,1)
                for j in (-1,0,1):m.box(x+j*1.77,h+1.64,z*1.12,.76,1.54,.12,INK)
            m.roof(x,h+3.89,0,8.92,8.51,2.79)
            standard(m,x*.54,3.17,h,VERMILION)
        for t in (-1,1):
            m.box(0,h+3.08,t*3.11,11.27,.55,.58,RUST)
            for x in (-3,3):m.lamp(x,h+2.17,t*3.64)
    elif style=='漆河堰廊':
        for t in (-1,1):
            for x in range(-12,13,4):
                m.round(x,h,t*3.09,.24,4.02,WOOD,.19)
                if x%8==0:m.lamp(x,h+2.89,t*3.49)
            m.box(0,h+3.78,t*3.09,26.27,.37,.4,OAK)
        roof(m,0,0,h+4.13,26.72,8.71,2.11,REED)
        m.roof(0,h+5.02,0,9.47,9.9,2.84)
    elif style=='鹰嘴栈':
        for t in (-1,1):
            for j in range(6):
                x=2.16+1.86*j
                brace(m,(t*x,h+1.21,-3),(t*x,h+4.5,-3.68),.23,PINE)
                brace(m,(t*x,h+4.5,-3.68),(t*x,h+4.16,1.2),.24,OAK)
        roof(m,0,-1.39,h+4.3,24.5,5.65,1.27,0x665037)
    else:
        for t in (-1,1):
            for x in (-10,-5,0,5,10):
                m.round(x,h,3.09*t,.33,1.88,STONE,.26)
                m.round(x,h+1.88,3.09*t,.38,.52,LIME,.17)
            for x in (-9,9):
                brace(m,(x,h,3.07*t),(x,h+4.73,3.07*t),.34,OAK)
                brace(m,(x,h+2.43,3.07*t),(x*.78,h+4.55,3.07*t),.26,WOOD)
        for x in (-9,9):m.box(x,h+4.57,0,.36,.44,8.24,PINE)
        m.box(0,h+5,0,20.4,.48,.46,WOOD)

def wall(m,ground):
    # Continue the two sides of the fighting platform up the actual slopes.
    # The last arc is open where the two patrol roads meet the wall.
    r=route.axes()[route.PASS]
    for sign,stop in ((-1,129),(1,92)):
        for v in range(39,stop,2):
            def pt(d,u,y):
                x,z=r.point((224+u)/r.length,(v+d)*sign)
                return x,ground(x,z)+y,z
            for side in (-1,1):
                u=side*4.68
                for low,high,c in ((-2.2,.78,BRICK),(.78,1.02,STONE)):
                    m.quad(pt(0,u,low),pt(2,u,low),pt(2,u,high),pt(0,u,high),c,1)
                brace(m,pt(0,u,.85),pt(2,u,.85),.65,STONE)
                x,y,z=pt(1,u,0)
                m.block(x,z,1.45,1.45)
                if side<0:
                    brace(m,pt(.12,u,1.44),pt(1.33,u,1.44),.95,BRICK)
                    brace(m,pt(.12,u,1.99),pt(1.33,u,1.99),.19,LIME)
                if v%28==11 and side>0:standard(m,x,z,y+.83,VERMILION,True)

def lighter(slot):
    # Local +X points towards the pontoon. Only the hull, ribs and canvas
    # travel with the boat. Mooring lines are fitted after landing.
    m=Mesh()
    shade=REED if slot==1 else 0x955136
    for side in (-1,1):
        def rib(i):
            return i*2,1.46+.046*i*i,side*(2.08-.111*i*i)
        for i in range(-4,4):
            p,q=rib(i),rib(i+1)
            m.quad(p,q,((i+1)*1.87,-1,side),(i*1.87,-1,side),WOOD,3)
            m.quad(p,q,((i+1)*2,1.41,0),(i*2,1.41,0),OAK,3)
            brace(m,p,q,.16,ROPE)
        for d in (-2.11,2.11):brace(m,(3*side,1.42,d),(3*side,3.61,d),.18,PINE)
        for i in range(4):
            def canopy(t,j):return 3.76*t,3.52+1.48*sin(j*pi/8),side*2.6*cos(j*pi/8)
            m.quad(canopy(1,i),canopy(1,i+1),canopy(-1,i+1),canopy(-1,i),shade,3)
            brace(m,canopy(1,i),canopy(-1,i),.1,ROPE)
    return m

MOORING=21.5

def ferries():
    a,b,v=route.PONTOON
    return (a+18,b-18)

def ferry(m,omit=None):
    r=route.axes()[route.RIVER]
    a,b,v=route.PONTOON
    dock.pontoon(m,r,route.PONTOON,VERMILION)
    def pt(s,d,h):
        x,z=r.point(s/r.length,v+d)
        return x,h,z
    # Anchors, paired bank lights and a small covered lighter tied upstream.
    for s in (a+2,b-2):
        for d in (-7,7):
            x,y,z=pt(s,d,1.2)
            m.round(x,y,z,.34,5.37,PINE,.26)
            m.lamp(x,5.86,z)
    for i in range(12):
        def cable(j):return pt(a+2+(b-a-4)*j/12,7,6.03-2.46*sin(j*pi/12))
        brace(m,cable(i),cable(i+1),.15,ROPE)
    # Two boats on the upstream side. Keep the bridge boats in place.
    for slot,s in enumerate(ferries(),1):
        side=1 if slot==1 else -1
        for i in range(23):
            d=6.6+i*.62
            l,right=s+side*3.13,s+side*4.77
            m.quad(pt(l,d,1.59),pt(right,d,1.59),pt(right,d+.59,1.59),pt(l,d+.59,1.59),OAK,3)
        for j in (3.31,4.5):
            brace(m,pt(s+side*j,6.55,1.44),pt(s+side*j,20.83,1.44),.24,PINE)
            for d in (12.22,20.38):
                x,y,z=pt(s+side*j,d,-3.21)
                m.round(x,y,z,.13,5.5,PINE,.12)
        if slot==omit:continue
        for pts,col,mat in lighter(slot).faces:
            m.faces.append(([pt(s+u,MOORING-t,h) for t,h,u in pts],col,mat))
        for k in (-1,1):brace(m,pt(s+k,MOORING-6,1.95),pt(s+3*k,6.48,2.42),.14,ROPE)
