"""Enclosed town defences. Coordinates are local to the town square.

The primary crossing is the eastern gate of the two capitals, and the
southern gate of each garrison. Only the interior stairs meet the ground.
The 2-unit raster starts at even X and odd Z, hence the different limits.
"""
from dataclasses import dataclass
from functools import lru_cache
from .scale import RAIL_TOP, POST_TOP

X0,X1=44,48
Z0,Z1=43,49
CENTER=46
HEIGHT={'palace':6,'wall':6,'stockade':5}

@lru_cache(None)
def gate_style(name):
    from . import liaobei_art, yizhou_art, yalu_art, youtun_art, qianshan_art
    for art in (liaobei_art,yizhou_art,yalu_art,youtun_art,qianshan_art):
        if name in art.TOWN_GATES:return art.TOWN_GATES[name]
    return None

@dataclass(frozen=True)
class Stair:
    """Run points outwards, starting at a doorway on the inner street."""
    east: bool
    offset: int
    width: int=6
    run: int=16

    @property
    def foot(self):return 24 if self.east else 23

    def point(self,t,d=0):
        a,b=self.foot+t,self.offset+d
        return (a,b) if self.east else (b,a)

    def local(self,x,z):
        a,b=(x,z) if self.east else (z,x)
        return a-self.foot,b-self.offset

    def rise(self,t,h):return h*min(1,max(0,t/self.run))

    def rail_bases(self):
        # At the low end the actor could otherwise step sideways onto the
        # treads. Only the narrow rail plinths need additional clearance.
        for sign in (-1,1):
            a=sign*self.width*.5
            yield (*self.point(0,a-.5),*self.point(5,a+.5))

@lru_cache(None)
def stairs(kind,style):
    # On the occupied frontier the surviving gate towers cover the inner
    # face above the main entrance. Set the two flights outside their feet.
    shift=19 if style else 9
    south=(Stair(False,-shift),Stair(False,shift))
    return (*south,Stair(True,20)) if kind=='palace' else south

@dataclass(frozen=True)
class CityWall:
    cx: int
    cz: int
    kind: str
    style: str | None
    town: str=''
    field=False

    @property
    def royal(self):return self.kind=='palace'
    @property
    def high(self):
        from .defences import profile
        return profile(self.town).high if self.town else HEIGHT[self.kind]
    @property
    def stairs(self):return stairs(self.kind,self.style)
    @property
    def edges(self):
        return edges(self.town)
    @property
    def x(self):return self.cx+(self.edges[0] if self.royal else 0)
    @property
    def z(self):return self.cz+(0 if self.royal else self.edges[1])

    def point(self,u,v):
        return (self.x+v,self.z-u) if self.royal else (self.x+u,self.z+v)

    def local(self,x,z):
        return (self.z-z,x-self.x) if self.royal else (x-self.x,z-self.z)

    def gate(self,x,z):
        if z>=Z0 and abs(x)<6:return True
        if self.royal and x>=X0 and abs(z)<5:return True
        if self.town in FOUR_WAYS:
            return z<=-Z0 and abs(x)<5 or abs(x)>=X0 and abs(z)<5
        return False

    def surface(self,x,z,lower):
        a,b=x-self.cx,z-self.cz
        _,_,outer_x,outer_z=self.edges
        if abs(a)>outer_x or abs(b)>outer_z:return None
        if abs(a)>=X0 or abs(b)>=Z0:
            if lower:return (0,'road') if self.gate(a,b) else None
            return self.high,self.kind
        for stair in self.stairs:
            t,d=stair.local(a,b)
            if t>=0 and abs(d)<=stair.width*.5:
                return stair.rise(t,self.high),self.kind
        return None

    def cuts_ground(self,x,z):
        # The treads align exactly with the terrain. The narrow guards at
        # the two toes are carved separately at the navigation resolution.
        a,b=x-self.cx,z-self.cz
        _,_,outer_x,outer_z=self.edges
        if abs(a)>outer_x or abs(b)>outer_z:return False
        if abs(a)>=X0 or abs(b)>=Z0:return not self.gate(a,b)
        for stair in self.stairs:
            t,d=stair.local(a,b)
            if t>0 and abs(d)<stair.width*.5:return True
        return False

    @lru_cache(None)
    def ground_mask(self):
        _,_,outer_x,outer_z=self.edges
        return tuple((x,z) for x in range(-outer_x,outer_x,2) for z in range(-outer_z,outer_z,2)
                     if self.cuts_ground(self.cx+x+1,self.cz+z+1))

FOUR_WAYS={'宁远','大同府','广宁'}

@lru_cache(None)
def edges(town):
    from .defences import profile
    if not town:return CENTER,CENTER,X1,Z1
    d=profile(town)
    return d.x,d.south,2*d.x-X0,2*d.south-Z0

@lru_cache(None)
def circuit(kind,style=None,town=''):
    """One closed patrol walk with identical extents for picks and Recast."""
    from .models import Mesh, BRICK, STONE, WOOD, TILE, GOLD, VERMILION
    from .liao_art import brace, PINE, OAK
    from . import liaobei_art, yizhou_art, yalu_art, youtun_art, qianshan_art
    m=Mesh()
    from .defences import profile
    from .waterways import urban_gate,PLACES
    layout=profile(town) if town else None
    gate_cut=urban_gate(PLACES[town]) if town else None
    h=layout.high if layout else HEIGHT[kind]
    mx,mz,X1,Z1=edges(town)
    royal=kind=='palace'
    timber=kind=='stockade' and (not style or style in ('通远木门','岫岩寨栅'))
    if layout:timber=layout.works=='木栅寨'
    facing=0x786048 if timber else layout.face if layout else BRICK
    trim=OAK if timber else 0xbcb29e if royal else STONE
    paving=0x98704c if timber else 0xb8a995 if royal else 0x928e81
    tile=0xd39226 if royal else TILE
    pole=VERMILION if royal else PINE
    flights=stairs(kind,style)
    def ribbon(a,b,c,d):
        face=(a,b,c,d)
        m.deck.append(face)
        m.quad(*face,paving,3 if timber else 1)
    def slab(x,z,w,d):
        ribbon((x,h,z),(x,h,z+d),(x+w,h,z+d),(x+w,h,z))
    # Lay short quads so partial streaming windows retain the same deck.
    for sign in (-1,1):
        for x in range(-X1,X1,2):slab(x,Z0 if sign==1 else -Z1,2,Z1-Z0)
        for z in range(-Z0,Z0,2):slab(X0 if sign==1 else -X1,z,X1-X0,2)

    def side(east,sign,opening):
        # a goes along a wall, v across it. Face the tall parapet outwards.
        CENTER=mx if east else mz
        inner,outer=(X0,X1) if east else (Z0,Z1)
        length=Z0 if east else X1
        def box(a,y,v,w,height,depth,color,mat=1):
            if east:m.box(sign*v,y,a,depth,height,w,color,mat)
            else:m.box(a,y,sign*v,w,height,depth,color,mat)
        def course(a,b):
            box((a+b)/2,-.26,CENTER,b-a,h+.24,outer-inner,facing)
            # Recess the returns at corners and gates so the cap, plinth and
            # curtain do not draw different masonry on the same end plane.
            box((a+b)/2,-.06,CENTER,b-a-.08,1.02,outer-inner+.25,STONE)
            box((a+b)/2,h-.49,CENTER,b-a-.08,.46,outer-inner+.27,trim)
        water=gate_cut if east and gate_cut and sign==gate_cut[0] else None
        if water:
            _,z,width=water
            width+=.35
            course(-length,z-width)
            course(z+width,length)
            box(z,h-.69,CENTER,width*2,.65,outer-inner+.105,trim)
            for j in (-1,1):
                box(z+j*(width+.32),0,outer+.17,.63,h+.86,.46,pole,3)
        elif opening:
            course(-length,-opening)
            course(opening,length)
            box(0,h-.46,CENTER,opening*2,.42,outer-inner+.105,trim)
            # Brick barrel vault. A timber gate keeps a square lintel.
            for j in range(-opening,opening):
                def edge(x,d,k):
                    y=h-.59-(0 if timber else 1.92*(x/opening)**4)-k
                    return (sign*d,y,x) if east else (x,y,sign*d)
                for v in (inner,outer):
                    def top(x):return (sign*v,h-.43,x) if east else (x,h-.43,sign*v)
                    m.quad(top(j),top(j+1),edge(j+1,v,0),edge(j,v,0),facing,1)
                    m.quad(edge(j,v,0),edge(j+1,v,0),edge(j+1,v,.4),edge(j,v,.4),
                           trim if j%2 else STONE,1)
                m.quad(edge(j,inner,.4),edge(j,outer,.4),edge(j+1,outer,.4),edge(j+1,inner,.4),
                       facing,3 if timber else 1)
        else:course(-length,length)
        # Low inner parapet with exact openings onto the stair landings.
        start,finish=(-Z0,Z0) if east else (-X0,X0)
        gaps=[s for s in flights if s.east==east and sign>0]
        for stop,restart in [(s.offset-3,s.offset+3) for s in gaps]+[(finish,finish)]:
            box((start+stop)/2,h,inner+.16,stop-start,RAIL_TOP-.22,.32,facing)
            box((start+stop)/2,h+RAIL_TOP-.25,inner+.16,stop-start-.04,.20,.4,trim)
            start=restart
        box(0,h,outer-.21,length*2,.76,.45,trim)
        spacing=3 if layout and layout.works in ('边堡','黄土关城') else 2
        for a in range(-length+1,length,spacing):
            if timber:
                # Continue the palisade above the lintel only. Long stakes
                # in front of the lower road would visually bar the gate.
                for u,extra,wood in ((a,1.98,WOOD),(a+.89,1.48,OAK)):
                    y=h-.62 if opening and abs(u)<opening+.32 or water and abs(u-z)<width+.32 else .83
                    box(u,y,outer,.63,h+extra-y,.38,wood,3)
            else:
                box(a,h+.76,outer-.24,1.26,1.07,.51,facing)
                box(a,h+1.83,outer-.24,1.35,.13,.62,trim)
                box(a,h+1.05,outer+.02,.23,.38,.03,0x323530)
    secondary=5 if town in FOUR_WAYS else 0
    side(False,-1,secondary)
    side(False,1,6)
    side(True,-1,secondary)
    side(True,1,5 if royal else secondary)

    for stair in flights:
        half=stair.width*.5
        def p(t,d,y):
            x,z=stair.point(t,d)
            return x,y,z
        def tread(t,y,depth,base):
            x,z=stair.point(t+depth*.5)
            width=stair.width
            w,d=(depth,width) if stair.east else (width,depth)
            m.box(x,base,z,w,y-base-.06,d,facing,3 if timber else 1)
            # Put the nosing on the downhill edge only. The landing meets
            # the patrol walk without covering the first strip of paving.
            a,b=stair.point(t+depth*.5-.023)
            m.box(a,y-.085,b,w+.046,.085,d+.046,trim,3 if timber else 1)
        # 32 treads. The continuous proxy follows the nose of every step.
        for i in range(2*stair.run):
            tread(i*.5,stair.rise((i+1)*.5,h),.5,-.14)
        tread(stair.run,h,4,-.14)
        for t in range(stair.run+4):
            def corner(t,d):return p(t,d,stair.rise(t,h))
            a,b,c,d=corner(t,-half),corner(t,half),corner(t+1,half),corner(t+1,-half)
            m.deck.append((a,b,c,d) if stair.east else (a,d,c,b))
        for k in (-1,1):
            across=k*(half-.13)
            for t in range(0,stair.run+5,2):
                x,y,z=p(t,across,stair.rise(t,h))
                m.box(x,y-.12,z,.267,POST_TOP,.267,trim)
                m.box(x,y+POST_TOP-.135,z,.353,.135,.353,pole if timber else STONE)
            for t,b in ((0,stair.run),(stair.run,stair.run+4)):
                for dy in (.48,RAIL_TOP-.074):
                    brace(m,p(t,across,stair.rise(t,h)+dy),p(b,across,h+dy),.146,trim)
    # Open-sided corner watch houses leave the turn free in both directions.
    for i in (-1,1):
        for j in (-1,1):
            if layout and layout.works in ('边堡','木栅寨') and i!=j:continue
            x,z=mx*i,mz*j
            for dx in (-1.88,1.88):
                for dz in (-2.75,2.75):m.round(x+dx,h,z+dz,.21,3.97,pole,.17,6)
            m.roof(x,h+3.97,z,7.68,8.81,2.2,tile,GOLD if royal else trim)
            m.lamp(x+2.54*i,h+2.1,z+2.78*j)
    def gate(east):
        top=Mesh()
        # Preserve local guardhouses and remnant timberwork on occupied gates.
        for art in (liaobei_art,yizhou_art,yalu_art,youtun_art,qianshan_art):
            if style in art.TOWN_GATES.values():
                art.gate(top,style,h)
                break
        else:
            w=2 if east else 3
            for sign in (-1,1):
                for x in (-6,-3,3,6):
                    top.round(x,h,w*sign,.27,4.36,pole,.23)
                    top.box(x,h+3.76,w*sign,.91,.51,.9,trim)
                top.box(0,h+3.83,w*sign,14.54,.56,.44,pole)
                top.box(0,h-.88,(w+.14)*sign,4.57,.85,.23,pole)
                for x in (-4,4):top.lamp(x,h+2.53,(w+.35)*sign)
                top.flag(13*sign,w,timber,h)
            top.roof(0,h+4.62,0,16.14,2*w+3.56,2.47,tile,GOLD if royal else trim)
            if royal or layout and layout.tower==2:
                top.box(0,h+5.87,0,9.92,2.61,4.14,VERMILION)
                for x in range(-4,5,2):
                    for sign in (-1,1):top.box(x,h+6.37,2.09*sign,1.14,1.52,.13,0x433830)
                top.roof(0,h+8.53,0,13.47,6.84,2.82,tile,GOLD)
        def world(u,y,v):return (mx+v,y,-u) if east else (u,y,mz+v)
        for pts,c,mat in top.faces:
            m.faces.append(([world(*p) for p in pts],c,mat))
    gate(False)
    if royal:gate(True)
    return m
