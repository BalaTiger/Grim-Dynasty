"""Exercise every eastern branch in both directions with the production Recast build."""
from concurrent.futures import ProcessPoolExecutor
from math import ceil, dist
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from .frontier import KEYS
from . import liao
from .scene import Patch
from .wilderness import plan, world, PATHS
from r1_detour_paths import DetourPaths

def probe(key,i):
    branch=plan(key).trails[i]
    points=[world(PATHS[key],pt) for pt in branch.points]
    targets=[points[0]]
    for a,b in zip(points,points[1:]):
        n=ceil(dist(a,b)/55)
        targets.extend(tuple(x+(y-x)*j/n for x,y in zip(a,b)) for j in range(1,n+1))
    for a,b in zip(targets,targets[1:]):
        patch=Patch(*(round((x+y)/4)*2 for x,y in zip(a,b)))
        def at(x,z):
            sh=patch.surface(x,z,-100)
            assert sh,(branch.name,'surface',x,z)
            return x,sh[0],z
        with TemporaryDirectory() as folder:
            nav=DetourPaths(triangles=patch.nav,session_dir=folder,
                            exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
            try:
                try:
                    nav.require_running()
                except RuntimeError as exc:
                    raise RuntimeError(f'{key} {branch.name} {a} -> {b}: {exc}') from exc
                for start,end in ((at(*a),at(*b)),(at(*b),at(*a))):
                    path=nav.query(start,end)
                    assert path and dist(path[-1],end)<.8,(branch.name,start,end,path and path[-1])
            finally:nav.close()
    return 2*(len(targets)-1)

def tidal_detour():
    road=PATHS['中前所','前屯卫']
    patch=Patch(*(round(t/2)*2 for t in road.point(267/road.length)))
    def at(s):
        x,z=road.point(s/road.length)
        return x,patch.surface(x,z)[0],z
    assert patch.surface(*road.point(267/road.length)) is None
    with TemporaryDirectory() as folder:
        nav=DetourPaths(triangles=patch.nav,session_dir=folder,
                        exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
        try:
            nav.require_running()
            a,b=at(244),at(292)
            path=nav.query(a,b)
            assert path and dist(path[-1],b)<.8
            length=sum(dist(u,v) for u,v in zip(path,path[1:]))
            assert length>dist(a,b)+5
            print('Tidal inlet:',round(length,1),'vs 48 direct')
        finally:nav.close()

if __name__=='__main__':
    selected=next((roads for flag,roads in (('--qianshan',liao.qianshan.KEYS),('--haizhou',liao.haizhou.KEYS),('--youtun',liao.youtun.KEYS),('--yizhou',liao.yizhou.KEYS),('--yalu',liao.yalu.KEYS),('--liaonan',liao.south.KEYS),('--liaobei',liao.north.KEYS),('--jianzhou',liao.east.KEYS),
                    ('--beilu',liao.beilu.KEYS),('--xifeng',liao.xifeng.KEYS),('--liao',liao.KEYS)) if flag in sys.argv),KEYS)
    if selected is KEYS:tidal_detour()
    with ProcessPoolExecutor(4) as pool:
        tasks=[pool.submit(probe,key,i) for key in selected for i,_ in enumerate(plan(key).trails)]
        failed=total=0
        for task in tasks:
            try:total+=task.result()
            except Exception as e:
                print(repr(e),flush=True)
                failed+=1
        print(len(tasks)-failed,'trails passed',total,'queries',failed,'failed')
        assert not failed
