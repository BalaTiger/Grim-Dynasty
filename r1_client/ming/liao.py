"""辽西至浑河. All stations are along the original world edges, with lateral
offsets to the traveller's right. Names and front lines describe the scenario
before the fighting at Ningjin in 1627, not surveyed political boundaries.
"""
from . import jianzhou as east, liaobei as north, liaonan as south, yalu, yizhou, youtun, haizhou, qianshan

LINE='锦州 大凌河 广宁 牛庄 辽阳 沈阳'.split()
MAIN=list(zip(LINE,LINE[1:]))
SOUTH=[('锦州','小凌河'),('小凌河','大凌河')]
KEYS=MAIN+SOUTH
MING='明军'
JIN='后金'
MARCH='争夺地'
TOWNS={'锦州':('明军 · 关宁','锦州前营'),'小凌河':('明军 · 关宁','军田与辎重营'),
       '大凌河':('明军 · 前沿','大凌河筑城工地'),'广宁':('后金 · 驻防','旧城鼓楼与旗寨'),
       '牛庄':('后金 · 河运','转运栈与马市'),'辽阳':('后金 · 旧都','东京城旧殿'),
       '沈阳':('后金 · 汗城','汗宫与八旗营')}
ZONES={}
PLANS={}
SIDES={}
# Each entry is (terrain classes, carriageway, branches, water, raised relief).
# A trail starting at a coordinate pair continues an existing trail.
def add(i,names,terrain,sides,road,trails,water,hills):
    key=KEYS[i]
    places=names.split()
    assert len(places)==len(terrain)==len(sides)
    ZONES[key]=names
    SIDES[key]=tuple({'明':MING,'争':MARCH,'金':JIN}[c] for c in sides)
    PLANS[key]=list(terrain),road,trails,water,hills

# Northern relief road. Staying north of the low road keeps the two approaches
# distinct; the southern fork rejoins west of the works.
add(0,'锦东炮岗 柳壕沟 凌西筑垒','塞林堤','明明明',
 [(89,-8),(115,-33),(162,-45),(190,-28),(216,11),(248,18),(279,-8),
  (313,-48),(365,-57),(398,-33),(425,-1),(470,-8),(504,-18)],
 [('红衣炮营','炮城',84,[(107,-61),(149,-98),(178,-86)],202),
  ('柳壕车垒','车垒',142,[(162,3),(197,36),(242,51)],270),
  ('西岗墩台','砖墩',270,[(279,-73),(315,-110),(386,-113),(422,-61)],458),
  ('河工料场','筑城架',427,[(453,29),(479,48)],None)],
 [(438,-57,15,54),(459,-4,14,27)],
 [(135,-71,39,29,21),(177,0,45,31,18),(320,0,69,37,24),(380,-87,48,26,17)])

# Crossing the Daling: a pair of fords, a deserted saddle, then the eastern
# slopes of Yiwulü. The double switchback is on the high northwestern side.
add(1,'凌河东汊 断垣荒甸 闾山石隘 山前果岭 广宁旧驿','堤原岭林塞','明争争金金',
 [(96,-26),(146,-42),(219,-40),(260,-12),(294,31),(341,53),
  (388,32),(433,-12),(471,-18),(519,3),(559,37),(617,36),
  (656,-19),(687,-64),(739,-43),(768,-5),(839,6),(887,44),(917,37),
  (954,2),(963,-39),(935,-61),(973,-91),(1023,-83),(1046,-48),
  (1019,-23),(1067,12),(1126,29),(1174,12),(1205,-25),(1267,-41),
  (1314,-16),(1369,25),(1432,34),(1469,21),(1502,-8)],
 [('东汊粮台','军粮栈',87,[(123,30),(176,54),(221,58),(251,36)],310),
  ('河心残船','搁浅船',(176,54),[(148,82),(178,101)],None),
  ('弃烽台','残墩',255,[(303,-43),(356,-63),(405,-41)],455),
  ('乱石马场','弃车',384,[(422,66),(471,80),(515,53)],568),
  ('烧营旧址','焦营',503,[(551,-44),(610,-65),(647,-57)],692),
  ('松崖废堡','残墩',619,[(681,67),(734,55),(803,69),(872,74)],922),
  ('风口断道','弃车',(734,55),[(751,100),(804,123)],None),
  ('闾山鹰哨','木望楼',843,[(845,-42),(883,-104),(928,-124)],993),
  ('松沟马道','拴马场',941,[(994,51),(1043,74),(1104,58)],1143),
  ('山麓猎围','猎棚',1084,[(1128,-51),(1175,-75),(1236,-88)],1291),
  ('野梨沟','木庄',(1175,-75),[(1172,-117),(1125,-130)],None),
  ('旧驿旗寨','旗营',1258,[(1286,30),(1322,69),(1397,77)],1440),
  ('广宁鼓台','旧鼓楼',1336,[(1384,-41),(1437,-56),(1479,-35)],1511)],
 [(149,4,18,131),(215,8,16,92),(428,21,27,23),(1148,-4,33,12)],
 [(333,-4,58,52,19),(485,31,42,49,14),(578,-11,44,41,20),
  (701,4,61,54,30),(875,-17,69,43,27),(935,-29,36,46,22),
  (1003,-46,33,46,31),(1047,34,38,30,19),(1179,-34,47,29,16),(1416,-4,48,43,19)])

# The reed marsh. Several braided crossings re-use an island or a towpath
# junction. Station 1570 meets the existing world-space Liao channel.
add(2,'广宁东冈 旧渠苇海 辽泽北淀 泥泞长堤 辽河西湾 辽水东滩 牛庄埠外','林堤堤堤堤堤原','金金金金金金金',
 [(104,-23),(175,-51),(215,-33),(260,8),(321,34),(364,23),
  (415,-14),(484,-38),(512,-30),(564,19),(636,48),(724,46),(769,21),
  (824,-42),(912,-44),(959,-23),(1003,27),(1077,38),(1121,15),(1148,-17),
  (1217,-14),(1238,0),(1282,0),(1326,30),(1412,40),(1475,-18),(1514,-42),
  (1636,-50),(1688,-32),(1721,6),(1764,34),(1825,37),(1882,11),
  (1928,-23),(1976,-34),(2057,-32),(2105,5),(2142,30),(2194,49),
  (2231,27),(2279,-23),(2334,-30),(2398,8)],
 [('东冈旗哨','木望楼',88,[(107,37),(167,69),(212,54)],264),
  ('路河仓院','转运栈',235,[(278,-54),(328,-78),(380,-61)],435),
  ('苇荡渔棚','鱼架',410,[(438,45),(493,72),(547,63)],611),
  ('旧渠木闸','木闸',553,[(604,-52),(653,-73),(735,-70),(777,-45)],824),
  ('淀心小洲','猎棚',(653,-73),[(657,-19),(683,2)],683),
  ('芦根浅泊','河舟',(735,-70),[(737,-116),(782,-124)],None),
  ('南淀鱼梁','鱼架',761,[(797,73),(877,90),(930,80),(974,57)],1048),
  ('北堤马站','拴马场',946,[(977,-73),(1073,-84),(1120,-56)],1162),
  ('西堤小寨','旗营',1118,[(1153,59),(1220,71),(1296,64)],1367),
  ('泥湾残桩','搁浅船',(1220,71),[(1239,112),(1191,128)],None),
  ('长堤北栅','木望楼',1287,[(1330,-53),(1394,-73),(1443,-56)],1515),
  ('西湾船市','河舟',1394,[(1457,78),(1509,69),(1537,63),(1627,66),(1694,53)],1744),
  ('渡口水闸','木闸',(1509,69),[(1506,35),(1499,22),(1480,3)],1482),
  ('东滩桩寨','木庄',1634,[(1704,-88),(1771,-67),(1795,-32)],1859),
  ('晒网滩','鱼架',1845,[(1898,64),(1976,78),(2019,39)],2060),
  ('折柳旧汊','河舟',(1976,78),[(1943,114),(1998,132)],None),
  ('河曲粮栈','转运栈',2000,[(2061,-84),(2133,-70),(2165,-26)],2221),
  ('牛庄马集','拴马场',2206,[(2268,76),(2323,61),(2371,35)],2413)],
 [(301,-14,44,23),(461,14,96,30),(590,-8,22,108),(716,-6,24,34),(751,30,16,92),
  (856,23,85,50),(879,-26,26,109),(1004,-15,29,135),(1083,-29,53,37),
  (1193,32,77,24),(1240,115,36,33),(1362,-17,47,33),(1443,17,24,91),
  (1566,7,31,137),(1640,1,37,42),(1784,-7,47,23),(1840,19,17,112),
  (1945,19,67,41),(2014,3,23,113),(2114,-32,35,19),(2281,15,52,29)],
 [(173,0,48,42,18),(333,-22,37,49,14),(2200,-2,44,39,12),(2354,1,36,27,12)])

# Upstream along the Taizi plain. A long curving levee, market tracks, then
# a ridge on the southeast side with a timber settlement on the back slope.
add(3,'牛庄河市 太子河故湾 长榆甸 千山余脉 东京西畴','堤堤原岭林','金金金金金',
 [(96,13),(139,54),(206,62),(248,27),(268,-16),(322,-32),(406,-11),
  (478,31),(536,41),(588,24),(627,-24),(676,-54),(754,-47),(814,-15),
  (856,0),(918,0),(991,-33),(1037,-22),(1094,18),(1122,51),(1182,63),
  (1238,20),(1252,-22),(1312,-33),(1349,7),(1416,39),(1458,30),
  (1523,-34),(1601,-49),(1652,-18)],
 [('牛庄南埠','河舟',89,[(114,-54),(196,-66),(236,-54)],289),
  ('粮秣栈院','转运栈',258,[(335,59),(397,78),(467,71)],528),
  ('榆湾水闸','木闸',390,[(438,-63),(523,-109),(569,-55)],647),
  ('老柳湾','柳亭',(523,-109),[(530,-144),(462,-145)],None),
  ('草甸围栏','拴马场',621,[(685,38),(756,76),(835,47)],859),
  ('旗屯靶场','射圃',915,[(970,44),(1047,72),(1098,61)],1141),
  ('青石坡寨','木庄',1059,[(1088,-58),(1167,-76),(1215,-49)],1259),
  ('南峰鹰架','木望楼',1179,[(1236,105),(1311,86),(1348,56)],1421),
  ('石门猎径','猎棚',(1311,86),[(1343,118),(1390,124)],None),
  ('榆林旗屯','旗营',1357,[(1380,-47),(1437,-78),(1485,-64)],1530),
  ('东京瓦窑','窑场',1495,[(1539,42),(1602,60),(1641,36)],1687)],
 [(172,0,27,119),(337,17,62,29),(521,-24,78,41),(562,-17,19,129),(703,4,33,35),(1582,4,20,119)],
 [(749,12,47,38,15),(1009,12,36,40,20),(1146,0,61,52,27),(1243,57,32,44,19),
  (1314,20,46,39,23),(1417,-25,49,40,22),(1641,5,33,29,12)])

# Two cities, two river terraces. The northward approach to the new capital
# opens into a parade ground between a ferry landing and a raised lookout.
add(4,'太子河北岸 白塔野 柳林古道 浑河浅滩 汗城南郊','堤林原堤塞','金金金金金',
 [(92,-14),(132,-46),(207,-52),(252,-20),(297,31),(328,42),(381,6),
  (407,-29),(472,-42),(528,1),(601,31),(666,16),(711,-17),(759,-19),
  (788,0),(840,0),(892,27),(946,39),(1004,7),(1052,-33),(1124,-57),
  (1209,-46),(1275,14),(1317,29),(1399,29),(1432,12),(1481,-15),(1521,-12)],
 [('东京旧台','八角台',89,[(131,38),(171,71),(246,57)],306),
  ('河岸驿棚','拴马场',237,[(276,-56),(343,-78),(366,-43)],406),
  ('辽野白塔','白塔',383,[(406,63),(475,94),(535,70)],608),
  ('塔后松径','猎棚',(475,94),[(448,126),(386,120)],None),
  ('柳林牧场','射圃',531,[(565,-46),(624,-78),(708,-57)],762),
  ('汗道前哨','旗营',845,[(887,-49),(941,-84),(997,-59)],1078),
  ('浑河南渡','河舟',1016,[(1051,53),(1133,71),(1196,49)],1261),
  ('砾洲渔火','鱼架',(1196,49),[(1242,86),(1206,118)],None),
  ('北滩木关','木望楼',1260,[(1301,-51),(1364,-80),(1419,-59)],1491),
  ('南郊校场','旗帐',1404,[(1440,54),(1501,73),(1526,45)],1547)],
 [(175,0,25,125),(318,-18,33,28),(622,-24,47,33),(1099,0,24,131),(1158,-6,32,121),
  (1209,-3,26,31),(1354,-11,46,19)],
 [(446,12,61,54,20),(571,-9,31,35,14),(731,38,42,38,15),(930,-13,57,54,21),
  (1311,53,34,30,15),(1475,23,39,28,17)])

# Short southern alternative via Xiaoling. Its low dike has one outer spur;
# the adjacent siege train and walls are on the second leg.
add(5,'小凌河堤','堤','明',
 [(77,-19),(99,-27),(115,-14)],
 [('南堤军渡','军粮栈',72,[(83,29),(104,60),(134,48)],121)],
 [(94,4,10,15,-35)],[])
add(6,'河滩军田 东壕营盘','原塞','明明',
 [(89,20),(122,38),(165,24),(198,0),(245,0),(276,17),
  (314,54),(356,46),(384,9)],
 [('旧河砖窑','窑场',82,[(97,-34),(144,-69),(185,-51)],197),
  ('壕南车营','车垒',134,[(163,73),(231,77),(295,91)],333),
  ('未竟敌楼','筑城架',246,[(279,-35),(324,-44),(363,-24)],378)],
 [(133,-4,18,28),(321,5,19,74,-4)],
 [(151,-7,42,32,20),(306,1,46,40,23)])

from . import beilu,xifeng
DISTRICTS=(east,north,south,yalu,yizhou,youtun,haizhou,qianshan,beilu,xifeng)
for district in DISTRICTS:
    ZONES.update(district.ZONES)
    PLANS.update(district.PLANS)
    SIDES.update(getattr(district,'SIDES',{k:(JIN,)*len(v.split()) for k,v in district.ZONES.items()}))
ALL_TOWNS={**TOWNS,**{k:v for d in DISTRICTS for k,v in d.TOWNS.items()}}
ALL_KEYS=KEYS+[k for d in DISTRICTS for k in d.KEYS]
COURTS={k:v for d in DISTRICTS for k,v in d.COURTS.items()}
TERRACES={**east.TERRACES,**yalu.TERRACES,**yizhou.TERRACES,**youtun.TERRACES,**qianshan.TERRACES}
def channels(paths):
    for district in DISTRICTS:yield from district.channels(paths)
def approaches(key,length):
    for district in DISTRICTS:yield from district.approaches(key,length)

# The control boundary is at the saddle exit, before the switchbacks.
# A uniform 60% cut would cross the same hairpin three times.
EDGES={**xifeng.EDGES,**beilu.EDGES,**qianshan.EDGES,haizhou.ROAD:(.232,.46,.685),youtun.DELTA:(.10,.20,.30,.40,.50,.60,.667,.80,.90),
       MAIN[1]:(.20,.40,.53,.80),north.NORTH:(.25,.429,.75),
       # Keep both hairpins in one area, and the Shihe curtain in its camp.
       south.XIONG:(1/9,2/9,3/9,.43,5/9,6/9,7/9,8/9),
       south.FU:(1/7,2/7,3/7,4/7,.755,6/7),
       south.JIN:(1/6,2/6,.475,4/6,5/6),
       yalu.PASS:(1/7,2/7,3/7,4/7,.737,6/7),
       yalu.RIVER:(1/6,.40,.50,4/6,5/6)}
def section(key,t):
    if key in EDGES:return sum(t>=edge for edge in EDGES[key])
    return min(len(SIDES[key])-1,max(0,int(t*len(SIDES[key]))))

def side(key,t,branch=None):
    if key==beilu.ORCHARD and branch=='林间暗哨':return JIN
    if key in youtun.KEYS and branch in youtun.POSTS:return youtun.POSTS[branch]
    if key in yizhou.KEYS and branch:
        if branch in yizhou.CAMPS:return yizhou.CAMPS[branch]
        if branch in yizhou.POSTS:return yizhou.POSTS[branch]
    if key==yalu.RIVER and branch in yalu.LANDINGS:return MING
    return SIDES[key][section(key,t)] if key in SIDES else None

def crossing(key,kind=None,span=None):
    if key in xifeng.SPANS or key in youtun.SPANS or key in beilu.SPANS:
        rows=xifeng.SPANS.get(key) or youtun.SPANS.get(key) or beilu.SPANS[key]
        if not rows:return None
        if span is None:return next(row[0] for row in rows if kind is None or row[1]==kind)
        from .regions import PATHS
        road=PATHS[key]
        station=road.projection(span.x,span.z)[0]*road.length
        return min(rows,key=lambda row:abs(row[2]-station))[0]
    for district in (qianshan,haizhou,yizhou,yalu,south):
        if key in district.SPANS:return district.STYLES.get((key,kind)) or district.SPANS[key][0][0]
    if key in north.SPANS:return north.CLIFF if kind=='cliff' else north.SPANS[key]
    if key in east.SPANS:return east.SPANS[key]
    return {MAIN[0]:'明关',MAIN[1]:'残关',MAIN[2]:'苇栈',MAIN[3]:'木关',
            MAIN[4]:'旗门',SOUTH[1]:'明关'}.get(key)

def roadside(key,t,i,model):
    # Replace default red-flag props on the far side of the front including
    # the little distance stones. Neutral civilian objects can remain.
    if key in xifeng.KEYS:return xifeng.roadside(key,t,i,model)
    if key in beilu.KEYS:return beilu.roadside(key,t,i,model)
    if key in qianshan.KEYS:return qianshan.roadside(key,t,i,model)
    if key==haizhou.ROAD:return haizhou.roadside(t,i,model)
    if key in youtun.KEYS:return youtun.roadside(side(key,t),key,t,i,model)
    if key in yizhou.KEYS:return yizhou.roadside(side(key,t),key,t,i,model)
    if key in yalu.KEYS:return yalu.roadside(side(key,t),key,t,i,model)
    if key in south.KEYS:return south.roadside(side(key,t),i,model)
    if key in north.KEYS:return north.roadside(key,t,i,model)
    if key in east.KEYS:return east.roadside(key,i,model)
    who=side(key,t)
    if not who:return model
    if model=='碑':return {'明军':'碑','后金':'旗标','争夺地':'断碑'}[who]
    if who==MING:return ('砖墩','车垒','军粮栈','炮城','筑城架')[i%5]
    if who==MARCH:return ('焦营','断碑','残墩','弃车')[i%4]
    if key==MAIN[2]:return ('鱼架','木庄','转运栈','河舟','木望楼')[i%5]
    return ('射圃','拴马场','旗营','木庄','木望楼','旗帐')[i%6]
