"""Regression checks for the northern loop between Jinzhou and Guangning."""
from . import yizhou as n, yizhou_art as art
from .check_liao import verify,check_roads
from .check_wild import single_goal
from .crossings import milestones
from .regions import PATHS,locate
from .wilderness import plan,world
from .scene import Patch

def check_sites(marks):
    sites=[m for group in marks.values() for m in group if m.road in n.KEYS]
    assert art.KINDS<={m.kind for m in sites}
    for kind in art.KINDS:
        for face,_,_ in art.site(kind).faces:
            for x,_,z in face:
                assert abs(x)<=7 and abs(z)<=5.25,(kind,x,z)
    owners=n.CAMPS|n.POSTS
    assert set(owners)<={m.camp for m in sites}
    for m in sites:
        if m.camp in n.COURTS or m.camp in owners:
            area=locate(m.x,m.z)
            assert area.name==m.camp,(m,area)
            if m.camp in owners:assert area.control==owners[m.camp],(m,area)
    print(len(sites),'markers,',len(art.KINDS),'meshes,',len(n.CAMPS),'camp titles passed')

def check_ridge():
    road=PATHS[n.FOREST]
    def at(s):
        x,z=world(road,plan(n.FOREST).point(s))
        return Patch(round(x/2)*2,round(z/2)*2,survey=True).ground(x,z)
    ford,foot,passage,east,gate=map(at,(218,463,830,985,1110))
    assert ford+5<foot<passage-20 and gate+12<east<passage-12
    assert passage-max(ford,gate)>35
    print('River to east gate',*[round(y,2) for y in (ford,foot,passage,east,gate)])

def check_detours():
    for key,pond,s,label in [(n.STEPPE,(153,8),149,'Jinzhou'),(n.FOREST,(1229,-6),1221,'Guangning')]:
        road=PATHS[key]
        centre=tuple(round(x/2)*2 for x in world(road,pond))
        start,obstacle,end=[world(road,(s,pond[1]+v)) for v in (-36,0,36)]
        single_goal(centre,start,obstacle,end,label)

if __name__=='__main__':
    verify(n.KEYS,n.LINE,n.STYLES.values())
    marks=milestones()
    count=check_roads(n,marks)
    assert count==sum(map(len,n.COURTS.values()))
    print(len(n.COURTS),'courts,',count,'placements passed')
    check_sites(marks)
    check_ridge()
    check_detours()
