"""Original low-poly stores, salterns, pole fisheries and ferry works."""
from math import sin,cos,pi
from .models import Mesh,TILE,STONE,WOOD,BRICK,VERMILION,GOLD,WHITE
from .liao_art import OAK,ROPE,PINE,BLUE,CREAM,REED,CHAR,brace,standard,roof
from . import liaobei_art as nb, liaonan_art as port, youtun as route, siege
from . import textiles

SALT=0xf3eee1
STRAW=0xdcb86c
MUD=0x93704f
IRON=0x393738
AZURE=0x599590
TOWN_GATES={'右屯':'右屯卫仓门'}
GATES=set(TOWN_GATES.values())|{name for rows in route.SPANS.values() for name,*_ in rows}
TIMBER={'黑林运粮廊','苇荡高栈','牛庄吊粮架'}
FORTS=set('仓城马面 红旗水垒 炊烟墩 黑木望台 海堤炮座'.split())
FARMS=set('粟垄 卤池 淋灰台 覆草盐坨 苇捆场'.split())
KINDS=FORTS|FARMS|set('覆瓦廒房 囤粮垛 粮篓车 盐篓车 翻粮车 粮斛行 踏碓房 高脚粮栈 焚廒 灶户厅 煮卤棚 私盐篷 斗门 罾棚 残桅 芦哨 苇棚 织席院 绞关棚 缆桩埠'.split())

def basket(m,x,y,z,r,salt=False):
    m.round(x,y,z,r*.87,r*1.47,OAK,r,10)
    for j in range(4):
        a=r*(.91+.044*j)
        m.round(x,y+r*(.13+j*.42),z,a,r*.092,ROPE,a,10)
    m.round(x,y+r*1.47,z,r*.94,r*.36,SALT if salt else GOLD,.19*r,10)

def bin_hut(m,x,z,r,h):
    m.round(x,0,z,r,.51,STONE,r,12)
    m.round(x,.5,z,r*.94,h,STRAW,r,16)
    for j in range(16):
        u,v=cos(j*pi/8)*r,sin(j*pi/8)*r
        m.round(x+u,.37,z+v,.102,h+.28,OAK,.092,5)
    for j in range(4):m.round(x,.57+h*j/4,z,r+.08,.14,WOOD,r+.08,16)
    m.round(x,h+.5,z,r*1.22,1.88,REED,.21,16)
    for i in range(8):
        a=i*pi/4
        brace(m,(x,h+2.5,z),(x+r*1.22*cos(a),h+.49,z+r*1.22*sin(a)),.11,ROPE)
    m.box(x,1.14,z+r,.97,1.56,.16,PINE,3)

def granary(m,kind):
    stilts=kind=='高脚粮栈'
    office=kind=='灶户厅'
    floor=2.14 if stilts else .71
    if not stilts:m.box(0,0,-.63,11.94,floor,7.12,BRICK,1)
    for u in (-5,-2.5,0,2.5,5):
        for v in (-3.44,2.23):
            m.round(u,0,v,.38,.45,STONE,.36)
            m.round(u,.4,v,.24,floor+4.05,PINE if stilts else VERMILION,.19)
            if stilts and u<5:
                brace(m,(u,.41,v),(u+2.5,floor,v),.21,OAK)
    m.box(0,floor-.15,-.62,11.7,.27,6.89,WOOD,3)
    m.box(0,floor,-.91,10.23,4.01,5.81,0xb67342 if stilts else 0xbda27e,3 if stilts else 1)
    for u in (-3.74,-1.24,1.24,3.74):
        m.box(u,floor+.3,2.09,2.15,2.78,.17,0x733f27,3)
        for j in range(6):m.box(u-.81+j*.32,floor+2.08,2.21,.159,.73,.13,CHAR)
        for y in (.58,1.61):m.box(u,floor+y,2.21,2.23,.11,.14,PINE)
        if not office:m.box(u,floor+1.05,2.26,.23,.76,.08,WHITE)
    m.roof(0,floor+4.26,-.6,12.69,8.15,2.89,TILE if not stilts else 0x76533a)
    m.box(0,floor+3.15,2.44,4.36,.89,.22,0x34464a)
    for u in (-1,0,1):m.box(u*.94,floor+3.29,2.57,.48,.57,.11,GOLD)
    for j in range(6):m.box(0,0,4.88-.326*j,3.8,(j+1)*floor/6,.36,OAK if stilts else STONE)
    for s in (-1,1):
        if office:m.lamp(s*4.9,3.62,2.62)
        else:basket(m,s*3.75,0,3.82,.89)

def awning(m,x,z,w,d,h,cloth=REED):
    for s in (-1,1):
        for t in (-1,1):
            m.round(x+s*(w*.5-.69),0,z+t*(d*.5-.62),.21,h+.22,PINE,.15)
    roof(m,x,z,h,w,d,h*.38,cloth,canvas=cloth in (0x835432,0x92714c))

def cart(m,kind):
    lost=kind=='翻粮车'
    salt=kind=='盐篓车'
    def p(x,y,z):
        return x-1.7,(.45*y-.89*z+2.52 if lost else y),(.89*y+.45*z-1.6 if lost else z)
    for t in (-1,1):
        def rim(i):return p(1.44*cos(i*pi/8),1.52+1.44*sin(i*pi/8),t*2.16)
        for i in range(16):
            brace(m,rim(i),rim(i+1),.213,PINE)
            brace(m,rim(i),p(0,1.52,t*2.16),.11,OAK)
        brace(m,p(-3,1.64,t*1.55),p(7.3,.19,t*.83),.22,OAK)
    for i in range(13):brace(m,p(i*.51-3.06,1.71,-1.84),p(i*.51-3.06,1.71,1.84),.51,OAK)
    for t in (-1,1):
        for j in range(3):
            u,v=j*2.06-3.84,t*.89
            if lost:u,v=1.18+j*2.06,t*2.82+.35*sin(j)
            basket(m,u,0 if lost else 1.96,v,.8,salt)
    if lost:
        for i in range(22):m.round(1.4+.18*i,.012,2*sin(i*1.6),.3,.15,GOLD,.17,5)

def saltwork(m,kind):
    if kind=='煮卤棚':
        awning(m,0,-1.25,12.8,6.81,4.95,0x835432)
        m.box(0,0,-.49,9.51,1.45,4.56,0x894833,1)
        for x in (-2.39,2.39):
            m.box(x,.16,1.87,1.97,.92,.18,CHAR)
            m.box(x,.19,2.,1.44,.41,.08,0xef6828)
            m.round(x,1.35,-.4,1.68,.67,IRON,2.26,12)
            m.round(x,2.02,-.4,2.06,.06,0x9fc2ac,2.06,12)
            m.round(x,2.07,-.4,1.53,.045,SALT,1.37,12)
        m.box(-4.08,0,-3.47,1.33,7.73,1.33,BRICK,1)
        m.box(-4.08,7.58,-3.47,1.67,.37,1.67,CHAR)
        for j in range(6):m.box(2.44,.14+.27*(j//2),3.4+.38*(j%2),4.9,.31,.32,OAK)
        basket(m,-4.21,0,3.34,1.06,True)
    elif kind=='覆草盐坨':
        for i,(x,z,r) in enumerate(((-3.42,-1.45,2.96),(2.61,-1.37,3.46),(-.56,2.35,2.76))):
            m.round(x,.03,z,r,r*1.03,SALT,.37*r,9,.79)
            if i!=2:
                m.round(x,r*.41,z,r*.86,.73*r,REED,r*.41,10,.79)
                for j in range(4):
                    u,v=cos(j*pi/4)*.84*r,sin(j*pi/4)*.69*r
                    for s in (-1,1):brace(m,(x,r*1.23,z),(x+s*u,.02,z+s*v),.123,OAK)
        for i in range(3):basket(m,4.65-i*.91,0,3.34,.49,True)
    else:
        for j in range(2):
            for i in range(3):
                x,z=(i-1)*4.24,(j-.5)*4.8
                m.box(x,.01,z,4.24,.42,4.8,MUD)
                m.box(x,.42,z,3.77,.06,4.26,(0x75bcb3,0xb6d9cc,0xdfdfcf)[i] if kind=='卤池' else 0x5f5747)
                if kind=='淋灰台':
                    for u in range(-2,3):m.box(x+.71*u,.49,z,.39,.27,4.06,0xa18b71)
                else:
                    for k in range(5):m.box(x+sin(3*k),.49,z+k*.68-1.45,1.2,.06,.13,WHITE)
        if kind=='淋灰台':
            for x in (-4,4):
                m.box(x,0,0,.43,3.2,.43,PINE)
                brace(m,(x,2.3,-3.94),(x,3.6,3.94),.19,OAK)
                brace(m,(x,2.3,-3.94),(x,1,-3.94),.073,ROPE)
                basket(m,x,.23,-3.94,.51)
        m.box(0,.49,0,13,.34,.36,OAK,3)

def fort(m,kind):
    if kind in ('红旗水垒','黑木望台','芦哨'):
        jin=kind=='黑木望台'
        hut=kind=='芦哨'
        for t in (-1,1):
            for s in (-1,1):
                x,z=s*2.26,t*2.09
                m.round(x,0,z,.29,9.1,PINE,.21)
                brace(m,(x,.31,z),(-x,5.47,z),.27,OAK)
                brace(m,(x,.31,z),(x,5.47,-z),.27,OAK)
                m.box(x,5.34,0,.37,1.42,4.45,OAK)
            if jin:nb.stakes(m,t*4.56,2.85,8)
            if kind=='红旗水垒':
                m.box(t*4.54,0,2.5,3.57,1.7,.93,BRICK,1)
                for i in (-1,0,1):m.box(t*4.54+i*1.22,1.66,2.5,.75,.84,1.02,BRICK,1)
            m.box(0,5.72,t*2.11,4.6,1,.38,OAK)
        m.box(0,5.05,0,5.69,.48,5.29,WOOD,3)
        if kind=='红旗水垒':m.roof(0,8.86,0,7,6.67,2.34,TILE)
        else:roof(m,0,0,8.86,6.74,6.71,1.94,WOOD if jin else REED)
        if not hut:standard(m,-4.98,.57,0,BLUE if jin else VERMILION)
        for i in range(8):m.box(2.51,.41+i*.63,4.02-i*.23,1.18,.14,.33,ROPE)
    elif kind=='炊烟墩':
        for i in range(5):m.round(0,i*1.43,0,4.8-.39*i,1.5,BRICK,4.5-.39*i,8,.86)
        for i in range(10):
            a=i*pi/5
            m.box(3*cos(a),7,2.32*sin(a),1.04,1.27,1.09,STONE)
            brace(m,(1.55*cos(a),7,1.55*sin(a)),(cos(a+.8),9.44,sin(a+.8)),.5,CHAR)
        m.round(0,7,0,1.49,2.11,0xda6228,.31)
    else:
        cannon=kind=='海堤炮座'
        y=1.39 if cannon else 4.92
        m.box(0,0,0,11.97,y,7.93,BRICK,1)
        m.box(0,y,0,12.33,.3,8.45,STONE)
        for s in (-1,1):
            m.box(5.75*s,y,0,.92,1.44,7.87,BRICK,1)
            if cannon:
                m.box(s*2.78,y+.29,.22,2.18,1.2,3.16,OAK,3)
                brace(m,(s*2.78,y+1.28,-1.73),(s*2.78,y+2.09,4.8),1.19,IRON)
                for v in (1.,3.6):m.box(s*2.78,y+1.29+v*.13,v,1.32,1.32,.21,0x8a6c38)
            else:standard(m,s*4.87,0,y,VERMILION,True)
        for j in range(-3,4):
            if cannon and abs(j) in (1,2):continue
            m.box(j*1.66,y+.27,3.61,1.13,1.73,1,BRICK,1)

def site(kind):
    m=Mesh()
    if kind in FORTS or kind=='芦哨':fort(m,kind)
    elif kind in ('覆瓦廒房','高脚粮栈','灶户厅'):granary(m,kind)
    elif kind in ('粮篓车','盐篓车','翻粮车'):cart(m,kind)
    elif kind in ('卤池','覆草盐坨','煮卤棚','淋灰台'):saltwork(m,kind)
    elif kind=='囤粮垛':
        bin_hut(m,-3.2,-1.38,2.55,4.31)
        bin_hut(m,3.2,-1.38,2.55,4.31)
        for i in range(6):basket(m,i*1.61-4.17,0,3.18,.75)
    elif kind=='粟垄':
        for i in range(7):
            x=i*1.81-5.41
            m.box(x,0,0,1.06,.18,10.25,0x775330)
            for j in range(8):nb.harvest(m,x,.14,j*1.18-4.19,1.69+.28*sin(i+j),i*17+j)
    elif kind=='焚廒':
        m.box(0,0,0,12,.61,8.56,0x4c4640,1)
        for s in (-1,1):
            m.box(s*5.6,.53,0,.86,3.45,8.48,BRICK,1)
            brace(m,(5.34*s,4,s*2.69),(s*.3,.69,-s*1.18),.52,CHAR)
            for i in range(4):
                x=s*(.78+i*1.32)
                m.box(x,.61,-3.66,1.34,1.2+i*.68,.69,BRICK,1)
                m.round(x,.61,1.81,1.14,1.1+.24*i,0x473129,.92)
        for j in range(9):m.round(j*.84-3,.66,2*sin(j*2.2),.69,.34,0x282420,.55,7)
    elif kind=='残桅':
        for j in range(6):
            x=j*1.73-4.41
            for t in (-1,1):
                brace(m,(x,.04,0),(x+.36,1.55+.71*cos(j),t*2.6),.39,PINE)
                m.box(x,.23,t*1.59,1.82,.58,1.49,OAK)
        brace(m,(-4,.43,0),(.24,7.8,-1.85),.5,CHAR)
        brace(m,(.24,7.8,-1.85),(4.37,.54,2.4),.07,ROPE)
        m.quad((.31,7.53,-1.87),(3.8,2.62,1.14),(1.91,3.4,.84),(-1.8,4.01,-1.02),0xb9a680,textiles.SAIL)
    elif kind in ('斗门','缆桩埠','绞关棚'):
        for j in range(14):m.box(j*.91-5.91,0,0,.88,.49,8.95,OAK if j%3 else WOOD,3)
        for s in (-1,1):
            for t in (-1,1):
                x,z=s*5.34,t*3.81
                m.round(x,.03,z,.53,2.12,PINE,.48)
                for i in range(3):m.round(x,1.19+i*.16,z,.56,.13,ROPE,.56)
        if kind=='斗门':
            m.box(0,2.05,0,6.56,2.7,.46,OAK,3)
            m.box(0,5.39,0,8.61,.46,.56,PINE)
            for s in (-1,1):
                m.box(s*3.51,0,0,.54,6,.76,PINE)
                brace(m,(s*2.32,2.34,.29),(s*2.32,5.66,.29),.15,ROPE)
        elif kind=='绞关棚':
            awning(m,0,-.27,8.1,6.21,4.04)
            nb.hoist(m,0,.23)
        else:
            for x in (-3.16,0,2.77):
                port.coil(m,x,.53,1.02,.87)
                basket(m,x,.48,-2.06,1.06)
    elif kind=='罾棚':
        awning(m,-3.85,-1.51,5.23,5.37,3.11)
        nb.hoist(m,-3,-.17)
        m.round(.27,0,0,.19,5.6,PINE,.15)
        brace(m,(-2.32,1.81,0),(3.21,6.28,0),.23,OAK)
        for i in range(15):
            a=i*.36-2.51
            for j in range(6):
                def p(u,v):return 3.22+u,.91+.14*(u*u+v*v),v
                b=j*.86-2.58
                brace(m,p(a,b),p(a,b+.86),.042,CREAM)
                brace(m,p(b,a),p(b+.86,a),.042,CREAM)
        for i in (-2.59,2.59):
            for j in (-2.59,2.59):brace(m,p(i,j),(3.21,6.28,0),.08,ROPE)
    elif kind=='苇捆场':
        for i in range(5):
            for j in (-2.38,1.93):
                x=i*2.62-5.17
                h=3.2+.39*sin(i+j)
                m.round(x,.11,j,1.23,h*.61,REED,.66,8)
                m.round(x,h*.61,j,.66,h*.43,STRAW,1.1,8)
                m.round(x,h*.53,j,.82,.25,PINE,.79,8)
    else:
        straw=kind in ('苇棚','织席院','私盐篷')
        awning(m,0,-1.74,11.91,6.59,3.12,REED if straw else 0x92714c)
        m.box(0,0,-4.12,10.55,3.17,.27,WOOD,3)
        if kind=='织席院':
            for x in (-3,3):
                for s in (-1,1):m.round(x+2.07*s,0,1.39,.13,3.43,OAK,.12)
                for j in range(17):m.box(x,.43+.15*j,1.39,4.11,.134,.12,STRAW if j%3 else REED)
                for j in (-1,0,1):m.box(x+j*1.15,.43,1.46,.07,2.48,.09,PINE)
        elif kind=='踏碓房':
            for x in (-3,0,3):
                m.round(x,.07,2.82,.99,.94,STONE,1.22,9)
                m.box(x,0,0,.58,2.51,.58,WOOD)
                brace(m,(x,1.68,-3),(x,3.21,3),.38,PINE)
                m.box(x,.89,2.81,.51,2.44,.48,WOOD)
        elif kind=='苇棚':
            m.box(0,0,-1.82,9.92,3.12,4.39,0xc09251,3)
            m.box(-.2,0,.44,1.8,2.56,.24,PINE)
            for i in range(6):basket(m,i*1.73-4.2,0,2.92,.71)
        else:
            m.box(0,1.13,1.41,10,.31,2.14,OAK)
            for x in (-4,-2,0,2,4):
                basket(m,x,1.25,1.42,.76,kind=='私盐篷')
                m.box(x,.04,1.42,.49,1.14,1.98,PINE)
            if kind=='粮斛行':
                m.box(0,0,3.72,2.3,1.21,2.11,OAK,3)
                m.box(0,1.21,3.72,2,.07,1.8,GOLD)
                m.box(0,1.29,3.72,3.11,.11,.21,WOOD)
    return m

def gate(m,style,h):
    for s in (-1,1):
        x=s*9.72
        if style=='苇荡高栈':
            for i in range(4):
                for t in (-1,1):m.round(x+i-1.5,0,3.46*t,.19,h+1.3+.26*sin(i),OAK,.14)
            for t in (-1,1):m.box(x,h+1,3.46*t,4.36,.15,.16,ROPE)
            continue
        if style=='牛庄吊粮架':
            for t in (-1,1):
                m.round(x,h,t*3.21,.21,5.84,PINE,.19)
                brace(m,(x,h+2.11,t*3.21),(x,h+5.49,t*5.67),.29,OAK)
                brace(m,(x,h+5.87,t*5.18),(x,h+1.53,t*5.18),.087,ROPE)
                basket(m,x,h+.14,t*5.18,.94)
            m.box(x,h+5.71,0,.49,.54,12.7,OAK)
            standard(m,x,3.61,h,BLUE,True)
            continue
        if style=='盐关石券':
            for t in (-1,1):
                m.box(x,h,t*3.27,2.15,3.38,.8,BRICK,1)
                m.roof(x,h+3.55,t*3.27,3.97,2.81,1.34,TILE)
                m.lamp(x,h+2.61,t*3.97)
            continue
        for t in (-1,1):
            for u in (-2.5,0,2.5):m.round(x+u,h,t*3.19,.24,4.2,PINE if style=='黑林运粮廊' else VERMILION,.21)
            m.box(x,h+3.86,t*3.19,7,.49,.51,WOOD,3)
        if style=='黑林运粮廊':
            if s<0:roof(m,0,0,h+4.08,26,8.17,1.92,REED)
            for i in range(4):basket(m,x-2.4+i*1.6,h,3.72,.68)
        elif style=='右屯卫仓门' and s>0:
            for i in range(4):m.box(x-2+i*1.43,h+.05,3.2,.91,.52+.55*i,.88,BRICK,1)
            brace(m,(x+3,h,3.76),(x-3,h+4.33,3.76),.53,CHAR)
        else:
            m.roof(x,h+4.16,0,8.77,8.25,3.21,TILE)
            standard(m,x-3*s,3.62,h,VERMILION)
            if style=='东海堡墙':
                for i in (-1,0,1):m.box(x+2.21*i,h,3.46,1.52,1.81,1.05,BRICK,1)
    if style=='凌南仓门':
        m.box(0,h+4.26,0,13,.62,.47,VERMILION)
        for i in range(5):m.lamp(i*2.61-5.22,h+3.22,.15)

def precinct(place):
    m=Mesh()
    for s in (-1,1):
        m.wall(s*34,-1,40,False)
        nb.damaged(m,s*19,-25,[3.8,3.51,1.98,.76,1.8,3,3.7,3.8,3.9])
        m.block(s*19,-25,14,4)
    for kind,x,z in [('覆瓦廒房',-21,-13),('覆瓦廒房',-21,4),('焚廒',20,-13),('囤粮垛',20,4),
                     ('高脚粮栈',0,-36),('粮斛行',-31,36),('翻粮车',31,36),('粮篓车',19,-36)]:
        child=siege.wreck(place.name,kind,x,z) or site(kind)
        m.faces.extend(([(x+u,y,z+v) for u,y,v in face],color,mat) for face,color,mat in child.faces)
        m.enclosure(x,z,14,10.5)
    return m

def pontoon(m,road=None,deck=route.PONTOON,far_flag=BLUE):
    r=road or route.axes()[1]
    a,b,v=deck
    def point(s,y,u):
        x,z=r.point(s/r.length,v+u)
        return x,y,z
    # Board tops follow the same plane as the collision/picking strip.
    for i in range(b-a):
        s=a+i
        m.quad(point(s,1.59,-6.6),point(s+1,1.59,-6.6),point(s+1,1.59,6.6),
               point(s,1.59,6.6),0xa07448 if i%3 else 0x946443,3)
    for t in (-1,1):
        brace(m,point(a,1.26,t*6.46),point(b,1.26,t*6.46),.48,WOOD)
        for s in range(a,b+1,6):
            x,y,z=point(s,1.13,t*6.44)
            m.round(x,y,z,.21,1.64,PINE,.17,7)
            for i in range(3):m.round(x,2.21+.12*i,z,.24,.091,ROPE,.24,6)
            if s in (a+6,b-6):
                standard(m,x,z,1.58,VERMILION if s<b-6 else far_flag,True)
            if s==a:continue
            brace(m,point(s,2.39,t*6.44),point(s-3,2.09,t*6.44),.14,ROPE)
            brace(m,point(s-3,2.09,t*6.44),point(s-6,2.39,t*6.44),.14,ROPE)
            if s<=a+6 or s>=b-6:continue
            # Twelve lashings hold each curved hull against the stringers.
            ribs=[(4.9,2.23,1.05),(8.1,2.1,1.46),(10.5,1.65,1.74),(12.1,.91,2.03),(12.86,.14,2.61)]
            def rib(row,k,top):
                d,w,h=row
                return point(s+k*w*(1 if top else .63),h if top else -.71,t*(d if top else d*.91))
            for l,rib2 in zip(ribs,ribs[1:]):
                m.quad(rib(l,-1,1),rib(l,1,1),rib(rib2,1,1),rib(rib2,-1,1),OAK,3)
                for k in (-1,1):
                    p,q=rib(l,k,1),rib(rib2,k,1)
                    m.quad(p,q,rib(rib2,k,0),rib(l,k,0),WOOD,3)
                    brace(m,p,q,.14,ROPE)
                brace(m,rib(l,-1,1),rib(l,1,1),.21,PINE)
            for k in (-1,1):
                brace(m,point(s,2.18,t*12.07),point(s+2.5*k,1.56,t*6.45),.105,ROPE)
            x,y,z=point(s,1.52,t*8.44)
            port.coil(m,x,y,z,.73)
            if s%12==3:
                x,y,z=point(s,2.47,t*12.76)
                m.round(x,y,z,.098,1.44,PINE,.075)
                m.lamp(x,y+1.14,z)

def marsh(m,x,h,z,rng,ground,red):
    # Fine leaves, tilted panicles, and spreading clumps of seepweed.
    size=rng.uniform(.73,1.17)
    for i in range(31 if not red else 21):
        u,v=x+rng.uniform(-4.77,4.77),z+rng.uniform(-4.44,4.44)
        y=ground(u,v)
        if y<-.79 or abs(y-h)>2.4:continue
        if red:
            c=rng.choice((0xb44332,0x863127,0xd65737,0x913835,0xba6d39))
            for dx,dz in ((.42,.22),(-.28,.36),(.08,-.45)):
                a=rng.uniform(.41,.79)*size
                m.quad((u-.15,y-.14,v),(u+.15,y-.14,v),(u+dx+.09,y+a,v+dz),
                       (u+dx-.08,y+a+.07,v+dz),c)
        else:
            top=y+size*rng.uniform(2.15,3.71)
            lean=rng.uniform(.15,.76)
            c=rng.choice((0x848234,0x70762c,0xaa8439,0x999543))
            # Vary depth as well as height so neighbouring leaf cards don't
            # share a plane. Keep the tip, stalk and flower joined.
            slope=sin(i*2.4+lean*5.)
            drift=.14*slope
            m.quad((u-.069,y-.24,v),(u+.069,y-.24,v),(u+lean+.044,top,v+.23+drift),(u+lean-.04,top,v+.23+drift),c)
            for t in (-1,1):
                dx=t*rng.uniform(.42,1.04)
                mid=u+.28*lean
                # Bend each blade outward halfway up the stalk.
                a=(mid+dx*.53+.09,top-.94,v+t*.27+drift)
                b=(mid+dx*.53-.1,top-.93,v+t*.27+drift)
                m.quad((mid-.107,y+.17,v),(mid+.11,y+.16,v),a,b,c)
                m.faces.append(((b,a,(mid+dx,top-.54,v+t*.42+drift*1.4)),c,0))
            if i%3:
                x1=u+lean
                tip=0xf2dda2 if i%2 else STRAW
                a=(x1+.39,top+.49,v+.38+drift)
                b=(x1+.11,top+.5,v+.38+drift)
                m.quad((x1-.055,top-.12,v+.22+drift),(x1+.09,top-.14,v+.22+drift),a,b,tip)
                m.faces.append(((b,a,(x1+.59,top+.92,v+.42+drift*1.6)),tip,0))

