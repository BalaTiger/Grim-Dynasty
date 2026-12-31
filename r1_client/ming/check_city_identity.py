"""Measure built footprints and regenerate preview/city-data.js from r1_client.

python -m ming.check_city_identity
python -m ming.check_city_identity --travel [town ...]
"""
from collections import Counter
from pathlib import Path
import json, sys
from concurrent.futures import ProcessPoolExecutor
from .city_design import plan
from .models import settlement, foundations, narrow_slots
from .world import PLACES
from .waterways import cuts

def sample(p):
    q=plan(p)
    mesh=settlement(p)
    boxes=list(foundations(p,mesh))
    # 2-unit grid inside the core. Exclude thin posts and tree trunks.
    grid=0
    for a,b,c,d in [*boxes,*cuts(p)[0]]:
        if (c-a)*(d-b)<6:continue
        for j in range(31):
            if not b<=2*j-30<=d:continue
            for i in range(31):
                if a<=2*i-30<=c:grid|=1<<(31*j+i)
    overlaps=[]
    for i,(a,b,c,d) in enumerate(mesh.blocks):
        for e,f,g,h in mesh.blocks[:i]:
            if min(c,g)-max(a,e)>.12 and min(d,h)-max(b,f)>.12:
                overlaps.append((a,b,c,d,e,f,g,h))
    assert bool(mesh.deck)==p.bridge,p.name
    return p.name,dict(grid=hex(grid),bridge=p.bridge,faces=len(mesh.faces),
                       role=q.role,land=q.land,overlaps=overlaps,
                       slits=len(list(narrow_slots(boxes))))

def compare(data):
    shapes=Counter(r['grid'] for r in data.values())
    a,b=(int(data[k]['grid'],16) for k in ('苏州府','崖州'))
    print(len(data),'towns',len(shapes),'unique cores, largest groups:',[n for _,n in shapes.most_common(6)],
          'pair overlap',round((a&b).bit_count()/(a|b).bit_count(),3),
          'bridges',sum(r['bridge'] for r in data.values()),'slits',sum(r['slits'] for r in data.values()),
          'max faces',max(r['faces'] for r in data.values()))
    for g,n in shapes.most_common(5):
        if n>1:print(n,' '.join([k for k,r in data.items() if r['grid']==g][:12]))
    masks={name:int(row['grid'],16) for name,row in data.items()}
    scores=[]
    for name,a in masks.items():
        score,other=max(((a&b).bit_count()/(a|b).bit_count(),k)
                        for k,b in masks.items() if k!=name)
        scores.append(score)
        data[name].update(closest=other,similarity=round(score,5))
    print('Mean nearest overlap',round(sum(scores)/len(scores),4),
          'towns above 90%',sum(s>.9 for s in scores))

def travel(name):
    from .scene import town_mesh
    from .verify import probe
    town_mesh.cache_clear()
    try:
        probe(name)
    except Exception as exc:
        return name,repr(exc)
    return name,None

def report(data):
    """Small local data file for preview/city-review.html. No web server required."""
    here=Path(__file__).parent
    from .defences import profile
    groups=json.loads((here/'city_baseline.json').read_text('utf8'))
    old={k:i for i,names in enumerate(groups.values()) for k in names.split()}
    rows=[]
    for n,r in data.items():
        p=PLACES[n]
        q=plan(p)
        role=p.details[1] if q.role=='辽营' else q.role
        wall=profile(n)
        rows.append(dict(name=n,region=p.region,area=q.land,role=role,
                         defence=wall.works,basis=wall.basis,water=cuts(p)[0],
                         scale=(wall.x*2,round(wall.south-wall.north,1),wall.high) if wall.high else [],
                         bridge=q.bridge or '无',old=old.get(n),grid=r['grid'],
                         closest=r['closest'],score=r['similarity']))
    payload=json.dumps(dict(masks=list(groups),towns=rows),ensure_ascii=False,separators=(',',':'))
    (here/'preview'/'city-data.js').write_text('const survey='+payload+';\n','utf8')

if __name__=='__main__' and '--travel' in sys.argv:
    errors={}
    names=sys.argv[sys.argv.index('--travel')+1:] or list(PLACES)
    with ProcessPoolExecutor(7) as pool:
        for i,(name,error) in enumerate(pool.map(travel,names),1):
            if error:
                errors[name]=error
                print(name,error,flush=True)
            if i%25==0:print(i,name,flush=True)
    print(len(names)-len(errors),'towns routed')
    assert not errors,errors
elif __name__=='__main__':
    with ProcessPoolExecutor(5) as pool:
        data={}
        for name,record in pool.map(sample,PLACES.values()):
            data[name]=record
            if len(data)%50==0:print(len(data),name,flush=True)
    compare(data)
    report(data)
    cache=Path(__file__).resolve().parents[1]/'native/zig-cache/ming'
    cache.mkdir(exist_ok=True,parents=True)
    (cache/'city-grid.json').write_text(json.dumps(data,ensure_ascii=False),'utf8')
