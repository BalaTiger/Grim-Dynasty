"""Export a scale plan and searchable static inspection table. No game hooks."""
from pathlib import Path
from math import sin,cos,ceil
from functools import lru_cache
import json
from .check_pilotage import pilot,ww,PLACES,envelope

HERE=Path(__file__).parent/'preview'
INK='#142729'
TEA='#f2dfba'
QUIET='#9cc2bc'
LAND='#39423f'
RIVER='#12505a'
EDGE='#789992'
TRACE='#57aea1'
GOLD='#ffd281'

def plan(rows):
    # Draw from the same water cells and model bounds as the collision test.
    from PIL import Image,ImageDraw,ImageFont
    factor=2
    image=Image.new('RGB',(1440*factor,960*factor),INK)
    draw=ImageDraw.Draw(image)
    @lru_cache(None)
    def font(size):
        return ImageFont.truetype('msyh.ttc',size*factor)
    def text(x,y,label,size=21,colour=TEA,anchor='lm'):
        draw.text((x*factor,y*factor),label,font=font(size),fill=colour,anchor=anchor)
    def line(points,col,width=1):
        draw.line([(x*factor,y*factor) for x,y in points],fill=col,width=round(width*factor))
    def poly(points,col,edge=None,width=1):
        draw.polygon([(x*factor,y*factor) for x,y in points],fill=col)
        if edge:line([*points,points[0]],edge,width)
    text(44,50,'苏州府    /    北水门进港转弯',36)
    text(1394,48,'平面等比例  ·  场景单位',22,QUIET,'rm')
    text(45,104,'青色为船体扫过的范围，金线为船的中心路径。浅色框包含收拢的桨和篷顶，尖角指向船头。',22,QUIET)
    p=PLACES['苏州府']
    for i,boat in enumerate(pilot.fleet(p)):
        left=44+690*i
        north,south=sorted((r for r in rows if r['name']==p.name and r['slot']==i+1),key=lambda r:r['astern'])
        box=envelope(boat)
        legs=pilot.arrival(p,boat)
        one,two=legs[-3:-1]
        scale=21
        def at(x,z):return left+(x+22)*scale,420+z*scale
        def rect(x,z,u,v,col):
            poly([at(x,z),at(u,z),at(u,v),at(x,v)],col)
        def label(x,z,string,size=19,colour=TEA):
            text(*at(x,z),string,size,colour,'mm')
        rect(-22,-12,9,15,LAND)
        for x,z,u,v in ww.cuts(p)[0]:
            rect(x,max(-12,z),u,min(15,v),RIVER)
        for x,z in ww.basin_cells(p):
            x-=p.x
            z-=p.z
            if not -11<=z<=13:continue
            for a,b in ((1,0),(-1,0),(0,1),(0,-1)):
                if (x+2*a+p.x,z+2*b+p.z) not in ww.basin_cells(p):
                    line([at(x+1+a-b,z+1+b+a),at(x+1+a+b,z+1+b-a)],EDGE,2)
        for z in (-9,-3):
            for x,u in ((-22,-4),(-4,4),(4,9)):
                line([at(x,z),at(u,z)],'#858b7f',3 if x!=-4 else 1)
        label(-12.5,-6,'石拱桥',23)
        label(-10,-10.55,'北水门方向  ↓',18,QUIET)
        rect(2.935,-1.2,4,2,'#808478')
        def pose(x,z,a):
            def pt(u,v):return at(x+cos(a)*u-sin(a)*v,z+sin(a)*u+cos(a)*v)
            return pt
        samples=[]
        for leg in (one,two):
            n=ceil(leg.length/.04)
            samples.extend(leg.at(j/n) for j in range(n))
        samples.append(two.at(1))
        x,z,_=one.at(0)
        rect(x-box.half,-12,x+box.half,z,TRACE)
        rect(boat.x-box.half,two.at(1)[1],boat.x+box.half,15,TRACE)
        def hull(pt):return [pt(t,w) for t,w in ((box.stern,-box.half),(box.bow,-box.half),(box.bow,box.half),(box.stern,box.half))]
        for sample in samples:poly(hull(pose(*sample)),TRACE)
        line([at(x,-12),*(at(u,v) for u,v,_ in samples),at(boat.x,15)],GOLD,2.5)
        for idx in (0,len(samples)//2,-1):
            pt=pose(*samples[idx])
            poly(hull(pt),'#216660',TEA,1.8)
            line([pt(box.stern,0),pt(box.bow-.6,0)],GOLD,2)
            poly([pt(box.bow-.12,0),pt(box.bow-1,.47),pt(box.bow-1,-.47)],GOLD)
        label(1.3,7.7,'弯道余量下限',18,QUIET)
        label(1.3,9.55,format(north['bend_margin'],'.3f'),27,GOLD)
        line([at(.3,13),at(5.3,13)],TEA,3)
        for xx in (.3,5.3):line([at(xx,12.75),at(xx,13.25)],TEA,2)
        label(2.8,12.05,'5',16)
        text(left,777,('西岸  ·  篷舟' if i==0 else '东岸  ·  划艇')+'     R = '+format(north['radius'],'g'),26)
        text(left,821,f"石桥余高 {north['bridge']:.2f}    北水门余高 {north['gate']:.2f}    南水门余高 {south['gate']:.2f}",20,QUIET)
        text(left,860,f"离栈台 {north['gap']:.2f}    最小船底余深 {min(north['bottom'],south['bottom']):.2f}",20,QUIET)
    line([(44,894),(1394,894)],'#466058')
    text(44,925,'两船均长 8.04、收桨宽 2.67。图中只截取石桥与弯道，余量按整船外接矩形连续扫掠计算。南门路线采用船尾先入的拖带方式。',19)
    image.resize((1440,960),Image.Resampling.LANCZOS).save(HERE/'pilot-turn.png')

def report(rows):
    from html import escape
    cells=[]
    def fmt(n):return '—' if n is None else format(n,'.3f').rstrip('0').rstrip('.')
    for r in sorted(rows,key=lambda t:(t['name']!='苏州府','gap' not in t,t['name'],t['slot'])):
        name=r['name']
        rig=dict(舟='划艇',网='篷舟',军='军船',帆='帆船').get(r['rig'],r['rig'])
        ship=' × '.join(fmt(f) for f in r['size'][:2])
        values=[name,str(r['slot']),rig,r['source'],'倒拖' if r['astern'] else '顺进',ship,*map(fmt,r['size'][2:]),
                *[fmt(r.get(k)) for k in ('radius','head','bottom','gap','length')]]
        cells.append('<tr data-kind="'+('berth' if 'gap' in r else 'anchor')+'">'+''.join('<td>'+escape(t)+'</td>' for t in values)+'</tr>')
    target=HERE/'pilotage.html'
    template=Path(__file__).with_name('pilot_table.html').read_text('utf8')
    target.write_text(template.replace('<!--RESULTS-->', '\n'.join(cells)),'utf8')

if __name__=='__main__':
    rows=json.loads((HERE/'pilotage.json').read_text('utf8'))
    plan(rows)
    report(rows)
