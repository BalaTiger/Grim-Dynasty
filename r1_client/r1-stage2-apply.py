"""Stage two: pose the character with the recovered AffineParts model, then render it.

The composition rule comes from SkeletalPose::CacheCoords 0x1b02c0:
    R = (scale applied to matrixOf(quaternionB)) * matrixOf(quaternionA)
with row major matrices and column vector points, so quaternionA is applied first.

Per bone the animation supplies two tracks: one with a varying quaternion and a
(1,1,1) triple, one with an identity quaternion and a small varying triple. Read
through AffineParts those are {quaternionA, scale} and {quaternionB, translation}.

Bind data comes from the mesh: a 3x3 rotation at record +0x28 and a float3 at +0x4C.
"""
import importlib.util
import json
import math
import os
import struct

ROOT = r'C:\Users\zhuzi\Documents\Grim-Dynasty'
BASE = os.path.join(ROOT, '.tooling')
MESH = os.path.join(BASE, 'arc-extract', 'hero_body_noarmor.msh')
ANM = os.path.join(BASE, 'anims', 'hero01_idle.anm')

SKEL_START, SKEL_REC, SKEL_N = 436829, 88, 57
V_START, V_STRIDE, V_COUNT = 141, 76, 5486
FRAMES = 101


# ---------------------------------------------------------------- matrix helpers
def mm(a, b):
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def mm3(a, b):
    return [sum(a[r * 3 + k] * b[k * 3 + c] for k in range(3)) for r in range(3) for c in range(3)]


def mat_from(r9, pos):
    return [r9[0], r9[1], r9[2], pos[0],
            r9[3], r9[4], r9[5], pos[1],
            r9[6], r9[7], r9[8], pos[2],
            0.0, 0.0, 0.0, 1.0]


def q2m(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
            2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
            2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]


def scale_rows(r9, sx, sy, sz):
    return [r9[0] * sx, r9[1] * sx, r9[2] * sx,
            r9[3] * sy, r9[4] * sy, r9[5] * sy,
            r9[6] * sz, r9[7] * sz, r9[8] * sz]


def inv_affine(m):
    t = [m[0], m[4], m[8], m[1], m[5], m[9], m[2], m[6], m[10]]
    tx, ty, tz = m[3], m[7], m[11]
    return [t[0], t[1], t[2], -(t[0] * tx + t[1] * ty + t[2] * tz),
            t[3], t[4], t[5], -(t[3] * tx + t[4] * ty + t[5] * tz),
            t[6], t[7], t[8], -(t[6] * tx + t[7] * ty + t[8] * tz),
            0, 0, 0, 1]


# ---------------------------------------------------------------- data
def load_skeleton(d):
    out = []
    for i in range(SKEL_N):
        o = SKEL_START + i * SKEL_REC
        seg = d[o:o + SKEL_REC]
        z = seg.find(b'\x00')
        name = seg[:z].decode('latin1', 'replace').strip()
        rot = struct.unpack_from('<9f', seg, 40)
        pos = struct.unpack_from('<3f', seg, 76)
        out.append({'i': i, 'name': name, 'rot': rot, 'pos': pos})
    return out


def load_pairs(d):
    n = len(d)
    TR = FRAMES * 28

    def score(t):
        ok = 0
        for f in range(FRAMES):
            o = t + f * 28
            if o + 16 > n:
                return 0
            q = struct.unpack_from('<4f', d, o)
            if any(x != x or abs(x) > 10 for x in q):
                continue
            if 0.95 < math.sqrt(sum(x * x for x in q)) < 1.05:
                ok += 1
        return ok

    blocks = []
    t = 5708
    while t + TR <= n:
        if score(t) < 95:
            break
        name = None
        for back in range(4, 64):
            o = t - back
            if o < 0:
                break
            L = struct.unpack_from('<I', d, o)[0]
            if 3 <= L <= 24 and o + 4 + L <= n:
                nm = d[o + 4:o + 4 + L]
                if all(32 <= c < 127 for c in nm):
                    name = nm.decode('latin1')
                    break
        blocks.append((name, t))
        nxt = t + TR
        if nxt + TR <= n and score(nxt) >= 95:
            t = nxt
        else:
            f2 = None
            for c in range(nxt, min(nxt + 3000, n - TR)):
                if score(c) >= 100:
                    f2 = c
                    break
            if f2 is None:
                break
            t = f2
    pairs = {}
    for i in range(0, len(blocks) - 1, 2):
        nm, t1 = blocks[i]
        _, t2 = blocks[i + 1]
        if nm and nm not in pairs:
            pairs[nm] = (t1, t2)
    return pairs


def derive_parent(name, names):
    simple = {
        'Bip01': None, 'Bip01 Pelvis': 'Bip01', 'Bip01 Spine': 'Bip01 Pelvis',
        'Bip01 Spine1': 'Bip01 Spine', 'Bip01 Neck': 'Bip01 Spine1', 'Bip01 Head': 'Bip01 Neck',
        'Bip01 L Thigh': 'Bip01 Pelvis', 'Bip01 R Thigh': 'Bip01 Pelvis',
        'Bip01 L Calf': 'Bip01 L Thigh', 'Bip01 R Calf': 'Bip01 R Thigh',
        'Bip01 L Foot': 'Bip01 L Calf', 'Bip01 R Foot': 'Bip01 R Calf',
        'Bip01 L Toe0': 'Bip01 L Foot', 'Bip01 R Toe0': 'Bip01 R Foot',
        'Bip01 L Clavicle': 'Bip01 Spine1', 'Bip01 R Clavicle': 'Bip01 Spine1',
        'Bip01 L UpperArm': 'Bip01 L Clavicle', 'Bip01 R UpperArm': 'Bip01 R Clavicle',
        'Bip01 L Forearm': 'Bip01 L UpperArm', 'Bip01 R Forearm': 'Bip01 R UpperArm',
        'Bip01 L ForeTwist': 'Bip01 L Forearm', 'Bip01 R ForeTwist': 'Bip01 R Forearm',
        'Bip01 L Hand': 'Bip01 L Forearm', 'Bip01 R Hand': 'Bip01 R Forearm',
        'Bip01 L Finger0': 'Bip01 L Hand', 'Bip01 L Finger1': 'Bip01 L Finger0',
        'Bip01 R Finger0': 'Bip01 R Hand', 'Bip01 R Finger1': 'Bip01 R Finger0',
        'Bone_Shoulder_L': 'Bip01 L Clavicle', 'Bone_Shoulder_R': 'Bip01 R Clavicle',
        'Bip01 L Weapon': 'Bip01 L Hand', 'Bip01 R Weapon': 'Bip01 R Hand',
        'Weapon_L_Parent': 'Bip01 L Hand', 'Weapon_R_Parent': 'Bip01 R Hand',
        'Weapon_L_Parent_Fix': 'Weapon_L_Parent', 'Weapon_R_Parent_Fix': 'Weapon_R_Parent',
    }
    if name in simple:
        return simple[name]
    # cloth: chain by trailing digits, otherwise hang off the pelvis
    if name.startswith('CoatTail_'):
        for tail in ('02', '03', '04', '05'):
            if name.endswith(tail):
                cand = name[:-2] + '%02d' % (int(tail) - 1)
                if cand in names:
                    return cand
        return 'Bip01 Pelvis'
    if name.startswith('Coat_Loin'):
        for k in (3, 2):
            if name.endswith(str(k)):
                cand = 'Coat_Loin_%d' % (k - 1)
                if cand in names:
                    return cand
        return 'Bip01 Pelvis'
    if name == 'Target_CTRL':
        return None
    return 'Bip01 Pelvis'


def chain_world(by, par, local_of):
    W = {}

    def go(nm):
        if nm in W:
            return W[nm]
        m = local_of(nm)
        p = par.get(nm)
        if p and p in by and p != nm:
            W[nm] = mm(go(p), m)
        else:
            W[nm] = m
        return W[nm]

    for nm in by:
        go(nm)
    return W


def main():
    d = open(MESH, 'rb').read()
    a = open(ANM, 'rb').read()
    bones = load_skeleton(d)
    by = {b['name']: b for b in bones if b['name']}
    names = set(by)
    par = {nm: derive_parent(nm, names) for nm in by}
    pairs = load_pairs(a)

    vpos = [struct.unpack_from('<3f', d, V_START + i * V_STRIDE + 0) for i in range(V_COUNT)]
    vuv = [struct.unpack_from('<2f', d, V_START + i * V_STRIDE + 12) for i in range(V_COUNT)]
    vnrm = [struct.unpack_from('<3f', d, V_START + i * V_STRIDE + 20) for i in range(V_COUNT)]
    vidx = [struct.unpack_from('<4B', d, V_START + i * V_STRIDE + 32) for i in range(V_COUNT)]
    vwt = [struct.unpack_from('<4f', d, V_START + i * V_STRIDE + 36) for i in range(V_COUNT)]
    tris = [struct.unpack_from('<H', d, 417093 + t * 2)[0] for t in range(9786)]
    rawmap = json.load(open(os.path.join(BASE, 'rawmap.json')))

    # bind local transforms: the mesh 3x3 is column major
    def bind_rot(nm):
        r = by[nm]['rot']
        return (r[0], r[3], r[6], r[1], r[4], r[7], r[2], r[5], r[8])

    bind_local = lambda nm: mat_from(bind_rot(nm), by[nm]['pos'])
    bindW = chain_world(by, par, bind_local)

    def pose_frame(mode, frame):
        """mode selects how the two animation quaternions are assigned."""
        AL = {}
        for nm in by:
            pr = pairs.get(nm)
            if pr is None:
                AL[nm] = mat_from(bind_rot(nm), by[nm]['pos'])
                continue
            tA, tB = pr
            qA = struct.unpack_from('<4f', a, tA + frame * 28)
            sA = struct.unpack_from('<3f', a, tA + frame * 28 + 16)
            qB = struct.unpack_from('<4f', a, tB + frame * 28)
            pB = struct.unpack_from('<3f', a, tB + frame * 28 + 16)

            def is_scale(v):
                return abs(v[0] - 1) < 1e-3 and abs(v[1] - 1) < 1e-3 and abs(v[2] - 1) < 1e-3

            scale = sA if not is_scale(sA) else (1.0, 1.0, 1.0)
            trans = (by[nm]['pos'][0] + pB[0], by[nm]['pos'][1] + pB[1], by[nm]['pos'][2] + pB[2])

            mA = q2m(qA)
            mB = q2m(qB)
            if mode == 'animAB':
                r9 = mm3(scale_rows(mB, *scale), mA)
            elif mode == 'animBA':
                r9 = mm3(scale_rows(mA, *scale), mB)
            elif mode == 'bindA_animB':
                r9 = mm3(scale_rows(bind_rot(nm), *scale), mA)
            elif mode == 'animA_bindB':
                r9 = mm3(scale_rows(mA, *scale), bind_rot(nm))
            else:
                r9 = mm3(bind_rot(nm), mA)
            AL[nm] = mat_from(r9, trans)
        return chain_world(by, par, lambda nm: AL[nm])

    def skin(animW):
        S = {nm: mm(animW[nm], inv_affine(bindW[nm])) for nm in bindW}
        out = []
        for i in range(V_COUNT):
            v = vpos[i]
            acc = [0.0, 0.0, 0.0]
            ws = 0.0
            for k in range(4):
                w = vwt[i][k]
                if w <= 0:
                    continue
                nm = rawmap.get(str(vidx[i][k]))
                if nm is None or nm not in S:
                    continue
                M = S[nm]
                acc[0] += w * (M[0] * v[0] + M[1] * v[1] + M[2] * v[2] + M[3])
                acc[1] += w * (M[4] * v[0] + M[5] * v[1] + M[6] * v[2] + M[7])
                acc[2] += w * (M[8] * v[0] + M[9] * v[1] + M[10] * v[2] + M[11])
                ws += w
            out.append((acc[0] / ws, acc[1] / ws, acc[2] / ws) if ws > 0 else v)
        return out

    modes = ['animAB', 'animBA', 'bindA_animB', 'animA_bindB', 'bindXanim']
    results = []
    for mode in modes:
        w = pose_frame(mode, 0)
        sk = skin(w)
        ms = max(math.dist(vpos[i], sk[i]) for i in range(V_COUNT))
        ys = [p[1] for p in sk]
        results.append((ms, mode, min(ys), max(ys)))
        print("%-12s maxshift %6.3f  Y[%6.2f,%6.2f]" % (mode, ms, min(ys), max(ys)))

    results.sort()
    best_ms, best_mode, _, _ = results[0]
    print("\nbest mode: %s with maxshift %.3f" % (best_mode, best_ms))

    # render the best mode with the stage one terrain scene
    spec = importlib.util.spec_from_file_location('s1', os.path.join(BASE, 'r1-stage1-render.py'))
    s1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s1)

    posed = skin(pose_frame(best_mode, 0))
    ground = s1.flat_ground()
    outdir = os.path.join(BASE, 'r1-stage2')
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(os.path.join(outdir, 'frames'), exist_ok=True)

    # three orbits of the standing pose
    imgs = []
    for tag, yaw in (('posed_front.png', math.pi),
                     ('posed_three_quarter.png', math.pi * 0.72),
                     ('posed_side.png', math.pi * 0.5)):
        s1.OUT = os.path.join(BASE, 'r1-stage1-stub')  # render() writes into s1.OUT
        os.makedirs(s1.OUT, exist_ok=True)
        res = s1.render(ground, (posed, vuv, vnrm, tris), s1.PITCH_DEG, yaw, tag)
        src = os.path.join(s1.OUT, tag)
        dst = os.path.join(outdir, tag)
        os.replace(src, dst)
        imgs.append(dst)
        print("rendered", dst, res)

    rec = {'mode': best_mode, 'maxshift': best_ms,
           'sweep': [{'mode': m, 'maxshift': round(s, 4), 'ymin': round(y0, 3), 'ymax': round(y1, 3)}
                     for s, m, y0, y1 in results],
           'images': [os.path.basename(p) for p in imgs]}
    json.dump(rec, open(os.path.join(outdir, 'stage2_record.json'), 'w'), indent=1)
    return imgs, rec


if __name__ == '__main__':
    main()
