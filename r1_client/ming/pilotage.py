"""Static approach geometry, XZ game units. No vessel simulation at runtime."""
from dataclasses import dataclass
from math import acos,atan2,ceil,cos,dist,hypot,pi,sin,sqrt,tan

@dataclass(frozen=True)
class Leg:
    x:float
    z:float
    heading:float
    length:float
    bend:float=0.  # signed heading change, radians

    def at(self,t):
        a=self.heading
        b=a+self.bend*t
        if not self.bend:return self.x+self.length*t*cos(a),self.z+self.length*t*sin(a),a
        r=self.length/self.bend
        return self.x+r*(sin(b)-sin(a)),self.z+r*(cos(a)-cos(b)),b

    def reverse(self):
        x,z,b=self.at(1)
        return Leg(x,z,b+pi,self.length,-self.bend)

    def offset(self,x,z):
        return Leg(self.x+x,self.z+z,self.heading,self.length,self.bend)

def back(route):
    return [part.reverse() for part in reversed(route)]

def line(a,b):
    return Leg(*a,atan2(b[1]-a[1],b[0]-a[0]),dist(a,b))

def arc(p,a,angle,r):
    return Leg(*p,a,abs(angle)*r,angle)

def round_reach(points,r=12.4):
    """Tangent circular fillets. The river joins its tributary at a
    shared station. Drop tiny overshoots that double back at confluences."""
    pts=list(points)
    while len(pts)>2 and dist(pts[-1],pts[-2])<10.4:
        if len(pts)>3:pts.pop(-2)
        else:
            a,b,c=pts
            # Slight lateral correction to reach the exact river axis
            # without running past it and reversing the bow.
            return shift(a,c,line(a,b).heading,r)
    while True:
        cuts=[0.]
        turns=[]
        for a,b,c in zip(pts,pts[1:],pts[2:]):
            delta=(line(b,c).heading-line(a,b).heading+pi)%(2*pi)-pi
            turns.append(delta)
            cuts.append(r*tan(abs(delta)/2))
        cuts.append(0.)
        short=next((i for i,(a,b) in enumerate(zip(pts,pts[1:]))
                    if dist(a,b)<cuts[i]+cuts[i+1]+.005),None)
        if short is None:break
        if len(pts)==3:
            a,b,c=pts
            if dist(a,b)<1:raise ValueError(pts)
            if short==1:
                # The river is very close. Reduce the run-out at the mouth.
                pts[1]=line(a,b).at(.77)[:2]
                if dist(a,pts[1])<18:raise ValueError(pts)
                continue
            raise ValueError(pts)
        pts.pop(max(1,min(len(pts)-2,short+1)))
    result=[]
    for i,(a,b) in enumerate(zip(pts,pts[1:])):
        base=line(a,b)
        start=base.at(cuts[i]/base.length)[:2]
        end=base.at(1-cuts[i+1]/base.length)[:2]
        result.append(line(start,end))
        if i<len(turns) and abs(turns[i])>1e-7:
            result.append(arc(end,base.heading,turns[i],r))
    return result

def nodes(legs,spacing=2.8):
    yield legs[0].at(0)[:2]
    for leg in legs:
        n=ceil(leg.length/spacing) if leg.bend else 1
        for j in range(1,n+1):yield leg.at(j/n)[:2]

def shift(a,b,heading,r):
    """A pair of counter-turns to come alongside, finishing parallel.
    Slack is assigned to the straight reach before the turn."""
    x,z=b[0]-a[0],b[1]-a[1]
    forward=x*cos(heading)+z*sin(heading)
    across=z*cos(heading)-x*sin(heading)
    if abs(across)<1e-6:
        if forward<0:raise ValueError((a,b))
        return [line(a,b)] if forward>.001 else []
    run=sqrt(abs(across)*(4*r-abs(across)))
    if forward+1e-5<run:raise ValueError((a,b,run))
    angle=2*atan2(across,run)
    start=a[0]+(forward-run)*cos(heading),a[1]+(forward-run)*sin(heading)
    turn=arc(start,heading,angle,r)
    ret=arc(turn.at(1)[:2],heading+angle,-angle,r)
    assert dist(ret.at(1)[:2],b)<1e-5
    return ([line(a,start)] if forward>run+.001 else [])+[turn,ret]

@dataclass(frozen=True)
class Craft:
    x:float
    z:float
    angle:float
    size:float
    rig:str
    lift:float=.035
    # side in local z for a lateral wharf, +x for the Suzhou canal.
    bank:int=0

    def draw(self,m):
        from .waterways import TIDE
        from .liaonan_art import hull
        hull(m,self.x,TIDE+self.lift,self.z,self.size,self.angle,self.rig,stowed=True)

def fleet(p):
    from .waterways import berth,ship
    if p.name=='苏州府':
        return (Craft(-15.1,17.5,pi/2,.62,'网',bank=-1),
                Craft(-10.98,36.5,pi/2,.62,'舟',bank=1))
    d=berth(p)
    if not d:return ()
    s,z=d.side,d.z
    sea=d.width==16
    # Leave a working gap between the broadest rib and the pier head.
    # Approach in the same direction as the drawn bow.
    heading=pi if s>0 else 0.
    rig=ship(p)
    scale=.64 if d.width==8 else .81 if rig=='网' else .86
    def along(x,side,scale,rig):
        offset=d.width*.5-1.12-2.15*scale-.54
        return Craft(x*s,z+side*offset,heading,scale,rig,bank=side)
    result=[along(22 if d.stop>8 else 16 if sea else 18,-1,scale,rig)]
    if sea:result.append(along(14,1,.61,'舟'))
    if p.kind not in ('fort','jin') and d.width>8:
        result.append(along(37 if sea else 35,1,.72 if sea else .82,'网' if sea else '舟'))
    return tuple(result)

def arrival(p,craft,*,south=False):
    """From the receiving river to the actual final pose. Local coordinates."""
    from .waterways import berth,approach
    if p.name=='苏州府':
        if south:
            reach=approach(p,-13,55)
            # Stern-first tow, no need to spin the skiff at the jetty.
            end=(craft.x,45)
            inner=shift((-13,55),end,-pi/2,8.25)
            inner.append(line(end,(craft.x,craft.z)))
        else:
            reach=approach(p,0,-55)
            # Continuous S bend around the end of the stone abutment.
            start=1.05
            z=-6.4 if craft.bank<0 else -6.
            angle=acos(1-(start-craft.x)/16.5)
            one=arc((start,z),pi/2,angle,8.25)
            two=arc(one.at(1)[:2],pi/2+angle,-angle,8.25)
            inner=shift((0,-55),(start,-24),pi/2,9)
            inner+=[line((start,-24),one.at(0)[:2]),one,two,
                    line(two.at(1)[:2],(craft.x,craft.z))]
    else:
        d=berth(p)
        start=56*d.side,d.z
        reach=approach(p,*start)
        # Begin aligning while still in the straight section outside
        # the breakwater. Pass the outer berth on its free side.
        start=(62*d.side,d.z)
        first=reach[0]
        reach=[line(first.at(6/first.length)[:2],first.at(1)[:2]),*reach[1:]]
        run=craft.size*10.95
        if craft.bank<0 and len(fleet(p))>1 and d.width==12:run=23.
        end=(craft.x+d.side*run,craft.z)
        inner=shift(start,end,craft.angle,11.6)+[line(end,(craft.x,craft.z))]
    return [l.offset(-p.x,-p.z) for l in back(reach)]+inner
