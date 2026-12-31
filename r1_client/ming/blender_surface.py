"""Dressed asset previews use the same local CC0 maps and rest coordinates as D3D."""
from pathlib import Path
from functools import lru_cache
import bpy
import numpy as np

HERE=Path(__file__).resolve().parent
# Layer name, linear mean luminance, repeats per unit, mean perceptual roughness.
LAYERS=[
    ('rough_wood',.13162,.58,.51),('worn_cracked_plaster',.17425,.34,.87),
    ('grey_roof_tiles',.11337,.38,.52),('rock_wall_02',.08202,.34,.81),
    ('chinese_cedar_bark',.05882,.83,.93),('forest_floor',.25868,.34,.74),
    ('rough_linen',.39863,.375,.72),('brown_leather',.03771,.88,.66),
    ('rusty_metal_02',.30428,1.37,.42),('slate_floor',.01556,.278,.125),
    ('mossy_brick',.01658,.348,.98),('leafy_grass',.24425,1.16,.69),
    ('quatrefoil_jacquard_fabric',.06368,.94,.72)]


def layer_for(rgb,kind):
    if kind>=63 and (kind&31)==31:return 6
    if kind==0:return 1 if (rgb>>16)>110 and (rgb&255)>92 else 0
    if kind==1:return 9 if rgb in (0x85847c,0xb6ae9c,0x555258) else 10
    return {2:2,3:0,5:5,6:5,7:5,31:6,32:3,33:4,34:11,35:0,36:1,37:8,38:6,39:11,40:11}.get(kind)


def project(mesh):
    # Generate UVs per loop so seams never split a bound vertex or its cloth ID.
    coords=np.empty(len(mesh.vertices)*3,np.float32)
    mesh.vertices.foreach_get('co',coords)
    vert=np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('vertex_index',vert)
    count=np.empty(len(mesh.polygons),np.int32)
    normal=np.empty(len(mesh.polygons)*3,np.float32)
    mesh.polygons.foreach_get('normal',normal)
    mesh.polygons.foreach_get('loop_total',count)
    side=np.repeat(np.abs(normal.reshape(-1,3)).argmax(axis=1),count)
    x,y,z=coords.reshape(-1,3)[vert].T
    uv=np.column_stack((np.where(side==0,-y,x),np.where(side==2,y,z)))
    mesh.uv_layers.new(name='Ming',do_init=False).data.foreach_set('uv',uv.ravel())


@lru_cache(None)
def image(name,kind):
    path='source/polyhaven/'+name+'_'+kind+'_1k.jpg'
    tex=bpy.data.images.load(str(HERE/path))
    tex.filepath='//'+path
    if kind!='diff':tex.colorspace_settings.name='Non-Color'
    return tex


def surface(mat,layer,weave_scale=None):
    if layer is None:return
    name,mean,scale,mean_rough=LAYERS[layer]
    graph=mat.node_tree
    bsdf=graph.nodes.get('Principled BSDF')
    if weave_scale is not None:
        # Close-woven head linen has a much smaller yarn pitch than the coat.
        scale=weave_scale
        bsdf.inputs['Sheen Weight'].default_value=.16
        bsdf.inputs['Sheen Roughness'].default_value=.72
        bsdf.inputs['Sheen Tint'].default_value=(.23,.31,.37,1.)
    def node(kind,x,y):
        n=graph.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def link(a,slot,b,key):
        graph.links.new(a.outputs[slot],b.inputs[key])
    uv=node('TexCoord',-1540,110)
    freq=node('VectorMath',-1310,110)
    freq.operation='SCALE'
    freq.inputs['Scale'].default_value=scale
    link(uv,'UV',freq,0)
    def texture(kind,y):
        n=node('TexImage',-1080,y)
        n.image=image(name,kind)
        link(freq,0,n,'Vector')
        return n
    diffuse=texture('diff',460)
    if 'ming_finish' in mat:
        # Use luminance as in armor.hlsl. HSV desaturation keeps the peak
        # channel of the scarlet jacquard, whitening pale binding and silk.
        grey=node('RGBToBW',-870,660)
        link(diffuse,0,grey,0)
        hue=node('MixRGB',-725,416)
        hue.inputs[0].default_value=.22 if layer==7 else .04
        link(grey,0,hue,1)
        link(diffuse,0,hue,2)
        if weave_scale is not None:
            # Preserve the relief of yarn in a dark dye without increasing
            # specular response or sharpening other linen on the coat.
            yarn=node('VectorMath',-645,590)
            yarn.operation='MULTIPLY_ADD'
            yarn.inputs[1].default_value=(1.75,)*3
            yarn.inputs[2].default_value=(-.75*mean,)*3
            link(hue,0,yarn,0)
            hue=yarn
    else:
        hue=node('HueSaturation',-741,416)
        hue.inputs['Saturation'].default_value=.19
        link(diffuse,0,hue,'Color')
    color=node('MixRGB',-491,410)
    color.blend_type='MULTIPLY'
    color.inputs[0].default_value=1
    color.inputs[1].default_value=tuple(c/mean for c in mat.diffuse_color[:3])+(1.,)
    link(hue,0,color,2)
    link(color,0,bsdf,'Base Color')
    normal=node('NormalMap',-490,-220)
    normal.inputs['Strength'].default_value=.84 if weave_scale else {1:.23,6:.92,7:.66,8:.52,9:.39,12:.54}.get(layer,.57)
    link(texture('nor_gl',-248),0,normal,'Color')
    link(normal,0,bsdf,'Normal')
    rough=node('Math',-492,75)
    rough.operation='MULTIPLY_ADD'
    rough.inputs[1].default_value=.55
    rough.inputs[2].default_value=mat.roughness-.55*mean_rough
    link(texture('rough',123),0,rough,0)
    link(rough,0,bsdf,'Roughness')
