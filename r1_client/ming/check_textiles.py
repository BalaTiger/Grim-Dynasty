"""Enumerate placed textile supports, independent of camera visibility.
Run python -m ming.check_textiles from r1_client. The geometry test uses
the same 16-byte stream consumed by Land and Shadow.
"""
from collections import Counter
from math import isfinite, dist
from random import Random
from struct import iter_unpack
import sys
from . import textiles as tx, jingtong as jt, jingtong_art, siege, liao, wilderness
from . import liaonan_art, yalu_art, youtun_art, beilu, xifeng_art
from .scene import (TIDE, Mesh, settlement, PLACES, milestones, field_spans, city_spans,
                    Patch, YARD_MODELS, liao_art, ja)
from .landmarks import walkway, monument
from .city_wall import CityWall


def audit():
    wilderness.prepare()
    sources=Counter()
    tally=Counter()
    flags=Counter()
    ages=Counter()
    def inspect(label,model,x=0,z=0,height=0,city=None,rotation=None):
        sources[label]+=1
        for face,rgb,kind in model.faces:
            if kind not in tx.MATERIALS:continue
            if rotation:
                def world(u,h,v):
                    a,b=rotation.point(u,v)
                    return a,h+height,b
                points=[world(*p) for p in face]
            else:points=[(u+x,h+height,v+z) for u,h,v in face]
            assert len(points)==4 and all(isfinite(c) for p in points for c in p)
            a,b,c,d=points
            assert dist(a,b)>0 and dist(c,d)>0 and dist(a,d)>0,(label,kind,points)
            tally[kind]+=1
            if kind not in (tx.FLAG,tx.STANDARD,tx.REMNANT):continue
            assert a[1]>d[1] or kind==tx.REMNANT
            battle=siege.intensity(city,a[0]-x,a[2]-z) if city else 0
            mesh=bytearray()
            tx.emit(mesh,points,rgb,kind,battle)
            assert 0<len(mesh)<=16*3000 and len(mesh)%48==0
            # A single material/phase per sheet, top row on the crossbar.
            stamp=int.from_bytes(mesh[12:16],'little')>>9
            pins=set()
            for u,h,v,k in iter_unpack('<3fI',mesh):
                assert k>>9==stamp and k>>24==kind and isfinite(u+h+v)
                if not k&480:
                    root=(a,b) if a[1]>d[1] else (d,c)
                    t=(k&31)/30
                    assert dist((u,h,v),[r+(s-r)*t for r,s in zip(*root)])<.006
                    pins.add(k&31)
            assert len(pins)==31
            ages[(stamp>>6)&3]+=1
            flags[label]+=1

    for i,p in enumerate(PLACES.values()):
        base=liao.TERRACES.get(p.name,0.)
        inspect('town',settlement(p),p.x,p.z,base,p.name)
        for s in city_spans(p):
            if isinstance(s,CityWall):inspect('wall',walkway(s.kind,s.style),s.cx,s.cz,base,p.name)
        if i%100==0:print('Towns',i+1,flush=True)
    for group in milestones().values():
        for mark in group:
            if mark.road!=jt.KEY:inspect('road',monument(mark.kind,mark.quarter),mark.x,mark.z)
    for group in field_spans().values():
        for span in group:
            edge=wilderness.track(span.x,span.z)[1]
            style=liao.crossing(edge[6],span.kind,span) if edge else None
            inspect('span',walkway(span.kind,style),rotation=span)
    for name,x,z,y,w,d in jt.SITES:
        inspect('district',jingtong_art.place(name),x+jt.X,z+jt.Z,y+.08)
    for coast in (liao.south,liao.youtun):
        for x,z,size,angle,rig in coast.boats():
            m=Mesh()
            liaonan_art.hull(m,x,TIDE,z,size,angle,rig)
            inspect('vessel',m)
    for x,z,a,kind in liao.yalu.boats():
        m=Mesh()
        yalu_art.vessel(m,x,TIDE,z,a,kind)
        inspect('vessel',m)
    m=Mesh()
    youtun_art.pontoon(m)
    youtun_art.pontoon(m,beilu.axes()[beilu.BRIDGE],beilu.PONTOON,youtun_art.VERMILION)
    xifeng_art.ferry(m)
    inspect('ferries',m)
    assert set(tally)==tx.MATERIALS and len(ages)==4
    print('Placed models',dict(sources))
    print('Textiles by kind',dict(tally))
    print('Standards by source',dict(flags),'total',sum(flags.values()),'wear',dict(ages))


def secondary():
    """Generated neighbours and special locations outside the marker tables.
    Tally design variants separately from actual placements.
    """
    def verify(model):
        seen=Counter()
        if model:
            for pts,c,k in model.faces:
                if k not in tx.MATERIALS:continue
                data=bytearray()
                tx.emit(data,pts,c,k)
                assert len(data)%48==0 and len(data)>0
                for x,y,z,bits in iter_unpack('<3fI',data):
                    assert bits>>24==k and isfinite(x+y+z)
                seen[k]+=1
        return seen
    m=Mesh()
    patch=Patch(16344,-27366,survey=True)
    xifeng_art.wall(m,patch.ground)
    ferry=PLACES['镇江堡']
    yalu_art.landing(m,ferry.x,ferry.z,TIDE)
    print('Pass wall and landing',dict(verify(m)))
    catalog=Counter()
    for kind in sorted(YARD_MODELS):
        for i in range(3):catalog+=verify(ja.yard(kind,i))
    for kind in sorted(liao_art.KINDS):
        for seed in range(8):catalog+=verify(liao_art.satellite(kind,Random(seed)))
    print('Yard and camp generators',len(YARD_MODELS),len(liao_art.KINDS),'samples',dict(catalog))
    # Check the final pennant variant on every moored naval vessel,
    # including its vertical hoist after rotation and scaling.
    ships=0
    for coast in (liao.south,liao.youtun):
        for x,z,size,angle,rig in coast.boats():
            if rig!='军':continue
            m=Mesh()
            liaonan_art.hull(m,x,TIDE,z,size,angle,rig)
            seen=verify(m)
            assert seen[tx.RIBBON]==1 and seen[tx.SAIL]==48
            ships+=1
    print('Naval pennants',ships)


if __name__=='__main__':
    if '--secondary' not in sys.argv:audit()
    secondary()
