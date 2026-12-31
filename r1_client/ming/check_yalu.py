"""Run with python -m ming.check_yalu from r1_client."""
from math import dist
from . import yalu as n, yalu_art as art, liao
from .check_liao import verify, check_roads
from .check_jianzhou import both_ways
from .check_wild import single_goal
from .crossings import milestones
from .regions import PATHS, locate, progress
from .world import PLACES
from .scene import Patch, TIDE
from .wilderness import features, world, track, plan

def shore():
    a,b=PLACES['镇江堡'].xy
    pier=Patch(a+56,b+110)
    x,z=n.RIVER_WALK[-1]
    area=locate(a+x,b+z)
    assert area.name=='鸭绿江渡' and area.control==liao.MARCH
    percent=[progress(area,a+u,b+v) for u,v in n.RIVER_WALK]
    assert percent==sorted(percent) and percent[0]==0 and percent[-1]==100
    assert pier.surface(a+x,b+z) and not pier.surface(a+x+22,b+z)
    for u,v,kind in n.WHARF:
        assert track(a+u,b+v)[0]>10 and features(a+u,b+v)[1]>1.25,kind
    for i,(x,z,angle,kind) in enumerate(n.boats()):
        assert all(dist((x,z),(u,v))>13 for u,v,*_ in n.boats()[:i])
        p=Patch(round(x/2)*2,round(z/2)*2)
        assert p.ground(x,z)<TIDE and p.surface(x,z) is None,(x,z,kind)
    both_ways([(a+u,b+v) for u,v in [(0,33),*n.RIVER_WALK]])
    print('Landing access, moorings and river channel passed',flush=True)

def check():
    marks=milestones()
    sites=[m for g in marks.values() for m in g if m.road in n.KEYS]
    kinds={m.kind for m in sites}
    assert art.KINDS<=kinds,art.KINDS-kinds
    for kind in art.KINDS:
        for pts,_,_ in art.site(kind).faces:
            assert all(abs(x)<=7 and abs(z)<=5.25 for x,_,z in pts),kind
    for m in sites:
        assert features(m.x,m.z)[1]>1.12,m
    r=PATHS[n.RIVER]
    outposts={t.name for t in plan(n.RIVER).trails
              if locate(*world(r,t.target)).control==liao.MING}
    assert outposts==n.LANDINGS,outposts
    assert not any(c==liao.MING for c in n.SIDES[n.RIVER])
    assert liao.side(n.RIVER,430/r.length)==liao.JIN
    channels={name:line for name,_,line in n.channels(PATHS)}
    assert channels['草河上源'][-1]==channels['草河'][0]
    assert channels['草河'][-1]==channels['草河下段'][0]
    assert ('凤凰城','辽阳') not in PATHS and ('辽阳','凤凰城') not in PATHS
    for key in n.KEYS:
        heights=[]
        for point in plan(key).main:
            x,z=world(PATHS[key],point)
            heights.append(Patch(round(x/2)*2,round(z/2)*2,survey=True).ground(x,z))
        assert max(heights)-min(heights)>9,(key,heights)
    shore()
    def at(v):return world(PATHS[n.PASS],(146,v))
    single_goal(tuple(round(a/2)*2 for a in at(-16)),at(-42),at(-16),at(12),'Liaoyang pool')
    verify(n.KEYS,n.LINE,n.STYLES.values())
    count=check_roads(n,marks)
    print(len(sites),'marks,',count,'placements in',len(n.COURTS),'yards,',len(art.KINDS),'models,',len(n.boats()),'boats')

if __name__=='__main__':check()
