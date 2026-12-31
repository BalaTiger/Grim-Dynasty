"""Small cutaway interiors. Render, movement, picking and the map share one floor."""
from math import floor, hypot, sin
from random import Random
from .scene import Patch
from .models import Mesh, ROCK, WOOD, DARK
from .vista_art import PINE, CORD, pulley, steps, RED
from .vistas import Sight
from . import clearance
from . import textiles

# Outside playable surfaces end at the tide line. This isolated layer also
# lets the shading passes exclude daylight and precipitation.
BED=-32.
ENTRY=(1,12)
EXIT=Sight(1,BED,16,0,-1,'归路',0,())
# Left and right galleries, inner room and the inscription found in it.
LAYOUTS={
    '槐谷旧硐':((-15,2),(17,-8),(-5,-24),'运炭簿','十七车炭出硐，回程空车藏人。'),
    '藏兵硐':((-19,-6),(13,4),(9,-26),'更筹','三更收旗，五更由小径出关。'),
    '石经窟':((-13,-12),(17,2),(-1,-28),'刻石','山下兵火未息，乡人携经来此。'),
    '采石窟':((-19,0),(19,-16),(-11,-20),'石匠题名','末行凿痕尚浅，旁有一双小手印。')
}
TRACES={'槐谷旧硐':'旧木轨分向两侧，深处还有灯火。',
        '石经窟':'两廊各留着一列残碑。',
        '藏兵硐':'木箱后斜靠着几杆旧枪。',
        '采石窟':'吊轮已经锈死，木轨仍在。'}


def segment(x,z,a,b):
    u,v=b[0]-a[0],b[1]-a[1]
    t=min(1,max(0,((x-a[0])*u+(z-a[1])*v)/(u*u+v*v)))
    return hypot(x-a[0]-u*t,z-a[1]-v*t)


class Grotto(Patch):
    def __init__(self,door):
        super().__init__(0,0,survey=True)
        self.spans=[]
        self.towns=[]
        self.door=door
        self.trail=set()
        self.sights=(EXIT,)
        left,right,end,self.item,self.story=LAYOUTS[door.kind]
        rng=Random(door.x*1747+door.z)
        # Mirror the branch layout between workings, and vary the crosscut.
        sign=1 if door.variant%2==0 else -1
        self.rooms=[(1,6),(left[0]*sign,left[1]),(right[0]*sign,right[1]),(end[0]*sign,end[1])]
        hall,west,east,self.goal=self.rooms
        links=[(hall,(1,16)),(hall,west),(hall,east),(west,self.goal),(east,self.goal)]
        if door.kind=='藏兵硐':links[-2]=(west,east)
        if door.kind=='石经窟':links[-1]=(east,(21*sign,-14))
        if door.kind=='采石窟':links[1]=(west,(1,-7))
        if door.kind=='采石窟':links.extend([(hall,(1,-7)),((1,-7),east)])
        self.floor=set()
        for x in range(-31,32,2):
            for z in range(-38,19,2):
                d=min(segment(x,z,a,b) for a,b in links)
                room=min(hypot(x-u,z-v) for u,v in self.rooms)
                if d<3.7 or room<7.65+rng.uniform(-.86,.86):
                    self.floor.add((x,z))
        m=Mesh()
        m.box(0,BED-5,0,200,3.7,200,0x0b0b0e,ROCK)
        for x,z in sorted(self.floor):
            pts=[(x+u,BED,z+v) for u,v in ((-1,-1),(-1,1),(1,1),(1,-1))]
            self.visual(pts,0x96846f,64)
            # Tipped fragments and coal caught at the edge of the trampled lane.
            if rng.random()<.53:
                r=rng.uniform(.05,.23)
                for j in range(rng.randint(2,7)):
                    m.stone(x+rng.uniform(-.84,.84),BED-.073,z+rng.uniform(-.86,.86),r,
                            .09+r*.45,rng.choice((0x403e3d,0x363431,0x8d8071)),n=5)
            for dx,dz in ((0,-1),(1,0),(-1,0),(0,1)):
                if (x+dx*2,z+dz*2) in self.floor:continue
                # The open southern lip is a cutaway. The other sides carry
                # broken stone ribs, so the eye can read each passage.
                a,b=x+dx*1.98,z+dz*1.98
                high=rng.uniform(4.4,7.8) if dz<0 else rng.uniform(2.1,4.7) if dx else rng.uniform(.65,1.22)
                m.stone(a,BED-2,b,1.89,high+2,rng.choice((0x675a4e,0x786859,0x756e61)),n=7)
                m.stone(a-dx*.69,BED-.49,b-dz*.69,.63,rng.uniform(.67,1.49),0x756552,n=5)
                m.stone(a+dx*2.2,BED-3,b+dz*2.2,3.12,high+2.4,0x4c443b,n=7)
                if high>4 and rng.random()<.5:
                    m.round(a,BED+high-.9,b,.41,rng.uniform(1.2,3.8),0x504640,.045,6)
        # Worn timber sleepers on the haul road. Leave a clear gap at each fork.
        for k,(a,b) in enumerate(links):
            x,z=(a[0]+b[0])*.5,(a[1]+b[1])*.5
            d=hypot(a[0]-b[0],a[1]-b[1])
            u,v=(a[1]-b[1])/d,(b[0]-a[0])/d
            if door.kind in ('槐谷旧硐','采石窟'):
                for j in range(2,int(d)-2):
                    t=j/d
                    px,pz=a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])
                    if rng.random()<.19:continue
                    length=rng.uniform(1.17,1.63)
                    m.beam((px-u*length,BED+.025,pz-v*length),
                           (px+u*length+rng.uniform(-.22,.22),BED+.025,pz+v*length),.116,WOOD,n=5)
                for s in (-.9,.9):
                    m.beam((a[0]+u*s+v*2,BED+.14,a[1]+v*s-u*2),
                           (b[0]+u*s-v*2,BED+.14,b[1]+v*s+u*2),.092,PINE,n=6)
            for s in (-1,1):
                p,q=x+u*s*3.1,z+v*s*3.1
                m.block(p,q,.44,.44)
                m.beam((p,BED,q),(p,BED+4.13,q),.17,PINE)
                for y in (1,3.6,3.79):m.round(p,BED+y,q,.19,.1,CORD,.19)
            m.beam((x-3.52*u,BED+4,z-3.52*v),(x+3.52*u,BED+4,z+3.52*v),.23,WOOD)
            m.lamp(x+u*2.6,BED+2.74,z+v*2.6,scale=1.09)
            for s in (-1,1):
                m.beam((x+u*s*3.1,BED+2.67,z+v*s*3.1),
                       (x+u*s*1.83,BED+4,z+v*s*1.83),.126,WOOD)
        for x,z in (west,east):
            m.block(x,z-4,7.3,1.6)
            if door.kind=='石经窟':
                for j in range(-2,3):
                    m.box(x+j*1.51,BED,z-4,1.32,3.41,.69,0x92897a,ROCK)
                    for k in range(8):m.box(x+j*1.51,BED+.66+k*.29,z-3.63,.73,.095,.06,DARK)
            else:
                for j in range(4):
                    m.box(x+j*1.67-3,BED,z-4.03,1.54,1.19,1.44,WOOD,3)
                    for off in (-.57,.57):
                        m.box(x+j*1.67-3+off,BED,z-3.29,.1,1.2,.09,DARK)
                if door.kind=='藏兵硐':
                    for j in range(9):
                        m.beam((x+j*.48-2,BED,z-4),(x+j*.48-1.3,BED+4.42,z-4),.066,CORD)
                else:pulley(m,x,BED+2.57,z-3.99,1.61)
            m.lamp(x+3.1,BED+1.25,z-4,scale=.81)
        x,z=self.goal
        # The inner chamber has a supported back wall and an identifiable desk.
        for side in (-1,1):
            for j in range(4):
                a=x+side*(3.45+.92*j)
                m.beam((a,BED,z-4.2),(a-.42*side,BED+5.5-.3*j,z-5.2),.28,PINE)
                m.block(a,z-4.5,.69,1.3)
            m.beam((x+side*6,BED+.7,z-3.92),(x+side*2.87,BED+5.44,z-4.61),.19,WOOD)
            for j in range(4):
                m.round(x+side*3.4,BED+.55*j,z-3,.62,.48,CORD,.57,10)
            m.block(x+side*3.4,z-3,1.22,1.22)
        m.box(x,BED+4.87,z-4.82,12.3,.44,.61,WOOD)
        m.box(x,BED+4.51,z-4.46,4.29,.86,.24,RED)
        for j in range(-2,3):
            m.box(x+.66*j,BED+4.68,z-4.3,.32,.46,.1,CORD)
        for j in range(9):
            m.beam((x-4.9,BED+.49*j,z-5.5),(x+4.9,BED+.49*j,z-5.5),.24,PINE,n=5)
        m.block(x,z-5.5,10,.62)
        if door.kind in ('槐谷旧硐','采石窟'):
            pulley(m,x-3.3,BED+2.77,z-4.09,1.42)
        elif door.kind=='藏兵硐':
            m.round(x-3.23,BED,z-3.96,.12,6.17,WOOD)
            textiles.hanging(m,x-3.17,BED+5.72,z-3.96,2.01,3.04,RED)
        for a in (-1,1):
            m.round(x+2.04*a,BED+1.31,z-2.13,.13,2.69,WOOD,.11)
            m.beam((x+a*2.32,BED+3.98,z-2.13),(x+a*1.36,BED+3.98,z-2.13),.11,WOOD)
        m.block(x,z-2.9,4.6,1.62)
        m.box(x,BED,z-2.9,4.37,1.26,1.47,PINE)
        m.box(x,BED+1.24,z-2.9,4.61,.18,1.61,WOOD,3)
        for j in (-1,1):m.lamp(x+j*1.65,BED+2.73,z-2.13,paper=0xfcc473)
        if door.kind in ('石经窟','采石窟'):
            m.box(x,BED+1.42,z-2.87,1.71,2.64,.5,0xbfab8d,ROCK)
            for j in range(4):
                for k in range(8-j%2):
                    m.box(x-.48+j*.32,BED+1.81+.26*k,z-2.61,.14,.13,.022,DARK)
        elif door.kind=='藏兵硐':
            for j in range(7):
                m.beam((x-.71+j*.23,BED+1.53,z-3.4),(x-.58+j*.23,BED+1.53,z-2.39),.105,CORD)
        else:
            for j in (-1,1):m.beam((x+j*.64,BED+1.54,z-3.38),(x+j*.64,BED+1.54,z-2.43),.122,CORD)
            m.box(x,BED+1.44,z-2.89,1.3,.022,1.02,0xeec880,3)
        self.add(m)
        # A paired lantern over the southern stairs matches the surface.
        arch=Mesh()
        steps(arch)
        for a in (-1,1):
            arch.block(2.1*a,.91,.5,.5)
            arch.box(2.1*a,0,.91,.46,4.5,.48,WOOD)
            arch.lamp(1.72*a,2.97,.7,paper=0xfcba45)
        arch.box(0,4.21,.91,5.12,.42,.52,PINE)
        self.add(arch,1,16,BED)
        for x,z in sorted(self.floor):
            pts=[(x+u,BED,z+v) for u,v in ((-1,-1),(-1,1),(1,1),(1,-1))]
            clearance.carve(self.walk,pts,self.blocked.get((x-1,z-1),0))

    def surface(self,x,z,prefer_y=None):
        a,b=floor(x/2)*2+1,floor((z+1)/2)*2
        if (a,b) in self.floor and not clearance.covered(self.blocked.get((a-1,b-1),0),x,z):
            return BED,'cave'


def panel(p,x,z,found,large):
    from .atlas import Image,ImageDraw,label,MILK,GOLD,W,H
    im=Image.new('RGB',(W,H) if large else (400,88),'#152626')
    draw=ImageDraw.Draw(im)
    draw.rectangle((5,5,im.width-6,im.height-6),outline='#a38954',width=2)
    if not large:
        label(draw,20,25,p.door.kind,26,MILK)
        label(draw,375,25,'M  硐图',16,GOLD,'ui','rm')
        text='点南侧双灯石阶返回地面' if z>9 else TRACES[p.door.kind]
        if found and z<=9:text=p.story if hypot(x-p.goal[0],z-p.goal[1])<5 else '已寻得'+p.item+'，沿路向南返回'
        label(draw,20,60,text,16,GOLD,'ui')
        return im
    def at(u,v):return 599+14*u,611+14*v
    # Trace the actual irregular chamber boundary. Retain the silhouette of
    # unvisited galleries in slate and pick out only the path walked in gold.
    for a in range(39,1110,56):draw.line((a,39,a,921),fill='#1a3030')
    for b in range(39,922,56):draw.line((39,b,1110,b),fill='#1a3030')
    draw.rectangle((39,39,1110,921),outline='#55645c')
    for r,color in ((28,'#213938'),(21,'#102324'),(16,'#88795a'),(14,'#425451')):
        for u,v in p.floor:
            a,b=at(u,v)
            draw.rectangle((a-r,b-r,a+r,b+r),fill=color)
    for u,v in p.floor:
        a,b=at(u,v)
        if any((u+i,v+j) in p.trail for i in range(-4,5,2) for j in range(-4,5,2) if i*i+j*j<=20):
            draw.rectangle((a-14,b-14,a+14,b+14),fill='#a88c56')
    for u,v in p.trail:
        a,b=at(u,v)
        draw.ellipse((a-4,b-4,a+4,b+4),fill='#f2d690')
    label(draw,106,93,'北',27,GOLD,'book','mm')
    draw.polygon([(106,117),(118,170),(106,159),(94,170)],fill=GOLD)
    if found:
        a,b=at(*p.goal)
        label(draw,a,b-41,p.item,26,MILK,'book','mm','#212b24')
    a,b=at(1,16)
    for i in (-28,28):draw.ellipse((a+i-8,b-8,a+i+8,b+8),fill='#ffbd57',outline=MILK,width=2)
    label(draw,a,b+72,'返回地面',26,MILK,'book','mm','#212b24')
    a,b=at(x,z)
    draw.ellipse((a-10,b-10,a+10,b+10),fill='#e85a33',outline=MILK,width=3)
    label(draw,1170,112,'地 下 舆 图',22,GOLD,'ui')
    label(draw,1170,183,p.door.kind,52,MILK)
    draw.line((1170,245,1530,245),fill='#a38954')
    for j,(name,ink) in enumerate((('所在位置','#e85a33'),('走过的巷道','#a88c56'),('未走的巷道','#425451'))):
        b=317+66*j
        draw.ellipse((1170,b-9,1188,b+9),fill=ink,outline=MILK)
        label(draw,1212,b,name,24,MILK,'ui')
    label(draw,1170,592,p.item+'  ·  已寻得' if found else '南端双灯为出口',28,GOLD)
    label(draw,1170,651,'点击灯下石阶返回',24,MILK,'ui')
    label(draw,1170,850,'M    收起硐图',23,GOLD,'ui')
    return im
