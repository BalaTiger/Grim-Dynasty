"""Sample the streamed terrain at reduced resolution for local atlas views."""
from functools import lru_cache
from math import floor
from PIL import Image
from . import wilderness as w

@lru_cache(64)
def tile(cx,cz):
    from .scene import Patch, TIDE
    p=Patch(cx,cz,survey=True)
    im=Image.new('RGB',(48,48))
    pixels=im.load()
    north=[p.ground(cx+i*4-94,cz-98) for i in range(48)]
    for j in range(48):
        z=cz+j*4-94
        west=p.ground(cx-98,z)
        for i in range(48):
            x=cx+i*4-94
            h=p.ground(x,z)
            if h<TIDE or p.border and not p.terrain(x,z)[2] or not p.border and not p.inland:
                color=(93,151,151)
            else:
                dx=h-west
                dz=h-north[i]
                light=1+.39*(dx+dz)/(20+dx*dx+dz*dz)**.5
                k=w.terrain(x,z)
                low=(173,182,133) if k in '堤圩梯茶' else (198,185,134) if k in '海沙塬' else (183,183,134)
                t=min(1,max(0,h/30))
                color=tuple(min(255,round((a*(1-t)+b*t)*light)) for a,b in zip(low,(160,121,81)))
            pixels[i,j]=color
            west=north[i]=h
    return im

def terrain(im,atlas,width,height):
    if atlas.factor<78:return
    x,z=atlas.world(0,0)
    a,b=atlas.world(width,height)
    for i in range(floor(x/192),floor(a/192)+1):
        for j in range(floor(z/192),floor(b/192)+1):
            left,top=atlas.point(i*192,j*192)
            right,bottom=atlas.point(i*192+192,j*192+192)
            pic=tile(i*192+96,j*192+96)
            im.paste(pic.resize((right-left,bottom-top),Image.Resampling.BILINEAR),(left,top))

def trails(d,atlas,width,height):
    from .regions import PATHS
    detailed=atlas.factor>=25
    near=atlas.factor>=78
    for key,r in sorted(PATHS.items(),key=lambda row:row[1].mode=='驿路'):
        if key==w.jt.KEY and atlas.scale>=.27:continue
        x,y=atlas.point(*r.point(0))
        a,b=atlas.point(*r.point(1))
        border=(490 if key in w.WIDE_ROADS else 165)*atlas.scale
        if max(x,a)<-border or min(x,a)>width+border or max(y,b)<-border or min(y,b)>height+border:continue
        if atlas.factor==1 and r.mode!='驿路':continue
        if atlas.factor<5 or key==w.jt.KEY:
            pts=[(x,y),(a,b)]
        else:
            p=w.plan(key)
            def line(route):return [atlas.point(*w.world(r,t)) for t in route]
            pts=line(p.main)
            if detailed:
                for approach in w.liao.approaches(key,r.length):
                    d.line(line(approach),fill='#fff6cc',width=max(1,round(2.8*atlas.scale)))
                for branch in p.trails:
                    xy=line(branch.points)
                    size=max(1,round(2.8*atlas.scale))
                    if near:d.line(xy,fill='#664f38',width=size+2,joint='curve')
                    d.line(xy,fill=('#ffead1' if branch.dead else '#fff6cc') if near else '#99834e',width=size,joint='curve')
                    if near and branch.dead:
                        u,v=xy[-1]
                        d.ellipse((u-4,v-4,u+4,v+4),fill='#9d4229',outline='#ffe7b8')
        if detailed:
            size=max(2,round(5*atlas.scale))
            d.line(pts,fill='#84572f',width=size+2,joint='curve')
            d.line(pts,fill='#ffda86',width=size,joint='curve')
        else:
            d.line(pts,fill='#ad6b42' if r.mode=='驿路' else '#b6a074',width=2 if r.mode=='驿路' else 1)
    if detailed:
        ferry=w.PLACES['镇江堡']
        d.line([atlas.point(ferry.x+x,ferry.z+z) for x,z in w.liao.yalu.RIVER_WALK],
               fill='#ffda86',width=max(2,round(5*atlas.scale)))
        p=w.PLACES['旅顺口']
        a,b,c,e=w.liao.south.DECK
        d.line([atlas.point(p.x+x,p.z+z) for x,z in w.liao.south.QUAY],
               fill='#ffda86',width=max(2,round(5*atlas.scale)))
        d.rectangle((atlas.point(p.x+a,p.z+c),atlas.point(p.x+b,p.z+e)),fill='#a46f44',outline='#694835')
    if near:
        from .crossings import cells,field_spans,TOWNS,city_spans
        from .city_wall import CityWall
        # Draw the hulls and planked lane at the actual crossing, not the road midpoint.
        for key,(a,b,v) in ((w.liao.youtun.DELTA,w.liao.youtun.PONTOON),
                            (w.liao.xifeng.RIVER,w.liao.xifeng.PONTOON),
                            (w.liao.beilu.BRIDGE,w.liao.beilu.PONTOON)):
            def ferry_point(s,t):
                return atlas.point(*w.world(PATHS[key],(s,v+t)))
            if not (-140<ferry_point(a,0)[0]<width+140 and -140<ferry_point(a,0)[1]<height+140):continue
            for s in range(a+12,b-6,6):
                d.line([ferry_point(s,t) for t in (-12,12)],fill='#5e4134',width=max(2,round(3*atlas.scale)))
            for color,thickness in [('#77452b',10),('#e9b675',7)]:
                d.line([ferry_point(s,0) for s in (a,b)],fill=color,width=round(thickness*atlas.scale))
        from .waterways import cuts
        from .defences import profile,openings
        for town in cells(TOWNS,atlas.x,atlas.z,780):
            x,z=town.xy
            if town.name in ('京师','通州') and abs(atlas.x-w.jt.X-320)<160:continue
            rect=(atlas.point(x-51,z-51),atlas.point(x+51,z+51))
            d.rectangle(rect,fill='#c9b887')
            def pt(u,v):return atlas.point(x+u,z+v)
            defence=profile(town.name)
            if town.kind not in ('capital','fort','jin') and defence.high:
                for east in (True,False):
                    for sign in (-1,1):
                        start,end=(defence.north,defence.south) if east else (-defence.x,defence.x)
                        def edge(a):
                            if east:return pt(sign*defence.x,a)
                            return pt(a,defence.north if sign<0 else defence.south)
                        for a,b,_ in [*openings(town,east,sign),(end,end,'')]:
                            d.line((edge(start),edge(a)),fill='#6e5140',width=max(2,round(defence.depth*atlas.scale)))
                            start=b
            for wall in city_spans(town):
                if not isinstance(wall,CityWall):continue
                tint='#735439' if wall.kind=='stockade' else '#585750'
                mx,mz,ox,oz=wall.edges
                for sign in (-1,1):
                    for east in (True,False):
                        def segment(u):return (mx*sign,u) if east else (u,mz*sign)
                        limit=mz if east else mx
                        gap=(5 if east or sign<0 else 6) if wall.gate(*segment(0)) else 0
                        for a,b in ((-limit,-gap),(gap,limit)):
                            d.line([pt(*segment(t)) for t in (a,b)],fill=tint,
                                   width=max(3,round((ox-44 if east else oz-43)*atlas.scale)))
                for step in wall.stairs:
                    d.line([pt(*step.point(t)) for t in (0,23)],fill=tint,width=max(3,round(4*atlas.scale)))
                    for t in range(0,17,4):
                        d.line([pt(*step.point(t,w)) for w in (-2,2)],fill='#f4da97',width=1)
                if wall.royal:d.line((pt(0,0),pt(51,0)),fill='#ffda86',width=6)
            d.line((pt(0,0),pt(0,51)),fill='#ffda86',width=6)
            for a,b,c,e in cuts(town)[0]:
                d.rectangle((pt(a,b),pt(c,e)),fill='#4f9098')
            if town.bridge:
                d.line((pt(-22,-6),pt(22,-6)),fill='#795639',width=max(4,round(7*atlas.scale)))
                d.line((pt(-22,-6),pt(22,-6)),fill='#ffda86',width=max(2,round(5*atlas.scale)))
        for s in cells(field_spans(),atlas.x,atlas.z,780):
            ends=[atlas.point(*s.point(a,0)) for a in (-32,32)]
            d.line(ends,fill='#4f3a27',width=round(8*atlas.scale))
            d.line(ends,fill='#ce9666',width=round(5*atlas.scale))
