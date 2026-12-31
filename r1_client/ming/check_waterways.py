"""Run from r1_client with python -m ming.check_waterways [--render]."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json,sys
from . import waterways as ww, liao, jingtong as jt
from .world import PLACES, island
from .city_design import plan
from .defences import profile
from .scene import Patch,town_mesh
from .regions import PATHS
from .crossings import field_spans,city_spans
from .city_wall import CityWall,circuit

def check(p):
    rects,mouths=ww.cuts(p)
    if not mouths:return []
    errors=[]
    cells=set(ww.basin_cells(p))
    first=cells.pop()
    queue=[first]
    while queue:
        x,z=queue.pop()
        for k in ((x+2,z),(x-2,z),(x,z+2),(x,z-2)):
            if k in cells:cells.remove(k);queue.append(k)
    if cells:errors.append('split basin')
    mesh=town_mesh(p)
    for a,b,c,d in mesh.blocks:
        for u,v,x,z in rects:
            if min(c,x)-max(a,u)>.18 and min(d,z)-max(b,v)>.18:
                errors.append(('foundation',tuple(round(k,2) for k in (a,b,c,d))))
                break
    for wall in city_spans(p):
        if not isinstance(wall,CityWall):continue
        side,z,width=ww.urban_gate(p)
        for pts,_,_ in circuit(wall.kind,wall.style,p.name).faces:
            if any(43.5<x*side<48.5 and abs(v-z)<width-.2 and 0<y<3.18 for x,y,v in pts):
                errors.append('blocked water gate')
                break
    return errors

def physical(n):
    p=PLACES[n]
    errors=check(p)
    s=Patch(*p.xy)
    for i,j in ww.basin_cells(p):
        if (i,j) not in s.water or s.surface(i+1,j+1,0) is not None:
            errors.append(('walkable bed',i-p.x,j-p.z))
            break
    if plan(p).bridge in ww.WET_BRIDGES and s.surface(p.x,p.z-6)!=(5.,'bridge'):
        errors.append('missing deck')
    for u,v,dx,dz in ww.cuts(p)[1]:
        for x,z in ww.samples(ww.network()[1][n,u,v],1):
            if (x-p.x-u)**2+(z-p.z-v)**2>34**2:break
            cell=(x//2*2,(z+1)//2*2-1)
            if cell not in s.water and cell not in s.trestles:
                errors.append(('dry outlet',u,v,x,z))
                break
    return n,errors,len(s.trestles)

def exterior():
    r,lanes=ww.network()
    for k,line in r.items():
        assert island(line[-1])<0 or ww.closest(line[-1],(l for n,l in r.items() if n!=k))[0]<.1,k
    for k,line in lanes.items():
        assert island(line[-1])<0 or ww.closest(line[-1],r.values())[0]<.1,k
        assert all(ww.margin(x,z)<-2.9 for x,z in ww.samples(line)),k
    spans=[s for group in field_spans().values() for s in group]
    assert all(ww.margin(s.x,s.z)>38 for s in spans)
    print(len(r),'reaches',len(lanes),'outlets',len(spans),'field spans')
    stream_count=samples=0
    for name,width,line in liao.channels(PATHS):
        assert width>0 and len(line)>1,name
        stream_count+=1
        patch=None
        for x,z in ww.samples(line,3):
            if ww.pontoon(x,z):continue
            if not patch or max(abs(x-patch.cx),abs(z-patch.cz))>96:
                patch=Patch(round(x),round(z),survey=True)
            level=patch.ground(x,z)
            if ww.ford(x,z):assert level<ww.TIDE+.45,(name,x,z,level)
            else:assert level<ww.TIDE or not patch.terrain(x,z)[2],(name,x,z)
            samples+=1
    count=0
    for region in (liao.south,liao.yalu,liao.youtun):
        for x,z,*rest in region.boats():
            site=Patch(round(x),round(z),survey=True)
            assert site.ground(x,z)<ww.TIDE or not site.terrain(x,z)[2],(region,x,z)
            count+=1
    print(stream_count,'frontier channels',samples,'bed samples',count,'anchored vessels')
    for x,z,offset in ((jt.X+448,jt.Z,jt.BRIDGES),):
        patch=Patch(x,z)
        for v in offset:
            assert jt.in_water(448,v) and patch.surface(x,z+v)==(0.,'trestle')
    for region,key in ((liao.youtun,liao.youtun.DELTA),(liao.beilu,liao.beilu.BRIDGE),(liao.xifeng,liao.xifeng.RIVER)):
        path=PATHS[key]
        a,b,v=region.PONTOON
        x,z=path.point((a+b)*.5/path.length,v)
        patch=Patch(round(x/2)*2,round(z/2)*2)
        assert patch.surface(x,z) and liao.youtun.under_deck(x,z,path,region.PONTOON),key
        for i in range(a+2,b-1):
            top=patch.surface(*path.point(i/path.length,v))
            assert top and abs(top[0]-1.55)<.05,(key,i,top)
        for sign in (-1,1):
            u,t=path.point((a+b)*.5/path.length,v+sign*11)
            assert patch.ground(u,t)<ww.TIDE,key
    print(len(jt.BRIDGES),'valley trestles, 3 pontoons')

def report():
    rows=[]
    for n,p in PLACES.items():
        d=profile(n)
        dock=ww.berth(p)
        rows.append(dict(城镇=n,区划=p.region,城防=d.works,依据=d.basis,
            场景宽深高=[d.x*2,d.south-d.north,d.high] if d.high else [],
            桥式=plan(p).bridge,船型=ww.ship(p) if dock else '篷舟与划艇' if n=='苏州府' else '',
            水口=ww.cuts(p)[1]))
    target=Path(__file__).parent/'preview'/'waterways.json'
    target.write_text('[\n'+',\n'.join(json.dumps(row,ensure_ascii=False) for row in rows)+'\n]\n','utf8')
    print(len(rows),'profiles',Counter(r['城防'] for r in rows))

if __name__=='__main__':
    if '--render' in sys.argv:
        failures={}
        with ProcessPoolExecutor(5) as pool:
            towns=[n for n,p in PLACES.items() if ww.cuts(p)[1]]
            count=0
            for n,errors,decks in pool.map(physical,towns):
                if errors:
                    failures[n]=errors
                    print(n,errors,flush=True)
                count+=decks
            print(len(towns),'water precincts',len(failures),'issues',count,'deck cells',flush=True)
        assert not failures
    exterior()
    report()
