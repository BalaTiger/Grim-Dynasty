"""Run the client's lower-Liao crossing, discovery and boat placement checks."""
from math import cos,sin
from . import youtun as n,youtun_art as art
from .check_liao import check_roads,verify
from .check_wild import single_goal
from .check_jianzhou import both_ways
from .crossings import milestones
from .regions import PATHS,locate
from .scene import Patch,TIDE
from .wilderness import world,plan

def placements(marks):
    sites=[m for group in marks.values() for m in group if m.road in n.KEYS]
    assert art.KINDS<={m.kind for m in sites}
    for kind in art.KINDS:
        for face,_,_ in art.site(kind).faces:
            assert all(abs(x)<=7 and abs(z)<=5.25 and -.5<=y<17 for x,y,z in face),kind
    for key in n.KEYS:
        for trail in plan(key).trails:
            assert any(m.camp==trail.name and m.kind==trail.model for m in sites),trail.name
    for m in sites:
        if m.camp in n.COURTS:
            area=locate(m.x,m.z)
            assert area.name==m.camp,(area.name,m)
            if m.camp in n.POSTS:assert area.control==n.POSTS[m.camp],m
    print(len(sites),'markers,',len(art.KINDS),'mesh types,',len(n.COURTS),'yards passed')

def snap(pt):return tuple(round(t/2)*2 for t in pt)

def river():
    for x,z,size,angle,rig in n.boats():
        p=Patch(*snap((x,z)),survey=True)
        c,s=cos(angle)*size,sin(angle)*size
        for u in (-6,0,6):
            for v in (-1,0,1):
                assert p.ground(x+c*u-s*v,z+s*u+c*v)<TIDE,(x,z,rig)
    road=PATHS[n.DELTA]
    def at(s,v):return world(road,(s,v))
    a,b,v=n.PONTOON
    p=Patch(*snap(at((a+b)/2,v)))
    for i in range(a,b+1):
        x,z=at(i,v)
        assert abs(p.surface(x,z)[0]-1.55)<.05
        if a+15<i<b-15:
            for d in (-12,12):assert p.surface(*at(i,v+d)) is None
    both_ways([at(s,v) for s in (a-10,a,a+33,b-21,b,b+10)])
    print(len(n.boats()),'boats afloat, both deck approaches passed')

def detours():
    for key,centre,mid,step in [(n.GRAIN,(307,-9),(307,7),(34,0)),
                                (n.DELTA,(709,-35),(709,-35),(34,0)),
                                (n.DELTA,(1321,82),(1309,82),(0,36)),
                                (n.DELTA,(1937,14),(1937,14),(0,36))]:
        road=PATHS[key]
        s,v=mid
        dx,dz=step
        single_goal(snap(world(road,centre)),world(road,(s-dx,v-dz)),
                    world(road,mid),world(road,(s+dx,v+dz)),(key,mid))

if __name__=='__main__':
    verify(n.KEYS,n.LINE,[row[0] for rows in n.SPANS.values() for row in rows])
    marks=milestones()
    count=check_roads(n,marks)
    assert count==sum(map(len,n.COURTS.values()))
    print(count,'placements passed')
    placements(marks)
    river()
    detours()
