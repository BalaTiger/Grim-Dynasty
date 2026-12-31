"""Geometric checks on every new centreline, independent of live camera.
Gate movement and deck changes are exercised separately by the driver tests.
"""
from collections import Counter
from math import ceil, dist, floor
from . import wilderness as w
from .scene import Patch, TIDE
from .crossings import milestones, cells
from .terrain_study import steep
from .world import island

def audit():
    w.prepare()
    marks=milestones()
    errors=Counter()
    samples=turns=branches=0
    for key,r in w.PATHS.items():
        if key==w.jt.KEY:continue
        p=w.plan(key)
        assert p.trails and p.main[0]==(0,0) and p.main[-1]==(r.length,0),key
        prev=[p.main]
        for trail in p.trails:
            if trail.name:
                assert any(m.kind==trail.model for m in cells(marks,*w.world(r,trail.target),36)),trail.name
            for pt in [trail.points[0]]+([] if trail.dead else [trail.points[-1]]):
                if min(w.distance_to(line,*pt) for line in prev)>.1:errors[key,'junction']+=1
            prev.append(trail.points)
            branches+=1
        patch=None
        for n,route in enumerate(prev):
            for a,b in zip(route,route[1:]):
                turns+=1
                count=max(1,ceil(dist(a,b)/2))
                for j in range(count+1):
                    station,offset=(u+(v-u)*j/count for u,v in zip(a,b))
                    x,z=r.point(station/r.length,offset)
                    if patch is None or max(abs(x-patch.cx),abs(z-patch.cz))>90:
                        patch=Patch(round(x/2)*2,round(z/2)*2,survey=True)
                    if patch.border and island((x,z))<0:errors[key,'coast']+=1
                    if any(max(abs(x-q.x),abs(z-q.z))<46 for q in patch.towns if q.name not in key):
                        errors[key,'town']+=1
                    for span,base in patch.fields:
                        u,v=span.local(x,z)
                        if span.kind=='cliff' and 8<abs(u)<35 and abs(v)<22:errors[key,'rocks']+=1
                        if span.cuts_ground(x,z) and (n or not span.covers(x,z)):errors[key,'ramp']+=1
                    samples+=1
                    i,k=floor(x/2)*2,floor((z+1)/2)*2-1
                    heights=[patch.ground(a,b) for a,b in ((i,k),(i+2,k),(i+2,k+2),(i,k+2))]
                    if steep(heights):errors[key,'slope']+=1
                    if sum(heights)/4<TIDE+.12:errors[key,'water']+=1
        if key in w.PLANS:
            blocked=0
            patch=None
            for s in range(70,int(r.length)-70,2):
                x,z=r.point(s/r.length)
                i,j=floor(x/2)*2,floor((z+1)/2)*2-1
                if patch is None or max(abs(x-patch.cx),abs(z-patch.cz))>90:
                    patch=Patch(i,j+1,survey=True)
                h=[patch.ground(u,v) for u,v in ((i,j),(i+2,j),(i+2,j+2),(i,j+2))]
                if steep(h) or (h[0]+h[2])*.5<TIDE+.12:blocked+=1
            assert blocked>0,('unobstructed old straight road',key)
    print(len(w.PATHS)-1,'main routes,',branches,'branches,',turns,'legs,',samples,'samples')
    print(Counter(kind for _,kind in errors),errors.most_common(15))
    assert not errors

if __name__=='__main__':audit()
