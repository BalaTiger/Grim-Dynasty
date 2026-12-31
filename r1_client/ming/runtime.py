"""Session ownership and overlapped Recast rebuilds for the R1 driver."""
from concurrent.futures import ThreadPoolExecutor
try:
    from concurrent.futures import InterpreterPoolExecutor as TerrainExecutor
except ImportError:  # Python before 3.14
    from concurrent.futures import ProcessPoolExecutor as TerrainExecutor
from pathlib import Path
from math import hypot
import os
import site
from .atlas import Atlas, hud, inscription, publish_ui
from .regions import Wild, locate, progress
from .crossings import cells, milestones
from . import jingtong as jt, liao, stream_build, weather
from .scene import STEP
from .world import PLACES, nearest
from r1_detour_paths import DetourPaths

# Fixed viewpoints for the non-interactive single-frame renderer only.
VIEWS={'朝阳门':(11664,-26052),'朝阳门外':(11786,-26052),
       '八里庄':(11938,-26050),'通惠河西岸':(12104,-26052),
       '红螺隘':(22206,-28268),'剑门栈道':(-13304,-5392),
       '江南廊桥':(21118,1338),'宁远城门':(21928,-28004),
       '运河柳岸':(21120,-2554)}
# Eye-level proportion checks, within the existing walkable streets.
VIEWS['京师配殿门前']=(jt.X+20.75,jt.Z+2.85)
VIEWS['八里庄藏兵硐']=(11932,-26028)
VIEWS['滦河望塔']=(17247,-26070)
for view,town,dx,dz in (
        ('苏州南水门','苏州府',3,59),('苏州北水门','苏州府',7,-42),
        ('崖州东门','崖州',32,-12),('崖州南门','崖州',0,5),
        ('宁远南门','宁远',0,55),('大同南门','大同府',0,55),
        ('西安南门','西安府',0,56),('平遥南门','平遥',0,56),
        ('月港外埠','月港',-32,18),('苏州回船处','苏州府',-4,12),('苏州水巷','苏州府',-5,32)):
    VIEWS[view]=(PLACES[town].x+dx,PLACES[town].z+dz)
VIEWS['苏州竹岸']=(PLACES['苏州府'].x-5.92,PLACES['苏州府'].z+6.85)
VIEWS['苏州民居檐下']=(PLACES['苏州府'].x-19.15,PLACES['苏州府'].z+26.4)
VIEWS['宁远南城内']=(PLACES['宁远'].x+16,PLACES['宁远'].z+18)
# Off-road and courtyard comparisons, on walkable ground outside each yard.
VIEWS.update({'桦沟林地':(30778,-31500),'南淀苇根':(24918,-28958),'五道河砾岸':(27852,-27184)})
for view,town,dx,dz in (('右屯西仓','右屯',-18,16),('义州布市','义州',18,16),
                        ('金州炮台','金州卫',-18,16),('镇江防楼','镇江堡',-18,16)):
    VIEWS[view]=(PLACES[town].x+dx,PLACES[town].z+dz)
VIEWS.update({name:(jt.X+x,jt.Z+z) for name,x,z in (
    ('京师南城内',16,18),('京师东南角',46,46),('京师登城阶',8,24),
    ('京师城外环道',52,32),('京师东门外',52,14),('京师城东草地',38,32),
    ('京师殿阶夹道',24,15),('京师殿东',28,12),('通惠河牌坊',404,-47),
    ('朝阳门外',98,10),('八里庄',302,-2),('通惠河西岸',438,-34),
    ('岗南驿路',154,52),('古槐坡',126,-42),('古槐寺',166,-90),
    ('古槐坡北崖',203.815,-118.518),('古槐坡崖脚',205.806,-153.162),
    ('古槐坡西缘',188.85,-117.617),('槐谷硐前',197,-149),
    ('北木桥',460,-34),('南堤纤道',440,62),('芦湾旧埠',416,94),('芦湾粮船',431,94),
    ('土岗岔路',110,24),('八里庄西岭',260,-24),('旧寨回望',354,6),
    ('水碾沟',408,28),('坡上回望',188,-46),('渡口',420,94))})

def viewpoints():
    from .frontier import KEYS
    from .wilderness import plan, world, PATHS
    quay=PLACES['旅顺口']
    sites={'旅顺南埠':(quay.x-22,quay.z+96),'旅顺栈桥':(quay.x-29,quay.z+96),'旅顺港汊':(quay.x-6,quay.z+96)}
    yi=PLACES['义州']
    sites['奉国寺前院']=(yi.x,yi.z-18)
    ferry=PLACES['镇江堡']
    sites['鸭绿江渡']=(ferry.x+50,ferry.z+112)
    for key in list(dict.fromkeys(KEYS+liao.ALL_KEYS))+[('无锡','苏州府'),('嘉峪关','肃州卫'),('剑门关','绵州')]:
        for i,branch in enumerate(plan(key).trails):
            name=branch.name or key[0]+branch.model+str(i)
            x,z=world(PATHS[key],branch.target)
            if name=='羊角峪塔院':
                # Leave room above the tower for the route display.
                x,z=x-6,z+10
            sites[name]=round(x/2)*2,round(z/2)*2
    for name,key,s in [('迁安盘道',('蓟州','永平府'),2370),
                       ('滦河东堤',('蓟州','永平府'),3310),
                       ('塔山隘口',('塔山','杏山'),204),
                       ('泃水岔口',('通州','蓟州'),1111),
                       ('潞堤岔口',('通州','蓟州'),165),
                       ('松锦浅滩',('松山','锦州'),147),
                       ('高湾北径',liao.east.HUN,685),
                       ('山城折返坡',liao.east.FORK,416),
                       ('苏河渡头',liao.east.SUZI,525),
                       ('桦沟深林',liao.east.SUZI,688),
                       ('榛林山道',liao.east.SUZI,1538),
                       ('横岗登城道',liao.east.SUZI,1763),
                       ('辽北秋田',liao.north.SOUTH,219),
                       ('东山回头坡',liao.north.SOUTH,1063),
                       ('凡河河滩',liao.north.SOUTH,1290),
                       ('龙首山道',liao.north.NORTH,168),
                       ('清河浅渡',liao.north.NORTH,548),
                       ('千山盘坡',liao.south.AN,428),
                       ('耀州回头路',liao.south.GAI,653),
                       ('大清河石滩',liao.south.GAI,1280),
                       ('浮渡海岸',liao.south.XIONG,1458),
                       ('西海湾道',liao.south.XIONG,2007),
                       ('黑山山门',liao.south.FU,1421),
                       ('南关山路',liao.south.JIN,689),
                       ('摩天回头坡',liao.yalu.PASS,1150),
                       ('红松岭路',liao.yalu.PINE,186),
                       ('松站河甸',liao.yalu.VALLEY,522),
                       ('叆河浅滩',liao.yalu.RIVER,856),
                       ('首山回马坡',liao.beilu.BEACON,156),('松锦西渡',liao.beilu.BRIDGE,133),
                       ('喜峰南坡',liao.xifeng.PASS,156),('潘口回头弯',liao.xifeng.PASS,476),
                       ('栗沟回折',liao.xifeng.PASS,853),('滦阳河湾',liao.xifeng.PASS,1280),
                       ('孤竹山腰',liao.xifeng.PASS,1615),('漆水山口',liao.xifeng.PASS,1790),
                       ('石梯子东岸',liao.xifeng.RIVER,278),('滦河桥心',liao.xifeng.RIVER,312),
                       ('顺义河弯',liao.beilu.PLAIN,337),('潮河大拐',liao.beilu.VALLEY,552),
                       ('青风盘岭',liao.beilu.VALLEY,731),('卧虎西峰',liao.beilu.VALLEY,820),
                       ('马风弯道',liao.qianshan.JADE,149),('塔下转山',liao.qianshan.JADE,413),
                       ('松坨盘岭',liao.qianshan.DIVIDE,513),('偏岭回头弯',liao.qianshan.DIVIDE,855),
                       ('初涉偏岭河',liao.qianshan.DIVIDE,1048),('五道河滩',liao.qianshan.DIVIDE,1301),
                       ('哨子河滩',liao.qianshan.WALL,607),('柞林回折',liao.qianshan.WALL,944),
                       ('山下暖河',liao.qianshan.WALL,1261),('西冈望城',liao.qianshan.WALL,1625),
                       ('柳堤回湾',liao.haizhou.ROAD,115),('卫田折坡',liao.haizhou.ROAD,339),
                       ('临清西道',liao.haizhou.ROAD,482),('凌南车道',liao.youtun.GRAIN,302),('仓前双堤',liao.youtun.GRAIN,514),
                       ('白碱盐道',liao.youtun.DELTA,570),('潮沟回折',liao.youtun.DELTA,1003),
                       ('南淀秋苇',liao.youtun.DELTA,1238),('沙脊车辙',liao.youtun.DELTA,1541),
                       ('三岔河浮桥',liao.youtun.DELTA,1793),('浮桥西岸',liao.youtun.DELTA,1755),
                       ('大定折坡',liao.yizhou.STEPPE,461),('石河沙汀',liao.yizhou.STEPPE,724),
                       ('凌河浅洲',liao.yizhou.FOREST,218),('闾山林径',liao.yizhou.FOREST,683),
                       ('牵马折道',liao.yizhou.FOREST,889),('东沟下岭',liao.yizhou.FOREST,985)]:
        x,z=world(PATHS[key],plan(key).point(s))
        sites[name]=round(x/2)*2,round(z/2)*2
    # A ground target in front of each elevated crossing.
    from .crossings import field_spans
    from .wilderness import prepare,track
    prepare()
    for group in field_spans().values():
        for span in group:
            link=track(span.x,span.z)[1]
            if link and link[6] in liao.ALL_KEYS:
                key=link[6]
                if key==liao.haizhou.ROAD or key in liao.qianshan.KEYS or key in liao.beilu.KEYS or key in liao.xifeng.KEYS:
                    x,z=span.point(-15,0)
                    sites[liao.crossing(key,span.kind,span)]=round(x/2)*2,round(z/2)*2
                x,z=span.point(0,17 if span.c>0 else -17)
                sites[liao.crossing(key,span.kind,span)+'近景']=round(x/2)*2,round(z/2)*2
    r=PATHS[liao.beilu.BRIDGE]
    sites['凌水桥心']=tuple(round(t/2)*2 for t in r.point(132/r.length,64))
    return sites

def landmark(p,patch,x,z):
    if not isinstance(p,Wild) or not p.road:return ''
    if p.name=='鸭绿江渡':return '江口渡棚'
    if p.name=='旅顺南埠':return '补给栈桥'
    if (p.road.a,p.road.b)==jt.KEY:return jt.near_landmark(x-jt.X,z-jt.Z)
    from .wilderness import destination, track
    if (p.road.a,p.road.b)==liao.youtun.DELTA:
        a,b,v=liao.youtun.PONTOON
        if a<=p.road.projection(x,z)[0]*p.road.length<=b and abs(z-p.road.z-(x-p.road.x)*p.road.dz/p.road.dx-v)<8:
            return '缆系浮桥'
    trail=destination(x,z,(p.road.a,p.road.b))
    if trail:return trail.model
    names={'pass':'关门','gallery':'过街长廊','cliff':'悬栈','junction':'跨道石券'}
    for s,_ in patch.fields:
        if (x-s.x)**2+(z-s.z)**2<32**2:
            return liao.crossing((p.road.a,p.road.b),s.kind,s) or names[s.kind]
    for m in cells(milestones(),x,z,26):
        if m.road==(p.road.a,p.road.b):return '里程碑' if m.kind=='碑' else m.kind
    edge=track(x,z)[1]
    if edge and edge[7]:return '探路' if edge[7].dead else '支路'
    return ''

class World:
    def __init__(self):
        self.atlas=Atlas()
        self.visible=False
        self.pool=ThreadPoolExecutor(max_workers=1)
        # A fresh interpreter may not inherit the launcher's sys.path,
        # especially when the client was imported from another directory.
        self.terrain=TerrainExecutor(max_workers=1,initializer=site.addsitedir,
                                     initargs=(str(Path(__file__).resolve().parents[1]),))
        self.pending=None
        self.inside=self.intent=self.returning=None
        self.found=set()
        self.here=self.last_pos=self.last_panel=self.origin=None
        self.weather_packet=weather.PACKETS['京畿暮色']

    def build(self,x,z,*,streamed=False):
        if streamed:
            # CPU-bound geometry and its garbage collector must not run under
            # the animation interpreter's lock. The I/O thread owns the helper
            # process and waits here, never in the driver loop.
            patch=self.terrain.submit(stream_build.stage,self.folder,x,z).result()
        else:
            from .spawn import initial
            patch=initial(self.folder,x,z)
        return self.navigation(patch)

    def navigation(self,patch):
        nav=DetourPaths(prepared=True,session_dir=self.folder,
                        exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
        try:
            nav.require_running()
        except Exception:
            nav.close()
            raise
        return patch,nav

    def adopt(self,driver,pair):
        previous=getattr(driver,'detour',None)
        # Only one build may be outstanding. Its temporary file remains
        # private until the matching Recast server has reported ready.
        folder=Path(self.folder)
        (folder/'scene.tmp').replace(folder/'scene.bin')
        self.patch,driver.detour=pair
        driver.solids=self.patch.solids
        driver.surface=self.patch.surface
        if previous is not None:
            self.pool.submit(previous.close)

    def attach(self,driver,folder):
        self.folder=folder
        if not os.getenv('MING_CAPTURE') or os.getenv('MING_STARTUP_TEST'):
            self.terrain.submit(stream_build.warm)
        # Only the hidden, one-frame art capture starts at a named site.
        # Interactive sessions spawn once, then move solely through Driver.tick.
        name=os.getenv('MING_START','京师') if os.getenv('MING_CAPTURE') else '京师'
        tracked=os.getenv('MING_CAPTURE') and os.getenv('MING_CAMERA_TRACK')
        point=os.getenv('MING_CAMERA_SITE') if tracked else None
        if not point and name not in PLACES and name not in VIEWS:VIEWS.update(viewpoints())
        if point or name in VIEWS:
            x,z=map(int,point.split(',')) if point else VIEWS[name]
            # A capture may target a half-tile lane. Keep the terrain
            # lattice aligned with the same footprint masks as live play.
            cx,cz=int(x//2)*2,int(z//2)*2
        else:
            p=PLACES[name]
            cx,cz=p.xy
            x,z=cx,cz+8
        self.adopt(driver,self.build(cx,cz))
        if tracked and not self.patch.surface(x,z):
            _,x,z=min((i*i+j*j,x+i,z+j) for i in range(-18,19) for j in range(-18,19)
                      if self.patch.surface(x+i,z+j))
        self.atlas.selected=nearest(x,z)
        driver.pos=(x,self.patch.surface(x,z)[0],z)
        if os.getenv('MING_CAPTURE') and os.getenv('MING_GROTTO'):
            door=min((s for s in self.patch.sights if s.door),key=lambda s:hypot(s.x-x,s.z-z))
            self.transfer(driver,door)
            if os.getenv('MING_GROTTO')=='inner':
                a,b=self.patch.goal
                driver.pos=(a,driver.pos[1],b+3)
            if os.getenv('MING_GROTTO')=='map':
                self.visible=True
        self.display(driver)

    def transfer(self,driver,door):
        from . import grotto
        from r1_detour_paths import write_triangles
        if self.inside is None:
            cave=grotto.Grotto(door)
            cave.stage(self.folder)
            write_triangles(Path(self.folder)/'r1_detour_cells.txt',cave.nav)
            old=self.patch.cx,self.patch.cz
            self.adopt(driver,self.navigation(cave))
            self.inside=door
            # Prepare the matching exterior while exploring. Its temporary
            # packet is private until the return stairs are actually used.
            self.returning=self.pool.submit(self.build,*old,streamed=True)
            x,z=grotto.ENTRY
        else:
            self.adopt(driver,self.returning.result())
            x,z=self.inside.x,self.inside.z
            self.inside=self.returning=None
        driver.pos=(x,self.patch.surface(x,z)[0],z)
        driver.route=[]
        driver.last_goal=self.intent=self.last_pos=self.last_panel=self.here=None
        self.display(driver)

    def display(self,driver):
        x,_,z=driver.pos
        if self.inside:
            from . import grotto
            self.weather_packet=weather.PACKETS[weather.INDOOR]
            self.patch.trail.add((int(x//2)*2+1,int((z+1)//2)*2))
            if hypot(x-self.patch.goal[0],z-self.patch.goal[1])<5:
                self.found.add(self.inside)
            found=self.inside in self.found
            panel=self.inside,found,z>9,hypot(x-self.patch.goal[0],z-self.patch.goal[1])<5,self.visible
            if panel!=self.last_panel:
                if self.last_panel is None:
                    from PIL import Image
                    publish_ui(self.folder,Image.new('RGBA',(1,1)),'title')
                publish_ui(self.folder,grotto.panel(self.patch,x,z,found,self.visible))
                self.last_panel=panel
            return
        if self.visible:
            self.last_panel=None
            publish_ui(self.folder,self.atlas.render((x,z),self.here))
            return
        if self.last_panel is not None and self.last_pos==(x,z):return
        self.last_pos=x,z
        area=locate(x,z,self.here)
        if area!=self.here:
            self.weather_packet=weather.PACKETS[weather.profile(area)]
            if not isinstance(area,Wild):
                self.origin=area.name
            self.here=area
            if os.getenv('MING_CAPTURE') and os.getenv('MING_HIDE_TITLE'):
                # The one-frame renderer waits for both UI resources.
                from PIL import Image
                title=Image.new('RGBA',(1,1))
            else:title=inscription(area)
            publish_ui(self.folder,title,'title')
        reverse=isinstance(area,Wild) and area.road is not None and self.origin==area.road.b
        nearby=[s for s in self.patch.sights if s.approached(self.patch,driver.pos)]
        if nearby:
            s=min(nearby,key=lambda a:hypot(x-a.x,z-a.z))
            self.atlas.discovered[s.x,s.z]=s.kind
            panel=s.kind,s.door
            if self.last_panel!=panel:
                from .atlas import discovery_panel
                publish_ui(self.folder,discovery_panel(s))
                self.last_panel=panel
            return
        panel=area,progress(area,x,z),landmark(area,self.patch,x,z),reverse
        if self.last_panel!=panel:
            publish_ui(self.folder,hud(*panel))
            self.last_panel=panel

    def event(self,driver,kind,u,v):
        if kind==3:
            self.intent=None
            if not self.visible:self.display(driver)
            self.visible=not self.visible
            if self.visible:
                if not self.inside:
                    self.atlas.selected=nearest(driver.pos[0],driver.pos[2])
                    self.atlas.home()
                driver.route=[]
        elif not self.visible:
            if kind in (1,2):
                previous=self.intent
                self.intent=None
                for s in self.patch.sights:
                    if not (s.door or self.inside):continue
                    a,b=s.local(u,v)
                    if abs(a)>2.1 or not -1.4<b<1.35:continue
                    if kind==2 and previous!=s:continue
                    if hypot(s.x-driver.pos[0],s.z-driver.pos[2])<.55 or driver.set_goal(s.x,s.z,False):
                        self.intent=s
                        return True
            return kind>2
        elif self.inside:return True
        elif kind==4:
            self.atlas.select(u,v)
        elif kind in (5,6): self.atlas.zoom(u,v,1.75 if kind==5 else 1/1.75)
        elif kind==8: self.atlas.home()
        else: return True
        self.display(driver)
        return True

    def stream(self,driver):
        if self.pending and self.pending.done():
            self.adopt(driver,self.pending.result())
            self.pending=None
        if self.intent and not self.pending and not self.visible:
            s=self.intent
            if hypot(driver.pos[0]-s.x,driver.pos[2]-s.z)<.55 and abs(driver.pos[1]-s.y)<.7:
                self.transfer(driver,s)
                return
            if not driver.route:self.intent=None
        if not self.visible:self.display(driver)
        if self.pending or self.visible or self.inside: return
        x,y,z=driver.pos
        a,b=self.patch.cx,self.patch.cz
        if max(abs(x-a),abs(z-b))<STEP*.8: return
        # The overlap is wider than a full camera drag. Keep the current route
        # and animation while the helper builds the next plate.
        self.pending=self.pool.submit(self.build,a+STEP*round((x-a)/STEP),
                                     b+STEP*round((z-b)/STEP),streamed=True)

    def close(self):
        self.pool.shutdown()
        self.terrain.shutdown()
        # A failed build has no live helper. Preserve the original exception
        # and let the caller release the active navigation process as well.
        for task in (self.pending,self.returning):
            if task and not task.cancelled() and task.exception() is None:
                task.result()[1].close()
