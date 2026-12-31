"""Real-click and streaming regression for the eastern military road.
Run from r1_client with python -m ming.check_wild [first-leg-index]."""
from math import ceil, dist
import importlib.util, os, sys, tempfile
from pathlib import Path
from .world import PLACES
from .regions import PATHS
from .frontier import KEYS
from . import liao
from .runtime import World
from . import wilderness as wild

def gate(p,dx,dz):
    # Arrive at the town's south entrance via the outside of the wall.
    s=51/max(abs(dx),abs(dz))
    x,z=dx*s,dz*s
    points=[(0,8),(0,13),(0,32),(0,51)]
    side=51 if dx>=0 else -51
    if z<50.99:points.append((side,51))
    if z<-50.99:points.append((side,-51))
    points.append((x,z))
    return [(p.x+a,p.z+b) for a,b in points]

def route(key):
    r=PATHS[key]
    a=gate(PLACES[r.a],r.dx,r.dz)
    b=gate(PLACES[r.b],-r.dx,-r.dz)
    path=a+[wild.world(r,t) for t in wild.plan(key).main[1:-1]]+b[::-1]
    if key==liao.yalu.RIVER:
        # Continue out through the south curtain to the water's edge.
        x,z=PLACES[key[1]].xy
        path.extend((x+u,z+v) for u,v in [(0,13),(0,32),*liao.yalu.RIVER_WALK])
    for p,q in zip(path,path[1:]):
        n=ceil(dist(p,q)/23)
        # A click at the centre of an overpass selects its upper deck.
        if n==2 and abs(dist(p,q)-40)<.001:n=3
        for i in range(1,n+1):
            yield tuple(u+(v-u)*i/n for u,v in zip(p,q))

def single_goal(centre,start,obstacle,end,label,*,min_lateral=None):
    """One click on the far lip. No intermediate goal is supplied."""
    spec=importlib.util.spec_from_file_location('drive',Path(__file__).resolve().parents[1]/'drive-d3d.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    os.environ['R1_STREAM_SCENE']='1'
    class TestWorld(World):
        def attach(self,driver,folder):
            self.folder=folder
            self.adopt(driver,self.build(*centre))
            x,z=start
            driver.pos=(x,self.patch.surface(x,z)[0],z)
            self.display(driver)
    with tempfile.TemporaryDirectory() as folder:
        w=TestWorld()
        d=mod.Driver(session_id=os.getpid(),work_dir=folder,world=w)
        try:
            x,z=end
            direct=dist(d.pos[::2],(x,z))
            assert d.surface(*obstacle) is None
            assert d.set_goal(x,z,False)
            length=lateral=0.
            for _ in range(1500):
                if not d.route:break
                before=d.pos
                d.tick(1/60)
                assert not any(b.contains(*d.pos[::2]) for b in d.solids)
                px,py,pz=d.pos
                lateral=max(lateral,abs((px-start[0])*(z-start[1])-(pz-start[1])*(x-start[0]))/direct)
                length+=dist(before,d.pos)
            assert dist(d.pos[::2],(x,z))<.2,(d.pos,end)
            if min_lateral is not None:
                assert lateral>=min_lateral,(label,lateral,length)
            else:assert length>direct+6,(d.pos,length)
            print(label,'single-goal detour',round(length,2),'direct',round(direct,2),'lateral',round(lateral,2))
        finally:
            w.close()
            d.detour.close()
            d._shm.close()

def run(keys):
    spec=importlib.util.spec_from_file_location("drive",Path(__file__).resolve().parents[1]/'drive-d3d.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    os.environ['R1_STREAM_SCENE']='1'
    class TestWorld(World):
        def attach(self,driver,folder):
            self.folder=folder
            x,z=PLACES[keys[0][0]].xy
            self.adopt(driver,self.build(x,z))
            driver.pos=(x,self.patch.surface(x,z+8)[0],z+8)
            self.display(driver)
    with tempfile.TemporaryDirectory() as folder:
        w=TestWorld()
        d=mod.Driver(session_id=os.getpid(), work_dir=folder, world=w)
        try:
            for key in keys:
                n=changes=0
                distance=0.
                ys=[]
                areas=[w.here.name]
                # Return over the same waypoints, including the south
                # apron where the forward leg started (omitted by route).
                road=key if key in PATHS else key[::-1]
                goals=route(road)
                if road!=key:
                    town=PLACES[road[0]]
                    goals=reversed([(town.x,town.z+8),*goals])
                for goal in goals:
                    if dist(d.pos[::2],goal)<.25:continue
                    assert d.set_goal(*goal,False),(key,d.pos,goal,d.surface(*goal))
                    steps=0
                    while d.route:
                        pos=d.pos
                        patch=w.patch
                        w.stream(d)
                        if w.pending:
                            w.pending.result(timeout=30)
                            w.stream(d)
                        if w.patch is not patch:
                            changes+=1
                            sh=d.surface(pos[0],pos[2],pos[1])
                            assert sh and abs(sh[0]-pos[1])<.05,(key,pos,sh)
                        d.tick(1/30)
                        if areas[-1]!=w.here.name:areas.append(w.here.name)
                        step=dist(d.pos,pos)
                        assert step<.55 and steps<500,(key,pos,d.pos,goal)
                        distance+=step
                        steps+=1
                        ys.append(d.pos[1])
                        assert not any(f.contains(*d.pos[::2]) for f in d.solids),(key,d.pos)
                    assert dist(d.pos[::2],goal)<.35,(key,d.pos,goal,d.surface(*goal))
                    n+=1
                    if n%25==0:print(key,n,d.pos,flush=True)
                print(key,n,'clicks',changes,'patches',round(distance,2),'units',
                      round(min(ys),1),round(max(ys),1),areas,flush=True)
                expected=[road[0],*(name for name,_ in PATHS[road].zones),road[1]]
                if road==liao.yalu.RIVER:expected.append('鸭绿江渡')
                if road!=key:expected.reverse()
                assert areas==expected,areas
        finally:
            w.close()
            d.detour.close()
            d._shm.close()

if __name__=='__main__':
    args=sys.argv[1:]
    route_keys=KEYS
    if args and args[0] in ('--ningjin','--jibei','--xifeng'):
        route_keys={'--ningjin':liao.beilu.NINGJIN,'--jibei':liao.beilu.JIBEI,
                    '--xifeng':liao.xifeng.KEYS}[args.pop(0)]
        if args and args[0]=='--return':
            args.pop(0)
            route_keys=[k[::-1] for k in reversed(route_keys)]
    elif args and args[0]=='--qianshan':
        args.pop(0)
        route_keys=liao.qianshan.KEYS
    elif args and args[0]=='--qianshan-loop':
        args.pop(0)
        route_keys=[liao.south.AN[::-1],*liao.yalu.KEYS[:3],*[k[::-1] for k in reversed(liao.qianshan.KEYS)]]
    elif args and args[0]=='--haizhou':
        args.pop(0)
        route_keys=liao.haizhou.KEYS
    elif args and args[0]=='--haizhou-loop':
        args.pop(0)
        route_keys=[liao.MAIN[3],liao.south.AN,liao.haizhou.ROAD[::-1]]
    elif args and args[0]=='--youtun':
        args.pop(0)
        route_keys=liao.youtun.KEYS
    elif args and args[0]=='--youtun-loop':
        args.pop(0)
        route_keys=liao.MAIN[1:3]+[key[::-1] for key in reversed(liao.youtun.KEYS)]
    elif args and args[0]=='--yizhou-loop':
        args.pop(0)
        route_keys=liao.MAIN[:2]+[key[::-1] for key in reversed(liao.yizhou.KEYS)]
    elif args and args[0]=='--yizhou':
        args.pop(0)
        route_keys=liao.yizhou.KEYS
    elif args and args[0]=='--yalu':
        args.pop(0)
        route_keys=liao.yalu.KEYS
    elif args and args[0]=='--liaonan':
        args.pop(0)
        route_keys=liao.south.KEYS
    elif args and args[0]=='--liaobei':
        args.pop(0)
        route_keys=liao.north.KEYS
    elif args and args[0]=='--jianzhou':
        args.pop(0)
        route_keys=liao.east.KEYS
    elif args and args[0] in ('--liao','--xiaoling'):
        route_keys=liao.MAIN if args.pop(0)=='--liao' else liao.SOUTH
    first=int(args[0]) if args else 0
    last=int(args[1]) if len(args)>1 else None
    run(route_keys[first:last])
