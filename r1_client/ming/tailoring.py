"""Blender dress form and cross-sections in R1 bind space (+Y up, +Z front).

The surface is a construction aid. Garment layers sample the same form even
when their mesh topology, attachment bones and simulation grids differ.
"""
from math import tau, sin, cos, floor
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

from ming.anatomy import adult_surface, head_point


def smooth(t):
    t=min(1.,max(0.,t))
    return t*t*(3-2*t)


def profile(x,pairs):
    for (a,u),(b,v) in zip(pairs,pairs[1:]):
        if x<=b:
            return u+(v-u)*max(0.,(x-a)/(b-a))
    return pairs[-1][1]


def right_grip(wrist):
    """Centre and rotation of the clenched palm, shared by glove and hilt."""
    u=V((-.43,-1,.04)).normalized()
    v=V((0,0,1))
    v=(v-u*v.dot(u)).normalized()
    inside=v.cross(u)
    rotation=v.rotation_difference((v+.47*u-.36*inside).normalized())
    return wrist+.116*u+.055*inside,rotation,u,v


def closed_palm(wrist,dist,lateral,depth):
    centre,rotation,u,v=right_grip(wrist)
    inside=v.cross(u)
    # HM08's relaxed tips already bend into the palm. Remove that bend
    # before curling the four fingers in the plane normal to the shaft.
    thumb=smooth((lateral-.054)/.014)*smooth((depth-.012)/.018)*smooth((.17-dist)/.021)
    short=smooth((-lateral-.034)/.039)
    arc=max(0.,dist-.116)
    angle=arc/(.043-.012*short)
    rest=profile(dist+.041*short,[(.125,.012),(.18,.016),(.22,.031),(.255,.051)])
    radius=.043+rest-depth
    x=min(0.,dist-.116)+radius*sin(angle)
    y=-radius*cos(angle)
    # Oppose the thumb across the index finger instead of doubling it
    # back along the same arc as the other digits.
    x+=(dist-.116-.021-x)*thumb
    y+=(depth-.055+.029-y)*thumb
    lateral-=smooth((depth-.038)/.036)*.022*smooth((dist-.07)/.061)*smooth((.17-dist)/.021)
    lateral*=1+.068*smooth((dist-.074)/.058)
    radial=u*x+inside*y
    if 0<radial.length<.0246:
        radial=radial.normalized()*.0246
    delta=radial+lateral*v
    return centre+delta.lerp(rotation@delta,smooth((dist+.018)/.099))


def relaxed_head(p):
    x,y,z=head_point(p)
    c,s=cos(.078),sin(.078)
    return V((x,2.29+(y-2.29)*c-(z+.064)*s,-.064+(z+.064)*c+(y-2.29)*s))


def segment(p,a,b,A,B):
    # Preserve girth. Change only the length along the bone.
    axis=b-a
    t=(p-a).dot(axis)/axis.length_squared
    return A.lerp(B,t)+axis.rotation_difference(B-A)@(p-a-t*axis)*.15


class DressForm:
    def __init__(self,P):
        points,self.faces,joints=adult_surface()
        self.P=P
        self.j={name:V(p) for name,p in joints.items()}
        self.hands={1:set(),-1:set()}
        self.verts=[self.place(i,V(p)) for i,p in enumerate(points)]
        self.tree=BVHTree.FromPolygons(self.verts,self.faces)
        self.torso=Sections(self.tree,lambda y:(V((0,y,self.center(y))),V((1,0,0)),V((0,0,1))),
                            1.26,2.16,60,64)
        self.limbs={}
        for a,b in ((34,38),(35,43),(38,44),(43,45),(18,27),(19,28),(27,32),(28,33)):
            axis=(P[b]-P[a]).normalized()
            u=axis.cross(V((0,0,1))).normalized()
            v=axis.cross(u)
            self.limbs[a]=Sections(self.tree,lambda t:(P[a].lerp(P[b],t),u,v),0,1,32,36)

    def place(self,i,p):
        P=self.P
        x,y,z=p
        s=1 if x>=0 else -1
        tag='l-' if s==1 else 'r-'
        def joint(name):
            return self.j[tag+name]
        hip,knee,ankle=(joint(n) for n in ('upper-leg','knee','ankle'))
        if y<hip.y and abs(x)<3:
            A,B,C=[P[j] for j in ((18,27,32) if s>0 else (19,28,33))]
            # The R1 hip pivots are inside the pelvis. Blend down from the
            # pelvis to avoid a left/right seam on the common centre line.
            dy=profile(y,[(-8.19,.021),(ankle.y,C.y),(knee.y,B.y),(hip.y,A.y)])
            dx=profile(y,[(ankle.y,C.x-.15*ankle.x),(knee.y,B.x-.15*knee.x),(hip.y,A.x-.15*hip.x)])
            dz=profile(y,[(ankle.y,C.z-.15*ankle.z),(knee.y,B.z-.15*knee.z),(hip.y,A.z-.15*hip.z)])
            return V((x*.15+dx*smooth(abs(x)/.98),dy,z*.15+dz))
        if y>=5.84:
            return relaxed_head(p)
        sh,el,wr=(joint(n) for n in ('shoulder','elbow','hand'))
        a,b,c=[P[j] for j in ((34,38,44) if s>0 else (35,43,45))]
        # Follow the anterior and posterior curves of the rib cage, not
        # the spine origin (which sits toward the back of the thorax).
        dy=profile(y,[(hip.y,P[2].y),(sh.y,a.y),(5.84,2.21)])
        dz=profile(y,[(hip.y,P[2].z-.15*hip.z),(2.6,-.037),(sh.y,a.z-.15*sh.z),(5.84,-.098)])
        # Bring the sternum over the pelvis without moving shoulder pivots.
        dz+=profile(y,[(hip.y,0),(1.3,-.025),(3.3,.015),(4.65,.041),(5.5,0)])*(1-smooth(abs(x)/1.72))
        dx=(a.x-.15*sh.x)*smooth(abs(x)/1.64)
        pelvis=(P[18 if s>0 else 19].x-.15*hip.x)*smooth(abs(x)/.98)
        trunk=V((x*.15+pelvis+(dx-pelvis)*smooth((y-hip.y)/1.18),dy,z*.15+dz))
        if y>5.25:
            return trunk.lerp(relaxed_head(p),smooth((y-5.25)/.59))
        blend=smooth((abs(x)-1.55-max(0.,4.05-y)*.62)/.65)
        if not blend:
            return trunk
        arm=segment(p,sh,el,a,b)
        fore=segment(p,el,wr,b,c)
        arm=arm.lerp(fore,smooth(.5+(p-el).dot((wr-sh).normalized())/.89))
        # Project the palm in a thumb-oriented frame, then curve the digits
        # around the grip. The off hand stays relaxed.
        along=(joint('finger-3-1')-wr).normalized()
        thumb=joint('finger-2-1')-joint('finger-5-1')
        across=(thumb-along*thumb.dot(along)).normalized()
        f=(p-wr).dot(along)
        if f>-.39:
            u=V((s*.43,-1,.04)).normalized()
            v=V((0,0,1))
            v=(v-u*v.dot(u)).normalized()
            w=u.cross(v)
            dist=.139*f
            h=(p-wr).dot(along.cross(across))*.136
            lateral=(p-wr).dot(across)*.135
            if s<0:
                palm=closed_palm(c,dist,lateral,-h)
            else:
                curl=max(0.,dist-.127)
                angle=curl*13.2
                palm=(c+v*lateral+
                      u*(dist-curl+sin(angle)/13.2-h*sin(angle))+
                      w*((1-cos(angle))/13.2+h*cos(angle)))
            arm=arm.lerp(palm,smooth((f+.39)/.75))
            if f>-.33:
                self.hands[s].add(i)
        return trunk.lerp(arm,blend)

    @staticmethod
    def center(y):
        return profile(y,[(1.26,-.009),(1.56,-.003),(1.9,-.032),(2.09,-.068),(2.16,-.083)])

    def radius(self,y,theta):
        # A ray toward the armpit can continue out to the deltoid. The
        # armscye cuts through that overlap and meets the separate sleeve.
        r=self.torso.sample(y,theta)
        # Bridge the spinal groove and sternum. Cloth under tension spans
        # concavities instead of tracing each hollow of the body.
        edge=max(self.torso.sample(y,theta-.24),self.torso.sample(y,theta+.24))
        r=max(r,edge*.948-.004)
        r=.68*r+.16*(self.torso.sample(y-.021,theta)+self.torso.sample(y+.021,theta))
        width=profile(y,[(1.26,.29),(1.88,.25),(2.02,.264),(2.07,.237),(2.16,.11)])
        return min(r,width/max(.01,abs(sin(theta))))

    def ring(self,y,theta,ease=0):
        r=self.radius(y,theta)+ease
        return V((r*sin(theta),y,self.center(y)+r*cos(theta)))

    def clearance(self,p,ease):
        """Lift visible trim out of the dress form without snapping free edges."""
        p=V(p)
        hit,normal,_,distance=self.tree.find_nearest(p)
        signed=(p-hit).dot(normal)
        if signed<ease:
            p+=normal*(ease-signed)
        return p

    def limb(self,joint,t,direction):
        section=self.limbs[joint]
        r=section.direction(t,direction)
        # Where the section crosses the trunk or both thighs the far wall
        # belongs to another garment. Terminate this panel at the gusset.
        limit=.152 if joint in (18,19) else .108 if joint in (34,35) else .125
        return min(limit,r)


class Sections:
    """Precompute radial body sections, with periodic angular interpolation."""
    def __init__(self,tree,frame,lo,hi,count,res):
        self.lo,self.hi,self.steps,self.n=lo,hi,count,res
        self.rows=[]
        for i in range(count+1):
            p,u,v=frame(lo+(hi-lo)*i/count)
            self.u,self.v=u,v
            row=[]
            for j in range(res):
                a=j*tau/res
                hit=tree.ray_cast(p,u*sin(a)+v*cos(a),.7)[3]
                if hit is None:
                    raise ValueError(f'Missing body section at {tuple(p)} angle {a}')
                row.append(hit)
            self.rows.append(row)

    def sample(self,t,a):
        i=max(0.,min(self.steps,(t-self.lo)/(self.hi-self.lo)*self.steps))
        j=a*self.n/tau
        k,l=min(self.steps-1,floor(i)),floor(j)
        f,g=i-k,j-l
        def radius(row):
            return row[l%self.n]*(1-g)+row[(l+1)%self.n]*g
        return (1-f)*radius(self.rows[k])+f*radius(self.rows[k+1])

    def direction(self,t,d):
        from math import atan2
        return self.sample(t,atan2(d.dot(self.u),d.dot(self.v)))
