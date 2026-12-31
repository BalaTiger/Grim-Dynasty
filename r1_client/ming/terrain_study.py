"""Read-only measurements. Never export the original geometry or placements."""
from collections import deque
from pathlib import Path
from statistics import median
import json, mmap, re, struct

def steep(heights):
    mean=sum(heights)*.25
    return max(heights)-mean>.6 or mean-min(heights)>.6

def detour(mask,n):
    # A matched, deterministic probe through the centre half of a region.
    # Four neighbours, no corner cutting, fixed 80-cell horizontal baseline.
    samples=[]
    for z in range(32,97,8):
        start=z*n+24
        goal=start+80
        if mask[start] or mask[goal]:continue
        todo=deque([(start,0)])
        seen={start}
        while todo:
            i,cost=todo.popleft()
            if i==goal:
                samples.append((cost,z))
                break
            for j in (i-n,i+n,i-1,i+1):
                if not 0<=j<n*n or abs(i%n-j%n)>1 or j in seen or mask[j]:continue
                seen.add(j)
                todo.append((j,cost+1))
    return samples

def measure(m):
    samples=[]
    results={}
    matches=0
    borders=set()
    aligned=0
    for match in re.finditer(rb'Levels/Region\w+\.lvl',m[:4096*1024]):
        name=match[0].decode()[13:-4]
        offset,size,w,_,d=struct.unpack_from('<5I',m,match.end())
        if m[offset:offset+3]!=b'LVL' or w!=64 or d!=64:continue
        p=m.find(struct.pack('<6I',129,129,0,0,0,0),offset,offset+size)
        if p<0:continue
        v=struct.unpack_from('<16641f',m,p+24)
        if not all(-300<h<300 for h in v):continue
        matches+=1
        for line in (v[::129],v[128::129],v[:129],v[-129:]):
            if max(line)-min(line)>.5:
                if line in borders:aligned+=1
                borders.add(line)
        if name not in ('0A001','0A002','0A004','0A005','0A007','0A008','0A010','0A011','0A012','0A013','0A014','0A015'):continue
        mask=[steep((v[i],v[i+1],v[i+129],v[i+130])) for z in range(128)
              for i in range(129*z,129*z+128)]
        routes=detour(mask,128)
        samples.extend(length/80 for length,z in routes)
        results[name]=dict(offset=p+24,minimum=round(min(v),2),maximum=round(max(v),2),
                           steep_cells=sum(mask),steep_pct=round(sum(mask)*100/len(mask),2),
                           connected_probes=len(routes),longest=max(routes,default=None))
    return dict(candidates=matches,matching_nonflat_edges=aligned,
                median_steep_pct=median(r['steep_pct'] for r in results.values()),
                connected_pairs=len(samples),detours=sum(1 for r in samples if r>1),
                max_detour=round(max(samples),3),regions=results)

if __name__=='__main__':
    root=Path(__file__).resolve().parents[2]
    with (root/'.tooling/map-extract/world001.map').open('rb') as f:
        with mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:result=measure(m)
    print(json.dumps(result,ensure_ascii=False,indent=2))
