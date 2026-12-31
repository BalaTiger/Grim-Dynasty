"""Run with python -m ming.verify [--all] from r1_client. No window required."""
from collections import Counter
from math import dist
import os, sys, tempfile, importlib.util, time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from .world import PLACES, ROADS, island, WIDTH, LAND
from .scene import Patch
from .city_wall import CityWall
from .runtime import World
from .regions import PATHS, locate, progress
from . import jingtong as jt, liao
from math import ceil
from .crossings import milestones, city_spans, field_spans
from r1_detour_paths import DetourPaths

def probe(n):
    os.environ['R1_STREAM_SCENE']='1'
    p=PLACES[n]
    x,z=p.xy
    s=Patch(x,z)
    base=liao.TERRACES.get(n,0.)
    # Same limits as receiveMing, including expanded visual triangles.
    assert 0<len(s.mesh)//16<=4_000_000,(n,len(s.mesh)//16)
    assert 0<len(s.pick)//36<=180_000,(n,len(s.pick)//36)
    assert s.surface(x,z+8)==(base,'ground'),n
    with tempfile.TemporaryDirectory() as folder:
        nav=DetourPaths(triangles=s.nav,session_dir=folder,
                        exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
        try:
            nav.require_running()
            def route(ax,az,bx,bz,by=0):
                pts=nav.query((x+ax,base,z+az),(x+bx,base+by,z+bz))
                if not pts or dist(pts[-1][::2],(x+bx,z+bz))>.6:
                    raise AssertionError((n,(ax,az,bx,bz),pts and pts[-1]))
                return pts
            route(0,8,0,44)
            wet=p.bridge and s.surface(x,z-6,base) is None
            from .waterways import berth
            bank=-5 if berth(p) and berth(p).side>0 else 5
            low=route(0,8,bank if wet else 0,-16)
            assert max(abs(b-base) for a,b,c in low)<.61,n
            if p.bridge:
                top=route(0,8,0,-6,5)
                assert top[-1][1]>base+4.8 and max(abs(a-x) for a,b,c in top)>21,n
                route(-22,-6,22,-6)
        finally: nav.close()
    return n

def check_valley():
    # Test a single click across the river, not a waypoint on a bridge.
    # A straight crossing would be 42 units long and enter deep water.
    patch=Patch(jt.X+444,jt.Z)
    def at(u,v):
        x,z=jt.X+u,jt.Z+v
        return x,patch.surface(x,z)[0],z
    with tempfile.TemporaryDirectory() as tmp:
        nav=DetourPaths(triangles=patch.nav,session_dir=tmp,
                        exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
        try:
            nav.require_running()
            end=at(456,-14)
            path=nav.query(at(414,-14),end)
            assert path and dist(path[-1],end)<.7 and min(z-jt.Z for x,y,z in path)<-31,path
            assert patch.surface(jt.X+447,jt.Z) is None
            for a,b in zip(jt.MILL,jt.MILL[1:]):
                if b[1]>48:continue
                goal=at(*b[:2])
                pts=nav.query(at(*a[:2]),goal)
                assert pts and dist(pts[-1],goal)<.8,(a,b,pts)
            print('North bridge detour',round(sum(dist(a,b) for a,b in zip(path,path[1:])),1),'vs 42 direct')
        finally:nav.close()
    crest=Patch(jt.X+154,jt.Z)
    rejected=[x for x in range(112,196,2) if (jt.X+x,jt.Z-1) in crest.steep]
    assert len(rejected)>9 and all(crest.surface(jt.X+x+1,jt.Z) is None for x in rejected)
    # Adjacent streaming windows reconstruct identical elevations and masks.
    neighbour=Patch(jt.X+178,jt.Z)
    for u in range(132,201,2):
        for v in range(-51,52,2):
            pt=(jt.X+u,jt.Z+v)
            assert crest.heights[pt]==neighbour.heights[pt]
            assert (pt in crest.steep)==(pt in neighbour.steep)
    print('Old straight line cut by',len(rejected),'steep cells. Overlap passed.')

def traverse_layers(driver,w):
    # Isolated fixtures outside the interactive spawn/stream path. Exercise
    # the actual motion integrator as well as the Recast queries in check_layers.
    cases=[next(s for s in city_spans(PLACES[n]) if s.kind!='bridge')
           for n in ('京师','宁远','沈阳')]
    for kind in ('cliff','pass','gallery','junction'):
        cases.append(next(s for group in field_spans().values() for s in group if s.kind==kind))
    for s in cases:
        city=isinstance(s,CityWall)
        w.adopt(driver,w.build(s.cx,s.cz) if city else w.build(s.x,s.z))
        base=dict(w.patch.spans)[s]
        def at(u,v):
            x,z=s.point(u,v)
            return x,driver.surface(x,z)[0],z
        driver.pos=at(0,-8)
        def move(u,v):
            goal=at(u,v)
            assert driver.set_goal(goal[0],goal[2],False),(s,driver.pos,goal)
            points=[]
            while driver.route and len(points)<1800:
                prev=driver.pos
                driver.tick(1/60)
                assert dist(driver.pos,prev)<.38,(s,prev,driver.pos)
                points.append(driver.pos)
            assert dist(driver.pos,goal)<.1,(s,driver.pos,goal)
            return points
        # The terrain beyond the gate starts rising/falling outside the city.
        under=[y for x,y,z in move(0,8) if abs(s.local(x,z)[1])<3]
        assert under and all(abs(y-base)<.05 for y in under),s
        path=move(0,0)
        if city:
            assert any(max(abs(x-s.cx),abs(z-s.cz))<36 for x,y,z in path),('stairs',s)
            assert abs(driver.pos[1]-base-s.high)<.05,s
            for dx,dz in ([(46,-46),(-46,-46),(-46,46),(46,46)] if s.royal else
                          [(46,46),(46,-46),(-46,-46),(-46,46)]):
                route=move(*s.local(s.cx+dx,s.cz+dz))
                assert all(abs(y-base-s.high)<.05 for _,y,_ in route),('patrol',s)
            # Walk down into the inner street, then back out through the gate.
            move(*s.local(s.cx,s.cz+18))
            assert abs(driver.pos[1]-base)<.05,s
            move(0,8)
            continue
        assert max(abs(s.local(x,z)[0]) for x,y,z in path)>26,s
        assert abs(driver.pos[1]-base-s.high)<.05,s
        move(33,0)
        path=move(-33,0)
        assert max(y for x,y,z in path)>base+s.high-.05,s
    print('Driver over and under:',[s.kind for s in cases])

def patrol_beijing(driver,w):
    """A loaded window typically holds only part of a wall when on patrol."""
    wall=next(s for s in city_spans(PLACES['京师']) if isinstance(s,CityWall))
    h=wall.high
    changes=0
    def go(u,v,level,on_top=False):
        nonlocal changes
        goal=wall.cx+u,level,wall.cz+v
        assert driver.set_goal(goal[0],goal[2],False),(driver.pos,goal)
        for _ in range(360):
            if not driver.route:break
            before=driver.pos
            prev=w.patch
            w.stream(driver)
            if w.pending:
                w.pending.result(timeout=20)
                w.stream(driver)
            if w.patch is not prev:
                changes+=1
                assert driver.pos==before and driver.route
                assert abs(driver.surface(before[0],before[2],before[1])[0]-before[1])<.01
            driver.tick(1/30)
            assert dist(driver.pos,before)<.5,(before,driver.pos)
            if on_top:assert abs(driver.pos[1]-h)<.05,driver.pos
        assert dist(driver.pos,goal)<.28,(driver.pos,goal)
    go(9,21,0)
    go(9,46,h)
    path=[(9,46),(46,46),(46,-46),(-46,-46),(-46,46),(9,46)]
    for a,b in zip(path,path[1:]):
        count=ceil(dist(a,b)/24)
        for i in range(1,count+1):
            go(a[0]+(b[0]-a[0])*i/count,a[1]+(b[1]-a[1])*i/count,h,True)
    go(-9,46,h,True)
    go(-9,21,0)
    assert changes>=12,changes
    print('京师 full patrol, two interior stairs,',changes,'patches passed',flush=True)

def travel():
    spec=importlib.util.spec_from_file_location("drive",Path(__file__).resolve().parents[1]/'drive-d3d.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    os.environ.update(R1_STREAM_SCENE='1',MING_START='苏州府')
    os.environ.pop('MING_CAPTURE',None)
    with tempfile.TemporaryDirectory() as folder:
        w=World()
        driver=mod.Driver(session_id=os.getpid(), work_dir=folder, world=w)
        assert w.here.name=='京师'
        x,z=w.here.xy
        def walk(bx,bz,by=0):
            assert driver.set_goal(x+bx,z+bz,False),(driver.pos,bx,bz)
            points=[]
            while driver.route and len(points)<1500:
                driver.tick(1/60)
                points.append(driver.pos)
                assert not any(b.contains(*driver.pos[::2]) for b in driver.solids)
            assert dist(driver.pos,(x+bx,by,z+bz))<.1,(driver.pos,bx,bz)
            return points
        try:
            assert max(y for a,y,b in walk(0,-16))==0
            walk(0,-6,5)
            walk(0,8)
            # Check actual clearance along the hall, including its plinth.
            bypass=[abs(z+9-c) for a,b,c in walk(33,8) if 12.175<=a-x<=25.825]
            assert bypass and min(bypass)>4.325+.25
            # The east hall and inner stair used to close their shared
            # paved lane. Each leg below is one click, not a guided path.
            walk(28,12)
            lengths=[]
            for u,v in ((20,16),(28,12),(30,15),(19,15),(30,15)):
                path=[driver.pos,*walk(u,v)]
                length=sum(dist(a,b) for a,b in zip(path,path[1:]))
                lengths.append(round(length,2))
                assert length<dist(path[0],path[-1])+1.25,(u,v,length)
                assert all(y==0 and z+13.325<c<z+17 for a,y,c in path if x+23.9<=a<=x+25.825)
            print('京师 east hall clear both ways, click lengths',lengths,flush=True)
            walk(0,8)
            here=driver.pos
            start_patch=w.patch
            title=Path(folder)/'title.bin'
            assert title.exists()
            title.unlink()
            assert w.event(driver,3,0,0)
            w.event(driver,4,232,800)
            assert w.atlas.factor==134 and (w.atlas.x,w.atlas.z)==(jt.X+320,jt.Z)
            w.event(driver,4,1510,510)
            assert w.atlas.selected.name=='苏州府'
            w.event(driver,4,1410,785)
            w.event(driver,7,0,0)
            w.event(driver,3,0,0)
            assert driver.pos==here and w.here.name=='京师' and w.patch is start_patch
            assert not title.exists()
            # Follow each winding path with real local clicks and walk back
            # through the other forks. No reset or scene selection between legs.
            def journey(plan,expected):
                frames=changes=0
                sequence=[w.here.name]
                positions=[driver.pos]
                for gx,gz in plan:
                    px,_,pz=driver.pos
                    count=ceil(dist((px,pz),(gx,gz))/26)
                    for k in range(1,count+1):
                        end=(px+(gx-px)*k/count,pz+(gz-pz)*k/count)
                        assert driver.set_goal(*end,False),(driver.pos,end)
                        while driver.route:
                            pos=driver.pos
                            patch=w.patch
                            w.stream(driver)
                            if w.pending:
                                w.pending.result(timeout=20)
                                w.stream(driver)
                            if patch is not w.patch:
                                changes+=1
                                assert driver.pos==pos and driver.route
                                assert abs(driver.surface(pos[0],pos[2],pos[1])[0]-pos[1])<.01
                            driver.tick(1/30)
                            frames+=1
                            if title.exists():
                                sequence.append(w.here.name)
                                title.unlink()
                            x,y,z=driver.pos
                            positions.append(driver.pos)
                            assert frames<6200 and dist(pos,driver.pos)<.5,(pos,driver.pos)
                            assert not any(b.contains(x,z) for b in driver.solids),(x,y,z)
                            if abs(x-jt.X-320)<2:assert abs(y-5)<.1,(x,y,z)
                            if jt.in_water(x-jt.X,z-jt.Z):assert jt.on_bridge(x-jt.X,z-jt.Z) or jt.on_pier(x-jt.X,z-jt.Z)
                        assert dist(driver.pos[::2],end)<.28,(driver.pos,end)
                assert changes>20 and w.here.name==expected[-1]
                assert sequence==expected,sequence
                total=sum(dist(a,b) for a,b in zip(positions,positions[1:]))
                high=max(y for x,y,z in positions)
                print(sequence,'length',round(total,1),'highest',round(high,2),'patches',changes,'ticks',frames,flush=True)
                return high
            exit_path=[(x+620,z-7),(x+640,z+8)]
            # Use ground targets on either side of the gate.
            entry=[(x+24,z),(x+40,z),(x+54,z)]
            main=entry+jt.world(jt.MAIN[1:])+exit_path
            assert journey(main,['京师','朝阳门外','八里庄','通惠河西岸','通州'])>10
            optional=jt.START+jt.HIGH[1:4]+jt.TEMPLE[1:]+jt.HIGH[6:]+jt.GATE[1:]+jt.SOUTH[1:4]+jt.WHARF[1:]+jt.WHARF[-2::-1]+jt.SOUTH[4:]+jt.FINISH[1:]
            back=entry+jt.world(optional[1:])+exit_path
            assert journey(back[-2::-1]+[(x,z+8)],['通州','通惠河西岸','南堤纤道','芦湾旧埠',
                       '南堤纤道','八里庄','古槐坡','古槐寺','古槐坡','朝阳门外','京师'])>21
            patrol_beijing(driver,w)
            traverse_layers(driver,w)
        finally:
            w.close()
            driver.detour.close()
            driver._shm.close()

def audit():
    from .atlas import Atlas
    atlas=Atlas()
    # All points must be individually addressable, including close pairs.
    atlas.factor=96
    for p in PLACES.values():
        atlas.x,atlas.z=p.xy
        atlas.select(*atlas.point(*p.xy))
        assert atlas.selected==p, p.name
    assert max(x for p in LAND for x,z in p)-min(x for p in LAND for x,z in p)==WIDTH
    assert all(island(p.xy)>=0 for p in PLACES.values())
    visited={'京师'}
    while True:
        seen=visited.copy()
        for a,b in ROADS:
            if a in visited or b in visited:visited.update((a,b))
        if visited==seen:break
    mainland={n for n,p in PLACES.items() if island(p.xy)==0}
    assert visited==mainland,visited^mainland
    keys={m.road for group in milestones().values() for m in group}
    assert keys==set(PATHS)
    assert all(n not in PLACES for r in PATHS.values() for n,_ in r.zones)
    names=[n for r in PATHS.values() for n,_ in r.zones]
    assert len(names)==len(set(names))
    road=PATHS['京师','通州']
    profile=((0,0,0),)+jt.MAIN+((640,8,0),)
    for direction in (1,-1):
        area=None
        names=[]
        for offset in (range(641) if direction==1 else range(640,-1,-1)):
            a,b=next((a,b) for a,b in zip(profile,profile[1:]) if a[0]<=offset<=b[0])
            x,z=road.point(offset/640,a[1]+(b[1]-a[1])*(offset-a[0])/(b[0]-a[0]))
            area=locate(x,z,area)
            if not names or names[-1]!=area.name:names.append(area.name)
            if offset in (160,320,480):assert progress(area,x,z)==offset*100//640
        assert names==['京师','朝阳门外','八里庄','通惠河西岸','通州'][::direction],names
    for (a,b),t in ROADS.items():
        assert t in ('驿路','支道')
        p,q=PLACES[a],PLACES[b]
        steps=int(dist(p.xy,q.xy)/24)+1
        assert all(island((p.x+(q.x-p.x)*i/steps,p.z+(q.z-p.z)*i/steps))>=0
                   for i in range(steps)),(a,b,t)
    print(len(visited),'mainland road nodes,',len(PLACES)-len(visited),'offshore locations',Counter(ROADS.values()),flush=True)

if __name__=='__main__':
    audit()
    check_valley()
    start=time.monotonic()
    keys=list(PLACES) if '--all' in sys.argv else '京师 南京 无锡 苏州府 宁远 锦州 沈阳 云南府 广州府 嘉峪关'.split()
    with ProcessPoolExecutor(4) as pool:
        jobs=[pool.submit(probe,k) for k in keys]
        failed=[]
        for k,job in zip(keys,jobs):
            try:job.result()
            except Exception as e:
                failed.append(k)
                print(k,repr(e),flush=True)
    print(len(keys)-len(failed),'Recast scenes passed',round(time.monotonic()-start,1),'s',flush=True)
    travel()
    print('Driver traversal, streaming, read-only atlas passed')
    assert not failed,failed
