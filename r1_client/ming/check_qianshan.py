"""Integration checks for the Qianshan crossing and the two new towns."""
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
from r1_detour_paths import DetourPaths
from . import qianshan as n,qianshan_art as art
from .check_liao import check_roads,verify
from .check_wild import single_goal
from .crossings import milestones
from .regions import PATHS,locate
from .scene import Patch,STEP,TIDE
from .wilderness import world,plan,features

def placements(marks):
    sites=[m for group in marks.values() for m in group if m.road in n.KEYS]
    assert art.KINDS<={m.kind for m in sites}
    for kind in art.KINDS:
        for face,_,_ in art.site(kind).faces:
            assert all(abs(x)<=7 and abs(z)<=5.25 and -.5<=y<17 for x,y,z in face),kind
    for key in n.KEYS:
        for trail in plan(key).trails:
            assert any(m.camp==trail.name and m.kind==trail.model and m.road==key for m in sites),trail.name
    for m in sites:
        area=locate(m.x,m.z)
        assert area.control=='后金',(m,area)
        if m.camp in n.COURTS:assert area.name==m.camp,(area.name,m)
    print(len(sites),'markers,',len(art.KINDS),'mesh types,',len(n.COURTS),'yards passed')

def snap(pt):return tuple(round(t/2)*2 for t in pt)

def divide():
    road=PATHS[n.DIVIDE]
    def position(s):return world(road,plan(n.DIVIDE).point(s))
    wet=[]
    for s in range(979,1346):
        x,z=position(s)
        if features(x,z)[1]<1:
            if not wet or wet[-1][-1]!=s-1:wet.append([])
            wet[-1].append(s)
    assert len(wet)==5,wet
    for section in wet:
        assert all(locate(*position(s)).name=='五道河' for s in section),section
        assert max(n.ford_wetness(*position(s)) for s in section)>=6,section
        x,z=snap(position(section[len(section)//2]))
        patch=Patch(x,z)
        assert any(patch.mesh[i]>>5 for i in range(15,len(patch.mesh),16)),section
    def level(s):
        x,z=position(s)
        return Patch(*snap((x,z)),survey=True).ground(x,z)
    saddle=level(680)
    heights=[level(section[len(section)//2]) for section in wet]
    assert min(heights)>TIDE and max(heights)<saddle-14,(saddle,heights)
    assert level(461)<saddle-12 and level(832)>saddle-4
    channels={k:line for k,_,line in n.channels(PATHS)}
    assert channels['岫海界河'][-1]==channels['析木城河'][0]
    assert channels['偏岭河'][-1]==channels['雅河'][-1]==channels['大洋河'][0]
    assert dist(channels['岫海界河'][0],channels['偏岭河'][0])>220
    print('Divide',round(saddle,2),'five fords',[(a[0],a[-1]) for a in wet],flush=True)

def logging_bend():
    # This cut used to overflow the layer builder with a dense forest.
    # Shift the loaded patch by a streaming step either side of the bend.
    road=PATHS[n.DIVIDE]
    a,b=(world(road,p) for p in [(1183,-243),(1228,-229)])
    x,z=snap(tuple((u+v)*.5 for u,v in zip(a,b)))
    exe=str(Path(__file__).resolve().parents[1]/'ming_nav.exe')
    for dx in (-STEP,0,STEP):
        for dz in (-STEP,0,STEP):
            patch=Patch(x+dx,z+dz)
            start,end=((u,patch.surface(u,v)[0],v) for u,v in (a,b))
            with TemporaryDirectory() as folder:
                nav=DetourPaths(triangles=patch.nav,session_dir=folder,exe_path=exe)
                try:
                    nav.require_running()
                    for p,q in ((start,end),(end,start)):
                        path=nav.query(p,q)
                        assert path and dist(path[-1],q)<.8,(dx,dz,p,q)
                finally:nav.close()
    print('桦谷集材坪 passed both ways across nine patch centres',flush=True)

def detours():
    for key,centre,mid,step in [(n.JADE,(201,-48),(177,-48),36),
                                (n.DIVIDE,(558,-61),(570,-61),36),
                                (n.WALL,(1214,-50),(1222,-50),36),
                                (n.WALL,(1674,111),(1674,111),29)]:
        road=PATHS[key]
        s,v=mid
        assert features(*world(road,mid))[1]<1
        # At the divide the player now fits between the trees at the lip.
        # Measure the excursion around the pool instead of requiring extra
        # travel caused by the old whole-tile trunk footprints.
        single_goal(snap(world(road,centre)),world(road,(s,v-step)),
                    world(road,mid),world(road,(s,v+step)),(key,mid),
                    min_lateral=10 if key==n.DIVIDE else None)

if __name__=='__main__':
    verify(n.KEYS,n.LINE,n.STYLES.values())
    marks=milestones()
    count=check_roads(n,marks)
    assert count==sum(map(len,n.COURTS.values()))
    print(count,'placements passed')
    placements(marks)
    divide()
    logging_bend()
    detours()
