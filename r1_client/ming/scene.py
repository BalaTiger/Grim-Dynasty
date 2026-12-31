"""Deterministic overlapping patches. Walkable triangles also drive mouse picking."""
from math import floor
from pathlib import Path
from functools import lru_cache
from random import Random
import struct
from .world import LAND, RIVERS, PLACES, nearest, island, geo
from .models import Mesh, settlement, WATER, STONE, BLADE, HALF_BLADE, POTTERY, PATINA
from .crossings import cells, city_spans, field_spans, milestones
from .city_wall import CityWall
from .city_design import plan, paved
from .defences import apron
from .landmarks import walkway, monument
from . import jingtong as jt, wilderness as wild, liao, liao_art, jianzhou_art as ja, liaobei_art as nb, liaonan_art as port, yalu_art as ya, yizhou_art as yi, youtun_art as yt, haizhou_art as hz, qianshan_art as qs
from . import beilu as bl, beilu_art as ba
from . import xifeng as xf, xifeng_art as xa
from .terrain_study import steep
from . import clearance, escarpment, siege, textiles, vistas
from .jingtong_art import district
from r1_collider import MeshFootprint

YARD_MODELS=ja.KINDS|nb.KINDS|port.KINDS|ya.KINDS|yi.KINDS|yt.KINDS|hz.KINDS|qs.KINDS|ba.KINDS|xa.KINDS
FORT_MODELS=ja.FORTS|nb.FORTS|port.FORTS|ya.FORTS|yi.FORTS|yt.FORTS|hz.FORTS|qs.FORTS|ba.FORTS|xa.FORTS
FARM_MODELS=ja.FARMS|nb.FARMS|port.FARMS|ya.FARMS|yi.FARMS|yt.FARMS|hz.FARMS|qs.FARMS|ba.FARMS|xa.FARMS
from . import waterways as ww
TIDE=ww.TIDE
RADIUS=56  # 512 voxels per side including the 3-unit Recast border
STEP=24
PACK=struct.Struct('<3fI').pack
NAV=struct.Struct('<3f').pack

def segments(lines, x,z,margin):
    out=[]
    for pts in lines:
        for (a,b),(c,d) in zip(pts,pts[1:]):
            if min(a,c)-margin<=x<=max(a,c)+margin and min(b,d)-margin<=z<=max(b,d)+margin:
                u,v=c-a,d-b
                out.append((a,b,u,v,1/(u*u+v*v)))
    return out

def distance(x,z,lines):
    best=1e12
    for a,b,u,v,scale in lines:
        dx,dz=x-a,z-b
        t=min(1,max(0,(dx*u+dz*v)*scale))
        dx-=u*t
        dz-=v*t
        best=min(best,dx*dx+dz*dz)
    return best**.5

def packed(color,kind):
    return (color>>16)|(color&0xff00)|((color&255)<<16)|(kind<<24)

@lru_cache(65536)
def cover(x,z):
    """Feather the 64-unit regional cells over a 16-unit strip.

    At a corner use the dominant adjacent cover. Both triangles still
    agree on every shared weight, including where three regions meet.
    """
    i,j=(x+32)//64,(z+32)//64
    a,b=x-i*64,z-j*64
    base=wild.STYLES[wild.anchor(i,j)][0]
    second=amount=0
    if abs(a)>24:
        other=wild.STYLES[wild.anchor(i+(1 if a>0 else -1),j)][0]
        if other!=base:second,amount=other,abs(a)-24
    if abs(b)>24+amount:
        other=wild.STYLES[wild.anchor(i,j+(1 if b>0 else -1))][0]
        if other!=base:second,amount=other,abs(b)-24
    return base,second,round(7*jt.smooth(amount/16))

def paint_bits(mat,second,amount,r,g,b):
    # Keep the 16-byte mesh format. For a mixed vertex the low 1/2/2
    # bits of road distance and normals select the second material.
    # Selector zero with positive coverage is reserved for a wet ford.
    if amount:
        r=(r&254)|(second&1)
        g=(g&252)|((second>>1)&3)
        b=(b&252)|(second>>3)
    return r|(g<<8)|(b<<16)|((mat|(amount<<5))<<24)

@lru_cache(maxsize=6)
def town_mesh(p):
    return settlement(p)

class Patch:
    def __init__(self, x,z, *, survey=False):
        self.cx,self.cz = x,z
        self.site=nearest(x,z)
        self.towns=[p for p in PLACES.values() if max(abs(x-p.x),abs(z-p.z))<291]
        wild.prepare()
        self.east=jt.X-80<=x<=jt.X+720 and abs(z-jt.Z)<282
        self.canals=set().union(*(ww.basin_cells(p) for p in self.towns))
        self.rivers=segments(ww.network()[0].values(),x,z,255)
        self.deck_samples={}
        self.trestles=set()
        self.border=segments((poly+[poly[0]] for poly in LAND),x,z,255)
        self.inland=island((x,z))>=0
        self.peninsula=22600<x<26600 and -28000<z<-22300
        self.port=PLACES['旅顺口'] if PLACES['旅顺口'] in self.towns else None
        self.heights={}
        self.water=set()
        self.steep=set()
        self.valley_vertices={}
        self.pads=[]
        self.solids=[]
        self.blocked={}
        self.sights=()
        self.mesh=bytearray()
        self.nav=([],[])
        self.pick=bytearray()
        self.terraces=[(p,liao.TERRACES[p.name]) for p in self.towns if p.name in liao.TERRACES]
        self.spans=[(s,liao.TERRACES.get(p.name,0.)) for p in self.towns for s in city_spans(p)]
        self.fields=[]
        self.bastions={}
        self.gorges=set()
        self.qian_cuts=set()
        self.east_passes=set()
        for s in cells(field_spans(),x,z,264):
            item=(s,5. if (s.x,s.z)==(jt.X+320,jt.Z) else self.bed(s.x,s.z,0))
            if s.field:
                edge=wild.track(s.x,s.z)[1]
                if edge and edge[6] in liao.north.SPANS and s.kind=='pass':self.bastions[s]=edge[6]
                if edge and (edge[6] in liao.youtun.KEYS or edge[6]==liao.haizhou.ROAD):self.bastions[s]=edge[6]
                if edge and edge[6] in liao.yizhou.KEYS:
                    if s.kind=='pass':self.bastions[s]=edge[6]
                    elif s.kind=='cliff' or edge[6]==liao.yizhou.FOREST:
                        self.gorges.add(s)
                        self.east_passes.add(s)
                if edge and edge[6] in bl.KEYS:
                    self.bastions[s]=edge[6]
                if edge and (edge[6] in liao.qianshan.KEYS or edge[6] in xf.KEYS):
                    self.east_passes.add(s)
                    if s.kind=='cliff':
                        self.gorges.add(s)
                        self.qian_cuts.add(s)
                    else:self.bastions[s]=edge[6]
                if edge and edge[6] in liao.yalu.KEYS:
                    self.east_passes.add(s)
                    if edge[6] in (liao.yalu.PINE,liao.yalu.VALLEY) or s.kind=='cliff':
                        self.gorges.add(s)
                    else:self.bastions[s]=edge[6]
                if edge and edge[6] in liao.south.KEYS:
                    if s.kind=='cliff':self.gorges.add(s)
                    else:self.bastions[s]=edge[6]
                if edge and (edge[6] in (liao.east.FORK,liao.east.SUZI) or
                             edge[6]==liao.north.SOUTH and s.kind=='cliff'):self.gorges.add(s)
            self.fields.append(item)
            self.spans.append(item)
        if not survey:self._build()

    def bed(self,x,z,gap):
        h=wild.grade(x,z)
        if 22300<x<24800 and -31400<z<-29500:
            belt,slope,rise=liao.yizhou.profile(x,z)
            h+=belt*((-.53+.21*slope)*h+1.26+rise)
        elif 28000<x<30300 and -33800<z<-31200:
            belt,slope,rise=liao.north.profile(x,z)
            h+=belt*((.43+.33*slope-1)*h+1.15+rise*(.52+.43*slope))
        elif 27800<x<31500 and -30200<z<-26200:
            belt,slope,rise=liao.yalu.profile(x,z)
            h+=belt*((-.55+.27*slope)*h+1.35+rise)
        elif 22800<x<27900 and -29900<z<-22500:
            belt,slope,rise=liao.south.profile(x,z)
            h+=belt*((-.63+.29*slope)*h+1.28+rise*(.32+.61*slope))
        else:belt=0
        if 23000<x<26400 and -29700<z<-28400:
            delta,bar,rise=liao.youtun.profile(x,z)
            h+=delta*((.13+.24*bar-1)*h+1.16+rise)
            if delta>belt:belt,slope=delta,bar
        if 25950<x<26900 and -29200<z<-28200:
            strength,high,crest=liao.haizhou.profile(x,z)
            if strength:
                h+=strength*(.18*wild.grade(x,z)+1.12+crest-h)
                belt,slope=strength+(1-strength)*belt,high*strength+(1-strength)*slope
        strength=0.
        if 15720<x<18010 and -27950<z<-25140:
            strength,crest=xf.profile(x,z)
            if strength:h+=strength*(1.22-.69*h)+crest
        if 21500<x<23400 and -29850<z<-27600 or 11200<x<13900 and -28650<z<-25600:
            strength,crest=bl.profile(x,z)
            if strength:
                h+=strength*(1.22+.31*h-h)+crest
        if 26500<x<30100 and -29100<z<-26500:
            strength,wood,crest=liao.qianshan.profile(x,z)
            if strength:
                h+=strength*(1.55+.26*wild.grade(x,z)+crest*.85-h)
                belt,slope=strength+(1-strength)*belt,wood*strength+(1-strength)*slope
        # A low, broad floodplain approaching the water. Both the carriageway
        # and the exposed banks descend to a causeway above the same datum.
        shoulder=jt.smooth((gap-2.8)/18)
        if shoulder:
            relief,pool=wild.relief(x,z)
            if belt:
                # Flatten the western alluvium, preserving the relief of the
                # eastern spurs and the narrow crossing through each saddle.
                relief*=1+belt*(.84*slope-.69)
            for a,b,fort in wild.CLEARINGS.get((x//32,z//32),()):
                q=((x-a)**2+(z-b)**2)**.5
                # Level the lane and the group of houses as one site. The
                # enclosing slopes still rise beyond the outer grain plots.
                relief*=1-(.81 if fort else .96)*(1-jt.smooth((q-42)/36))
            h=max(.25,h+shoulder*relief)
        else:pool=wild.features(x,z)[1]
        bank=(pool-1)*24
        if self.rivers:bank=min(bank,distance(x,z,self.rivers)-7)
        if self.border:
            coast=distance(x,z,self.border)
            if coast<91:bank=min(bank,coast if island((x,z))>=0 else -coast)
        # Grade cut on the inside of each mountain bend. Cap the climb
        # from the nearest ford by run, keeping the high crags off the path.
        bench=strength*(1-jt.smooth((gap-3)/10))
        if bench:cut=min(h,1.55+.295*max(0,bank))
        if bank<91:
            # Tighter cut banks against the wooded spurs, broad fords where
            # the actual walking surface enters the river.
            high=jt.smooth((gap-3)/17) if (x//32,z//32) in wild.STREAMS else 0
            h=1.55+(h-1.55)*jt.smooth(bank/(91-66*high))
            h+=shoulder*jt.smooth((bank+1)/14)*(1-jt.smooth((bank-14)/56))*1.9
            h+=(wild.scour(x,z)-4.6)*jt.smooth((3-bank)/7)*jt.smooth((gap-2.8)/5)
        if bench:h+=bench*(cut-h)
        # A gravel fan at the outlet of the Cao backwater. Keep the lip
        # wide enough to stand on without filling any part of the pool.
        if 29645<x<29711 and -27399<z<-27343 and bank>0:
            fan=jt.smooth((1-((x-29678)/32)**2-((z+27371)/27)**2)*1.6)
            h+=fan*(min(h,1.55+.12*bank)-h)
        return h

    def ground(self,x,z):
        h=self._ground(x,z)
        if self.east and jt.local(x,z):
            u,v=x-jt.X,z-jt.Z
            if abs(v)>109 and 392<u<493:
                mid,r=jt.stream(v)
                blend=jt.smooth((abs(v)-109)/11)*jt.smooth((r+7-abs(u-mid))/8)
                return min(h,h+(jt.water_level(v)-1.62-h)*blend)
            return h
        edge=ww.margin(x,z)
        local=ww.frontier(x,z)
        # The original floating deck and both aprons supersede local
        # streams and the national river layer even at the bank edges.
        if (local<5 or edge<10) and ww.pontoon(x,z):return h
        if local<5 and local<edge:
            if ww.ford(x,z):
                # A shallow gravel bar carries the five wet crossings.
                # Lower it almost to the waterline, keeping the old
                # shoulder grade on the approaches and a wet stone shader.
                return h+(TIDE+.16-h)*jt.smooth((3-local)/8)
            edge=local+5
        if edge>=10:return h
        d=min((max(abs(x-p.x),abs(z-p.z)) for p in self.towns),default=200)
        if d<54:return h
        # Flare a constrained masonry mouth gradually into a floodplain.
        flare=1. if local<5 else jt.smooth((d-55)/21)
        weight=jt.smooth((.42+9.58*flare-edge)/(1.45+8.55*flare))
        # The bed is independent of the upper road. A vertex on the
        # shoulder belongs to the same bed on both sides of a deck edge.
        if wild.track(x,z)[0]<2 and d>59:
            # Continuous ramp from the road, without lifting authored
            # shelves or building a second deck across a pontoon.
            clearance=2.65 if local<5 else 3.29
            self.deck_samples[x,z]=h+(max(clearance,h)-h)*jt.smooth((10-edge)/10)
        return min(h,h+(TIDE-ww.DEPTH-h)*weight)

    def _ground(self,x,z):
        d=min((max(abs(x-p.x),abs(z-p.z)) for p in self.towns),default=200)
        level=0.
        for p,top in self.terraces:
            if max(abs(x-p.x),abs(z-p.z))==d:level=top
        if d<=50:return level
        if self.east and jt.weight(x-jt.X,z-jt.Z)==1:
            return jt.elevation(x-jt.X,z-jt.Z)
        h=self.bed(x,z,wild.track(x,z)[0])
        k=jt.smooth((d-55)/99)
        if level:
            # Cut through the non-road flank above the riverside. The
            # level precinct, the two ramps and the ring road rise together.
            bank=(wild.features(x,z)[1]-1)*24
            k+= (1-k)*jt.smooth((d-59)/14)*(1-jt.smooth(bank/26))*jt.smooth((wild.track(x,z)[0]-3)/9)
        h=level*(1-k)+h*k
        for s,base in self.fields:
            if max(abs(x-s.x),abs(z-s.z))>144:continue
            u,v=s.local(x,z)
            gap=max(0,abs(u)-38,abs(v)-(32 if s.kind=='cliff' or s in self.bastions else 15))
            if gap>=78:continue
            k=gap/78
            if s.kind=='cliff':
                # Leave the uphill and downhill exits level with the trail.
                base+=min(1,max(0,(abs(u)-9)/8))*max(0,min(1,(abs(v)-5)/7))*min(1,max(0,(34-abs(u))/6))*1.15
            blend=k*k*(3-2*k)
            if s in self.bastions:
                # Leave the raised gate, its turning apron, the access lane
                # and the ruined artillery positions intact. Two eroded
                # ditches force a return to the bridgehead across open turf.
                key=self.bastions[s]
                if key in liao.qianshan.KEYS or key in bl.KEYS or key in xf.KEYS:
                    # Bank up the cut on either side, keeping the lower
                    # carriageway and all four landings free of the parapet.
                    toe=jt.smooth((abs(u)-7)/10)*jt.smooth((40-abs(u))/12)
                    verge=jt.smooth((wild.track(x,z)[0]-3)/10)
                    if s.kind=='pass':
                        base+=toe*verge*max(0,1-((abs(v)-19)/14)**2)*(11 if v>0 else 7)
                    elif s.kind=='gallery':
                        # Keep one dry turning apron from the lower lane to
                        # the upper landing, opposite the impounded water.
                        if u<=0 or v>=0:
                            base-=toe*verge*jt.smooth((abs(v)-6)/12)*(base+2.7)
                    else:base+=toe*verge*max(0,1-((v+23)/17)**2)*5.7
                elif key==liao.haizhou.ROAD:
                    # Shallow mill impoundment, then a high granary terrace
                    # and earth backing the old brickwork of the outer gate.
                    skirt=jt.smooth((wild.track(x,z)[0]-3)/9)*jt.smooth((40-abs(u))/10)
                    if s.kind=='gallery':
                        base-=skirt*jt.smooth((abs(v)-7)/10)*(base+2.7)
                    else:
                        guard=jt.smooth((abs(u)-7)/11)
                        crest=max(0,1-((v-(17 if s.kind=='pass' else -19))/13)**2)
                        base+=skirt*guard*crest*(8 if s.kind=='pass' else 4.3)
                elif key in liao.youtun.KEYS:
                    # Salt ditches and the wet flanks below the reed walk.
                    mask=jt.smooth((wild.track(x,z)[0]-3)/7)*jt.smooth((36-abs(u))/8)
                    if s.kind=='gallery':
                        base-=mask*jt.smooth((abs(v)-6)/9)*(base+2.2)
                    else:
                        base+=mask*jt.smooth((abs(u)-8)/10)*max(0,1-((v-21)/10)**2)*5.4
                elif key in liao.yizhou.KEYS:
                    # One side of the curtain has a ditch, the other an
                    # earthen traverse. Keep a level turn behind the wall.
                    skirt=jt.smooth((abs(u)-10)/8)*jt.smooth((41-abs(u))/14)
                    crest=max(0,1-((v-22)/12)**2)
                    moat=max(0,1-((v+25)/7)**2)
                    base+=skirt*(crest*(9 if key==liao.yizhou.FOREST else 5)-moat*3.6)*jt.smooth((wild.track(x,z)[0]-4)/9)
                elif key in liao.yalu.KEYS:
                    # Rock abutments on the watershed, broken earth defences
                    # at the outer barrier. Do not steepen either approach.
                    ramp=jt.smooth((wild.track(x,z)[0]-3)/11)
                    flank=jt.smooth((abs(u)-9)/19)*jt.smooth((58-abs(u))/19)
                    if key==liao.yalu.PASS:
                        # A cut bench from the lower lane to both stair feet.
                        base+=16*flank*jt.smooth((abs(v)-(14 if v<0 else 6))/14)*ramp
                    else:
                        base+=6*flank*max(0,1-((v-19)/13)**2)*ramp
                elif key in liao.south.KEYS:
                    # Earth bastions flank the broken wall. Ramp and lane
                    # remain clear. The warehouse yard is level for carts.
                    if key==liao.south.FU:
                        rampart=jt.smooth((abs(u)-8)/8)*jt.smooth((37-abs(u))/10)
                        base+=rampart*max(0,1-((v+23)/10)**2)*5.6
                    if key==liao.south.JIN:
                        base+=jt.smooth((abs(u)-37)/16)*jt.smooth((68-abs(u))/14)*8*jt.smooth((wild.track(x,z)[0]-3)/10)
                elif key==liao.north.SOUTH:
                    hollow=jt.smooth((abs(u)-7)/6)*(1-jt.smooth((abs(u)-31)/10))
                    cut=max(0,1-((v+26+.05*abs(u))/6.4)**2)
                    base-=hollow*cut*3.8*jt.smooth((wild.track(x,z)[0]-3)/6)
                else:
                    bank=jt.smooth((u-9)/11)*(1-jt.smooth((u-26)/19))
                    base+=bank*max(0,1-((v+17)/15)**2)*4.7*jt.smooth((wild.track(x,z)[0]-3)/9)
            if s in self.gorges:
                # The two shoulders meet the elevated crossing. Keep both
                # ramp toes, the lower passage and its turning space level.
                bench=14 if s in self.east_passes and s.kind=='gallery' and v<0 else 5
                cut=jt.smooth((abs(u)-6)/10)*jt.smooth((abs(v)-bench)/11)
                cut*=1-jt.smooth((abs(u)-24)/29)
                cut*=1-jt.smooth((abs(v)-17)/31)
                height=14.6 if s.kind=='cliff' else 10.7
                if cut:
                    base+=cut*height*jt.smooth((wild.track(x,z)[0]-3)/10)
                bank=(wild.features(x,z)[1]-1)*24
                if bank<10 and s not in self.qian_cuts:
                    blend+=(1-blend)*(1-jt.smooth((bank+1)/11))*jt.smooth((abs(u)-35)/8)
            h=base+(h-base)*blend
        if 25392<x<25530 and -28980<z<-28923:h=liao.youtun.ferry_height(x,z,h)
        if 17330<x<17495 and -25805<z<-25645:
            h=liao.youtun.ferry_height(x,z,h,xf.axes()[xf.RIVER],xf.PONTOON,28)
        if 22920<x<22990 and -29370<z<-29260:
            h=liao.youtun.ferry_height(x,z,h,bl.axes()[bl.BRIDGE],bl.PONTOON)
        for a,b,level in self.pads:
            d=max(abs(x-a)-7,abs(z-b)-5.5)
            if d<5:
                k=max(0,d/5)
                h+=(level-h)*(1-k*k*(3-2*k))*jt.smooth((wild.track(x,z)[0]-2.8)/3)
        if self.port:
            u,v=x-self.port.x,z-self.port.z
            a,b,c,e=liao.south.DECK
            rise=max(0,a-u,u-b,c-v,v-e)
            if rise<8 and (rise==0 or island((x,z))>=0):
                h=.46+(h-.46)*jt.smooth(rise/8)
        if self.east and jt.local(x,z):
            u,v=x-jt.X,z-jt.Z
            h+=(jt.elevation(u,v)-h)*jt.weight(u,v)
        return h

    def biome(self,x,z):
        lon,lat=geo(x,z)
        if lon<105.5 and lat>35.3: return 0xb89861,'steppe'
        if lat>39.6 and lon>119.5: return 0x79806a,'pine'
        if lat>34.5: return 0x998a50,'maple'
        if lat<26.5: return 0x567d46,'green'
        return 0x778b47,'green'

    def visual(self,points,color,mat):
        if mat in textiles.MATERIALS:
            battle=0
            if mat in (textiles.FLAG,textiles.STANDARD):
                x,_,z=points[0]
                for town in self.towns:
                    if max(abs(x-town.x),abs(z-town.z))<52:
                        battle=siege.intensity(town.name,x-town.x,z-town.z)
                        break
            textiles.emit(self.mesh,points,color,mat,battle)
            return
        c=packed(color,mat)
        if mat==BLADE or mat==HALF_BLADE:
            # Two three-bit channels store along/across local coordinates.
            # The silhouette and material wind share the same stem at u=0.
            # A nonzero across-coordinate at the root tags a shoot. Its
            # three positions remain an ordinary, drawable tapered spine.
            if mat==BLADE and len(points)==3:uv=((0,1+(color&1)),(3,7),(7,0))
            elif mat==BLADE:uv=((0,0),(3,7),(7,0),(3,7))
            elif len(points)==4:uv=((0,0),(2,7),(5,5),(4,0))
            else:uv=((5,5),(7,0),(4,0))
            vs=[PACK(*p,(c&~0x707)|u|(v<<8)) for p,(u,v) in zip(points,uv,strict=True)]
        else:vs=[PACK(*p,c) for p in points]
        for i in range(2,len(vs)):
            self.mesh.extend(vs[0]+vs[i-1]+vs[i])

    def ground_paint(self,x,z):
        # Shared vertices are keyed in world space. Never copy a face's
        # category to its four corners: the adjacent face may have another one.
        gap=wild.track(x,z)[0]
        weight=0.
        if self.east and jt.local(x,z):
            u,v=x-jt.X,z-jt.Z
            weight=jt.weight(u,v)
            if weight>0:
                d,_,i=jt.road(u,v)
                road=d-jt.width(i)
                # The valley road starts at the Beijing ring and rejoins
                # the ordinary road network on the Tongzhou side.
                if weight>=1:return 9,0,0,road
                gap=min(gap,road)*(1-weight)+road*weight
        for p in self.towns:
            u,v=abs(x-p.x),abs(z-p.z)
            radius=max(u,v)
            if 23<=radius<=62 and apron(p,x-p.x,z-p.z):
                mat=26 if p.kind=='capital' else 29 if p.kind=='jin' else 27
                return mat,0,siege.intensity(p.name,x-p.x,z-p.z),max(0,gap)
            if radius>=47:continue
            # An axis joining two places may pass through a town's lawn.
            # Keep that part of the track invisible inside the enclosure.
            gap=max(gap,46-radius)
            # Carry the paving of the east gate street past the wing hall
            # to the foot of the stairs so the through lane reads as a path.
            if p.kind=='capital' and 22<=x-p.x<=32 and 8<=z-p.z<=17:
                return 26,0,0,gap
            # A town never blends a second biome. Its three coverage bits
            # can carry the local intensity of fighting without masking RGB.
            damage=siege.intensity(p.name,x-p.x,z-p.z)
            if p.kind=='fort' and p.name not in liao.ALL_TOWNS:
                return (27 if paved(plan(p),x-p.x,z-p.z) else 28),0,damage,gap
            if p.kind in ('fort','jin') and u>4 and v>3:
                return (28 if p.kind=='fort' else 29),0,damage,gap
            if p.kind not in ('capital','fort','jin'):
                if paved(plan(p),x-p.x,z-p.z):return 27,0,damage,gap
                break
            if min(u,v)<5 or abs(v-6)<4 or v<30 and u<25:
                return (26 if p.kind=='capital' else 27),0,damage,gap
            break
        for a,b,kind in self.garrisons:
            if kind not in YARD_MODELS or abs(x-a)>18 or abs(z-b)>18:continue
            dx,dz=abs(x-a),abs(z-b)
            gap=min(gap,((dx*.87)**2+dz*dz)**.5-9.4)
            if kind in FARM_MODELS:gap=min(gap,max(dx-1.66,dz-15))
        mat,other,mix=cover(x,z)
        if weight>0:return mat,9,round(weight*7),gap
        if 23000<x<26400 and -29700<z<-28400:
            flood=jt.smooth((liao.youtun.profile(x,z)[0]-.08)/.4)
            if flood>0:
                layer=liao.youtun.palette(x,z)
                if flood>=1:return layer,0,0,gap
                return mat,layer,round(flood*7),gap
        return mat,other,mix,gap

    def valley_face(self,pts):
        vs=[]
        for x,y,z in pts:
            key=x,z,y
            if key in self.valley_vertices:
                vs.append(self.valley_vertices[key])
                continue
            mat,other,mix,gap=self.ground_paint(x,z)
            # Road edge and two normal components, interpolated at pixel scale.
            r=max(0,min(255,round(gap*18+100)))
            h=self.heights
            dx=h.get((x+2,z),y)-h.get((x-2,z),y)
            dz=h.get((x,z+2),y)-h.get((x,z-2),y)
            scale=127/(16+dx*dx+dz*dz)**.5
            g,b=128-round(dx*scale),128-round(dz*scale)
            # Wet fords take precedence over region feathering.
            if 10<=mat<26 and TIDE<y<2 and 27600<x<28100 and -27800<z<-27000:
                wet=liao.qianshan.ford_wetness(x,z)
                if wet:other,mix=0,wet
            if 26<=mat<=29:
                bits=paint_bits(mat,0,0,r,g,b)|(mix<<29)
            else:
                bits=paint_bits(mat,other,mix,r,g,b)
            # On very shallow banks the bed can run within a depth sample
            # of the water over entire triangles. Keep the wet/dry sign at
            # every shared vertex. Picking and navigation retain the raw Y.
            render_y=y
            if abs(y-TIDE)<.025:
                render_y=TIDE+(-.025 if y<TIDE else .025)
            vertex=PACK(x,render_y,z,bits)
            self.valley_vertices[key]=vertex
            vs.append(vertex)
        a,b,c,d=vs
        self.face_offsets[pts[0][0],pts[0][2]]=len(self.mesh)
        self.mesh.extend(a+b+c+a+c+d)

    def walk(self,pts):
        v,t=self.nav
        n=len(v)//3
        for p in pts: v.extend(p)
        t.extend((n,n+1,n+2,n,n+2,n+3))
        a,b,c,d=(NAV(*p) for p in pts)
        self.pick.extend(a+b+c+a+c+d)

    def add(self,m,x=0,z=0,base=0.):
        left,right=self.cx-x-104,self.cx-x+104
        near,far=self.cz-z-104,self.cz-z+104
        for pts,c,mat in m.faces:
            # Keep the model footprint independent from the rendering LOD.
            # Ground ends at 104 units. Don't stream small furnishings from
            # another city outside the visible terrain into this draw buffer.
            u,_,v=pts[0]
            dx,dz=u+x-self.cx,v+z-self.cz
            extent=max(abs(dx),abs(dz))
            if extent>104:
                if (u<left and all(p[0]<left for p in pts) or
                    u>right and all(p[0]>right for p in pts) or
                    v<near and all(p[2]<near for p in pts) or
                    v>far and all(p[2]>far for p in pts)):
                    continue
            if extent>68 and mat in (POTTERY,PATINA):continue
            if mat==BLADE:
                # Thin whole simple leaves only. Fully modelled ridges and all
                # stems remain connected. The world-space sample stays stable
                # across neighbouring patches, with a full-density inner ring.
                dist2=dx*dx+dz*dz
                if dist2>36**2:
                    a,h,b=pts[2]
                    key=(int((a+x)*113)*73856093 ^ int(h*113)*19349663 ^
                         int((b+z)*113)*83492791)&1023
                    if key<min(752,(dist2-36**2)*.15):continue
            self.visual([(u+x,h+base,v+z) for u,h,v in pts],c,mat)
        for a,b,c,d in m.blocks:
            a+=x
            b+=z
            c+=x
            d+=z
            self.solids.append(MeshFootprint([(a,b),(c,b),(c,d),(a,d)]))
            clearance.box(self.blocked,a,b,c,d)

    def crossing(self,s,base):
        if isinstance(s,CityWall):
            m=walkway(s.kind,s.style,s.town)
            self.add(m,s.cx,s.cz,base)
            for ps in m.deck:
                pts=[(s.cx+u,base+h,s.cz+v) for u,h,v in ps]
                if any(max(abs(x-self.cx),abs(z-self.cz))<=RADIUS for x,_,z in pts):
                    self.walk(pts)
            for i,j in s.ground_mask():
                self.blocked[s.cx+i,s.cz+j]=clearance.FULL
            for stair in s.stairs:
                for a,b,c,d in stair.rail_bases():
                    clearance.box(self.blocked,s.cx+a,s.cz+b,s.cx+c,s.cz+d)
            return
        style=None
        if s.field:
            edge=wild.track(s.x,s.z)[1]
            style=liao.crossing(edge[6],s.kind,s) if edge else None
        m=walkway(s.kind,style)
        def world(u,h,v):
            x,z=s.point(u,v)
            return x,h+base,z
        # Town models already contain their locally styled bridge faces.
        if s.kind!='bridge':
            for pts,c,mat in m.faces:
                self.visual([world(*p) for p in pts],c,mat)
        for ps in m.deck:
            pts=[world(*p) for p in ps]
            if max(abs(pts[0][0]-self.cx),abs(pts[0][2]-self.cz))<=RADIUS+1:
                self.walk(pts)
        # The rocks at a cliff crossing obstruct both picking and movement.
        for a,b,c,d in m.blocks:
            self.solids.append(MeshFootprint([s.point(u,v) for u,v in ((a,b),(c,b),(c,d),(a,d))]))
            clearance.angled(self.blocked,s,a,b,c,d)
        for rect in s.ground_boxes():
            clearance.angled(self.blocked,s,*rect)

    def terrain(self,x,z):
        # Sample at cell centres to make roads, river crossings and coastlines
        # independent of the loaded patch. Water is impassable except at causeways.
        if self.port:
            u,v=x-self.port.x,z-self.port.z
            a,b,c,e=liao.south.DECK
            if a<=u<=b and c<=v<=e:return 0x956038,3,True
        if (self.border and island((x,z))<0) or (not self.border and not self.inland):
            return WATER,4,False
        # Ground paint is sampled at shared vertices, separately from the
        # centre test for navigability. 10 denotes the height-field path.
        return 0,10,True

    def roadside(self):
        self.stations=[]
        self.garrisons=[]
        for marker in cells(milestones(),self.cx,self.cz,124):
            if marker.road==jt.KEY:continue
            x,z=marker.x,marker.z
            if ww.margin(x,z)<3:continue
            self.stations.append((x,z))
            if marker.kind in liao_art.KINDS or marker.kind in YARD_MODELS and marker.kind!='路木':
                self.garrisons.append((x,z,marker.kind))
            # River boats are now on the adjoining open cut, not on
            # a rectangular water decal laid on a loading platform.
            model=monument('转运栈' if marker.kind=='河舟' else marker.kind,marker.quarter)
            base=self.ground(x,z)+.19
            # A plinth under an entire landmark used to seal the lanes
            # between gateposts, the approach to a shrine and open verandas.
            # Only custom compounds have a closed, continuous site boundary.
            compound=marker.kind in YARD_MODELS or marker.kind in liao_art.KINDS
            flush=not compound or (marker.kind in YARD_MODELS and marker.kind not in FORT_MODELS and marker.kind!='路木')
            m=Mesh()
            m.faces=[([(a,h+base-(.18 if flush else 0),b) for a,h,b in pts],c,t) for pts,c,t in model.faces]
            m.blocks.extend(model.blocks)
            if marker.kind not in ('碑','断碑','旗标','路木'):
                self.pads.append((x,z,base-.19))
                if marker.kind in YARD_MODELS:
                    # Irregular earthen surround and a stone retaining course
                    # on hill sites. Leave the doors and windows facing south.
                    fort=marker.kind in FORT_MODELS
                    m.box(0,base-8,0,13.46,7.92 if fort else 7.76,9.94,0x77644b if fort else 0x876139,1 if fort else 5)
                    if fort:m.box(0,base-.21,0,13.78,.21,10.16,0x8e744f,1)
                elif marker.kind in liao_art.KINDS:
                    # Earthworks and timber stages, leaving masonry for the
                    # fortified structures. The boat rests in a cut-out berth.
                    stage=marker.kind in ('转运栈','木闸','河舟','搁浅船')
                    masonry=marker.kind in ('旧鼓楼','砖墩','白塔','八角台','炮城')
                    m.box(0,base-6,0,14,5.97,10.5,STONE if masonry else 0x856444,1 if masonry else 0)
                    floor=0x756248 if stage else STONE if masonry else 0x957a50
                    if stage or masonry:
                        m.box(0,base-.07,0,14.08,.08,10.58,floor,3 if stage else 1)
                    else:
                        burnt=marker.kind in ('焦营','残墩','弃车')
                        m.round(0,base-.22,0,7.42,.22,0x514439 if burnt else floor,6.94,12,.74)
                        if burnt:
                            for dx,dz in [(-3,-1),(0,2),(3,-2)]:
                                m.round(dx,base,dz,3.03,.065,0x41372c,2.8,9,.63)
                    if marker.kind in ('木闸','搁浅船'):
                        m.box(0,base,0,13.1,.08,7,WATER,4)
                        for sign in (-1,1):
                            for a in (-6,0,6):m.round(a,base,sign*4,.28,1.05,liao_art.PINE,.24)
                if compound:
                    m.block(0,0,14,10.5)
                    m.boundary(0,base-.1,0,14,10.5,stone=marker.kind in FORT_MODELS,
                               reed=marker.kind in FARM_MODELS)
                else:
                    # Support individual foundations on the downhill edge.
                    # The gaps use the graded ground, including under arches.
                    for a,b,c,d in model.blocks:
                        # Graded terrain ends at base-.19. Keep the support
                        # beneath it. Recess the sides too, so the brick
                        # base of a stele can overlap it on a slope.
                        w,l=c-a,d-b
                        m.box((a+c)/2,base-6,(b+d)/2,w-min(.064,w*.1),
                              5.774,l-min(.064,l*.1),STONE,1)
            self.add(m,x,z)

    def country(self):
        m=Mesh()
        for i in range((self.cx-104)//12,(self.cx+104)//12+1):
            for j in range((self.cz-104)//12,(self.cz+104)//12+1):
                rng=Random((i*73856093)^(j*19349663))
                x,z=i*12+rng.randrange(10),j*12+rng.randrange(10)
                if abs(x-vistas.MINE[0])<9 and abs(z-vistas.MINE[1]+4)<7:continue
                if self.east and jt.local(x,z) and jt.weight(x-jt.X,z-jt.Z)>.01:continue
                if any(max(abs(x-p.x),abs(z-p.z))<48 or apron(p,x-p.x,z-p.z) for p in self.towns):continue
                if any(max(abs(x-a),abs(z-b))<9 for a,b in self.stations):continue
                if any(abs(s.local(x,z)[0])<41 and abs(s.local(x,z)[1])<(
                        17 if s in self.gorges and z<s.z else 34) for s,_ in self.fields):continue
                gap=wild.track(x,z)[0]
                if gap<3.6 or not self.terrain(x,z)[2]: continue
                h=self.ground(x,z)
                if h<TIDE+.42:continue
                k=wild.terrain(x,z)
                # Only a post inside the locality may change the random stream.
                # Distant camps enter and leave the active patch during a step.
                if self.garrisons and gap>5.5:
                    d,kind=min(((x-a)**2+(z-b)**2,kind) for a,b,kind in self.garrisons)
                    if d<34**2 and rng.random()<.62 and h>.34 and not (
                            kind in YARD_MODELS and wild.CLEARINGS.get((x//32,z//32)) and
                            any((x-a)**2+(z-b)**2<50**2 for a,b,_ in wild.CLEARINGS[x//32,z//32])):
                        props=ja.yard(kind,rng.randrange(3)) if kind in YARD_MODELS else liao_art.satellite(kind,rng)
                        if props:
                            corners=[self.ground(x+a,z+b) for a in (-3,3) for b in (-2,2)]
                            if max(corners)-min(corners)<1.54 and min(corners)>TIDE:
                                base=max(corners+[h])+.03
                                m.box(x,base-2,z,6.05,2,4.7,0x836345,5)
                                m.faces.extend(([(u+x,y+base,v+z) for u,y,v in pts],color,mat)
                                               for pts,color,mat in props.faces)
                                m.block(x,z,6.05,4.7)
                                m.boundary(x,base,z,6.05,4.7,reed=True)
                                continue
                biome=('pine' if k in '松岭塞' else 'steppe' if k=='沙' else
                       'green' if k in '海堤圩峰茶梯' else 'maple')
                north,wood,_=liao.north.profile(x,z) if 28000<x<30300 and -33800<z<-31200 else (0,0,0)
                south,spine,_=liao.south.profile(x,z) if 22800<x<27900 and -29900<z<-22500 else (0,0,0)
                belt,canopy,_=liao.yalu.profile(x,z) if 27800<x<31500 and -30200<z<-26200 else (0,0,0)
                west,woods,_=liao.yizhou.profile(x,z) if 22300<x<24800 and -31400<z<-29500 else (0,0,0)
                field,rise,_=liao.haizhou.profile(x,z) if 25950<x<26900 and -29200<z<-28200 else (0,0,0)
                ridge,grove,_=liao.qianshan.profile(x,z) if 26500<x<30100 and -29100<z<-26500 else (0,0,0)
                northern=bl.profile(x,z)[0] if (21500<x<23400 and -29850<z<-27600 or 11200<x<13900 and -28650<z<-25600) else 0
                yanshan=xf.profile(x,z)[0] if 15720<x<18010 and -27950<z<-25140 else 0
                if yanshan>.35:
                    bank=wild.features(x,z)[1]
                    if bank<1.47:
                        if h>1.1 and gap>5.7 and (i+2*j)%5==0:hz.willow(m,x,h,z,1.02,i*3+j)
                        else:ya.bank_growth(m,x,h,z,rng,bank<1.14)
                    elif -27230<z<-26580 and gap>5.6 and h<24 and rng.random()<.65:
                        xa.chestnut(m,x,h,z,rng.uniform(.83,1.26),rng.random()*6.28)
                        m.block(x,z,1.14,1.14)
                    elif h>8 and gap>5 and rng.random()<.78:
                        ya.pine(m,x,h,z,rng.uniform(.84,1.21),i*31+j)
                    elif h<5 and z>-26580:self.alluvium(m,x,h,z,gap,rng)
                    else:self.woodland(m,x,h,z,gap,rng)
                elif northern>.36:
                    if 22920<x<22990 and -29370<z<-29260 and liao.youtun.under_deck(x,z,bl.axes()[bl.BRIDGE],bl.PONTOON):continue
                    bank=wild.features(x,z)[1]
                    if bank<1.44:
                        if gap>5.7 and i%4==1 and h>1.25:hz.willow(m,x,h,z,.93,i*31+j)
                        else:ya.bank_growth(m,x,h,z,rng,bank<1.14)
                    elif x>22400 and z<-28810 and z>-29184 and gap>6 and rng.random()<.63:
                        port.orchard(m,x,h,z,rng.uniform(.83,1.27),False)
                        m.block(x,z,1.07,1.07)
                    elif h>8 and gap>5.4 and rng.random()<.79:
                        ya.pine(m,x,h,z,rng.uniform(.85,1.23),i*17+j)
                    elif h<5.4 and x<12810:self.alluvium(m,x,h,z,gap,rng)
                    else:self.woodland(m,x,h,z,gap,rng)
                elif ridge>.24:
                    bank=wild.features(x,z)[1]
                    if grove>.57 and gap>5.2 and h>3.3 and not any(
                            (x-a)**2+(z-b)**2<28**2 for a,b,_ in wild.CLEARINGS.get((x//32,z//32),())):
                        # Keep neighbouring trunks in one strip of root cells.
                        # Staggered gaps between every trunk can exhaust the
                        # Recast layer region IDs on a broken hillside.
                        dx,dz=(3,0) if (i^j)&1 else (0,3)
                        for u,v in ((x,z),(x+dx,z+dz),(x-dx,z-dz)):
                            if (u,v)!=(x,z) and rng.random()>.64:continue
                            if wild.track(u,v)[0]<5 or any(max(abs(u-a),abs(v-b))<10 for a,b in self.stations):continue
                            if any(abs(s.local(u,v)[0])<40 and abs(s.local(u,v)[1])<32 for s,_ in self.fields):continue
                            y=self.ground(u,v)
                            if y<2.9:continue
                            if y>15 or x<27850 and rng.random()<.7:
                                ya.pine(m,u,y,v,rng.uniform(.77,1.29),int(u+v))
                            else:qs.oak(m,u,y,v,rng.uniform(.76,1.18),int(u-v))
                    elif bank<1.51 or h<2.38:
                        if gap>5.6 and i%3 and rng.random()<.2:hz.willow(m,x,h,z,rng.uniform(.78,1.12),i*27+j)
                        else:ya.bank_growth(m,x,h,z,rng,bank<1.17)
                    elif k=='原' or h<6 and bank>1.91:self.alluvium(m,x,h,z,gap,rng)
                    elif gap>5.8 and x<27400 and rng.random()<.57:
                        port.orchard(m,x,h,z,rng.uniform(.87,1.29),x<27140)
                        m.block(x,z,1.07,1.07)
                    else:self.woodland(m,x,h,z,gap,rng)
                elif field>.28:
                    if wild.features(x,z)[1]<1.56 or h<2.15:
                        if gap>5 and rng.random()<.24:hz.willow(m,x,h,z,rng.uniform(.71,1.21),i*27+j)
                        else:yt.marsh(m,x,h,z,rng,self.ground,False)
                    elif h>12 and rise>.72:
                        if gap>5 and rng.random()<.38:
                            port.orchard(m,x,h,z,rng.uniform(.74,1.16),False)
                            m.block(x,z,1.07,1.07)
                        else:self.woodland(m,x,h,z,gap,rng)
                    else:self.alluvium(m,x,h,z,gap,rng)
                elif 23000<x<26400 and -29700<z<-28400 and liao.youtun.profile(x,z)[0]>.28:
                    ground=liao.youtun.palette(x,z)
                    bank=wild.features(x,z)[1]
                    if ground==23 and bank>1.39:
                        if x<23700 and h>8:self.woodland(m,x,h,z,gap,rng)
                        else:self.alluvium(m,x,h,z,gap,rng)
                    elif ground==24:
                        if z>-29042 and rng.random()<.64:yt.marsh(m,x,h,z,rng,self.ground,True)
                        elif bank<1.43:yt.marsh(m,x,h,z,rng,self.ground,False)
                        else:yi.pasture(m,x,h,z,rng,False)
                    elif bank<1.94 or (ground==25 and rng.random()<.78):
                        yt.marsh(m,x,h,z,rng,self.ground,False)
                    elif gap>6 and rng.random()<.18:ja.grove(m,x,h,z,rng,.84,True)
                    else:yi.pasture(m,x,h,z,rng,False)
                elif west>.28:
                    wet=wild.features(x,z)[1]<1.47
                    if wet:yi.pasture(m,x,h,z,rng,True)
                    elif woods>.49 and gap>5 and rng.random()<.51 and not any(
                            (x-a)**2+(z-b)**2<31**2 for a,b,_ in wild.CLEARINGS.get((x//32,z//32),())):
                        yi.pine(m,x,h,z,rng.uniform(.74,1.34),i*13+j)
                    elif woods>.4 or h>12:self.woodland(m,x,h,z,gap,rng)
                    elif k=='原' and z>-29760:self.alluvium(m,x,h,z,gap,rng)
                    elif rng.random()<.79:yi.pasture(m,x,h,z,rng,False)
                    else:ja.grove(m,x,h,z,rng,rng.uniform(.63,1.12),True)
                elif belt>.3:
                    if h<3.2 and wild.features(x,z)[1]<1.87:
                        ya.bank_growth(m,x,h,z,rng,rng.random()<.71)
                    elif canopy>.51 and rng.random()<.59 and gap>5.2 and not any(
                            (x-a)**2+(z-b)**2<34**2 for a,b,_ in wild.CLEARINGS.get((x//32,z//32),())):
                        ya.pine(m,x,h,z,rng.uniform(.78,1.31),i*31+j)
                    elif canopy<.3:
                        if h<6 and rng.random()<.66:ya.bank_growth(m,x,h,z,rng,h<3.1)
                        else:self.woodland(m,x,h,z,gap,rng)
                    else:self.woodland(m,x,h,z,gap,rng)
                elif self.peninsula and self.border and distance(x,z,self.border)<59:
                    port.strand(m,x,h,z,gap,rng,distance(x,z,self.border)<18)
                elif south>.38 and (k in '梯茶' or k=='林' and spine>.38) and gap>5:
                    port.orchard(m,x,h,z,rng.uniform(.87,1.32),k=='梯' or rng.random()<.55)
                    m.block(x,z,1.07,1.07)
                elif south>.36 and k in '峰岭松' and h>4:
                    self.woodland(m,x,h,z,gap,rng)
                elif south>.54 and k=='原':
                    self.alluvium(m,x,h,z,gap,rng)
                elif north>.34:
                    if wood>.54 or h>13.5:
                        self.woodland(m,x,h,z,gap,rng)
                    else:self.alluvium(m,x,h,z,gap,rng)
                elif 28540<x<32100 and -31900<z<-30700:
                    # More openings by the lower Hun, increasingly continuous
                    # forest behind Fushun. Group sockets are stable in world
                    # space, with a clear roadside and sightline into each yard.
                    self.woodland(m,x,h,z,gap,rng)
                elif k in '海堤圩' and 0<h<2.2 and wild.features(x,z)[1]<1.32:
                    # Reeds and seed heads pick out the low, wet margin.
                    for j_ in range(14):
                        u,v=x+rng.uniform(-2,2),z+rng.uniform(-2,2)
                        y=self.ground(u,v)
                        stalk=rng.uniform(.75,1.9)
                        if y<TIDE-.38:continue
                        m.tuft(u,y-.19,v,.198,stalk,0x849346)
                        if j_%2:m.round(u,y+stalk-.24,v,.09,.48,0xd6be7b,.04,4)
                elif k=='茶' and rng.random()<.5:
                    for row in (-1,1):
                        for t in range(-2,3):
                            u,v=x+t*1.32,z+row*1.15
                            m.tuft(u,self.ground(u,v)-.12,v,.94,1.24,0x355c31)
                elif k=='沙' and rng.random()<.68:
                    for t in range(8):
                        u,v=x+rng.uniform(-2,2),z+rng.uniform(-2,2)
                        m.round(u,self.ground(u,v)-.08,v,.42,rng.uniform(.33,.82),0x96804b,.14,5)
                elif rng.random()<.25 or biome=='steppe':
                    m.stone(x,h-1,z,2.4,rng.uniform(1.8,4.2),rng.choice([0x776958,0x948871,0x655f52]),.79)
                    m.block(x,z,4,4)
                elif rng.random()<.64:
                    m.tree(x,h,z,rng.uniform(.76,1.74),biome,rng,woodland=True)
                else:
                    for k in range(12):
                        u,v=x+rng.uniform(-3,3),z+rng.uniform(-3,3)
                        m.tuft(u,self.ground(u,v)-.16,v,.42,rng.uniform(.65,1.24),0x98a153)
        # Small groves on the ridges flanking each cut. Avoid the full
        # envelope of the ramp, the lower path and the stockade yards.
        for span in sorted(self.east_passes,key=lambda s:s.x):
            for u,v in ((17,21),(-21,18),(23,17),(-16,22),(18,-25),(-23,-24)):
                x,z=span.point(u,v)
                if max(abs(x-self.cx),abs(z-self.cz))>110 or wild.track(x,z)[0]<9:continue
                if any(max(abs(x-a),abs(z-b))<10 for a,b in self.stations):continue
                h=self.ground(x,z)
                if h>3:
                    tree=yi.pine if span.x<25000 else ya.pine
                    tree(m,x,h,z,.74+abs(u)*.014,u+v)
        self.add(m)

    def alluvium(self,m,x,h,z,gap,rng):
        # Stubble, planted rows, meadow and river reeds share one sloping
        # floodplain. Scatter groups stop short of the road and the yards.
        wet=wild.features(x,z)[1]<1.55
        a,b=x//12,z//12
        if not wet and (a//4+2*(b//5))%5 in (0,2,3) and gap>5:
            # Use one sowing grid across neighbouring cells, with a margin
            # between plots. Clip stems to the contours, walls and tracks.
            for i in range(8):
                if i==0 and a%4==0:continue
                for j in range(10):
                    if j<2 and b%5==0:continue
                    u,v=a*12+i*1.5+.45,b*12+j*1.2+.65
                    if wild.track(u,v)[0]<2.3:continue
                    if any(abs(u-p)<7.5 and abs(v-q)<6 for p,q in self.stations):continue
                    if any(max(abs(u-p.x),abs(v-p.z))<48 for p in self.towns):continue
                    y=self.ground(u,v)
                    if y<.13 or abs(y-h)>2.04:continue
                    nb.harvest(m,u,y-.07,v,1.44+.39*rng.random(),i*j+x)
            return
        if not wet and rng.random()<.16:
            ja.grove(m,x,h,z,rng,rng.uniform(.69,1.1),True)
            return
        for i in range(13 if wet else 8):
            u,v=x+rng.uniform(-2.52,2.52),z+rng.uniform(-2.52,2.52)
            y=self.ground(u,v)
            if y<TIDE-.45:continue
            length=rng.uniform(1.19,2.41) if wet else rng.uniform(.4,1.08)
            m.tuft(u,y-.2,v,.14 if wet else .27,length,0x818c41 if wet else 0xb4a156)
            if wet and i%2:m.round(u,y+length-.29,v,.086,.41,0xd2b669,.05,4)

    def woodland(self,m,x,h,z,gap,rng):
        wet=wild.features(x,z)[1]<1.53
        open_bank=wet or (x<29500 and h<6)
        roll=rng.random()
        if any((x-a)**2+(z-b)**2<36**2 for a,b,_ in wild.CLEARINGS.get((x//32,z//32),())):
            if roll<.65:return
            open_bank=True
        if roll<(.45 if open_bank else .12):
            for i in range(7):
                u,v=x+rng.uniform(-2.23,2.23),z+rng.uniform(-2.23,2.23)
                y=self.ground(u,v)
                if y<-.68:continue
                m.tuft(u,y-.18,v,.24 if wet else .48,rng.uniform(.51,1.53),
                        rng.choice((0x91a354,0x6c853f,0xb59c4d)))
            return
        if roll>.925:
            m.stone(x,h-1.28,z,2.14,rng.uniform(1.92,3.12),0x797769,1.23)
            m.block(x,z,3.4,3.4)
            return
        size=rng.uniform(.85,1.42)*min(1,.37+gap/12)
        ja.grove(m,x,h,z,rng,size,wet)
        if open_bank:return
        for _ in range(1+(x>29500 and rng.random()<.78)):
            u,v=x+rng.randint(-5,5),z+rng.randint(-5,5)
            if (x-u)**2+(z-v)**2<11:continue
            d=wild.track(u,v)[0]
            if d<4.3 or any(max(abs(u-a),abs(v-b))<9 for a,b in self.stations):continue
            if any(max(abs(u-p.x),abs(v-p.z))<48 for p in self.towns):continue
            if any(abs(s.local(u,v)[0])<39 and abs(s.local(u,v)[1])<31 for s,_ in self.fields):continue
            y=self.ground(u,v)
            if y>.19:ja.grove(m,u,y,v,rng,rng.uniform(.64,1.24),False)

    def high_deck(self,i,j,pts):
        """Shared by the renderer and the offline air-draft check."""
        if self.deck_samples and wild.track(i+1,j+1)[0]<.51 and any(
                (a,b) in self.deck_samples for a,_,b in pts):
            top=[(a,self.deck_samples.get((a,b),h),b) for a,h,b in pts]
            if min(h for _,h,_ in top)>TIDE and not steep(tuple(h for _,h,_ in top)):
                return top

    @staticmethod
    def bank_piles(a,b):
        return (a//2+b//2)%4==0 and .6<min(ww.margin(a,b),ww.frontier(a,b))<3.6

    def trestle(self,pts):
        # One continuous top and exposed edge beams, no solid causeway.
        tone=0x92623c if (pts[0][0]+pts[0][2])%6==1 else 0x88613d
        self.visual(pts,tone,3)
        for k,(a,y,b) in enumerate(pts):
            u,h,v=pts[k-1]
            self.visual([(a,y,b),(a,y-.38,b),(u,h-.38,v),(u,h,v)],0x653f2a,3)
        # Intermediate pile bents on the two banks. Keep the fairway clear.
        a,y,b=pts[0]
        if self.bank_piles(a,b):
            for dx,dz in ((.19,0),(0,.19)):
                self.visual([(a-dx,y-.18,b-dz),(a+dx,y-.18,b+dz),
                             (a+dx,TIDE-1.3,b+dz),(a-dx,TIDE-1.3,b-dz)],0x574333,3)

    def _build(self):
        for p in self.towns:
            if max(abs(p.x-self.cx),abs(p.z-self.cz))<=148:
                self.add(town_mesh(p),p.x,p.z,liao.TERRACES.get(p.name,0.))
        for s,base in self.spans:
            if isinstance(s,CityWall):
                if max(abs(self.cx-s.cx),abs(self.cz-s.cz))<156:self.crossing(s,base)
            elif max(abs(self.cx-s.x),abs(self.cz-s.z))<148:
                self.crossing(s,base)
        self.roadside()
        self.country()
        if abs(self.cx-16344)<218 and abs(self.cz+27366)<218:
            curtain=Mesh()
            xa.wall(curtain,self.ground)
            self.add(curtain)
        if abs(self.cx-17409)<161 and abs(self.cz+25714)<161:
            bridge=Mesh()
            xa.ferry(bridge)
            self.add(bridge)
        if self.peninsula and self.border:
            boats=Mesh()
            for x,z,size,angle,rig in liao.south.boats():
                if max(abs(x-self.cx),abs(z-self.cz))<119:
                    port.hull(boats,x,TIDE,z,size,angle,rig)
            self.add(boats)
        if 30100<self.cx<31400 and -27500<self.cz<-26000:
            boats=Mesh()
            for x,z,a,kind in liao.yalu.boats():
                if max(abs(x-self.cx),abs(z-self.cz))<119:
                    ya.vessel(boats,x,TIDE,z,a,kind)
            ferry=PLACES['镇江堡']
            if max(abs(ferry.x+56-self.cx),abs(ferry.z+110-self.cz))<130:
                ya.landing(boats,ferry.x,ferry.z,TIDE)
            self.add(boats)
        if 22900<self.cx<26550 and -29820<self.cz<-28250:
            boats=Mesh()
            for x,z,size,angle,rig in liao.youtun.boats():
                if max(abs(x-self.cx),abs(z-self.cz))<126:port.hull(boats,x,TIDE,z,size,angle,rig)
            if abs(self.cx-25455)<166 and abs(self.cz+28950)<136:yt.pontoon(boats)
            self.add(boats)
        if abs(self.cx-22956)<158 and abs(self.cz+29309)<158:
            bridge=Mesh()
            yt.pontoon(bridge,bl.axes()[bl.BRIDGE],bl.PONTOON,yt.VERMILION)
            self.add(bridge)
        if 24000<self.cx<31100 and -31300<self.cz<-26250:
            from . import landings
            for name in landings.LANDINGS:
                x,z,_=landings.spot(name)
                if max(abs(x-self.cx),abs(z-self.cz))<122:
                    m=Mesh()
                    landings.wharf(m,name)
                    self.add(m)
        if self.east:district(self)
        vistas.foundation(self)
        self.face_offsets={}
        # 2-unit terrain samples, then 0.25-unit Recast voxels. Outer rows are
        # for rendering only so approach to a streaming seam never reveals void.
        for i in range(self.cx-104,self.cx+106,2):
            for j in range(self.cz-105,self.cz+106,2):
                self.heights[i,j]=self.ground(i,j)
        for i in range(self.cx-104,self.cx+104,2):
            for j in range(self.cz-105,self.cz+105,2):
                c,mat,walkable=self.terrain(i+1,j+1)
                if not walkable: self.water.add((i,j))
                pts=[(a,self.heights[a,b],b) for a,b in ((i,j),(i,j+2),(i+2,j+2),(i+2,j))]
                if (i,j) in self.canals:
                    self.visual([(a,TIDE,b) for a,h,b in pts],WATER,4)
                    self.water.add((i,j))
                    continue
                if mat==10 and (top:=self.high_deck(i,j,pts)):
                    self.trestles.add((i,j))
                    if min(h for _,h,_ in pts)<TIDE:
                        self.visual([(a,TIDE,b) for a,_,b in pts],WATER,4)
                    if max(h for _,h,_ in pts)>TIDE and all(k[1]-l[1]>.025 for k,l in zip(top,pts)):
                        self.valley_face(pts)
                    self.trestle(top)
                    if max(abs(i+1-self.cx),abs(j+1-self.cz))<=RADIUS:
                        clearance.carve(self.walk,top,self.blocked.get((i,j),0))
                    continue
                u,v=i+1-jt.X,j+1-jt.Z
                if self.east and jt.local(i+1,j+1) and jt.weight(u,v)>0:
                    self.valley_face(pts)
                    if jt.in_water(u,v) or jt.on_bridge(u,v) or jt.on_pier(u,v):
                        self.water.add((i,j))
                        walkable=False
                    elif steep(tuple(p[1] for p in pts)):
                        self.steep.add((i,j))
                        walkable=False
                elif mat>=10:
                    # Hide the embankment under the solid planks. Retain
                    # its level triangles for ground picking and navigation.
                    if (25410<i<25501 and -28961<j<-28939 and liao.youtun.under_deck(i+1,j+1) or
                        17330<i<17495 and -25805<j<-25645 and liao.youtun.under_deck(i+1,j+1,xf.axes()[xf.RIVER],xf.PONTOON) or
                        22920<i<22990 and -29370<j<-29260 and liao.youtun.under_deck(i+1,j+1,bl.axes()[bl.BRIDGE],bl.PONTOON)):
                        self.visual([(a,TIDE,b) for a,h,b in pts],WATER,4)
                    else:self.valley_face(pts)
                    heights=tuple(p[1] for p in pts)
                    if min(heights)<TIDE:
                        self.visual([(a,TIDE,b) for a,h,b in pts],WATER,4)
                        if (heights[0]+heights[2])*.5<TIDE+.12:
                            self.water.add((i,j))
                            walkable=False
                    if steep(heights):
                        self.steep.add((i,j))
                        walkable=False
                elif mat==4:
                    if self.peninsula:
                        # Interpolate shore distance on the same vertices as
                        # the mesh to avoid square tide bands in oblique coves.
                        vertices=[]
                        for u,_,v in pts:
                            k=u,v,'sea'
                            if k not in self.valley_vertices:
                                depth=min(255,round(distance(u,v,self.border)*5))
                                self.valley_vertices[k]=PACK(u,TIDE,v,(8<<24)|depth)
                            vertices.append(self.valley_vertices[k])
                        a,b,c,d=vertices
                        self.mesh.extend(a+b+c+a+c+d)
                    else:self.visual([(a,TIDE,b) for a,h,b in pts],WATER,4)
                    if max(h for a,h,b in pts)>TIDE:
                        if self.peninsula:
                            # End the sandy slope at the surveyed shore. A
                            # level town pad or raised pier must not extend
                            # an entire square of dry ground out into the bay.
                            bank=[(a,h if island((a,b))>=0 else
                                   TIDE-.82*distance(a,b,self.border),b) for a,h,b in pts]
                            if any(h>TIDE for _,h,_ in bank):
                                self.valley_face(bank)
                        else:self.valley_face(pts)
                else:self.visual(pts,c,mat)
                if walkable and max(abs(i+1-self.cx),abs(j+1-self.cz))<=RADIUS:
                    clearance.carve(self.walk,pts,self.blocked.get((i,j),0))
        if not self.pick: raise ValueError("no accessible ground in patch")
        self.valley_vertices.clear()
        vistas.install(self)
        del self.face_offsets
        escarpment.outcrops(self)

    def surface(self,x,z,prefer_y=None):
        if self.east and jt.on_bridge(x-jt.X,z-jt.Z):return (0.,'trestle')
        if self.east and jt.on_pier(x-jt.X,z-jt.Z):
            if x-jt.X>=430 and z-jt.Z>=95:return None
            return (0.,'pier')
        for s,base in self.spans:
            if isinstance(s,CityWall):
                sh=s.surface(x,z,prefer_y is not None and prefer_y<base+s.high*.5)
                if sh is not None:return (base+sh[0],sh[1])
                continue
            if not s.covers(x,z):continue
            u,_=s.local(x,z)
            y=base+s.height(u)
            if abs(u)<6 and prefer_y is not None and prefer_y<base+s.high*.5:
                if (floor(x/2)*2,floor((z+1)/2)*2-1) in self.canals:return None
                return (base,'road')
            return (y,s.kind)
        i,j=floor(x/2)*2,floor((z+1)/2)*2-1
        if (i,j) in self.water or (i,j) in self.steep:return None
        if clearance.covered(self.blocked.get((i,j),0),x,z):return None
        h=self.heights
        if (i,j) in self.trestles:
            h={(u,v):self.deck_samples.get((u,v),h[u,v]) for u in (i,i+2) for v in (j,j+2)}
        if (i+2,j+2) not in h or (i,j) not in h:return None
        a,b=(x-i)*.5,(z-j)*.5
        # Same diagonal as the two triangles in walk().
        y=h[i,j]*(1-max(a,b))+h[i+2,j+2]*min(a,b)
        y+=h[i+2,j]*(a-b) if a>b else h[i,j+2]*(b-a)
        return (y,'trestle' if (i,j) in self.trestles else 'ground')

    def stage(self,folder):
        # Stream the two large arrays once. Only the rename is frame-critical.
        tmp=Path(folder)/'scene.tmp'
        with tmp.open('wb') as f:
            f.write(struct.pack('<II',len(self.mesh)//16,len(self.pick)//36))
            f.write(self.mesh)
            f.write(self.pick)
        return tmp

    def publish(self,folder):
        self.stage(folder).replace(Path(folder)/'scene.bin')

def publish(folder,name,blob):
    tmp=Path(folder)/(name+'.tmp')
    tmp.write_bytes(blob)
    tmp.replace(tmp.with_suffix('.bin'))
