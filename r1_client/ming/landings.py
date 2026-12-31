"""Wharves outside town walls. The landward yards stay at their road markers."""
from functools import lru_cache
from math import pi,dist,sin,cos
from .pilotage import round_reach,nodes,line

# Yard, receiving river, optional bends (toward the river), offset of the pier.
# Paths are schematic, like the existing atlas rivers. Use the river's true
# centreline for the final station so changes to that reach cannot leave a gap.
LANDINGS={
    '广宁河埠':((24730,-30480),'盘岭溪',[(24685,-30591),(24617,-30724),(24610,-30840)],1),
    '芦根浅泊':((25116,-30289),'盘岭溪',[(25074,-30420),(24910,-30600),(24778,-30765),(24737,-30908)],1),
    '西湾船市':((25484,-29625),'辽河渡面',[(25526,-29524)],-1),
    '折柳旧汊':((25770,-29232),'三岔河',[],1),
    '牛庄西埠':((26066,-29165),'牛庄支河',[],1),
    '牛庄南埠':((26374,-29134),'海城河下湾',[],1),
    '浑河南渡':((28291,-30859),'浑河',[(28286,-30964),(28342,-31058)],1),
    '东江芦营':((30573,-26700),'叆河西汊',[],-1),
    '伏舟湾':((30690,-26585),'鸭绿江',[],1),
    '夜渡粮滩':((30824,-26720),'鸭绿江',[],-1),
}

@lru_cache(None)
def course(name):
    from .regions import PATHS
    from . import liao,waterways as ww
    yard,river,bends,sign=LANDINGS[name]
    _,end=ww.closest(bends[-1] if bends else yard,
                     [l for n,w,l in liao.channels(PATHS) if n==river])
    legs=round_reach([yard,*bends,end],14.)
    # Keep a dry apron at the warehouse. The ferry is moored bow-in.
    leg=legs[0]
    assert leg.length>33,name
    return [line(leg.at(22/leg.length)[:2],leg.at(1)[:2]),*legs[1:]]

@lru_cache(1)
def channels():
    return {n:list(nodes(course(n))) for n in LANDINGS}

def spot(name):
    q=course(name)[0]
    x,z,a=q.at(7/q.length)
    return x,z,a+pi

def wharf(m,name,boats=True):
    from . import liaonan_art as art,waterways as ww
    from .models import WOOD
    x,z,a=spot(name)
    sign=LANDINGS[name][3]
    def point(u,v):
        return x+u*cos(a)-v*sin(a)*sign,z+u*sin(a)+v*cos(a)*sign
    if boats:art.hull(m,x,ww.TIDE+.04,z,.72,a,'网' if name not in ('夜渡粮滩','东江芦营','伏舟湾') else '舟',stowed=True)
    # Short timber head and a piled walk back to shore. These are
    # non-player loading piers. Preserve the existing navigable yards.
    from .models import Mesh
    pier=Mesh()
    # Run the walk towards the warehouse, even when the outside of
    # the inlet opens directly onto a wider river. Stop within dry ground.
    for i in range(6):pier.box(0,.06,2.25+i*.62,3.91,.24,.593,0x875734,3)
    for i in range(36):
        pier.box(2.27+i*.62,.06,3.8,.593,.24,3.66,0x855534 if i%3 else 0x956340,3)
    for u in (-1.76,1.76,5.48,9.2,12.92,16.64,20.36,23.46):
        for v in (2.44,5.16):
            pier.round(u,-3.48,v,.17,4.28,WOOD,.145,8)
    for pts,col,mat in pier.faces:
        m.faces.append(([(xx,y,zz) for u,y,v in pts for xx,zz in (point(u,v),)],col,mat))
