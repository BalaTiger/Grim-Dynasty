"""Gameplay name layers. Their boundaries never depend on the streamed windows."""
from dataclasses import dataclass
from math import ceil, hypot
from .world import PLACES, ROADS, TRUNKS, RIDGES, RIVERS, geo, nearest
from . import jingtong as jt, liao
from .frontier import ZONES

TOWN_EDGE = 46
CORRIDOR = 66

# Authored names in journey order. These are level names, not historical geocodes.
NAMES = {
    ('京师','通州'): '朝阳门外 八里庄 通惠河西岸',
    **ZONES,
    ('居庸关','昌平州'): '叠翠峡 南口坡',
    ('无锡','苏州府'): '运河柳岸 望亭水巷 浒墅桑田 枫桥西渡',
    ('南京','镇江府'): '钟山东麓 栖霞古刹 龙潭苇荡 丹徒茶坡',
    ('剑门关','宁羌州'): '剑阁北崖 石门栈道 嘉陵上游 金牛峡 七盘岭',
    ('剑门关','绵州'): '剑阁南道 翠云廊 梓潼石道 七曲山 涪江北岸',
}
# A route keeps its orientation in both directions, including when the hero
# changes course. Use the order of the named trunks in preference to sorting.
ORDER = {}
for line in TRUNKS.splitlines():
    path=line.split()
    for a,b in zip(path,path[1:]):
        ORDER.setdefault(tuple(sorted((a,b))),(a,b))
for key in NAMES:
    ORDER[tuple(sorted(key))]=key

def distance_to(line,x,z):
    best=float('inf')
    for (a,b),(c,d) in zip(line,line[1:]):
        u,v=c-a,d-b
        t=min(1,max(0,((x-a)*u+(z-b)*v)/(u*u+v*v)))
        best=min(best,hypot(x-a-t*u,z-b-t*v))
    return best

def character(x,z):
    lon,lat=geo(x,z)
    if lon<106 and lat>36: return '沙碛'
    if min(distance_to(l,x,z) for l in RIDGES)<1100 or (lon<107 and lat<33.6):
        return '山岭'
    if lon>119 and lat>39: return '辽野'
    if lat<33.3 and lon>106: return '水乡'
    return '原野'

WORDS={
    '沙碛': ('赤砂 断垣 流沙 白草 胡杨 月泉 旱柳 乌石 孤烟 明沙 金戈 乌鞘',
             '古垒 沙梁 盐滩 驼道 荒驿 旱谷 沙口 沙海 戈壁 戍道'),
    '山岭': ('青崖 卧龙 石门 云松 盘龙 雾隐 寒杉 雁回 黑石 云台 灵猿 玉屏 青城 五峰 苍龙 古柏 落霞 横云 龙潭 紫竹 白鹿 伏虎 双峰 三叠 猿啼 鹤鸣 仙人 独松 长风 千仞 飞云 凌霄',
             '山口 绝涧 山脊 石峡 隘口 古径 石岭 峡谷 山麓 盘道 石坡 幽谷 长坂 危岩 东岭 西岭 北麓 南坡 窄谷 山道 松林 石隘 崖道 斜谷 山坳 岭口'),
    '辽野': ('寒鸦 白桦 朔风 连烽 黄榆 野马 赤松 断戟 黑熊 飞鹰 灰狼 白山',
             '猎场 林海 旧垒 北坡 草甸 荒营 雪岭 哨道 围场 林道'),
    '水乡': ('白鹭 绿杨 水竹 渔歌 乌篷 青荷 芦花 碧溪 白沙 蒲柳 红菱 碧螺 燕子 桃花 西溪 烟雨 蛇山 芙蓉 海棠 鸳鸯 水云 鹭鸶 碧罗 石湖 梅雨 双溪 画眉 荻花 雁栖 南塘 石莲 浣纱',
             '稻乡 瓦窑 桑园 古渡 长堤 苇荡 平畴 柳岸 河汊 小洲 烟渚 沙洲 水巷 水田 茶坡 南岸 浅滩 西湾 北塘 古堤 野渡 泽畔 圩田 圩埂 茶园 长汀 浅湾 石堤 东岸 村道'),
    '原野': ('长风 古槐 云雀 黄土 归雁 落枫 鹿鸣 望秋 红叶 秋水 独树 斜阳 乌鸦 枫林 柳林 石羊 青龙 石马 寒鸦 赤狐 龙须 断碑 青石 高柳 盘马 云中 石狮 紫荆 白马 枣林',
             '坡地 旧道 麦野 西原 长亭 牧场 郊野 林场 荒坡 谷地 旧营 荒原 林地 高地 马道 土岗 低丘 土坡 东原 高坡 西野 南岗 长坡 古道 土塬 北野 荒郊 林坡'),
}

def wild_name(kind,seed):
    first,last=(s.split() for s in WORDS[kind])
    return first[seed%len(first)]+last[(seed//len(first))%len(last)]

@dataclass(frozen=True)
class Road:
    a: str
    b: str
    mode: str
    x: int
    z: int
    dx: float
    dz: float
    length: float
    zones: tuple

    def point(self,t,side=0):
        return (self.x+self.dx*self.length*t-self.dz*side,
                self.z+self.dz*self.length*t+self.dx*side)

    def projection(self,x,z):
        u,v=x-self.x,z-self.z
        along=max(0,min(self.length,u*self.dx+v*self.dz))
        return along/self.length,hypot(u-along*self.dx,v-along*self.dz)

    def section(self,t):
        if (self.a,self.b) in liao.SIDES:return liao.section((self.a,self.b),t)
        return min(len(self.zones)-1,int(t*len(self.zones)))

def make_roads():
    used=set(PLACES)|{n for group in NAMES.values() for n in group.split()}
    for key,mode in ROADS.items():
        a,b=ORDER.get(key,key)
        x,z=PLACES[a].xy
        u,v=PLACES[b].xy
        length=hypot(u-x,v-z)
        names=NAMES.get((a,b),'').split()
        count=len(names) or max(1,round((length-80)/415))
        zones=[]
        for i in range(count):
            t=(i+.5)/count
            kind=character(x+(u-x)*t,z+(v-z)*t)
            if names:
                name=names[i]
            else:
                # A fixed, coprime stride resolves collisions without relying on
                # Python's randomised hash seed or on the order of loaded tiles.
                seed=x*17+z*23+u*13+v+i*19
                for j in range(1024):
                    name=wild_name(kind,seed+j*137)
                    if name not in used:break
                else:raise ValueError('Exhausted names for '+kind)
                used.add(name)
            zones.append((name,kind))
        yield Road(a,b,mode,x,z,(u-x)/length,(v-z)/length,length,tuple(zones))

PATHS={(r.a,r.b):r for r in make_roads()}

# The last walk starts at the south gate. Keep it out of the town graph
# so the far bank is never treated as another reachable settlement.
def ferry_road():
    x,z=PLACES['镇江堡'].xy
    u,v=liao.yalu.RIVER_WALK[0]
    a,b=liao.yalu.RIVER_WALK[-1]
    length=hypot(a-u,b-v)
    return Road('镇江堡','鸭绿江渡','江岸',x+u,z+v,(a-u)/length,(b-v)/length,length,())

FERRY=ferry_road()
CELLS={}
for r in PATHS.values():
    steps=ceil(r.length/120)
    for i in range(steps+1):
        x,z=r.point(i/steps)
        for u in range(int(x//256)-1,int(x//256)+2):
            for v in range(int(z//256)-1,int(z//256)+2):
                CELLS.setdefault((u,v),{})[r]=None

def nearby(x,z):
    return CELLS.get((x//256,z//256),())

@dataclass(frozen=True)
class Wild:
    name: str
    kind: str
    key: tuple
    road: Road | None = None

    @property
    def control(self):
        if self.road is FERRY or self.road and (self.road.a,self.road.b) in liao.SIDES:return self.kind
        return None

    @property
    def title(self):
        return self.name

    @property
    def details(self):
        if self.road:
            return self.road.mode,self.road.a+'  ·  '+self.road.b
        return self.kind,'野外'

def locate(x,z,old=None):
    p=nearest(x,z)
    d=max(abs(x-p.x),abs(z-p.z))
    # Include the continuous apron outside the wall, leaving a separate
    # rural boundary even between the closest pair of market towns.
    # Keep the whole 51-unit capital ring in town. The north road skirts
    # the east gate before it leaves for Miyun.
    edge=TOWN_EDGE if p.name in ('下石西州','凭祥州','通州') else 55
    if p.name=='通州' and x>=p.x-45:edge=55
    if d<=edge or (p==old and d<=edge+2):
        return p
    if p.name=='镇江堡' and -15<=x-p.x<=75 and 55<z-p.z<=127:
        return Wild('鸭绿江渡',liao.MARCH,('江渡','镇江堡'),FERRY)
    if p.name=='旅顺口' and -43<=x-p.x<=14 and 55<z-p.z<112:
        return Wild('旅顺南埠',liao.MING,('南埠','旅顺口'),PATHS[liao.south.JIN])
    previous=getattr(old,'road',None)
    if jt.local(x,z) and jt.weight(x-jt.X,z-jt.Z)>.05:
        path=PATHS[jt.KEY]
        position=(x-jt.X)/jt.END
        area=jt.region(x-jt.X,z-jt.Z,getattr(old,'name',''))
        if area:return Wild(area,'野外',('京通',area),path)
        i=path.section(position)
        if previous is path and len(old.key)==3:
            if abs(position*len(path.zones)-old.key[-1]-.5)<=.5+2*len(path.zones)/path.length:return old
        name,kind=path.zones[i]
        return Wild(name,kind,(path.a,path.b,i),path)
    from . import wilderness as wild
    wild.prepare()
    gap,edge=wild.track(x,z)
    key=edge[6] if edge else None
    site,branch=wild.discovery(x,z,key)
    if branch and branch.name:
        path=PATHS[site]
        zone=liao.side(site,branch.target[0]/path.length,branch.name)
        return Wild(branch.name,zone or '野外',('支路',branch.name),path)
    path=PATHS.get(key)
    if path:
        position,_=path.projection(x,z)
    else:
        best=CORRIDOR
        for r in nearby(x,z):
            t,gap=r.projection(x,z)
            if r==previous:gap-=3
            if gap<best:
                path,position,best=r,t,gap
    if path:
        i=path.section(position)
        if path==previous and len(old.key)==3:
            # Two units of overlap keep the same area while grazing its edge.
            prev=old.key[-1]
            if path.section(max(0,position-2/path.length))<=prev<=path.section(min(1,position+2/path.length)):
                return old
        name,kind=path.zones[i]
        camp=liao.side((path.a,path.b),position)
        return Wild(name,camp or kind,(path.a,path.b,i),path)
    # Outside the road belt, water, mountain and open-country layers still
    # have their own names. No settlement's title leaks out into the wilds.
    river=min((distance_to(l,x,z),n) for n,l in RIVERS.items())
    if river[0]<42:
        return Wild(river[1]+'沿岸','河谷',('water',river[1]))
    i,j=int(x//960),int(z//960)
    kind=character((i+.5)*960,(j+.5)*960)
    return Wild(wild_name(kind,i*71+j*29),kind,('field',i,j))

def progress(area,x,z):
    if not isinstance(area,Wild) or not area.road: return None
    road=area.road
    t,_=road.projection(x,z)
    if road is not FERRY and (road.a,road.b)!=jt.KEY:
        from .wilderness import plan
        main=plan((road.a,road.b)).main
        # Progress measures the corresponding station on the through road.
        total=done=0
        s=t*road.length
        for a,b in zip(main,main[1:]):
            length=hypot(a[0]-b[0],a[1]-b[1])
            if s>=max(a[0],b[0]):done+=length
            elif min(a[0],b[0])<s:
                done+=length*(s-min(a[0],b[0]))/abs(b[0]-a[0])
            total+=length
        t=done/total
    return round(t*100)
