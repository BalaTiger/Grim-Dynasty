"""Bake self-occlusion and export the editable slot meshes in bind space."""
import bpy
from mathutils import Vector as V
from math import sin, cos
from pathlib import Path
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ming.wardrobe import SLOTS, TYPES
from ming.material_profile import packed_blue, srgb8


def occlusion(mesh):
    """Short-range self-shadow per piece. Neighbour slots can change in play."""
    from mathutils.bvhtree import BVHTree
    from math import sqrt
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons])
    rays=[]
    for j in range(20):
        z=(j+.5)/10-1.
        r=sqrt(1-z*z)
        rays.append(V((r*cos(j*2.39996),r*sin(j*2.39996),z)))
    for v in mesh.vertices:
        blocked=0
        n=v.normal
        for d in rays:
            cosine=n.dot(d)
            if cosine<.05:
                continue
            hit=tree.ray_cast(v.co+n*.004,d,.19)[3]
            if hit is not None:
                blocked+=cosine*(1.-hit/.19)
        yield max(.32,1.-blocked*.146)


def export():
    scene=bpy.context.scene
    # Match CharVertex. The two texture fields carry exact packed sRGB and metalness.
    saved = {}
    shared = {}
    for obj in scene.objects:
        if obj.get('slot')=='Shared':
            shared[obj['host'],obj['armor']]=obj
        elif obj.type=='MESH' and 'slot' in obj and not obj.get('linked_display'):
            key = obj['slot'],obj['armor']
            if key in saved and saved[key].data != obj.data:
                raise ValueError(f'Conflicting meshes for {key}')
            saved[key] = obj
    vbuf,ibuf = bytearray(),bytearray()
    table=[]
    panels=[]
    indices = json.loads(scene['r1_indices'])
    def append_mesh(obj,offset,base):
        me = obj.data
        unique = {}
        ao = list(occlusion(me))
        pigment=me.color_attributes.get('Complexion')
        lips=me.attributes.get('LipMask')
        wear=me.color_attributes.get('MingWear')
        me.calc_loop_triangles()
        for tri in me.loop_triangles:
            mat = me.materials[tri.material_index]
            r,g,b = [srgb8(c) for c in mat.diffuse_color[:3]]
            rg = r*256+g
            bm = packed_blue(b,mat.metallic,mat['ming_finish'],mat.roughness)
            for vi in tri.vertices:
                key = (vi,tri.material_index)
                if key not in unique:
                    if pigment and mat.get('complexion'):
                        rgba=pigment.data[vi].color
                        if rgba[3]>.5:
                            pr,pg,pb=[srgb8(c) for c in rgba[:3]]
                            rg=pr*256+pg
                            rough=mat.roughness-(.112*lips.data[vi].value if lips else 0.)
                            bm=packed_blue(pb,mat.metallic,mat['ming_finish'],rough)
                    elif wear and mat['ming_finish']<=4:
                        tint=wear.data[vi].color
                        wr,wg,wb=[srgb8(c*f) for c,f in zip(mat.diffuse_color[:3],tint[:3])]
                        rg=wr*256+wg
                        bm=packed_blue(wb,mat.metallic,mat['ming_finish'],mat.roughness)
                    vert=me.vertices[vi]
                    x,y,z = vert.co + offset
                    u,v,w = vert.normal
                    weights = sorted(((g.weight,indices[obj.vertex_groups[g.group].name])
                                      for g in vert.groups if g.weight>0),reverse=True)[:4]
                    total=sum(a for a,_ in weights)
                    assert total>0
                    weights += [(0.,0)]*(4-len(weights))
                    unique[key] = len(vbuf)//52 - base
                    packed=(rg+round(ao[vi]*255)/256,bm)
                    vbuf.extend(struct.pack('<8f4B4f',x,z,-y,u,w,-v,*packed,
                                *(i for _,i in weights),*(a/total for a,_ in weights)))
                ibuf.extend(struct.pack('<H',unique[key]))
        cloth=me.attributes.get('MingFabric')
        if cloth:
            tags={}
            copies=[]
            for (vi,_),dest in unique.items():
                key=cloth.data[vi].value
                if key>0 and key not in tags:tags[key]=base+dest
                elif key:copies.append((base+dest,abs(key)))
            for panel in sorted({key>>16 for key in tags}):
                grid={key&65535:dest for key,dest in tags.items() if key>>16==panel}
                rows=1+max(k>>8 for k in grid)
                cols=1+max(k&255 for k in grid)
                attached=[(vertex,tags[key]) for vertex,key in copies if key>>16==panel]
                ids=[grid[r*256+c] for r in range(rows) for c in range(cols)]
                panels.append((len(table),panel>>8,rows,cols,ids,attached))

    # Bake shared attachments into their host draw ranges. Preserve the
    # six-slot GD14 table and local indices for both skinning and CL01.
    for slot in SLOTS:
        for kind in TYPES[:3 if slot in SLOTS[:2] else 2]:
            obj = saved[slot,kind]
            start = len(ibuf)//2
            base = len(vbuf)//52
            append_mesh(obj,V(),base)
            if (slot,kind) in shared:
                extra=shared[slot,kind]
                append_mesh(extra,extra.location-obj.location,base)
            count=len(vbuf)//52-base
            table.append((start,len(ibuf)//2-start,base))
            print(slot,kind,count,table[-1][1]//3)
    with (HERE/'armor.bin').open('wb') as f:
        f.write(struct.pack('<4sII',b'GD14',len(vbuf)//52,len(ibuf)//2))
        for item in table:
            f.write(struct.pack('<III',*item))
        f.write(vbuf)
        f.write(ibuf)
    with (HERE/'cloth.bin').open('wb') as f:
        f.write(struct.pack('<4sII',b'CL01',len(vbuf)//52,len(panels)))
        for part,kind,rows,cols,ids,attached in panels:
            f.write(struct.pack('<5I',part,kind,rows,cols,len(attached)))
            f.write(struct.pack(f'<{len(ids)}I',*ids))
            for pair in attached:f.write(struct.pack('<II',*pair))
    print('Fabric grids',len(panels),'nodes',sum(len(p[4]) for p in panels))


if __name__ == '__main__':
    export()
