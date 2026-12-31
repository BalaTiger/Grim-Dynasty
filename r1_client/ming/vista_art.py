"""Original silhouettes for exposed passes, hanging valleys and abandoned workings."""
from functools import lru_cache
from math import cos, sin, tau
from random import Random
from .models import Mesh, WOOD, GOLD, ROCK, PATINA
from . import textiles

PINE=0x513223
CORD=0xb29763
IRON=0x392d26
RED=0x9c301d


def pulley(m,x,y,z,r):
    for side in (-1,1):
        for j in range(16):
            def rim(k):
                a=tau*k/16
                return x+r*cos(a),y+r*sin(a),z+side*.14
            m.beam(rim(j),rim(j+1),r*.094,PINE,n=5)
            if j%2==0:m.beam((x,y,z),rim(j),r*.048,WOOD)
    m.beam((x,y,z-.47),(x,y,z+.47),r*.18,IRON,material=PATINA)


def derrick(m,x,y,z,s=1):
    for a in (-1,1):
        m.beam((x+a*1.33*s,y-1.5,z),(x+a*.31*s,y+7*s,z),.21*s,PINE,.14*s,7)
        m.beam((x+a*.7*s,y,z-1.8*s),(x,y+6.5*s,z),.14*s,WOOD)
    for k in range(4):
        w=(1.15-.203*k)*s
        m.box(x,y+1.42*k*s,z+.04,2*w,.14*s,.27*s,WOOD)
    peak=x+3.8*s,y+9.8*s,z
    foot=x-2.3*s,y+4*s,z
    m.beam(foot,peak,.22*s,WOOD,.15*s,7)
    m.beam((x-1.3*s,y,z-1),peak,.046*s,CORD)
    pulley(m,x,y+6.3*s,z+.31*s,1.38*s)
    pulley(m,peak[0],peak[1],z,.46*s)
    a=peak[0]+.33*s
    m.beam((a,y+4.25*s,z),(a,y+9.8*s,z),.041*s,CORD)
    for side in (-1,1):
        m.beam((a,y+4.25*s,z),(a+side*.54*s,y+3.37*s,z),.035*s,CORD)
    m.round(a,y+2.55*s,z,.47*s,.9*s,0x90562c,.63*s,10)
    m.round(a,y+3.33*s,z,.64*s,.1*s,IRON,.64*s,10)
    m.round(a,y+2.67*s,z,.53*s,.11*s,IRON,.53*s,10)


def pennant(m,x,y,z,dye,s=1):
    m.beam((x,y-2,z),(x,y+4*s,z),.106*s,PINE,.06*s)
    m.beam((x-.29*s,y+3.62*s,z),(x+1.97*s,y+3.62*s,z),.069*s,WOOD)
    textiles.hanging(m,x+.09*s,y+3.61*s,z+.065,1.75*s,3.65*s,dye)
    m.round(x,y+3.94*s,z,.14*s,.55*s,GOLD,.017,6)


def steps(m,width=1.85):
    for j in range(3):
        m.box(0,-.27,-.73+.55*j,width*2-.13*j,.43-.047*j,.55,0xb8a585,ROCK)
    for a in (-1,1):
        m.box(a*(width-.28),.155,-.78,.42,.043,.15,0xe8ae54,3)


def adit(m,rng,kind):
    # The black throat recedes behind two independent sets of pit props.
    # The outer frame overhangs the first tread, clear of the approach.
    grand=kind=='槐谷旧硐'
    if grand:
        for x,z,r,h in ((-4.7,-6,2.91,8.1),(-2.1,-5.6,3.6,10.3),(1.1,-6.3,3.34,9.6),
                        (4.2,-5.8,2.95,6.8),(5.5,-3.3,2.46,4.06)):
            m.stone(x,-2,z,r,h+2,0x695e55,n=10)
    for s in (-1,1):
        for i in range(5 if grand else 3):
            x=s*(2.6+i*(.98 if grand else .41))
            z=-3.26-rng.uniform(0,1.21)
            h=rng.uniform(5.3,8.9)-i*.48
            m.stone(x,-3,z,rng.uniform(1.57,2.48) if grand else 1.44,h+3,
                    rng.choice((0x665647,0x71665a,0x877869)),n=8)
    m.box(0,-1.8,-3.11,4.3,6.9,1.56,0x0f0b0a)
    m.box(0,-.21,-1.65,3.53,.47,1.88,0x4b3724,3)
    m.stone(-.25,4.22,-3.6,3.46,2.21,0x756854,n=9)
    for k in (0,1):
        z=-2.65+1.46*k
        w=1.67+.49*k
        for s in (-1,1):
            m.beam((w*s,-.89,z),((w-.26)*s,4.76,z),.244,PINE,.2,7)
            m.beam((w*s,2.64,z),((w-1.35)*s,4.43,z),.169,WOOD)
            for y in (1.04,3.92,4.04):m.round((w-.051*y)*s,y,z,.26,.099,CORD,.26)
        m.box(0,4.16,z,w*2+.88,.42,.42,WOOD)
        m.box(0,4.61,z,w*2+1.14,.19,1.11,PINE,3)
    for j in range(7):m.box(0,4.93,-1.63-.19*j,5.62,.18,.18,0x725035,3)
    m.box(0,3.77,-.87,1.69,.66,.16,RED,3)
    for a in (-.47,0,.47):
        m.box(a,3.94,-.77,.21,.31,.034,GOLD)
    m.lamp(-1.79,2.45,-.81,scale=1.31)
    m.lamp(1.79,2.61,-.81,paper=0xf7b54a,scale=1.05)
    if grand:
        for j in range(42):
            x=rng.choice((-1,1))*rng.uniform(2.67,7.19)
            z=rng.uniform(-2,-.88)
            r=rng.uniform(.17,.87)
            m.stone(x,-.39,z,r,.37+1.46*r,rng.choice((0x55473d,0x93806b,0x726458)),n=6)
        derrick(m,-4.87,4.82,-3.7,1.12)
        pennant(m,3.41,5.42,-2.72,RED,1.49)
        for i in range(8):
            x=-6.4+.21*i
            m.beam((x,.3,-1.43),(x+.21,3.77,-1.53),.097,WOOD)
        m.box(-5.49,2.33,-1.26,2.74,.18,.15,PINE)
        m.lamp(-5.34,1.26,-1.04,scale=.91)
    elif kind=='石经窟':
        m.roof(0,4.96,-2.49,7.44,3.88,1.76,trim=0xb49973)
        for side in (-1,1):
            x=3.18*side
            m.round(x,-1,-1.98,.63,5.6,0xaa9276,.52,8)
            m.round(x,4.6,-1.98,.81,.68,0x726558,.37,8)
            m.round(x,5.23,-1.98,.35,1.07,GOLD,.03,6)
        m.round(0,6.53,-2.49,.44,1.46,GOLD,.03,8)
    elif kind=='藏兵硐':
        pennant(m,-2.82,4.74,-2.19,RED,1.07)
        for j in range(7):
            x=2.72+j*.29
            p=x+.38,4.33+.69*sin(j*4.1),-1.62
            m.beam((x,-.91,-1.86),p,.124,PINE)
            m.round(*p,.142,.77,IRON,.01,5)
        for y in (1.77,3.11):m.box(3.64,y,-1.56,2.41,.19,.2,WOOD)
    else:
        derrick(m,2.67,3.98,-2.94,.77)
        for j in range(3):
            m.box(-3.49,j*1.07-.47,-2.29,2.09-j*.16,1.06,1.95,0x908370,ROCK)


@lru_cache(64)
def model(kind,variant):
    m=Mesh()
    rng=Random(989*variant+37)
    if kind in ('槐谷旧硐','藏兵硐','采石窟','石经窟'):
        adit(m,rng,kind)
        return m
    # The foot of a lookout is entirely inside an unwalkable cell. Only
    # the eaves and high rigging extend beyond the foundation.
    for j in range(5):
        w=1.91-.074*j
        m.box(0,-3+1.07*j,-2,w,1.07,w,0x796956 if j%2 else 0x91826b,ROCK)
    dye=(RED,0xb08643,0x824022,0x86392c)[variant%4]
    if kind=='吊斗架':
        derrick(m,0,2.24,-2,.86)
        m.lamp(0,3.09,-1.18)
    elif kind=='石灯塔':
        for j in range(3+variant%3):
            y=2.27+j*1.65
            k=1-.1*j
            m.round(0,y,-2,.89*k,1.34,0xc9bba1,.77*k,8)
            m.roof(0,y+1.26,-2,3.08*k,3.08*k,.62,trim=0xbb9266)
        m.round(0,y+1.73,-2,.29,1.5,GOLD,.02)
        m.lamp(0,2.71,-.97)
    elif kind=='悬钟':
        for a in (-1,1):
            m.round(a*.77,1.67,-2,.17,5.79,PINE,.145)
            m.beam((a*.77,4.93,-2),(0,6.61,-2),.13,RED)
        m.box(0,6.48,-2,3.95,.36,.57,RED)
        m.roof(0,7.06,-2,5,3.91,1.47,trim=0x986839)
        m.beam((0,5.48,-2),(0,6.53,-2),.09,IRON)
        for y,r,t in ((3.71,.82,.69),(3.94,.72,.54),(5.06,.54,.26)):
            m.round(0,y,-2,r,1.12 if y==3.94 else .35,0x6a6340,t,12)
        m.lamp(1.58,5.24,-2,scale=.85)
    else:
        m.round(0,2.23,-2,.191,5.1,WOOD,.13)
        m.beam((-1.77,6.53,-2),(1.92,6.53,-2),.12,PINE)
        for a in (-1,1):
            m.beam((a*1.61,6.54,-2),(0,4.82,-2),.08,WOOD)
            m.lamp(a*1.64,5.24,-2,scale=.93)
        if kind=='渔火杆':
            for i in range(7):
                a=(i-3)*.51
                m.beam((a,6.47,-2),(a*.68,3.45+.36*abs(a),-1.86),.024,CORD)
            for i in range(6):
                m.beam((-1.48+.1*i,6.28-.43*i,-2),(1.48-.1*i,6.28-.43*i,-2),.024,CORD)
        pennant(m,0,6.72,-2,dye,1.14)
    return m


def place(p,s):
    mesh=model(s.kind,s.variant)
    if s.door:
        # Fit the stair treads to the actual three columns of the approach.
        tread=Mesh()
        for j in range(3):
            v=-.66+j*.55
            for a in (-1,0,1):
                u=a*1.15
                x,z=s.x+s.dz*u+s.dx*v,s.z+s.dz*v-s.dx*u
                y=p.surface(x,z)
                h=max((y[0] if y else s.y)+.065,s.y+.21-.123*j)
                tread.box(x,h-.58,z,1.13 if s.dz else .54,.58,
                          .54 if s.dz else 1.13,0xb8a585,ROCK)
        p.add(tread)
    # Local +Z points out of the doorway, towards the landing.
    for points,color,material in mesh.faces:
        p.visual([(s.x+s.dz*u+s.dx*v,s.y+y,s.z+s.dz*v-s.dx*u) for u,y,v in points],color,material)
