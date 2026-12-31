"""Sample one world-aligned window on every road, then query real Recast paths."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from r1_detour_paths import DetourPaths
from . import wilderness as wild, vistas
from .scene import Patch

HERE=Path(__file__).resolve().parent


def inspect(key):
    road=wild.PATHS[key]
    plan=wild.plan(key)
    pos=plan.trails[len(plan.trails)//2].target if plan.trails else plan.point(road.length*.5)
    x,z=wild.world(road,pos)
    step=vistas.STEP
    cx,cz=round(x/step)*step,round(z/step)*step
    try:
        p=Patch(cx,cz)
    except ValueError as e:
        if 'no accessible ground' not in str(e):raise
        return [key,cx,cz,None]
    results=[]
    for s in p.sights:
        if s.kind==vistas.CAVES[0]:continue # check_ridge drives the multi-window detour
        if max(abs(s.x-cx),abs(s.z-cz))>22:continue
        a,b=s.watch
        first,last=p.surface(a,b),p.surface(s.x,s.z)
        ok=first and last and first[1]==last[1]=='ground'
        if ok:
            start,end=(a,first[0],b),(s.x,s.y,s.z)
            with TemporaryDirectory() as tmp:
                nav=DetourPaths(triangles=p.nav,session_dir=tmp,exe_path=str(HERE.parent/'ming_nav.exe'))
                try:
                    nav.require_running()
                    route=nav.query(start,end)
                    ok=route and dist(route[0],start)<.65 and dist(route[-1],end)<.65
                finally:
                    nav.close()
        results.append((s.kind,s.x,s.z,a,b,bool(ok)))
    return [key,cx,cz,results]


def main():
    with ProcessPoolExecutor(max_workers=5) as pool:
        samples=[]
        for row in pool.map(inspect,wild.PATHS,chunksize=2):
            samples.append(row)
            if len(samples)%50==0:print('samples',len(samples),flush=True)
    matches=[r for *_,sites in samples for r in sites or ()]
    report={'windows':len(samples),'empty_terrain':sum(row[-1] is None for row in samples),
            'targets':dict(Counter(row[0] for row in matches)),
            'paths':len(matches),'failed':[r for r in matches if not r[-1]]}
    print(report)
    out=HERE.parent/'native/zig-cache/ming/vista-routes.json'
    out.write_text(json.dumps(dict(report=report,samples=samples),ensure_ascii=False),encoding='utf8')
    assert not report['failed']


if __name__=='__main__':
    main()
