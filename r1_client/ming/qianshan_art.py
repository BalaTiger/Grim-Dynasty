"""New meshes for Ximu's stonework, the ridgeline and the Shao villages."""
from math import cos,sin,pi
from .models import Mesh,BRICK,TILE,STONE,GOLD,WOOD
from .liao_art import brace,standard,roof,horse,cabin,PINE,OAK,BLUE,ROPE,CHAR,REED,CREAM
from . import qianshan as q,liaobei_art as nb,yalu_art as ya,liaonan_art as fruit
from . import haizhou_art as hz,youtun_art as yt

RUST=0x923c29
MICA=0xb3aa98
ASH=0x69695e
JADE=0x618c75
MOSS=0x6e753b
BARK=0x60432f
JADEWORK=set('淘玉架 劈石棚 撬石橇'.split())
SACRED=set('密檐金塔 三石棚 残香亭 石经幢 山神龛'.split())
FORTS=set('叠石马面 破券台 补栅仓 换哨铺 残驿厅 望烟架'.split())
FARMS=set('山梨院 栗仓 晾药架'.split())
VILLAGE=set('河石院 板皮屋 山腰柴楼 马槽院 石井寨'.split())
TIMBER=set('放排楞 冲毁栈脚 锯木坑'.split())
KINDS=SACRED|JADEWORK|FORTS|FARMS|VILLAGE|TIMBER|{'石碾房','溪碓'}
TOWN_GATES={'析木城':'析木南关','岫岩':'岫岩寨栅'}
GATES=set(q.STYLES.values())|set(TOWN_GATES.values())

def oak(m,x,y,z,k,seed):
    # The upper slope carries red pine. A forked bole, exposed lower limbs
    # and round copper crowns distinguish the lower oak woods from it.
    m.round(x,y-.8,z,.54*k,4.74*k+.8,BARK,.29*k,7)
    for i in range(6):
        a=i*2.4+seed
        u,v=x+2.15*k*cos(a),z+2.15*k*sin(a)
        top=y+(4.8+.63*(i%3)+.12*sin(1.71*i+seed))*k
        brace(m,(x,y+2.2*k,z),(u,top+.38*k,v),.34*k,PINE)
        c=(0x884622,0xb36b2a,0x9d5324,0xaca13d,0x80842c)[(i+seed)%5]
        m.round(u,top-k,v,1.43*k,1.6*k,c,2.22*k,7,.91,phase=a)
        m.round(u,top+.6*k,v,2.22*k,1.64*k,c,(.77+.11*cos(a))*k,7,.91,phase=a)
    m.round(x,y+6.67*k,z,2.6*k,2.38*k,0xa88531,.94*k,8)
    m.block(x,z,1.21*k,1.21*k)

def slab(m,x,y,z,w,h,d,color,lean=0):
    # Split bedrock with the same outline at the top and foot of each slab.
    shape=[(-.48,-.26),(-.33,-.5),(.37,-.47),(.5,-.23),(.46,.42),(-.16,.5),(-.5,.29)]
    base=[(x+a*w,y,z+b*d) for a,b in shape]
    top=[(x+a*w*.94+lean,y+h*(1+.047*sin(i*7)),z+b*d*.94) for i,(a,b) in enumerate(shape)]
    for i in range(len(shape)):m.quad(base[i-1],base[i],top[i],top[i-1],color)
    m.faces.append((tuple(top),color,0))

def sacred(m,kind):
    if kind=='密檐金塔':
        # Octagonal brick Jin Pagoda at Yangjiaoyu, thirteen receding eaves.
        stone=0xb59769
        for i in range(4):m.round(0,i*.38,0,4.17-.23*i,.4,stone,4.02-.23*i,8)
        for h in (.4,1.16):m.round(0,h,0,3.27,.27,0xd9c598,3.73,8)
        m.round(0,1.52,0,2.94,4.42,0xd1bd91,2.91,8)
        for i in range(8):
            a=i*pi/4
            m.round(2.91*cos(a),1.51,2.91*sin(a),.21,4.45,stone,.21,7)
            u,v=2.7*cos(a+pi/8),2.7*sin(a+pi/8)
            m.round(u,2.38,v,.49,1.58,0x92724d,.28,8)
            m.round(u,3.96,v,.33,.48,stone,.27,8)
            m.round(u,4.72,v,.74,.39,0x93714d,.21,6)
        for i in range(13):
            h,r=5.9+.64*i,3.72-.165*i
            m.round(0,h,0,r-.69,.17,stone,r,8)
            m.round(0,h+.17,0,r,.13,0x65503e,r,8)
            m.round(0,h+.3,0,r,.21,0xa17c49,r-.77,8)
            m.round(0,h+.51,0,r-.76,.14,0xd0b182,r-.76,8)
        m.round(0,14.22,0,1.11,1.22,ASH,.29,8)
        m.round(0,15.44,0,.44,.99,GOLD,.04,8)
    elif kind=='三石棚':
        slab(m,0,0,-2.33,8.42,4.67,1.01,ASH)
        for t in (-1,1):slab(m,3.76*t,0,.19,1.1,4.76,5.43,0x938c7d,-.33*t)
        slab(m,.08,4.49,.17,12.96,1.3,8.68,0x837f73)
        slab(m,-2.6,5.81,-1.34,4.29,.08,2.1,MOSS)
        slab(m,1.8,.06,3.64,4.06,.41,1.98,MICA)
    elif kind=='石经幢':
        for x,k in [(-2.9,.66),(1.35,1)]:
            for j in range(3):m.round(x,j*.48*k,0,(2.14-.29*j)*k,.51*k,STONE,(2.08-.3*j)*k,8)
            m.round(x,1.44*k,0,1.07*k,5.4*k,MICA,.97*k,8)
            for j in range(5):m.box(x,(2+j*.85)*k,k,.32*k,.51*k,.08,ASH)
            for j in range(2):m.round(x,(6.82+j*.6)*k,0,(1.98-j*.46)*k,.74*k,ASH,1*k,8)
            m.round(x,8.15*k,0,.83*k,1.3*k,MICA,0,8)
    elif kind=='山神龛':
        for i,h in enumerate((3.5,5.9,7.3,4.6)):slab(m,-4.3+i*2.9,0,-1.18,3.43,h,5.19,ASH,.47)
        m.box(0,0,1.36,4.13,1.21,2.4,STONE,1)
        m.box(0,1.21,1.33,2.81,2.15,1.41,PINE)
        m.roof(0,3.36,1.31,4.27,2.89,1.24,TILE)
        m.round(0,1.22,2.17,.47,1.04,MICA,.26,7)
        m.round(0,2.24,2.17,.24,.42,MICA,.19,7)
        m.round(0,.05,3.86,.91,.93,CHAR,1.13,8)
    else:
        m.box(0,0,0,9.78,.88,7.52,STONE,1)
        for x,z in ((-3,-2.53),(-3,2.53),(3,-2.53),(3,2.53)):
            m.round(x,.88,z,.31,4.24,RUST,.26)
        m.roof(0,5,0,9.6,8.26,2.76,TILE)
        m.round(0,.88,0,1.12,1.34,CHAR,1.52,8)
        for i in range(8):m.round(i*.23-.84,2.2,0,.048,1.01+.28*cos(i),RUST,.04,4)
        brace(m,(-3.71,.94,2),(1.36,1.28,3.98),.43,ASH)

def workshop(m,kind):
    if kind=='淘玉架':
        for t in (-1,1):
            m.box(-1,0,2.21*t,10.82,.89,.65,STONE,1)
            brace(m,(-5.72,2.19,1.51*t),(3.74,.71,1.51*t),.26,PINE)
        m.box(-1,.12,0,10.78,.37,3.91,0x588c8d,4)
        for i in range(16):
            u=-5.61+i*.58
            m.box(u,1.96-i*.09,0,.47,.16,3.01,WOOD)
            m.round(u,2.1-i*.09,sin(i*7),.34,.31,JADE if i%3 else MICA,.28,6)
        for i in range(4):slab(m,5.34,0,i*1.88-2.91,2.1,1.19+.67*cos(i),1.85,JADE)
    elif kind=='劈石棚':
        yt.awning(m,-1.21,-1,10.3,6.71,4.7,REED)
        slab(m,-1.07,0,.11,7.02,2.12,3.87,ASH)
        slab(m,4.45,0,2,3.45,2.71,4.39,JADE)
        for i in range(6):
            m.box(-3.5+i,1.97,.27,.18,.74,.26,CHAR)
            m.box(-3.5+i,2.64,.27,.32,.14,.39,ASH)
        brace(m,(1.32,.11,3.51),(-1.43,2.83,.23),.18,OAK)
        m.box(-1.43,2.62,.23,1.03,.49,.45,CHAR)
    else:
        for t in (-1,1):
            m.box(-1,.05,t*2.32,10.64,.45,.42,PINE)
            brace(m,(4.19,.27,t*2.32),(6.36,1.7,t*2.32),.32,OAK)
        for j in range(9):m.box(-5+j,.51,0,.81,.26,6.14,WOOD,3)
        slab(m,-1,.79,0,7.1,2.61,5,JADE,.49)
        for x in (-2.5,1.3):
            m.box(x,3.44,0,.21,.23,5.1,ROPE)
            for t in (-1,1):brace(m,(x,.53,3.03*t),(x,3.57,2.44*t),.21,ROPE)
        brace(m,(-6,.24,4.29),(4.88,.63,3.54),.24,CHAR)

def lumber(m,kind):
    if kind=='锯木坑':
        m.box(0,0,0,11,.17,6.8,CHAR)
        for t in (-1,1):
            for u in (-1,1):m.box(3.9*t,0,2.4*u,.41,2.23,.41,PINE)
            m.box(3.9*t,2.23,0,.58,.43,5.6,WOOD)
        for j in (-1,0,1):brace(m,(-6.46,3.03,j*.91),(6.46,3.03,j*.91),.82,OAK)
        m.box(-1,.37,0,.11,5.76,2.98,ASH)
        m.box(-1,6.09,0,.24,.28,4.3,BARK)
        m.box(-1,.43,0,.24,.28,4.3,BARK)
    elif kind=='冲毁栈脚':
        for j in range(6):
            x=(j-2.5)*2
            for t in (-1,1):m.round(x,0,t*2.08,.44,1.98+sin(j+t),PINE,.31)
            if j<3:brace(m,(x,2.54-j*.43,-2.77),(x,2.48-j*.74,3.61),.95,OAK)
        brace(m,(-6,3,-2),(6,.46,-3.23),.48,WOOD)
        brace(m,(-3,2,1.5),(4,.62,4.31),.41,PINE)
    else:
        for layer in range(3):
            for j in range(8-2*layer):
                z=j-3.5+layer
                brace(m,(-5.7+cos(j)*.49,.57+layer,z),(5.67+sin(j)*.44,.57+layer,z),.92,OAK if j%2 else WOOD)
        for x in (-3.94,0,3.94):
            for t in (-1,1):brace(m,(x,.3,4*t),(x,3.03,2*t),.22,ROPE)
            m.box(x,3,-.05,.24,.21,4.28,ROPE)

def cabin_yard(m,kind):
    if kind=='马槽院':
        yt.awning(m,0,-1.68,12.22,5.96,4.37,REED)
        horse(m,-2.65,-1,0x513328)
        horse(m,3.13,-1.3,0x8f5331,-1)
        m.box(0,.34,2.57,10,.88,2.12,STONE)
        m.box(0,1.23,2.57,9.54,.07,1.72,0x668f87,4)
        hz.wattle(m,0,4.78,11.88)
    elif kind=='山梨院':
        for i in (-1,1):
            for j in (-1,1):fruit.orchard(m,i*3.25,0,j*2.27,.77,True)
        hz.wattle(m,0,4.73,11.4)
        for j in range(3):yt.basket(m,1.29*j-1.3,0,.24,.63)
    elif kind=='晾药架':
        yt.awning(m,-3.46,-1.35,6.16,5.64,3.7,REED)
        for t in (-1,1):m.box(3.12,.39,t*2.72,.16,2.72,.17,PINE)
        for i in range(4):
            y=.63+.79*i
            m.box(3.12,y,0,5.39,.14,5.64,WOOD,3)
            for j in range(6):m.box(1.09+j*.81,y+.15,0,.61,.16,5.23,(MOSS,0xd99437,RUST)[(j+i)%3])
        for j in range(9):
            x=-5.74+j*.59
            m.round(x,1.98+.28*sin(j),1.41,.35,1.35,0xbbb15b if j%2 else RUST,.05,5)
    elif kind=='石井寨':
        m.round(-1,0,.73,2.45,1.56,BRICK,2.34,10)
        m.round(-1,1.56,.73,1.85,.03,CHAR,1.85,10)
        for t in (-1,1):m.round(-1+t*2.11,0,.73,.21,4.51,OAK,.2)
        m.box(-1,3.28,.73,5.91,.31,.3,WOOD)
        m.round(-1,1.61,.73,.067,1.68,ROPE,.07)
        ya.shingles(m,-1,.73,4.38,6.67,5.52)
        nb.damaged(m,0,-3.64,[1.8,2.23,2.4,2.46,1.19,1.65,1.43,2.57],1.74)
        for j in (-1,1):yt.basket(m,4.6,0,1.51*j,.97)
    else:
        high=kind in ('山腰柴楼','栗仓')
        h=2.19 if high else .6
        if high:
            for t in (-1,1):
                for u in (-1,1):m.round(4.31*t,0,-.76+2.66*u,.33,h+.18,OAK,.28)
                brace(m,(4.31*t,.14,1.9),(-4.31*t,h,1.9),.21,WOOD)
            m.box(0,h-.13,-.76,10.14,.24,6.06,PINE,3)
            for j in range(5):m.box(-3.6,.39*j,4.34-j*.5,2.28,.48,.54,OAK)
        else:m.box(0,0,-.76,10.23,.73,6.43,STONE,1)
        stone=kind=='河石院'
        m.box(0,h,-.94,9.61,3.53,5.51,0xcdb792 if stone else BARK,0 if stone else 3)
        for i in range(9):
            x=i*1.08-4.32
            if stone:
                for j in range(3):
                    m.box(x,h+j*.36,1.87,1.02,.32,.24,(STONE,ASH,MICA)[(i*7+j)%3])
            else:m.box(x,h,1.89,.96,3.46,.16,OAK if i%3 else WOOD,3)
        for i in (-1,0,1):
            x=i*3.11
            m.box(x,h+1.32*abs(i),2.02,2.16,1.43 if i else 2.87,.24,PINE)
            if i:
                m.box(x,h+1.45,2.16,1.8,1.21,.09,CREAM)
                for j in range(4):m.box(x-.67+j*.45,h+1.47,2.24,.09,1.23,.09,WOOD)
        if stone:roof(m,0,-.87,h+3.53,11.46,7.16,2.24,REED)
        else:ya.shingles(m,0,-.87,h+3.49,11.52,7.31)
        m.round(3.6,h+2.14,-2.44,.39,4.34,BRICK,.36,6)
        if kind=='山腰柴楼':
            for j in range(4):brace(m,(.38,.3+j*.6,3.4),(5.44,.3+j*.6,3.4),.57,WOOD)
        elif kind=='栗仓':
            for i in range(3):yt.basket(m,1.84*i,0,3.49,.88)
        else:
            hz.wattle(m,3.75,4.76,5.41)
            yt.basket(m,-4.49,0,3.35,.92)
            m.box(0,.04,2.58,2.63,h,.88,STONE)

def grinding(m,kind):
    if kind=='石碾房':
        yt.awning(m,0,-.53,12.13,7.95,4.61,REED)
        m.round(0,0,0,3.47,1.3,ASH,3.58,12)
        m.round(0,1.29,0,3.6,.26,MICA,3.62,12)
        m.round(0,1.55,0,.28,2.14,PINE,.24)
        for j in range(9):
            a,b=j*pi/9,(j+1)*pi/9
            brace(m,(3.15*cos(a),1.62,3.15*sin(a)),(3.15*cos(b),1.62,3.15*sin(b)),.19,REED)
        m.box(-1.88,1.55,0,2.18,1.83,1.8,STONE)
        m.box(-.35,2.47,0,10.48,.29,.24,WOOD)
        yt.basket(m,4.58,0,3.64,1.03)
    else:
        m.box(2.7,.02,0,7.1,.36,8.99,0x528e89,4)
        for t in (-1,1):m.box(2.7,0,4.6*t,7.43,.96,.54,STONE)
        hz.wheel(m,2.74,2.82,.27,2.61,18)
        m.box(2.74,2.63,0,.4,.4,9.51,PINE)
        for t in (-1,1):
            m.box(-1.14,0,2*t,.44,3.56,.39,OAK)
            brace(m,(2.8,2.99,2*t),(-5.7,4.18,2*t),.41,WOOD)
            m.box(-5.51,.71,2*t,.7,3.44,.71,WOOD)
            m.round(-5.51,0,2*t,1.22,1.02,STONE,1.39)
        ya.shingles(m,-3.52,0,4.75,6.37,6.82)
        for x in (-6,-1):
            for z in (-2.67,2.67):m.box(x,0,z,.26,4.83,.26,BARK)

def occupied(m,kind):
    if kind=='望烟架':
        for i in range(4):m.round(0,1.21*i,0,5.15-.51*i,1.27,BRICK,4.68-.51*i,8,.85)
        for t in (-1,1):
            for j in (-1,1):m.round(j*1.95,4.83,t*1.71,.21,4.78,WOOD,.19)
            brace(m,(-1.93,4.89,t*1.71),(1.93,8.68,t*1.71),.28,OAK)
        m.box(0,9.51,0,5.21,.31,4.53,PINE)
        m.round(0,9.82,0,1.82,1.33,CHAR,2.11,10)
        for i in range(8):m.round(1.29*cos(i),11,1.29*sin(i),.39,1.53,REED,.14,6)
        standard(m,3.24,0,4.21,BLUE)
    elif kind=='叠石马面':
        for j in range(5):
            m.box(0,j*1.18,0,12.4-j*.58,1.19,8.31-j*.41,BRICK if j%2 else ASH,1)
        for t in (-1,1):
            for i in range(4):m.box(-4.12+2.68*i,5.91,2.8*t,1.69,1.16,.84,STONE)
            m.box(2.1*t,3.53,3.94,.42,1.04,.21,CHAR)
        nb.stakes(m,0,2.52,12,2.86,5.92)
        for x in (-3.27,3.27):
            for z in (-2,2):m.box(x,5.93,z,.53,3.17,.53,OAK)
        ya.shingles(m,0,0,9.06,8.41,6.43)
        standard(m,-4.03,1.18,5.77,nb.OCHRE)
    elif kind=='破券台':
        # The broken arch is blocked with new stakes. Through-traffic uses
        # the separate, walkable wall crossing, never this sealed rubble yard.
        for t in (-1,1):
            nb.damaged(m,t*4.1,0,[4.46,5.67,5.91],4.18)
            for i in range(4):m.box(t*(2.11-i*.51),4.47+i*.38,0,1.41,.69,4.1,STONE,1)
            m.box(3.9*t,1.1,2.13,.43,3.11,.16,RUST)
        nb.stakes(m,0,1.4,11,3.89)
        brace(m,(-3.37,.2,2.59),(3.64,4.79,2.39),.32,WOOD)
        for i in range(6):slab(m,-4+i*1.48,0,3.89,1.45,.42+.31*sin(i),1.35,ASH)
        standard(m,4.47,-1.37,5.5,BLUE,True)
    elif kind=='补栅仓':
        cabin(m,0,-.93,10.23,5.13)
        for t in (-1,1):
            nb.damaged(m,t*4.28,3.26,[2.37,2.94,1.71],1.26)
            yt.basket(m,2.75*t,0,1.04,.88)
        nb.stakes(m,0,3.27,10,2.88)
        standard(m,-4.35,2.8,1.84,BLUE)
    elif kind=='换哨铺':
        yt.awning(m,-1.29,-.68,9.91,7.26,4.2,0x524533)
        nb.rack(m,-3.14,.49)
        nb.rack(m,1.69,-2.11)
        horse(m,2.49,2.27,0x76462a)
        standard(m,4.94,-.97)
        hz.wattle(m,-3.77,3.91,5.29)
    else:
        nb.damaged(m,0,-2.85,[3.1,2.23,4.12,4.45,4.43,2.4,1.2,.64,1],1.79)
        for x in (-4,-1.47,1.46):m.box(x,0,2.2,.46,4.26,.46,RUST)
        m.roof(-1.61,4.19,0,8.47,7.08,2.44,TILE)
        for i in range(4):slab(m,4,.14*i,i*.83-1,4.13,.32,1.75,ASH)
        brace(m,(-4,.57,4.27),(6,2.08,.54),.43,CHAR)

def site(kind):
    m=Mesh()
    if kind in FORTS:occupied(m,kind)
    elif kind in SACRED:sacred(m,kind)
    elif kind in VILLAGE or kind in FARMS:cabin_yard(m,kind)
    elif kind in TIMBER:lumber(m,kind)
    elif kind in JADEWORK:workshop(m,kind)
    elif kind in ('石碾房','溪碓'):grinding(m,kind)
    else:raise KeyError(kind)
    return m

def gate(m,style,h):
    if style in ('龙凤悬栈','鸡冠岩栈'):
        # Crag fingers flank the cut. The southern shelf carries a chain
        # handrail on the first ridge, a covered lookout on the second.
        for t in (-1,1):
            for j in (-1,1):
                for i in range(3):
                    x,z=(12+i*7)*t,(12+2*(i%2))*j
                    y=9+3*sin(i*4+t)+3.63*j
                    slab(m,x,-1,z,8.94,y+1,8.71,ASH,t*.73)
                    slab(m,x,y-.86,z,8.5,1.83,8.48,MOSS,t*.34)
                    m.block(x,z,8.9,8.6)
                brace(m,(7*t,.14,2.63*j),(16*t,h-1.66,2.63*j),.46,PINE)
                for x in (10,13):
                    brace(m,(x*t,h-.36,2.96*j),(x*t,1.27,10.54*j),.39,BARK)
            if style=='鸡冠岩栈':
                m.box(0,h,t*3.07,.46,4.11,.46,OAK)
                m.box(t*4,h,3.07,.36,4.11,.36,OAK)
                m.box(t*4,h,-3.07,.36,4.11,.36,OAK)
            else:
                for u in range(-12,13,3):m.box(u,h,3.07*t,.24,1.78,.24,WOOD)
                m.box(0,h+1.68,3.07*t,24.47,.19,.19,CHAR)
        if style=='鸡冠岩栈':ya.shingles(m,0,0,h+4.1,10.88,8.93)
    elif style in ('马风运石廊','桦谷排木廊','哨河望水楼'):
        for t in (-1,1):
            for x in (-9,0,9):
                m.round(x,h,t*3.14,.28,4.57,OAK,.25)
                brace(m,(x,h+2.65,t*3.14),(x+1.6,h+4.43,t*3.14),.23,PINE)
            m.box(0,h+4.37,t*3.13,21.63,.37,.39,PINE)
            if style=='马风运石廊':
                m.box(8*t,h+4.58,0,.54,.49,11.24,WOOD)
                for j in (-1,1):brace(m,(8*t,h+4.56,t*5.22),(8*t+j*1.62,h-1.7,t*4),.14,ROPE)
                slab(m,8*t,h-1.88,t*3.99,3.66,1.56,1.97,JADE)
            elif style=='桦谷排木廊':
                for j in range(3):brace(m,(6*t,1.21+j*.86,4*t),(16*t,.26+j*.86,4*t),.67,WOOD)
            else:
                m.lamp(t*7,h+3.88,t*3.27)
                standard(m,10.41*t,3.3*t,h,BLUE,True)
        if style=='哨河望水楼':
            m.roof(0,h+4.68,0,23.08,8.72,2.5,TILE)
            m.roof(0,h+6.61,0,10.82,6.66,2.72,TILE)
        elif style=='马风运石廊':roof(m,0,0,h+4.72,12.22,8.43,2.26,REED)
        else:ya.shingles(m,0,0,h+4.64,22.34,8.55)
    elif style=='岫东石券':
        for t in (-1,1):
            m.box(0,h-.77,t*3.05,2.58,1.12,.31,MICA)
            for j in (-1,1):
                m.box(t*7.34,h,3.19*j,1.36,2.79,1.12,STONE,1)
                m.round(t*7.34,h+2.74,3.19*j,.89,1.19,ASH,.19,6)
            standard(m,11*t,3.28*t,h,BLUE,True)
    else:
        for t in (-1,1):
            x=7.45*t
            timber=style=='岫岩寨栅' or t>0 and style!='析木南关'
            for j in (-1,1):
                z=3.28*j
                if timber:
                    nb.stakes(m,x,z,15,3.41,h)
                    brace(m,(x-3,h+.45,z+.29*j),(x+3,h+3.51,z+.29*j),.36,OAK)
                else:
                    for u in (-2.91,2.91):
                        m.box(x+u,h,z,1.39,4.33,1.29,BRICK,1)
                        m.box(x+u,h+1.13,z+.71*j,.49,2.56,.17,RUST)
                    m.box(x,h+3.77,z,7.51,.68,1.44,STONE)
            m.box(x,h+4.34,0,7.43,.34,7.95,BARK)
            if timber:ya.shingles(m,x,0,h+4.65,9.37,8.76)
            else:m.roof(x,h+4.65,0,9.66,9.53,2.63,TILE)
            standard(m,12.71*t,3.28*t,h,BLUE if t<0 else nb.OCHRE)
        if style=='西垒瓮门':
            for t in (-1,1):
                m.box(0,h+4.24,t*3.28,9,.47,.42,WOOD)
                m.box(0,h+4.69,t*3.28,4.13,1.27,.47,RUST)
                m.lamp(2.85,h+3.9,3.37*t)
        elif style=='分水岭关':
            for t in (-1,1):
                m.box(0,h+5.07,t*3.29,12,.34,.39,OAK)
                for i in range(5):m.box(-2+i,h+4.05,t*3.29,.72,1.04,.18,BLUE if i%2 else CREAM)

def precinct(p):
    # Ximu guards the old kiln road. Xiuyan is an encampment inside the
    # surviving earthwork, before the construction of the later walled city.
    m=Mesh()
    town=p.name=='析木城'
    for t in (-1,1):
        if town:
            m.wall(20*t,-21,24)
            m.wall(33*t,-2,38,False)
            m.hall(20*t,-21,8.1,5.33,'fort',3.87)
        else:
            nb.damaged(m,t*19,-21,[2.67,2.84,1.56,1.13,2,2.44,3.03,2.42,1.55,1.18,2.07,1.08,1.21])
            nb.stakes(m,t*19,-20.04,35,2.54,1.46)
            m.block(19*t,-21,18.36,4.64)
            for i in range(48):
                m.round(33*t,-.08,i*.76-18,.44,3.38+.39*sin(i),PINE,.31,6)
            m.block(33*t,0,1.1,36.8)
        standard(m,8.61*t,-18,0,BLUE)
        m.block(8.61*t,-18,1,1)
    yards=(('残驿厅','补栅仓','淘玉架','山梨院','换哨铺','石碾房') if town else
           ('破券台','望烟架','河石院','马槽院','换哨铺','栗仓'))
    for i,kind in enumerate(yards):
        x=(-1 if i%2==0 else 1)*(20 if i<4 else 31)
        z=(-34,7,36)[i//2]
        for face,c,mat in site(kind).faces:
            m.faces.append(([(a+x,h,b+z) for a,h,b in face],c,mat))
        m.enclosure(x,z,14,10.5)
    if not town:
        m.camp(-12,-8)
        m.camp(-22,-6)
        m.palisade(16,-8,18)
    return m
