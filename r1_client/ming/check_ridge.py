"""Exercise the real cliff detour and export the paths for the local field guide."""
import json
import os
from importlib.util import spec_from_file_location, module_from_spec
from math import ceil, dist
from pathlib import Path
from tempfile import TemporaryDirectory

from r1_detour_paths import DetourPaths
from . import jingtong as jt
from .runtime import World
from .scale import METRES_PER_UNIT
from .scene import Patch

HERE = Path(__file__).resolve().parent
TOP = (203.815,-118.518)
BANK = (205.806,-153.162)
# Shared endpoints in the overlapping navigation windows. Coordinates
# are offsets from the capital, positive east and south.
LEGS = ((168,-90,(TOP,(143,-110),(144,-56))),
        (132,-36,((144,-56),(88,6))),
        (84,-38,((88,6),(81,-80))),
        (84,-114,((81,-80),(85,-152))),
        (114,-154,((85,-152),(145,-176))),
        (176,-148,((145,-176),BANK)))


def at(patch,point):
    x,z = jt.X+point[0],jt.Z+point[1]
    h,_ = patch.surface(x,z)
    return x,h,z


def walk():
    paths = []
    length = 0
    survey = {}
    for cx,cz,stops in ((204,-120,()),*LEGS):
        patch = Patch(jt.X+cx,jt.Z+cz)
        # Resolve overlaps in favour of the nearest sample window.
        for i in range(40,232,2):
            for j in range(-197,25,2):
                d = max(abs(i+1-cx),abs(j+1-cz))
                if d>100 or ((i,j) in survey and survey[i,j][0]<=d):
                    continue
                a,b = jt.X+i,jt.Z+j
                y = (patch.heights[a,b]+patch.heights[a+2,b+2])*.5
                kind = 2 if (a,b) in patch.water else int((a,b) in patch.steep)
                survey[i,j] = d,round(4*y)*4+kind
        with TemporaryDirectory() as tmp:
            nav = DetourPaths(triangles=patch.nav,session_dir=tmp,
                              exe_path=str(HERE.parent/'ming_nav.exe'))
            try:
                nav.require_running()
                if not stops:
                    top,bank = at(patch,TOP),at(patch,BANK)
                    drop = top[1]-bank[1]
                    assert nav.query(top,bank) is None and nav.last_error=='no path'
                    assert patch.surface(jt.X+204,jt.Z-130) is None
                    print('Direct crossing rejected. Height difference',round(drop,2))
                for a,b in zip(stops,stops[1:]):
                    start,end = at(patch,a),at(patch,b)
                    path = nav.query(start,end)
                    assert path and dist(start,path[0])<.65 and dist(end,path[-1])<.65,(a,b,path)
                    if paths:
                        assert dist(paths[-1][-1],path[0])<.65,(paths[-1][-1],path[0])
                    length += sum(dist(p,q) for p,q in zip(path,path[1:]))
                    paths.append(path)
                    print(a,b,'waypoints',len(path),'cumulative',round(length,1))
            finally:
                nav.close()
    assert len(paths)==7
    return dict(drop=round(drop*METRES_PER_UNIT,1),
                paths=[[[round(x-jt.X,2),round(z-jt.Z,2)] for x,y,z in leg] for leg in paths],
                relief=[[survey[i,j][1] for i in range(40,232,2)] for j in range(-197,25,2)],
                roads=[[(x,z) for x,z,_ in road] for road in (jt.MAIN,jt.HIGH,jt.TEMPLE)])


def drive(data):
    """Replan short moves along each leg, with the normal window changes."""
    spec=spec_from_file_location("driver",HERE.parent/'drive-d3d.py')
    mod=module_from_spec(spec)
    spec.loader.exec_module(mod)
    os.environ.update(R1_STREAM_SCENE='1',MING_CAPTURE='1',MING_START='古槐坡北崖',MING_HIDE_TITLE='1')
    with TemporaryDirectory() as folder:
        w=World()
        d=mod.Driver(session_id=os.getpid(),work_dir=folder,world=w)
        distance=0
        swaps=0
        try:
            assert not d.set_goal(jt.X+BANK[0],jt.Z+BANK[1],False)
            for k,leg in enumerate(data['paths']):
                for a,b in zip(leg,leg[1:]):
                    count=ceil(dist(a,b)/19)
                    for j in range(1,count+1):
                        x,z=[p+(q-p)*j/count for p,q in zip(a,b)]
                        if dist(d.pos[::2],(jt.X+x,jt.Z+z))<.28:continue
                        assert d.set_goal(jt.X+x,jt.Z+z,False),(k,d.pos,x,z)
                        for _ in range(700):
                            if not d.route:break
                            w.stream(d)
                            if w.pending:
                                w.pending.result(timeout=40)
                                w.stream(d)
                                swaps+=1
                            prev=d.pos
                            d.tick(1/60)
                            assert dist(d.pos,prev)<.38,(prev,d.pos)
                            distance+=dist(d.pos,prev)
                        assert not d.route and dist(d.pos[::2],(jt.X+x,jt.Z+z))<.6,(k,d.pos,x,z)
                print('stage',k+1,d.pos,round(distance,1),swaps,flush=True)
            assert dist(d.pos,at(w.patch,BANK))<.15
            assert swaps>=12
            return round(distance*METRES_PER_UNIT),swaps
        finally:
            w.close()
            d.detour.close()
            d._shm.close()


if __name__=='__main__':
    data = walk()
    data['metres'],data['swaps'] = drive(data)
    out = HERE/'preview'/'ridge-route.js'
    out.parent.mkdir(exist_ok=True)
    out.write_text('const survey = '+json.dumps(data,separators=(',',':'))+';\n',encoding='utf-8')
