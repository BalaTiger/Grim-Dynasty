"""The in-game map is rasterised from the live travel graph, at the requested scale."""
from functools import lru_cache
from math import hypot
import os
from pathlib import Path
import struct
from random import Random
from PIL import Image, ImageFont, ImageDraw, ImageFilter
from .regions import Wild, PATHS, locate
from .crossings import milestones, field_spans, city_spans
from . import jingtong as jt, wilderness as wild, wild_map, liao
from .jingtong_map import survey
from .world import (WIDTH, HEIGHT, PLACES, ROADS, LAND, RIVERS, RIDGES, JIN,
                    LOCI, nearest, project, geo, island)

W,H=1600,960
MAP=1210
PAPER='#e5d6af'
INK='#2c372f'
GOLD='#d8b874'
MILK='#f2e5c4'
RED='#9c3924'
CAMP_INK={liao.MING:RED,liao.MARCH:'#674321',liao.JIN:'#244569',**liao.yizhou.INK}
CAMP_LIGHT={liao.MING:'#e7794e',liao.MARCH:'#d4ab69',liao.JIN:'#85b9e6',**liao.yizhou.LIGHT}
SEA='#709e9b'
KEYS=('京师','南京','无锡','苏州府','山海关','宁远','锦州','大凌河','辽阳','沈阳','赫图阿拉','嘉峪关')
@lru_cache(None)
def font(size,style='book'):
    f={'book':'simkai.ttf','song':'simsun.ttc','ui':'msyh.ttc','bold':'msyhbd.ttc'}[style]
    return ImageFont.truetype(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/f),size)

def label(d,x,y,s,sz,color=INK,style='book',anchor='lm',outline=None):
    d.text((x,y),s,font=font(sz,style),fill=color,anchor=anchor,
           stroke_width=2 if outline else 0,stroke_fill=outline)

@lru_cache(1)
def wash():
    shade=Image.new('L',(800,180))
    d=ImageDraw.Draw(shade)
    for i in range(80):
        u=i*2
        d.ellipse((34+u,i*.71,766-u,179-i*.71),fill=round(165*(1-(1-i/80)**2)))
    im=Image.new('RGBA',shade.size,'#101a1b')
    im.putalpha(shade.filter(ImageFilter.GaussianBlur(10)))
    return im

def inscription(p):
    im=wash().copy()
    d=ImageDraw.Draw(im)
    if isinstance(p,Wild):
        title=p.title
        sub=p.kind if not p.road else '  ·  '.join((p.road.a,p.road.mode,p.road.b))
        if p.control:sub=p.control+'  /  '+sub
    else:
        title=p.title.split(' · ')[0]
        sub=p.region+'  ·  '+p.details[1]
    for y,txt,size,fg,face in ((63,title,62,'#ffebbc','book'),(137,sub,22,'#f4d192','ui')):
        label(d,400,y+3,txt,size,'#141917',face,'mm','#141917')
        label(d,400,y,txt,size,fg,face,'mm','#312518')
    for s in (-1,1):
        for x in range(12,219):
            d.line((400+s*x,106,400+s*x,107),fill=(235,193,112,round(255*(1-(x/219)**2))))
        d.polygon([(400+s*5,106),(400,101),(400-s*5,106),(400,111)],fill=GOLD)
    return im

def hud(p,percent=None,landmark='',reverse=False):
    h=110 if percent is not None else 86
    im=Image.new('RGB',(390,h),'#172d2d')
    d=ImageDraw.Draw(im)
    d.rectangle((4,4,385,h-5),outline='#92784b')
    control=p.control if isinstance(p,Wild) else None
    if not isinstance(p,Wild) and p.name in liao.ALL_TOWNS:
        control=p.details[0].split()[0]
    d.rectangle((10,10,16,h-11),fill=CAMP_LIGHT.get(control,'#b45033'))
    label(d,29,28,p.title,25 if control else 28,MILK)
    label(d,365,26,'M  舆图',15,GOLD,'ui','rm')
    if percent is None:
        label(d,31,60,'   /   '.join(p.details),16,GOLD,'ui')
    else:
        if control:
            label(d,230,27,control+' · '+(landmark or p.road.mode),15,CAMP_LIGHT[control],'ui','mm')
        else:label(d,224,27,landmark or p.road.mode,17,GOLD,'ui','mm')
        start,end=p.road.a,p.road.b
        if reverse:
            start,end=end,start
            percent=100-percent
        label(d,32,61,start,18,MILK,'ui')
        label(d,366,61,end,18,MILK,'ui','rm')
        what='东西进度' if (p.road.a,p.road.b)==jt.KEY else '路段进度'
        label(d,199,60,what+'  '+str(percent)+'%',16,GOLD,'ui','mm')
        u=33+round(3.32*percent)
        d.line((33,87,365,87),fill='#827455',width=3)
        d.line((33,87,u,87),fill=GOLD,width=3)
        for x in (33,116,199,282,365):
            d.ellipse((x-3,84,x+3,90),fill=MILK if x<=u else '#ae9466')
        d.polygon([(u,79),(u+8,87),(u,95),(u-8,87)],fill='#e4653d',outline=MILK)
    return im

def discovery_panel(site):
    im=Image.new('RGB',(390,86),'#172d2d')
    d=ImageDraw.Draw(im)
    d.rectangle((4,4,385,81),outline='#92784b')
    label(d,24,28,site.kind,27,MILK)
    label(d,365,26,'M  舆图',15,GOLD,'ui','rm')
    clues={'悬钟':'钟绳尚在，山风过时铜锈簌簌。','戍火台':'灯下留着换哨的更筹。','吊斗架':'绞索未断，石斗悬在半空。',
           '石灯塔':'石塔的旧灯还亮着。','渔火杆':'残网挂在双灯之间。'}
    label(d,24,59,'点双灯下的石阶进入' if site.door else clues[site.kind],16,GOLD,'ui')
    return im

class Atlas:
    def __init__(self):
        self.discovered={}
        self.selected=PLACES['京师']
        self.current=self.selected.xy
        self.home()

    def home(self):
        self.factor=1
        self.x,self.z=0,0

    @property
    def scale(self):
        return (H-92)/HEIGHT*self.factor

    def point(self,x,z):
        return round(MAP/2+(x-self.x)*self.scale),round(H/2+(z-self.z)*self.scale)

    def world(self,u,v):
        return self.x+(u-MAP/2)/self.scale,self.z+(v-H/2)/self.scale

    def zoom(self,u,v,k):
        if not 0<=u<MAP: u,v=MAP/2,H/2
        x,z=self.world(u,v)
        self.factor=min(160,max(1,self.factor*k))
        if self.factor==1: self.home()
        else:
            self.x=x-(u-MAP/2)/self.scale
            self.z=z-(v-H/2)/self.scale

    def select(self,u,v):
        if 19<=u<=288 and 773<=v<=828:
            self.x,self.z=self.current
            if jt.X-45<=self.x<=jt.X+685 and abs(self.z-jt.Z)<152:
                self.x,self.z=jt.X+320,jt.Z
                self.factor=134
            else:self.factor=126
        elif u<MAP:
            self.selected=nearest(*self.world(u,v))
        elif 440<=v<440+6*48:
            i=int((v-440)/48)*2+int(u>=1404)
            self.selected=PLACES[KEYS[i]]
            self.x,self.z=self.selected.xy
            self.factor=7 if self.selected.region=='辽东' else 4
        elif 850<v<939: self.home()

    def render(self,current,area=None):
        self.current=current
        if area is None:area=locate(*current)
        im=Image.new('RGB',(W,H),SEA)
        d=ImageDraw.Draw(im)
        rng=Random(1627)
        for i in range(1300):
            u,v=rng.randrange(MAP),rng.randrange(H)
            d.line((u,v,u+15,v-1),fill='#80aaa4')
        # Adjacent land is outside the playable boundary, but is not ocean.
        outside=[(83,15),(107,15),(108,21.5),(109,24),(112,30),(116,34),
                 (116.5,38),(118.4,40.28),(121,41.55),(123,41.4),(124.27,39.89),
                 (125.2,39.55),(125.5,38.7),(126.7,37.3),(126.3,35.6),(126.3,34.5),
                 (128.8,34.8),(129.5,36.5),(129,39.1),(130.6,42),(141,48),(141,60),(83,60)]
        d.polygon([self.point(*project(*p)) for p in outside],fill='#aaa987')
        for i in range(2300):
            u,v=rng.randrange(MAP),rng.randrange(H)
            if im.getpixel((u,v))==(170,169,135):
                d.line((u,v,u+8,v+2),fill='#a4a282')
        for poly in LAND:
            ring=[self.point(*p) for p in poly]
            for width,color in ((15,'#82aca4'),(8,'#b8c4a4')):
                d.line(ring+[ring[0]],fill=color,width=width,joint='curve')
            d.polygon(ring,fill=PAPER,outline='#586952',width=2)
        for ridge in RIDGES:
            for a,b in zip(ridge,ridge[1:]):
                x,z=self.point(*a)
                u,v=self.point(*b)
                if max(x,u)<-64 or min(x,u)>MAP+64 or max(z,v)<-64 or min(z,v)>H+64:continue
                for i in range(int(hypot(x-u,z-v)*.67)):
                    t=rng.random()
                    X,Y=x+(u-x)*t+rng.gauss(0,10),z+(v-z)*t+rng.gauss(0,11)
                    if not 0<X<MAP or not 0<Y<H: continue
                    r=rng.randrange(3,14)
                    d.polygon([(X-r,Y),(X,Y-r*1.25),(X+r,Y)],fill='#baba8e')
                    d.polygon([(X-r,Y),(X,Y-r*1.25),(X-r*.28,Y)],fill='#8e9a77')
                    d.line([(X-r,Y),(X,Y-r*1.25),(X+r,Y)],fill='#748465')
        from .waterways import network
        rivers,lanes=network()
        from .landings import channels
        for name,pts in (*rivers.items(),*lanes.items(),*channels().items()):
            pts=[self.point(*p) for p in pts]
            d.line(pts,fill='#4f9098' if name!='运河' else '#326474',
                   width=(4 if name in ['长江','黄河'] else 2),joint='curve')
        if 5<=self.factor<78:
            for _,width,pts in liao.channels(PATHS):
                d.line([self.point(*p) for p in pts],fill='#529097',
                       width=max(1,round(2*width*self.scale)),joint='curve')
        # Keep the sea visually distinct from the contested Ningjin corridor.
        if self.factor>=2:
            for lon,lat,txt in [(120.4,39.74,'辽 东 湾'),(123.45,39.36,'黄 海'),(121.8,38.2,'渤 海 海 峡')]:
                label(d,*self.point(*project(lon,lat)),txt,22,'#c8ddd2','book','mm')
        wild_map.terrain(im,self,MAP,H)
        survey(im,self.point,self.scale)
        wild_map.trails(d,self,MAP,H)
        if self.factor==1:
            for lon,lat,txt in [(123.2,34,'黄 海'),(123.4,28,'东 海'),(114.6,20,'南 海'),(103.6,41,'蒙 古 诸 部'),(99.2,33,'西 番')]:
                label(d,*self.point(*project(lon,lat)),txt,22,'#d9dfc4','book','mm')
        occupied=[]
        candidates=[]
        for p in PLACES.values():
            x,y=self.point(*p.xy)
            if x<2 or x>=MAP-4 or y<3 or y>=H-3: continue
            major=p.name in LOCI
            priority=0 if p==self.selected else 1 if p.name in KEYS else 2 if major else 3 if p.name.endswith('府') else 4
            color='#344d69' if p.name in JIN else RED if p.kind in ('fort','capital') or major else INK
            if p.name in liao.ALL_TOWNS and p.details[0].split()[0]==liao.MARCH:color=CAMP_INK[liao.MARCH]
            r=(5 if major else 3 if p.name.endswith('府') else 2)+(self.factor>2)
            if p.kind=='capital':
                d.rectangle((x-6,y-6,x+6,y+6),fill=RED,outline=MILK,width=2)
            else: d.ellipse((x-r,y-r,x+r,y+r),fill=color,outline=MILK if r>=4 else None)
            candidates.append((priority,p.name,x,y,color))
        dot_positions=[(x,y) for rank,n,x,y,c in candidates if rank<3 or self.factor>2]
        for rank,n,x,y,color in sorted(candidates):
            if rank>=3 and self.factor<1.4 and n not in ('西安府','云南府','福州府','兰州','太原府','开封府','大同府','长沙府','南昌府','贵阳府','桂林府','琼州府','重庆府','济南府','宁夏镇','甘州'): continue
            size=22 if rank<2 else (18 if self.factor==1 else 20)
            w=len(n)*size
            for dx,dy in [(15,0),(-w-15,0),(-w//2,-21),(-w//2,21),
                          (-w-14,-18),(14,20),(-w-14,20),(14,-18)]:
                a,b=x+dx,y+dy
                if a<4 or a+w>MAP-6 or b<16 or b>H-16 or (a<291 and (b<129 or b>758)):continue
                if any(l<=a+w and a<=r and abs(b-c)<size+4 for l,r,c in occupied):continue
                if any(a-5<px<a+w+5 and abs(py-b)<size*.5+3 for px,py in dot_positions): continue
                label(d,a,b,n,size,color,'book','lm',PAPER)
                occupied.append((a-2,a+w+2,b))
                break
        if self.factor>=25:
            def note(x,y,n,offset,color,size):
                w=len(n)*size*.5+4
                for b in (y+offset,y-offset):
                    if x<w+4 or x>MAP-w-4 or not 16<b<H-16:continue
                    if x-w<295 and (b<130 or b>755):continue
                    if any(l<=x+w and x-w<=r and abs(b-c)<size+6 for l,r,c in occupied):continue
                    if any(abs(px-x)<w+5 and abs(py-b)<size for px,py in dot_positions):continue
                    label(d,x,b,n,size,color,'book','mm',PAPER)
                    occupied.append((x-w,x+w,b))
                    break
            for name,width,pts in liao.channels(PATHS):
                visible=[self.point(*p) for p in pts]
                seen=[(u,v) for u,v in visible if 80<u<MAP-80 and 70<v<H-70]
                if seen:
                    x,y=seen[len(seen)//2]
                    note(x,y,name,0,'#1a5460',17)
            for road in PATHS.values():
                for i,(name,_) in enumerate(road.zones):
                    if (road.a,road.b)==jt.KEY and self.scale>=.27:
                        x,y=self.point(*jt.world(((90,10),(313,0),(513,-33)))[i])
                    else:
                        t=(i+.5)/len(road.zones)
                        key=road.a,road.b
                        if key in liao.qianshan.KEYS:t=liao.qianshan.label_station(key,road.length,i)/road.length
                        if key in liao.beilu.KEYS:t=liao.beilu.label_station(key,road.length,i)/road.length
                        if key in liao.xifeng.KEYS:t=liao.xifeng.label_station(key,road.length,i)/road.length
                        if key==jt.KEY:x,y=self.point(*road.point(t))
                        else:x,y=self.point(*wild.world(road,wild.plan(key).point(t*road.length)))
                    if 0<x<MAP and 0<y<H:
                        note(x,y,name,-31,'#386655' if area.name!=name else RED,19)
            if self.factor>=52:
                a,b,v=liao.youtun.PONTOON
                x,y=self.point(*wild.world(PATHS[liao.youtun.DELTA],((a+b)/2,v)))
                if 0<x<MAP and 0<y<H:note(x,y,'缆系浮桥',24,'#794827',18)
                port=PLACES['旅顺口']
                x,y=self.point(port.x-22,port.z+95)
                if 0<x<MAP and 0<y<H:note(x,y,'旅顺南埠',22,RED,18)
                ferry=PLACES['镇江堡']
                x,y=self.point(ferry.x+50,ferry.z+111)
                if 0<x<MAP and 0<y<H:note(x,y,'鸭绿江渡',22,CAMP_INK[liao.MARCH],18)
                for key in wild.PLANS:
                    for trail in wild.plan(key).trails:
                        x,y=self.point(*wild.world(PATHS[key],trail.target))
                        if 0<x<MAP and 0<y<H:
                            side=liao.side(key,trail.target[0]/PATHS[key].length,trail.name)
                            note(x,y,trail.name,23,CAMP_INK.get(side,'#853b25'),18)
                shapes={'cliff':'悬栈','gallery':'过街长廊','pass':'关门','junction':'跨道石券'}
                for index in (field_spans(),milestones()):
                    for group in index.values():
                        for m in group:
                            if m.kind in ('碑','旗标','断碑','路木'):continue
                            x,y=self.point(m.x,m.z)
                            if not 5<x<MAP-5 or not 6<y<H-6:continue
                            title=shapes.get(m.kind,m.kind)
                            if hasattr(m,'road'):
                                side=liao.side(m.road,m.t,m.camp)
                            else:
                                link=wild.track(m.x,m.z)[1]
                                key=link[6] if link else None
                                title=liao.crossing(key,m.kind,m) or title
                                side=liao.side(key,PATHS[key].projection(m.x,m.z)[0]) if key else None
                            ink=CAMP_INK.get(side,'#744429')
                            if getattr(m,'road',None) in liao.ALL_KEYS and any(
                                    left-5<x<right+5 and abs(y-row)<15 for left,right,row in occupied):
                                continue
                            d.polygon([(x,y-5),(x+5,y),(x,y+5),(x-5,y)],fill=ink,outline=MILK)
                            if hasattr(m,'road') and m.road in wild.PLANS and wild.destination(m.x,m.z,m.road):continue
                            note(x,y,title,27,ink,16)
        if self.factor>=52:
            for (a,b),name in self.discovered.items():
                x,y=self.point(a,b)
                if 12<x<MAP-12 and 35<y<H-12:
                    d.ellipse((x-7,y-7,x+7,y+7),fill='#823819',outline=MILK,width=2)
                    note(x,y,name,-24,'#762920',18)
        for xy,r,col in [(current,9,'#ffd65a'),(self.selected.xy,13,RED)]:
            x,y=self.point(*xy)
            d.ellipse((x-r,y-r,x+r,y+r),outline=col,width=3)
        d.rectangle((16,18,287,117),fill='#19302f',outline=GOLD,width=2)
        label(d,35,52,'大明舆图',38,MILK)
        label(d,36,92,'天启七年   ·   丁卯   /   1627',17,GOLD,'ui')
        d.rectangle((19,773,288,828),fill='#19302f',outline=GOLD)
        label(d,33,800,area.title,21,MILK)
        label(d,274,800,'定位',16,GOLD,'ui','rm')
        d.rectangle((19,836,288,937),fill='#243936',outline=GOLD)
        for j,(s,col) in enumerate([('明军与朝堂据点','#dd8863'),('后金据点','#92b9db'),
                                    ('争夺地',CAMP_LIGHT[liao.MARCH]),('府州与驿站',MILK)]):
            y=854+j*23
            d.ellipse((35,y-5,45,y+5),fill=col)
            label(d,58,y,s,16,MILK,'ui')
        if self.factor>=52 and 22200<self.x<24950 and -31600<self.z<-29500:
            d.rounded_rectangle((339,873,772,930),7,fill='#233731',outline=GOLD)
            for i,(tribe,color) in enumerate(liao.yizhou.LIGHT.items()):
                x=360+i*142
                d.polygon([(x,902),(x+6,896),(x+12,902),(x+6,908)],fill=color)
                label(d,x+22,902,tribe,18,MILK,'ui')
        label(d,265,861,'北 ↑',17,GOLD,'ui','rm')
        label(d,265,915,'× %.1f'%self.factor,16,GOLD,'ui','rm')
        if self.factor>=95 and abs(self.x-jt.X-320)<160 and abs(self.z-jt.Z)<92:
            label(d,602,92,'京 通 驿 路',34,INK,'book','mm',PAPER)
            d.line((456,124,748,124),fill='#88704a',width=1)
            for n,y,col in (('官道',843,'#ffda86'),('山径与纤道',882,'#f6ebc8')):
                d.line((887,y,957,y),fill='#825632',width=8)
                d.line((887,y,957,y),fill=col,width=5)
                label(d,976,y,n,20,INK,'book','lm',PAPER)
            label(d,520,853,'北上古槐寺，南下芦湾旧埠',22,INK,'book','mm',PAPER)
            label(d,520,893,'两岸由南北两座木桥相连',17,'#63563c','ui','mm',PAPER)
        elif self.factor>=78:
            d.rounded_rectangle((835,836,1186,937),8,fill='#233731',outline=GOLD)
            for i,(name,col) in enumerate([('官道','#ffda86'),('支路','#fff6cc'),('探索尽头','#bd5734')]):
                x=856+i*99
                if i==2:d.ellipse((x,859,x+10,869),fill=col,outline=MILK)
                else:d.line((x,864,x+27,864),fill=col,width=5-i*2)
                label(d,x+(18 if i==2 else 35),864,name,17,MILK,'ui')
            label(d,1010,909,'浅蓝为水域，深褐为高地',16,GOLD,'ui','mm')
        d.rectangle((MAP,0,W,H),fill='#172c2b')
        d.line((MAP+4,0,MAP+4,H),fill=GOLD,width=2)
        p=self.selected
        label(d,1245,62,'地 理  /  '+p.region,20,GOLD,'ui')
        label(d,1245,122,p.title,40,MILK)
        label(d,1245,184,p.details[0],24,'#e6ae79','ui')
        label(d,1245,227,p.details[1],23,MILK)
        label(d,1245,277,'东经 %.2f°   北纬 %.2f°'%geo(*p.xy),17,'#9db3a3','ui')
        links=[(a if b==p.name else b,t) for (a,b),t in ROADS.items() if p.name in (a,b)]
        if p.name=='镇江堡':links.append(('鸭绿江渡','江岸'))
        label(d,1245,319,('陆路   '+'  ·  '.join(a for a,t in links[:3])) if links else '海岛 · 暂无陆路',16,MILK,'ui')
        d.line((1245,360,1560,360),fill='#8b805a')
        label(d,1245,402,'要 地 速 查',22,GOLD)
        for i,n in enumerate(KEYS):
            a,b=1242+164*(i%2),442+48*(i//2)
            d.rectangle((a,b,a+152,b+41),fill=RED if n==p.name else '#29433f')
            label(d,a+76,b+19,n,21,MILK,'book','mm')
        d.line((1245,751,1560,751),fill='#8b805a')
        dx,dz=p.x-current[0],p.z-current[1]
        info='直线距离   %s  单位'%format(round(hypot(dx,dz)),',') if island(current)==island(p.xy) else '隔海相望 · 暂无陆路'
        label(d,1400,788,info,20,GOLD,'ui','mm')
        label(d,1400,849,'点选地点   ·   滚轮缩放   ·   M 返回',17,'#c1c8ae','ui','mm')
        label(d,1400,905,'重置全图',19,GOLD,'ui','mm')
        return im

def publish_ui(folder,im,name='overlay'):
    from .scene import publish
    publish(folder,name,struct.pack('<II',*im.size)+im.convert('RGBA').tobytes())

def export_maps(out):
    out.mkdir(exist_ok=True)
    a=Atlas()
    p=PLACES['京师']
    a.render(p.xy).save(out/'atlas.png')
    a.selected=PLACES['锦州']
    a.x,a.z=a.selected.xy
    a.factor=5
    a.render(p.xy).save(out/'liaodong.png')
    for title,origin,dest,zoom in [('宁锦营防','宁远','锦州',44),('京北驿路','京师','古北口',28),
                                   ('喜峰滦河道','喜峰口','滦州',29)]:
        start=PLACES[origin]
        a.selected=PLACES[dest]
        a.x,a.z=(start.x+a.selected.x)/2,(start.z+a.selected.z)/2
        a.factor=zoom
        a.render(start.xy).save(out/(title+'.png'))
    a.selected=PLACES['旅顺口']
    start=PLACES['辽阳']
    a.x,a.z=(start.x+a.selected.x)/2,(start.z+a.selected.z)/2
    a.factor=9.1
    a.render(start.xy).save(out/'辽南全线.png')
    a.selected=PLACES['镇江堡']
    a.x,a.z=(start.x+a.selected.x)/2,(start.z+a.selected.z)/2
    a.factor=17.6
    a.render(start.xy).save(out/'东八站全线.png')
    start=PLACES['海州卫']
    a.selected=PLACES['凤凰城']
    a.x,a.z=(start.x+a.selected.x)/2,(start.z+PLACES['岫岩'].z)/2+94
    a.factor=26
    a.render(start.xy).save(out/'千山横道.png')
    start=PLACES['锦州']
    a.selected=PLACES['义州']
    a.x,a.z=(start.x+PLACES['广宁'].x)/2-195,(start.z+PLACES['广宁'].z)/2-110
    a.factor=32
    a.render(start.xy).save(out/'锦义广宁.png')
    start=PLACES['大凌河']
    a.selected=PLACES['右屯']
    a.x,a.z=(start.x+PLACES['牛庄'].x)/2,-29640
    a.factor=29
    a.render(start.xy).save(out/'右屯粮道.png')
    a.selected=PLACES['通州']
    a.x,a.z=PATHS['京师','通州'].point(.5)
    a.factor=134
    a.render((a.x,a.z)).save(out/'jingtong.png')
    for name,k,s in [('山海关外',('山海关','中前所'),430),('关宁驿路',('宁远','塔山'),373),
                     ('塔山营防',liao.beilu.NARROWS,212),('松杏两坡',liao.beilu.ORCHARD,187),
                     ('喜峰关图',liao.xifeng.PASS,251),('燕山栈道',liao.xifeng.PASS,650),
                     ('三屯营图',liao.xifeng.PASS,1076),('孤竹山图',liao.xifeng.PASS,1540),
                     ('滦河州渡',liao.xifeng.RIVER,285),
                     ('凌水两渡',liao.beilu.BRIDGE,127),('温榆河曲',liao.beilu.PLAIN,456),
                     ('牛山南北',liao.beilu.PLAIN,1016),('白潮津渡',liao.beilu.PLAIN,1492),
                     ('石匣营城',liao.beilu.VALLEY,342),('古北关墙',liao.beilu.VALLEY,900),
                     ('滦河合口',('蓟州','永平府'),3190),('太湖圩田',('无锡','苏州府'),290),
                     ('锦凌双道',liao.MAIN[0],255),('闾山前线',liao.MAIN[1],804),
                     ('辽泽水路',liao.MAIN[2],779),('辽河渡口',liao.MAIN[2],1570),
                     ('东京西郊',liao.MAIN[3],1280),('浑河两岸',liao.MAIN[4],1180),
                     ('高湾河曲',liao.east.HUN,515),('两河夹口',liao.east.FORK,304),
                     ('苏子河曲',liao.east.SUZI,465),('榛林猎围',liao.east.SUZI,1425),
                     ('蒲河屯田',liao.north.SOUTH,333),('懿路两道',liao.north.SOUTH,858),
                     ('凡河山路',liao.north.SOUTH,1308),('开原关市',liao.north.NORTH,408),
                     ('千山驿路',liao.south.AN,568),('耀州盐路',liao.south.GAI,883),
                     ('熊岳海道',liao.south.XIONG,575),('浮渡石峡',liao.south.XIONG,1592),
                     ('复州海湾',liao.south.FU,617),('黑山地峡',liao.south.FU,1310),
                     ('旅顺海防',liao.south.JIN,924),
                     ('青石岭图',liao.yalu.PASS,747),('摩天岭图',liao.yalu.PASS,1286),
                     ('红松谷图',liao.yalu.PINE,323),('草河谷图',liao.yalu.VALLEY,448),
                     ('凤凰山图',liao.yalu.VALLEY,738),('叆河两汊',liao.yalu.RIVER,834),
                     ('鸭绿江防',liao.yalu.RIVER,1120),
                     ('析木河谷',liao.qianshan.JADE,282),('龙凤峪图',liao.qianshan.DIVIDE,283),
                     ('分水岭图',liao.qianshan.DIVIDE,696),('五涉河图',liao.qianshan.DIVIDE,1130),
                     ('岫东谷口',liao.qianshan.WALL,328),('哨河两岸',liao.qianshan.WALL,710),
                     ('鸡冠山图',liao.qianshan.WALL,1103),('凤凰西垒',liao.qianshan.WALL,1530),
                     ('牛海驿道',liao.haizhou.ROAD,287),('柳湾水网',liao.haizhou.ROAD,150),
                     ('海西堡图',liao.haizhou.ROAD,425),('凌南仓防',liao.youtun.GRAIN,325),('枯凌盐场',liao.youtun.DELTA,360),
                     ('东海潮堤',liao.youtun.DELTA,860),('辽泽南淀',liao.youtun.DELTA,1334),
                     ('三岔渡图',liao.youtun.DELTA,1788),('牛庄水网',liao.youtun.DELTA,2190),
                     ('锦北边墙',liao.yizhou.STEPPE,322),('半边山图',liao.yizhou.STEPPE,544),
                     ('泥河三营',liao.yizhou.STEPPE,926),('青山古渡',liao.yizhou.FOREST,282),
                     ('闾山西坡',liao.yizhou.FOREST,549),('牵马岭图',liao.yizhou.FOREST,830),
                     ('盘岭营防',liao.yizhou.FOREST,1096)]:
        r=PATHS[k]
        a.selected=PLACES[k[1]]
        a.x,a.z=r.point(s/r.length)
        a.factor=154 if name in ('柳湾水网','海西堡图','凌水两渡','松杏两坡','塔山营防') else 112
        if name=='牛海驿道':
            a.x-=49
            a.z+=66
            a.factor=98
        a.render(wild.world(r,wild.plan(k).point(s))).save(out/(name+'.png'))

def export_world(out):
    import json
    from .city_design import plan
    from .defences import profile
    from .waterways import network,cuts
    from .landings import channels
    wild.prepare()
    (out/'world.json').write_text(json.dumps(dict(year=1627,width=WIDTH,height=HEIGHT,
        locations=[dict(name=p.name,title=p.title,region=p.region,x=p.x,z=p.z,
                        scene=p.kind,bridge=p.bridge,defence=profile(p.name).works,canals=cuts(p)[0],
                        district=plan(p).role,landscape=plan(p).land,bridgeStyle=plan(p).bridge,
                        faction=p.details[0] if p.kind in ('fort','jin') or p.name in LOCI else None,
                        landmark=p.details[1]) for p in PLACES.values()],
        routes=[(a,b,t) for (a,b),t in ROADS.items()],land=LAND,rivers=network()[0],outlets=list(network()[1].values()),wharves=channels(),ridges=RIDGES,
        roadAreas=[dict(start=r.a,end=r.b,segments=r.zones) for r in PATHS.values()],
        jingTong=dict(origin=(jt.X,jt.Z),pathsXZHeight=jt.ROUTES,bridges=jt.BRIDGES,exploration=jt.NAMES),
        jianzhou=dict(terraces=liao.east.TERRACES,channels=liao.east.channels(PATHS),
                      courts=liao.east.COURTS,approaches=[(k,list(liao.east.approaches(k,PATHS[k].length))) for k in liao.east.KEYS]),
        liaobei=dict(channels=liao.north.channels(PATHS),courts=liao.north.COURTS,
                     crossings=[(k,list(liao.north.crossings(k,PATHS[k].length))) for k in liao.north.KEYS]),
        liaonan=dict(channels=liao.south.channels(PATHS),courts=liao.south.COURTS,
                     quay=liao.south.QUAY,boats=liao.south.boats(),crossings=list(liao.south.SPANS.items())),
        yalu=dict(terraces=liao.yalu.TERRACES,channels=liao.yalu.channels(PATHS),courts=liao.yalu.COURTS,
                  crossings=list(liao.yalu.SPANS.items()),boats=liao.yalu.boats(),riverWalk=liao.yalu.RIVER_WALK,
                  wharf=liao.yalu.WHARF,landings=sorted(liao.yalu.LANDINGS)),
        xifeng=dict(channels=liao.xifeng.channels(PATHS),courts=liao.xifeng.COURTS,
                    crossings=list(liao.xifeng.SPANS.items()),pontoon=liao.xifeng.PONTOON),
        beilu=dict(channels=liao.beilu.channels(PATHS),courts=liao.beilu.COURTS,
                   crossings=list(liao.beilu.SPANS.items()),pontoon=liao.beilu.PONTOON,
                   patrols={'林间暗哨':liao.side(liao.beilu.ORCHARD,0,'林间暗哨')}),
        qianshan=dict(terraces=liao.qianshan.TERRACES,channels=liao.qianshan.channels(PATHS),
                      courts=liao.qianshan.COURTS,crossings=list(liao.qianshan.SPANS.items())),
        haizhou=dict(channels=liao.haizhou.channels(PATHS),courts=liao.haizhou.COURTS,
                     crossings=list(liao.haizhou.SPANS.items())),
        youtun=dict(terraces=liao.youtun.TERRACES,channels=liao.youtun.channels(PATHS),courts=liao.youtun.COURTS,
                    crossings=list(liao.youtun.SPANS.items()),posts=liao.youtun.POSTS,boats=liao.youtun.boats(),
                    pontoon=liao.youtun.PONTOON),
        yizhou=dict(terraces=liao.yizhou.TERRACES,channels=liao.yizhou.channels(PATHS),courts=liao.yizhou.COURTS,
                    crossings=list(liao.yizhou.SPANS.items()),camps=liao.yizhou.CAMPS,posts=liao.yizhou.POSTS),
        frontier=[dict(road=key,main=p.main,landscapes=p.styles,branches=[vars(b) for b in p.trails],
                       basins=p.pools,heights=p.hills,control=liao.SIDES.get(key),crossingStyle=liao.crossing(key)) for key in wild.PLANS for p in [wild.plan(key)]],
        crossings=[(s.kind,s.x,s.z,s.high) for p in PLACES.values() for s in city_spans(p)]+
                  [(s.kind,s.x,s.z,s.high) for group in field_spans().values() for s in group],
        waymarks=[(m.kind,m.x,m.z,*m.road) for group in milestones().values() for m in group]),
        ensure_ascii=False,indent=1),encoding='utf8')

if __name__=='__main__':
    out=Path(__file__).parent/'preview'
    export_maps(out)
    export_world(out)
