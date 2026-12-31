"""Check Liaodong's named sites, changing fronts, town exits and elevated spans."""
from collections import Counter
from . import liao
from .check_layers import probe as crossing_probe
from .verify import probe as town_probe
from .crossings import milestones, field_spans, city_spans, cells
from .regions import PATHS, locate
from .wilderness import prepare, plan, track, world
from .world import PLACES
from .scene import Patch

def verify(keys=liao.KEYS,towns=liao.TOWNS,expected=('残关','旗门','明关','苇栈','木关')):
    prepare()
    marks=milestones()
    titles=set()
    zones=Counter()
    for key in keys:
        r=PATHS[key]
        p=plan(key)
        for trail in p.trails:
            x,z=world(r,trail.target)
            area=locate(x,z)
            assert area.name==trail.name and area.control==liao.side(key,trail.target[0]/r.length,trail.name),area
            assert any(m.road==key and m.kind==trail.model for m in cells(marks,x,z,36)),trail
            assert area.name not in titles
            titles.add(area.name)
        for i,(title,_) in enumerate(r.zones):
            station=(i+.5)*r.length/len(r.zones)
            if key in liao.qianshan.KEYS:
                station=liao.qianshan.label_station(key,r.length,i)
            if key in liao.beilu.KEYS:
                station=liao.beilu.label_station(key,r.length,i)
            if key in liao.xifeng.KEYS:
                station=liao.xifeng.label_station(key,r.length,i)
            pt=p.point(station)
            area=locate(*world(r,pt))
            assert area.name==title and area.control==liao.SIDES[key][i],(key,title,area)
            zones[area.control]+=1
    print(len(titles),'landmarks, main road zones',zones,flush=True)
    types=[]
    for group in field_spans().values():
        for span in group:
            edge=track(span.x,span.z)[1]
            if edge and edge[6] in keys:
                types.append(liao.crossing(edge[6],span.kind,span))
                crossing_probe(span)
    assert sorted(types)==sorted(expected),types
    for name in towns:
        town_probe(name)
        for span in city_spans(PLACES[name]):
            if span.kind!='bridge':crossing_probe(span)
    print('Town centres and walls passed',list(towns),'field crossings passed',types,flush=True)
    # Test both sides of a rebuild. Props and walkable land must agree
    # throughout the overlap, independently of nearby camp membership.
    for key in keys:
        road=PATHS[key]
        x,z=world(road,plan(key).trails[0].target)
        x,z=round(x/2)*2,round(z/2)*2
        a,b=Patch(x,z),Patch(x+24,z)
        for i in range(x-30,x+54,2):
            for j in range(z-53,z+53,2):
                pt=i,j
                assert a.heights[pt]==b.heights[pt],(key,pt)
                for mask in ('steep','blocked','water'):
                    assert (pt in getattr(a,mask))==(pt in getattr(b,mask)),(key,mask,pt)
    print('Overlapping terrain, water and collision checks passed')

def check_roads(n,marks):
    """Check named districts, grouped props and both approaches of each span."""
    from math import ceil,dist
    from .check_jianzhou import both_ways
    from .wilderness import features,distance_to
    from .world import LAND,island
    count=0
    for key in n.KEYS:
        r,p=PATHS[key],plan(key)
        # A switchback may reverse the station but should not repeat a title.
        for reverse in (False,True):
            seen=[]
            previous=None
            line=p.main[::-1] if reverse else p.main
            for a,b in zip(line,line[1:]):
                steps=ceil(dist(a,b))
                for i in range(steps+1):
                    pt=tuple(u+(v-u)*i/steps for u,v in zip(a,b))
                    place=locate(*world(r,pt),previous)
                    if not seen or place.name!=seen[-1]:seen.append(place.name)
                    previous=place
            expected=[key[0],*n.ZONES[key].split(),key[1]]
            assert seen==(expected[::-1] if reverse else expected),seen
        for trail in p.trails:
            x,z=map(round,world(r,trail.target))
            for dx,dz,kind in n.COURTS.get(trail.name,()):
                a,b=x+dx,z+dz
                assert any(m.kind==kind for m in cells(marks,a,b,0))
                assert track(a,b)[0]>10 and features(a,b)[1]>=1.25,(trail.name,kind)
                assert island((a,b))==0 and distance_to(LAND[0],a,b)>12
                assert not any(abs(m.z-b)<13 and (m.x,m.z)!=(a,b) for m in cells(marks,a,b,16))
                count+=1
        for name,kind,s,v,a,b in n.SPANS[key]:
            span,=cells(field_spans(),*world(r,(s,v)),3)
            assert span.kind==kind
            for path in (a,b):
                assert min(distance_to(t,path[-1][0],path[-1][1]) for t in [p.main]+[t.points for t in p.trails])<.01
            both_ways([world(r,pt) for pt in a[::-1]+[(s,v)]+b])
            print(name,liao.side(key,s/r.length),'both approaches passed',flush=True)
    return count

if __name__=='__main__':verify()
