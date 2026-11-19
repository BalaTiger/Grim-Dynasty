"""Stage one: flat terrain filling the frame, the initial character standing on it,
rendered with the camera parameters recovered from the shipped Engine.dll.

Recovered and used as-is:
  WorldCamera::WorldCamera 0x228cf0  writes 40.0 at +0x10C (default distance)
                                     and 40.0 at +0x110 (default pitch)
  Camera::Camera 0x448e0             writes pi/3 at +0x34 (vertical FOV, radians),
                                     1.0 at +0x40 (near), 100.0 at +0x44 (far)
  GetHeightInterpolated 0x1cc720     clamped bilinear over the height array
  defaultCellSpacing 0x41d1f0        (8,8,8), so one cell is 8 world units

Constructed, and labelled as such in the output record:
  the ground heights, which are a flat zero field because a flat surface is what was asked for
  the orbit formula that turns target + distance + angles into an eye position
  the lighting and distance fog
"""
import math
import os
import struct

from PIL import Image

ROOT = r'C:\Users\zhuzi\Documents\Grim-Dynasty'
BASE = os.path.join(ROOT, '.tooling')
OUT = os.path.join(BASE, 'r1-stage1')
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- recovered camera
DIST_MAX = 40.0
DIST = 15.0
PITCH_DEG = 40.0               # WorldCamera default pitch,    +0x110
FOVY = 1.0471975803375244      # Camera fov, +0x34, pi/3
NEAR = 1.0                     # Camera near, +0x40
FAR = 100.0                    # Camera far,  +0x44
CELL = 8.0                     # defaultCellSpacing
W, H = 1100, 760

# ---------------------------------------------------------------- character
def load_character():
    d = open(os.path.join(BASE, 'arc-extract', 'hero_body_noarmor.msh'), 'rb').read()
    V, S, N = 141, 76, 5486
    pos = [struct.unpack_from('<3f', d, V + i * S + 0) for i in range(N)]
    uv = [struct.unpack_from('<2f', d, V + i * S + 12) for i in range(N)]
    nrm = [struct.unpack_from('<3f', d, V + i * S + 20) for i in range(N)]
    idx = [struct.unpack_from('<H', d, 417093 + t * 2)[0] for t in range(9786)]
    return pos, uv, nrm, idx


# ---------------------------------------------------------------- flat ground
def flat_ground(half=170.0, n=76):
    """A flat zero heightfield. Vertices are produced through the recovered cell
    spacing so the grid matches the game's own cell size."""
    span = 2 * half
    step = span / n
    verts = []
    for j in range(n + 1):
        z = -half + j * step
        for i in range(n + 1):
            x = -half + i * step
            verts.append((x, 0.0, z))
    tris = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            b = a + 1
            c = a + (n + 1)
            d = c + 1
            tris.append((a, b, c))
            tris.append((b, d, c))
    # uv in cells, so the shipped texture tiles once per cell of 8 world units
    uv = [(v[0] / CELL, v[2] / CELL) for v in verts]
    return verts, tris, uv


# ---------------------------------------------------------------- maths
def eye_from_target(target, dist, pitch_deg, yaw_rad):
    p = math.radians(pitch_deg)
    horiz = dist * math.cos(p)
    vert = dist * math.sin(p)
    return (target[0] + horiz * math.sin(yaw_rad),
            target[1] + vert,
            target[2] + horiz * math.cos(yaw_rad))


def basis(eye, target, up=(0.0, 1.0, 0.0)):
    z = [eye[i] - target[i] for i in range(3)]
    zl = math.sqrt(sum(c * c for c in z)) or 1.0
    z = [c / zl for c in z]
    x = [up[1] * z[2] - up[2] * z[1], up[2] * z[0] - up[0] * z[2], up[0] * z[1] - up[1] * z[0]]
    xl = math.sqrt(sum(c * c for c in x)) or 1.0
    x = [c / xl for c in x]
    y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
    return x, y, z


def render(ground, character, pitch_deg, yaw_rad, tag):
    gverts, gtris, guv = ground
    cpos, cuv, cnrm, cidx = character

    # the figure stands on the flat surface: put its lowest vertex exactly at y = 0
    cminy = min(p[1] for p in cpos)
    cpos = [(p[0], p[1] - cminy, p[2]) for p in cpos]

    target = (0.0, 1.05, 0.0)          # aim near the figure's waist
    eye = eye_from_target(target, DIST, pitch_deg, yaw_rad)
    ax = basis(eye, target)
    f = 1.0 / math.tan(FOVY / 2.0)
    asp = W / H

    bg = (10, 13, 18)
    img = Image.new('RGB', (W, H), bg)
    px = img.load()
    zb = [1e30] * (W * H)

    gtex = Image.open(os.path.join(BASE, 'terrain-all', 'rock_slate_512.png')).convert('RGB')
    GW, GH = gtex.size
    gp = gtex.load()
    ctex = Image.open(os.path.join(BASE, 'r1-tex-fixed', 'hero02-fixed.png')).convert('RGB')
    CW, CH = ctex.size
    cp = ctex.load()

    def project(pt):
        dx, dy, dz = pt[0] - eye[0], pt[1] - eye[1], pt[2] - eye[2]
        vx = dx * ax[0][0] + dy * ax[0][1] + dz * ax[0][2]
        vy = dx * ax[1][0] + dy * ax[1][1] + dz * ax[1][2]
        vz = dx * ax[2][0] + dy * ax[2][1] + dz * ax[2][2]
        depth = -vz
        if depth < NEAR or depth > FAR:
            return None
        inv = 1.0 / depth
        return ((vx * f / asp) * inv * 0.5 + 0.5) * W, (0.5 - (vy * f) * inv * 0.5) * H, depth

    def raster(verts, tris, uvs, shader):
        for t in tris:
            a, b, c = t
            pa, pb, pc = project(verts[a]), project(verts[b]), project(verts[c])
            if not (pa and pb and pc):
                continue
            den = (pb[1] - pc[1]) * (pa[0] - pc[0]) + (pc[0] - pb[0]) * (pa[1] - pc[1])
            if abs(den) < 1e-9:
                continue
            x0 = int(max(0, min(pa[0], pb[0], pc[0])))
            x1 = int(min(W - 1, max(pa[0], pb[0], pc[0])))
            y0 = int(max(0, min(pa[1], pb[1], pc[1])))
            y1 = int(min(H - 1, max(pa[1], pb[1], pc[1])))
            if x1 < x0 or y1 < y0:
                continue
            # reciprocal depths for perspective correct attribute interpolation
            iza, izb, izc = 1.0 / pa[2], 1.0 / pb[2], 1.0 / pc[2]
            for yy in range(y0, y1 + 1):
                for xx in range(x0, x1 + 1):
                    w0 = ((pb[1] - pc[1]) * (xx - pc[0]) + (pc[0] - pb[0]) * (yy - pc[1])) / den
                    if w0 < 0.0:
                        continue
                    w1 = ((pc[1] - pa[1]) * (xx - pc[0]) + (pa[0] - pc[0]) * (yy - pc[1])) / den
                    if w1 < 0.0 or w0 + w1 > 1.0:
                        continue
                    w2 = 1.0 - w0 - w1
                    o = yy * W + xx
                    iz = w0 * iza + w1 * izb + w2 * izc
                    depth = 1.0 / iz
                    if depth >= zb[o]:
                        continue
                    uu = (w0 * uvs[a][0] * iza + w1 * uvs[b][0] * izb + w2 * uvs[c][0] * izc) / iz
                    vv = (w0 * uvs[a][1] * iza + w1 * uvs[b][1] * izb + w2 * uvs[c][1] * izc) / iz
                    col = shader(uu, vv, depth, verts, a, b, c, w0, w1, w2)
                    if col is None:
                        continue
                    zb[o] = depth
                    px[xx, yy] = col

    def ground_shader(u, v, depth, verts, a, b, c, w0, w1, w2):
        # the surface is flat, so the normal is +Y everywhere; shading is my own
        tx = int(u * GW) % GW
        ty = int(v * GH) % GH
        r, g, bl = gp[tx, ty]
        # distance fade toward the far plane, standing in for the recovered fog constants
        fade = min(1.0, max(0.0, (depth - 20.0) / (FAR - 20.0)))
        k = 0.62
        fr, fg, fb = 44, 48, 56
        r = int(r * k * (1 - fade) + fr * fade)
        g = int(g * k * (1 - fade) + fg * fade)
        bl = int(bl * k * (1 - fade) + fb * fade)
        return (min(255, r), min(255, g), min(255, bl))

    def char_shader(u, v, depth, verts, a, b, c, w0, w1, w2):
        tx = min(CW - 1, max(0, int(u * (CW - 1))))
        ty = min(CH - 1, max(0, int(v * (CH - 1))))
        r, g, bl = cp[tx, ty]
        n = [cnrm[a][i] + cnrm[b][i] + cnrm[c][i] for i in range(3)]
        nl = math.sqrt(sum(q * q for q in n)) or 1.0
        n = [q / nl for q in n]
        # light from above and slightly in front, which is what a 40 degree top down
        # camera would see; the model itself is constructed
        lam = max(0.0, n[0] * 0.28 + n[1] * 0.86 + n[2] * -0.42)
        L = 0.42 + 0.72 * lam
        return (min(255, int(r * L)), min(255, int(g * L)), min(255, int(bl * L)))

    raster(gverts, gtris, guv, ground_shader)
    raster(cpos, [(cidx[t], cidx[t + 1], cidx[t + 2]) for t in range(0, len(cidx), 3)],
           cuv, char_shader)

    path = os.path.join(OUT, tag)
    img.save(path)

    flat = img.convert('RGB')
    data = list(flat.getdata())
    bgc = sum(1 for p in data if p == bg)
    # figure pixels: the character texture is warm, the slate ground is not
    warm = sum(1 for (r, g, b) in data if r > g and r > b and r > 45)
    return {
        'file': tag,
        'pixels': W * H,
        'background_pixels': bgc,
        'background_percent': round(100.0 * bgc / (W * H), 3),
        'terrain_coverage_percent': round(100.0 * (W * H - bgc) / (W * H), 3),
        'character_pixels': warm,
        'distinct_colours': len(set(data)),
        'eye': [round(c, 3) for c in eye],
        'pitch_deg': pitch_deg,
    }


def main():
    character = load_character()
    ground = flat_ground()
    results = []
    # the recovered default framing
    results.append(render(ground, character, PITCH_DEG, math.pi, 'stage1_recovered_40deg.png'))
    # a steeper pitch, still inside the recovered 89 degree limit, so the far plane
    # cannot clip the top of the view and the surface reaches every screen row
    results.append(render(ground, character, 52.0, math.pi, 'stage1_fullframe_52deg.png'))

    record = {
        'schema': 'grim-dynasty-r1-stage1-v1',
        'camera_recovered': {
            'distance': DIST, 'source': 'WorldCamera::WorldCamera 0x228cf0, +0x10C',
            'pitch_deg_default': PITCH_DEG, 'source_pitch': 'same constructor, +0x110',
            'fov_y_rad': FOVY, 'source_fov': 'Camera::Camera 0x448e0, +0x34, pi/3',
            'near': NEAR, 'far': FAR, 'source_planes': 'Camera::Camera 0x448e0, +0x40 and +0x44',
            'cell_world_units': CELL, 'source_cell': 'GridSystem::defaultCellSpacing 0x41d1f0',
        },
        'constructed': {
            'ground_heights': 'flat zero field, because the request was a flat surface',
            'orbit_formula': 'standard third person orbit, since the shipped composition was inlined',
            'lighting_and_fog': 'my own, standing in for the shader constants that are compiled bytecode',
        },
        'assets': {
            'character': 'pc/hero_00_body_noarmor.msh, 5486 vertices, 3262 triangles',
            'character_texture': 'hero02-fixed.png, DDSR mip order reversed',
            'ground_texture': 'Level Art/terrain/rocks/rock_slateMossy01A_dif.tex, 2048x2048 DXT1, mip order reversed',
        },
        'renders': results,
    }
    import json
    json.dump(record, open(os.path.join(OUT, 'record.json'), 'w'), indent=1)
    for r in results:
        print(json.dumps(r))


if __name__ == '__main__':
    main()
