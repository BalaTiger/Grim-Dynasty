"""Landmarks, waterfronts, and working yards. All offsets are in town space."""
from math import cos, sin, pi, sqrt
from random import Random
from .models import (Mesh, BARK, WOOD, DARK, BRICK, TILE, GOLD, WHITE,
                     STONE, VERMILION, WATER, ROCK)
from . import textiles, liao_art as camp, liaonan_art as quay

# Lime, roof, beams and ridge. Warm brick and darker grey tile have separate
# responses in the terrain shader. Stilt houses retain exposed timber walls.
LIME=(0xd1cdb7,0x202932,0x422a22,0x505057)
CLAY=(0xb78455,0x754534,0x692e1c,0x975b36)
EARTH=(0xaf8961,0x554438,0x603c26,0x937457)
SLATE=(0x777675,0x30373a,0x422921,0x72685e)
CEDAR=(0x966237,0x423630,0x572e1f,0x936d41)
INDIGO=(0xa5a497,0x364450,0x552e22,0x77756a)
FINISH={'琼南':CLAY,'岭南':CLAY,'闽地':CLAY,'西陲':EARTH,'北山':SLATE,
        '江南':LIME,'江湖':LIME,'山地':CEDAR,'南丘':CEDAR,'蜀中':INDIGO,
        '滇岭':INDIGO,'北地':SLATE,'辽东':SLATE}

def house(m,x,z,w,d,finish,*,sideways=False,high=False,stilt=False):
    style='hill' if stilt else 'town'
    if not sideways:
        m.hall(x,z,w,d,style,levels=2 if high else 1,finish=CEDAR if stilt else finish)
        return
    # Turn the entire frontage including its foundation. Doors now face the
    # length of the street. Never rotate picking separately from the model.
    wing=Mesh()
    wing.hall(0,0,d,w,style,levels=2 if high else 1,finish=CEDAR if stilt else finish)
    m.faces.extend(([(x-v,y,z+u) for u,y,v in face],rgb,k) for face,rgb,k in wing.faces)
    m.blocks.extend((x-f,z+a,x-b,z+c) for a,b,c,f in wing.blocks)

def palm(m,x,z,rng,scale=1.):
    a=rng.uniform(-pi,pi)
    def trunk(t):
        lean=(1.55*t-1.12*t*t)*scale
        return x+lean*cos(a),scale*7.36*t,z+lean*sin(a)
    m.block(x,z,1.06*scale,1.06*scale)
    for i in range(21):
        t=i/21
        r=scale*(.24+.24*(1-t)**6)
        m.beam(trunk(t),trunk((i+1)/21),r,0x795235,r*.92,9,BARK)
        m.beam(trunk(t),trunk(t+.01),r*1.02,0x503726,r,9,BARK)
    u,y,v=trunk(1.)
    for j in range(8):
        m.round(u+.37*cos(2.4*j),y-.78+.14*(j%3),v+.37*sin(2.4*j),.25,.53,0x867431,.18,7)
    for j in range(15):
        b=a+j*2.4
        length=scale*rng.uniform(3.4,4.35)*(1-.023*j)
        rise=scale*(1.3+.3*j)
        droop=scale*(4.2-.132*j)
        def rib(t):
            return u+length*t*cos(b),y+rise*t-droop*t*t,v+length*t*sin(b)
        shade=rng.choice((0x425c2a,0x536c2c,0x6d8234,0x87903b)) if j>2 else 0x836535
        for i in range(14):
            t=(i+1)/14
            m.beam(rib(i/14),rib(t),.085-.06*t,0x777430,.07-.059*t,5)
            for sign in (-1,1):
                span=scale*(.27+.94*sin(pi*t)**.64)*rng.uniform(.87,1.11)
                m.leaf(rib(t),b+sign*(1.14-.48*t),span,.131*scale,
                       span*(.19-.87*t),shade)
    for i in range(4):
        m.fern(x+.48*cos(i*2.4),0,z+.48*sin(i*2.4),1.24,i+14)

def grove(m,q,x,z,rng,scale=1.):
    if q.land=='琼南':palm(m,x,z,rng,scale)
    elif q.land in ('岭南','蜀中','南丘','山地','闽地') and rng.random()<.67:
        m.bamboo(x,0,z,rng.randrange(4000))
        m.block(x,z,1.24,1.24)
    elif q.land=='西陲':
        for i in range(6):
            m.tuft(x+.39*cos(i*2.4),0,z+.43*sin(i*2.4),.45,.84,0x99814d)
        m.stone(x,0,z,.79,.86,0x896443,.32)
        m.block(x,z,1.34,1.34)
    elif q.land in ('江南','江湖') and rng.random()<.6:m.willow(x,z,rng)
    else:
        kind='pine' if q.land in ('北山','山地','滇岭','辽东') else 'broad'
        m.tree(x,0,z,scale,kind,rng)

def bolt_rack(m,x,z,books=False):
    m.block(x,z,6.5,1.6)
    for s in (-1,1):
        m.box(x+s*3,0,z,.19,4.23,.22,WOOD,3)
        m.box(x+s*3,0,z,.32,.31,1.55,WOOD,3)
    m.box(x,3.96,z,6.66,.19,.21,WOOD,3)
    rng=Random(f'dye/{x}/{z}')
    dyes=rng.choice(((0x234c69,0x30524a,0xe2cba1),(0x78291f,0x9f502e,0xdfb27a)))
    for i in range(5):
        col=rng.choice(dyes)
        textiles.hanging(m,x-2.8+i*1.15,4.06,z+.134,rng.uniform(.85,1.08),rng.uniform(2.18,3.42),
                         0xeadabd if books else col,textiles.CANVAS)
    if books:
        m.box(x,.34,z+.24,5.88,.58,.97,WOOD,3)
        for j in range(12):
            m.round(x+j*.45-2.56,.92,z+.41,.16,.38+.11*(j%3),WHITE,.16,9)

def sacks(m,x,z,salt=False):
    rng=Random(f'cargo/{x}/{z}')
    m.block(x,z,5.6,3.6)
    for j in range(6):m.box(x,0,z-1.46+j*.58,5.5,.22,.55,WOOD,3)
    for k in range(rng.choice((2,3))):
        for i in range(5-k):
            for j in range(3-k):
                if k==2 and rng.random()<.32:continue
                u=x+1.04*(i-2+k*.5)+rng.uniform(-.083,.083)
                v=z+1.13*(j-1+k*.5)+rng.uniform(-.1,.1)
                y=.22+k*.74
                col=(0xc6bca0 if salt else 0xa17749)+((i+j*2)%3)*0x050404
                m.round(u,y,v,.44,.34,col,.55,9)
                m.round(u,y+.34,v,.55,.41,col,.38,9)
                m.round(u,y+.75,v,.207,.111,col,.078,9)
                m.round(u,y+.837,v,.11,.047,WOOD,.103,8)

def silo(m,x,z):
    m.block(x,z,6.4,6.4)
    m.round(x,0,z,3.2,.63,BRICK,3.12,16)
    m.round(x,.63,z,2.85,4.17,0xb68a54,2.96,16)
    for j in range(5):m.round(x,.77+j*.91,z,2.99,.17,WOOD,3.02,16)
    for j in range(12):
        a=j*pi/6
        m.round(x+2.91*cos(a),.61,z+2.91*sin(a),.107,4.32,DARK,.11,6)
    for i in range(5):
        m.round(x,4.76+i*.52,z,3.82-.68*i,.61,0x987037+i*0x050400,2.96-.68*i,16)
    m.round(x,7.32,z,.46,.71,WOOD,.12)

def stable(m,x,z,rng,count=2):
    m.block(x,z,7.4,3.45 if count==2 else 5.8)
    for s in (-1,1):
        m.round(x+s*3.32,0,z,.153,1.89,WOOD,.12)
        m.box(x,1.48,z+s*.13,6.96,.16,.15,WOOD,3)
        camp.horse(m,x+rng.uniform(-1.22,1.22),z+s*1.09,rng.choice((0x955336,0x614037,0xb18354)),s)
    if count==3:camp.horse(m,x+.42,z+2.37,0x583829,-1)

def kiln(m,x,z):
    m.block(x,z,7.2,9.6)
    for v,r,h in ((-1.69,3.44,4.2),(1.64,2.26,2.84)):
        for j in range(9):
            m.round(x,h*j/9,z+v,r*sqrt(1-(j/10)**2),h/9,
                    (0x905135,0x824730,0x955f41)[j%3],r*sqrt(1-((j+1)/10)**2),16)
        m.round(x,h,z+v,.45*r,.33,0x412722,.4*r,12)
    m.box(x,0,z+3.68,3.17,2.36,1.67,0x754533,1)
    m.box(x,.12,z+4.54,2.05,1.69,.14,0x221815)
    for j in range(6):
        m.box(x-1+j*.39,.19,z+4.64,.29,.48+.19*cos(j*3),.16,0xed7829,5)
    for s in (-1,1):
        m.round(x+s*2.16,0,z-3,.81,6.94,0x694234,.56,10)
        m.round(x+s*2.16,6.94,z-3,.68,.38,DARK,.65,10)

def pottery(m,x,z):
    m.block(x,z,6.65,2.22)
    for s in (-1,1):
        for t in (-1,1):m.box(x+3*s,0,z+.88*t,.16,3.5,.16,WOOD,3)
    for j in range(3):
        h=.53+1.15*j
        m.box(x,h,z,6.59,.16,2.13,WOOD,3)
        for i in range(7):
            u=x-2.46+i*.82
            r=.29+.06*sin(i*12+j)
            m.round(u,h+.16,z,.19,.37,0xcacfc6,r,10)
            m.round(u,h+.53,z,r,.125,0x344677,r,10)
            m.round(u,h+.655,z,r,.26,0xcacfc6,.16,10)
            m.round(u,h+.915,z,.16,.073,INDIGO[1],.21,10)


def arch(m,z,finish,span=22,*,tower=True):
    # The soffit clears the helmet even against the sides of the opening.
    # The two abutments are the only obstacles on this layer.
    color,tile,beam,trim=finish
    for s in (-1,1):
        x=s*(span+4.5)/2
        w=span-4.5
        m.block(x,z,w,4.2)
        m.box(x,0,z,w,4.72,4.2,color,1)
        m.box(x,0,z,w+.035,.76,4.39,trim,1)
        m.box(x,4.72,z,w,.33,4.48,trim,1)
        for i in range(int(w/1.9)):
            m.box(s*(5.68+1.9*i),5.05,z,.96,.91,4.15,color,1)
        for t in (-1,1):
            m.box(s*5.08,.78,z+2.12*t,1.13,2.61,.34,trim,1)
            m.lamp(s*6.15,3.61,z+2.7*t,scale=.87,cage=True)
            m.beam((s*6.15,4.38,z+2*t),(s*6.15,4.38,z+2.82*t),.088)
    def at(i,t,dy=0):
        f=i/12
        return 4.5*f,3.31+1.85*sqrt(1-f*f)+dy,z+2.1*t
    for i in range(-12,12):
        m.quad(at(i,-1),at(i,1),at(i+1,1),at(i+1,-1),DARK,1)
        for s in (-1,1):
            def rim(j):return 4.5*j/12,5.93,z+2.1*s
            m.quad(at(i,s),at(i+1,s),rim(i+1),rim(i),color,1)
            m.quad(at(i,1.021*s),at(i+1,1.021*s),at(i+1,1.021*s,.45),
                   at(i,1.021*s,.45),trim if i%3 else STONE,ROCK)
    m.box(0,5.92,z,11.6,.32,4.6,trim,1)
    if not tower:return
    m.box(0,6.24,z,9.7,2.62,3.54,beam,3)
    for s in (-1,1):
        for i in range(-3,4):
            m.box(i*1.37,6.77,z+1.79*s,1.09,1.54,.11,DARK,3)
            for j in (-1,0,1):
                m.box(i*1.37+j*.31,6.82,z+1.86*s,.066,1.49,.093,trim,3)
        for i in (-5.36,-3.45,3.45,5.36):
            m.round(i,6.19,z+1.98*s,.185,2.74,beam,.146,8)
    m.roof(0,8.79,z,13.76,6.88,2.56,tile,trim,detail=True)

def bridge(m,q):
    m.bridge(0,-6,timber=q.bridge in ('木梁','廊桥'))
    if q.bridge=='廊桥':
        for z in (-9,-3):
            for u in (-6,-2,2,6):
                m.round(u,5,z,.145,3.96,WOOD,.132)
            m.box(0,8.77,z,13.7,.24,.34,VERMILION,3)
        m.roof(0,9,-6,15,8,2.35,TILE,STONE,True)
    elif q.bridge=='木梁':
        for x in (-6,6):
            for z in (-9,-3):
                m.round(x,5,z,.15,3.91,WOOD,.12)
                m.lamp(x,8.72,z,0xe3b065,scale=.7,cage=True)
    elif q.role=='平江水巷':
        for s in (-1,1):
            m.round(s*6,5,-3,.119,3.24,DARK,.094)
            m.box(s*6,8.17,-2.73,.15,.13,.84,DARK,3)
            m.lamp(s*6,7.27,-2.34,paper=0xd97638,scale=.68,cage=True)

def suzhou(m,rng):
    m.willow(-19,1,rng)
    m.willow(-21.5,13,rng)
    m.bamboo(-7.35,0,17.1,918)
    house(m,-23,6,6,10,LIME,sideways=True,high=True)
    house(m,-23,20,7,10,LIME,sideways=True)
    house(m,-23,32,8,7,LIME)
    house(m,14,3,13,6,LIME)
    bolt_rack(m,10,10)
    bolt_rack(m,18,11)
    m.willow(22,5,rng)
    m.pond(17,25,rng)
    m.hall(29,22,6,6,'pavilion')
    m.tree(7,0,24,1.03,'maple',rng)

def yazhou(m,rng):
    for x,z,size in ((-9,3,1.13),(-15,8,.85),(8,-.22,.97),(16,13,1.15),(-24,-13,.95)):
        palm(m,x,z,rng,size)
    quay.net(m,-10,11,6.42)
    m.block(-10,11.26,6.87,1.23)
    quay.coil(m,-7.6,0,11.46,.56)
    m.stall(11.8,6.7,0x9f502e)
    m.stall(19.4,5,0x30524a)
    sacks(m,9.8,13,True)
    house(m,-23,10,9,6,CLAY)
    house(m,-14,25,12,7,CLAY,high=True)
    house(m,20,26,15,7,CLAY)
    for x in (-13,13):
        house(m,x,-15,6,10,CLAY,sideways=True)
        m.water_vat(x*.55,-13)
