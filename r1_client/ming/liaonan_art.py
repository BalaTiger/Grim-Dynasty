"""Stone villages, tidal landings and the two sides of the sea road."""
from functools import lru_cache
from math import cos,sin,pi
from random import Random
from .models import Mesh,BRICK,STONE,WOOD,JADE,VERMILION,TILE,DARK,WHITE,GOLD
from .liao_art import brace,roof,standard,cart,OAK,PINE,BLUE,CREAM,CHAR,ROPE,REED
from . import liaobei_art as old, liaonan as coast, siege
from . import textiles

FORTS=set('海堠 潮烽 石梁哨 烧仓 空炮台 红衣炮垒'.split())
FARMS=set('石碾院 梨园 栗坞 盐畦'.split())
KINDS=FORTS|FARMS|set('凿石棚 泉棚 盐灶 海草房 挂网架 望海石 舢板棚 缆桩 运石车 锚铺 鱼行 破舟 修船场 漕粮棚 绳作'.split())
GATES=set(coast.STYLES.values())
TIMBER={'鞍山驿门','盐仓飞廊','东岭悬梁','石河残关','水营望栈'}
SLATE=0x586065
PITCH=0x362820
RUST=0xac5732
TWINE=0xdfba78

def coil(m,x,y,z,r):
    for i in range(2):
        for j in range(12):
            def at(t):return x+r*cos(t*pi/6),y+.1+i*.17,z+r*sin(t*pi/6)
            brace(m,at(j),at(j+1),.16,TWINE)

def net(m,x,z,w=7):
    for s in (-1,1):m.round(x+s*w/2,0,z,.16,4.04,PINE,.11)
    def point(t,q):
        k=t*2-1
        return x+t*w-w/2,3.62-.79*(1-k*k)-2.17*q,z+.5*q+.2*sin(4*k+q)
    for j in range(10):
        a,b=j/10,(j+1)/10
        brace(m,point(a,0),point(b,0),.10,ROPE)
        for i in range(3):
            c,d=i/3,(i+1)/3
            brace(m,point(a,c),point(b,d),.052,CREAM)
            brace(m,point(b,c),point(a,d),.052,0x87764d)
        u,y,v=point(a,1)
        m.round(u,y-.16,v,.14,.23,SLATE,.13,5)

def stonehouse(m,x,z):
    # Rough stone gables and a deep, layered thatch cap tied at the ridge.
    m.box(x,0,z,9,3.06,5.45,0x918572,1)
    for i in range(4):
        roof(m,x,z,2.81+i*.32,10.66-i*.33,7.38-i*.81,2.51-i*.33,
             (0x65573d,0x918054,0x9e8952,0xab905d)[i])
    m.box(x,5.35,z,9.44,.39,.78,0x6a5d43)
    for i in (-1,0,1):
        u=x+2.94*i
        m.box(u,0 if not i else .82,z+2.76,1.77,2.58 if not i else 1.39,.21,PITCH)
        if i:
            m.box(u,.96,z+2.89,1.51,1.1,.1,CREAM)
            for j in (-1,0,1):m.box(u+j*.4,.95,z+2.99,.087,1.16,.09,PINE)
        else:
            m.box(u+.5,.05,z+2.9,.6,2.43,.12,OAK,3)
            m.lamp(u-1.2,2.28,z+3.12)
    m.box(x+3.7,2.2,z-1,1.06,3.87,.87,SLATE,1)
    for s in (-1,1):m.round(x+s*5.65,0,z+1.9,.72,1.18,0x844127,.43,9)

def derrick(m,x,z):
    for a in (-1,1):brace(m,(x+a*1.53,0,z),(x,5.82,z),.32,PINE)
    brace(m,(x-2.8,4.1,z),(x+4.21,7.54,z),.33,OAK)
    brace(m,(x+4,7.42,z),(x+4,2.46,z),.11,TWINE)
    m.round(x+4,2.16,z,.55,.51,SLATE,.36,7)
    coil(m,x,0,z+.89,.87)

def sail(m,x,height,cloth):
    m.round(x,1,0,.2,height,PINE,.12)
    def point(t,v):
        # Battens fan out towards the foot. The canvas bows between them.
        return (x+(t-.68)*height*(.68-.24*v)+.51*v,
                2.4+(height-2.3)*(.07+.88*v)+height*.13*(t-.5),
                (t-.5)*height*.26+.53*sin(t*pi))
    for j in range(6):
        a,b=j/6,(j+1)/6
        for i in range(4):
            l,r=i/4,(i+1)/4
            m.quad(point(l,a),point(r,a),point(r,b),point(l,b),cloth,textiles.SAIL)
            brace(m,point(l,a),point(r,a),.105,OAK)
            if j==5:brace(m,point(l,1),point(r,1),.17,PINE)
    for s in (-1,1):brace(m,(x,height+.63,0),(x+2*s,1.55,s*1.1),.066,ROPE)

@lru_cache(None)
def vessel(rig,stowed=False):
    m=Mesh()
    naval=rig=='军'
    # Keel, flared planks, raised bow and stern and an open gunwale.
    ribs=[(-6.3,.81,2.55),(-5,1.62,1.86),(-2.7,1.94,1.52),
          (1.6,2.07,1.42),(4.37,1.58,1.73),(6.53,.17,2.83)]
    for a,b in zip(ribs,ribs[1:]):
        def pt(r,s,t):
            x,w,h=r
            return x*(.88+.12*t),-1+(h+1)*t,s*w*(.37+.63*t)
        for s in (-1,1):
            for j,c in enumerate((PITCH,WOOD,0x965329,RUST if naval else OAK)):
                u,v=j*.25,(j+1)*.25
                m.quad(pt(a,s,u),pt(b,s,u),pt(b,s,v),pt(a,s,v),c,3)
            brace(m,pt(a,s,1),pt(b,s,1),.16,TWINE)
        m.quad(pt(a,1,.84),pt(b,1,.84),pt(b,-1,.84),pt(a,-1,.84),0x87512f,3)
    for a in (ribs[0],ribs[-1]):m.quad(pt(a,-1,0),pt(a,1,0),pt(a,1,1),pt(a,-1,1),PINE,3)
    if rig in ('帆','军'):
        m.box(-3.91,1.48,0,3.09,1.41,2.76,VERMILION if naval else OAK,3)
        roof(m,-3.91,0,2.87,3.51,3.49,.8,TILE if naval else REED)
        sail(m,.28,10.56 if naval else 8.13,0xdfb27a if naval else CREAM)
        if naval:
            sail(m,4.12,6.58,0xb26538)
            m.round(-5.29,1.8,0,.097,5.74,PINE,.08)
            # A near-triangular pennant has a vertical hoist, not a yard.
            m.quad((-5.3,7.4,0),(-5.3,6.44,0),(-8,6.88,.45),(-8,6.92,.45),
                   textiles.PENNANT_RED,textiles.RIBBON)
            for s in (-1,1):
                for i in range(5):m.box(i-2,1.52,1.92*s,.7,.67,.19,RUST)
        else:coil(m,3,1.15,0,.75)
    else:
        for i in range(-2,3):m.box(1.69*i,1.52+.075*i*i,0,.48,.15,3.12,ROPE)
        for s in (-1,1):
            if stowed:
                # Pole or warp in the confined channel. Secure the oars
                # fore and aft on the thwarts rather than through the quay.
                brace(m,(-4.39,1.99,s*1.09),(3.31,1.98,s*1.11),.14,OAK)
            else:brace(m,(-4,1.82,s*.72),(2,.27,s*3.37),.15,OAK)
        if rig=='网':
            roof(m,-2.6,0,2.17,3.46,3.44,1.04,REED)
            for s in (-1,1):m.round(-2.55,1.37,s*1.49,.098,.91,PINE,.09)
    return m

def hull(m,x,y,z,size,angle,rig,*,stowed=False):
    c,s=cos(angle)*size,sin(angle)*size
    for pts,col,mat in vessel(rig,stowed).faces:
        m.faces.append(([(x+c*u-s*v,y+q*size,z+s*u+c*v) for u,q,v in pts],col,mat))

def orchard(m,x,y,z,size,pear):
    m.round(x,y-.3,z,.34*size,2.57*size,PINE,.19*size,6)
    for i in range(5):
        a=i*2.4
        u,v=x+1.46*size*cos(a),z+1.46*size*sin(a)
        b=y+(2.17+.42*(i%3))*size
        brace(m,(x,y+1.36*size,z),(u,b+.51*size,v),.23*size,OAK)
        m.round(u,b,v,1.83*size,1.73*size,((0x657835,0x899138,0x758234) if pear else
                (0x755025,0xa55521,0x986a26))[i%3],.87*size,7)
        if pear:
            for j in (0,1):
                m.round(u+size*(j-.43),b+.14,v+1.59*size,.18*size,.32*size,GOLD,.11*size,6)

def scaffold(m,x,z,cloth):
    for s in (-1,1):
        for t in (-1,1):m.round(x+s*4.46,0,z+t*2.55,.18,3.68,PINE,.17)
    roof(m,x,z,3.59,10.45,6.37,1.56,cloth,canvas=cloth!=REED)

def site(kind):
    m=Mesh()
    if kind=='海草房':
        stonehouse(m,0,-.76)
        coil(m,-3,0,3.59,.78)
    elif kind=='挂网架':
        net(m,-1,.94,9)
        net(m,1,-3.44,8)
        for j in range(3):m.round(4.83,0,j*1.55,.75,1.06,OAK,.62)
    elif kind=='缆桩':
        for i in range(-2,3):
            m.box(i*2.45,0,0,2.36,.29,7.94,OAK,3)
            for s in (-1,1):m.round(i*2.45,0,s*3.36,.31,1.12,PINE,.28)
        for i in (-1,0,1):coil(m,i*3,.3,-.86,1.29)
        derrick(m,-2.1,2.38)
    elif kind in ('修船场','破舟','舢板棚'):
        for i in (-1,0,1):m.box(i*3.73,0,0,.56,.63,7,PINE,3)
        if kind=='舢板棚':scaffold(m,0,-1.48,REED)
        hull(m,0,.97,.55,.76,-.16 if kind=='破舟' else 0,'干')
        if kind=='修船场':
            derrick(m,-2.3,-3.46)
            for i in range(5):m.box(1,i*.21,3.97,8.36,.18,.43,OAK,3)
        elif kind=='破舟':
            brace(m,(-6,.38,-3.72),(4,2.75,.54),.33,CHAR)
            m.quad((-6,.39,-3.7),(-2,1.41,-2.12),(-.74,.18,-4.23),(-4,.1,-4.63),CREAM,textiles.CANVAS)
    elif kind=='鱼行':
        scaffold(m,0,-1.12,0xa97947)
        for x in (-3.3,0,3.3):
            m.box(x,0,.18,2.93,1.15,2.98,OAK,3)
            for i in range(6):
                m.round(x+(i%2-.5)*1.3,1.16,-.63+i//2*.78,.54,.29,0xbdd0bd,.29,7,.45)
            m.round(x,0,3,.94,.79,REED,.78)
        m.lamp(-4.43,3.02,1.5)
    elif kind in ('锚铺','绳作'):
        if kind=='锚铺':
            m.box(-3,0,-2.14,4.66,2.33,3.87,SLATE,1)
            m.round(-3,2.33,-2.14,1.19,3.36,BRICK,.79)
            m.box(-3,.71,-.14,2.5,1.28,.28,CHAR)
            m.box(-3,.71,.04,2.1,.39,.17,0xeb6427)
            for x in (1.13,4.31):
                m.box(x,0,1.5,.34,4.31,.37,DARK)
                m.box(x,3.34,1.5,2.46,.39,.43,OAK)
                for s in (-1,1):brace(m,(x,.22,1.5),(x+1.36*s,1.29,1.5),.38,DARK)
        else:
            for x in (-5,5):
                for z in (-3,0,3):m.round(x,0,z,.24,2.4,PINE,.21)
            for i in range(5):
                m.box(0,1+i*.24,-3,10,.12,.1,TWINE)
                coil(m,i*2.28-4.56,0,1.6,.93)
    elif kind in ('石碾院','运石车','凿石棚','泉棚'):
        if kind=='泉棚':
            scaffold(m,0,-1.13,REED)
            m.round(0,0,0,4.36,.68,STONE,4.26,12,.74)
            m.round(0,.68,0,3.98,.07,0x548d83,3.86,12,.72)
            m.box(0,0,4,6,.34,1,SLATE,1)
        elif kind=='石碾院':
            m.round(0,0,0,4,.76,STONE,3.95,14)
            m.round(0,.76,0,1.72,1.33,SLATE,1.72,14)
            m.box(0,1.87,0,11.41,.36,.31,OAK)
            for x in (-5,5):m.round(x,0,-3,1.08,1.43,REED,.81)
        else:
            if kind=='凿石棚':derrick(m,-1,-1.83)
            else:cart(m,-2,-1.35)
            for i in range(5):m.box(i*2.24-4.48,0,2.42,2.17,1.07+i%3*.52,2.1,STONE,1)
    elif kind in ('梨园','栗坞'):
        for i in (-1,0,1):
            for z in (-2.21,2.21):orchard(m,i*4.27,0,z,.64,kind=='梨园')
    elif kind=='盐畦':
        for x in (-3.2,3.2):
            for z in (-2.26,2.26):
                m.box(x,0,z,6.41,.36,4.53,0x947552,5)
                m.box(x,.36,z,5.92,.06,4,0x8ab4a6 if x*z>0 else 0xe2dac3)
        for x in (-4.26,0,4.26):m.round(x,.4,0,1.86,1.76,WHITE,.34,8)
    elif kind in ('盐灶','漕粮棚'):
        scaffold(m,0,-1.21,TILE if kind=='漕粮棚' else REED)
        if kind=='盐灶':
            for x in (-2.23,2.23):
                m.round(x,0,0,1.82,1.29,BRICK,1.73)
                m.round(x,1.29,0,1.93,.44,DARK,2.01)
                m.round(x,1.74,0,1.71,.04,WHITE,1.7)
                m.box(x,.16,1.61,.85,.76,.16,CHAR)
            m.round(0,0,-3.37,.73,6.44,SLATE,.54)
        else:
            for i in range(8):
                m.box(-3.84+i%4*2.52,i//4*1.28,-.62,2.38,1.23,2.57,OAK,3)
            standard(m,-5.37,1.17,0,VERMILION,True)
        for i in range(5):m.round(i*1.42-2.84,0,3,.85,1.08,CREAM,.63,7)
    elif kind=='望海石':
        for i,h in enumerate((4,9,15,8,3)):
            m.round(i*2.4-4.8,-.4,0,1.92,h,SLATE if i%2 else BRICK,1.09,6,1.5)
            m.round(i*2.4-4.8,h-.4,0,1.11,.4,0x63713c,.7,6)
    elif kind=='烧仓':
        old.damaged(m,0,-3,[3.7,2.43,1.47,.5,.62,2.31,2.31,3.64])
        for x in (-5.2,-2.51,2.51,5.2):
            m.box(x,0,2.15,.46,4.43 if x<0 else 2.01,.42,CHAR)
            brace(m,(x,2,2.15),(x*.23,.19,-.3),.36,CHAR)
        for i in range(4):m.box(1.5,i*.22,2,5.42,.2,.41,CHAR)
    elif kind in ('空炮台','红衣炮垒'):
        old.damaged(m,0,-3.45,[2,1.91,.74,1.21,.67,1.24,.57,2.08,1.9])
        if kind=='红衣炮垒':
            for x in (-2,2):m.cannon(x,.92)
            standard(m,5.34,2.28,0,VERMILION)
        else:
            cart(m,-2,1,True)
            brace(m,(1,0,-.5),(5.8,2,3.43),.24,CHAR)
    elif kind in ('石梁哨','海堠','潮烽'):
        tower=kind=='潮烽'
        m.round(0,0,0,5.05,6.23 if tower else 3.3,BRICK,3.82,8,.88)
        y=6.23 if tower else 3.3
        if tower:
            for i in range(8):
                m.box(3.39*cos(i*pi/4),y,2.98*sin(i*pi/4),1.12,1.34,1.09,STONE,1)
            m.round(0,y,0,1.64,1.51,CHAR,1.86)
            for j in range(5):m.round(j*.52-1,y+1.46,0,.37,1.1+j%2,RUST,0,5)
        else:
            for x in (-2.14,2.14):
                for z in (-1.71,1.71):m.round(x,y,z,.22,4.76,OAK,.18)
            m.roof(0,y+4.67,0,8.85,7.52,2.7,TILE,STONE)
            if kind=='海堠':standard(m,4.63,2.54,0,VERMILION)
    else:raise ValueError(kind)
    return m

def inset(m,kind,x,z,child=None):
    if kind in old.KINDS:
        old.inset(m,kind,x,z)
        return
    for pts,col,mat in (child or site(kind)).faces:
        m.faces.append(([(x+a,y,z+b) for a,y,b in pts],col,mat))
    m.enclosure(x,z,13.78,10.36)

def gate(m,style,h):
    # Ramp toes, the six-wide lower cut and the turning apron are reserved.
    # Stone and timberwork outside the ramp envelope have separate footprints.
    if style in ('东岭悬梁','水营望栈'):
        for s in (-1,1):
            for t in (-1,1):
                for i in range(3):
                    brace(m,(s*(7+5*i),.14,t*2.76),(s*(12+5*i),h-1-i*1.06,t*2.76),.31,PINE)
            if style=='水营望栈':
                standard(m,9*s,3.47,h,VERMILION)
                m.lamp(9*s,h-1.82,-3)
            else:
                m.box(8*s,h+3.54,0,.45,.35,7.21,PINE)
                for t in (-1,1):m.round(8*s,h,t*3.19,.23,3.66,OAK,.17)
        return
    if style=='盐仓飞廊':
        inset(m,'盐畦',-16,-16)
        inset(m,'盐灶',-16,16)
        inset(m,'接防仓',16,16)
        for t in (-1,1):
            standard(m,12.34,3.38*t,h,BLUE,True)
            m.box(-12.49,h-1.1,t*3.36,3.13,1.43,.29,WOOD)
        cart(m,15,-14)
        m.block(15,-14,8,5)
        return
    if style=='石河残关':
        old.damaged(m,-15,14,[4,4,3,2,1,.6,1.37,1.88,3])
        m.block(-15,14,13.44,4.53)
        inset(m,'旗帐院',15.6,16.6)
        for s in (-1,1):
            old.stakes(m,10*s,3.32*s,12,2.86,h)
            standard(m,8*s,-3.38,h,BLUE)
            brace(m,(6*s,.1,3.1),(14*s,6,3.1),.36,PINE)
        return
    intact=style=='熊岳堡墙'
    jin=style=='鞍山驿门' or intact
    for s in (-1,1):
        x=10*s
        if jin or s<0:
            for t in (-1,1):
                m.box(x,h+.03,t*3.32,4.86,1.13,1.41,BRICK if intact else PINE,1 if intact else 3)
                for j in (-1,1):m.round(x+j*1.88,h+.98,t*3.35,.26,3.12,WOOD,.24)
            m.box(x,h+3.94,0,5.08,.46,7.57,PINE,3)
            if intact:
                m.box(x,h+4.32,0,5.35,2.34,7.34,0x9a6852,1)
                for j in (-1,0,1):
                    for t in (-1,1):m.box(x+j*1.52,h+4.91,t*3.71,.96,1.3,.17,CHAR)
                m.roof(x,h+6.63,0,8.07,9.31,2.94,TILE,STONE)
            elif jin:roof(m,x,0,h+4.38,6.91,8.77,2.37,REED)
            else:m.roof(x,h+4.27,0,7.93,9.4,2.17,TILE,STONE)
        else:
            for t in (-1,1):
                brace(m,(7,h,t*3.35),(12,h+3.12,t*3.35),.36,CHAR)
                m.box(10,h,t*3.38,1.17,2.8,1.03,SLATE,1)
        if jin:standard(m,6.67*s,-3.44,h,BLUE if s>0 else old.OCHRE)
        else:m.lamp(x,h-1.38,-3.37)
    if intact:
        for s in (-1,1):
            m.wall(28*s,16,25,False)
            m.wall(18*s,28,21)
        inset(m,'接防仓',-15,16)
        inset(m,'驿马栏',15,16)
    elif jin:
        inset(m,'旗帐院',16,-17)
        inset(m,'烧仓',-17,14)
        old.stakes(m,18,21,42)
        m.block(18,21,21,1)
    else:
        inset(m,'空炮台',-16,-15)
        inset(m,'陷炮',14,16)
        old.damaged(m,19,-16,[1,2,3,3,1,1,3])
        m.block(19,-16,10,4.57)

def precinct(p):
    m=Mesh()
    if p.bridge:m.bridge(0,-6)
    north=p.kind=='jin'
    for s in (-1,1):
        if p.name=='金州卫' or p.name=='复州' and s>0:
            old.damaged(m,s*19,-22,[4,3.81,3,1.29,.45,1.34,2.8,4,4,4])
            m.block(s*19,-22,14.2,4.82)
        else:
            m.wall(20*s,-21,24)
            m.hall(20*s,-21,9,6,'fort',3.8)
        m.wall(33*s,-2,38,False)
        if p.name!='金州卫':
            standard(m,s*9,-19,0,BLUE if north else VERMILION)
            m.block(9*s,-19,1,1)
    # Pairs in the outer court, inner court and facing the south approach.
    yards={'海州卫':('旗帐院','弓马院','接防仓','驿马栏','石碾院','牛犁'),
           '盖州':('盐灶','盐车','接防仓','旗帐院','梨园','石碾院'),
           '复州':('海草房','挂网架','驿马栏','补墙墩','鱼行','盐畦'),
           '金州卫':('烧仓','拒马隙','空炮台','陷炮','破舟','残敌楼'),
           '旅顺口':('修船场','锚铺','红衣炮垒','海堠','绳作','漕粮棚')}
    for i,kind in enumerate(yards[p.name]):
        x,z=(-1 if i%2==0 else 1)*(21 if i<4 else 25),(-34,8,36)[i//2]
        inset(m,kind,x,z,siege.wreck(p.name,kind,x,z))
    if p.name=='盖州':
        from .city_art import silo, sacks
        silo(m,-14,-8)
        sacks(m,12,-5,True)
        sacks(m,21,-8)
    elif p.name=='海州卫':
        from .city_art import stable
        stable(m,15,-6,Random('鞍山驿'),3)
        m.palisade(-16,-8,16)
    if p.name=='旅顺口':
        m.hall(0,-34,15,8,'fort',0,2)
        # Ground cells form the walkable planks. The beams here are trim.
        a,b,c,d=coast.DECK
        for z in (c,d):
            m.box((a+b)/2,.09,z,b-a,.34,.49,PINE,3)
            for x in range(a,-9,5):
                m.round(x,-1.23,z,.33,2.72,PINE,.29)
                m.round(x,1.08,z,.37,.19,TWINE,.34)
                m.block(x,z,.63,.63)
        m.box(a,.03,(c+d)/2,.54,.405,d-c,PINE,3)
        m.box(a,.46,(c+d)/2,.34,.69,d-c,OAK)
        m.block(a,(c+d)/2,.38,d-c)
        for x in (-24,-12):coil(m,x,.47,d-1.05,.76)
        standard(m,-11,91,.46,VERMILION)
        m.block(-11,91,.62,.62)
        for s in (-1,1):
            m.cannon(16*s,25)
            m.flag(17*s,28)
    return m

def strand(m,x,y,z,gap,rng,sand):
    # Salt grass and low, wind-pruned crowns keep the view to sea open.
    q=rng.random()
    if q<.21 and gap>5:
        for i in range(4):
            h=rng.uniform(.45,1.34)
            m.round(x+rng.uniform(-1.57,1.57),y-.82,z+rng.uniform(-1,1),1.48,1.05+h,
                    rng.choice((0x635f50,0x666964,0x877669)),.84,6,.72,
                    tilt=(.22*cos(2.4*i),.18*sin(2.4*i)))
        m.block(x,z,4.9,3.12)
    elif q>.81 and not sand:
        brace(m,(x,y-.43,z),(x+1.5,y+3.01,z-.63),.52,PINE)
        for i in range(4):
            m.round(x+.35+i*.71,y+2.15+(i%2)*.62,z-.39,2.2,1.39,0x3a5337,.7,8,.83)
        m.block(x,z,1.11,1.11)
    else:
        for i in range(9):
            m.round(x+rng.uniform(-2,2),y-.31,z+rng.uniform(-1.43,1.43),.19,
                    rng.uniform(.45,1.07),rng.choice((0x8e8c46,0xa57a36,0xbeaa6d)),0,4,phase=i*.79)
