"""天启七年. Single coordinate system for the atlas, local terrain and travel."""
from dataclasses import dataclass
from math import hypot, dist
from pathlib import Path
from . import liao
from collections import defaultdict

WIDTH = 8384 * 8
WEST, EAST, NORTH, SOUTH = 97.4, 125.6, 43.15, 18.05
DX = WIDTH / (EAST-WEST)
DZ = DX / 0.85
HEIGHT = (NORTH-SOUTH)*DZ

def project(lon, lat):
    return round((lon-WEST)*DX - WIDTH/2), round((NORTH-lat)*DZ - HEIGHT/2)

def geo(x,z):
    return (x+WIDTH/2)/DX+WEST, NORTH-(z+HEIGHT/2)/DZ

def line(s):
    return [project(*map(float, p.split(','))) for p in s.split()]

# Gameplay boundary. Island and coastal garrisons have their own land polygons.
LAND = [line(s) for s in (
    '97.4,25.6 97.9,24.5 98.65,24 98.7,23.4 99.4,23.1 99.1,22.3 100,22.1 100.4,21.5 101.7,21.45 101.6,22.4 102.5,22.7 103,22.45 103.8,22.7 104.6,23.2 105.6,23.1 106.6,22.7 106.65,22 107.5,21.95 108,21.5 108.5,21.55 108.7,21.68 109.2,21.43 109.65,21.45 110,20.3 110.35,20.28 110.5,21.16 111.8,21.65 112.6,21.7 113.62,22.14 113.6,22.8 114.1,22.28 114.7,22.5 115.6,22.8 116.55,23.22 117.4,23.65 118.1,24.32 118.75,24.7 119.65,25.42 119.78,26.02 120.42,26.9 120.7,27.25 120.9,27.9 121.65,28.3 121.58,29.14 121.98,29.8 121.67,30.06 120.45,30.24 121.15,30.43 121.9,30.86 121.7,31.35 120.6,31.9 121.85,31.8 121.4,32.6 120.55,33.3 120.12,34.08 119.45,34.62 119.2,35.05 119.85,35.55 120.4,36.05 120.9,36.3 122.6,36.85 122.62,37.38 121.95,37.48 120.83,37.88 120.3,37.7 119.6,37.12 119.06,37.2 118.85,37.67 118.08,38.08 117.6,38.73 117.8,39.2 118.95,39.17 119.51,39.83 119.81,39.94 120.4,40.16 120.91,40.59 121.29,40.89 121.61,40.81 121.9,40.95 122.2,40.49 121.55,39.93 121.48,39.35 121.14,38.79 121.55,38.67 122.27,39.06 123.6,39.74 124.27,39.89 124.68,40.22 125.6,40.92 125.25,42.1 124.64,43.15 123.45,42.96 122.2,42.32 120.48,41.87 119.3,40.7 117.25,40.91 116.1,40.62 115.2,41.1 113.9,40.68 112.2,40.23 111.3,39.6 110.44,39.4 109.6,38.6 108.63,37.94 107.45,37.84 106.94,38.59 106.63,39.14 106.05,39.2 105.6,38.52 104.88,37.56 103.3,37.75 102.52,38.58 100.6,39.48 98.1,40.36 97.72,39.86 98.82,39.1 100.2,38.21 101,37.68 101.1,36.4 102.61,35.51 103.8,34.35 103.7,33.33 103.1,32.63 102.87,31.86 102.3,31 101.9,29.1 101.28,28.49 100.5,28.21 99.9,27.84 99.18,28.05 98.68,27.32 98.36,26.34',
    '108.6,19.35 109.14,19.92 110.3,20.09 110.99,19.92 110.93,19.4 110.51,18.72 109.65,18.05 109,18.29 108.61,18.75',
    '120.76,40.48 120.78,40.55 120.88,40.55 120.89,40.47',
    '124.29,39.53 124.33,39.59 124.43,39.57 124.41,39.51')]
RIVERS = {
    '长江': line('102,26.4 103,26.9 104.1,28.2 104.62,28.76 105.44,28.89 106.58,29.56 107.39,29.71 108,30.28 108.4,30.76 109.52,31.02 110.68,30.97 111.29,30.7 111.56,30.16 112.19,30.35 112.55,29.78 113.1,29.37 113.6,30 114.28,30.55 114.62,30.62 115.34,30.14 116,29.72 116.6,29.89 117.04,30.51 117.82,30.9 118.37,31.35 118.79,32.05 119.45,32.21 120.3,31.96 121.5,31.6'),
    '黄河': line('101.3,36 103.82,36.06 104.6,36.6 105.1,37.5 106.28,38.47 106.8,39.4 107.6,40.75 110.8,40.5 111.2,39.38 110.49,38 110.35,36.9 110.65,35.5 110.3,34.61 111.16,34.78 112.62,34.94 113.7,34.95 114.35,34.8 115.62,34.38 116.48,34.39 117.18,34.26 117.94,34.55 118.25,34 119.14,33.51 120.1,34.09'),
    '运河': line('116.66,39.91 117.18,39.15 116.86,38.31 116.3,37.45 115.71,36.84 115.98,36.45 116.58,35.41 117.18,34.26 118.5,33.11 119.14,33.51 119.44,32.79 119.43,32.4 119.45,32.21 119.95,31.78 120.3,31.58 120.62,31.31 120.75,30.77 120.17,30.25'),
    '珠江': line('104,24.9 106.91,23.73 108.4,23 110.08,23.4 111.32,23.48 112.46,23.05 113.26,23.13 113.6,22.4'),
    '汉水': line('107.03,33.07 109.02,32.69 111.29,32.55 112.14,32.02 112.59,31.17 113.38,30.26 114.26,30.55'),
    '湘江': line('111.62,26.23 112.61,26.89 112.98,28.2 113.1,29.37'),
    '赣江': line('114.94,25.87 114.99,27.11 115.89,28.68 116.22,29.67'),
    '闽江': line('117.49,27.34 118.18,26.64 119.3,26.08 119.7,26.02'),
    '钱塘江': line('118.87,28.97 119.51,29.54 120.17,30.25 121,30.3'),
    '辽河': line('123,42.7 122.75,42 122.3,41.4 122.16,40.75')}
RIDGES = [line(s) for s in (
    '100.2,27.9 101.5,30.3 102,32 103.5,34.1 106,33.97 108.4,33.85 110.3,33.94 112,33.78',
    '98.8,39.2 100.6,38.2 102.4,37.4 103.2,36.5',
    '112.6,35.5 113.5,36 113.9,37.6 114.4,39.4 115.7,40.1 117,40.6 119.7,40.4',
    '117,27 118.3,27.9 119.2,28.55 120.55,28.7',
    '108.3,25.42 110.9,25.5 113,25.1 115.2,25.3 116.4,25.9',
    '100,26.8 102.3,25.9 104.25,26.5 106,27.4 109,29.4 110.2,30.5',
    '122.2,39.9 123.9,40.7 124.8,41.6 124.6,42.7')]
LOCI = {
    '京师': ('司礼监 · 阉党','承天门与金水桥'), '南京': ('南京六部 · 留都','江南贡院'),
    '无锡': ('东林党','东林书院旧址'), '苏州府': ('东林党','吴门士林'),
    '济南府': ('齐党','历下会馆'), '武昌府': ('楚党','江夏会馆'),
    '杭州府': ('浙党','钱塘书肆'), '宁远': ('明军 · 关宁','宁远卫城'),
    '锦州': ('明军 · 关宁','锦州前营'), '山海关': ('明军 · 蓟辽','天下第一关'),
    '登州府': ('明军 · 海防','蓬莱水城'), '皮岛': ('明军 · 东江','东江镇'),
    '沈阳': ('后金 · 女真','汗宫与八旗营'), '赫图阿拉': ('后金 · 女真','故城木栅'),
    '辽阳': ('后金 · 女真','东京城'), '大凌河': ('宁锦前线','筑城营地'),
    '广州府': ('市舶','珠江商埠'), '成都府': ('蜀地','锦江茶肆'),
    '嘉峪关': ('明军 · 甘肃','河西关城'), '觉华岛': ('明军 · 海防','粮台旧址')}
JIN = set("广宁 牛庄 海州卫 析木城 岫岩 辽阳 沈阳 抚顺 萨尔浒 赫图阿拉 铁岭 开原 连山关 通远堡 凤凰城 盖州 复州".split())
FORTS = set("山海关 居庸关 喜峰口 古北口 嘉峪关 潼关 雁门关 偏头关 宁夏镇 蓟州 宣府 大同府 剑门关".split())
REGIONS = {'北直隶':'燕赵','南直隶':'江淮','浙江':'江南','贵州':'黔山','云南':'滇池',
           '山西':'晋地','陕西':'关中','山东':'齐鲁','湖广':'荆楚','江西':'赣鄱',
           '四川':'巴蜀','河南':'中原','广西':'岭南','广东':'岭南','福建':'闽海','辽东':'辽东'}

@dataclass(frozen=True)
class Place:
    name: str
    region: str
    x: int
    z: int

    @property
    def xy(self):
        return self.x,self.z

    @property
    def bridge(self):
        from .city_design import BRIDGES
        return self.name in BRIDGES

    @property
    def kind(self):
        if self.name in ('京师','南京'): return 'capital'
        if self.name in JIN: return 'jin'
        if self.region=='辽东' or self.name in FORTS or self.name.endswith('卫'): return 'fort'
        if self.region=='南直隶' and self.z < project(0,32.45)[1]: return 'town'
        if self.region in ('南直隶','浙江','江西','湖广'): return 'garden'
        if self.region in ('云南','贵州','四川','广西'): return 'hill'
        if self.region in ('福建','广东'): return 'port'
        return 'town'

    @property
    def title(self):
        return {'京师':'京师 · 顺天府','南京':'南京 · 应天府','通州南':'通州 · 南直隶'}.get(self.name,self.name)

    @property
    def details(self):
        if self.name in liao.ALL_TOWNS:return liao.ALL_TOWNS[self.name]
        if self.name in LOCI: return LOCI[self.name]
        if self.kind=='jin': return '后金 · 女真','辽东营寨'
        from .city_design import plan
        return ('明军' if self.kind=='fort' else REGIONS[self.region]),plan(self).role

PLACES = {}
for raw in Path(__file__).with_name('places.txt').read_text('utf8').splitlines():
    if not raw or raw.startswith('#'): continue
    if raw.startswith('['):
        region = raw[1:-1]
        continue
    name,lon,lat = raw.split()
    assert name not in PLACES
    x,z = (round(k/2)*2 for k in project(int(lon)/100,int(lat)/100))
    PLACES[name] = Place(name,region,x,z)

# The outer coast was a straight chord across several fishing bays.
lo=LAND[0].index(project(122.2,40.49))
hi=LAND[0].index(project(122.27,39.06))
LAND[0][lo+1:hi+1]=liao.south.shore(PLACES,project)

def inside(x,z,poly):
    c = False
    a,b = poly[-1]
    for u,v in poly:
        if (b>z)!=(v>z) and x < a+(u-a)*(z-b)/(v-b):
            c = not c
        a,b = u,v
    return c

def island(p):
    return next((i for i,poly in enumerate(LAND) if inside(*p,poly)), -1)

def nearest(x,z):
    return min(PLACES.values(),key=lambda p: (p.x-x)**2+(p.z-z)**2)

# Named trunks plus local relay roads. The latter are a game design inference.
TRUNKS = """
嘉峪关 肃州卫 甘州 凉州卫 兰州 巩昌府 秦州 凤翔府 西安府 潼关 陕州 河南府 郑州 开封府 归德府 徐州
西宁卫 兰州 宁夏镇 定边营 靖边营 榆林卫 偏头关 大同府 宣府 居庸关 昌平州 京师
开封府 卫辉府 彰德府 顺德府 真定府 定州 保定府 涿州 京师 通州 蓟州 永平府 山海关 中前所 前屯卫 中后所 宁远 塔山 杏山 松山 锦州 小凌河 大凌河 广宁 牛庄 辽阳 沈阳 抚顺 萨尔浒 赫图阿拉
广宁 义州 锦州 大凌河 右屯 牛庄 海州卫 盖州 复州 金州卫 旅顺口
沈阳 铁岭 开原
辽阳 海州卫
海州卫 析木城 岫岩 凤凰城
辽阳 连山关 通远堡 凤凰城 镇江堡
通州 天津卫 沧州 德州 临清州 东昌府 济宁州 徐州 邳州 淮安府 高邮州 扬州府 镇江府 常州府 无锡 苏州府 嘉兴府 杭州府 绍兴府 宁波府
济南府 青州府 莱州府 登州府
京师 密云 古北口
京师 保定府 真定府 太原府 平阳府 蒲州 潼关
镇江府 南京 太平府 池州府 安庆府 九江府 黄州府 武昌府 汉阳府 荆州府 夷陵州 归州 夔州府 忠州 涪州 重庆府 成都府
西安府 汉中府 宁羌州 剑门关 绵州 成都府 叙州府 乌蒙府 曲靖府 云南府 大理府 永昌府 腾越州
开封府 许州 南阳府 襄阳府 荆门州 荆州府 岳州府 长沙府 衡州府 郴州 韶州府 广州府
杭州府 严州府 衢州府 广信府 南昌府 吉安府 赣州府 南安府 南雄府 韶州府
福州府 兴化府 泉州府 漳州府 潮州府 惠州府 广州府 肇庆府 梧州府 浔州府 南宁府 广西太平府 凭祥州
衡州府 永州府 全州 桂林府 柳州府 南宁府
重庆府 遵义府 贵阳府 安顺府 普安州 曲靖府
"""
FERRIES = [('雷州府','琼州府'),('宁远','觉华岛'),('登州府','皮岛'),('登州府','旅顺口'),('皮岛','凤凰城')]
def roads():
    edges = {}
    parents = {n:n for n in PLACES}
    def root(n):
        while parents[n]!=n:
            parents[n] = parents[parents[n]]
            n = parents[n]
        return n
    def link(a,b,t):
        edges.setdefault(tuple(sorted((a,b))),t)
        parents[root(a)] = root(b)
    for s in TRUNKS.splitlines():
        ns = s.split()
        for a,b in zip(ns,ns[1:]): link(a,b,'驿路')
    # Maritime routes are cartographic references, never pedestrian links.
    # Connecting them here could leave a mainland fort served only by sea.
    points = list(PLACES.values())
    islands = {p:island(p.xy) for p in points}
    pairs = sorted((dist(a.xy,b.xy),a.name,b.name) for i,a in enumerate(points)
                   for b in points[:i] if islands[a]==islands[b])
    degree = defaultdict(int)
    for a,b in edges:
        degree[a]+=1
        degree[b]+=1
    for d,a,b in pairs:
        if root(a)==root(b) and (min(degree[a],degree[b])>=2 or d>1800): continue
        if tuple(sorted((a,b))) in edges: continue
        A,B = PLACES[a],PLACES[b]
        steps = int(d/60)+1
        if any(not inside(A.x+(B.x-A.x)*i/steps,A.z+(B.z-A.z)*i/steps,LAND[islands[A]])
               for i in range(1,steps)): continue
        link(a,b,'支道')
        degree[a]+=1
        degree[b]+=1
    for land in set(islands.values()):
        assert len({root(p.name) for p,i in islands.items() if i==land})==1
    return edges
ROADS = roads()
