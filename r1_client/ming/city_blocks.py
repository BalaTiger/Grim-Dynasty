"""Build blocks around the activity visible at the normal arrival camera."""
from random import Random

from .models import Mesh, VERMILION, JADE, WOOD, WHITE
from . import liao_art as camp, liaonan_art as quay
from .city_art import (FINISH, LIME, SLATE, EARTH, CLAY, CEDAR,
                       house, grove, arch, bridge, suzhou, yazhou,
                       silo, sacks, stable, bolt_rack, pottery, kiln)

from .waterways import PORTS, NORTH, berth
UPLAND=('竹楼','山院','坡寨','高街','驿寨','马帮')
SCHOLARS=('湖园','丝坊','书院','书市')

def frontages(m,p,q):
    """Leave crossing ends, a central through-lane and the approach fan free."""
    rng=Random('street/'+p.name)
    finish=FINISH[q.land]
    s=q.side
    raised=q.role in ('坡寨','竹楼','峡埠','驿寨')
    if q.role in ('书院','书市','平江水巷','南门街市','鼓楼','商院','堡院'):
        if not q.bridge:house(m,0,-27,rng.choice((14,16,18)),8,finish,high=q.busy)
        for t in (-1,1):house(m,20*t,-27,9,7,finish,sideways=True)
    else:
        # Long warehouse lines, staggered mountain lanes or a merchant court.
        shift=rng.choice((0,1)) if q.role in PORTS else rng.choice((0,2,4))
        for t in (-1,1):
            x=t*((14 if q.bridge else 10)+shift)
            z=-27 if q.role in PORTS else rng.randint(-31,-24)
            house(m,x,z,rng.randint(9,15),rng.randint(6,9),finish,
                  stilt=raised,high=q.busy and s==t)
        if q.role in PORTS:silo(m,-s*(26 if q.bridge else 24),-25)
        else:grove(m,q,-s*(27 if q.bridge else 24),-25,rng)
    for t in (-1,1):
        # The same land parcel can be a side lane, a grove or a narrow
        # street-facing wing. Service yards are always on the working bank.
        inset=rng.choice((32,34,36))
        for i,z in enumerate((-16,1,16,32)):
            x=t*(inset+rng.randint(-2,2))
            v=z+rng.randint(-2,2)
            if p.name=="崖州" and (i==0 or t==1 and i==3):continue
            if q.role=="椰市" and t==-s and i<=1:continue
            if i==2 and t==1 and p.name=='苏州府':continue
            if t==s and q.role in PORTS and i<3:continue
            if (rng.random()<(.22 if q.busy else .45)):
                grove(m,q,x,v,rng,rng.uniform(.84,1.24))
            else:
                house(m,x,v,rng.choice((6,7,9)),rng.choice((6,7,9)),finish,
                      sideways=rng.choice((True,False)),stilt=raised,
                      high=q.busy and i==0)
    if p.name not in ('苏州府','崖州'):
        for t in (-1,1):
            x=t*rng.randint(11,19)
            z=rng.randint(26,31)
            if q.role=='田庄' and t==s:m.field(x,29,rng)
            elif q.role in ('商院','书院','鼓楼') and t==-s:m.pagoda(x,z,4)
            elif q.role in PORTS and t==s:house(m,x,z,15,7,finish)
            else:house(m,x,z,rng.randint(8,12),rng.randint(6,8),finish,
                       sideways=raised or rng.random()<.47,stilt=raised)
    for t in (-1,1):
        if p.name=="苏州府" and t==-1:continue
        if q.busy:house(m,t*rng.randint(14,18),40,8,5,finish)
        else:grove(m,q,t*17,40,rng,.86)

def port(m,p,q,rng):
    s=q.side
    f=FINISH[q.land]
    sea=q.role in ('海舶','海防','渔埠')
    x=s*(rng.randint(16,19) if sea else rng.randint(14,17))
    # Turn some wharves toward the north bank. The lane between the sheds
    # and the inlet then lines up with the southern approach, not the gate.
    north=p.name in NORTH
    yard=8 if north else -9
    if not q.bridge:
        if q.role=='海防':
            for i in range(3):m.cannon(s*(8+6*i),-5)
            camp.tower(m,-s*19,-8)
            m.block(-s*19,-8,5,5)
        elif q.role=='海舶':
            house(m,s*16,yard,17,7,f,high=p.name!='上海')
            if p.name in ('广州府','澳门'):
                house(m,-s*12,-9,12,6,f,high=True)
            elif p.name in ('泉州府','宁波府'):m.pagoda(-s*14,-10,5)
            else:
                m.stall(-s*10,-7,VERMILION)
                m.stall(-s*17,-9,JADE)
        elif q.role=='峡埠':
            house(m,s*14,yard,10,9,CEDAR,stilt=True,high=True)
            m.pagoda(-s*16,-8,4)
        else:
            house(m,s*15,yard,rng.randint(10,15),7,f,sideways=q.role=='渔埠' and north)
            grove(m,q,-s*9,-8,rng,1.33)
            house(m,-s*20,-8,8,6,f,sideways=True)
    if q.role in ('漕埠','漕仓'):
        for u in (10,19):silo(m,-s*u,4 if q.role=='漕仓' else 9)
        sacks(m,-s*9,14 if q.role=='漕仓' else 2)
        sacks(m,-s*17,13 if q.role=='漕仓' else 2)
    elif q.role in ('渔埠','海防'):
        net_z=rng.randint(2,6)
        quay.net(m,-s*11,net_z,8)
        m.block(-s*11,net_z+.21,8.6,1.21)
        if p.region=='山东' or p.name in ('厦门','登州府'):
            quay.stonehouse(m,-s*19,13)
            m.block(-s*19,13,12.6,6.2)
            grove(m,q,-s*21,2,rng)
        elif p.region=='广东':
            sacks(m,-s*11,13,True)
            house(m,-s*21,7,7,10,CLAY,sideways=True)
        else:
            m.stall(-s*12,13,JADE)
            m.stall(-s*21,11,VERMILION)
            grove(m,q,-s*19,1,rng,1.42)
    elif q.role=='海舶':
        if p.name in ('福州府','广州府','泉州府'):
            house(m,-s*17,5,15,7,f)
            m.stall(-s*17,14,0x234c69)
            cart(m,-s*8,13)
        else:
            house(m,-s*19,6,8,12,f,sideways=True)
            sacks(m,-s*9,4)
            if p.name=='上海':bolt_rack(m,-s*10,11)
            elif p.name=='澳门':m.cannon(-s*9,12)
            else:sacks(m,-s*10,11)
            m.stall(-s*19,16,0x234c69)
    else:
        if p.name=='桂林府':
            house(m,-15,5,9,6,CEDAR,sideways=True,stilt=True,high=True)
            m.bamboo(-23,0,8,2821)
        elif p.name=='肇庆府':
            house(m,-22,7,12,6,CLAY,sideways=True,high=True)
            m.stall(-11,4,0x35556a)
        else:house(m,-s*17,5,rng.randint(10,15),7,f,stilt=q.role=='峡埠')
        if p.name=='肇庆府':sacks(m,-s*10,14)
        elif p.name=='沔阳州':
            quay.net(m,-s*14,14,8)
            m.block(-s*14,14.25,8.43,1.27)
            m.willow(-s*22,14,rng)
        elif p.name=='韶州府':stable(m,-s*11,14,rng)
        elif q.role=='河市':m.stall(-s*11,14,VERMILION)
        else:sacks(m,-s*16,14)
        grove(m,q,-s*7,8,rng,1.27)

def scholars(m,q,rng):
    s=q.side
    if not q.bridge:
        house(m,14*s,-8,12,7,LIME)
        house(m,-s*16,-8,7,10,LIME,sideways=True)
    if not q.bridge and q.role in ('书市','书院','丝坊'):m.moon_gate(-15)
    if q.role=='湖园':
        m.pond(15*s,6,rng)
        m.willow(s*7,12,rng)
        m.hall(-s*12,4,7,7,'pavilion')
        m.pagoda(-s*21,11,rng.randint(3,5))
        m.willow(-s*10,15,rng)
    elif q.role=='书院':
        for t in (-1,1):
            house(m,t*17,6,6,12,LIME,sideways=True)
            m.tree(t*9,0,2,1.26,'pine',rng)
            m.water_vat(t*10,13)
        bolt_rack(m,s*18,16,True)
    else:
        m.willow(-9*s,1,rng)
        house(m,-s*18,5,9,8,LIME,sideways=True)
        bolt_rack(m,-s*11,13,q.role=='书市')
        bolt_rack(m,11*s,4,q.role=='书市')
        if q.role=='书市':
            m.stall(17*s,10,0x234c69)
            m.stall(10*s,13,JADE)
            m.pagoda(s*23,1,5)
        else:
            house(m,s*20,10,9,6,LIME,high=True)
            bolt_rack(m,9*s,12)
            m.willow(s*22,1,rng)


def civilian(p,q):
    m=Mesh()
    rng=Random('civic/'+p.name)
    if q.bridge:bridge(m,q)
    if p.name=='苏州府':suzhou(m,rng)
    elif p.name=='崖州':yazhou(m,rng)
    elif q.role in PORTS:port(m,p,q,rng)
    elif q.role in SCHOLARS:scholars(m,q,rng)
    elif q.role in UPLAND:upland(m,q,rng)
    else:market(m,q,rng)
    frontages(m,p,q)
    return m


def upland(m,q,rng):
    s=q.side
    f=FINISH[q.land]
    stilt=q.role in ('坡寨','竹楼','驿寨')
    if not q.bridge:
        if q.role=='马帮':
            house(m,-s*18,-8,14,7,f,high=True)
            for t in (8,16,23):sacks(m,s*t,-rng.randint(5,9))
        elif q.role in ('坡寨','驿寨'):
            camp.tower(m,10*s,-7)
            m.block(s*10,-7,5.1,5.1)
            house(m,s*21,-9,8,7,f,stilt=True)
            m.palisade(-s*16,-9,17)
            m.flag(-s*11,-8)
            m.block(-s*11,-8,.33,.33)
        elif q.role=='高街':
            house(m,s*14,-8,14,8,f,high=q.busy)
            m.pagoda(-s*15,-9,rng.randint(3,5))
        else:
            house(m,-s*rng.randint(12,18),-9,rng.randint(8,13),7,f,stilt=stilt)
            grove(m,q,9*s,-8,rng,1.36)
            house(m,20*s,-6,8,6,f,sideways=True,stilt=stilt)
    if q.role in ('马帮','驿寨'):
        x=s*rng.randint(10,15)
        stable(m,x,4,rng,3)
        stable(m,x+4*s,13,rng)
        m.hall(-s*18,4,9,6,'pavilion')
        sacks(m,-s*9,10)
        m.stall(-s*18,14,0x9f502e)
        grove(m,q,s*23,6,rng)
    elif q.role in ('山院','高街'):
        x=s*rng.randint(11,17)
        house(m,x,6,7,rng.randint(9,13),f,sideways=True,high=q.role=='高街')
        if q.role=='高街':
            m.stall(-s*10,3,JADE)
            m.stall(-s*12,12,0x234c69)
            house(m,-s*21,8,7,9,f,sideways=True)
        else:
            m.pagoda(-s*19,4,4)
            m.hall(-s*11,12,7,7,'pavilion')
        grove(m,q,22*s,13,rng)
        grove(m,q,-7*s,7,rng)
    else:
        # Break the street into a dogleg, with drying platforms staggered
        # opposite the raised living floor. Keep the inner route continuous.
        z=rng.randint(3,8)
        x=rng.randint(10,14)
        house(m,s*x,z,rng.randint(8,11),6,CEDAR,stilt=True,high=q.busy)
        house(m,-s*rng.randint(15,19),10,7,rng.randint(8,12),CEDAR,
              stilt=True,sideways=True)
        if q.role=='竹楼':
            bolt_rack(m,s*(x+1),z+7)
            m.bamboo(-7*s,0,5,rng.randint(2,912))
            m.block(-7*s,5,1.5,1.5)
            for i in (-1,1):m.fern(-7*s+i,0,5.48,1.6,33+i)
        else:
            m.palisade(s*18,14,10)
            sacks(m,-8*s,rng.randint(4,11))
        grove(m,q,s*23,7,rng,1.2)
        grove(m,q,-21*s,1,rng)

def cart(m,x,z):
    camp.cart(m,x,z)
    m.block(x+1.16,z,6.56,3.11)

def market(m,q,rng):
    s=q.side
    f=FINISH[q.land]
    if q.role=='窑场':
        kiln(m,-11,3)
        kiln(m,-21,-4)
        kiln(m,17,-9)
        pottery(m,10,5)
        pottery(m,12,12)
        pottery(m,-14,13)
        house(m,21,6,6,11,LIME,sideways=True)
        grove(m,q,-24,11,rng)
        return
    if q.role in ('鼓楼','商院','堡院'):
        arch(m,-rng.randint(6,10),f,rng.randint(16,23),tower=q.role!='堡院')
        if q.role=='鼓楼':
            for t in (-1,1):
                m.flag(t*7,2)
                m.block(t*7,2,.4,.4)
                house(m,t*17,7,rng.randint(9,13),7,f)
            m.water_vat(-s*9,15)
            grove(m,q,s*11,14,rng,1.31)
        else:
            house(m,s*rng.randint(12,17),6,7,12,f,sideways=True,high=q.role=='商院')
            if q.role=='商院':
                cart(m,-s*14,3)
                bolt_rack(m,-s*12,11)
                m.stall(-s*21,9,VERMILION)
            else:
                stable(m,-s*11,7,rng)
                silo(m,-s*rng.randint(20,23),3)
                m.wall(-s*16,15,16)
            grove(m,q,s*22,11,rng)
        return
    if q.role=='椰市':
        house(m,s*16,-9,14,8,CLAY,high=q.busy)
        for x,z in ((8,1),(16,14),(-17,6),(-8,11)):
            grove(m,q,s*x,z,rng,rng.uniform(.84,1.18))
        m.stall(14*s,5,0x9f502e)
        quay.net(m,-s*15,13)
        m.block(-s*15,13.27,7.41,1.33)
        return
    if q.role in ('驿院','驼道'):
        if q.role=='驼道':
            m.palisade(-s*15,-11,18)
            camp.tower(m,s*14,-7)
            m.block(s*14,-7,5,5)
            sacks(m,-s*16,-5)
            m.camp(s*21,8)
        else:
            house(m,s*rng.randint(12,18),-8,14,7,f,high=q.busy)
            house(m,-s*17,-9,rng.randint(8,12),7,f)
            silo(m,21*s,6)
        stable(m,s*10,5,rng,rng.choice((2,3)))
        cart(m,-s*rng.randint(11,17),rng.randint(2,6))
        m.hall(-s*17,14,10,5,'pavilion')
        grove(m,q,-s*23,2,rng)
        sacks(m,s*11,14)
        return
    if q.role=='田庄':
        m.field(s*rng.randint(13,18),-8,rng)
        house(m,-s*16,-8,12,6,f)
        silo(m,10*s,5)
        sacks(m,17*s,10)
        house(m,-s*rng.randint(12,18),8,9,7,f)
        grove(m,q,-s*8,1,rng)
        grove(m,q,s*23,4,rng)
        return
    if q.role=='盐市':
        for t in (-1,1):
            for i in range(2):sacks(m,t*(9+8*i),rng.randint(-10,-5),True)
        cart(m,-s*12,6)
        house(m,16*s,7,14,8,f)
        m.stall(-s*19,14,JADE)
        m.water_vat(-s*21,3)
        return
    if q.role=='集场':
        for t in (-1,1):
            for i in range(rng.randint(2,3)):
                m.stall(t*(9+7*i),-rng.randint(4,10),rng.choice((JADE,0x234c69,VERMILION)))
        cart(m,12*s,rng.randint(6,12))
        silo(m,-s*20,5)
        sacks(m,-s*rng.randint(8,13),8)
        grove(m,q,-s*16,15,rng)
        grove(m,q,s*21,4,rng)
        return
    # Tea house, tree market or southern courtyard market.
    house(m,s*15,-8,rng.randint(12,16),7,f,high=q.role=='茶肆')
    house(m,-s*18,-9,8,8,f,sideways=True)
    grove(m,q,s*rng.randint(8,12),6,rng,1.6)
    if q.role=='茶肆':
        m.hall(-s*14,5,10,8,'pavilion')
        for u in (11,17):
            m.round(-s*u,0,5,.22,1.08,WOOD,.22)
            m.round(-s*u,1.08,5,1.28,.16,WOOD,1.28)
            for j in (-1,0,1):m.round(-s*u+j*.45,1.24,5,.13,.22,WHITE,.17)
            m.block(-s*u,5,2.55,2.55)
        grove(m,q,19*s,2,rng)
    elif q.role=='榕市':
        m.pond(-s*16,6,rng)
        m.stall(s*20,4,0x9f502e)
    else:
        for i in range(2):
            m.stall(-s*(9+8*i),rng.randint(1,6),JADE if i else 0x9f502e)
        m.hall(21*s,5,6,6,'pavilion')
    m.stall(-s*12,14,VERMILION)
    m.stall(s*17,14,0x234c69)


def garrison(m,p,q):
    """Keep the existing outer walls, stairs and southern gate working."""
    rng=Random('defence/'+p.name)
    s=q.side
    f=EARTH if q.land=='西陲' else SLATE
    house(m,0,-31,16,8,f,high=True)
    for t in (-1,1):
        m.wall(t*23,-19,18)
        if not berth(p) or t!=berth(p).side:m.wall(t*32,-3,30,False)
        m.hall(t*22,-19,8,5,'fort',3.85,finish=f)
        m.flag(t*8,-18)
        m.block(t*8,-18,.38,.38)
        if q.land!='西陲':grove(m,q,t*34,28,rng,1.21)
    if q.role=='瓮城':
        if p.name=='潼关':
            # A river customs yard behind the inner gateway.
            arch(m,-11,f,13,tower=False)
        elif not q.bridge:
            arch(m,-8,f,rng.randint(18,24))
            for t in (-1,1):m.wall(24*t,-1,11,False)
        for t in (-1,1):
            m.cannon(t*9,rng.randint(4,9))
            m.cannon(t*14,12)
        stable(m,-s*22,7,rng)
        cart(m,s*22,6)
        if p.name=='嘉峪关':
            for t in (-1,1):
                m.box(t*22,0,16,8,5,6,0xab7948,1)
                m.block(t*22,16,8,6)
                m.hall(t*22,16,7,5,'fort',5,finish=EARTH)
    elif q.role=='烽台':
        for t in (-1,1):
            x=t*rng.randint(12,20)
            z=-8 if t==s else 5
            camp.tower(m,x,z)
            m.block(x,z,5,5)
            m.flag(x,z,False,9)
            m.cannon(t*rng.randint(9,14),14)
        m.palisade(-s*17,-10,19)
        house(m,s*18,5,10,6,f)
        grove(m,q,s*8,6,rng)
        grove(m,q,-s*24,-3,rng)
    elif q.role=='海防':
        if p.name=='觉华岛':
            for x in (10,21):silo(m,x*s,6)
            house(m,-s*17,-9,15,6,f)
            sacks(m,-s*14,4)
            m.cannon(-s*9,13)
        elif p.name=='天津卫':
            silo(m,-s*12,7)
            cart(m,-s*19,15)
            arch(m,-8,f,18)
            m.cannon(-s*23,5)
        else:
            house(m,-s*16,-8,12,6,f)
            for i in range(3):m.cannon(-s*(9+6*i),rng.randint(3,8))
            m.wall(17*s,-10,20)
            sacks(m,-s*14,14)
    elif q.role=='军马':
        if p.name=='建昌卫':
            # The southern relay is organised around pack animals, with a
            # raised store and a shaded yard instead of a double cavalry line.
            house(m,-17,-7,11,9,CEDAR,sideways=True,stilt=True,high=True)
            stable(m,13,-6,rng,3)
            stable(m,20,9,rng)
            m.hall(-19,6,9,6,'pavilion')
            m.bamboo(10,0,4,370)
            m.block(10,4,1.24,1.24)
            sacks(m,-9,6)
            m.palisade(22,-13,12)
        elif p.name in ('宣府','大同府','榆林卫'):
            for t in (-1,1):
                m.wall(t*18,-11,18)
                stable(m,t*rng.randint(11,18),-5,rng)
                m.cannon(t*9,rng.randint(2,8))
                if p.name=='宣府':m.camp(t*21,9)
                elif p.name=='大同府':house(m,t*21,6,9,8,f)
                else:silo(m,t*19,4)
        else:
            m.palisade(17*s,-13,20)
            for j in range(2):stable(m,s*(10+11*j),-6,rng,3)
            if p.name in ('西宁卫','肃州卫'):
                house(m,s*16,7,13,7,f)
                camp.tower(m,-s*14,-8)
                m.block(-s*14,-8,5,5)
            else:
                stable(m,s*14,5,rng,3)
                house(m,-s*17,-9,14,7,f)
            if p.name=='宁夏镇':silo(m,-s*12,6)
            else:m.camp(-s*13,6)
            sacks(m,-s*22,6)
        cart(m,-s*14,16)
        m.cannon(s*10,16)
    else:
        if p.name=='前屯卫':
            m.field(-16,-7,rng)
            silo(m,14,-6)
        elif p.name=='中后所':
            m.palisade(16,-12,17)
            cart(m,15,-6)
            house(m,-17,-7,13,7,f)
        elif not q.bridge:
            for i in (-1,1):
                m.cannon(i*9,-7)
                house(m,i*21,-7,9,6,f)
        if p.name in ('杏山','塔山'):
            camp.tower(m,-s*17,4)
            m.block(-s*17,4,5,5)
        elif p.name=='中后所':stable(m,-s*14,5,rng,3)
        else:silo(m,-s*rng.randint(12,18),4)
        if p.name in ('中前所','松山'):m.camp(s*16,6)
        else:house(m,s*18,6,12,7,f)
        sacks(m,-s*21,13)
        for t in (-1,1):m.cannon(t*rng.randint(8,12),14)
    for t in (-1,1):
        for x in (-34,-18,18,34):
            house(m,x,36*t,rng.randint(6,9),6,f)
    return m
