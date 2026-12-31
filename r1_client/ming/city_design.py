"""Street programmes for the 1627 game map. See 城镇风貌.md for sources.
A district is compressed to one walking neighbourhood. Local lanes, the atlas
and the stacked bridge navmesh all use the same immutable plan.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import hypot
from .world import PLACES, ROADS, RIVERS, RIDGES, geo, liao

# Only elevated, playable crossings go here. The canals below the street
# have their own short, level footways. Keep the established garrison routes.
CROSSINGS = {
    '御桥':'京师',
    '军用跨街楼':'宁远 山海关 小凌河 广宁 抚顺 铁岭 连山关 凤凰城 金州卫',
    '石拱':'苏州府 无锡 嘉兴府 绍兴府 杭州府 湖州府 扬州府 常州府',
    '木梁':'通州 临清州 淮安府 高邮州 赣州府 镇远府',
    '廊桥':'安吉州 处州府 延平府 黎平府 雅州',
}
BRIDGES={n:k for k,names in CROSSINGS.items() for n in names.split()}

# Explicit commissions override terrain. The labels describe playable scenes,
# not a list of attested industries or exact historical street plans.
COMMISSIONS={
    '御道':'京师','留都':'南京','南门街市':'崖州','平江水巷':'苏州府',
    '书院':'无锡 曲阜','书市':'杭州府','窑场':'景德镇','茶肆':'成都府',
    '漕仓':'通州 淮安府 临清州','湖园':'济南府 湖州府 绍兴府 扬州府',
    '丝坊':'嘉兴府 松江府 常州府 太仓州','盐市':'解州 泰州 沧州 海州 通州南 滨州 灵州 安宁州 云龙州',
    '漕埠':'德州 东昌府 济宁州 徐州 邳州 高邮州 镇江府',
    '海舶':'月港 广州府 泉州府 宁波府 澳门 漳州府 福州府 上海',
    '渔埠':'厦门 福宁州 兴化府 温州府 台州府 胶州 莱州府 宁海州 廉州府 钦州 雷州府 潮州府',
    '海防':'登州府 觉华岛 皮岛 天津卫',
    '椰市':'琼州府 儋州 万州',
    '瓮城':'嘉峪关 潼关 居庸关 山海关',
    '烽台':'偏头关 雁门关 喜峰口 古北口 蓟州 剑门关',
    '军马':'宁夏镇 宣府 大同府 西宁卫 榆林卫 凉州卫 肃州卫 建昌卫',
    '军屯':'前屯卫 中前所 中后所 塔山 杏山 松山 宁远',
    '驼道':'甘州 兰州 河州 临洮府 固原州 靖边营 定边营 平凉府 静宁州',
    '马帮':'镇沅府 景东府 丽江府 大理府 永昌府 腾越州 楚雄府 蒙化府 顺宁府 普安州 安顺府 曲靖府 雅州 邛州',
    '商院':'平遥 太原府 平阳府 汾州府 泽州 潞安府 徽州府',
    '峡埠':'夷陵州 归州 夔州府 忠州 涪州 重庆府 合州 泸州 叙州府 镇远府',
    '江埠':'武昌府 汉阳府 黄州府 蕲州 荆州府 襄阳府 岳州府 常德府 南昌府 九江府 安庆府 池州府 太平府 赣州府 临江府 吉安府 长沙府 衡州府 永州府 梧州府 浔州府 柳州府 桂林府 南宁府 肇庆府 德庆州 惠州府 韶州府',
    '鼓楼':'开封府 西安府 河南府 真定府 保定府 大名府 青州府 凤阳府 云南府 贵阳府 汉中府',
    '竹楼':'车里宣慰司 孟定府 威远州 元江府 思明府 凭祥州 龙州 黎平府',
    '山院':'建宁府 延平府 邵武府 汀州府 处州府 安吉州 严州府 茂州 威州 阶州 宁羌州',
    '坡寨':'乌撒府 乌蒙府 镇雄府 镇安府 那地州 南丹州 都结州 思城州 结安州 都康州',
    '高街':'武定府 姚安府 晋宁州',
    '河市':'思南府 思州府 铜仁府 思恩府 横州 象州 平乐府 全州 田州 马湖府 嘉定州',
}
ROLES={n:k for k,names in COMMISSIONS.items() for n in names.split()}

@dataclass(frozen=True)
class Plan:
    role: str
    land: str
    bridge: str
    side: int       # bank / working side, local +X or -X
    width: int      # half-width of principal street
    cross: int      # junction of the southern cross lane
    busy: bool

@lru_cache(1)
def approaches():
    result={k:[] for k in PLACES}
    for (a,b),mode in ROADS.items():
        for n,t in ((a,b),(b,a)):
            dx=PLACES[t].x-PLACES[n].x
            dz=PLACES[t].z-PLACES[n].z
            result[n].append((dx/hypot(dx,dz),mode))
    return result

def nearest_section(lines,p):
    best=float('inf'),0.
    for line in lines:
        for (a,b),(c,d) in zip(line,line[1:]):
            u,v=c-a,d-b
            t=min(1,max(0,((p.x-a)*u+(p.z-b)*v)/(u*u+v*v)))
            dx=a+t*u-p.x
            best=min(best,(hypot(dx,b+t*v-p.z),dx))
    return best

def landscape(p,lon,lat,ridge):
    if p.region=='辽东':return '辽东'
    if lat<20.26:return '琼南'
    if lat>35.6 and lon<107 or p.name in ('榆林卫','靖边营','定边营'):return '西陲'
    if p.region in ('广东','广西') or (p.region=='云南' and lat<23.6):return '岭南'
    if p.region=='福建':return '闽地'
    if p.region=='云南':return '滇岭'
    if p.region=='贵州' or p.region=='四川' and (lon<103.3 or lat<28.6 or ridge<440):return '山地'
    if p.region=='四川':return '蜀中'
    if p.region=='山西' or (lat>=35 and ridge<510):return '北山'
    if p.region=='浙江' or p.region=='南直隶' and lat<32.5:return '江南'
    if lat<33.6 and p.region not in ('河南','陕西'):return '南丘' if ridge<480 else '江湖'
    return '北地'

def district(p,land,river,ridge,busy):
    if p.name in liao.ALL_TOWNS:return '辽营'
    if p.name in ROLES:return ROLES[p.name]
    if p.kind in ('jin','fort'):return '军屯'
    if river<195:return '河市' if land in ('北山','北地','西陲') else '江埠'
    if land in ('滇岭','山地','岭南'):
        if any(k=='驿路' for _,k in approaches()[p.name]):return '驿寨'
        if ridge<490:return '山院'
        if land=='岭南':
            if p.region!='广西':return '榕市'
            return '坡寨' if ridge<880 else '竹楼'
        return '坡寨' if land=='山地' or ridge<1020 else '高街'
    if land in ('蜀中','南丘','江湖','江南','闽地'):
        if ridge<460:return '山院'
        return '树市' if busy else '田庄'
    if land in ('北山','西陲'):return '驿院' if busy else '堡院'
    return '驿院' if busy else '集场'

@lru_cache(None)
def plan(p):
    routes=approaches()[p.name]
    busy=len(routes)>=3 or p.name.endswith('府')
    river,dx=nearest_section(RIVERS.values(),p)
    ridge,_=nearest_section(RIDGES,p)
    land=landscape(p,*geo(p.x,p.z),ridge)
    role=district(p,land,river,ridge,busy)
    side=1 if (dx if river<240 and abs(dx)>5 else sum(x for x,_ in routes))>0 else -1
    if p.name in ('苏州府','月港'):side=-1
    if p.name in ('通州','武昌府'):side=1
    width=6 if role in ('鼓楼','军马','瓮城','御道','集场','南门街市') else 4 if busy else 3
    cross=20 if len(routes)>2 else 18
    return Plan(role,land,BRIDGES.get(p.name,''),side,width,cross,busy)

def paved(q,x,z):
    # A quay and its parallel road run on the same bank. Keep the unpaved
    # yards and the gaps between lanes on the underlying regional material.
    u=x*q.side
    if abs(x)<=q.width or abs(z-q.cross)<=2:return True
    if q.bridge and abs(z+6)<=5:return True
    if q.role in ('平江水巷','湖园','书院','丝坊','书市'):
        return -16<=z<=32 and (-20<=u<=22 or abs(z+14)<=2)
    if q.role in ('江埠','漕埠','漕仓','海舶','渔埠','峡埠','河市'):
        return (-22<=u<=42 and -16<=z<=18) or abs(z+16)<=2
    if q.role in ('南门街市','鼓楼','商院','堡院','窑场'):
        return -16<=z<=14 and abs(x)<19 or abs(z+18)<=2
    if q.role in ('竹楼','山院','坡寨','高街','驿寨','马帮'):
        return abs(z+14)<=2 or abs(u-(14 if z>0 else 20))<=2 and abs(z)<28
    return abs(z)<=3 or abs(z+16)<=2 or (abs(x)<16 and abs(z)<14 and q.busy)
