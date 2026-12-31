"""Cross-check visible side lanes and open landmarks against the live navmesh.

Run from r1_client with python -m ming.audit_clearance [--all].
Candidate lanes come from authored dimensions, before any rasterisation.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import dist
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from .scene import Patch,town_mesh,PLACES,liao,jt,TIDE
from .crossings import milestones
from .models import foundations,narrow_slots
from .terrain_study import steep
from . import clearance
from r1_detour_paths import DetourPaths

def lanes(place):
    bounds=list(foundations(place,town_mesh(place)))
    assert not list(narrow_slots(bounds)),place
    result=set()
    for swap in (False,True):
        if swap:bounds=[(b,a,d,c) for a,b,c,d in bounds]
        for a,b,c,d in bounds:
            for e,f,g,h in bounds:
                if not 2.25<=e-c<=6:continue
                lo,hi=max(b,f),min(d,h)
                if hi-lo<.25:continue
                mid=round((e+c)*2)*.25
                if abs(mid)>42:continue
                along=(lo+hi)*.5
                start=max(-42,along-5,lo-1.5)
                end=min(42,along+5,hi+1.5)
                # Require a full unit to every other visible obstacle.
                # Stop the test segment short of a third building.
                for x,z,u,v in bounds:
                    if x-1<mid<u+1:
                        if v<=along:start=max(start,v+1)
                        elif z>=along:end=min(end,z-1)
                        else:break
                else:
                    if end-start>=3:
                        result.add(((start,mid),(end,mid)) if swap else ((mid,start),(mid,end)))
    return sorted(result)

def check_segment(patch,nav,a,b,base):
    # A short clear lane should cross directly in both directions, at ground
    # height, and should remain available to picking along its entire length.
    for i in range(21):
        x,z=(u+(v-u)*i/20 for u,v in zip(a,b))
        below=patch.surface(x,z,base)
        assert below and abs(below[0]-base)<.15,(x,z,below,base)
    for start,end in ((a,b),(b,a)):
        goal=end[0],base,end[1]
        route=nav.query((start[0],base,start[1]),goal)
        assert route and dist(route[-1][::2],end)<.26,(start,end,route and route[-1])
        assert max(abs(y-base) for x,y,z in route)<.8,(a,b,route)
        assert sum(dist(u,v) for u,v in zip(route,route[1:]))<=dist(a,b)+.4,(a,b,route)

def probe(name):
    os.environ['R1_STREAM_SCENE']='1'
    p=PLACES[name]
    patch=Patch(p.x,p.z)
    base=liao.TERRACES.get(name,0.)
    pairs=lanes(p)
    if p.kind=='capital':
        pairs.append(((19,15),(30,15)))
    with TemporaryDirectory() as folder:
        nav=DetourPaths(triangles=patch.nav,session_dir=folder,
                        exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
        try:
            nav.require_running()
            for pair in pairs:
                a,b=((x+p.x,z+p.z) for x,z in pair)
                check_segment(patch,nav,a,b,base)
        finally:nav.close()
    return len(pairs)

OPEN=('牌坊','山亭','驿亭','柳亭')

def landmark(mark):
    # Inspect the complete 1.5-unit centre strip from just outside one
    # row of columns to the other. Evaluate the actual pad heights and
    # water/slope rules, in addition to the column footprints.
    x,z=mark.x,mark.z
    patch=Patch(x//2*2,z//2*2,survey=True)
    patch.roadside()
    if mark.road==jt.KEY:
        from .jingtong_art import place
        for a,b,c,d in place(mark.kind).blocks:
            clearance.box(patch.blocked,x+a,z+b,x+c,z+d)
    extent=2 if mark.kind=='牌坊' else 4
    seen=set()
    for u in range(x*4-3,x*4+3):
        for v in range((z-extent)*4,(z+extent)*4):
            i,j=u//8*2,(v+4)//8*2-1
            assert not clearance.covered(patch.blocked.get((i,j),0),u/4,v/4),(mark,'object')
            if (i,j) in seen:continue
            seen.add((i,j))
            heights=[patch.ground(a,b) for a,b in ((i,j),(i,j+2),(i+2,j+2),(i+2,j))]
            if steep(heights) or sum(heights[::2])*.5<TIDE+.12 or not patch.terrain(i+1,j+1)[2]:
                return mark,(i-x,j-z),tuple(round(h,2) for h in heights)

def audit(all_towns=True):
    names=list(PLACES) if all_towns else ['京师','南京','宁远','沈阳','苏州府','凤凰城','旅顺口']
    marks=[m for group in milestones().values() for m in group if m.kind in OPEN]
    failed=[]
    total=0
    with ProcessPoolExecutor(4) as pool:
        if '--towns' not in sys.argv:
            for issue in pool.map(landmark,marks,chunksize=20):
                if issue:failed.append(issue)
            print('Openings',Counter(m.kind for m in marks),'failed',len(failed),failed[:4],flush=True)
        if '--sites' not in sys.argv:
            jobs={n:pool.submit(probe,n) for n in names}
            for n,job in jobs.items():
                try:total+=job.result()
                except Exception as exc:
                    if len(failed)<10:print(n,repr(exc)[:450],flush=True)
                    failed.append(n)
            print(len(names),'towns,',total,'lanes checked in both directions',flush=True)
    assert not failed,(len(failed),failed[:3])

if __name__=='__main__':audit('--all' in sys.argv)
