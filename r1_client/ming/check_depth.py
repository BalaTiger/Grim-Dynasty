"""Audit the final draw packets for exposed coincident, differently painted surfaces.

Compile check_depth.c as native/zig-cache/ming/check_depth.dll with zig cc -O3
-shared. From r1_client, run python -m ming.check_depth [place ...].
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from ctypes import CDLL,c_float,c_int,c_char,c_void_p,Structure,byref
from functools import lru_cache
from pathlib import Path
import json
import math
import struct
import sys

from .scene import Patch
from .world import PLACES
from .crossings import field_spans
from . import wilderness as wild
from .runtime import VIEWS,viewpoints

CACHE=Path(__file__).resolve().parents[1]/'native/zig-cache/ming'
VERTEX=struct.Struct('<3fI')


class Hit(Structure):
    _fields_=[('a',c_int),('b',c_int),('gap',c_float)]


@lru_cache(1)
def scanner():
    native=CDLL(str(CACHE/'check_depth.dll'))
    scan=native.visible
    scan.argtypes=[c_void_p,c_int,c_int,c_int,c_float,c_float,c_void_p,c_void_p]
    scan.restype=c_int
    return scan,(Hit*(512*512))()


def describe(packet,offset):
    vertices=[VERTEX.unpack_from(packet,(offset+i)*16) for i in range(3)]
    return [f'{vertices[0][3]:08x}',[[round(n,4) for n in v[:3]] for v in vertices]]


def inspect(item):
    names,x,z=item
    try:
        p=Patch(x,z)
    except ValueError as exc:
        if 'no accessible ground' not in str(exc):raise
        return dict(names=names,x=x,z=z,triangles=0,overlap=0,close=0,top=[],error=str(exc))
    mesh=p.mesh
    scan,hits=scanner()
    ptr=c_char.from_buffer(mesh)
    counts=Counter()
    near=Counter()
    first={}
    close=parallel_close=0
    for sx,sz in ((.218,1.187),(-.916,-.627)):
        n=scan(byref(ptr),len(mesh)//16,x,z,sx,sz,hits,byref(c_int()))
        assert n>=0
        for i in range(n):
            h=hits[i]
            if h.gap>.00001:
                close+=1
                a,b=describe(mesh,h.a),describe(mesh,h.b)
                if coplanar(a,b):
                    parallel_close+=1
                    near['/'.join(sorted((a[0],b[0])))]+=1
                continue
            codes=tuple(sorted((mesh[h.a*16+12:h.a*16+16].hex(),mesh[h.b*16+12:h.b*16+16].hex())))
            counts[codes]+=1
            if codes not in first:first[codes]=(h.a,h.b)
    return dict(names=names,x=x,z=z,triangles=len(mesh)//48,overlap=counts.total(),close=close,
                parallel_close=parallel_close,near=dict(near),
                top=[[n,*[describe(mesh,j) for j in first[k]]] for k,n in counts.most_common(6)])


def sites():
    jobs={}
    def add(label,pt):
        x,z=pt
        jobs.setdefault((int(x//2)*2,int(z//2)*2),[]).append(label)
    for p in PLACES.values():add(p.name,p.xy)
    spans=[s for group in field_spans().values() for s in group]
    for s in spans:add('span/'+s.kind,(s.x,s.z))
    for key,r in wild.PATHS.items():
        # Prefer a crossing on this road, otherwise use its main trail.
        anchor=min((s for s in spans if r.projection(s.x,s.z)[1]<48 and
                    0<r.projection(s.x,s.z)[0]<1),key=lambda s:abs(.5-r.projection(s.x,s.z)[0]),default=None)
        pt=(anchor.x,anchor.z) if anchor else wild.world(r,wild.plan(key).point(.5*r.length))
        add('road/'+'-'.join(key),pt)
    for name,pt in {**VIEWS,**viewpoints()}.items():add('view/'+name,pt)
    return [(names,*pt) for pt,names in jobs.items()]


def coplanar(a,b):
    # A ray can also hit along a seam where two nonparallel surfaces meet.
    # Exclude those intersections when ranking true coplanar candidates.
    def normal(face):
        p,q,r=face[1]
        u=[x-y for x,y in zip(p,q)]
        v=[x-y for x,y in zip(p,r)]
        return [u[k]*v[k-2]-v[k]*u[k-2] for k in range(3)]
    u,v=normal(a),normal(b)
    return sum(x*y for x,y in zip(u,v))**2>.99998*sum(x*x for x in u)*sum(x*x for x in v)


def conflicts(row):
    def layer(code):
        if 9<=int(code[:2],16)&31<30:return 'ground'
        return code
    result=Counter()
    for n,a,b in row['top']:
        if coplanar(a,b):
            result[tuple(sorted((layer(a[0]),layer(b[0]))))]+=n
    return result


def recheck():
    rows=[json.loads(line) for line in (CACHE/'depth-world.jsonl').read_text(encoding='utf8').splitlines()]
    groups=Counter()
    windows={}
    for i,row in enumerate(rows):
        for pair,count in conflicts(row).items():
            groups[pair]+=count
            windows.setdefault(pair,[]).append((count,i))
    indices={i for i,r in enumerate(rows) if set(r['names']).intersection(
        ['开原','崖州','夷陵州','赫图阿拉','嘉峪关','京师','镇江堡','铁岭','南京','view/古槐寺',
         'view/三岔河浮桥','view/旅顺南埠','view/江南廊桥','view/熊岳堡墙近景','view/运石飞梁近景'])}
    for pair,n in groups.most_common(30):
        indices.update(i for _,i in sorted(windows[pair],reverse=True)[:3])
    # Include every occurrence of the rarer signatures and all sites beyond
    # the 2**15 float32 spacing transition, even those with no initial hits.
    for pair,n in groups.most_common()[30:]:
        indices.update(i for _,i in windows[pair])
    indices.update(i for i,r in enumerate(rows) if max(abs(r['x']),abs(r['z']))>=32768)
    selection=[rows[i] for i in sorted(indices)]
    print('Rechecking',len(selection),'windows',flush=True)
    jobs=[(r['names'],r['x'],r['z']) for r in selection]
    with ProcessPoolExecutor(max_workers=5) as pool:
        final=list(pool.map(inspect,jobs))
    (CACHE/'depth-recheck.json').write_text(json.dumps(final,ensure_ascii=False),encoding='utf8')
    for stage,samples in [('original',selection),('recheck',final)]:
        counts=Counter()
        for row in samples:counts.update(conflicts(row))
        print(stage,counts.total(),counts.most_common(12))
    assert all(r['triangles'] for r in final)
    print('Nearly coincident parallel samples',sum(r['parallel_close'] for r in final))


def main():
    jobs=sites()
    focus=set(sys.argv[1:])
    if focus:jobs=[j for j in jobs if focus.intersection(j[0])]
    else:
        # Sample the far ends early and interleave urban and rural jobs.
        jobs.sort(key=lambda j:-math.hypot(*j[1:]))
    if not jobs:raise SystemExit('No matching sites')
    print('windows',len(jobs),flush=True)
    path=CACHE/('depth-focus.jsonl' if focus else 'depth-world.jsonl')
    with ProcessPoolExecutor(max_workers=min(8,len(jobs))) as pool,path.open('w',encoding='utf8') as out:
        for i,row in enumerate(pool.map(inspect,jobs),1):
            print(json.dumps(row,ensure_ascii=False,separators=(',',':')),file=out,flush=True)
            if i%100==0 or focus:print(i,row['names'],row['overlap'],row['close'],flush=True)


def revisit():
    """Regenerate every original packet without replacing the stored baseline."""
    path=CACHE/'depth-revisit.jsonl'
    rows=[json.loads(line) for line in (CACHE/'depth-world.jsonl').read_text(encoding='utf8').splitlines()]
    jobs=[(r['names'],r['x'],r['z']) for r in rows]
    assert len(jobs)==len({(x,z) for _,x,z in jobs})
    with ProcessPoolExecutor(max_workers=9) as pool,path.open('w',encoding='utf8') as out:
        for i,row in enumerate(pool.map(inspect,jobs),1):
            print(json.dumps(row,ensure_ascii=False,separators=(',',':')),file=out,flush=True)
            if i%50==0 or i==len(jobs):print(i,len(jobs),row['names'][0],flush=True)
            assert row['triangles'],row


def followup():
    rows=[json.loads(line) for line in (CACHE/'depth-revisit.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(rows)==len(sites())
    jobs=[(r['names'],r['x'],r['z']) for r in rows if conflicts(r) or r['parallel_close']]
    with ProcessPoolExecutor(max_workers=6) as pool:
        updated=list(pool.map(inspect,jobs))
    assert all(r['triangles'] for r in updated)
    (CACHE/'depth-followup.json').write_text(json.dumps(updated,ensure_ascii=False),encoding='utf8')
    print(len(updated),sum(conflicts(r).total() for r in updated),sum(r['parallel_close'] for r in updated))
    pairs=Counter()
    for row in updated:pairs.update(row['near'])
    print(pairs.most_common(12))


if __name__=='__main__':
    if '--revisit' in sys.argv:revisit()
    elif '--followup' in sys.argv:followup()
    elif '--recheck' in sys.argv:recheck()
    else:main()
