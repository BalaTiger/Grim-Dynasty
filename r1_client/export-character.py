"""Export the character for GPU skinning.

The Python side owns the parts that were reverse engineered; the shader only does the
per vertex blend. That split matters: the bone chain, the animation sampling and the
bind pose maths are all already verified against the runtime, so they stay where they are
and the export only carries their results.

Three files come out of this:

  char_verts.bin   header (u32 count, u32 stride) then count records of
                   position 3f, normal 3f, uv 2f, blendIndices 4B, blendWeight 4f
                   The blend indices are remapped from the mesh's raw 0..26 range onto
                   slot numbers 0..56 so the shader can index a bone array directly.

  char_idx.bin     header (u32 count) then count u16 indices

  char_anim.bin    header (u32 boneCount, u32 frameCount, u32 clipCount) then, per clip,
                   a u32 first frame and u32 frame count, then per frame
                   boneCount 4x4 float skin matrices, row major

A skin matrix is animatedWorld times inverse(bindWorld), which is the same composition
the CPU path uses, so a GPU skinned frame and a CPU skinned frame should agree.
"""
from __future__ import annotations

import importlib.util
import json
import os
import struct
import sys

# Paths are resolved relative to this file, and the extracted game data is looked up through
# the R1_SOURCE environment variable when it is set. The extracted meshes and animations are
# not part of this repository: they come from the shipped game files and are produced by the
# extraction steps described in docs/reverse-client. Point R1_SOURCE at that directory.
BASE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.environ.get('R1_SOURCE', BASE)
sys.path.insert(0, BASE)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


s2 = load(os.path.join(BASE, 'r1-stage2-apply.py'), 's2')
s1 = load(os.path.join(BASE, 'r1-stage1-render.py'), 's1')
cp3 = load(os.path.join(BASE, 'r1-click-path3.py'), 'cp3')


def inv_affine(m):
    t = [m[0], m[4], m[8], m[1], m[5], m[9], m[2], m[6], m[10]]
    tx, ty, tz = m[3], m[7], m[11]
    return [t[0], t[1], t[2], -(t[0] * tx + t[1] * ty + t[2] * tz),
            t[3], t[4], t[5], -(t[3] * tx + t[4] * ty + t[5] * tz),
            t[6], t[7], t[8], -(t[6] * tx + t[7] * ty + t[8] * tz),
            0, 0, 0, 1]


def main():
    d = open(s2.MESH, 'rb').read()
    recs = s2.load_skeleton(d)
    par = {int(k): v for k, v in
           json.load(open(os.path.join(BASE, 'assets', 'mesh', 'runtime-parents.json'))).items()}
    rawmap = json.load(open(os.path.join(BASE, 'assets', 'mesh', 'rawmap.json')))

    # bone name to slot index, in the order the chain walks them
    names = [recs[k]['name'] for k in sorted(par)]
    slot_of = {n: i for i, n in enumerate(names)}
    bone_count = len(names)
    print('bones: %d' % bone_count)

    # ---- vertices, reinterleaved into the layout the shader declares
    vpos = [struct.unpack_from('<3f', d, s2.V_START + i * s2.V_STRIDE + 0) for i in range(s2.V_COUNT)]
    vuv = [struct.unpack_from('<2f', d, s2.V_START + i * s2.V_STRIDE + 12) for i in range(s2.V_COUNT)]
    vnrm = [struct.unpack_from('<3f', d, s2.V_START + i * s2.V_STRIDE + 20) for i in range(s2.V_COUNT)]
    vidx = [struct.unpack_from('<4B', d, s2.V_START + i * s2.V_STRIDE + 32) for i in range(s2.V_COUNT)]
    vwt = [struct.unpack_from('<4f', d, s2.V_START + i * s2.V_STRIDE + 36) for i in range(s2.V_COUNT)]

    # every raw index that actually appears must map to a bone slot, or a vertex would
    # silently lose an influence and deform wrongly
    missing = set()
    remap = {}
    for i in range(s2.V_COUNT):
        for k in range(4):
            raw = str(vidx[i][k])
            if vwt[i][k] <= 0:
                continue
            name = rawmap.get(raw)
            if name is None or name not in slot_of:
                missing.add(raw)
                continue
            remap[int(raw)] = slot_of[name]
    if missing:
        print('WARNING: raw indices with no bone slot: %s' % sorted(missing))

    # Two things have to be true before this is safe for a GPU blend.
    #
    # First, the mesh stores raw indices in the 0..26 range, and only the ones that appear
    # with a non zero weight are in the remap. Writing an unmapped raw index straight into
    # the vertex would then point past the end of the 56 entry bone array; the first export
    # produced indices up to 255 that way.
    #
    # Second, the weights do not sum to one on most vertices. The CPU path divides by the
    # accumulated weight, so it never noticed. A shader that sums weighted matrices without
    # normalising would scale those vertices, which spread the figure across the screen.
    # Normalising here keeps the shader simple and matches the CPU result exactly.
    zero_weight_vertices = 0
    for i in range(s2.V_COUNT):
        wsum = sum(max(0.0, w) for w in vwt[i])
        if wsum <= 1e-8:
            zero_weight_vertices += 1
    if zero_weight_vertices:
        print('vertices with no usable weight: %d, they will use bone slot 0' % zero_weight_vertices)

    verts_path = os.path.join(BASE, 'assets', 'derived', 'char_verts.bin')
    with open(verts_path, 'wb') as f:
        # 52, not 48: position 12 + normal 12 + uv 8 + blend indices 4 + weights 16.
        # Declaring 48 while writing 52 shifted every record from the first vertex on,
        # which is what produced bone indices of 255 on the read side.
        f.write(struct.pack('<II', s2.V_COUNT, 52))
        for i in range(s2.V_COUNT):
            f.write(struct.pack('<3f', *vpos[i]))
            f.write(struct.pack('<3f', *vnrm[i]))
            f.write(struct.pack('<2f', *vuv[i]))
            raw = [int(vidx[i][k]) for k in range(4)]
            wts = [max(0.0, w) for w in vwt[i]]
            wsum = sum(wts)
            if wsum <= 1e-8:
                bi = [0, 0, 0, 0]
                wts = [1.0, 0.0, 0.0, 0.0]
            else:
                wts = [w / wsum for w in wts]
                bi = []
                for k in range(4):
                    if wts[k] <= 0.0:
                        bi.append(0)
                    else:
                        bi.append(remap.get(raw[k], 0))
            for b in bi:
                if b > 55:
                    raise SystemExit('bone slot %d out of range' % b)
            f.write(struct.pack('<4B', *bi))
            f.write(struct.pack('<4f', *wts))
    print('verts: %s  %d bytes' % (os.path.basename(verts_path), os.path.getsize(verts_path)))

    # ---- indices
    tris = [struct.unpack_from('<H', d, 417093 + t * 2)[0] for t in range(9786)]
    idx_path = os.path.join(BASE, 'assets', 'derived', 'char_idx.bin')
    with open(idx_path, 'wb') as f:
        f.write(struct.pack('<I', len(tris)))
        for t in tris:
            f.write(struct.pack('<H', t))
    print('indices: %d  %d bytes' % (len(tris), os.path.getsize(idx_path)))

    # ---- animation
    # The chain is built here from the same verified primitives rather than from the demo
    # widget, so this exporter does not depend on that file's internal wrapper. The rule
    # is unchanged: animatedWorld times inverse(bindWorld), with the animation rotation
    # composed as bindColumnMajor times transpose(quatMatrix(q)).
    import r1_anm

    def bind_rot(b):
        r = b['rot']
        return (r[0], r[3], r[6], r[1], r[4], r[7], r[2], r[5], r[8])

    def mm3(A, B):
        return [sum(A[r * 3 + k] * B[k * 3 + c] for k in range(3))
                for r in range(3) for c in range(3)]

    def chain(clip, frame_f):
        world = {}

        def go(k):
            if k in world:
                return world[k]
            b = recs[k]
            rot = bind_rot(b)
            if clip is not None and clip.has(b['name']):
                got = clip.sample(b['name'], frame_f)
                if got is not None:
                    _p, q, sc = got
                    rot = mm3(rot, r1_anm.transpose3(r1_anm.quat_to_matrix(q)))
                    if any(abs(c - 1) > 1e-3 for c in sc):
                        rot = [rot[0] * sc[0], rot[1] * sc[0], rot[2] * sc[0],
                               rot[3] * sc[1], rot[4] * sc[1], rot[5] * sc[1],
                               rot[6] * sc[2], rot[7] * sc[2], rot[8] * sc[2]]
            m = s2.mat_from(rot, b['pos'])
            p = par.get(k, -1)
            world[k] = s2.mm(go(p), m) if (p >= 0 and p != k) else m
            return world[k]

        for k in par:
            go(k)
        return world

    bind_world = chain(None, 0.0)
    slot_bone = {names[i]: [kk for kk in par if recs[kk]['name'] == names[i]][0]
                 for i in range(bone_count)}

    def skin_matrices(clip_name):
        clip = r1_anm.Clip(os.path.join(BASE, 'assets', 'anims', clip_name + '.anm'))
        out = []
        for f in range(clip.frames):
            aw = chain(clip, float(f))
            frame = []
            for n in names:
                k = slot_bone[n]
                frame.extend(s2.mm(aw[k], inv_affine(bind_world[k])))
            out.append(frame)
        return clip.frames, out

    clips = []
    for clip_name in ('hero01_run', 'hero01_idle'):
        frames, mats = skin_matrices(clip_name)
        clips.append((clip_name, frames, mats))
        print('clip %-14s frames %d, %d floats' % (clip_name, frames, frames * bone_count * 16))

    anim_path = os.path.join(BASE, 'assets', 'derived', 'char_anim.bin')
    with open(anim_path, 'wb') as f:
        f.write(struct.pack('<III', bone_count, max(c[1] for c in clips), len(clips)))
        for _name, frames, mats in clips:
            f.write(struct.pack('<II', 0, frames))
            for frame in mats:
                f.write(struct.pack('<%df' % len(frame), *frame))
    print('anim: %s  %d bytes' % (os.path.basename(anim_path), os.path.getsize(anim_path)))

    # ---- texture
    from PIL import Image
    im = Image.open(os.path.join(BASE, 'assets', 'textures', 'hero02-fixed.png')).convert('RGBA')
    tex_path = os.path.join(BASE, 'assets', 'derived', 'char_rgba.bin')
    with open(tex_path, 'wb') as f:
        f.write(struct.pack('<II', im.size[0], im.size[1]))
        f.write(im.tobytes())
    print('texture: %dx%d  %d bytes' % (im.size[0], im.size[1], os.path.getsize(tex_path)))


if __name__ == '__main__':
    main()
