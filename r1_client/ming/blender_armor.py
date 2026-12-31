"""Blender authoring and D3D export for the six independently equipped slots.
Run with Blender in background mode. Coordinates below use R1 bind space (+Z forward).
"""
import bpy
from mathutils import Vector as V, Matrix
from math import sin, cos, tau, pi, exp, atan2
from pathlib import Path
import json
import sys
import importlib.util

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = ROOT / 'assets'
sys.path.insert(0, str(ROOT))
from ming.wardrobe import SLOTS, TYPES
from ming.tailoring import DressForm, smooth, profile, right_grip
from ming.portrait import FaceBlock, complexion, skin_nodes, courier_surface
from ming.export_armor import export
from ming.blender_surface import project,surface
from ming.garment_wear import preview_wear,weather
from ming.material_profile import Finish,swatch
from ming.scale import CHIN, CROWN, SOLE, METRES_PER_UNIT

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.name = '残明 · 行装'
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=METRES_PER_UNIT
# Reuse only the bind transforms and slot numbers. No source faces are loaded.
spec = importlib.util.spec_from_file_location('s2', ROOT / 'r1-stage2-apply.py')
s2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s2)
bones = s2.load_skeleton((ASSETS / 'mesh/hero_body_noarmor.msh').read_bytes())
parents = json.loads((ASSETS / 'mesh/runtime-parents.json').read_text())
P = {}
world = {}
for key, parent in parents.items():
    i = int(key)
    local = Matrix([bones[i]['rot'][j:j+3] for j in (0,3,6)]).transposed().to_4x4()
    local.translation = bones[i]['pos']
    world[i] = world[parent] @ local if parent >= 0 else local
    P[i] = world[i].translation


form = DressForm(P)
mask = FaceBlock(form)


def xyz(p):
    x,y,z = p
    return x,-z,y


def material(name, rgb, finish, roughness, metal=0., *, weave_scale=None):
    m = bpy.data.materials.new(name)
    color = swatch(rgb)
    m.diffuse_color = color
    m['ming_finish'] = int(finish)
    m.id_properties_ui('ming_finish').update(min=0,max=7,description='Linen, satin, leather, steel, copper, skin, polished, hair')
    m.metallic = metal
    m.roughness = roughness
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    for key,value in [('Base Color',color),('Metallic',m.metallic),('Roughness',m.roughness)]:
        bsdf.inputs[key].default_value = value
    surface(m,finish.layer,weave_scale)
    preview_wear(m)
    return m


ink = material('墨缎',0x24272a,Finish.SATIN,.54)
cloth = material('靛青麻',0x394248,Finish.CLOTH,.81)
slate = material('霜灰绫',0x8e9088,Finish.SATIN,.59)
wrap = material('旧绑腿',0x515453,Finish.CLOTH,.86)
black = material('乌发',0x16141c,Finish.HAIR,.53)
silk = material('绛红',0x762321,Finish.SATIN,.53)
red = material('朱砂绦',0xb53b27,Finish.SATIN,.62)
hide = material('烟棕革',0x362a27,Finish.LEATHER,.56)
lacquer = material('棕红大漆',0x812e24,Finish.POLISHED,.28)
gilt = material('鎏铜',0xa68556,Finish.COPPER,.31,.98)
brass = material('暗铜',0x72573c,Finish.COPPER,.45,.89)
steel = material('刃银',0x8c9695,Finish.STEEL,.24,.99)
iron = material('玄铁',0x444c50,Finish.STEEL,.39,.92)
blue = material('鸦青铁',0x2c3134,Finish.STEEL,.46,.84)
jade = material('青玉',0x72b5a3,Finish.POLISHED,.25)
skin = material('面',0xb97c59,Finish.SKIN,.49)
skin_nodes(skin)
skin['complexion']=True
courier_skin = material('驿卒·面部',0xb97c59,Finish.SKIN,.49)
skin_nodes(courier_skin,True)
courier_skin['complexion']=True
ash = material('灰鬓',0x413635,Finish.HAIR,.47)
umber = material('棕发',0x251e1b,Finish.HAIR,.38)
root = material('发根',0x140f0e,Finish.HAIR,.44)
lash = material('睫',0x271915,Finish.HAIR,.55)
rim_skin = material('眼轮匝肌',0x945842,Finish.SKIN,.51)
crease_skin = material('睑褶',0x824b3b,Finish.SKIN,.55)
waterline = material('泪阜',0x995b4c,Finish.POLISHED,.25)
pupil = material('瞳仁',0x120f0e,Finish.POLISHED,.18)
indigo = material('藏蓝绢',0x19212a,Finish.SATIN,.6)
thread = material('金棕绣线',0x9e7950,Finish.SATIN,.52)
stitch_silk = material('素银绣线',0xa19a83,Finish.SATIN,.48)
edgecloth = material('藏青包边',0x141b22,Finish.CLOTH,.72)
lid = material('眼睑',0x803e30,Finish.SKIN,.57)
iris = material('虹膜',0x42271e,Finish.POLISHED,.23)
eye_white = material('眼白',0x887668,Finish.POLISHED,.34)
welt = material('蜡线',0x866343,Finish.CLOTH,.70)
charcoal = material('绗缝布',0x313238,Finish.CLOTH,.79)
facing = material('黛青缎缘',0x34404a,Finish.SATIN,.55)
piping = material('褪色丝绦',0x876e51,Finish.SATIN,.62)
dark_steel = material('淬铁',0x323439,Finish.STEEL,.34,.94)
linen = material('旧绢',0xd4c59f,Finish.SATIN,.68)
madder = material('褪茜绢',0x922f24,Finish.SATIN,.64)
selvedge = material('茜绢边纱',0xc07948,Finish.CLOTH,.74)
repair = material('补缀麻',0x4e5050,Finish.CLOTH,.87)
flax = material('本色麻线',0xa59376,Finish.CLOTH,.78)
post_blue = material('驿衣·灰靛',0x344c54,Finish.CLOTH,.78)
bandana = material('扎巾·靛染',0x29404a,Finish.CLOTH,.75)
headcloth = material('头带·洗旧靛布',0x2f4249,Finish.CLOTH,.87,weave_scale=1.48)
selvage_yarn = material('头带·靛灰缝线',0x65716f,Finish.CLOTH,.82)
flag = material('旧驿旗·土黄',0xb18a51,Finish.CLOTH,.84)
flag_ink = material('旧驿旗·烟墨',0x473628,Finish.CLOTH,.83)
saddle = material('马具·栗皮',0x5d3825,Finish.LEATHER,.53)
gusset = material('带扣·熟皮',0x412921,Finish.LEATHER,.65)
oilcloth = material('文袱·灰褐麻',0x908369,Finish.CLOTH,.79)
board = material('文夹·桐木',0x674128,Finish.CLOTH,.61)
grain = material('文夹·木理',0x432c1e,Finish.CLOTH,.69)
hemp = material('文夹·搓麻绳',0xc5a778,Finish.CLOTH,.87)
seal = material('文夹·朱印',0x9f3627,Finish.CLOTH,.8)
for strand in (black,ash,umber,root,lash):
    bsdf=strand.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Anisotropic'].default_value=.53
    bsdf.inputs['Coat Weight'].default_value=.09
    bsdf.inputs['Coat Roughness'].default_value=.36
parts = {}
COL = bpy.data.collections.new('01 · 夜行')
scene.collection.children.link(COL)


def mix(i,j,t):
    t = max(0.,min(1.,t))
    return {i:1-t,j:t}


def spine(p):
    return mix(10,17,(p[1]-1.5)*2.4)


def begin():
    global pts, polys, colors, weights, panels, ends, weave_uvs
    panels,ends,weave_uvs=[],[],[]
    pts,polys,colors,weights = [],[],[],[]


def vertex(point, bind):
    pts.append(xyz(point))
    if callable(bind):
        bind = bind(point)
    weights.append({bind:1.} if isinstance(bind,int) else bind)
    return len(pts)-1


def face(v, mat):
    polys.append(v)
    colors.append(mat)


def grid(rows, mat, bind, closed=True, cap=True):
    rings = [[vertex(p,bind) for p in row] for row in rows]
    n = len(rings[0])
    for a,b in zip(rings,rings[1:]):
        for j in range(n if closed else n-1):
            k = (j+1)%n
            face((a[j],a[k],b[k],b[j]),mat)
    if closed and cap:
        face(tuple(reversed(rings[0])),mat)
        face(tuple(rings[-1]),mat)


def loft(mat,bind,levels,n=20,pleat=0,span=None):
    """Elliptical sections (y, width radius, depth radius, z offset, x offset)."""
    rows = []
    for y,rx,rz,z,x in levels:
        row = []
        for i in range(n):
            a = (span[0]+span[1]*i/(n-1)) if span else tau*i/n
            k = 1 + pleat*(sin(7*a+2*y)+.6*cos(11*a-y))
            row.append((x+rx*sin(a)*k,y,z+rz*cos(a)*k))
        rows.append(row)
    grid(rows,mat,bind,not span)


def pipe(mat,bind,path,r,n=8,squash=1):
    path = list(map(V,path))
    rows = []
    for j,p in enumerate(path):
        t = (path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
        ref = V((0,0,1)) if abs(t.z)<.95 else V((0,1,0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        radius = r[j] if isinstance(r,(list,tuple)) else r
        rows.append([p+radius*(u*cos(i*tau/n)+v*sin(i*tau/n)*squash) for i in range(n)])
    grid(rows,mat,bind)


def bead(mat,b,p,r,depth=1,h=1,n=10):
    x,y,z = p
    loft(mat,b,[(y+r*h*t,r*k,r*k*depth,z,x) for t,k in
                ((-.96,.26),(-.57,.82),(0,1),(.57,.82),(.96,.26))],n)


def disk(mat,b,centre,r,axis=(0,0,1),n=12):
    p = V(centre)
    t = V(axis).normalized()*r
    pipe(mat,b,[p-t*.22,p,p+t*.24],[r*.95,r,r*.85],n)


def fabric(rows,mat,bind,kind):
    """Bind the simulation lattice by mesh vertex, including pinned row 0.
    Edging, embroidery and frayed fibres are linked to the nearest node.
    """
    first=len(pts)
    grid(rows,mat,bind,False)
    panels.append((first,len(pts),kind,len(rows),len(rows[0])))
    ends.append(len(pts))


def stitch():
    ends[-1]=len(pts)


def mend(row,col,height,width,mat,bind,normal):
    # A darn replaces the existing cloth cells. This keeps the patch and
    # its thread attached even when two neighbouring folds slide past.
    start,stop,_,h,w=panels[-1]
    assert row+height<h and col+width<w
    # A shallow step in the cut breaks up the straight edge of the patch.
    occupied={(i,j) for i in range(height) for j in range(width)}
    occupied.remove((0,width-1))
    first=len(polys)-(h-1)*(w-1)
    for i,j in sorted(occupied):
        colors[first+(row+i)*(w-1)+col+j]=mat
        for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
            if (i+di,j+dj) in occupied:continue
            # Two short overcast stitches. The needles dip below the surface
            # at the ends, leaving only the raised centre of each loop.
            def point(u,v):
                a=start+(row+i)*w+col+j
                def vertex_at(index):
                    x,z,y=pts[index]
                    return V((x,y,-z))
                p=vertex_at(a).lerp(vertex_at(a+1),u)
                q=vertex_at(a+w).lerp(vertex_at(a+w+1),u)
                return p.lerp(q,v)
            for n in (0,1):
                along=-.24+.48*n+.055*sin(i*13+j*5+n)
                thread_path=[]
                for t in (-1,0,1):
                    u=.5+dj*(.47+.145*t)-di*(along+.05*t)
                    v=.5+di*(.47+.145*t)+dj*(along+.05*t)
                    thread_path.append(point(u,v)+normal*(.0038-.004*t*t))
                pipe(flax if (i+j+n)%5 else welt,bind,thread_path,.0016,4)


def mark_fabric(me):
    from mathutils.kdtree import KDTree
    if not panels:return
    tag=me.attributes.new('MingFabric','INT','POINT')
    for index,(start,stop,kind,h,w) in enumerate(panels):
        assert 1<h<256 and 1<w<256
        tree=KDTree(stop-start)
        for j in range(start,stop):
            r,c=divmod(j-start,w)
            key=kind<<24 | (index+1)<<16 | r<<8 | c
            tag.data[j].value=key
            tree.insert(pts[j],j)
        tree.balance()
        for j in range(stop,ends[index]):
            nearest=tree.find(pts[j])[1]
            tag.data[j].value=-tag.data[nearest].value


def finish(slot,kind,label,skin_count=0,rest=None):
    me = bpy.data.meshes.new(label)
    me.from_pydata(pts,[],polys)
    assert not me.validate(), label
    ids = {mat:k for k,mat in enumerate(dict.fromkeys(colors))}
    for mat in ids:
        me.materials.append(mat)
    for f,mat in zip(me.polygons,colors):
        f.material_index = ids[mat]
        f.use_smooth = len(f.vertices)==4 or mat==courier_skin
    mark_fabric(me)
    if skin_count:
        complexion(me,skin_count,rest)
    me.update()
    project(me)
    weather(me,panels)
    if weave_uvs:
        uv=me.uv_layers.active.data
        wear=me.color_attributes['MingWear'].data
        for first,coords,start,gains in weave_uvs:
            for i,st in enumerate(coords,me.polygons[first].loop_start):
                uv[i].uv=st
            for i,gain in enumerate(gains,start):
                r,g,b,a=wear[i].color
                wear[i].color=(r*gain,g*gain,b*gain,a)
    obj = bpy.data.objects.new(label,me)
    COL.objects.link(obj)
    groups = {}
    for j,w in enumerate(weights):
        for i,v in w.items():
            if v < 1.e-6:
                continue
            if i not in groups:
                groups[i] = obj.vertex_groups.new(name=bones[i]['name'])
            groups[i].add([j],v,'REPLACE')
    obj['slot'],obj['armor'] = slot,kind
    parts[slot,kind] = obj


def eyes_and_brows(s,exposed=False):
    """Corneal bulge, shaded limbus, lid rolls and staggered eyebrow hairs."""
    def eye_at(t,v=0):
        arch=max(0,sin(t*pi))**.77
        x=.023+.042*t
        y=2.3658+.0043*t+v*arch*(.0057 if v>0 else .0048)
        z=.0872-.0056*t+.0092*arch-.0013*arch*v*v
        if exposed:
            # Seat the very ends of the eyelids within the canthi.
            z-=.00135*(1-arch)+.0018*arch
            y-=.001*arch*max(0,v)
        return V((s*x,y,z))
    cols=[(j+.03)/32.06 for j in range(33)]
    grid([[eye_at(t,v) for t in cols[::s]] for v in (-1,-.6,0,.5,1)],eye_white,29,False)
    # Follow the ocular surface and stop at the lids. The upper lid
    # occludes the top of the iris even at oblique viewing angles.
    def iris_at(a,r,h):
        t=.468+r*cos(a)/.042
        arc=sin(pi*t)**.77
        dy=r*sin(a)+.00068-(t-.468)*.0043
        v=max(-.994,min(.994,dy/(arc*(.0057 if dy>0 else .0048))))
        return eye_at(t,v)+V((0,0,h))
    for material0,r0,r1,h in ((pupil,.0072,.0083,.00046),(iris,.0035,.00726,.00054),
                               (pupil,.0001,.00357,.00068)):
        grid([[iris_at(tau*j/36,r,h) for j in range(36)] for r in (r0,(r0+r1)/2,r1)],
             material0,29,True,False)
    bead(linen,29,eye_at(.489-.063*s,.415)+V((0,0,.00095)),.00071,.37,1.11,9)
    bead(waterline,29,eye_at(.086 if exposed else .046)+V((0,0,.0004)),.0021,.7,.57,9)
    for sign in (1,-1):
        def roll(t,f):
            p=eye_at(t,sign)
            h=(.009 if sign>0 else .007)*(.31+.69*sin(t*pi))
            target=p.y+sign*h
            z=mask.face_z(p.x,target)
            if exposed:
                return V((p.x,p.y+sign*h*f,p.z*(1-f)+(z-.0013)*f+.00076*sin(f*pi)))
            return V((p.x,p.y+sign*h*f,p.z*(1-f)+(z-.00032)*f+.00134*sin(f*pi)))
        grid([[roll(t,f) for t in cols[::s*sign]] for f in (0,.11,.25,.39,.55,.74,1)],
             rim_skin,29,False)
        pipe(lash if sign>0 else waterline,29,[roll(t,.025) for t in cols],
             [(.00024+.00104*sin(t*pi))*(1 if sign>0 else .52) for t in cols],5)
        pipe(crease_skin,29,[roll(t,.708) for t in cols],
             [.00011+(.00053 if sign>0 else .00022)*sin(t*pi) for t in cols],4)
    # Short crow's feet follow the outer orbit, broken toward the temple.
    for line in range(3):
        path=[]
        for j in range(12):
            t=j/11
            x=s*(.061+.019*t-.003*line)
            y=2.3688-.0031*line+(.0033-.004*line)*t+.0008*sin(4*t+line)
            path.append((x,y,mask.face_z(x,y)+.00011))
        pipe(crease_skin,29,path,[.00008+.00028*sin(pi*j/11) for j in range(12)],4,.7)
    for i in range(20):
        t=.17+.79*i/20
        p=eye_at(t,1)
        pipe(lash,29,[p,p+V((s*.0017,0,.0026)),p+V((s*.0035,.0009,.0046+.0008*sin(23*i)))],
             [.00039,.00026,.00007],4)
    def brow(t,v):
        x=s*(.0117+.077*t)
        width=.0012+.00374*sin(t*pi)**.61
        y=2.3841+.0119*sin(2.17*t)-.0059*t**4+width*v
        return V((x,y,mask.face_z(x,y)+.00067+.00042*(1-v*v)))
    grid([[brow(.051+.909*t/28,v) for t in range(29)[::s]] for v in (-.59,0,.51)],umber,29,False)
    for i in range(106):
        t=(i+.46+.36*sin(i*53))/115
        stagger=sin(17.18*i+s)*.57+.345*cos(i*3.89)
        size=.000397+.000136*cos(i*1.53)
        def hair(f):
            slant=(.994-.91*t)*(.89+.42*sin(i*6.96))-.77*stagger
            p=brow(min(1,t+f*(.038+.082*t)),stagger+slant*(f-.42)+.117*sin(pi*f))
            return p+V((0,0,.00043+.00049*sin(f*pi)))
        pipe((root,umber,black,umber,root,ash)[i%6],29,[hair(f/3) for f in range(4)],
             [size*.61,size,size*.74,.00007],4)


def temple_locks(s,k):
    # Hair is combed under the headwear and forks at the temple. Each lock
    # has a dark core, narrower glints and separate tapered flyaways.
    for group in range(6):
        q=group/5
        long=group in (1,2,3)
        length=(.193+.086*q if long else .119+.053*q)*(1 if k!=1 else .62)
        def curve(t):
            u=smooth(t/.44)
            x=.057+.028*q+(.038-.019*q)*u+.004*sin(7*t+group*.78)
            z=.092-.031*q-.046*u+.021*t+.008*sin(5*t+q)
            y=2.453+.012*sin(group*5)-length*t
            if not long:z-=.057*t*t
            if k==0:
                # Let the locks descend from under the hem instead of
                # piercing it halfway up the temple or disappearing in skin.
                angle=s*(.875+.422*q)
                hem=wrap_point(angle,0)
                anchor=wrap_point(angle,.071,-.008+.013*smooth((hem.y+.013-y)/.034))
                tuck=smooth((y-anchor.y+.076)/.064)
                x+=(s*anchor.x-x)*tuck
                z+=(anchor.z-z)*tuck
            if k==2:
                # Sweep the part under the hair band instead of through it.
                z-=.019*(1-smooth((2.441-y)/.022))
                x-=.006*(1-smooth((2.441-y)/.022))
                if 2.387<y<2.427:
                    z=max(z,mask.face_z(s*x,y)+.003)
            x+=.008*t*t
            return V((s*x,y,z))
        steps=[j/14 for j in range(15)]
        for i in range(11):
            delta=sin((group+3)*17+i*2.47)
            base=.0051 if i==0 else .00128 if i<4 else .00054 if i<9 else .00032
            path=[]
            for t in steps:
                p=curve(t*(1+.082*delta))
                if i:
                    w=sin(i*5.04+group)
                    if i>=9:
                        p+=V((-.014*s*sin(t*pi)*delta,.004*w,.009*sin(t*pi)))
                    p+=V((s*delta*(.004+.004*t),.003*w,
                          (.003+.003*w)*(1-.56*t)+.003*t*cos(8*t+i)))
                path.append(p)
            pipe((root,black,umber,root,ash,black,umber,root,black,umber,root)[i],29,
                 path,[base*(.04+1.09*(1-t)**.61) for t in steps],5 if i<3 else 4,.71)
    # Fine roots are laid against the actual temple. Follow the turn
    # behind the brow without occluding the ear or the lower eyelid.
    for i in range(23):
        q=i/22
        def rootlet(t):
            x=s*(.074+.019*q+.007*t+.0013*sin(9*t+31*q))
            y=2.42+.014*q-t*(.051+.018*q+.009*cos(5*i))
            if k==0:
                start=wrap_point(s*(.84+.48*q),.071,-.004)
                return (start.x+s*(.012*t+.005*sin(t*pi)),
                        start.y-(.044+.012*q+.005*cos(5*i))*t,
                        start.z-.012*t-.007*t*t+.0013*sin(5*t+i))
            return (x,y,mask.face_z(x,y)+.0012+.00073*sin(4*t+i))
        pipe((root,umber,ash,black)[i%4],29,[rootlet(j/9) for j in range(10)],
             [.00136*(1-.96*j/9) for j in range(10)],4)
    # Curve the hairline around the pinna. The hair flows toward the nape
    # in overlapping locks with tapered tips, a few escaping the tied bundle.
    def scalp(t,q):
        edge=1.03+.83*smooth((t-.173)/.255)-.41*smooth((t-.62)/.35)
        a=edge+(pi-edge)*q
        r=.109-.026*smooth((t-.4)/.54)
        depth=.153-.044*smooth((t-.22)/.75)
        # Tuck the root under the low back of the courier's headband.
        tuck=.028*smooth((.4-t)/.27) if k==0 else 0
        return V((s*(r-tuck)*sin(a),2.493-.307*t+.021*t*cos(a)-tuck,
                  -.051+(depth-tuck)*cos(a)))
    grid([[scalp(t/23,i/26) for i in range(27)[::-s]] for t in range(24)],root,29,False)
    # Roll the edge of the hair cap back onto the skin above the ear.
    def rootline(t,f):
        p=scalp(t,0.)
        return p.lerp(V((p.x*.62,p.y,p.z-.011)),f)
    grid([[rootline(t/28,f) for f in (0,.33,.67,1)] for t in range(29)],root,29,False)
    for i in range(52):
        q=(i+.23)/53
        length=.894+.071*q+.077*sin(5.12*i)
        def nape(t):
            f=t*length
            a=q+.051*sin(3.28*t+i*.21)+.091*t*(1-q)
            p=scalp(f,a)
            out=V((p.x,0,p.z+.051)).normalized()
            p+=out*(.002+.0016*sin(i*3.78)+.003*sin(t*pi*1.72+i))
            return p
        pipe((root,umber,black,umber,root)[i%5],29,[nape(j/12) for j in range(13)],
             [(.0027+.0012*sin(i*2.14))*(1-(j/12)**2)+.00014 for j in range(13)],5,.57)


def face_cover(k):
    """Fitted lining, bound hem, two rear bands and the garrison face guard."""
    def sheet(mat,point,cols,rows):
        grid([[point(t,u) for u in cols] for t in rows],mat,29,False)
    cloth_mat=(edgecloth,hide,indigo)[k]
    braid=(facing,hide,thread)[k]
    across=[i/44 for i in range(-44,45)]
    rise=[i/40 for i in range(41)]
    point=mask.point
    start,first=len(pts),len(polys)
    sheet(cloth_mat,point,across,rise)
    if '--loft-head' not in sys.argv:
        mask.check_lining([(x,y,-z) for x,z,y in pts[start:]],
                           [tuple(i-start for i in face) for face in polys[first:]])
    for edge in (0,1):
        def welt_point(t,u):
            return point(edge+(1-2*edge)*t*.049,u,.00089+.00066*sin(t*pi))
        sheet(braid,welt_point,across,(0,.24,.7,1))
        pipe(ink if k!=2 else brass,29,[point(edge,u,.00017) for u in across],.00152,6)
        # Backstitch through the turn-under on each side of the bridge.
        for i in range(52):
            path=[welt_point(.60,-1+2*(i+q)/52)+V((0,0,.00039)) for q in (.08,.45,.78)]
            pipe((piping,welt,stitch_silk)[k],29,path,.00043,4)
    for side in (-1,1):
        # Wrap the straps behind the ear, above and below the lobe.
        for hi in (0,1):
            def band(t,v):
                root=point(.18+.63*hi+.095*v,side)
                a=1.32+(pi-1.32)*t
                dz=(-.039+(.118+.026*hi)*cos(a))
                target=V((side*(.094+.018*hi)*sin(a),
                          2.26+.034*hi+.017*t+.007*v-.011*sin(t*pi),dz))
                return root.lerp(target,smooth(t/.145))
            sheet(edgecloth if k!=2 else indigo,band,(-1,0,1),[j/23 for j in range(24)])
        pipe(braid,29,[point(t,side,.0006) for t in rise],.00165,6)
        if k!=1:
            # A bias dart and its paired stitch line terminate under the cheek.
            def dart(t,u):
                return point(.073+.797*t,side*(.27+.54*t-.084*sin(pi*t)+u),.00091)
            pipe(braid,29,[dart(t,0) for t in rise],.0013,5)
            for j in range(19):
                pipe(piping if k==0 else thread,29,[dart((j+f)/19,.023) for f in (.16,.52,.83)],.00049,4)
            if k==2:
                for j in range(6):
                    def wave(t):
                        u=.072+.12*(j+t)
                        return point(.099+.074*sin(pi*t)**2,side*u,.00101)
                    pipe(thread,29,[wave(i/10) for i in range(11)],.00092,5)
        else:
            # Flanged cheek plates leave actual gaps over the dark lining.
            # The upper flange tracks the malar bone and clears the lower lid.
            for j in range(4):
                def plate(t,u):
                    a=.049+u*.878
                    h=.084+.216*j+.185*t+.051*u+.026*sin(pi*u)
                    return point(h,side*a,.0028*(1-t)+.0019*sin(pi*t),True)
                us=[i/32 for i in range(33)]
                sheet(iron if j%2 else blue,plate,us[::side],(0,.08,.27,.55,.86,1))
                pipe(brass if j in (0,3) else dark_steel,29,[plate(.026,u) for u in us],.0017,6)
                for u in (.126,.866):
                    bead(brass,29,plate(.47,u),.00275,.87,1,9)
        p=point(.71,.889*side,.006)
        bead(brass,29,p,.0051,1,1,12)
    if k==1:
        def ridge(t,u):
            width=.067+.075*t**5+.031*(1-t)**4
            return point(.053+.908*t,width*u,.0024+.002*(1-abs(u)),True)
        sheet(dark_steel,ridge,(-1,-.72,-.25,0,.25,.72,1),rise)
        for s in (-1,1):
            pipe(brass,29,[ridge(t,s*.91) for t in rise],.00151,5)
    # A separate neck wrap bridges the jaw and coat. Blend its bottom
    # toward the neck joint to let the head turn without lifting the collar.
    def neck(p):
        return mix(26,29,smooth((p[1]-2.12)/.111))
    def scarf(t,a):
        y=2.084+.161*t-.027*cos(a)*(1-t)+.009*sin(2*a+.73)*t
        z=-.073+.011*t
        r=.134-.051*t+.009*sin(15*t-3.1*sin(a)+.34)+.003*sin(5*a+.4)
        return (r*sin(a),y,z+(r+.026)*cos(a))
    angles=[i*tau/64 for i in range(64)]
    grid([[scarf(j/28,a) for a in angles] for j in range(29)],(edgecloth,hide,indigo)[k],neck,True,False)
    for j in range(2):
        def turnover(a,t):
            h=.29+.245*j+.222*t+.091*sin(a*2+j)
            p=V(scarf(h,a))
            return p+V((sin(a),0,cos(a)))*(.007+.009*sin(t*pi))
        grid([[turnover(a,t) for a in angles] for t in (0,.18,.4,.68,.86,1)],
             (edgecloth,hide,indigo)[k],neck,True,False)
        pipe((edgecloth,hide,facing)[k],neck,[turnover(a,.94) for a in angles+[tau]],.0022,6)


def bias_strip(rows,closed=False):
    """Unroll the weave by distance. Place the loop seam under the knot."""
    start=len(polys)
    base=len(pts)
    grid(rows,headcloth,29,closed,False)
    n=len(rows[0])
    def cumulative(path):
        lengths=[0.]
        for a,b in zip(path,path[1:]):
            lengths.append(lengths[-1]+(a-b).length)
        return lengths
    # Use one length for all warp threads. Folds compress the weft but
    # don't slide the print or reverse its direction at the temples.
    centre=rows[len(rows)//2]
    u=cumulative(centre+centre[:1] if closed else centre)
    v=cumulative([row[n//2] for row in rows])
    uv=[]
    for y,h in zip(v,v[1:]):
        for x,w in zip(u,u[1:]):
            uv.extend(((x,y),(w,y),(w,h),(x,h)))
    # Uneven dye take-up across warp courses. Damp darkens the lower seam,
    # while the repeated turn of the selvage leaves a rubbed, paler edge.
    gains=[]
    for j,y in enumerate(v):
        t=y/v[-1]
        for x in u[:n]:
            shade=.041*sin(641*y+.8*sin(22*x))+.045*cos(218*y+sin(51*x))
            tide=exp(-((t-.122-.027*sin(45*x))/.092)**2)
            edge=exp(-((min(t,1-t)-.072)/.022)**2)
            gains.append(1+shade-.22*tide+.34*edge)
    weave_uvs.append((start,uv,base,gains))


TIE=pi+.35


def wrap_point(a,t,offset=0):
    # One length of linen, with two turned-under edges. Interpolate the
    # forehead and occipital profiles over compressed hair, then incline
    # the entire strip towards the tie instead of undulating each edge.
    draw=((1+cos(a-TIE))*.5)**6
    cinch=draw**23
    centre=2.433+.0165*cos(a)+.0063*sin(a-.38)-.006*draw
    height=.073+.0023*sin(2*a+.2)-.029*draw-.018*cinch
    # A gently biased cut. Keep both edges under tension, with only a
    # little waviness at the selvage that turns under behind the ear.
    y=centre+(t-.5)*height+.00044*sin(9*a+t)*abs(2*t-1)**6
    # Each compression fold starts at the tie, flattens at a temple and
    # dies out across the brow. The troughs are narrower than the ridges.
    f=t-.298-.147*sin(a-.45)-.015*cos(3*a)
    g=t-.71+.119*sin(a+.7)
    lower=.25+.72*(.5-.5*cos(a+.89))+.33*draw
    upper=.15+.79*(.5-.5*cos(a-1.02))+.37*draw
    relief=lower*(.0031*exp(-((f+.079)/.072)**2)-.0024*exp(-(f/.044)**2))
    relief+=upper*(.0028*exp(-((g-.078)/.087)**2)-.00185*exp(-(g/.041)**2))
    pleat=.00182*draw*cos(t*5*pi+.75)
    lift=offset+pleat+.015*cinch+relief*smooth(t/.15)*smooth((1-t)/.16)
    taper=smooth((y-2.416)/.089)
    rx=.114-.011*taper
    rz=.153+.002*cos(a)-.023*taper
    # Round off the skull's corners, preserving the breadth of the brow.
    pad=.0033*sin(2*a)**2
    return V(((rx+pad+lift)*sin(a),y,-.044+(rz+pad+lift)*cos(a)))


def compress_roots(first):
    # Project the *finished* locks, including their width and flyaways,
    # inside the linen, blending out the pressure just below the selvage.
    for i in range(first,len(pts)):
        x,minus_z,y=pts[i]
        if y<2.341:continue
        z=.044-minus_z
        a=atan2(x*1.34,z)
        low=wrap_point(a,0).y
        t=(y-low)/(wrap_point(a,1).y-low)
        if t<-.55:continue
        shell=wrap_point(a,min(1.,max(0.,t)),-.007)
        allowed=(shell.x**2+(shell.z+.044)**2)**.5
        radius=(x*x+z*z)**.5
        if radius>allowed:
            factor=1-(1-allowed/radius)*smooth((y-low+.021)/.019)
            pts[i]=(x*factor,.044-z*factor,y)


def head_wrap():
    point=wrap_point
    # Turn the selvage behind the face of the band. The short-return
    # section reads as a cut cloth edge rather than a separate round cord.
    hem=[(.067,-.0036),(.012,-.0026),(0,-.00145),(.004,-.00028),(.022,.00037)]
    section=hem+[(i/25,0) for i in range(1,25)]+[(1-t,r) for t,r in reversed(hem)]
    angles=[TIE+tau*i/100 for i in range(100)]
    bias_strip([[point(a,t,r) for a in angles] for t,r in section],True)
    # Intermittent, almost tone-on-tone running stitches in the lower hem.
    for i in range(94):
        a=TIE+tau*(i+.13*sin(i*3.3))/94
        if cos(a-TIE)>.91 or i%17==4:continue
        t=.057+.005*sin(4.7*i)
        path=[point(a+s*(.039+.005*sin(i)),t+.004*s,h)
              for s,h in ((0,-.00024),(.5,.00038),(1,-.0002))]
        pipe(selvage_yarn,29,path,[.00019,.00043,.00017],4,.74)
    # Pulled warp ends near the folds in the lower edge. Leave the brow clear.
    for i in range(27):
        a=TIE+(-1)**i*(.54+.62*(1+sin(i*5.7)))
        path=[point(a+.046*t,.007-.011*sin(pi*t)+.004*cos(i)*t,
                    .0006*sin(pi*t)) for t in (0,.31,.63,1)]
        pipe(selvage_yarn,29,path,[.00011,.00019,.00013,.000035],3)


def nape_tie():
    # Both ends flatten under a transverse tuck; the outer fold bears
    # over the first one and turns back between the hanging ends.
    a=TIE
    knot=wrap_point(a,.49,-.015)
    along=V((cos(a),0,-sin(a)))
    out=V((sin(a),0,cos(a)))
    up=V((0,1,0))
    # The short end doubles back through the loop. The inner roll closes
    # the hollow visible from the side and turns into the two loose tails.
    def roll(t,u):
        r=(.016+.0018*sin(3*t+u))*(1-.52*u**6)
        y=r*cos(t)
        return knot+along*(.021*u-.41*y)+up*y+out*(.012+r*sin(t))
    grid([[roll(tau*i/16,j/4) for i in range(16)] for j in range(-4,5)],headcloth,29)
    def tuck(t,u):
        # Wrap all the way underneath, where the ends feed into the knot.
        r=1+.095*cos(5*u+t)+.052*sin(8*u-2*t)
        y=.024*cos(t)*r+.005*u
        x=.018*u-.41*y+.002*sin(3*t)
        z=.013+.019*sin(t)*r-.002*u*u
        return knot+along*x+up*y+out*z
    bias_strip([[tuck(tau*i/20,j/5) for i in range(20)] for j in range(-5,6)],True)
    for s in (-1,1):
        def tail(t,u):
            width=.009+.018*smooth(t/.34)
            angle=.64*sin(4*t+.94*s)
            x=s*(.006+.064*t)+u*width*cos(angle)+.016*sin(4*t)
            y=-.009-t*(.182+.036*s)+t**5*(.018*u+.002*sin(7*u+2*s))
            z=.011+.044*t+width*u*sin(angle)+(.002+.002*(1-t)**4)*cos(5*u+3*t)
            return knot+along*x+up*y+out*z
        bias_strip([[tail(i/20,j/6) for i in range(21)] for j in range(-6,7)])


def courier_head(face_tree):
    angles=[tau*i/80 for i in range(80)]
    head_wrap()
    # Swept crown, combed into a loose loop above the rear of the wrap.
    def crown(a,t):
        p=wrap_point(a+.38*t,.92,-.0063)
        q=V((.008+.034*sin(a),2.558,-.091+.032*cos(a)))
        return p.lerp(q,t)+V((.013*sin(a),.022,.021*cos(a)))*sin(pi*t)
    grid([[crown(a,t/12) for a in angles] for t in range(13)],root,29)
    for i,a in enumerate(angles):
        radial=V((sin(a),.77,cos(a))).normalized()
        path=[crown(a+.054*sin(4*t+i*.37)+.015*cos(1.7*i),t)
              +radial*(.0005+.0017*sin(8*t+i)-.005*(1-smooth(t/.115)))
              for t in (j/12 for j in range(13))]
        pipe((black,umber,root,ash,root,umber)[i%6],29,path,.00175+.00068*cos(i*2.7),4,.61)

    # Bound topknot. Individual elliptical locks turn over and tuck underneath.
    base=V((.007,2.542,-.089))
    bead(root,29,base+V((0,.037,-.009)),.063,1.11,.88,24)
    for i in range(36):
        a=tau*i/36
        def loop(t):
            w=a+.87*t+.08*sin(5*t+i)
            r=.028+(.038+.005*sin(4*a))*sin(pi*t)
            return base+V((r*sin(w),.003+.082*t+.017*sin(pi*t),r*cos(w)-.021*t))
        pipe((umber,black,root,ash,root)[i%5],29,[loop(j/16) for j in range(17)],
             .005+.002*sin(i*4),5,.69)
    for j in range(4):
        pipe(hide if j!=2 else welt,29,[base+V((.056*sin(a),.007*j+.005*sin(a+j),.057*cos(a)))
             for a in angles+[tau]],.0049,5)
    pin=base+V((0,.044,-.005))
    axis=V((.103,.02,.006))
    pipe(hide,29,[pin-axis,pin,pin+axis],[.004,.007,.008],9)
    bead(brass,29,pin+axis,.010,n=9)
    nape_tie()
    for s in (-1,1):
        # Soft beard shadow carries at distance. Only a few fine tips
        # break the surface at portrait scale, below the nose and chin.
        for i in range(178 if face_tree else 0):
            u=(i*.61803399+.11*s+.069*sin(i*5.8))%1
            v=(i*.377439+.21*sin(15*i))%1
            if i<62:
                x=.003+.038*u
                y=2.291-.012*u+.010*v+.002*cos(i*8)
            else:
                x=.068*u
                y=2.212+.029*v+.036*u**3+.003*sin(i)
            p,n,_,_=face_tree.ray_cast((s*x,y,.19),(0,0,-1),.15)
            if p is None:continue
            d=V((s*(.42+.41*sin(4*i)),-1,.23))*(.0007+.00145*v)
            pipe(ash if i%3 else umber,29,[p,p+d+n*.00027],[.000155,.000027],4)


def head(k):
    begin()
    skin_count=0
    rest=face_tree=None
    if '--loft-head' in sys.argv:
        # Anatomical landmarks are shared with the scale checks. Sculpt the skull
        # in front of the original head pivot so the neck still flexes at C1.
        loft(skin,29,[(CHIN,.038,.061,.028,0),(2.24,.067,.091,.004,0),
                      (2.282,.085,.116,-.014,0),(2.324,.102,.128,-.024,0),
                      (2.35,.109,.132,-.031,0),(2.376,.106,.127,-.035,0),
                      (2.399,.106,.134,-.035,0),(2.454,.109,.131,-.043,0),
                      (2.496,.092,.115,-.046,0),(2.529,.047,.068,-.045,0),
                      (CROWN,.012,.02,-.046,0)],32)
        # Bridge, cheek folds, lids, tear ducts and individual temple locks.
        loft(skin,29,[(2.322,.025,.023,.105,0),(2.348,.018,.028,.103,0),
                      (2.389,.012,.018,.087,0),(2.406,.008,.009,.087,0)],14)
        for s in (-1,1):
            bead(skin,29,(s*.104,2.353,-.048),.019,1.53,2.32)
            def eyelid(t,dy,dz):
                return (s*(.019+.051*t),2.366+.006*t+dy,.094-.022*t*t+dz)
            def arc(f,h):
                return [eyelid(t,f*(sin(t*pi)**.73),h) for t in (i/10 for i in range(11))]
            grid([arc(f,.002) for f in (-.006,.007)],eye_white,29,False)
            bead(iris,29,eyelid(.48,.0005,.0035),.008,.33,.97)
            bead(black,29,eyelid(.48,.0005,.005),.004,.34,.96)
            bead(linen,29,eyelid(.42,.003,.006),.00165)
            pipe(black,29,arc(.007,.004),.0026,5)
            pipe(lid,29,arc(-.006,.003),.0016,5)
            pipe(lid,29,arc(.012,.002),.0012,5)
    else:
        from ming.anatomy import head_surface
        if k==0:
            from mathutils.bvhtree import BVHTree
            positions,polygons,rest=courier_surface()
            face_tree=BVHTree.FromPolygons(positions,polygons)
        else:
            positions,polygons=head_surface()
        ids=[vertex(p,29) for p in positions]
        skin_count=len(positions)
        for f in polygons:
            face(tuple(ids[i] for i in f),courier_skin if k==0 else skin)
        for s in (-1,1):
            eyes_and_brows(s,k==0)
    hair_start=len(pts)
    for s in (-1,1):
        temple_locks(s,k)
    if k==0:
        compress_roots(hair_start)
        courier_head(face_tree)
    else:
        face_cover(k)
    first_hat=len(pts)
    if k==1:
        loft(iron,29,[(2.335,.205,.215,-.045,0),(2.428,.199,.211,-.045,0),
             (2.54,.149,.153,-.045,0),(2.63,.045,.05,-.045,0)],24)
        for i in range(8):
            a=tau*i/8
            pipe(brass,29,[(r*sin(a),y,-.045+r*cos(a)) for r,y in
                           ((.217,2.35),(.215,2.427),(.157,2.54),(.048,2.63))],.009)
        loft(gilt,29,[(2.342,.224,.24,-.031,0),(2.368,.221,.231,-.035,0)])
        for i in range(4):
            y = 2.065+i*.075
            r = .249-.012*i
            loft(blue if i%2 else iron,29,[(y,r,r,-.065,0),(y+.098,r-.023,r-.023,-.065,0)],
                 24,span=(.715,tau-1.43))
            loft(brass,29,[(y,r+.002,r+.002,-.065,0),(y+.012,r,r,-.065,0)],24,span=(.715,tau-1.43))
        # The cheek guard is built on the face block before hat scaling.
        for j in range(20):
            a=tau*j/20
            bead(brass,29,(.224*sin(a),2.355,-.032+.243*cos(a)),.0078,n=8)
        for s in (-1,1):
            for j in range(4):
                h,r=2.065+j*.075,.249-.012*j
                for i in range(3):
                    a=.819+i*.337
                    bead(brass,29,(s*(r-.003)*sin(a),h+.035,-.065+(r-.003)*cos(a)),.008,n=8)
                pipe(hide,29,[(s*(r-t*.023)*sin(.714),h+t*.098,-.065+(r-t*.023)*cos(.714))
                        for t in (0,.4,1)],.006,6)
        pipe(gilt,29,[(0,2.58,-.045),(0,2.73,-.045)],[.055,.019])
        for i in range(31):
            u = .054*sin(i*2.4)
            def plume(t):
                spread=1-exp(-6*t)
                return (u*spread+.027*t*t+.007*t*sin(10*t+i),
                        2.71+.19*t-(.513+.065*cos(i*5))*t*t,
                        -.045-(.313+.03*cos(4*i))*(1-(1-t)**2.23)+.012*t*sin(i+8*t))
            path=[plume(j/18) for j in range(19)]
            pipe((madder,red,silk,silk)[i%4],29,path,
                 [.010+.005*sin(pi*j/18)-.009*(j/18)**3 for j in range(19)],5)
    elif k==2:
        loft(ink,29,[(2.36,.17,.189,-.036,0),(2.505,.175,.18,-.065,0),
                     (2.66,.116,.121,-.145,0),(2.714,.092,.121,-.151,0)],16)
        for j in range(4):
            y = 2.371+j*.029
            loft(brass if j==0 else cloth,29,[(y,.18,.202,-.042,0),(y+.012,.18,.202,-.042,0)])
        for j in range(9):
            a=(j-4)*.27
            x=.162*sin(a)
            pipe(gilt,29,[(x,2.434,.128*cos(a)),(.86*x,2.54,.071*cos(a)),
                 (.6*x,2.666,-.021*cos(a))],[.007,.005,.002],5)
            bead(jade,29,(x,2.452,.14*cos(a)),.01,n=7)
        pipe(gilt,29,[(-.253,2.58,-.11),(.264,2.58,-.11)],.011)
        fastener((0,2.399,.165),29,.046,jade,8)
        for s in (-1,1):
            pipe(slate,29,[(s*.107,2.418,-.17),(s*.182,2.30,-.214),
                 (s*.22,2.08,-.262),(s*.305,1.9,-.344)],[.068,.059,.052,.028],6,.2)
            for j in range(7):
                bead(jade if j==6 else brass,29,(s*.177,2.375-j*.031,.027),.014)
    # Fit the crown band to the temples and flatten tall headwear.
    for i in range(first_hat,len(pts)):
        x,z,y=pts[i]
        sy=(.735,.83,.73)[k] if y>=2.34 else .899
        pts[i]=(x*(.742,.701,.743)[k],.044+(z-.044)*(.755,.798,.815)[k],
                2.399+(y-2.34)*sy)
    # Relax the chin, compensating for the head-up stance in the base idle.
    for i,(x,z,y) in enumerate(pts):
        a=.078
        dy,dz=y-2.29,z-.064
        pts[i]=(x,.064+dz*cos(a)-dy*sin(a),2.29+dy*cos(a)+dz*sin(a))
    finish('Head',TYPES[k],('驿卒扎巾','红缨钵胄','青玉梁冠')[k],skin_count,rest)


def hand_weapon():
    """A single-edged field dao in the R1 Weapon_R bind frame."""
    centre,rotation,u,v=right_grip(P[45])
    along=rotation@v
    # Roll the cutting edge inboard, leaving the flat legible from the
    # slightly elevated selection camera, even at the end of an idle swing.
    edge=rotation@u
    edge=edge*cos(.57)-edge.cross(along)*sin(.57)
    side=edge.cross(along)
    bind=55  # Weapon_R, child of the right-hand attachment chain
    def at(t,x=0,y=0):
        return centre+t*along+x*side+y*edge
    def turn(mat,profile,depth=1,n=24):
        grid([[at(t,r*cos(a*tau/n),depth*r*sin(a*tau/n)) for a in range(n)]
              for t,r in profile],mat,bind)
    turn(hide,[(-.181,.019),(-.15,.021),(-.064,.019),(.076,.019),(.127,.021)])
    # Shallow crossed cord, with clear space for the thumb below the guard.
    for hand in (-1,1):
        pipe(ink if hand<0 else gusset,bind,
             [at(-.154+.265*i/216,.019*cos(a),.019*sin(a))
              for i in range(217) for a in (hand*i*tau/18,)],.0026,5)
    turn(brass,[(-.204,.013),(-.197,.031),(-.185,.036),(-.162,.026),(-.153,.023)],1.22)
    turn(dark_steel,[(-.189,.036),(-.183,.037),(-.179,.035)],1.22)
    turn(brass,[(.104,.022),(.12,.025),(.125,.034)])
    turn(iron,[(.125,.03),(.13,.061),(.135,.068),(.141,.068),(.148,.03)],1.34,40)
    turn(brass,[(.13,.062),(.134,.069),(.14,.069),(.143,.061)],1.34,40)
    turn(brass,[(.144,.018),(.152,.015),(.187,.012)],2.6)
    # Continuous bevels and a recessed fuller on each side. The cutting
    # edge sweeps back faster than the spine over the last handspan.
    sections=[(-1,.52),(-.88,.93),(-.70,.95),(-.59,.75),(-.43,.75),
              (-.34,.96),(.32,.79),(.87,.20),(1,.035)]
    rings=[]
    for i in range(65):
        t=i/64
        tip=max(0.,(t-.82)/.18)
        width=(.041-.008*t)*(1-.987*tip**2)
        depth=.009*(1-.49*t)*(1-.92*tip**3)
        sweep=-.082*t**2.65-.034*tip**2
        ring=[vertex(at(.158+1.04*t,s*d*depth,sweep+y*width),bind)
              for s in (1,-1) for y,d in sections[::s]]
        rings.append(ring)
    bevel=(steel,iron,iron,dark_steel,iron,steel,steel,steel)
    surfaces=bevel+(steel,)+bevel[::-1]+(iron,)
    for a,b in zip(rings,rings[1:]):
        for j,mat in enumerate(surfaces):
            k=(j+1)%len(a)
            face((a[j],a[k],b[k],b[j]),mat)
    face(tuple(rings[-1]),steel)


def cloak(k):
    # Two overlapping bias-cut drops under the dispatch sling.
    shell=(charcoal,silk,cloth)[k]
    lining=(cloth,ink,slate)[k]
    for side in (-1,1):
        length=(1.47,1.23,1.634)[k]*(1 if side<0 else .69)
        def drop(t,u,dz=0):
            scallop=.032*sin(14*u+side)+.014*cos(39*u)+.048*max(0,cos(47*u))**6
            edge=t**6*scallop
            pleat=sin(14*u+1.8*t+side)+.29*sin(31*u-1.17*t)
            x=side*((.272+.253*t)*u+.009+.032*t)-.093*t*t-.023*t*sin(5*t+u)
            y=2.077-.099*u-length*t+.076*t*sin(4*u)+edge
            z=-.266+.112*u*u*(1-t)-.217*t-(.197+.118*(k==2))*t*t+(.011+.032*t)*pleat
            return (x,y,z+dz+(.015 if side>0 else 0))
        def drape(p):
            return mix(17,2,(2.01-p[1])*1.17)
        fabric([[drop(t/26,u/30) for u in range(31)] for t in range(27)],shell,drape,2)
        if side<0 and k!=1:
            mend(15,15,3,6,ink if k==0 else repair,drape,V((0,0,-1)))
        for u in (.018,.953,.985):
            pipe(lining if u!=.953 else brass,drape,[drop(t/26,u,-.004) for t in range(27)],
                 .005 if u!=.953 else .0024,5)
        for i in range(20):
            t=(i+.19)/21
            pipe(welt,drape,[drop(t+.019*j,.924,-.004) for j in (0,1)],.002,4)
        # Couch the lower facing to the panel rather than spanning deep
        # pleats with straight rods. All knots land on warp intersections.
        for row in (21,23):
            for i in range(1,29):
                if (13*i+row+side)%17==0:continue
                p=V(drop(row/26,i/30,-.002))
                q=V(drop(row/26,(i+1)/30,-.002))
                pipe(thread if k==1 else welt,drape,[p.lerp(q,t) for t in (.06,.79)],.0016,4)
        for i in range(51):
            u=(i+.29)/52
            p=V(drop(.992,u))
            tail=.031+.061*(.5+.5*sin(i*19.62))
            pipe(ink if i%4 else shell,drape,
                 [p+V((.009*t*sin(4*t+3*i),-tail*t,-.013*t+.004*sin(6*t)*cos(i)))
                  for t in (0,.28,.62,.84,1)],[.0041,.0038,.0023,.0011,.00038],4)
        stitch()


def fastener(p,bind,size,stone,petals=6):
    # Domed inset with a scalloped metal bezel and a beaded rim. The
    # underplate is deliberately dark so the narrow negative spaces read.
    p=V(p)
    def pos(a,r,z):
        return p+V((sin(a)*r*size,cos(a)*r*size,z*size))
    disk(brass,bind,p,size,n=petals*2)
    disk(dark_steel,bind,pos(0,0,.175),size*.92,n=petals*2)
    for ratio,height,col,r in ((.91,.325,gilt,.049),(.452,.394,brass,.051)):
        pipe(col,bind,[pos(j*tau/48,ratio,height) for j in range(49)],size*r,5)
    for j in range(petals):
        a=j*tau/petals
        def petal(t):
            return pos(a+1.76*sin(t)/petals,.648+.174*cos(t),.365+.028*cos(2*t))
        pipe(gilt,bind,[petal(tau*u/14) for u in range(15)],size*.032,5)
        bead(brass,bind,pos(a+pi/petals,.776,.379),size*.074,n=7)
    disk(gilt,bind,pos(0,0,.36),size*.39,n=petals)
    bead(stone,bind,pos(0,0,.426),size*.329,.74,1.05,16)


def embroidered_scroll(surface,bind,dyed,t0,t1,n):
    # A continuous couched line with opposing unfurling leaves. Work in
    # panel coordinates so the thread follows the changing width and fold.
    def silk_at(t,w):
        a=surface(t,w)
        transverse=surface(t,w+.002)-surface(t,w-.002)
        along=surface(t+.0002,w)-surface(t-.0002,w)
        normal=transverse.cross(along).normalized()
        if normal.z<0:normal.negate()
        return a+normal*.00145
    def stem(q):
        return silk_at(t0+(t1-t0)*q,.21*sin(q*n*tau)-.08)
    pipe(dyed,bind,[stem(i/(n*16)) for i in range(n*16+1)],.00124,5)
    for j in range(n*2):
        s=1 if j%2==0 else -1
        def leaf(t):
            a=t*pi*1.68
            q=(j+.5+.413*sin(a)*(1-.5*t))/(2*n)
            w=-.08+s*(.398-.191*cos(a)*(1-.82*t))
            return silk_at(t0+(t1-t0)*q,w)
        pipe(dyed,bind,[leaf(i/15) for i in range(16)],[.00148-.00098*i/15 for i in range(16)],5)


def belt_work(belt,k):
    fastener(belt(0,.5,.016),10,.067,(lacquer,lacquer,jade)[k],(6,8,6)[k])
    for s in (-1,1):
        for j in range(4):
            a=s*(.387+.356*j)
            def plate(t,u):
                return belt(a+.115*u,.5+t*.182-.02*t*abs(u)**4,.017+.004*(1-u*u)*(1-t*t))
            grid([[plate(t,u) for u in (-1,-.81,-.55,0,.55,.81,1)] for t in (-1,-.74,0,.74,1)],
                 (ink,dark_steel,indigo)[k],10,False)
            pipe(brass,10,[plate(t,u) for t,u in ((-1,0),(-1,.8),(-.8,1),(.8,1),(1,.8),
                 (1,0),(1,-.8),(.8,-1),(-.8,-1),(-1,-.8),(-1,0))],.00265,6)
            for u in (-.774,.774):
                bead(gilt,10,plate(0,u),.004,n=8)
            pipe(gilt if k!=2 else brass,10,[plate(.68*sin(t),.51*cos(t))
                 for t in (j*tau/16 for j in range(17))],.0018,5)
            bead(brass if k!=2 else jade,10,plate(0,0),.006,n=8)
        for j in range(32):
            a=s*(.262+.037*j)
            for t in (.187,.781):
                pipe(welt,10,[belt(a+da,t,.0106) for da in (0,.019)],.00136,4)
    # Side ring and a doubled cord with a small binding below the hitch.
    origin=belt(.79,.29,.045)
    def loop(t):
        return origin+V((.027*cos(t),.032*sin(t)-.026,-.018*cos(t)))
    pipe(brass,10,[loop(tau*i/28) for i in range(29)],.0054,7)
    p=loop(1.5*pi)
    for s in (-1,1):
        def cord(t):
            return p+V((s*.012*cos(3*pi*t)+.009*t,-.078*t,.013*sin(3*pi*t)*s+.013+.019*t))
        pipe((silk,hide,indigo)[k],10,[cord(i/26) for i in range(27)],.0054,6)
    for j in range(4):
        pipe(thread,10,[p+V((.006+.016*sin(a),-.062-.004*j,.031+.013*cos(a)))
                 for a in (u*tau/15 for u in range(16))],.002,5)
    knot=p+V((.006,-.077,.033))
    bead(brass,10,knot,.014,h=1.1,n=12)
    for j in range(16):
        a=tau*j/16
        def tassel(t):
            r=.007+.016*t+.002*sin(7*t+j)
            return knot+V((r*sin(a)+.018*t,-(.168+.009*cos(7*j))*t,
                           r*cos(a)+.052*t+.012*sin(t*pi)))
        pipe((silk if k!=2 else indigo) if j%4 else piping,10,
             [tassel(t) for t in (0,.21,.52,.76,1)],[.004,.005,.005,.004,.0015],5)


def courier_coat(lining):
    # Short padded coat. The opening runs across the breast to the right
    # side seam. Ties, the carrier and rivets all share the fitted section.
    def overlap(t,u):
        a=.49-1.47*smooth(t*1.15)+u*.148
        return lining(2.108-.569*t-.016*u,a,.014+.004*cos(u*pi))
    grid([[overlap(t/36,u/4) for u in range(4,-5,-1)] for t in range(37)],bandana,spine,False)
    for u,col in ((-1,hide),(-.77,piping),(.93,edgecloth)):
        pipe(col,spine,[overlap(t/36,u) for t in range(37)],.002 if col==piping else .005,5)
    for i in range(3):
        t=.238+i*.131
        p=overlap(t,0)
        for j in (-1,1):
            pipe(welt,spine,[overlap(t+.008*j,v/4)+V((0,0,.009))
                             for v in range(-6,7)],.003,5)
        pipe(brass,spine,[p+V((.009*j,.019*j,.014)) for j in (-1,0,1)],[.006,.009,.006],9)
    # A pair of small rib guards cut from blackened lames. Stagger each
    # course under the preceding one, leaving the upper chest flexible.
    for side in (-1,1):
        for row in range(3):
            for i in range(4):
                def plate(t,u):
                    a=side*(.165+.325*i+.153*u)
                    y=1.556+.079*row+.094*t+.015*i+.016*abs(u)**4*(1-t)**3
                    d=.031+.012*(1-t)+.006*(1-u*u)
                    return lining(y,a,d)
                cols=[j*side/5 for j in range(-5,6)]
                grid([[plate(t,u) for u in cols] for t in (0,.08,.44,.87,1)],
                     dark_steel if (i+row)%3 else iron,spine,False)
                pipe(hide,spine,[plate(0,u) for u in cols],.004,5)
                for s in (-1,1):
                    bead(brass,spine,plate(.28,s*.61),.006,n=7)
                    if row==2:
                        pipe(gusset,spine,[plate(t,s*.63) for t in (.64,.97,1.12)],.005,5)
    # Harness shaped around the armhole instead of a straight tube.
    def strap(t,u=0):
        a=profile(t,[(0,.93),(.18,.71),(.39,.21),(.72,-.59),(1,-1.19)])
        y=2.119-.588*t-.025*u
        d=.037+.017*smooth((t-.30)/.15)+.008*sin(pi*t)
        d+=.045*(1-smooth((t-.17)/.12))-.054*smooth((t-.883)/.117)
        return lining(y,a+.103*u,d+.004*(1-u*u))
    grid([[strap(t/48,u/4) for u in range(4,-5,-1)] for t in range(49)],saddle,spine,False)
    for side in (-1,1):
        pipe(gusset,spine,[strap(t/48,side) for t in range(49)],.0048,6)
        for i in range(35):
            p=strap(i/35)
            n=V((p.x,0,p.z-form.center(p.y))).normalized()
            pipe(flax,spine,[strap((i+f)/35,side*.74)+n*.003 for f in (.12,.49,.72)],.00147,4)
    for t in (.258,.331):
        pipe(brass,spine,[strap(t,u/5)+V((0,0,.009)) for u in range(-6,7)],.006,6)
    for u in (-1.18,1.18):
        pipe(brass,spine,[strap(t,u)+V((0,0,.009)) for t in (.258,.293,.331)],.006,6)
    # Fold the strap over the shoulder into the upper document binding.
    def bridge(t,u):
        start=strap(0,u)
        mid=V((.217+.031*u,2.195,-.118))
        end=V((.197+.031*u,1.945,-.307))
        return start.lerp(mid,t).lerp(mid.lerp(end,t),t)+V((0,.073*sin(pi*t),0))
    grid([[bridge(t/24,u/4) for u in range(-4,5)] for t in range(25)],saddle,17,False)
    for s in (-1,1):
        pipe(gusset,17,[bridge(j/24,s) for j in range(25)],.0048,6)
    def return_strap(t):
        start=V((-.108,1.781,-.31))
        mid=V((-.343,1.48,-.184))
        end=form.ring(1.512,-1.434,.038)
        return start.lerp(mid,t).lerp(mid.lerp(end,t),t)
    pipe(saddle,spine,[return_strap(i/18) for i in range(19)],.031,9,.51)


def courier_belt(belt,angles):
    for lo,hi,d,mat in ((0,1,0,bandana),(.113,.884,.008,saddle)):
        grid([[belt(a,lo+t*(hi-lo),d) for a in angles] for t in (0,.14,.5,.86,1)],mat,10,True,False)
    for t in (.15,.85):
        pipe(gusset,10,[belt(a,t,.01) for a in angles+[tau]],.005,6)
    # Double-tongue horse tack buckle. Wrap the excess back through keepers.
    for j in range(-4,5):
        a=j*.632+.045
        if j:
            grid([[belt(a+u*.066,t,.021) for u in (-1,-.73,0,.73,1)]
                  for t in (.023,.19,.47,.77,.97)],gusset,10,False)
            bead(brass,10,belt(a,.73,.023),.007,n=7)
    for s in (-1,1):
        pipe(brass,10,[belt(.36*s,.05+.9*t/8,.023) for t in range(9)],.008,8)
        pipe(brass,10,[belt(.036*j,.5+.45*s,.023) for j in range(-10,11)],.008,8)
        pipe(brass,10,[belt(a,.52+s*.17,.027) for a in (-.36,0,.2)],.005,7)
        for i in range(3):
            bead(ink,10,belt(.78+.12*i,.52+s*.17,.01),.006,n=7)
    # A punched travel token with rounded shoulders and an inset field.
    p=belt(.67,.48,.039)
    for m in (0,1):
        pipe(hide,10,[p+V((.022*cos(a)+.008*m,-.036+.041*sin(a),.016*sin(2*a)))
                      for a in angles+[tau]],.0056,5)
    def token(u,t,z=0):
        return p+V((u*.046+.017*t,-.064-.15*t-.009*abs(u)**4*cos(pi*t),
                    z+.032+.132*t-.023*u))
    for lift,mat,scale in ((0,brass,1),(.004,hide,.82)):
        grid([[token(j/5*scale,.5+(t-.5)*scale,lift) for j in range(5,-6,-1)]
              for t in (0,.09,.32,.69,.94,1)],mat,10,False)
    for t in (.315,.515,.715):
        pipe(thread,10,[token(u,t+.08*abs(u),.007) for u in (-.57,0,.57)],.0036,5)
    bead(brass,10,token(0,.102,.009),.009,n=8)
    # Small forged fire steel in a leather loop on the opposite side.
    p=belt(-.87,.5,.026)
    for s in (-1,1):
        pipe(gusset,10,[p+V((.026*s,.05,0)),p+V((.034*s,-.046,.018)),
                         p+V((.026*s,-.089,.03))],.013,7,.55)
    pipe(iron,10,[p+V((.066*cos(a),-.092+.039*sin(a),.076*cos(a)+.029))
                  for a in (i*tau/32 for i in range(33))],.009,7)


def dispatch_bundle():
    """A cloth-wrapped dispatch between wooden splints, lashed on the bias.
    The paired boards and wrapping follow 明会典, 卷一二一, 急递铺.
    Scale, knot and sling angle are designed for the courier silhouette.
    """
    origin=V((.045,1.86,-.328))
    axis=V((.893,.45,0)).normalized()
    up=V((-axis.y,axis.x,0))
    out=V((0,0,-1))
    def point(x,y,z):
        return origin+axis*x+up*y+out*z
    def corner(x,n):
        return (1 if x>=0 else -1)*abs(x)**n
    # Folded corners swell on either side of the two tight bindings.
    def section(x,a):
        end=smooth((abs(x)-.183)/.039)
        pull=exp(-((abs(x)-.158)/.024)**2)
        fold=.006*sin(8*a+.8*sin(32*x))+.0024*sin(18*a+19*x)
        gather=fold*(.53+.89*end)*(1-.67*pull)
        y=(.127-.014*pull+gather-.012*end)*corner(cos(a),.49)
        z=(.048-.007*pull+gather+.006*end)*corner(sin(a),.55)
        return point(x+end*(.008*sin(5*a)+.006*cos(7*a)),y,z)
    angles=[i*tau/48 for i in range(48)]
    xs=[.22*i/24 for i in range(-24,25)]
    grid([[section(x,a) for a in angles[::-1]] for x in xs],oilcloth,17,True,False)
    for s in (-1,1):
        # Turn the hem inward on the narrow ends instead of a box cap.
        grid([[section(s*.22,a).lerp(point(s*(.213-.016*t),.013*s,.008),t)
               for a in angles[::-s]] for t in (0,.21,.57,.85,.988)],oilcloth,17,True,False)
        face(tuple(range(len(pts)-len(angles),len(pts))),oilcloth)
        for j in range(3):
            a=s*(.38+.266*j)
            pipe(flax if j==0 else repair,17,[section(x,a+.22*sin(7*x+2*j)) for x in xs],
                 .0027,5)
        # The paired slats have bevelled corners and rubbed end grain.
        def slat(x,a):
            return point(x,.066*corner(cos(a),.18),s*.061+.010*corner(sin(a),.23))
        ring=[j*tau/24 for j in range(24)]
        grid([[slat(x,a) for a in ring[::-1]] for x in (-.238,-.234,-.219,-.17,-.09,0,.09,.17,.219,.234,.238)],
             board,17)
        # The underside sits against the mantle. Concentrate the carved
        # streaks on the outward slat, retaining both bevelled boards.
        for i in range(14 if s>0 else 0):
            def streak(t):
                x=-.233+.464*t
                y=.0087*(i-6.52)+.0017*sin(27*x+2*i)+.002*cos(15*x+1.19*i)
                return point(x,y,s*.071)
            pipe(grain if i%4 else welt,17,[streak(j/12) for j in range(13)],
                 [.00041+.0005*sin(j+i)**2 for j in range(13)],4)
        # Ropes bear on the board edges and cinch the material. Individual
        # strands twist around the cord instead of intersecting the fabric.
        for j in (-1,1):
            def cord(a,r=0,twist=0):
                x=.158*s+j*.012+.009*sin(a+.4*s)+r*sin(twist)
                y=(.121+r*cos(twist))*corner(cos(a),.58)
                z=(.081+r*cos(twist))*corner(sin(a),.56)
                return point(x,y,z)
            pipe(welt,17,[cord(a) for a in angles+[tau]],.009,6)
            for strand in (0,1):
                pipe(hemp if strand==0 else flax,17,
                     [cord(a,.006,16*a+strand*pi) for a in (tau*i/96 for i in range(97))],.004,4)
    # Slim paper docket slipped beneath the longitudinal tie. A stamped
    # border and seal are still visible where the ribbon changes direction.
    def docket(t,u):
        return point(.081+.028*u-.012*t,.125-.241*t,
                     .073+.005*cos(u*1.5)-.019*smooth((abs(.5-t)-.276)/.2))
    grid([[docket(i/26,u/4) for u in range(-4,5)] for i in range(27)],linen,17,False)
    for u in (-.82,.82):
        pipe(seal,17,[docket(i/26,u) for i in range(27)],.00155,4)
    # Hand-laid, tapered ink strokes read 火速 from behind. The lower
    # character goes under the binding, like the slip itself.
    def write(top,strokes):
        for i,stroke in enumerate(strokes):
            path=[]
            for a,b in zip(stroke,stroke[1:]):
                for f in (0,.45,.86):
                    x,y=[m+(n-m)*f for m,n in zip(a,b)]
                    path.append(docket(top+.017*y,.69-.136*x-.008*y)+out*.0012)
            x,y=stroke[-1]
            path.append(docket(top+.017*y,.69-.136*x-.008*y)+out*.0012)
            pipe(ink,17,path,[.00046+.00114*sin(pi*(j+.4)/(len(path)+.14))**.56
                              for j in range(len(path))],4)
    write(.172,[[(2,2.6),(2,4),(1,5.4)],[(8.8,2),(7.8,3.6),(6.4,4.5)],
                [(5.2,0),(4.9,3.7),(4,6.4),(2.6,8.1),(0,9.6)],
                [(5,3.9),(6.3,6.8),(8.2,8.7),(10,9.1)]])
    write(.39,[[(.6,.7),(2,2.1)],[(0,4.6),(2,4.1),(1.6,7.6)],
               [(0,9.4),(1.9,7.7),(5,9.1),(10,9.3)],[(2.6,2),(9.9,1.4)],
               [(3.1,3.2),(3.5,5.3)],[(3.3,3.3),(9.3,2.9),(8.9,5),(3.5,5.2)],
               [(6.3,0),(6.2,8.4)],[(6,5.2),(4.7,6.8),(2.9,7.6)],
               [(6.7,5.2),(8,6.5),(9.9,7.5)]])
    grid([[docket(t,u)+out*.002 for u in (-.66,0,.66)] for t in (.71,.78,.855)],seal,17,False)
    for s in (-1,1):
        pipe(linen,17,[docket(t,s*u)+out*.003 for t,u in ((.83,.37),(.74,.37),(.74,.09),(.8,.09))],
             .0016,4)
    # A compact running knot. Free ends use the same cloth solver as the hem.
    p=point(-.046,-.007,.099)
    for s in (-1,1):
        pipe(madder,17,[p.lerp(point(.165*s,s*.023,.088),t)+up*(.006*sin(t*pi))
                        for t in (j/16 for j in range(17))],.008,6,.81)
        pipe(silk if s>0 else madder,17,[p+axis*(.014*sin(2*a)+s*.011)+
             up*(.024*cos(a))+out*(.013*sin(a)) for a in angles+[tau]],.007,7)
    # A small flared brass bell hangs from the lower lashing.
    top=point(-.164,-.083,.076)
    pipe(gusset,17,[point(-.16,.009,.087),top,point(-.141,-.029,.084)],.006,6)
    bead(brass,17,top,.011,n=9)
    for y,r,m in ((-.023,.021,brass),(-.047,.028,brass),(-.054,.031,gilt)):
        pipe(m,17,[top+V((0,y+.007,0)),top+V((0,y,0))],r,18)
    pipe(brass,17,[top+V((0,h,0)) for h in (-.004,-.013,-.027,-.048)],
         [.011,.02,.022,.028],20)
    bead(iron,17,top+V((0,-.059,0)),.009,n=9)
    for s in (-1,1):
        def tie(t,u):
            width=.014*(1-.23*t)
            q=p+V((s*(.018+.074*t+.017*sin(4*t))+.012*sin(6*t)*t,
                   -.012-(.277+.043*s)*t,-.011-.065*t+.019*sin(6*t)*t))
            twist=.66*sin(6*t+s)
            return q+V((width*u*cos(twist),.009*t**8*abs(u),width*u*sin(twist)))
        # Keep the warp pitch close to the 0.016 R1 unit
        # contact envelope. Oversampling a short tie pushes neighbours apart.
        steps=17 if s>0 else 13
        rows=[[tie(i/steps,j*.5) for j in range(-2,3)] for i in range(steps+1)]
        fabric(rows,madder if s>0 else red,17,2)
        for col in (0,4):
            pipe(silk,17,[row[col] for row in rows],.00145,4)
        stitch()


def post_mantle():
    # One scrap of a cut standard over the right shoulder. The fitted yoke
    # is carried by the arm and the loose section starts at its rear seam.
    def shoulder(p):
        return mix(17,35,(abs(p[0])-.13)*4*smooth((p[2]+.216)/.16))
    def seam(u):
        return V((-.161-.254*u,2.079-.126*u,-.287+.062*u+.01*sin(12*u)))
    def yoke(t,u):
        a=.34+2.18*u
        r=.123+.326*t
        x=-r*sin(a)-.013
        y=2.195-.251*t**1.66-(.123+.127*t)*(1-sin(a))-.026*u
        z=-.063+(.224+.104*t)*cos(a)
        pleat=.012*sin(19*u+3*t)+.006*cos(35*u-5*t)
        p=V((x,y,z))+V((-sin(a),1-t,cos(a)))*pleat
        return form.clearance(p,.058).lerp(seam(t),smooth((u-.718)/.282))
    grid([[yoke(i/24,j/44) for j in range(45)] for i in range(25)],flag,shoulder,False)
    for u,m in ((.004,gusset),(.06,flag_ink),(.087,flag_ink),(.986,flag_ink)):
        pipe(m,shoulder,[yoke(i/24,u) for i in range(25)],.005 if u==.004 else .0035,5)
    for t in (.94,.984):
        pipe(flag_ink,shoulder,[yoke(t,j/44) for j in range(45)],.004,5)
    # A cropped roundel with three swept feathers, dyed into the actual
    # folds. The design continues past the cut edge of the flag.
    def imprint(at,bind):
        grid([[at(a,.32+v) for v in (-.017,0,.017)] for a in
              (i*tau/72 for i in range(73))],flag_ink,bind,False)
        for j in range(3):
            def quill(t,v):
                x=-.241+.466*t-.03*j
                y=.133-j*.126+.069*sin(3*t)+.061*t+v*.048*(1-t*t)
                return at(0,0,x,y)
            grid([[quill(i/21,v) for v in (-1,0,1)] for i in range(22)],flag_ink,bind,False)
    def print_point(a,r,x=0,y=0):
        t=.553+y+r*cos(a)
        u=.416+.62*(x+r*sin(a))
        return yoke(t,u)+V((-.0035,.003,.002))
    imprint(print_point,shoulder)
    p=yoke(.149,.039)
    disk(gusset,17,p,.041,n=18)
    disk(brass,17,p+V((0,0,.011)),.028,n=16)
    # Free triangular tail, cut away at the inner edge for the dispatches.
    # Bind the fixed row exactly to the yoke so the seam survives arm swings.
    def tail(t,u):
        x=-.102*(1-exp(-9*t))-.035*t*t
        z=-.151*t+.021*t*sin(15*u+3*t)+.009*t*cos(28*u-4*t)
        cut=.014*sin(19*u)+.011*cos(43*u)+.028*max(0,sin(27*u))**8
        y=-(.604-.167*u+.124*sin(pi*u))*t+cut*t**6
        return seam(u)+V((x,y,z))
    rows=[[tail(i/21,j/16) for j in range(16,-1,-1)] for i in range(22)]
    fabric(rows,flag,17,2)
    mend(13,7,3,5,flag_ink,17,V((0,0,-1)))
    for u in (0,.06,.96,1):
        pipe(gusset if u in (0,1) else flag_ink,17,[tail(i/21,u) for i in range(22)],.0033,5)
    for i in (17,19):
        pipe(flag_ink,17,rows[i],.0052,5)
    for j in range(17):
        p=rows[-1][j]
        pipe(flag if j%4 else flax,17,[p,p+V((.003,-.014,0)),
             p+V((.01*sin(j),-.029-.014*cos(7*j),-.01))],[.003,.002,.0005],4)
    stitch()


def chest(k):
    begin()
    outer = (post_blue,blue,slate)[k]
    # Shared block for the linen lining, quilted doublet and armour carrier.
    # All dimensions are radial R1 units. Cloth follows the section while the
    # metal plates bridge the valleys of the chest and overlap at the ribs.
    def lining(y,a,lift=0):
        tuck=exp(-((y-1.59)/.112)**2)
        stress=.004*sin(11*a+3*y)+.002*cos(19*a-6*y)
        pull=.011*sin(56*y+3*sin(2*a)+.7*cos(5*a))*tuck
        return form.ring(y,a,.021+stress+pull+lift)
    angles=[tau*j/64 for j in range(64)]
    grid([[lining(1.362+.791*j/46,a) for a in angles] for j in range(47)],
         outer,spine,True,False)
    loft(ink,26,[(2.09,.118,.103,-.073,0),(2.17,.094,.099,-.071,0),
                (2.26,.088,.093,-.063,0)],32,span=(0,tau))
    if k==0:
        # A lowered face cloth, gathered at the nape below the chin.
        def scarf(t,a):
            fold=.008*sin(12*t+2*a)+.004*cos(18*t-3*a)
            r=.127+.014*sin(t*pi)-.035*t+fold
            return V((r*sin(a),2.056+.176*t+.009*sin(3*a+t*4),
                      -.066+(r+.023)*cos(a)))
        grid([[scarf(i/24,a) for a in angles] for i in range(25)],bandana,26,True,False)
        pipe(ink,26,[scarf(1,a) for a in angles+[tau]],.004,5)
    if k==1:
        def cuirass(y,a,d=0):
            # Stiff plates ride outside the padded lining. Smooth across
            # the vertical profile rather than denting metal at each rib.
            radius=sum(form.radius(y+v,a)*w for v,w in ((-.048,.22),(0,.56),(.048,.22)))
            r=radius+.044+d
            return V((r*sin(a),y,form.center(y)+r*cos(a)))
        grid([[cuirass(1.545+.46*j/22,a) for a in angles] for j in range(23)],
             dark_steel,spine,True,False)
        for row in range(5):
            for i in range(26):
                a=(i+.5*(row%2))*tau/26
                nick=.0038*(.5+.5*sin(i*8.76+row*6.13))**4
                def scale(t,u):
                    y=1.558+row*.061+.084*t+.008*u**4+nick*(1-t)**4*exp(-((u-.26)/.21)**2)
                    return cuirass(y,a+u*.117,.014*(1-t)+.005*(1-u*u)+.0019*cos(5*u+7*i+3*row))
                grid([[scale(t,u) for u in (-1,-.83,0,.83,1)] for t in (0,.11,.91,1)],
                     blue if (i+row)%3 else dark_steel,spine,False)
                pipe(brass,spine,[scale(0,u) for u in (-1,-.72,0,.26,.72,1)],.0027,4)
                if row%2==0:bead(gilt,spine,scale(.27,0),.006,n=6)
                elif min(i,26-i)<7:
                    # Rolled leather thongs link the pierced lames.
                    for s in (-1,1):
                        pipe(hide,spine,[scale(t,u*s)+V((sin(a),0,cos(a)))*.005
                             for t,u in ((.18,.53),(.31,.42),(.59,.23),(.735,.14))],.0039,5)
                        bead(brass,spine,scale(.18,.53*s),.005,n=6)
        # A rolled yoke follows the slope of the clavicle.
        def yoke(a,t):
            return cuirass(1.875+.122*t+.046*abs(sin(a))-.018*cos(a),a,.011+.005*sin(t*pi))
        grid([[yoke(a,t) for a in angles] for t in (0,.1,.45,.8,1)],iron,17,True,False)
        for t in (0,.95):
            pipe(brass,17,[yoke(a,t) for a in angles+[tau]],.004,5)
        for i in range(24):
            bead(brass,17,yoke(i*tau/24,.23),.006,n=6)
        for s in (-1,1):
            def emboss(t,u):
                return yoke(s*(.276+t*1.017),.57+.325*u)
            embroidered_scroll(emboss,17,brass,.055,.93,4)
        for s in (1,-1):
            z=cuirass(1.872,0 if s>0 else pi).z
            for r,depth,m in ((.117,.012,brass),(.108,.024,blue),(.091,.035,brass),(.081,.045,iron)):
                disk(m,17,(0,1.872,z+s*depth),r,(0,0,s),36)
            disk(brass,17,(0,1.872,z+s*.066),.053,(0,0,s),4)
            if s>0:
                fastener((0,1.872,z+.078),17,.04,iron,8)
            for j in range(2):
                def motif(t):
                    r=.065-.01*j+.008*cos(t*8+.85*j)
                    return (r*sin(t),1.872+r*cos(t),z+s*.069)
                pipe(gilt,17,[motif(t*tau/80) for t in range(81)],.003,5)
            for i in range(8):
                a=tau*i/8
                disk(gilt,17,(.091*sin(a),1.872+.091*cos(a),z+s*.053),.009,(0,0,s),6)
    elif k==0:
        courier_coat(lining)
    else:
        for s in (-1,1):
            # The upper leaf of the crossed collar clears the lower leaf.
            def lapel(t,w):
                a=profile(t,[(0,1.13),(.17,.65),(.34,.34),(.62,-.29),(.84,-.81),(1,-1.26)])
                y=2.128-.573*t-.034*w*sin(t*pi)
                a+=w*(.26+.046*sin(t*pi))
                roll=.006*(1-w*w)+.002*sin(9*w+t*4)
                return lining(y,s*a,(.026 if s>0 else .011)+roll)
            # Reverse the mirrored flap so the baked AO rays face out.
            cols=[-s*j/7 for j in range(-7,8)]
            grid([[lapel(i/40,w) for w in cols] for i in range(41)],
                 cloth,spine,False)
            for w,col,r in ((-1.,charcoal,.005),(-.84,piping,.0024),
                            (.71,ink,.004),(.96,linen,.006)):
                pipe(col,spine,[lapel(i/40,w) for i in range(41)],r,6)
            for i in range(36):
                pipe(piping,spine,[lapel((i+dt)/36,.845)+V((0,0,.002)) for dt in (.04,.68)],.00145,4)
            embroidered_scroll(lapel,spine,stitch_silk,.175,.943,7)
            # Worn couched leaf veins. Leave small gaps where a thread has gone.
            for i in range(25):
                if i in (3,17+(s<0)):continue
                t=.207+.028*i
                q=lapel(t,-.614)
                axis=V((q.x,0,q.z-form.center(q.y))).normalized()
                pipe(thread,spine,[lapel(t+f*.014,-.63+.102*f)
                     +axis*.002 for f in (0,.51,1)],.00155,4)
    for j in range(3):
        def collar(t,a):
            y=2.054+.028*j+.042*t-.026*cos(a)
            return form.ring(y,a,.024+.002*j+.003*sin(5*a+1.73*j))
        grid([[collar(t,a) for a in angles] for t in (0,.3,.72,1)],
             (ink,hide,ink)[k] if j!=1 else (ink,hide,facing)[k],17,True,False)
    # A broad sash is tensioned across the natural waist above the iliac
    # crest. It shares a lower edge with the separate panels at the hips.
    def belt(a,t,d=0):
        y=1.445+.13*t-.011*cos(a)+.006*sin(2*a)
        return form.ring(y,a,.043+.005*sin(pi*t)+d)
    if k==0:
        courier_belt(belt,angles)
    else:
        for m,lo,hi,d in ((silk if k==1 else hide,0,1,0),(hide,.21,.79,.006),
                          (brass,.23,.277,.009),(brass,.72,.765,.009)):
            grid([[belt(a,lo+t*(hi-lo),d) for a in angles] for t in (0,.18,.5,.79,1)],m,10,True,False)
        belt_work(belt,k)
    for s,arm,fore in ((1,34,38),(-1,35,43)):
        a,b = P[arm],P[fore]
        # Compression folds along a tapered sleeve over the bracer.
        gathered(outer,arm,a,b,s)
        # Separate cloth panels flare from the belt, leaving space for each thigh.
        for side in (-1,1):
            def hem(p,leg=18 if s>0 else 19):
                # Avoid a sharp skinning kink behind the knee and a swivel
                # across the centre slit when the trailing leg retracts.
                if k==1 and side>0:
                    # The suspended front lames are strapped to the thigh.
                    # Their slings, not the plates, take up hip flexion.
                    return mix(2,leg,.94)
                return mix(2,leg,.76*smooth((1.43-p[1])/.695))
            for j in range(4):
                length = (.66,.43,.855)[k]+.037*cos(j*4.5)-side*(.107 if k==0 else .113)
                start = .058+j*.388
                def pt(t,u):
                    a = start+u*.405+.065*t*t
                    if side>0:
                        # An articulated pair of thigh guards, each curved over
                        # the quadriceps, with a centre opening for long steps.
                        f=-1.04+(j+u)*.674
                        q=.116+t*(.487+.067*cos(f))
                        hip,knee=(18,27) if s>0 else (19,28)
                        c=P[hip].lerp(P[knee],q)
                        r=.183+.009*cos(2*f)-.014*t
                        return c+V((s*r*sin(f),.024*abs(f),r*cos(f)+.046))
                    root=belt(s*(pi-a),.16,-.005)
                    r=.303+.057*t+.009*sin(4*u+j)+.011*sin(t*9+j)
                    end=V((s*r*sin(a),root.y,-(.242+.092*t)*cos(a)-.021-.079*t*t))
                    p=root.lerp(end,smooth(t/.52))
                    p.y+=-length*t+.028*u*t
                    return p
                if k==1 and side>0:
                    # Overlapping leather hangers articulated independently.
                    def hanger(t,u):
                        a=(j+u)*.36
                        top=belt(s*(.069+a),.09,-.003)
                        return top.lerp(pt(.16,u),t)+V((s*.008*sin(a),0,.012*cos(a)))*sin(t*pi)
                    def buckle_weight(p):
                        return mix(2,18 if s>0 else 19,.94*smooth((1.46-p[1])/.208))
                    grid([[hanger(t,u) for u in (0,.25,.5,.75,1)]
                          for t in (0,.18,.37,.61,.85,1)],hide,buckle_weight,False)
                    for u in (.11,.87):
                        pipe(brass,buckle_weight,[hanger(t,u) for t in (0,.2,.4,.6,.8,1)],.003,5)
                if k!=1:
                    if j:continue
                    # Cut one continuous quarter-circle per thigh. Vertical
                    # seams are woven into the drop instead of intersecting it.
                    def torn(t,u):
                        ang=.055+1.379*u+.276*t*t*(1-u)
                        pleat=.023*sin(13*ang+1.34*t+s)+.008*sin(29*ang-1.51*t)
                        r=.283+.113*t+pleat*(.39+.73*t)
                        fall=length*(.953+.047*cos(3*u+s)+.057*side*sin(4*u))
                        fray=.015*sin(37*ang)+.011*cos(63*ang)+.043*max(0,sin(19*ang+.6*s))**6
                        if k==0 and side<0:
                            # Preserve warp separation on the shorter rear panels.
                            fray*=.56
                        root=belt(s*(ang if side>0 else pi-ang),.136,-.004)
                        fallpoint=V((s*r*sin(ang),root.y,
                                      side*((.238+.136*t+pleat)*cos(ang)+.022)-.02-.038*t*t))
                        p=root.lerp(fallpoint,smooth(t/.275))
                        p.y+=-fall*t+fray*t**4
                        return p
                    fabric([[torn(row/22,jj/32) for jj in range(33)] for row in range(23)],
                           (post_blue if side>0 else bandana) if k==0 else (slate if side>0 else cloth),hem,1)
                    if side>0 and s==-1 and not k:
                        mend(11,10,5,6,repair,hem,V((-.6,0,.8)))
                    for u in (.013,.053,.93,.975):
                        pipe(ink if u!=.053 else (hide if k==0 else brass),hem,
                             [torn(i/22,u) for i in range(23)],.005 if u!=.053 else .0024,5)
                    for col in (.286,.628):
                        pipe(ink if k==0 else cloth,hem,[torn(i/22,col) for i in range(23)],.0038,5)
                        for n in range(20):
                            pipe(welt if k==0 else brass,hem,
                                 [torn(t,col+.008) for t in (n/21,(n+.48)/21)],.0018,4)
                    for jj in range(33):
                        u=(jj+.04)/33
                        pipe(ink if jj%3 else hide,hem,[torn(t,u) for t in (.969,.995,1.023+.024*sin(56*u))],
                             [.005,.003,.0006],4)
                else:
                    grid([[pt(t,u) for u in (0,.25,.5,.75,1)] for t in (0,.12,.25,.39,.5,.63,.78,.96,1)],
                         iron if j%2 else blue,hem,False)
                    pipe(brass,hem,[pt(1,u) for u in (0,.25,.5,.75,1)],.007,5)
                if k==1:
                    for t in (.25,.52,.79):
                        pipe(brass,hem,[pt(t,u) for u in (0,.25,.5,.75,1)],.008,5)
                        for u in (.17,.83):
                            bead(gilt,hem,pt(t-.055,u),.013,n=6)
                elif j==0:
                    pipe(gusset if k==0 else linen,hem,[torn(i/18,.02) for i in range(19)],.007,6)
                if k!=1:stitch()
    # Cowl and its tucked edge share the collar contact surface.
    for j in range(3):
        def fold(t,a):
            y=2.058+.036*j+.072*t-.096*cos(a+.35*j)+.011*sin(2*a)
            d=.057+.016*sin(t*pi)-.007*j+.004*cos(4*a+1.8*j)
            return form.ring(y,a,d)
        grid([[fold(t,a) for a in angles] for t in (0,.12,.33,.55,.8,1)],
             (bandana,hide,cloth)[k],17,True,False)
        pipe((edgecloth,brass,facing)[k],17,[fold(.06,a) for a in angles+[tau]],.00282,5)
        if j==0:
            for i in range(-23,23):
                pipe((piping,welt,stitch_silk)[k],17,[fold(.149,(i+f)*.041)
                     for f in (.05,.415,.72)],.00115,4)
    if k==0:
        post_mantle()
        finish('Chest','Light','关宁驿卒 · 短罩甲与公文夹板')
        return
    for j in range(32):
        a=tau*j/32
        grid([[belt(a+.172*u,t,.01) for u in (0,.5,1)] for t in (.04,.11,.17)],
             brass if j%5==0 else blue,10,False)
    for j in (-1,1):
        pipe(hide if j==-1 else brass,10,[belt(a,.861+.05*j*sin(33*a)+.057*sin(2*a),.009)
             for a in (tau*i/132 for i in range(133))],.005,5)
    # The centre tab ends under the buckle. The two thigh panels part
    # independently instead of dragging a rigid plate through the stride.
    def tab(t,u):
        return V((u*(.052-.018*t),1.451-.066*t+.014*t*abs(u),
                  .212+.008*t-.012*u*u))
    grid([[tab(t,u) for u in (-1,-.5,0,.5,1)] for t in (0,.42,.91,1)],
         blue if k==1 else ink,2,False)
    pipe(brass if k==1 else hide,2,[tab(1,u) for u in (-1,-.5,0,.5,1)],.004,5)
    if k==2:
        # Wrapped stole with amber fasteners and jade chimes.
        for s in (-1,1):
            def stole_weight(p):
                if p[1]>=1.48:
                    return spine(p)
                if p[1]>=1.32:
                    return mix(10,2,(1.48-p[1])/.16)
                # Keep tassels on the same moving surface as the front skirt.
                if p[1]<.76:
                    return mix(18 if s>0 else 19,27 if s>0 else 28,(.76-p[1])*1.81)
                return mix(2,18 if s>0 else 19,(1.32-p[1])*1.84)
            def stole(t,u):
                y=2.085-t*1.36
                start=form.ring(max(1.457,y),s*(.59+.233*u),.082)
                end=V((s*(.108+t*.056+.05*u),y,.211+.17*t*t-.032*u+.012*cos(19*t)))
                start.y=y
                return start.lerp(end,smooth((1.542-y)/.273))
            for u,mat,width in ((-.95,brass,.065),(-.85,ink,1.74),(.87,brass,.09)):
                grid([[stole(i/27,u+j*width) for j in (0,.33,.66,1)] for i in range(28)],mat,stole_weight,False)
            embroidered_scroll(stole,stole_weight,thread,.416,.965,6)
            for u in (-.76,.73):
                pipe(thread,stole_weight,[stole(i/36,u)+V((0,0,.0016)) for i in range(37)],.00156,4)
            for i in range(8):
                p=stole(.18+i*.027,.044)
                bead(jade if i==7 else brass,spine,p,.0145,n=12)
                pipe(brass,spine,[p+V((.015*sin(a),.015*cos(a),.004))
                     for a in (tau*t/16 for t in range(17))],.002,5)
            for j in range(5):
                p=V(stole(1,(j-2)*.4))
                pipe(silk,stole_weight,[p,p+V((0,-.18-.04*sin(j),.031))],[.011,.003],6)
    # The sling crosses the lapels and returns to the document bindings.
    def strap(t):
        a=profile(t,[(0,-1.32),(.24,-.852),(.53,-.18),(.86,.709),(1,1.17)])
        y=2.102-.584*t
        return lining(y,a,.036+.008*sin(t*pi)) if t<.83 else form.ring(y,a,.061)
    sling=[(-.218,2.043,-.236),(-.201,2.127,-.061)]
    sling.extend(strap(i/32) for i in range(33))
    sling.extend([(.273,1.51,-.034),(.193,1.482,-.164),(.088,1.42,-.333)])
    if k!=1:
        pipe(hide,spine,sling,.018,10,.52)
        for dx in (-.013,.013):
            pipe(welt,spine,[p+V((dx,0,.007)) for p in sling[2:-3]],.0019,4)
        for i in range(25):
            if i in (7,8,9,17):continue
            t=.09+i*.029
            x,y,z=strap(t)
            normal=V((x,0,z-form.center(y))).normalized()
            tangent=(strap(t+.006)-strap(t-.006)).normalized()
            for s in (-1,1):
                pipe(flax,spine,[strap(t+.015*f)+normal*(.009+.002*sin(pi*f))+
                     normal.cross(tangent)*(.0105*s) for f in (0,.48,1)],.00116,4)
        pin=strap(.37)
        fastener(pin+V((0,0,.011)),17,.032,jade if k==2 else iron,6)
    else:
        pipe(hide,17,sling[:3],.027,8,.6)
        pipe(hide,10,sling[-3:],.025,8,.55)
    # The two heavier mantles carry the same splints farther out. Keep
    # these extensions with the coat so their fit can differ by garment.
    for path in ([sling[0],(-.207,2.042,-.304),(-.173,1.935,-.392),(-.10,1.79,-.448)],
                 [sling[-1],(.149,1.492,-.409),(.178,1.68,-.451),(.19,1.93,-.441)]):
        pipe(hide,17,path,.024,10,.49)
        bead(brass,17,V(path[2])+V((0,0,-.011)),.009,n=10)
    cloak(k)
    finish('Chest',TYPES[k],'镇关镜甲' if k==1 else '雁灰法衣')

def gathered(mat,joint,a,b,side,leg=False):
    # A continuous cut. The outer elbow/knee stretches, while the inside
    # bunches into oblique compression ridges tapering off into the seam.
    axis=(b-a).normalized()
    u=axis.cross(V((0,0,1))).normalized()*(-side)
    v=axis.cross(u)*side
    def at(t,theta,lift=0):
        q=max(0,min(t,1))
        outer=cos(theta)
        inner=.5-.5*outer
        direction=u*outer+v*sin(theta)
        section=form.limb(joint,q,direction)
        if leg:
            r=section+.015+.004*sin(pi*q)
        else:
            r=section+.018+.006*sin(pi*q)
        crease=0
        for y,width,depth,skew,phase in (
            (.22,.047,.008,.069,.2),(.412,.055,.013,-.123,2.1),
            (.534,.037,.011,.071,.48),(.632,.04,.016,.066,2.4),
            (.79,.041,.012,-.104,.2),(.905,.05,.013,.072,1.05)):
            h=(t-y-skew*sin(theta+phase)-.029*side*cos(theta*2+phase))/width
            crease+=depth*(exp(-h*h)-.54*exp(-(h-1.45)**2))*(.62+.38*cos(theta+phase))
        r+=crease*(.58+.7*inner)+lift+.003*sin(theta*5+3*t)+.002*sin(8*theta-5*t)
        if t<0 and not leg:
            r*=1-.62*(t/.22)**2
        return a.lerp(b,t)+direction*r
    rings=([-.12,-.05] if leg else [-.22,-.18,-.12,-.06])+[i/36 for i in range(37)]+[1.06,1.09]
    def seam(p):
        k={18:27,19:28,34:38,35:43}[joint]
        return mix(joint,k,.65*smooth(((p-a).dot(axis)/(b-a).length-.835)/.26))
    grid([[at(t,side*tau*i/32) for i in range(32)] for t in rings],mat,seam)
    pipe(ink,seam,[at(t,.66+.39*t,.002) for t in rings],.0038,5)
    for i in range(12):
        pipe(welt,seam,[at((i+f)/13,.694+.39*i/13,.004) for f in (.19,.58)],.0018,4)
    if not leg:
        # A tear under the arm has been drawn closed with a cross-lacing.
        if side<0 and mat!=blue:
            def rip(t,u):
                return at(t,.99+.215*sin(t*7)+u,.005+.002*cos(u*11))
            pipe(ink,seam,[rip(.413+i*.016,0) for i in range(21)],.0038,5)
            for j in range(7):
                t=.416+.044*j
                for s in (-1,1):
                    pipe(flax if j%3 else welt,seam,[rip(t+.037*f,s*(.092-.184*f))
                         for f in (0,.44,1)],.00195,4)
        for y in (.14,.885):
            grid([[at(y+.059*t+.039*sin(c)+.02*cos(2*c),c,.007+.002*sin(pi*t))
                   for c in [side*i*tau/28 for i in range(28)]] for t in (0,.15,.8,1)],hide,seam,True,False)


def paired(slot,k):
    begin()
    for s,arm,fore,hand,leg,calf,foot in ((1,34,38,44,18,27,32),(-1,35,43,45,19,28,33)):
        if slot=='Shoulders':
            a,b = P[arm],P[fore]
            def shoulder(p):
                return mix(17,arm,(abs(p[0])-.13)*4)
            if k==1:
                # Hammered overlapping lames with a raised spine and a
                # scalloped rolled rim. Leave a cutaway under the armpit.
                for j in range(5):
                    p=a.lerp(b,.554-.144*j)
                    def lame(t,u):
                        angle=1.94*u
                        height=.117*t-.047+.023*abs(u)**3+.036*t*t
                        edge=.007*cos(u*5*pi)*(1-t)**4
                        direction=V((s*cos(angle),0,sin(angle)))
                        body=form.limb(arm,.554-.144*j,direction)
                        r=.34*body+.073+.005*j-.022*t*t+.014*sin(pi*t)+.006*exp(-u*u*44)
                        shell=p+V((s*(r*cos(angle)-.042*t),height+edge,r*1.165*sin(angle)))
                        return form.clearance(shell,.029+.004*sin(t*pi)+.002*j)
                    cols=[-s*i/19 for i in range(-19,20)]
                    grid([[lame(t,u) for u in cols] for t in (0,.052,.17,.38,.63,.85,1)],
                         iron if j%2 else blue,shoulder,False)
                    for t,col,r in ((.02,brass,.0052),(.15,dark_steel,.004)):
                        pipe(col,shoulder,[lame(t,u) for u in cols],r,6)
                    for i in range(-3,4):
                        bead(brass,shoulder,lame(.29,i*.286),.008,n=7)
                    for u in (-.76,.76):
                        pipe(hide,shoulder,[lame(t,u) for t in (.18,.39,.74)],.009,5)
                bead(blue,shoulder,a+V((s*.032,.009,0)),.108,1.25,.811,26)
                fastener((s*.296,2.01,.075),shoulder,.041,lacquer,8)
            else:
                # Asymmetric traveling gear. One articulated shoulder, one ragged mantle.
                if s==1:
                    for j in range(5):
                        center=a.lerp(b,.59-j*.134)
                        r=.085+j*.005
                        def scale(t,u):
                            theta=u*1.69
                            shell=(center.x+(.007+.014*t)+(r-.018*t)*cos(theta),
                                   center.y+.079*t+.036*abs(u)**2,
                                   center.z+(r+.024-.019*t)*sin(theta))
                            return form.clearance(shell,.024+.003*j)
                        cols=[-i/8 for i in range(-8,9)]
                        grid([[scale(t,u) for u in cols] for t in (0,.14,.52,1)],
                             iron if j%2 else blue,shoulder,False)
                        pipe(brass,shoulder,[scale(.02,u) for u in cols],.006,5)
                        for u in (-.78,-.32,.32,.78):
                            bead(steel,shoulder,scale(.21,u),.008,n=6)
                    bead(blue,shoulder,(.278,2.023,-.057),.109,1.16,.72,24)
                # Laminated rain mantle. Bind a continuous shoulder saddle
                # under the leaf-shaped lappets so no shreds cross the throat.
                def mantle(t,u,lift=0):
                    a=.975+1.776*u
                    rad=.144+(.291 if s<0 else .181)*t
                    drape=(.249 if s<0 else .108)*t
                    x=s*rad*sin(a)
                    y=2.143-drape+.017*sin(pi*t)-.041*(1-sin(a))-.029*u
                    z=-.066+(.182+.086*t)*cos(a)
                    shell=form.clearance((x,y,z),.04)
                    return shell+V((s*sin(a)*.59,.62,cos(a)))*lift
                grid([[mantle(i/12,j/36) for j in range(37)[::s]] for i in range(13)],
                     charcoal,shoulder,False)
                for j in range(16):
                    def leaf(t,u):
                        w=(j+.5+.525*u)/16
                        torn=.025*sin(21*j)+.04*cos(j*8)-.087*abs(u)**2
                        return mantle(t+torn*t**6,w,.008+.009*(1-abs(u))+.004*sin(7*t+j))
                    grid([[leaf(t,u) for u in (-1,-.75,0,.75,1)[::s]] for t in (0,.24,.44,.7,.87,1)],
                         (ink,cloth,indigo,cloth)[j%4],shoulder,False)
                    pipe(ink,shoulder,[leaf(t,.81) for t in (.02,.24,.44,.7,.87,1)],.0028,5)
                for t in (.15,.32):
                    grid([[mantle(t+w,i/36,.018+.003*sin(pi*w/.048))
                           for i in range(37)[::s]] for w in (0,.013,.031,.048)],hide,shoulder,False)
                    for j in range(15):
                        pipe(welt,shoulder,[mantle(t+.024,(j+v)/15,.022) for v in (.12,.62)],.00139,4)
                # Fold the leather tab back behind the mantle. Its outer
                # end is held by the shoulder clasp, never a loose tube.
                def tab(t,w):
                    p=mantle(.206+.412*t,.035+.034*w,.015)
                    target=V((s*(.246+.012*w),2.003-.007*w,.13))
                    return p.lerp(target,smooth(t))
                grid([[tab(j/14,w) for w in (-1,0,1)] for j in range(15)],hide,shoulder,False)
                for side in (-1,1):
                    pipe(welt,shoulder,[tab(j/14,side*.718) for j in range(15)],.0015,4)
                fastener((s*.246,2.003,.13),shoulder,.034,iron)
        elif slot=='Hands':
            a,b=P[fore],P[hand]
            axis=(b-a).normalized()
            radial=axis.cross(V((0,0,1))).normalized()*(-s)
            tangent=axis.cross(radial)
            # Bracers narrow over the ulna; stitches and rolled edges follow
            # the seam instead of stacking uniform cylinders around the wrist.
            def cuff(t,u,extra=0):
                angle=u+.17*t
                direction=radial*cos(angle)+tangent*sin(angle)
                r=form.limb(fore,t,direction)+.014+extra
                return a.lerp(b,t)+r*direction
            grid([[cuff(t,u*tau/32) for u in range(32)]
                  for t in (-.105,0,.08,.15,.23,.31,.42,.5,.61,.71,.82,.92,1,1.067)],hide,fore,True,False)
            if k:
                for j in range(7):
                    def plate(t,u):
                        return cuff(.09+t*(.89-.035*abs(j-3))+.015*cos(3*u),
                                    (j-3)*.385+u*.201,.015+.006*(1-u*u))
                    grid([[plate(t,u) for u in (-1,-.7,0,.7,1)] for t in (0,.05,.42,.9,1)],
                         blue if j%2 else iron,fore,False)
                    if j in (0,3,6):
                        pipe(brass,fore,[plate(t,0) for t in (0,.05,.42,.9,1)],.004,5)
                    for t in (.13,.79):
                        bead(gilt,fore,plate(t,0),.006,n=6)
            else:
                for i in range(10):
                    def wrap_point(t,u):
                        return cuff(.062+.087*(i+t)+.046*sin(u+1.24*i),u,
                                    .004+.005*sin(t*pi)+.002*cos(u*3))
                    grid([[wrap_point(t,u*tau/20) for u in range(20)] for t in (0,.13,.54,1.05)],
                         wrap if i%4==0 else charcoal,fore,True,False)
                for j in (-1,1):
                    pipe(hide,fore,[cuff(.11+t*.079,.42*j+.08*sin(3*t),.013) for t in range(11)],.009,5)
                for j in range(9):
                    pipe(welt,fore,[cuff(.13+j*.081+t*.078,(1-2*t)*(-1)**j*.41,.015)
                                    for t in (0,.25,.5,.75,1)],.0033,4)
            for t in (.08,.85):
                for mat,h,offset in ((hide,.066,.025 if k else .015),(brass if k else ink,.018,.028 if k else .017)):
                    grid([[cuff(t+d,u*tau/32,offset) for u in range(32)] for d in (0,h)],
                         mat,fore,True,False)
                for j in range(16):
                    angle=tau*(j+.5)/16
                    bead(brass if k else welt,fore,cuff(t+.042,angle,.026 if k else .016),
                         .0036 if k else .00252,n=6)
            # Leather glove cut directly on the curled palm. Expand along
            # smooth skin normals to keep the finger webs and thumb saddle.
            hand_ids=form.hands[s]
            palm_faces=[f for f in form.faces if all(i in hand_ids for i in f)]
            normals={i:V() for f in palm_faces for i in f}
            for f in palm_faces:
                p,q,r=[form.verts[i] for i in f[:3]]
                n=(q-p).cross(r-p).normalized()
                for i in f:normals[i]+=n
            padding=.0015 if s<0 else .0038
            glove={i:vertex(form.verts[i]+n.normalized()*padding,hand) for i,n in normals.items()}
            for f in palm_faces:
                face(tuple(glove[i] for i in f),ink)
            for j in range(4):
                z=.049-.032*j
                p=b+V((s*(.092-.004*abs(j-1)),-.102+.005*j,z))
                hit=form.tree.ray_cast(p,V((-s,0,0)),.085)[0]
                if hit is not None:
                    bead(iron if k else hide,hand,hit+V((s*.011,0,0)),.009,.97,1.28,10)
        elif slot=='Legs':
            a,b=P[leg],P[calf]
            # Thigh fullness drops above the patella; gathered fabric narrows
            # to a cuff at the knee. Preserve the original joint centres.
            cloth_leg=ink if k else cloth
            if s==1:
                def seat(p):
                    return mix(2,18 if p[0]>=0 else 19,smooth((1.402-p[1])/.193)*smooth(abs(p[0])/.12))
                grid([[form.ring(1.261+.206*t,a,.018+.003*sin(11*a+5*t))
                       for a in (i*tau/48 for i in range(48))]
                      for t in (0,.16,.32,.5,.75,1)],cloth_leg,seat)
            gathered(cloth_leg,leg,a,b,s,True)
            # The boot carries the calf surface. Keep only a soft knee
            # sock beneath it so it cannot poke out of the wraps.
            bead(charcoal,calf,b+V((0,0,-.012)),.103,1.17,1.17,22)
            if k:
                for j in range(3):
                    r=.124-.018*j
                    centre=b+V((0,.041-j*.054,.046))
                    loft(iron if j%2 else blue,calf,[(centre.y+dy,r*size,r*.76*size,centre.z,centre.x)
                         for dy,size in ((-.062,.73),(-.012,1),(.042,.89))],12)
                disk(brass,calf,b+V((0,.015,.139)),.049,n=6)
                disk(dark_steel,calf,b+V((0,.016,.151)),.042,n=6)
            else:
                for j in (-1,1):
                    pipe(hide,calf,[b+V((0,h,.006)) for h in (j*.049-.012,j*.049+.012)],
                         [.101,.098],18,1.09)
        elif slot=='Feet':
            a,b=P[calf],P[foot]
            def shin(t,u,d=0):
                direction=V((sin(u),0,cos(u)))
                r=form.limb(calf,min(.935,t),direction)+.014+d
                return form.clearance(a.lerp(b,t)+direction*r,.012+d)
            rows=[tau*i/24 for i in range(24)]
            grid([[shin(t,u) for u in reversed(rows)] for t in [.026]+[j/20 for j in range(1,21)]+[1.09]],
                 hide if k else ink,calf,True,False)
            if k:
                for i in range(9):
                    def lamella(t,u):
                        return shin(.117+.026*abs(i-4)+t*(.761-.049*abs(i-4)),
                                    (i-4)*.381+u*.19,.017+.006*(1-u*u))
                    grid([[lamella(t,u) for u in (-1,0,1)] for t in (0,.25,.45,.66,.83,1)],
                         iron if i%2 else blue,calf,False)
                    if i in (0,4,8):
                        pipe(brass,calf,[lamella(t,0) for t in (0,.25,.45,.66,.83,1)],.005,5)
                    for t in (.08,.9):
                        bead(gilt,calf,lamella(t,0),.006,n=6)
            else:
                for j in range(11):
                    def winding(t,u):
                        return shin(.16+.067*(j+t)+.044*cos(u+.935*j),u,.004+.004*sin(pi*t))
                    grid([[winding(t,u) for u in reversed(rows)] for t in (0,.38,1.3)],
                         charcoal if j%4 else cloth,calf,True,False)
                for j in (-1,1):
                    pipe(hide,calf,[shin(.14+.062*i,j*(i*.94-.36),.011) for i in range(12)],.009,6)
            for t in (.14,.68,.88):
                grid([[shin(t+dy,u,.015 if not k else .022) for u in reversed(rows)]
                     for dy in (0,.036)],hide,calf,True,False)
            # A shoemaker's last. Variable width through heel, arch, ball
            # and toe keeps the leather continuous through the toe box.
            sections=[(-.229,.045,.144),(-.205,.068,.179),(-.157,.075,.208),
                      (-.109,.072,.205),(-.047,.069,.168),(.016,.081,.121),
                      (.083,.089,.103),(.139,.074,.099),(.176,.046,.095),(.187,.016,.081)]
            def upper(t,index,extra=0):
                z,w,h=sections[index]
                shell=V((b.x+w*sin(t)*(1+extra)+s*.003*max(0,z/.19),
                         .034+(h-.034)*max(0,cos(t))**.71,z))
                if shell.y>.046:
                    shell=form.clearance(shell,.009+extra*.076)
                return shell
            angles=[(.5-i/20)*pi for i in range(21)]
            grid([[upper(t,i) for t in angles] for i in range(10)],hide,foot,False)
            # Close the welt around the toe. The seam follows the last,
            # lifting over the shallow steel cap on the garrison boot.
            for side in (-1,1):
                line=[]
                for i in range(1,10):
                    turn=side*(1.22 if i<8 else 1.09 if i==8 else .63)
                    p=V(upper(turn,i,.075 if k and i>=5 else .034))
                    p.y+=.011 if k and i>=5 else .003
                    line.append(p)
                pipe(brass if k else charcoal,foot,line,.004,5)
                for a,c in zip(line,line[1:]):
                    for j in range(3):
                        pipe(welt,foot,[a.lerp(c,(j+f)/3)+V((.003*side,.003,0))
                                        for f in (.1,.71)],.0018,4)
            for j in (-1,1):
                path=[upper(j*pi*.5,i) for i in range(10)]
                for y0,y1,mat in ((SOLE,.023,black),(.023,.036,brass if k else hide)):
                    grid([[(x,y,z) for x,_,z in path] for y in (y0,y1)],mat,foot,False)
                pipe(hide,foot,path,.005,6)
            for i in (0,9):
                row=[upper(t,i) for t in angles]
                grid([[(x,SOLE,z) for x,_,z in row],row],hide,foot,False)
            grid([[(upper(j*pi*.5,i)[0],SOLE,sections[i][0]) for j in (-1,1)]
                  for i in range(10)],black,foot,False)
            if k:
                grid([[(x,y+.007,z+.002) for x,y,z in (upper(t,i,.055) for t in angles)]
                      for i in range(5,10)],dark_steel,foot,False)
                pipe(brass,foot,[(x,y+.009,z) for x,y,z in (upper(t,5,.061) for t in angles)],.004,6)
            for i in (3,4):
                pipe(hide,foot,[(x,y+.003,z) for x,y,z in (upper(t,i,.058) for t in angles)],.009,6)
    labels = {'Shoulders':('断蓑','五叠披膊'),'Hands':('缠腕','嵌铜臂鞲'),
              'Legs':('束膝袴','六棱护膝'),'Feet':('皂履','铁胫战靴')}
    finish(slot,TYPES[k],labels[slot][k])


begin()
dispatch_bundle()
finish('Shared','Chest','通用 · 火速文夹')
begin()
hand_weapon()
finish('Shared','Hands','通用 · 右手腰刀')

for i in range(3):
    head(i)
    chest(i)
for slot in SLOTS[2:]:
    for i in range(2):
        paired(slot,i)


def rig():
    data = bpy.data.armatures.new('R1')
    obj = bpy.data.objects.new('R1 · 56',data)
    COL.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    ed = {}
    for i,p in P.items():
        eb = data.edit_bones.new(bones[i]['name'])
        eb.head = xyz(p)
        child = next((v for k,v in P.items() if parents[str(k)]==i and (v-p).length>.06),None)
        eb.tail = xyz(child if child is not None else p+V((0,.085,0)))
        if i: eb.parent = ed[parents[str(i)]]
        ed[i]=eb
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.hide_render=True
    obj.hide_set(True)
    return obj


# Three editable displays. Shared light pieces are linked on the third figure.
armature = rig()
for k in range(3):
    collection = COL
    if k:
        collection = bpy.data.collections.new(('','02 · 戍边','03 · 司天')[k])
        scene.collection.children.link(collection)
        rig_copy = armature.copy()
        collection.objects.link(rig_copy)
        rig_copy.location.x = k*2.24
        rig_copy.hide_set(True)
    for slot in SLOTS:
        obj = parts.get((slot,TYPES[k]))
        if obj is None:
            obj=parts[slot,'Light'].copy()
            obj.modifiers.clear()
            obj['linked_display']=True
        elif k:
            COL.objects.unlink(obj)
        if k:
            collection.objects.link(obj)
        obj.location.x = k*2.24
        obj.modifiers.new('R1','ARMATURE').object = rig_copy if k else armature
    # Edit each shared mesh once. Offset the splints for the thicker cloaks
    # in bind space, before skinning, including the two simulated seals.
    for host in ('Chest','Hands'):
        obj=parts['Shared',host]
        if k:
            obj=obj.copy()
            obj.modifiers.clear()
            collection.objects.link(obj)
        obj['host']=host
        obj['armor']=TYPES[k]
        obj.location=(k*2.24,.15 if k and host=='Chest' else 0,0)
        obj.modifiers.new('R1','ARMATURE').object=rig_copy if k else armature


for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.shading.color_type='MATERIAL'
            view.shading.show_cavity=True
            view.region_3d.view_rotation=(.707107,.707107,0,0)
            view.region_3d.view_location=(2.24,0,1.32)
            view.region_3d.view_distance=6.45
            view.region_3d.view_perspective='ORTHO'
# A single non-exported construction surface. Toggle this collection to
# inspect ease in wireframe or compare the original 56 joint pivots.
guide=bpy.data.collections.new('00 · HM08 试衣人台')
scene.collection.children.link(guide)
mesh=bpy.data.meshes.new('HM08 · R1')
mesh.from_pydata([xyz(p) for p in form.verts],[],form.faces)
for f in mesh.polygons:
    f.use_smooth=True
mesh.update()
mannequin=bpy.data.objects.new('HM08 · 绑定姿态',mesh)
guide.objects.link(mannequin)
mannequin.display_type='WIRE'
mannequin.hide_render=True
mannequin.hide_set(True)
scene['r1_indices'] = json.dumps({b['name']:i for i,b in enumerate(bones[:56])})
export()
bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'行装.blend'),compress=True)
