"""blender --background --factory-startup --python ming/blender_scene.py"""
from pathlib import Path
import sys
import struct
import bpy
from mathutils import Vector, Matrix

folder=Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent))
from ming.models import Mesh, settlement
from ming.blender_surface import layer_for,project,surface
from ming.material_profile import Finish,swatch
from ming.scale import METRES_PER_UNIT
from ming.world import PLACES
from ming.crossings import city_spans
from ming.landmarks import monument, walkway

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=METRES_PER_UNIT
materials={}
def material(rgb,kind):
    key=(rgb,kind)
    if key not in materials:
        m=bpy.data.materials.new('色样 · %06X'%rgb)
        color=swatch(rgb)
        m.diffuse_color=color
        m.use_nodes=True
        node=m.node_tree.nodes.get('Principled BSDF')
        node.inputs['Base Color'].default_value=color
        node.inputs['Roughness'].default_value=.76
        if rgb in (0xf5722e,0xe3c087):
            node.inputs['Emission Color'].default_value=color
            node.inputs['Emission Strength'].default_value=2.2
        if kind<0:
            packed=-1-kind
            m.metallic=(packed>>8)/255
            m.roughness=(packed&31)/31
            layer=Finish((packed>>5)&7).layer
        else:
            layer=layer_for(rgb,kind)
            m.metallic=.85 if kind==37 else 0.
            m.roughness={1:.67,2:.55,3:.62,4:.13,8:.16,32:.82,33:.91,34:.62,
                         35:.62,36:.25,37:.38,38:.81,39:.62,40:.62}.get(kind,.76)
        node.inputs['Metallic'].default_value=m.metallic
        node.inputs['Roughness'].default_value=m.roughness
        surface(m,layer)
        materials[key]=m
    return materials[key]

def make(name,m,at,collection):
    verts,polys,slots,indices=[],[],{},[]
    lookup={}
    for pts,rgb,kind in m.faces:
        face=[]
        for x,y,z in pts:
            v=(x,-z,y)
            if v not in lookup:
                lookup[v]=len(verts)
                verts.append(v)
            if lookup[v] not in face: face.append(lookup[v])
        if len(face)<3: continue
        polys.append(face)
        indices.append(slots.setdefault((rgb,kind),len(slots)))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],polys)
    for c in slots:mesh.materials.append(material(*c))
    mesh.polygons.foreach_set('material_index',indices)
    mesh.update()
    project(mesh)
    obj=bpy.data.objects.new(name,mesh)
    obj.location=at
    collection.objects.link(obj)
    return obj

def scale_stage():
    # Read the exact exported triangle groups and the same idle skin matrices
    # as the game. The two mannequins are baked snapshots, not another rig.
    from ming.wardrobe import TYPES
    collection=bpy.data.collections.new('比例校样 · 民居与配殿')
    scene.collection.children.link(collection)
    raw=(folder/'armor.bin').read_bytes()
    tag,nv,ni=struct.unpack_from('<4sII',raw)
    assert tag==b'GD14'
    pieces=list(struct.iter_unpack('<III',raw[12:180]))
    indices=struct.unpack_from(f'<{ni}H',raw,180+52*nv)
    with (folder.parent/'assets/derived/char_anim.bin').open('rb') as src:
        count,_,clips=struct.unpack('<III',src.read(12))
        assert count==56 and clips>=2
        _,running=struct.unpack('<II',src.read(8))
        src.seek(running*count*64,1)
        _,standing=struct.unpack('<II',src.read(8))
        assert standing
        matrices=[Matrix([struct.unpack('<4f',src.read(16)) for _ in range(4)])
                  for _ in range(count)]
    def mannequin(k,x):
        verts,faces,colors=[],[],[]
        for first in (0,3,6,8,10,12):
            item=first+k
            start,size,base=pieces[item]
            stop=pieces[item+1][2] if item<13 else nv
            offset=len(verts)
            for v in struct.iter_unpack('<8f4B4f',raw[180+52*base:180+52*stop]):
                pos=Vector(v[:3])
                q=Vector((0.,0.,0.))
                for i,w in zip(v[8:12],v[12:]):
                    if w:q+=w*(matrices[i]@pos)
                verts.append(tuple(q))
                rgb=(int(v[6])<<8)+(int(v[7])>>8)
                colors.append((rgb,-1-(int(v[7]*256)&65535)))
            for i in range(start,start+size,3):
                a,b,c=(offset+j for j in indices[i:i+3])
                faces.append(((verts[a],verts[b],verts[c]),*colors[a]))
        actor=Mesh()
        actor.faces=faces
        obj=make(('夜行','戍边')[k]+' · 待机',actor,(x,-357,-min(p[1] for p in verts)),collection)
        obj['armor']=TYPES[k]
        obj['height_m_with_hat']=(max(p[1] for p in verts)-min(p[1] for p in verts))*METRES_PER_UNIT
    for k,(x,w,style) in enumerate(((-6.6,10,'garden'),(6.25,13,'capital'))):
        hall=Mesh()
        hall.hall(0,0,w,7,style)
        make(('民居','配殿')[k],hall,(x,-351.5,0),collection)
        mannequin(k,x-1.35)
    paving=Mesh()
    paving.box(0,-.22,0,30,.22,14,0x555258,1)
    make('校样地坪',paving,(0,-352,0),collection)
    bpy.ops.object.camera_add(location=(0,-378,3.82))
    view=bpy.context.object
    view.name='立面等比例 · 正交'
    view.rotation_euler=(Vector((0,-353,3.82))-view.location).to_track_quat('-Z','Y').to_euler()
    view.data.type='ORTHO'
    view.data.ortho_scale=30
    collection.objects.link(view)
    scene.collection.objects.unlink(view)
    return view


sample=scale_stage()
stages=bpy.data.collections.new('府城与边镇')
library=bpy.data.collections.new('单体构件')
scene.collection.children.link(stages)
scene.collection.children.link(library)
for i,n in enumerate(('京师','苏州府','南京','宁远','锦州','沈阳','广州府','贵阳府','济南府')):
    p=PLACES[n]
    mesh=settlement(p)
    for span in city_spans(p):
        if span.kind=='bridge':continue
        mesh.faces.extend(walkway(span.kind,span.style).faces)
    mesh.box(0,-.3,0,102,.3,102,0x97947a)
    obj=make(n,mesh,((i%3)*110,(i//3)*110,0),stages)
    obj['region']=p.region
    obj['location']=p.xy
for i,(n,method,args) in enumerate([
    ('铜缸','water_vat',(0,0)),('祈愿槐','votive_tree',(0,0)),('石券桥','bridge',(0,0,True)),('边营','camp',(0,0)),('红夷炮','cannon',(0,0)),
    ('园门','moon_gate',(0,)),('重檐殿','hall',(0,0,18,10,'capital',0,2)),
    ('水榭','hall',(0,0,7,6,'pavilion')),('琉璃塔','pagoda',(0,0,5)),
    ('商摊','stall',(0,0,0xb7533a)),('城堞','wall',(0,0,18)),
    ('木寨','palisade',(0,0,18))]):
    m=Mesh()
    getattr(m,method)(*args)
    make(n,m,(-65,-47+i*29,0),library)
routes=bpy.data.collections.new('城墙、山道与驿路')
scene.collection.children.link(routes)
for i,(style,name) in enumerate((('palace','京城城垣'),('wall','卫城城垣'),('stockade','木寨围墙'),
                                ('cliff','山间栈桥'),('gallery','江南廊桥'),('pass','驿道关门'),('junction','跨道石桥'))):
    obj=make(name,walkway(style),((i%4)*112,-117-(i//4)*100,0),routes)
    obj['walkable_quads']=len(walkway(style).deck)
for i,name in enumerate(('碑','牌坊','水车','烽台','瞭楼','塔','山亭','边营','稻田','柳亭','驿亭')):
    make(name,monument(name,i%3+1),(i*25,-280,0),routes)
bpy.ops.object.light_add(type='SUN',location=(-18,-20,40))
bpy.context.object.data.energy=1.68
bpy.context.object.rotation_euler=(.53,-.45,-.36)
bpy.ops.object.camera_add(location=(36,-68,51))
cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,2))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO'
cam.data.ortho_scale=150
scene.camera=cam
scene.world=bpy.data.worlds.new('雾天')
scene.world.color=(.105,.134,.158)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.shading.color_type='MATERIAL'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.show_cavity=True
            view=area.spaces.active.region_3d
            view.view_distance=18.25
            view.view_location=(0,-353,3.82)
            view.view_rotation=sample.rotation_euler.to_quaternion()
            view.view_perspective='ORTHO'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'残明场景.blend'),compress=True)
