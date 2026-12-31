"""Test both levels with the shipping navigation process, including rotated ramps."""
from concurrent.futures import ProcessPoolExecutor
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from collections import Counter
from .scene import Patch
from .city_wall import CityWall,circuit
from .crossings import PLACES, city_spans, field_spans
from r1_detour_paths import DetourPaths

def city_probe(patch,wall,base,nav,leg):
    """Exercise the complete circuit, every inside stair and the underpasses."""
    x,z,h=wall.cx,wall.cz,wall.high
    ground_mask=set(wall.ground_mask())
    def at(a,b,y=0):return x+a,base+y,z+b
    mx,mz,x1,z1=wall.edges
    gates=[((0,38),(0,z1+2),(0,mz))]
    if wall.gate(0,-mz):gates.append(((0,-40),(0,-z1-2),(0,-mz)))
    for sign in (-1,1):
        if wall.gate(mx*sign,0):gates.append(((39*sign,0),((x1+2)*sign,0),(mx*sign,0)))
    for inside,outside,gate in gates:
        # A clear navigation tunnel must also be open in the artwork.
        # In particular, don't run palisade stakes across timber portals.
        u,v=gate
        radius=(6 if v>0 else 5)-.45
        for face,_,_ in circuit(wall.kind,wall.style,wall.town).faces:
            a,y,b=zip(*face)
            if min(y)>=2.05 or max(y)<=0:continue
            assert (min(a)>=u+radius or max(a)<=u-radius or
                    min(b)>=v+radius or max(b)<=v-radius),(wall,'obscured gate',face)
        passage=leg(nav,at(*inside),at(*outside))
        assert all(abs(y-base)<.81 for _,y,_ in passage),(wall,'tunnel',passage)
        assert patch.surface(x+gate[0],z+gate[1],base)==(base,'road')
        ascent=leg(nav,at(*outside),at(*gate,h))
        assert any(max(abs(a-x),abs(b-z))<36 for a,y,b in ascent),(wall,'outer entry',ascent)
    # Check both axes at all four corners, without assuming the lower
    # surface is reachable through the stone or through the bottom steps.
    corners=[(-mx,-mz),(mx,-mz),(mx,mz),(-mx,mz),(-mx,-mz)]
    for a,b in zip(corners,corners[1:]):
        for origin,target in ((a,b),(b,a)):
            patrol=leg(nav,at(*origin,h),at(*target,h))
            assert all(abs(y-base-h)<.81 for _,y,_ in patrol),(wall,'patrol',patrol)
        steps=max(abs(u-v) for u,v in zip(a,b))
        for n in range(steps+1):
            u=a[0]+(b[0]-a[0])*n//steps
            v=a[1]+(b[1]-a[1])*n//steps
            assert patch.surface(x+u,z+v)==(base+h,wall.kind),(wall,u,v)
            ij=((u//2)*2,((v+1)//2)*2-1)
            portal=wall.gate(ij[0]+1,ij[1]+1)
            assert (ij in ground_mask)!=portal,(wall,ij)
            if not portal:assert patch.surface(x+ij[0]+1,z+ij[1]+1,base) is None,(wall,ij)
    for flight in wall.stairs:
        foot=at(*flight.point(-2))
        top=at(*flight.point(23 if not flight.east else 22),h)
        for u,v in ((foot,top),(top,foot)):
            route=leg(nav,u,v)
            assert max(abs(flight.local(a-x,b-z)[1]) for a,_,b in route)<3,(wall,flight,route)
        for i in range(81):
            u,v=flight.point(i*.25)
            assert patch.surface(x+u,z+v)==(base+flight.rise(i*.25,h),wall.kind)
    return wall.kind

def probe(span):
    s=Patch(span.cx,span.cz) if isinstance(span,CityWall) else Patch(span.x,span.z)
    base=dict(s.spans)[span]
    h=span.high
    def point(u,v,y):
        x,z=span.point(u,v)
        return x,base+y,z
    def leg(nav,start,end):
        pts=nav.query(start,end)
        assert pts and dist(pts[-1],end)<.81,(span,start,end,pts and pts[-1])
        return pts
    with TemporaryDirectory() as tmp:
        nav=DetourPaths(triangles=s.nav,session_dir=tmp,
                        exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
        try:
            nav.require_running()
            if isinstance(span,CityWall):return city_probe(s,span,base,nav,leg)
            assert s.surface(span.x,span.z)[0]==base+h
            assert s.surface(span.x,span.z,base)[0]==base
            low=leg(nav,point(0,-8,0),point(0,8,0))
            assert all(abs(p[1]-base)<.81 for p in low),('lower',low)
            deck=point(0,0,h)
            for sign in (-1,1):
                end=point(sign*33,0,0)
                for i in range(120,137):
                    x,z=span.point(sign*i/4,0)
                    surface=s.surface(x,z)
                    assert surface and abs(surface[0]-base-span.height(i/4))<.03,('seam',i,sign,surface)
                ramp=leg(nav,end,deck)
                assert max(abs(span.local(x,z)[1]) for x,_,z in ramp)<4,('ramp',ramp)
            turn=leg(nav,point(0,0,0),deck)
            assert max(abs(span.local(x,z)[0]) for x,_,z in turn)>26,('jump',turn)
            return span.kind
        finally:nav.close()

def samples():
    for p in PLACES.values():
        for s in city_spans(p):
            if s.kind!='bridge':yield s
    for group in field_spans().values():yield from group

if __name__=='__main__':
    full='--all' in sys.argv
    selected={}
    for s in samples():selected.setdefault(s.kind,s)
    spans=list(samples()) if full else list(selected.values())
    if '--cities' in sys.argv:spans=[s for s in samples() if isinstance(s,CityWall)]
    passed=Counter()
    failed=[]
    with ProcessPoolExecutor(4) as pool:
        jobs=[(s,pool.submit(probe,s)) for s in spans]
        for s,j in jobs:
            try:passed[j.result()]+=1
            except Exception as e:
                print(s,repr(e)[:270],flush=True)
                failed.append(s)
    print(sum(passed.values()),'layered crossings passed',passed,'failures',len(failed))
    assert not failed
