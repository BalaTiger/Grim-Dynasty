"""Regression checks for the hills, forts and open sea on the southern road."""
from math import dist
from . import liaonan as n, liaonan_art as art
from .world import LAND,PLACES,island
from .regions import locate
from .check_liao import verify,check_roads
from .check_jianzhou import both_ways
from .check_wild import single_goal
from .crossings import milestones
from .wilderness import PATHS,world,features,distance_to
from .scene import Patch
from .liao import side

def inlet():
    r=PATHS[n.XIONG]
    def at(s):return world(r,(s,96))
    centre=tuple(round(v/2)*2 for v in at(2024))
    single_goal(centre,at(1998),at(2022),at(2046),'West coast inlet')

def check():
    verify(n.KEYS,n.LINE,n.STYLES.values())
    marks=milestones()
    sites=[m for group in marks.values() for m in group if m.road in n.KEYS]
    kinds={m.kind for m in sites}
    assert art.KINDS<=kinds,art.KINDS-kinds
    for m in sites:
        assert island((m.x,m.z))==0 and features(m.x,m.z)[1]>1.12,m
        if m.kind in ('海堠','红衣炮垒','漕粮棚','碑'):
            assert side(m.road,m.t)=='明军',m
        if m.kind in ('旗标','旗帐院','旗帐','接防仓'):
            assert side(m.road,m.t)=='后金',m
    for k in art.KINDS:
        for face,_,_ in art.site(k).faces:
            assert all(abs(x)<=7 and abs(z)<=5.25 for x,_,z in face),k
    for i,(x,z,scale,angle,rig) in enumerate(n.boats()):
        for u,v,size,*_ in n.boats()[i+1:]:
            assert dist((x,z),(u,v))>(scale+size)*8.25,(x,z,u,v)
        assert island((x,z))<0 and distance_to(LAND[0],x,z)>8.5*scale,(x,z,rig)
    count=check_roads(n,marks)
    for key,s in ((n.AN,388),(n.GAI,405),(n.FU,664),(n.JIN,340)):
        def height(v):
            x,z=world(PATHS[key],(s,v))
            return Patch(round(x/2)*2,round(z/2)*2,survey=True).ground(x,z)
        assert height(0 if key==n.JIN else -133)>height(135)+4,key
    assert all(island(p.xy)>=0 for p in PLACES.values())
    a,b=PLACES['旅顺口'].xy
    pier=Patch(a-18,b+94)
    assert locate(a-28,b+95).name=='旅顺南埠'
    assert pier.surface(a-28,b+95) and not pier.surface(a-37,b+95)
    assert not pier.surface(a-29,b+104)
    assert all(pier.surface(a+i,b+51) for i in range(-51,32))
    both_ways([(a+x,b+z) for x,z in [(0,33),*n.QUAY]])
    print('Lushun pier and shoreline passed')
    inlet()
    print(len(sites),'marks,',count,'placements in',len(n.COURTS),'yards,',len(art.KINDS),'models,',len(n.boats()),'ships')

if __name__=='__main__':check()
