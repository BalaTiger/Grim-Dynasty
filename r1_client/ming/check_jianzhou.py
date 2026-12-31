"""Exercise hill towns, the six access paths and the riverbank hamlets."""
from math import ceil,dist
from pathlib import Path
from tempfile import TemporaryDirectory
from . import jianzhou as j
from .check_liao import verify
from .crossings import cells,milestones
from .wilderness import PATHS,world,plan,track,features,distance_to
from .scene import Patch
from r1_detour_paths import DetourPaths

def both_ways(points):
    for a,b in zip(points,points[1:]):
        n=ceil(dist(a,b)/48)
        origin=a
        for i in range(1,n+1):
            end=tuple(x+(y-x)*i/n for x,y in zip(a,b))
            patch=Patch(*(round((x+y)/4)*2 for x,y in zip(origin,end)))
            def at(x,z):
                surface=patch.surface(x,z)
                assert surface,(x,z)
                return x,surface[0],z
            with TemporaryDirectory() as tmp:
                nav=DetourPaths(triangles=patch.nav,session_dir=tmp,
                                exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
                try:
                    nav.require_running()
                    for p,q in ((origin,end),(end,origin)):
                        path=nav.query(at(*p),at(*q))
                        assert path and dist(path[-1],at(*q))<.8,(p,q,path and path[-1])
                finally:nav.close()
            origin=end

def check():
    verify(j.KEYS,j.LINE,j.SPANS.values())
    marks=milestones()
    count=0
    for key in j.KEYS:
        r=PATHS[key]
        p=plan(key)
        a,b=j.approaches(key,r.length)
        for approach in (a,b):
            assert any(distance_to(t.points,*approach[-1])<.01 for t in p.trails)
        # The intermediate goal selects the upper deck explicitly.
        both_ways([world(r,t) for t in a[::-1]+[(r.length/2,0)]+b])
        for trail in p.trails:
            x,z=map(round,world(r,trail.target))
            for dx,dz,kind in j.COURTS.get(trail.name,()):
                u,v=x+dx,z+dz
                assert any(m.kind==kind for m in cells(marks,u,v,0))
                assert track(u,v)[0]>=10 and features(u,v)[1]>=1.25,(trail.name,kind,u,v)
                assert not any(abs(m.z-v)<13 and (m.x,m.z)!=(u,v) for m in cells(marks,u,v,16))
                count+=1
            if trail.model in ('晒鱼棚','木排','水碓'):
                shore=[m for m in cells(marks,x,z,36) if m.kind==trail.model]
                assert shore and min(features(m.x,m.z)[1] for m in shore)<1.87,trail.name
    print(count,'courtyard sites clear, both directions over all three high paths passed')

if __name__=='__main__':check()
