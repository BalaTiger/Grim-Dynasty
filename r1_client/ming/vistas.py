"""Select landmarks in world coordinates, on the playable side of a view."""
from collections import deque
from math import hypot
from typing import NamedTuple
from . import jingtong as jt, wilderness as wild
from . import vista_art
from .models import Mesh

CAVES=('槐谷旧硐','藏兵硐','采石窟','石经窟')
MINE=(jt.X+197,jt.Z-156)
DIRS=((0,1),(1,0),(0,-1),(-1,0))
# A fixed survey window, unrelated to the patch that happens to render it.
# Cell coordinates are the south/east-positive minimum corner of a 2x2 tile.
STEP=58
RADIUS=40
RAYS=tuple((x,z) for x in range(-42,43,6) for z in range(-42,43,6)
           if 22**2<=x*x+z*z<=43**2)


class Sight(NamedTuple):
    x:int
    y:float
    z:int
    dx:int
    dz:int
    kind:str
    variant:int
    watch:tuple

    @property
    def door(self):
        return self.kind in CAVES

    def local(self,x,z):
        a,b=x-self.x,z-self.z
        return a*self.dz-b*self.dx,a*self.dx+b*self.dz

    def approached(self,p,pos):
        """Keep discoveries on the same dry approach, even across narrow cuts."""
        x,y,z=pos
        d=hypot(x-self.x,z-self.z)
        if d>=12 or abs(y-self.y)>=3 or self.local(x,z)[1]<=-1:return False
        n=int(d*2)+1
        for k in range(n):
            h=p.surface(x+(self.x-x)*k/n,z+(self.z-z)*k/n)
            if not h or h[1]!='ground':return False
        return True


def foundation(p):
    # A long detour, independently walked by check_ridge. Only this authored
    # site needs a new footprint. Keep the approach along the pond open.
    x,z=MINE
    if max(abs(x-p.cx),abs(z-p.cz))<120:
        m=Mesh()
        m.block(0,-5.1,15,7.8)
        p.add(m,x,z)


def witness(p,origin,landing,dx,dz,excluded):
    """Find a visible, reachable shoulder across an actual break in grade."""
    a,b=origin
    i,j=landing
    h=p.heights
    def inside(x,z):
        return abs(x-a)<=RADIUS and abs(z-b)<=RADIUS
    def level(x,z):
        return (h[x,z]+h[x+2,z+2])*.5
    def bank(x,z):
        return not any((x+a,z+b) in p.water for a,b in ((0,2),(0,-2),(-2,0),(2,0)))
    if landing in excluded or not inside(i,j) or not bank(i,j):return
    foot=level(i,j)
    options=set()
    for u,v in RAYS:
        if dx*u+dz*v<0:continue
        x,z=i+u,j+v
        if not inside(x,z) or (x,z) in excluded:continue
        top=level(x,z)
        if top<foot-4 or not bank(x,z):continue
        # Check intervening land at the height of the crown. The observer
        # stands on the upper bank, never on a waterfall or in the void.
        barrier=wet=0
        low=foot
        for k in range(1,16):
            t=k/16
            q,r=i+2*round(u*t/2),j+2*round(v*t/2)
            y=level(q,r)
            if y>(foot+6)*(1-t)+(top+2.3)*t:break
            low=min(y,low)
            wet+=4<=k<=12 and (q,r) in p.water
            barrier+=(q,r) in p.steep
        else:
            if wet>=2 or (barrier>=2 and top-low>=3.5):
                options.add((x,z))
    if not options:return
    # Prove a dry way round, even when sight lines cross a gorge. Reject
    # partially occupied tiles too. The proof may miss a narrow shortcut.
    seen={landing}
    todo=deque([landing])
    while todo:
        x,z=todo.popleft()
        if (x,z) in options:
            surface=p.surface(x+1,z+1)
            if surface and surface[1]=='ground':return x+1,z+1
        for cell in ((x-2,z),(x+2,z),(x,z-2),(x,z+2)):
            if cell not in seen and cell not in excluded and inside(*cell):
                seen.add(cell)
                todo.append(cell)


def survey(p):
    x,z=MINE
    if max(abs(p.cx-x),abs(p.cz-z))<92:
        y=p.surface(x,z)
        if y:yield Sight(x,y[0],z,0,1,CAVES[0],0,(jt.X+203.815,jt.Z-118.518))
    if not p.steep:return
    excluded=p.steep.union(p.water,p.blocked)
    bare=p.steep.difference(p.water,p.blocked)
    # Harvest just a handful of cliff feet per district. Neither matching
    # nor the ordering of candidates consumes the vegetation random stream.
    groups={}
    for i,j in bare:
        a,b=(i+STEP//2)//STEP*STEP,(j+1+STEP//2)//STEP*STEP-1
        if abs(a-i)>18 or abs(b-j)>18:continue
        if abs(a-p.cx)>62 or abs(b-p.cz)>62:continue
        if max(abs(a-x),abs(b-z))<86:continue
        for dx,dz in DIRS:
            u,v=i+2*dx,j+2*dz
            if (u,v) in excluded or (u+2*dx,v+2*dz) in excluded:continue
            if (i-2*dx,j-2*dz) not in bare:continue
            if p.heights[i,j]+p.heights[i+2,j+2]<p.heights[u,v]+p.heights[u+2,v+2]+1:continue
            if any((u+s*dz,v-s*dx) in excluded for s in (-2,2)):continue
            deep=all((u+s*dz-t*dx,v-s*dx-t*dz) in bare
                     for t in (2,4,6) for s in (-4,-2,0,2,4))
            rank=(((u*73856093)^(v*19349663))>>7)&65535
            groups.setdefault((a,b),[]).append((not deep,rank,u,v,dx,dz))
    for origin,choices in sorted(groups.items()):
        for shallow,rank,i,j,dx,dz in sorted(choices)[:12]:
            u,v=i+1,j+1
            if any(max(abs(t.x-u),abs(t.z-v))<66 for t in p.towns):continue
            if any(max(abs(a-u),abs(b-v))<22 for a,b in p.stations):continue
            if any(max(abs(a+jt.X-u),abs(b+jt.Z-v))<30 for _,a,b,*_ in jt.SITES):continue
            if any(abs(s.local(u,v)[0])<40 and abs(s.local(u,v)[1])<13 for s,_ in p.fields):continue
            if wild.track(u,v)[0]<4:continue
            if jt.local(u,v) and jt.road(u-jt.X,v-jt.Z)[0]<9:continue
            surface=p.surface(u,v)
            if not surface or surface[1]!='ground':continue
            watch=witness(p,origin,(i,j),dx,dz,excluded)
            if not watch:continue
            style=wild.terrain(u,v)
            if not shallow and (rank>>4)%3==0:
                kind='藏兵硐' if style in '塞松沙' else ('石经窟' if style in '峰茶林' else '采石窟')
            elif style in '堤海圩' and rank%3:kind='渔火杆'
            elif style in '塞沙松' and rank%3:kind='戍火台'
            else:kind=('悬钟','石灯塔','吊斗架','戍火台')[rank%4]
            yield Sight(u,surface[0],v,dx,dz,kind,(rank>>6)%8,watch)
            break


def install(p):
    p.sights=tuple(survey(p))
    for s in p.sights:
        if s.door:
            apron(p,s)
        vista_art.place(p,s)


def apron(p,s):
    """Wear the existing terrain, including its procedural grass mask. Preserve
    the biome selector in the low bit, including all copies on adjoining faces.
    The old mine's cart rut follows the last bend of the verified bank route.
    """
    mine=s.kind==CAVES[0]
    for i in range(s.x-(37 if mine else 9),s.x+10,2):
        for j in range(s.z-9,s.z+10,2):
            u,v=s.local(i,j)
            gap=hypot(u,v+.5)-3.3
            if mine:
                t=max(0,min(1,-u/32))
                gap=min(gap,hypot(u+32*t,v-1.6+3.6*t)-1.9)
            if gap>3:continue
            r=max(0,round(gap*18+100))&254
            for a,b,indices in ((0,0,(0,3)),(0,-2,(1,)),(-2,-2,(2,4)),(-2,0,(5,))):
                base=p.face_offsets.get((i+a,j+b))
                if base is None:continue
                for n in indices:
                    off=base+16*n+12
                    if 9<=p.mesh[off+3]&31<26:
                        p.mesh[off]=min(p.mesh[off],r|(p.mesh[off]&1))
