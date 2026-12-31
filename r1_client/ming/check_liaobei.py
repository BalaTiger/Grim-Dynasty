"""Verify flags, named terrain, walkable courtyard and mountain routes."""
from . import liaobei as n, liaobei_art as art
from .check_liao import verify
from .check_jianzhou import both_ways
from .crossings import cells,field_spans,milestones
from .wilderness import PATHS,world,plan,track,features,distance_to
from .scene import Patch
from .liao import JIN,side

def moat():
    from .check_wild import single_goal
    span,=cells(field_spans(),*PATHS[n.SOUTH].point(.5),3)
    single_goal((span.x,span.z),span.point(-22,-41),span.point(-22,-26),span.point(-22,-18),'Yilu')

def check():
    verify(n.KEYS,n.LINE,[*n.SPANS.values(),n.CLIFF])
    marks=milestones()
    count=0
    kinds=set()
    for group in marks.values():
        for m in group:
            if m.road not in n.KEYS:continue
            assert side(m.road,m.t)==JIN and m.kind not in ('碑','炮城','边营','明关'),m
            kinds.add(m.kind)
    assert art.KINDS<=kinds,art.KINDS-kinds
    for key in n.KEYS:
        r=PATHS[key]
        p=plan(key)
        for title,centre,(a,b) in n.crossings(key,r.length):
            for leg in (a,b):
                assert any(distance_to(t.points,*leg[-1])<.01 for t in p.trails),(title,leg)
            x,z=world(r,centre)
            span,=cells(field_spans(),x,z,3)
            both_ways([world(r,t) for t in a[::-1]+[centre]+b])
            if title!=n.CLIFF:
                # Both flanks of the main lane remain accessible inside the
                # curtain, without selecting the upper deck by accident.
                both_ways([span.point(u,v) for u,v in
                           [(0,-17),(0,10),(-6,15),(0,19),(6,15),(0,22),(0,35)]])
            print(title,'high and low paths passed',flush=True)
        for trail in p.trails:
            x,z=map(round,world(r,trail.target))
            if trail.model in ('晒鱼棚','渡棚','断舟'):
                shore=[m for m in cells(marks,x,z,36) if m.kind==trail.model]
                assert shore and min(features(m.x,m.z)[1] for m in shore)<1.87,trail.name
            for dx,dz,kind in n.COURTS.get(trail.name,()):
                u,v=x+dx,z+dz
                assert any(m.kind==kind for m in cells(marks,u,v,0))
                assert track(u,v)[0]>=10 and features(u,v)[1]>=1.25,(trail.name,kind)
                assert not any(abs(m.z-v)<13 and (m.x,m.z)!=(u,v) for m in cells(marks,u,v,16))
                count+=1
        # Test the difference in relief between the two sides of the road
        # at a common station away from the towns and the fort approaches.
        s=1128 if key==n.SOUTH else 232
        def height(offset):
            x,z=world(r,(s,offset))
            return Patch(round(x/2)*2,round(z/2)*2,survey=True).ground(x,z)
        west,east=height(-120),height(163)
        assert east>west+4,(key,west,east)
        print(key,'west/east heights',round(west,2),round(east,2))
    moat()
    print(count,'placements in',len(n.COURTS),'yards,',len(art.KINDS),'new models checked')

if __name__=='__main__':check()
