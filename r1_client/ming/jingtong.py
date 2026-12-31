"""京通驿路. Original local level plan, in world units east and south of Beijing."""
from functools import lru_cache
from math import hypot, sin, cos, sqrt
from .world import PLACES

KEY=('京师','通州')
X,Z=PLACES['京师'].xy
END=PLACES['通州'].x-X
# Coordinates are x, z, elevation. These are grading constraints along the
# paths. Everywhere else the hills, ravines and river bed set the elevation.
START=((48,0,0),(64,0,1),(88,6,3))
LOW=(START[-1],(104,14,4),(114,30,6),(132,45,9),(154,52,11),
     (178,46,11),(196,34,9),(214,17,7),(236,6,6))
HIGH=(START[-1],(102,-12,5),(117,-34,9),(144,-56,14),(174,-50,17),
      (200,-44,15),(216,-26,11),LOW[-1])
TEMPLE=(HIGH[3],(145,-74,18),(163,-91,22),(181,-90,22),(199,-76,20),HIGH[5])
GATE=(LOW[-1],(248,-10,7),(259,-24,9),(274,-27,9),(290,-16,7),
      (302,-3,5),(312,0,5),(328,0,5),(354,5,4))
NORTH=(GATE[-1],(368,-6,3),(384,-23,1),(405,-33,0),(426,-35,0),
       (432,-35,0),(464,-35,0),(477,-36,1),(495,-47,4),(511,-43,6),
       (531,-25,8),(539,-6,6),(552,8,4))
SOUTH=(GATE[-1],(374,29,2),(381,46,1),(401,59,0),(424,61,0),
       (432,61,0),(464,61,0),(478,59,1),(498,46,3),(516,26,5),(535,20,5),NORTH[-1])
WHARF=(SOUTH[3],(394,78,1),(409,92,1),(428,93,0))
MILL=(NORTH[3],(414,-18,-.5),(408,-3,-1),(408,10,-1),(410,20,-1),
      (416,36,0),(409,46,1),SOUTH[3])
FINISH=(NORTH[-1],(569,12,2),(580,5,1),(593,-7,0),(606,-7,0))
MAIN=START+LOW[1:]+GATE[1:]+NORTH[1:]+FINISH[1:]
ROUTES=(MAIN,HIGH,TEMPLE,SOUTH,WHARF,MILL)
BRIDGES=(-35,61)
WATER=-3.35
# Positioned outside the carriageway. The coordinates of pads, landmarks,
# their footprints and the labels on the atlas all use this same table.
SITES=(('界碑',86,-5,3,3,2),('驿亭',155,66,11,9,7),('烽台',171,-36,17,7,6),
       ('古槐寺',174,-102,22,16,9),('残塔',197,-93,22,5,5),
       ('废车',246,17,6,4,4),('山亭',271,-40,9,6,5),
       ('牌坊',404,-47,0,8,4),('水车',423,20,-1,7,6),
       ('粮栈',406,104,1,10,6),('旧埠',429,94,0,6,4),
       ('里碑',546,21,5,2,2))
NAMES={'古槐寺':(173,-93,26),'芦湾旧埠':(414,94,28),'水碾沟':(418,18,21)}
# Lifted loess terraces, eroded fingers and a cut at the saddle. The
# embankments are part of the same continuous ground mesh as the cart road.
HILLS=((112,63,40,32,12),(158,1,52,36,24),(130,-6,28,29,11),
       (196,-3,26,26,15),(166,-96,75,51,23),(220,-73,43,38,17),
       (178,94,71,34,18),(250,62,56,40,16),(266,2,22,24,19),
       (273,-68,48,34,21),(322,-65,33,35,17),(319,57,31,33,23),
       (356,-34,22,26,12),(393,14,30,27,13),(368,85,33,43,14),
       (388,-83,43,33,18),(499,-89,40,45,23),(495,1,33,30,19),
       (531,73,38,48,19),(556,-32,29,39,12),(575,54,24,35,9))
def smooth(t):
    if t<=0:return 0.
    if t>=1:return 1.
    return t*t*(3-2*t)

def weight(x,z):
    # Cross-fade to the existing country without affecting the Miyun road.
    return smooth(min((x-48)/26,(594-x)/28,(155-abs(z))/35,(x*1.08+z+8)/26))

def local(x,z):
    return X+48<=x<=X+594 and abs(z-Z)<=155 and x-X+(z-Z)>-6

def world(path):
    return [(X+x,Z+z) for x,z,*_ in path]

def stream(z):
    # The channel straightens under the trestles and widens into a backwater.
    k=smooth((min(abs(z-v) for v in BRIDGES)-9)/23)
    x=448+k*(sin(z*.066)*8-4)
    t=smooth((abs(z)-122)/32)
    # Turning pocket between the southern bridge and the grain pier.
    basin=2.45*smooth((z-65)/10)*smooth((115-z)/12)
    return x+(442-x)*t,8+k*(4+6*max(0,1-abs(z)/36))-4*t+basin

def water_level(z):
    from .waterways import TIDE
    return WATER+(TIDE-WATER)*smooth((abs(z)-123)/32)

def on_bridge(x,z):
    return 432<=x<=464 and min(abs(z-v) for v in BRIDGES)<=4

def on_pier(x,z):
    return 424<=x<=434 and 91<=z<=97

def in_water(x,z):
    if not 396<x<498 or abs(z)>155:return False
    cx,r=stream(z)
    return abs(x-cx)<r

# Spatial buckets keep streamed chunks independent and cheap. Include a
# buffer around each path to feather its grade into the original earth.
INDEX={}
for index,points in enumerate(ROUTES):
    for (x,z,h),(u,v,y) in zip(points,points[1:]):
        dx,dz=u-x,v-z
        seg=(x,z,h,dx,dz,y-h,1/(dx*dx+dz*dz),index)
        for a in range((min(x,u)-24)//32,(max(x,u)+24)//32+1):
            for b in range((min(z,v)-24)//32,(max(z,v)+24)//32+1):
                INDEX.setdefault((a,b),[]).append(seg)

@lru_cache(90000)
def road(x,z):
    best=24*24
    height,idx=0,-1
    for a,b,h,dx,dz,dh,scale,i in INDEX.get((x//32,z//32),()):
        t=max(0,min(1,((x-a)*dx+(z-b)*dz)*scale))
        d=(x-a-t*dx)**2+(z-b-t*dz)**2
        if d<best:
            best,height,idx=d,h+t*dh,i
    return sqrt(best),height,idx

def width(i):
    return (4.4,2.9,2.3,3.2,2.5,2.2)[i] if i>=0 else 0

@lru_cache(85000)
def elevation(x,z):
    h=1.4+1.4*sin(x*.05+z*.037)+1.35*cos(z*.082-x*.018)
    # Erosion breaks the shoulders into spurs. Distort only the uplands,
    # keeping paths, water edges and their shared ends in survey coordinates.
    u=x+5.6*sin(z*.094+.9*cos(x*.08))+1.7*cos(x*.19-z*.12)
    v=z+4.2*cos(x*.091+.6*sin(z*.079))+2.6*sin(z*.16+x*.065)
    for a,b,rx,rz,rise in HILLS:
        if abs(u-a)>=rx or abs(v-b)>=rz:continue
        r=((u-a)/rx)**2+((v-b)/rz)**2
        if r<1:
            h+=rise*smooth((1-r)*1.46)
    if h>19:h=19+(h-19)*.43
    # Irregularities break the contours, not the walkable road surfaces.
    h+=.58*sin(x*.29+sin(.16*z))*cos(.21*z)+.28*sin(.32*x+.21*z)
    for name,a,b,y,w,d in SITES:
        delta=max(abs(x-a)-w,abs(z-b)-d)
        if delta<9:h+=(y-h)*smooth(1-delta/9)
    d,level,i=road(x,z)
    if i!=-1:
        k=smooth((d-width(i)-2.8)/16)
        h=level+k*(h-level)
    # The city gate deck is at +6 relative to this shelf. Both ramp toes
    # and the lower passage land on the shelf, without levelling the valley.
    gap=max(abs(x-320)-6,abs(z)-35)
    if gap<11:h=5+(h-5)*smooth(gap/11)
    if 389<x<502:
        cx,r=stream(z)
        bank=abs(x-cx)-r
        if bank<8:
            shore=WATER-1.3+1.3*smooth((bank+4)/4)
            if bank>0:shore=WATER+(h-WATER)*smooth(bank/8)
            h+=(shore-h)*smooth((153-abs(z))/18)
    if 418<x<429 and 85<z<103:
        h*=1-smooth((x-418)/5)*smooth((429-x)/4)*smooth((9-abs(z-94))/5)
    return h

def region(x,z,old):
    for name,(a,b,r) in NAMES.items():
        if hypot(x-a,z-b)<r+(3 if old==name else 0):return name
    if 103<x<218 and z<(-22 if old=='古槐坡' else -25):return '古槐坡'
    if 372<x<531 and z>(24 if old=='南堤纤道' else 27):return '南堤纤道'
    return None

def near_landmark(x,z):
    if on_bridge(x,z):return '北木桥' if z<0 else '南堤桥'
    if hypot(x-320,z)<21:return '关门'
    dist,name=min((hypot(x-a,z-b),name) for name,a,b,*_ in SITES)
    return name if dist<19 else ''
