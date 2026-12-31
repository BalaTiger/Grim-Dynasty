"""Check Ningjin and the north road out of Beijing, including the boat bridge."""
from . import beilu as n, beilu_art as art
from .check_liao import check_roads,verify
from .check_jianzhou import both_ways
from .check_wild import single_goal
from .crossings import milestones
from .wilderness import PATHS,PLANS,plan,world
from .world import PLACES,island
from .jingtong import KEY as JINGTONG
from .regions import locate
from .scene import Patch,TIDE
from .models import MODEL_MATERIALS

def yards(marks):
    sites=[m for group in marks.values() for m in group if m.road in n.KEYS]
    assert art.KINDS<={m.kind for m in sites}
    for kind in art.KINDS:
        for face,color,mat in art.site(kind).faces:
            assert isinstance(color,int) and isinstance(mat,int) and mat in MODEL_MATERIALS,(kind,mat)
            assert all(abs(x)<=7 and abs(z)<=5.25 and -.5<=y<17 for x,y,z in face),kind
    for m in sites:
        if m.camp in n.COURTS:
            place=locate(m.x,m.z)
            assert place.name==m.camp,(m,place)
            assert place.control==('后金' if m.camp=='林间暗哨' else '明军'),m
    print(len(sites),'markers,',len(art.KINDS),'new meshes,',len(n.COURTS),'yards passed',flush=True)

def bridge():
    r=PATHS[n.BRIDGE]
    a,b,v=n.PONTOON
    def pt(s,d=0):return world(r,(s,v+d))
    cx,cz=(round(x/2)*2 for x in pt((a+b)/2))
    for delta in (-24,0,24):
        patch=Patch(cx,cz+delta)
        for s in range(a,b+1):
            for lane in (-3,0,3):
                x,z=pt(s,lane)
                assert locate(x,z).name=='凌水浮梁',(s,lane)
                surface=patch.surface(x,z)
                assert surface and abs(surface[0]-1.55)<.02,(s,lane,delta,surface)
        for shift in (-11,11):
            x,z=pt(132,shift)
            assert patch.ground(x,z)<TIDE and not patch.surface(x,z),(x,z,delta)
    both_ways([pt(a-9),pt(a),pt(b),pt(b+9)])
    print('凌水浮梁 both banks and three loading centres passed',flush=True)

def inventory():
    mainland={p.name for p in PLACES.values() if p.region=='辽东' and island(p.xy)==0}
    offshore={p.name for p in PLACES.values() if p.region=='辽东'}-mainland
    roads=[k for k in PATHS if mainland.intersection(k)]
    pending=[k for k in roads if k not in PLANS]
    assert not pending,pending
    assert not mainland.difference(x for k in roads for x in k)
    print('辽东',len(roads),'authored roads',sum(len(PATHS[k].zones) for k in roads),
          'zones',sum(len(plan(k).trails) for k in roads),'trails. Offshore:',sorted(offshore))
    print('All roads',len(PATHS),'authored',len(PLANS)+1,'regional',
          sum(k not in PLANS and k!=JINGTONG for k in PATHS),flush=True)

def detours():
    for k,(s,v),(ds,dv) in [(n.BRIDGE,(133,6),(24,0)),(n.ORCHARD,(163,4),(37,0)),
                             (n.PLAIN,(369,17),(0,34)),(n.VALLEY,(494,107),(0,35))]:
        def point(t):return world(PATHS[k],(s+t*ds,v+t*dv))
        centre=tuple(round(x/2)*2 for x in point(0))
        single_goal(centre,point(-1),point(0),point(1),k)

if __name__=='__main__':
    inventory()
    towns=list(dict.fromkeys(town for key in n.KEYS for town in key))
    verify(n.KEYS,towns,art.GATES)
    marks=milestones()
    assert check_roads(n,marks)==sum(map(len,n.COURTS.values()))
    yards(marks)
    bridge()
    detours()
