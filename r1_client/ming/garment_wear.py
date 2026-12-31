"""Bake irregular contact wear on the assembled pieces in rest coordinates.

RGB is a linear multiplier over the editable dye. Separate material families
react differently to a shared abrasion field. Skin, hair, gems and eyes are
never painted. Only used inside Blender.
"""
import numpy as np
from ming.material_profile import Finish


def ramp(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def mottling(x, y, z):
    # Continuous lattice noise so neighbouring panels agree even at split UVs.
    a,b,c = np.floor(x),np.floor(y),np.floor(z)
    u,v,w = (ramp(0,1,s) for s in (x-a,y-b,z-c))
    value = np.zeros_like(x)
    for i in (0,1):
        for j in (0,1):
            for k in (0,1):
                seed = (a+i)*31.743+(b+j)*19.935+(c+k)*67.093
                f = np.sin(seed)*43758.5453
                value += (f-np.floor(f))*(u if i else 1-u)*(v if j else 1-v)*(w if k else 1-w)
    return value


def weather(mesh, panels):
    n=len(mesh.vertices)
    # Blender's RNA bulk API reads float32. Evaluate the noise hash in float64.
    coords=np.empty(3*n,np.float32)
    mesh.vertices.foreach_get('co',coords)
    x,z,y=coords.astype(float).reshape(-1,3).T
    z=-z
    mat=np.zeros(n,int)
    for f in mesh.polygons:
        mat[list(f.vertices)]=f.material_index
    family=np.array([m['ming_finish'] for m in mesh.materials])[mat]
    dye=np.array([m.diffuse_color[:3] for m in mesh.materials])[mat]
    metal=(family==Finish.COPPER)|(family==Finish.STEEL)
    leather=family==Finish.LEATHER
    active=family<=Finish.COPPER
    edges=np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('edge_index',edges)
    free=np.zeros(n)
    for i in np.flatnonzero(np.bincount(edges,minlength=len(mesh.edges))==1):
        free[list(mesh.edges[int(i)].vertices)]=1

    broad=mottling(x*6+7.28,y*5,z*7)
    fleck=mottling(x*29,y*34,z*27)
    nap=mottling(x*71,y*49,z*93)
    broken=ramp(.31,.68,.47*broad+.34*fleck+.19*nap)
    edge=free*(.25+.75*broken)
    cuff=ramp(.14,.32,abs(x))*ramp(.29,.07,abs(y-1.63))
    knee=ramp(.22,.035,abs(y-.74))*ramp(-.01,.15,z)
    sash=ramp(.118,.032,abs(y-1.49))
    shoulder=ramp(.21,.04,abs(y-2.02))*ramp(.13,.31,abs(x))
    rub=np.maximum.reduce([cuff,knee,shoulder,.67*sash])
    hem=np.zeros(n)
    trim=np.ones(n)
    for first,stop,kind,h,w in panels:
        t,u=np.indices((h,w)).reshape(2,-1)/np.array([[h-1],[w-1]])
        region=slice(first,stop)
        hem[region]=ramp(.65,1,t) if w>5 else 0.
        # Dye the woven guard bands into the cloth. No floating trim.
        if w>5:
            trim[region]=np.where((np.abs(t-.818)<.019)|(abs(t-.905)<.016),.53,1.)
        else:
            trim[region]=np.where((u==0)|(u==1),.61,1.)

    sludge=ramp(.57,.085,y+.23*(broad-.5)+.075*(fleck-.5))
    dirt=np.maximum(sludge,hem*.85)*(.26+.74*broken)
    recess=ramp(.39,.14,broad*.63+fleck*.37)
    scuff=np.clip((.29+.68*rub+.48*hem)*broken+.67*edge,0,1)
    wash=(.72+.51*(fleck-.5)+.31*(broad-.5)-.31*recess)*trim
    def blend(base, color, strength):
        return base+(color-base)*strength[:,None]
    base=dye*wash[:,None]
    # Exposed linen and split hide lighten along ridges. On plate, preserve
    # the unpolished blackening between scattered bright nicks.
    raw=np.where(leather[:,None],(.217,.111,.056),np.sqrt(dye)*(.59,.535,.46))
    base=blend(base,raw,scuff*np.where(leather,.55,.39))
    copper=family==Finish.COPPER
    oxide=np.where(copper[:,None],(.028,.055,.043),(.091,.038,.017))
    steel=blend(dye*(wash+.13)[:,None],oxide,.71*recess)
    glint=np.where(copper[:,None],(.63,.357,.127),(.32,.34,.35))
    steel=blend(steel,glint,.47*edge+.26*scuff*ramp(.62,.85,nap))
    base=np.where(metal[:,None],steel,base)
    # Dark damp wicking below a lighter dusty tideline.
    base=blend(base,(.049,.031,.021),dirt*.83)
    salt=np.maximum(hem,sludge)
    base=blend(base,(.145,.102,.062),.30*broken*np.exp(-((salt-.37)/.155)**2))
    tint=np.ones((n,4),np.float32)
    tint[active,:3]=np.clip(base[active]/np.maximum(dye[active],.001),.18,6.)
    attr=mesh.color_attributes.new(name='MingWear',type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set('color',tint.ravel())


def preview_wear(mat):
    """Multiply in the same order as the exported linear vertex colour."""
    if mat['ming_finish']>Finish.COPPER:
        return
    tree=mat.node_tree
    shader=tree.nodes.get('Principled BSDF')
    base=shader.inputs['Base Color']
    source=base.links[0].from_socket
    paint=tree.nodes.new('ShaderNodeAttribute')
    paint.attribute_name='MingWear'
    paint.location=(-480,690)
    combine=tree.nodes.new('ShaderNodeMixRGB')
    combine.location=(-245,460)
    combine.blend_type='MULTIPLY'
    tree.links.new(paint.outputs['Alpha'],combine.inputs[0])
    tree.links.new(source,combine.inputs[1])
    tree.links.new(paint.outputs['Color'],combine.inputs[2])
    tree.links.new(combine.outputs[0],base)
