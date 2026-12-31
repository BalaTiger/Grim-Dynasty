"""Liaodong field models. The pad is 14 by 10.5, local +Z faces the lane.
All of these are original meshes. Roof trim and flags distinguish the camps
even at the widest camera setting. Models share one footprint with their pad.
"""
from math import cos,sin,pi,hypot
from . import textiles
from .models import Mesh, GOLD, WHITE, STONE, WOOD, DARK, BRICK, JADE, TILE, VERMILION

OAK=0x835632
PINE=0x493123
ROPE=0xc49c66
RUSSET=0xa43c27
BLUE=0x234c69
CREAM=0xeadabd
FELT=0xc3ab89
CHAR=0x362f2a
REED=0xc09b56
KINDS={'砖墩','炮城','筑城架','军粮栈','车垒','断碑','弃车','残墩','焦营','搁浅船',
       '旗标','木望楼','旗营','猎棚','木庄','拴马场','转运栈','木闸','旧鼓楼','射圃',
       '河舟','旗帐','八角台','白塔'}

def brace(m,a,b,w,c=OAK):
    # A square beam between arbitrary points, with two orthogonal offsets.
    x,y,z=(v-u for u,v in zip(a,b))
    size=hypot(x,z)
    scale=w*.5
    r=(z*scale/size,0,-x*scale/size) if size else (scale,0,0)
    s=tuple(v/hypot(x,y,z) for v in (r[1]*z-r[2]*y,r[2]*x-r[0]*z,r[0]*y-r[1]*x))
    def face(p):
        return [tuple(v+i*l+j*k for v,l,k in zip(p,r,s)) for i,j in ((-1,-1),(-1,1),(1,1),(1,-1))]
    f,g=face(a),face(b)
    m.quad(*f,c)
    m.quad(*g,c)
    for i in range(4):m.quad(f[i-1],f[i],g[i],g[i-1],c)

def standard(m,x,z,y=0,color=BLUE,short=False):
    # Suspended, bordered vertical standard with forked streamers.
    h=y+(5.7 if short else 8.5)
    m.round(x,y,z,.14,h-y,OAK,.09)
    m.round(x,h,z,.28,.76,GOLD,0,6)
    m.box(x,h-.38,z+.074,3,.13,.24,GOLD)
    for side in (-1,1):
        m.round(x+1.3*side,h-1.14,z,.12,.8,RUSSET,.14)
    textiles.hanging(m,x-1.22,h-.36,z+.192,2.43,3.78,color,textiles.STANDARD)

def roof(m,x,z,y,w,d,h,cloth,canvas=False):
    for sign in (-1,1):
        a,b=x-w*.5,x+w*.5
        e=z+sign*d*.5
        if canvas:
            for i in range(4):
                l,r=a+i*w/4,a+(i+1)*w/4
                m.quad((l,y,e),(r,y,e),(r,y+h,z),(l,y+h,z),cloth,textiles.CANVAS)
        else:m.quad((a,y,e),(b,y,e),(b,y+h,z),(a,y+h,z),cloth)
        brace(m,(a,y,e),(b,y,e),.16,PINE)
        for j in range(5):
            u=a+w*j/4
            brace(m,(u,y,e),(u,y+h,z),.14,ROPE if cloth==REED else OAK)
        u=x+sign*w*.5
        m.faces.append((((u,y,z-d*.5),(u,y+h,z),(u,y,z+d*.5)),OAK,3))
    m.box(x,y+h,z,w+.54,.24,.29,PINE,3)

def cabin(m,x,z,w,d,y=0):
    for i in range(9):
        m.box(x,y+.18+i*.35,z,w+(.47 if i%2 else 0),.34,d+(.34 if not i%2 else 0),
              OAK if i%2 else 0x98693f,3)
    for i in (-1,0,1):
        u=x+i*w*.31
        m.box(u,y+1.4,z+d/2+.21,w*.2,2.74 if not i else 1.4,.14,PINE)
        if i:
            m.box(u,y+1.45,z+d/2+.32,w*.15,1,.1,CREAM)
            for t in (-1,0,1):m.box(u+t*w*.045,y+1.426,z+d/2+.4,.064,1.048,.08,PINE)
    roof(m,x,z,y+3.25,w+1.5,d+1.6,1.9,REED)
    m.round(x+w*.38,y,z-d*.44,.46,5.34,0x817260,.36,6)
    m.round(x+w*.38,y+5.34,z-d*.44,.5,.34,CHAR,.45,6)

def tower(m,x=0,z=0):
    for dx in (-2,2):
        for dz in (-2,2):
            m.round(x+dx,0,z+dz,.29,8.76,OAK,.21,6)
            brace(m,(x+dx,.6,z+dz),(x-dx,6.2,z+dz),.23,PINE)
            brace(m,(x+dx,.6,z+dz),(x+dx,6.2,z-dz),.23,PINE)
    for h in (2.9,6.25,8.7):m.box(x,h,z,5.3,.29,5.1,PINE,3)
    for s in (-1,1):
        m.box(x,6.49,z+2.3*s,4.9,1.1,.3,OAK,3)
        m.box(x+2.35*s,6.49,z,.3,1.1,4.9,OAK,3)
        brace(m,(x+1.7*s,.1,z+3),(x+1.7*s,6.4,z+2),.14,ROPE)
    roof(m,x,z,8.86,6.4,6.1,1.7,0x8f6237)
    standard(m,x-3.25,z+1,3.9)

def horse(m,x,z,coat,s=1):
    # Chest and haunches, sloping neck, head, bridle and a folded saddle rug.
    def p(a,h,b=0):return x+s*a,h,z+b
    for a in (-.77,.69):
        for b in (-.28,.28):
            knee=a+(.08 if a>0 else -.21)+b*.24
            brace(m,p(a,1.64,b),p(knee,.71,b),.23,coat)
            brace(m,p(knee,.73,b),p(a+b*.5,.14,b),.14,PINE)
            m.box(*p(a+b*.5,.04,b),.27,.16,.23,DARK)
    for a in (-.66,.02,.68):
        m.round(*p(a,1.02),.46,.48,coat,.64,8,.78)
        m.round(*p(a,1.50),.64,.57,coat,.44,8,.78)
    brace(m,p(.84,1.57),p(1.23,2.67),.60,coat)
    brace(m,p(.59,1.95),p(1,2.86),.21,DARK)
    brace(m,p(1.22,2.65),p(1.92,2.29),.45,coat)
    brace(m,p(1.71,2.42),p(1.81,2.36),.48,OAK)
    for sign in (-1,1):
        m.round(*p(1.21,2.85,sign*.14),.108,.35,coat,0,4)
        m.round(*p(1.48,2.65,sign*.235),.058,.08,CHAR,.048,5)
        brace(m,p(1.79,2.32,sign*.22),p(.16,2,sign*.41),.048,ROPE)
    brace(m,p(-1.12,1.86),p(-1.46,.48),.24,DARK)
    m.box(*p(0,1.65),.87,.49,1.07,BLUE)
    m.box(*p(0,2.12),.76,.18,.83,0xa05529)

def cart(m,x,z,burnt=False):
    wood=CHAR if burnt else OAK
    m.box(x,.9,z,4.1,.37,2.34,wood,3)
    for s in (-1,1):
        m.box(x,1.22,z+s*1.1,4.1,.52,.18,wood,3)
        brace(m,(x+1.76,1,z+s*.88),(x+4.47,.39,z+s*.88),.17,wood)
        if burnt and s==1:continue
        def rim(i):
            a=i*pi/6
            return x+cos(a),1.07+sin(a),z+s*1.42
        for i in range(12):
            brace(m,rim(i),rim(i+1),.16,wood)
            brace(m,(x,1.07,z+s*1.42),rim(i),.08,ROPE if not burnt else DARK)
    if not burnt:
        for i in (-1,0,1):m.box(x+i*1.19,1.25,z,1.14,1.31,1.85,0xb3834b,3)

def drum(m):
    m.box(0,0,0,9.8,4.1,6.2,BRICK,1)
    m.box(0,4.1,0,10.4,.49,6.8,STONE,1)
    for y,w,d in ((4.52,9,5),(8.6,6,3.8)):
        m.hall(0,0,w,d,'town',y)
    for s in (-1,1):
        for j in range(3):m.box(s*(2.4+j*.95),4.57,3,.7,.89,.56,BRICK,1)
    m.box(0,0,3.18,3.3,2.22,.15,DARK)
    for i in range(14):
        a=i*pi/14
        m.box(1.65*cos(a),2.02+1.56*sin(a),3.16,.45,.34,.25,STONE,1)
    standard(m,-5.52,2.49)

def pavilion(m):
    # Scaled octagonal hall for a roadside sightline toward the old court.
    m.round(0,0,0,4.9,.94,STONE,4.9,8)
    m.round(0,.94,0,3.27,4.31,VERMILION,3.27,8)
    for i in range(8):
        a=i*pi/4
        for radius in (3.37,4.29):
            m.round(radius*cos(a),.91,radius*sin(a),.21,4.4,0xaa4124,.19)
        m.round(4.29*cos(a),4.92,4.29*sin(a),.36,.53,GOLD,.69)
    for h,r,top,dy,col in ((5.26,5.12,5.42,.24,GOLD),(5.5,5.42,2.86,1.84,JADE),
                           (7.34,2.86,3.32,.2,GOLD),(7.54,3.32,.43,2.32,0xd69a37)):
        m.round(0,h,0,r,dy,col,top,8)
    m.round(0,9.86,0,.4,1.05,GOLD,.12)

def outpost(kind):
    m=Mesh()
    if kind=='旗标':
        standard(m,0,0,short=True)
        m.block(0,0,.52,.52)
    elif kind=='断碑':
        m.box(0,0,0,1.83,.61,1.4,BRICK,1)
        m.box(-.2,.6,0,1.01,1.3,.7,STONE)
        m.block(0,0,1.9,1.4)
    elif kind=='炮城':
        m.wall(0,-3.3,12)
        for s in (-1,1):
            m.box(s*5,0,0,1.66,2.65,6.5,BRICK,1)
            m.cannon(s*2.23,1.48)
            m.flag(s*4,-3,False,3.88)
        m.roof(0,5.74,-3,6.71,3.5,1.5,TILE,GOLD)
        for i in (-2,2):m.round(i,3.63,-3,.23,2.2,VERMILION,.22)
    elif kind=='筑城架':
        for j,h in enumerate((5.2,4.5,3.25,2.35,1.82,.96)):
            m.box(j*1.9-4.75,0,-2.24,1.93,h,3.49,BRICK,1)
        for i in range(-5,6,2):
            m.round(i,0,.24,.15,6.2,WOOD,.13)
            if i<5:brace(m,(i,0,.24),(i+2,4.4,.24),.11)
        for h in (2.15,4.4):m.box(0,h,.06,11,.24,1.64,WOOD,3)
        for i in range(4):m.box(4.4-i*1.7,0,3.1,1.5,1.83-i*.38,2,0x8f7b64,1)
        m.flag(-5,-2,False,5.2)
    elif kind in ('砖墩','残墩'):
        whole=kind=='砖墩'
        for i in range(4 if whole else 2):m.box(0,i*1.83,0,8.4-i*.6,1.84,7.4-i*.5,BRICK,1)
        if whole:
            m.hall(0,0,5,4,'pavilion',7.36)
            m.flag(3,1.6,False,7.36)
        else:
            for j,h in enumerate((1,3,2,1,2)):
                m.box(j*1.41-2.8,3.64,-1.2,1.38,h*.65,3,0x635b51,1)
            brace(m,(-5,0,4),(1,5,1),.28,CHAR)
    elif kind in ('军粮栈','转运栈'):
        if kind=='军粮栈':
            m.hall(0,-1.45,9,5)
            m.flag(-5,2)
        else:
            cabin(m,0,-1.4,8.8,4.8,.56)
            m.box(0,0,-1.4,10,.6,5.4,WOOD,3)
            standard(m,-5.66,1)
        for j in range(3):
            for i in range(5-j):m.round(i*1.63-2.1+j*.82,j*.8,3,.83,.87,REED,.71,7)
    elif kind in ('车垒','弃车'):
        cart(m,-1,1.7,kind=='弃车')
        if kind=='车垒':
            m.wall(0,-3,11)
            m.flag(-5,1)
            m.cannon(4,-.5)
        else:
            for i in range(6):m.box(i*1.6-4,.05,-2.41,1.21,.61+.31*(i%3),1.8,0x685348,3)
    elif kind=='焦营':
        for j in range(-5,6):
            m.round(j,0,-2.77,.32,1.23+(j*j%7)*.54,CHAR,.17,5)
            m.box(j,.02,1,.94,.18+(j%3)*.13,3.58,0x524335)
        brace(m,(-4,.13,2),(2,3.38,-2.8),.39,CHAR)
        brace(m,(-2,2,-3),(4,.33,3),.33,CHAR)
    elif kind in ('河舟','搁浅船'):
        m.box(0,.18,0,8,.61,3.6,PINE,3)
        for s in (-1,1):
            m.box(0,.62,s*1.79,8.08,.69,.27,OAK,3)
            for t in (-1,1):
                m.quad((4*s,.2,1.68*t),(5.86*s,.98,.14*t),(5.86*s,1.93,.14*t),(4*s,1.3,1.88*t),WOOD,3)
        if kind=='河舟':
            roof(m,-1.3,0,2.32,4,3.8,1.02,REED)
            for x in (-3,.4):
                for z in (-1.63,1.63):m.round(x,.8,z,.13,1.63,WOOD,.12)
            m.round(1.51,0,0,.15,7.9,OAK,.12)
            for i in range(5):
                m.box(2.92,3.1+i*.85,0,3-.2*i,.83,.12,CREAM)
                m.box(2.92,3.1+i*.85,0,3.32-.2*i,.08,.14,WOOD)
        else:brace(m,(-4,.66,3),(3,2,-2.5),.21,CHAR)
    elif kind=='木望楼':
        tower(m)
        for x in (-4.86,4.86):m.palisade(x,0,8,False)
    elif kind in ('旗营','旗帐'):
        m.camp(.32,-.1)
        if kind=='旗营':
            m.palisade(0,-3.89,12)
            for s in (-1,1):m.palisade(5.7*s,-.44,7,False)
        for s in (-1,1):standard(m,4.49*s,3.57,color=BLUE if s<0 else 0xb8771f)
        m.round(.32,4.02,-.1,.54,1.26,GOLD,.14,6)
    elif kind in ('木庄','猎棚'):
        cabin(m,-.37,-.83,7.5,4.84)
        if kind=='木庄':
            m.palisade(-5.3,0,8,False)
            standard(m,4.69,2.78)
        else:
            for i in range(5):m.round(4.6,0,2.6-i*.79,.4,1.33,WOOD,.33)
        for x in (-2,0,2):m.box(x,.02,3.59,1.7,.86,1.26,OAK,3)
    elif kind=='拴马场':
        for s in (-1,1):
            m.box(0,1.09,-2.43*s,11,.18,.21,OAK)
            for x in (-5,0,5):m.round(x,0,-2.43*s,.17,1.73,PINE,.15)
        horse(m,-2.66,-.91,0xb06034)
        horse(m,2.42,1,0x81502c,-1)
        standard(m,-4.78,3,short=True)
    elif kind=='射圃':
        m.palisade(0,-3.57,12)
        for x in (-3,0,3):
            for s in (-1,1):brace(m,(x+s*.86,0,1),(x,3.64,-.4),.18)
            for j,col in enumerate((REED,CREAM,RUSSET,BLUE,GOLD)):
                r=1.25-j*.24
                for i in range(12):
                    def ring(k):return x+r*cos(k*pi/6),2.7+r*sin(k*pi/6),.42+j*.033
                    m.faces.append((((x,2.7,.42+j*.033),ring(i),ring(i+1)),col,0))
        standard(m,5.1,.66)
    elif kind=='木闸':
        for x in (-4,0,4):
            m.box(x,0,0,.71,5.6,1.74,WOOD,3)
            m.box(x,4.62,0,1.31,.65,2.2,OAK)
        for i in range(6):m.box(0,i*.54,0,8,.48,.75,OAK,3)
        m.box(0,4.2,0,10.4,.52,1,WOOD)
        for x in (-2,2):m.round(x,2.85,0,.14,2.29,ROPE,.14)
    elif kind=='八角台':pavilion(m)
    elif kind=='旧鼓楼':drum(m)
    elif kind=='白塔':
        for i,(r,y,h,top,col) in enumerate(((4.4,0,1.5,4.4,STONE),(4.6,1.5,.5,4.6,WHITE),
                         (3.6,2,4,3,WHITE),(3.54,6,.53,3.54,STONE))):m.round(0,y,0,r,h,col,top,8)
        for i in range(9):
            r=3.6-.27*i
            m.round(0,6.53+.77*i,0,r,.48,WHITE,r-.61,8)
            m.round(0,7.01+.77*i,0,r-.61,.31,STONE,r-.61,8)
        m.round(0,13.46,0,.75,2.47,GOLD,.08)
    else:raise KeyError(kind)
    return m

# Additional small structures on suitable patches beside a post. These sit on
# their own footings so a sloping battlefield never becomes one level platform.
def satellite(kind,rng):
    m=Mesh()
    if kind in ('炮城','砖墩','筑城架','军粮栈','车垒'):
        if kind in ('炮城','砖墩') and rng.random()<.49:
            m.wall(0,0,5)
            m.flag(-1.57,0,False,3.86)
        elif kind in ('筑城架','军粮栈'):
            for i in range(3):m.box(i*1.58-1.58,0,0,1.48,rng.uniform(.98,2.14),2.8,OAK,3)
            m.box(0,2.21,0,5,.19,3.3,REED,3)
            for x in (-2.31,2.31):
                for z in (-1.4,1.4):m.round(x,0,z,.12,2.2,OAK,.1)
        else:
            roof(m,0,0,.67,5.73,4.32,2.65,0xb04529,canvas=True)
            m.box(0,0,0,5.31,.67,3.96,0xa58c68)
            m.flag(-2.4,1.69)
    elif kind in ('旗营','拴马场','木望楼','旗帐','木庄','射圃','猎棚','旧鼓楼'):
        if kind in ('旗营','旗帐') and rng.random()<.5:
            m.round(0,0,0,2.73,2.38,FELT,2.6,10,.9)
            m.round(0,2.38,0,2.92,1.54,CREAM,.38,10,.9)
            m.round(0,2.31,0,2.78,.29,BLUE,2.65,10,.9)
            m.box(0,0,2.4,1.3,2,.16,PINE)
            m.round(0,3.92,0,.43,.48,GOLD,.16,6)
        elif rng.random()<.53:
            m.palisade(0,0,6)
            standard(m,-1.9,0,short=True)
        else:
            horse(m,0,0,rng.choice((0xa8714b,0x604031,0xede3cf)),rng.choice((-1,1)))
            m.box(0,1.14,-1.38,5,.18,.16,OAK)
            for x in (-2,2):m.round(x,0,-1.38,.17,1.82,PINE,.15)
    elif kind in ('焦营','残墩','弃车'):
        for i in range(6):
            x,z=rng.uniform(-1.9,1.9),rng.uniform(-1.44,1.44)
            m.round(x,.01,z,.84,rng.uniform(.25,.8),0x584a40,.5,6)
        brace(m,(-2,.18,-1.3),(1,3.12,.54),.29,CHAR)
        brace(m,(2,.17,1.2),(-2,1.8,-1.49),.25,CHAR)
    elif kind in ('木闸','转运栈','河舟'):
        for i in range(4):
            m.round(i*1.17-1.76,0,0,.67,1.45,REED,.71,8)
            m.round(i*1.17-1.76,1.44,0,.82,.99,ROPE,.17,8)
    else:return None
    return m

