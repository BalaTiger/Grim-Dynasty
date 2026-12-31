"""Facial cut, dye and microrelief in the same coordinates as the HM08 head."""
from functools import lru_cache
from math import sin,cos,exp,pi
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from ming.anatomy import head_surface
from ming.material_profile import swatch
from ming.tailoring import smooth


class FaceBlock:
    def __init__(self,form):
        # Head accessories are pitched once as a group at export. Undo the
        # mannequin pitch here to include the throat below the clipped jaw.
        def rest(p):
            x,y,z=p
            return (x,2.29+(y-2.29)*cos(.078)+(z+.064)*sin(.078),
                    -.064+(z+.064)*cos(.078)-(y-2.29)*sin(.078))
        self.tree=BVHTree.FromPolygons([rest(p) for p in form.verts],form.faces)
        self.skin=BVHTree.FromPolygons(*head_surface())

    def face_z(self,x,y):
        p=self.skin.ray_cast((x,y,.19),(0,0,-1),.19)[0]
        return p.z if p else .024

    @lru_cache(maxsize=50000)
    def radius(self,y,a):
        d=V((sin(a),0,cos(a)))
        c=V((0,y,-.035))
        p=self.tree.ray_cast(c+.24*d,-d,.24)[0]
        # The lip seam is open on the source model. Span it with the
        # nearest valid section on either side instead of entering the mouth.
        if abs(a)<.33 and 2.249<y<2.29 and (p is None or (p-c).length<.111):
            f=(y-2.249)/.041
            return (1-f)*self.radius(2.249,a)+f*self.radius(2.29,a)
        if p is None:raise ValueError(('Open cheek section',y,a))
        return (p-c).length

    @lru_cache(maxsize=24000)
    def cut(self,t,u):
        # t runs from the mandible to the bridge. The cut dips below the
        # orbit, turns up at the cheekbone and narrows in front of the ear.
        a=u*1.32
        q=abs(u)
        low=2.201+.071*q**1.63
        top=2.328+.020*exp(-(u/.154)**2)+.009*q*q-.005*sin(pi*q)
        y=low+(top-low)*t
        # Ease over the lips and nasolabial crease. A short bridge across
        # neighbouring samples keeps the fabric from copying the mouth.
        r=self.radius(y,a)
        near=sum(self.radius(y+dy,a+da) for dy,da in
                 ((.007,0),(-.006,0),(0,.078),(0,-.078)))*.25
        up=self.radius(y+.010,a)
        jaw=smooth((2.229-y)/.027)
        r=max(.56*r+.44*near,r-.001,up-.009+.006*jaw)
        # The chin turns under rather than hanging in front of the throat.
        # A cloth pulled from chin to bridge spans the philtrum and
        # folds at its anchors, not along each lip. Roll a broad support
        # over the vertical section and taper it away at the ear.
        if y>2.211 and q<.88:
            support=max(self.radius(y+dy,a)-dy*dy/.15
                        for dy in (-.026,-.018,-.011,-.005,0,.005,.011,.018,.026))
            r+=(max(r,support)-r)*smooth((y-2.211)/.027)*smooth((.88-q)/.22)*smooth((1-t)/.25)
        r+=.0042+.0037*sin(t*pi)**2+.0032*jaw
        return y,r

    def check_lining(self,points,faces):
        """Check the actual common lining triangles against the dress form."""
        from statistics import median
        from ming.scale import METRES_PER_UNIT
        mm=1000*METRES_PER_UNIT
        tree=BVHTree.FromPolygons(points,faces)
        if self.tree.overlap(tree):
            raise ValueError('Mask crosses the HM08 face')
        gaps=[self.tree.find_nearest(p)[3]*mm for p in points]
        nose=self.tree.find_nearest(self.point(1,0))[3]*mm
        if min(gaps)<.75 or max(gaps)>14 or nose>5:
            raise ValueError(('Mask clearance (mm)',min(gaps),max(gaps),nose))
        print('Mask clearance mm: bridge %.2f, min %.2f, median %.2f, max %.2f' %
              (nose,min(gaps),median(gaps),max(gaps)))

    def point(self,t,u,offset=0,rigid=False):
        y,r=self.cut(t,u)
        a=u*1.32
        # Compression pleats radiate from the ties. The pressed guard
        # instead carries a raised medial ridge.
        if rigid:
            r+=.0065+.0037*exp(-(u/.133)**2)*smooth((t-.15)/.57)
        else:
            for h,bias,w in ((.215,.17,.066),(.45,-.075,.071),(.64,-.14,.05)):
                f=(t-h-bias*abs(u)-.027*sin(4*u+h*5))/w
                r+=(.0034*exp(-f*f)-.0014*exp(-(f-1.33)**2))*sin(pi*t)*(.12+1.15*abs(u))
        return V(((r+offset)*sin(a),y,(r+offset)*cos(a)-.035))


def courier_surface():
    """Subdivide only the exposed face. Keep HM08's lip and nostril loops
    connected, including the interior, and retain the unposed paint coordinates.
    The three outfits still use the same eye sockets and neck opening.
    """
    import bmesh
    points,polygons=head_surface()
    bm=bmesh.new()
    verts=[bm.verts.new(p) for p in points]
    for f in polygons:
        bm.faces.new([verts[i] for i in f])
    # HM08's cut plane is open just beneath the jaw. Return its skin
    # under the neck wrap so the clipped boundary does not silhouette.
    rim=[e for e in bm.edges if e.is_boundary and all(v.co.y<2.25 for v in e.verts)]
    neck={}
    for e in rim:
        a,b=e.link_loops[0].vert,e.link_loops[0].link_loop_next.vert
        for v in (a,b):
            if v not in neck:
                x,y,z=v.co
                # Turn inward above the standing collar rather than leaving
                # a triangular strip of skin hanging below the jaw.
                neck[v]=bm.verts.new((x*.82,y-.004,z*.61-.044))
        bm.faces.new([b,a,neck[a],neck[b]])
    for width,bottom,top,depth in ((.079,2.211,2.407,.048),(.043,2.244,2.357,.087)):
        edges=[e for e in bm.edges if all(abs(v.co.x)<width and bottom<v.co.y<top and
                                         v.co.z>depth for v in e.verts)]
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True)
        # Relax the new knots inside the patch without moving the cut or
        # pulling the rim of the mouth across the gap.
        inner={v for e in bm.edges for v in e.verts if abs(v.co.x)<width and
               bottom<v.co.y<top and v.co.z>depth and not v.is_boundary}
        for _ in range(2):
            positions=[(v,v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges),V()) /
                                    len(v.link_edges),.32)) for v in inner]
            for v,p in positions:
                v.co=p
    bm.verts.index_update()
    rest=[tuple(v.co) for v in bm.verts]
    faces=[tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return [sculpt(p) for p in rest],faces,rest


def sculpt(point):
    # Brush radii in thousandths of an R1 unit, before the head pitch.
    x,y,z=point
    if z<.034 or y>2.415:return point
    u,h,d=1000*abs(x),1000*(y-2),1000*z
    front=smooth((d-34)/36)*smooth((415-h)/23)
    def brush(cx,cy,w,r):
        return exp(-((u-cx)/w)**2-((h-cy)/r)**2)
    # Narrow dorsal plane, rounded tip and distinct lateral cartilages.
    ridge=brush(0,349,11,32)
    tip=brush(0,321,12.5,13)
    wing=brush(19,314,7,9)
    columella=brush(0,307,5.4,7)
    alar_fold=brush(24+.14*(h-312),314,3,10)
    # Local coordinates on the inclined underside of the nose. Pull the
    # existing nostril floor up/in, retaining a rim on either side.
    vault=brush(13,307.7,5.2,2.55)*exp(-((d-103)/5.6)**2)
    dz=9.7*ridge+9.2*tip+3.3*columella+2.6*wing-1.6*alar_fold-4.7*vault
    dy=-1.7*tip-1.8*columella+5.2*vault
    dx=-.102*u*brush(0,328,24,24)
    # Lip seam and Cupid's bow. Carry both sides of the mouth opening
    # through the same field, preserving contact at the corners.
    mouth=brush(0,270,46,25)
    dx+=u*.253*mouth
    dy+=(.64*brush(10,272,7,11)-.81*brush(0,270,6,8)
         -.82*brush(30,270,7,7)+.53*sin(74*x)*mouth-.19*(h-270)*brush(0,270,29,20))
    dz+=(-6.7*mouth+2.5*brush(8,262,15,6)-1.9*brush(31,269,5,5)
         -1.51*brush(0,294,4,7)+1.41*brush(6,293,3,7))
    # A shallow labiomental fold and the planes flanking the mouth.
    dz+=5.9*brush(0,228,30,16)-1.7*brush(0,247,18,5)
    dz-=1.36*brush(24+.36*(310-h),292,4.2,21)
    dz+=2.35*brush(57,344,23,13)-2.4*brush(57,300,20,28)
    return (x+(.001 if x>=0 else -.001)*dx*front,y+.001*dy*front,z+.001*dz*front)


def lower_face_color(point):
    x,y,z=point
    u,h,d=abs(x)*1000,(y-2)*1000,z*1000
    def brush(cx,cy,w,r):
        return exp(-((u-cx)/w)**2-((h-cy)/r)**2)
    # Paint in rest space. A narrow transition keeps the lips readable
    # after projection to the small menu portrait.
    seam=269.8-.0017*u*u
    edge=smooth((32.7-u)/6)
    above=seam+13.4+2.4*exp(-((u-9)/6)**2)-.0135*u*u
    below=seam-14.2+.015*u*u
    lip=edge*smooth((above-h+1.3)/3.8)*smooth((h-below+1.9)/4.6)
    line=brush(0,seam,32,1.93)*edge
    nares=brush(13.3,307.6,5.6,2.23)*exp(-((d-103.2)/6.2)**2)
    shade=(.17*brush(42,379,28,10)+.10*brush(42,355,23,6)
           +.91*nares+.27*brush(14,307,9,3.2)+.20*brush(24,313,3.3,8)
           +.27*brush(30,269,4,3.2)+.17*brush(0,247,16,5)
           +.105*brush(25+.355*(310-h),293,4,17)+.43*line)
    upper=smooth((h-seam+1.3)/3.1)
    stubble=(.32*brush(15,293-.27*u,22,7.1)+.32*brush(0,226,40,15)
             +.25*brush(52,247,16,25)+.17*brush(75,271,14,38))*(1-lip)
    stubble*=1+.21*sin(2.7*u+1.7*h)*cos(.9*u-2.8*h)
    flush=brush(4,318,23,12)+.6*brush(42,333,23,14)
    # Low chroma at the lip border. Fine grooves interrupt its specular band.
    furrow=sin(1.82*u+.24*h)+.69*cos(2.43*u-.16*h)
    lip*=.92+.063*furrow
    values=(-19*lip-11*upper*lip+4*flush,-24*lip-10*upper*lip-3*flush,-15*lip-6*upper*lip-2*flush)
    shade=min(.87,shade)
    return tuple(v-b*shade-c*stubble for v,b,c in zip(values,(166,113,84),(133,77,45))),lip


def complexion(me,count,rest=None):
    """Use actual vertex pigment in Blender and the exported GD14 tint."""
    layer=me.color_attributes.new(name='Complexion',type='FLOAT_COLOR',domain='POINT')
    if rest:
        gloss=me.attributes.new('LipMask','FLOAT','POINT')
        layer=me.color_attributes['Complexion']
    for i in range(count):
        x,b,h=me.vertices[i].co
        y=2.29+(h-2.29)*cos(.078)+(.064-b)*sin(.078)
        z=-.064+(.064-b)*cos(.078)-(h-2.29)*sin(.078)
        u=abs(x)
        def zone(cx,cy,w,d):
            return exp(-((u-cx)/w)**2-((y-cy)/d)**2)
        eye=zone(.046,2.369,.033,.018)
        brow=zone(.043,2.388,.041,.008)
        tear=zone(.031,2.36,.018,.013)
        cheek=zone(.062,2.343,.04,.024)
        bridge=zone(.004,2.366,.013,.046)
        sun=zone(.017,2.427,.087,.039)
        tint=smooth((z-.005)/.037)*smooth((2.49-y)/.05)
        ear=smooth((u-.093)/.018)*zone(.114,2.332,.02,.046)
        mottling=sin(147*x+61*y)*cos(94*z+127*y)+.37*sin(452*x-181*y)
        c=(174,117,88)
        warmth=(7,-1,3)
        delta=(9-43*eye-24*brow+4*cheek+9*bridge-14*tear-9*sun,
               11-40*eye-20*brow-8*cheek+6*bridge-18*tear-7*sun,
               12-26*eye-17*brow-3*cheek+6*bridge-10*tear-7*sun)
        if rest:
            pigment,lip=lower_face_color(rest[i])
            gloss.data[i].value=lip*tint*(.32+.4*smooth((2.272-y)/.012))
            delta=tuple(value+extra for value,extra in zip(delta,pigment))
        rgb=0
        for j in range(3):
            channel=round(c[j]+tint*(delta[j]+3.4*mottling)+ear*warmth[j])
            rgb=rgb*256+max(0,min(255,channel))
        layer.data[i].color=swatch(rgb)


def skin_nodes(mat,courier=False):
    graph=mat.node_tree
    bsdf=graph.nodes.get('Principled BSDF')
    def node(kind,x,y):
        data=graph.nodes.new('ShaderNode'+kind)
        data.location=(x,y)
        return data
    def link(a,key,b,slot):
        graph.links.new(a.outputs[key],b.inputs[slot])
    tint=node('VertexColor',-890,230)
    tint.layer_name='Complexion'
    pos=node('TexCoord',-1590,-140)
    coarse=node('TexNoise',-1350,125)
    fine=node('TexNoise',-1350,-225)
    for n,f,d in ((coarse,138,3.5),(fine,1130,1.95)):
        link(pos,'Object',n,'Vector')
        n.inputs['Scale'].default_value=f
        n.inputs['Detail'].default_value=d
    color=node('MixRGB',-455,250)
    color.blend_type='OVERLAY'
    color.inputs[0].default_value=.46
    link(tint,'Color',color,1)
    link(coarse,'Fac',color,2)
    link(color,0,bsdf,'Base Color')
    rough=node('Math',-710,-42)
    rough.operation='MULTIPLY_ADD'
    rough.inputs[1].default_value=.32
    rough.inputs[2].default_value=.315
    link(coarse,'Fac',rough,0)
    if courier:
        mask=node('Attribute',-735,-400)
        mask.attribute_name='LipMask'
        blend=node('Math',-450,-100)
        blend.operation='MULTIPLY_ADD'
        blend.inputs[1].default_value=-.112
        link(mask,'Fac',blend,0)
        link(rough,0,blend,2)
        link(blend,0,bsdf,'Roughness')
    else:
        link(rough,0,bsdf,'Roughness')
    pores=node('Bump',-425,-197)
    pores.inputs['Distance'].default_value=.00025 if courier else .00016
    pores.inputs['Strength'].default_value=.43 if courier else .32
    link(fine,'Fac',pores,'Height')
    link(pores,'Normal',bsdf,'Normal')
    bsdf.inputs['Subsurface Weight'].default_value=.17
    bsdf.inputs['Subsurface Scale'].default_value=.0021
    bsdf.inputs['Subsurface Radius'].default_value=(1.,.44,.27)
