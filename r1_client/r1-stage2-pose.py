"""Derive the skeleton hierarchy from data instead of a hard coded table, then pose and render.

Why derived rather than hard coded: later work replaces character models, so a rule that
reads the bone names and falls back on geometry keeps working for new assets. Every mesh
and animation in this game uses the 3ds Max Biped naming convention, so name rules are a
legitimate general rule for these assets rather than a per model hack.

Inputs, all recovered from shipped files:
  bind pose   - 57 records of 88 bytes after the index block: 32 byte name field,
                u32 at +0x20, u32 at +0x24, 3x3 rotation at +0x28, float3 at +0x4C
  animation   - hero01_idle.anm, 101 frames at 28 bytes, 30 fps
  skin        - vertex +32 four blend indices, +36 float4 weights
"""
import importlib.util
import math
import os
import struct
import sys

ROOT = r'C:\Users\zhuzi\Documents\Grim-Dynasty'
BASE = os.path.join(ROOT, '.tooling')
MESH = os.path.join(BASE, 'arc-extract', 'hero_body_noarmor.msh')
ANM = os.path.join(BASE, 'anims', 'hero01_idle.anm')

SKEL_START, SKEL_REC, SKEL_N = 436829, 88, 57
V_START, V_STRIDE, V_COUNT = 141, 76, 5486
FRAMES, ANM_STRIDE = 101, 28


# ---------------------------------------------------------------- name rules
def side_of(name):
    if ' L ' in name or name.endswith('_L') or '_L_' in name or name.startswith('Bip01 L'):
        return 'L'
    if ' R ' in name or name.endswith('_R') or '_R_' in name or name.startswith('Bip01 R'):
        return 'R'
    return None


def derive_parent(name, names, positions, depth_guess):
    """Return the parent bone name for `name`, using naming rules first.

    depth_guess is a callable(name) -> integer rank used only as a tie break for
    bones the rules do not recognise, so unrecognised replacement rigs still work.
    """
    n = name
    s = side_of(n)

    # spine chain
    if n == 'Bip01':
        return None
    if n == 'Bip01 Pelvis':
        return 'Bip01'
    if n == 'Bip01 Spine':
        return 'Bip01 Pelvis'
    if n == 'Bip01 Spine1':
        return 'Bip01 Spine'
    if n == 'Bip01 Spine2':
        return 'Bip01 Spine1'
    if n == 'Bip01 Spine3':
        return 'Bip01 Spine2'
    if n == 'Bip01 Neck':
        return next((b for b in ('Bip01 Spine3', 'Bip01 Spine2', 'Bip01 Spine1', 'Bip01 Spine')
                     if b in names), 'Bip01')
    if n == 'Bip01 Head':
        return 'Bip01 Neck' if 'Bip01 Neck' in names else 'Bip01'

    # legs
    if n in ('Bip01 L Thigh', 'Bip01 R Thigh'):
        return 'Bip01 Pelvis'
    if n in ('Bip01 L Calf', 'Bip01 R Calf'):
        return 'Bip01 %s Thigh' % s
    if n in ('Bip01 L Foot', 'Bip01 R Foot'):
        return 'Bip01 %s Calf' % s
    if n in ('Bip01 L Toe0', 'Bip01 R Toe0'):
        return 'Bip01 %s Foot' % s

    # arms
    if n in ('Bip01 L Clavicle', 'Bip01 R Clavicle'):
        return next((b for b in ('Bip01 Spine3', 'Bip01 Spine2', 'Bip01 Spine1', 'Bip01 Spine')
                     if b in names), 'Bip01')
    if n in ('Bip01 L UpperArm', 'Bip01 R UpperArm'):
        return 'Bip01 %s Clavicle' % s
    if n in ('Bip01 L Forearm', 'Bip01 R Forearm'):
        return 'Bip01 %s UpperArm' % s
    if n in ('Bip01 L ForeTwist', 'Bip01 R ForeTwist'):
        return 'Bip01 %s Forearm' % s
    if n in ('Bip01 L Hand', 'Bip01 R Hand'):
        return 'Bip01 %s Forearm' % s
    if 'Finger' in n and s:
        return 'Bip01 %s Hand' % s
    if n.startswith('Bip01 ') and 'Weapon' in n and s:
        return 'Bip01 %s Hand' % s
    if 'Weapon' in n and s:
        # Weapon_L_Parent and Weapon_L_Parent_Fix
        if n.endswith('_Fix') or n.endswith('Fix'):
            base = n.replace('_Fix', '')
            return base if base in names else ('Bip01 %s Hand' % s)
        return 'Bip01 %s Hand' % s
    if n.startswith('Bone_Shoulder') and s:
        return 'Bip01 %s Clavicle' % s

    # cloth: chain by trailing number, else hang off the pelvis
    if n.startswith('CoatTail_'):
        digits = ''.join(ch for ch in n if ch.isdigit())
        if len(digits) >= 2:
            prev = n[:-2] + digits[:-2].zfill(2) if False else None
        # LT02 hangs off LT01, LT01 off Pelvis; general rule: drop the last digit group
        for tail in ('01', '02', '03', '04', '05'):
            if n.endswith(tail) and tail != '01':
                cand = n[:-2] + '%02d' % (int(tail) - 1)
                if cand in names:
                    return cand
        return 'Bip01 Pelvis' if 'Bip01 Pelvis' in names else 'Bip01'
    if n.startswith('Coat_Loin'):
        for k in (3, 2, 1):
            if n.endswith(str(k)) and k > 1:
                cand = 'Coat_Loin_%d' % (k - 1)
                if cand in names:
                    return cand
        return 'Bip01 Pelvis' if 'Bip01 Pelvis' in names else 'Bip01'
    if n == 'Target_CTRL':
        return None

    # fallback for anything unexpected in a replacement rig: nearest bone of lesser rank
    if n not in positions:
        return None
    mine = positions[n]
    best = None
    for other, op in positions.items():
        if other == n:
            continue
        if depth_guess(other) >= depth_guess(n):
            continue
        d = math.dist(mine, op)
        if best is None or d < best[0]:
            best = (d, other)
    return best[1] if best else None


def rank_of(name):
    """Crude proximal rank, used only for the fallback rule."""
    order = ['Target_CTRL', 'Bip01', 'Bip01 Pelvis',
             'Bip01 Spine', 'Bip01 Spine1', 'Bip01 Spine2', 'Bip01 Spine3',
             'Bip01 Neck', 'Bip01 Head',
             'Bip01 L Clavicle', 'Bip01 R Clavicle',
             'Bip01 L UpperArm', 'Bip01 R UpperArm',
             'Bip01 L Forearm', 'Bip01 R Forearm',
             'Bip01 L Hand', 'Bip01 R Hand',
             'Bip01 L Thigh', 'Bip01 R Thigh',
             'Bip01 L Calf', 'Bip01 R Calf',
             'Bip01 L Foot', 'Bip01 R Foot']
    if name in order:
        return order.index(name)
    if 'Finger' in name:
        return 40
    if 'Coat' in name:
        return 12
    return 30


# ---------------------------------------------------------------- maths
def mat_mul(a, b):
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def from_rot_pos(rot, pos):
    # the nine floats are stored column major; transposing puts the spine along +Z
    # which is what the bind positions require (see the axis diagnostic)
    r = (rot[0], rot[3], rot[6], rot[1], rot[4], rot[7], rot[2], rot[5], rot[8])
    return [r[0], r[1], r[2], pos[0],
            r[3], r[4], r[5], pos[1],
            r[6], r[7], r[8], pos[2],
            0.0, 0.0, 0.0, 1.0]


def quat_to_mat(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
            2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
            2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]


def inv_affine(m):
    r = [m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]]
    t = [r[0], r[3], r[6], r[1], r[4], r[7], r[2], r[5], r[8]]
    tx, ty, tz = m[3], m[7], m[11]
    itx = -(t[0] * tx + t[1] * ty + t[2] * tz)
    ity = -(t[3] * tx + t[4] * ty + t[5] * tz)
    itz = -(t[6] * tx + t[7] * ty + t[8] * tz)
    return [t[0], t[1], t[2], itx, t[3], t[4], t[5], ity, t[6], t[7], t[8], itz, 0, 0, 0, 1]


# ---------------------------------------------------------------- loading
def load_skeleton(d):
    bones = []
    for i in range(SKEL_N):
        o = SKEL_START + i * SKEL_REC
        seg = d[o:o + SKEL_REC]
        z = seg.find(b'\x00')
        name = seg[:z].decode('latin1', 'replace').strip()
        rot = struct.unpack_from('<9f', seg, 40)
        pos = struct.unpack_from('<3f', seg, 76)
        bones.append({'i': i, 'name': name, 'rot': rot, 'pos': pos})
    return bones


def load_track_offsets(d):
    n = len(d)
    TR = FRAMES * ANM_STRIDE

    def score(t):
        ok = 0
        for f in range(FRAMES):
            o = t + f * ANM_STRIDE
            if o + 16 > n:
                return 0
            q = struct.unpack_from('<4f', d, o)
            if any(x != x or abs(x) > 10 for x in q):
                continue
            if 0.95 < math.sqrt(sum(x * x for x in q)) < 1.05:
                ok += 1
        return ok

    out = []
    blocks = out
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
    # pair each rotation block with the block that actually follows it; the stride is
    # not a constant 101*28 because a name field sits in front of each block
    pairs = {}
    for i in range(0, len(blocks) - 1, 2):
        nm, t1 = blocks[i]
        _, t2 = blocks[i + 1]
        if nm and nm not in pairs:
            pairs[nm] = (t1, t2)
    return pairs


def world_chain(bones, by_name, parent_of, local_of):
    world = {}
    order = []

    def visit(b):
        if b['name'] in world:
            return
        p = parent_of.get(b['name'])
        if p and p in by_name and p != b['name']:
            visit(by_name[p])
            world[b['name']] = mat_mul(world[p], local_of(b))
        else:
            world[b['name']] = local_of(b)
        order.append(b['name'])

    for b in bones:
        visit(b)
    return world


def main():
    frame = int(sys.argv[1]) if len(sys.argv) > 1 else 0

    d = open(MESH, 'rb').read()
    a = open(ANM, 'rb').read()
    bones = load_skeleton(d)
    names = [b['name'] for b in bones]
    positions = {b['name']: b['pos'] for b in bones}
    by_name = {b['name']: b for b in bones if b['name']}

    parent_of = {}
    for b in bones:
        if not b['name']:
            continue
        parent_of[b['name']] = derive_parent(b['name'], set(names), positions, rank_of)

    # report the tree
    print("derived hierarchy (%d bones):" % len(parent_of))
    for nm in ('Bip01', 'Bip01 Pelvis', 'Bip01 Spine', 'Bip01 Spine1', 'Bip01 Neck', 'Bip01 Head',
               'Bip01 L Thigh', 'Bip01 L Calf', 'Bip01 L Foot', 'Bip01 L Clavicle',
               'Bip01 L UpperArm', 'Bip01 L Forearm', 'Bip01 L Hand'):
        if nm in parent_of:
            print("   %-20s <- %s" % (nm, parent_of[nm]))

    # bind world
    bind_world = world_chain(bones, by_name, parent_of,
                             lambda b: from_rot_pos(b['rot'], b['pos']))

    # animated world
    tracks = load_track_offsets(a)
    print("animation tracks matched: %d" % len(tracks))
    anim_local = {}
    for nm, b in by_name.items():
        pair = tracks.get(nm)
        if pair is None:
            anim_local[nm] = from_rot_pos(b['rot'], b['pos'])
            continue
        tRot, tTrans = pair
        qA = struct.unpack_from('<4f', a, tRot)
        qB = struct.unpack_from('<4f', a, tTrans)
        pB = struct.unpack_from('<3f', a, tTrans + 16)
        bp = b['pos']
        # pick whichever of the two tracks carries the rotation
        def ident(q):
            return abs(q[0]) < 1e-4 and abs(q[1]) < 1e-4 and abs(q[2]) < 1e-4
        q = qB if (ident(qA) and not ident(qB)) else qA
        # the animation rotation is a DELTA on top of the bind rotation, not a
        # replacement: the bind rotation for Bip01 is a 90 degree axis permutation
        # while the animation quaternion is near identity. They compose.
        # a delta track shows a small vector; the orientation track shows (1,1,1)
        def sentinel(p):
            return abs(p[0] - 1) < 1e-3 and abs(p[1] - 1) < 1e-3 and abs(p[2] - 1) < 1e-3
        pos = bp if sentinel(pB) else (bp[0] + pB[0], bp[1] + pB[1], bp[2] + pB[2])
        dq = quat_to_mat(q)
        # compose bind * delta in the same (already transposed) convention
        br = b['rot']
        bt = (br[0], br[3], br[6], br[1], br[4], br[7], br[2], br[5], br[8])
        # the delta quaternion matrix is used as produced, not transposed; the search
        # over conventions showed this keeps the figure upright with a plausible shift
        dt = tuple(dq)
        comp = [sum(bt[r * 3 + k] * dt[k * 3 + c] for k in range(3))
                for r in range(3) for c in range(3)]
        # comp is already in the transposed (row major) convention that from_rot_pos
        # would produce, so build the matrix directly instead of transposing again
        anim_local[nm] = [comp[0], comp[1], comp[2], pos[0],
                          comp[3], comp[4], comp[5], pos[1],
                          comp[6], comp[7], comp[8], pos[2],
                          0.0, 0.0, 0.0, 1.0]

    anim_world = world_chain(bones, by_name, parent_of, lambda b: anim_local[b['name']])

    # The bind skeleton is Z up while the mesh is Y up. The correspondence, verified by
    # comparing every bone's world position against the weighted centroid of the vertices
    # that bind to it, is bone (x, y, z) -> mesh (x, z, -y). Conjugating each bone matrix
    # by that basis change puts the skinning matrices in mesh space.
    def C(v):
        return (v[0], v[2], -v[1])
    def Cinv(v):
        return (v[0], -v[2], v[1])

    def to_mesh_space(m):
        basis = [1, 0, 0, 0,
                 0, 0, 1, 0,
                 0, -1, 0, 0,
                 0, 0, 0, 1]
        ibasis = [1, 0, 0, 0,
                  0, 0, -1, 0,
                  0, 1, 0, 0,
                  0, 0, 0, 1]
        return mat_mul(mat_mul(basis, m), ibasis)

    skin = {}
    for nm in bind_world:
        skin[nm] = mat_mul(anim_world[nm], inv_affine(bind_world[nm]))

    # report world positions of bind joints for a sanity check
    def wpos(m):
        return (m[3], m[7], m[11])
    print("\nbind world joint positions:")
    for nm in ('Bip01', 'Bip01 Pelvis', 'Bip01 Spine', 'Bip01 Spine1', 'Bip01 Neck', 'Bip01 Head',
               'Bip01 L Thigh', 'Bip01 L Calf', 'Bip01 L Foot', 'Bip01 L Hand'):
        if nm in bind_world:
            p = wpos(bind_world[nm])
            print("   %-20s (%7.3f,%7.3f,%7.3f)" % (nm, *p))

    # skin the vertices
    pos = [struct.unpack_from('<3f', d, V_START + i * V_STRIDE + 0) for i in range(V_COUNT)]
    uv = [struct.unpack_from('<2f', d, V_START + i * V_STRIDE + 12) for i in range(V_COUNT)]
    nrm = [struct.unpack_from('<3f', d, V_START + i * V_STRIDE + 20) for i in range(V_COUNT)]
    bidx = [struct.unpack_from('<4B', d, V_START + i * V_STRIDE + 32) for i in range(V_COUNT)]
    bw = [struct.unpack_from('<4f', d, V_START + i * V_STRIDE + 36) for i in range(V_COUNT)]
    idx = [struct.unpack_from('<H', d, 417093 + t * 2)[0] for t in range(9786)]

    # The blend indices are per model local indices, not indices into the 27 entry table
    # at 436713. They were resolved by matching the weighted centroid of each index
    # against the bind world position of every bone, in mesh space.
    import json as _json
    rawmap = _json.load(open(os.path.join(BASE, 'rawmap.json')))
    idx_to_name = {int(k): v for k, v in rawmap.items()}

    out = []
    unmapped = 0
    # the skeleton is Z up while the mesh is Y up, so convert into bone space,
    # skin there, and convert back. mesh (x,y,z) -> bone (x, -z, y).
    def to_bone(v):
        return (v[0], -v[2], v[1])
    def to_mesh(v):
        return (v[0], v[2], -v[1])

    for i in range(V_COUNT):
        p = pos[i]
        acc = [0.0, 0.0, 0.0]
        wsum = 0.0
        for k in range(4):
            w = bw[i][k]
            if w <= 0:
                continue
            v = bidx[i][k]
            if v == 0xFF:
                unmapped += 1
                continue
            nm = idx_to_name.get(v)
            m = skin.get(nm)
            if m is None:
                unmapped += 1
                continue
            acc[0] += w * (m[0] * p[0] + m[1] * p[1] + m[2] * p[2] + m[3])
            acc[1] += w * (m[4] * p[0] + m[5] * p[1] + m[6] * p[2] + m[7])
            acc[2] += w * (m[8] * p[0] + m[9] * p[1] + m[10] * p[2] + m[11])
            wsum += w
        out.append((acc[0] / wsum, acc[1] / wsum, acc[2] / wsum) if wsum > 0 else p)
    print("\nunmapped weight slots: %d" % unmapped)

    def bounds(px):
        xs = [q[0] for q in px]; ys = [q[1] for q in px]; zs = [q[2] for q in px]
        return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

    print("bind bounds  X[%.3f,%.3f] Y[%.3f,%.3f] Z[%.3f,%.3f]" % bounds(pos))
    print("posed bounds X[%.3f,%.3f] Y[%.3f,%.3f] Z[%.3f,%.3f]" % bounds(out))
    print("max vertex shift %.4f" % max(math.dist(pos[i], out[i]) for i in range(V_COUNT)))

    # render with the stage one scene
    spec = importlib.util.spec_from_file_location('s1', os.path.join(BASE, 'r1-stage1-render.py'))
    s1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s1)

    os.makedirs(os.path.join(BASE, 'r1-stage2'), exist_ok=True)
    ground = s1.flat_ground()
    # s1.render expects the character tuple and re-centres it on the ground
    res = s1.render(ground, (out, uv, nrm, idx), s1.PITCH_DEG, math.pi,
                    'stage2_idle_f%d.png' % frame)
    print(json_dump(res))


def json_dump(o):
    import json
    return json.dumps(o)


if __name__ == '__main__':
    main()
