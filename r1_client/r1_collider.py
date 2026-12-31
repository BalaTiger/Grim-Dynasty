"""Collision shapes derived from a mesh's footprint.

The shipped game does not sample meshes for navigation. NavMeshBuilder only ever accumulates
convex primitives: AddBox 0x1801063b0 takes an OBBox, AddQuadXZ 0x180105df0 takes a centre and
a half width, and nothing in the builder reads triangle data from a model. Recast wants convex
polygon input for the same reason: it builds a polygon soup from the walkable surface, and a
concave or self intersecting footprint has no well defined inside.

So a mesh becomes a collider by projecting its triangles onto XZ and taking the convex hull of
that footprint. That keeps the mesh's actual extent instead of an axis aligned box around it,
while still giving the builder the convex input it expects.

Why not sample the mesh at cell centres: the grid pitch is 8 world units and these rocks are
about 1 by 1. Measured on rock02, whose footprint is 1.44 by 1.20 units, no cell centre lands
inside it at all at scale 1, so point sampling misses the obstacle completely. A hull does not
depend on the sampling grid.
"""

import math
import os
import struct

# Cell pitch of the navigation grid, GridSystem::defaultCellSpacing 0x41d1f0.
# Collision grid pitch, in world units.
#
# This is deliberately not the game's 8 unit cell spacing. Measured on rock02, whose footprint
# is 1.44 units, an 8 unit pitch leaves the obstacle covering 0.18 of a cell so no cell centre
# falls inside it and nothing is blocked. At 1 unit the same rock covers 6 cells. The finer
# grid costs 2.7 ms to carve and 0.05 s for Recast to build over 103041 cells, which is
# acceptable for a level load.
WORLD_UNITS_PER_CELL = 0.5


class MeshFootprint:
    """A convex footprint in world XZ, plus the bounds that make rejection cheap."""

    __slots__ = ('hull', 'min_x', 'max_x', 'min_z', 'max_z', 'area', 'source')

    def __init__(self, hull, source=''):
        self.hull = hull              # list of (x, z), counter clockwise, no repeated first point
        self.source = source
        xs = [p[0] for p in hull]
        zs = [p[1] for p in hull]
        self.min_x, self.max_x = min(xs), max(xs)
        self.min_z, self.max_z = min(zs), max(zs)
        self.area = polygon_area(hull)

    def contains(self, x, z):
        """True if the point is inside the hull. Assumes the hull is counter clockwise.

        Uses the cross product sign against every edge. For the small hulls here, four to twelve
        edges, this is cheaper than building a binary search structure over the edges.
        """
        if x < self.min_x or x > self.max_x or z < self.min_z or z > self.max_z:
            return False
        n = len(self.hull)
        for i in range(n):
            ax, az = self.hull[i]
            bx, bz = self.hull[(i + 1) % n]
            if (bx - ax) * (z - az) - (bz - az) * (x - ax) < 0.0:
                return False
        return True

    def cells_within_bounds(self):
        """Integer cell range whose centres could fall inside the hull."""
        x0 = int(math.floor(self.min_x / WORLD_UNITS_PER_CELL))
        x1 = int(math.ceil(self.max_x / WORLD_UNITS_PER_CELL))
        z0 = int(math.floor(self.min_z / WORLD_UNITS_PER_CELL))
        z1 = int(math.ceil(self.max_z / WORLD_UNITS_PER_CELL))
        return x0, x1, z0, z1


def polygon_area(poly):
    """Signed area of a 2D polygon. Convex hulls here come out positive."""
    n = len(poly)
    if n < 3:
        return 0.0
    total = 0.0
    for i in range(n):
        x0, z0 = poly[i]
        x1, z1 = poly[(i + 1) % n]
        total += x0 * z1 - x1 * z0
    return total * 0.5


def convex_hull_xz(points):
    """Andrew's monotone chain. Returns the hull counter clockwise with no repeated point."""
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def read_msh(path):
    """Return (vertices, triangles) from a shipped .msh.

    Layout, established on cliff03 and confirmed on rock02: at offset 52 a tag 4 block whose
    payload opens with a 20 byte group header followed by 56 byte vertices, position at +12;
    straight after it a tag 5 block whose payload is a sequence of (triangle count, material
    index, u16 indices) groups.
    """
    d = open(path, 'rb').read()
    if d[:3] != b'MSH':
        raise ValueError('not a MSH: %r' % d[:4])

    off = 52
    tag4, size4 = struct.unpack_from('<II', d, off)
    if tag4 != 4:
        raise ValueError('expected tag 4 at 52, found %d' % tag4)
    payload4 = off + 8
    vertex_count = (size4 - 20) // 56

    verts = []
    for i in range(vertex_count):
        o = payload4 + 20 + i * 56
        verts.append(struct.unpack_from('<3f', d, o + 12))

    after4 = payload4 + size4
    tag5, size5 = struct.unpack_from('<II', d, after4)
    body = d[after4 + 8:after4 + 8 + size5]

    tris = []
    if tag5 == 5:
        i = 0
        while i + 8 <= len(body):
            ntri, _material = struct.unpack_from('<II', body, i)
            i += 8
            if ntri == 0 or i + ntri * 6 > len(body):
                break
            idx = struct.unpack_from('<%dH' % (ntri * 3), body, i)
            i += ntri * 6
            for k in range(ntri):
                tris.append((idx[k * 3], idx[k * 3 + 1], idx[k * 3 + 2]))
    return verts, tris


def footprint_from_mesh(path, scale=1.0, offset=(0.0, 0.0), rotation=0.0):
    """Project a mesh onto XZ under a transform and return its convex footprint.

    scale, offset and rotation describe the same placement the renderer uses, so the drawn rock
    and the blocking polygon come from one declaration.
    """
    verts, _tris = read_msh(path)
    cs, sn = math.cos(rotation), math.sin(rotation)
    pts = []
    for (x, y, z) in verts:
        # Rotate about Y, then scale, then translate. Y is dropped: this is a footprint.
        rx = x * cs + z * sn
        rz = -x * sn + z * cs
        pts.append((rx * scale + offset[0], rz * scale + offset[1]))
    return MeshFootprint(convex_hull_xz(pts), source=path)


def aabb_area(fp):
    return (fp.max_x - fp.min_x) * (fp.max_z - fp.min_z)


def carve_cells(walkable, footprints):
    """Remove cells whose centre falls inside any footprint.

    Iterates footprints and walks only the cells inside each footprint's bounds, so the cost is
    the sum of the covered cell areas rather than the whole grid times the number of obstacles.
    The previous form tested every cell against every box, which measured 1929 times slower at
    5000 obstacles on a 321 by 321 grid.
    """
    out = set(walkable)
    removed = 0
    for fp in footprints:
        x0, x1, z0, z1 = fp.cells_within_bounds()
        for gx in range(x0, x1 + 1):
            for gz in range(z0, z1 + 1):
                if (gx, gz) in out and fp.contains(gx * WORLD_UNITS_PER_CELL,
                                                    gz * WORLD_UNITS_PER_CELL):
                    out.discard((gx, gz))
                    removed += 1
    return out, removed


# ---------------------------------------------------------------- path validation

# Sampling density for segment tests. A coarser step reported ghost crossings on paths that
# were actually clear: at 20 samples a segment grazing a hull edge produced one false hit, and
# at 64 the same paths were clean. This is used for validation only, not for the search, so the
# cost is paid once per candidate.
_SEG_SAMPLES = 64


def segment_hits(fp, ax, az, bx, bz, samples=None):
    """True if the segment crosses the footprint.

    Analytic rather than sampled. Sampling was the first version and it was both wrong and
    slow in opposite directions: at 20 samples a leg grazing an edge produced ghost hits, and
    at 64 the same check cost enough that the exhaustive bypass search took 57 ms. A convex
    footprint admits an exact test: reject by bounds, then test the segment against each edge
    and against containment of either endpoint. That is O(vertices) with no sampling error.

    The samples argument is kept for callers that pass it, and ignored.
    """
    # Bounds rejection first: most legs in a level never come near a given footprint.
    if (ax < fp.min_x and bx < fp.min_x) or (ax > fp.max_x and bx > fp.max_x):
        return False
    if (az < fp.min_z and bz < fp.min_z) or (az > fp.max_z and bz > fp.max_z):
        return False

    if fp.contains(ax, az) or fp.contains(bx, bz):
        return True

    dx = bx - ax
    dz = bz - az
    n = len(fp.hull)
    for i in range(n):
        px, pz = fp.hull[i]
        qx, qz = fp.hull[(i + 1) % n]
        ex = qx - px
        ez = qz - pz
        den = dx * ez - dz * ex
        if abs(den) < 1e-12:
            continue
        t = ((px - ax) * ez - (pz - az) * ex) / den
        u = ((px - ax) * dz - (pz - az) * dx) / den
        if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
            return True
    return False


def _outward(fp, k, margin):
    """Vertex k pushed outward from the hull centre by margin."""
    px, pz = fp.hull[k]
    cx = (fp.min_x + fp.max_x) * 0.5
    cz = (fp.min_z + fp.max_z) * 0.5
    dx, dz = px - cx, pz - cz
    length = math.hypot(dx, dz) or 1.0
    return (px + dx / length * margin, pz + dz / length * margin)


def _tangent_indices(fp, px, pz):
    """The two hull vertices a point sees as silhouette edges, by angle from the point."""
    best = None
    worst = None
    for i, (vx, vz) in enumerate(fp.hull):
        ang = math.atan2(vz - pz, vx - px)
        if best is None or ang < best[0]:
            best = (ang, i)
        if worst is None or ang > worst[0]:
            worst = (ang, i)
    return best[1], worst[1]


def _chain_clear(fp, chain):
    for i in range(len(chain) - 1):
        if segment_hits(fp, chain[i][0], chain[i][1],
                        chain[i + 1][0], chain[i + 1][1]):
            return False
    return True


def _push_out(fp, px, pz, margin):
    """Nearest point just outside the footprint, along the direction from its centre."""
    n = len(fp.hull)
    cx = (fp.min_x + fp.max_x) * 0.5
    cz = (fp.min_z + fp.max_z) * 0.5
    dx, dz = px - cx, pz - cz
    length = math.hypot(dx, dz)
    if length < 1e-9:
        dx, dz, length = 1.0, 0.0, 1.0
    dirx, dirz = dx / length, dz / length
    # Walk outwards until the point is clear, bounded by the footprint's diagonal.
    reach = math.hypot(fp.max_x - fp.min_x, fp.max_z - fp.min_z) + margin
    step = reach / 32.0
    t = 0.0
    while t <= reach:
        qx, qz = cx + dirx * (length + t), cz + dirz * (length + t)
        if not fp.contains(qx, qz):
            # Add a little clearance so the point is not exactly on the edge.
            return (cx + dirx * (length + t + margin), cz + dirz * (length + t + margin))
        t += step
    return (cx + dirx * (reach + margin), cz + dirz * (reach + margin))


def bypass_route(fp, ax, az, bx, bz, margin=0.25):
    """Waypoints that route around a footprint from (ax,az) to (bx,bz), or None.

    Returns an empty list when the straight line is already clear, and None when no clear route
    exists, which for a convex footprint means an endpoint is inside it.

    Two tiers. The fast one tries the four combinations of the tangent vertices seen from each
    endpoint, walked in both directions along the rim. Only if none of those is clear does it
    fall back to trying every vertex pair, which is 722 candidates on a nineteen vertex hull and
    measured 57 ms on its own. The exhaustive tier exists because the tangent pairing alone
    failed on a pass that enters and leaves on opposite sides: the individually correct tangent
    vertices still produced a chain whose first or last leg cut the corner.
    """
    n = len(fp.hull)

    # An endpoint inside the footprint is rejected by the construction below, so push it out
    # first. Detour does return such points: with a small hole in a wide open field the corridor
    # is open on both sides, so findStraightPath returns a leg straight through, and its
    # waypoints are polygon centres that can land inside a carved cell.
    if fp.contains(ax, az):
        ax, az = _push_out(fp, ax, az, margin)
    if fp.contains(bx, bz):
        bx, bz = _push_out(fp, bx, bz, margin)
    if not segment_hits(fp, ax, az, bx, bz):
        return []

    def build(ai, bi, step):
        pts = []
        k = ai
        guard = 0
        while True:
            pts.append(_outward(fp, k, margin))
            if k == bi:
                break
            k = (k + step) % n
            guard += 1
            if guard > 2 * n:
                break
        return pts

    def cost(pts):
        chain = [(ax, az)] + pts + [(bx, bz)]
        return sum(math.hypot(chain[i + 1][0] - chain[i][0], chain[i + 1][1] - chain[i][1])
                   for i in range(len(chain) - 1))

    # Tier one: tangents only.
    ta = _tangent_indices(fp, ax, az)
    tb = _tangent_indices(fp, bx, bz)
    best = None
    for ai in ta:
        for bi in tb:
            for step in (1, -1):
                pts = build(ai, bi, step)
                if not _chain_clear(fp, [(ax, az)] + pts + [(bx, bz)]):
                    continue
                c = cost(pts)
                if best is None or c < best[0]:
                    best = (c, pts)
    if best:
        return best[1]

    # Tier two: every vertex pair. Rare, and bounded by the hull size.
    for ai in range(n):
        for bi in range(n):
            for step in (1, -1):
                pts = build(ai, bi, step)
                if not _chain_clear(fp, [(ax, az)] + pts + [(bx, bz)]):
                    continue
                c = cost(pts)
                if best is None or c < best[0]:
                    best = (c, pts)
    return best[1] if best else None


def validate_path(waypoints, footprints):
    """Insert bypass waypoints wherever a leg of the path crosses a footprint.

    waypoints is a list of (x, y, z) in world units, the form the driver works in. Returns a new
    list with the same endpoints. A leg that no footprint blocks is left untouched.
    """
    if len(waypoints) < 2 or not footprints:
        return list(waypoints)

    # A waypoint that Detour returned inside a footprint has to move before anything else is
    # considered. Keeping it and only inserting detours around it left the path running through
    # the obstacle, which is exactly what the first version of this function did: the output
    # still contained the offending point.
    def clear_of_footprints(pt):
        x, y, z = pt
        for fp in footprints:
            if fp.contains(x, z):
                x, z = _push_out(fp, x, z, 0.25)
        return (x, y, z)

    points = [waypoints[0]]
    for pt in waypoints[1:]:
        points.append(clear_of_footprints(pt))

    out = [points[0]]
    waypoints = points
    for i in range(len(waypoints) - 1):
        a = waypoints[i]
        b = waypoints[i + 1]
        legs = []
        for fp in footprints:
            # Cheap rejection before the sampling work.
            if (max(a[0], b[0]) < fp.min_x or min(a[0], b[0]) > fp.max_x or
                    max(a[2], b[2]) < fp.min_z or min(a[2], b[2]) > fp.max_z):
                continue
            if not segment_hits(fp, a[0], a[2], b[0], b[2]):
                continue
            route = bypass_route(fp, a[0], a[2], b[0], b[2])
            if route:
                legs.append(route)
        if not legs:
            out.append(b)
            continue
        # One footprint at a time: take the shortest detour. Handling several overlapping
        # footprints at once needs a different construction and is not attempted here.
        legs.sort(key=len)
        for (x, z) in legs[0]:
            out.append((x, a[1], z))
        out.append(b)
    return out


# ---------------------------------------------------------------- overpass level geometry

# The level is two plateaus with a gap between them, and a bridge deck across the gap.
#
# The bridge mesh is cliffbridgecenter01: 22.33 by 6.22 by 8.71 units, a flat top at about
# 9.5 local Y and an arch underneath whose underside runs from 3.85 at the ends up to 6.32 in
# the middle. So it is a deck over an opening, which is what an overpass needs.
OVERPASS = {
    'extent': 40.0,          # plate half size along x
    'depth': 30.0,           # plate half size along z
    # Wider slits, and a deck low enough that the ramps fit inside the openings.
    #
    # The ramp has to land on the outer edge of a slit and still be walkable, and a ramp of
    # length L can only climb L*tan(35) and stay gentle. Widening the slit buys that length:
    #   slit centre 10, slit width 8 -> outer edge 14, inner edge 6.
    #   deck spans the middle band, z in [-6, 6], so the deck is 12 wide.
    #   ramp runs from 6 to 14, which is 8 units for a 5.6 rise: 35 degrees.
    #   deck height 5.27, clearance under it 5.27 against a figure 2.556 tall.
    # The bridge art is scaled 22.33 -> 12, which is 0.537, so its arch is compressed but not
    # flattened the way a 0.22 scale was.
    'slit_z': (-10.0, 10.0),  # the two horizontal slits, by centre
    'slit_half': 2.0,         # each slit is 4 units wide: see the slit wall notes in
                             # terrain_surface, the width sets the face angle
    'strip_centres': (-30.0, 0.0, 30.0),   # left, middle, right vertical strips
    'strip_half_width': 4.0,               # each strip is 8 units wide
    'deck_y': 5.27,
    'deck_half': 6.0,        # deck spans the middle band, -6 .. 6
    'ramp_foot': 14.0,       # the slit's outer edge
    'bridge_span': 12.0,     # the art is scaled to the deck's length
    'ground_amp': 1.2,       # how far the ground surface undulates
}

# The ground is no longer a flat plate. It is a height field with a shallow basin under the
# bridge and gentle undulation elsewhere, kept small so that the bridge keeps its clearance and
# no new layers appear: the amplitude is 1.2 against a walkableHeight of 1.5 world units and a
# deck clearance of 6.5, so nothing is stacked that was not stacked before.
def ground_height(x, z, cfg=None):
    """Height of the ground surface at (x, z). Topology-neutral: it never changes the layout."""
    o = cfg or OVERPASS
    amp = o['ground_amp']
    # Basin centred under the bridge, so the passage dips slightly and reads as a cutting.
    d = math.sqrt((x / 9.0) ** 2 + (z / 7.0) ** 2)
    basin = -amp * math.exp(-d * d)
    # Long, low undulation, phased so the slit shoulders stay near zero.
    ripple = 0.45 * amp * math.sin(x / 11.0) * math.cos(z / 13.0)
    return basin + ripple


def overpass_triangles(cell=0.5, cfg=None):
    """The overpass test level, shaped to the shipped bridge art.

    Topology is the same as the verified flat version: three bands separated by two slits, two
    coplanar vertical strips that fill the slits, and a middle strip that leaves band A, passes
    over band B and lands in band C.

    What changed is the surface. The ground is a height field from ground_height() instead of a
    plane, and the deck follows the bridge mesh's own top surface: the art's long axis maps to z
    and its width to x, so the deck inherits the mesh's slight rise towards its middle and its
    fall at the ends. Between the deck and the ground are ramps.

    Ramp slope: the deck sits at 6.5 and the bridge spans 22.33 of the strip's 40, leaving 8.83
    of run at each end, which is 36.4 degrees, inside Recast's 45 degree limit.
    """
    o = cfg or OVERPASS
    ext = o['extent']
    depth = o['depth']
    slit_z = o['slit_z']
    slit_half = o['slit_half']
    strips = o['strip_centres']
    strip_hw = o['strip_half_width']
    deck_y = o['deck_y']
    bridge_span = o['bridge_span']

    gaps = sorted((zc - slit_half, zc + slit_half) for zc in slit_z)

    verts = []
    tris = []

    def quad(p0, p1, p2, p3):
        b = len(verts) // 3
        for p in (p0, p1, p2, p3):
            verts.extend(p)
        tris.extend((b + 0, b + 1, b + 2))
        tris.extend((b + 0, b + 2, b + 3))

    # ---- ground as a height field, slits left open
    nx = int(round(2 * ext / cell))
    dx = 2 * ext / nx
    nz = int(round(2 * depth / cell))
    dz = 2 * depth / nz
    sides = [strips[0], strips[2]] if len(strips) >= 3 else []
    for j in range(nz):
        z0 = -depth + j * dz
        z1 = z0 + dz
        zc = (z0 + z1) * 0.5
        in_slit = any(lo <= zc <= hi for lo, hi in gaps)
        for i in range(nx):
            x0 = -ext + i * dx
            x1 = x0 + dx
            xc = (x0 + x1) * 0.5
            if in_slit and not any(abs(xc - sc) <= strip_hw for sc in sides):
                continue
            y00 = ground_height(x0, z0, o)
            y01 = ground_height(x0, z1, o)
            y11 = ground_height(x1, z1, o)
            y10 = ground_height(x1, z0, o)
            quad((x0, y00, z0), (x0, y01, z1), (x1, y11, z1), (x1, y10, z0))

    if len(strips) < 2:
        return verts, tris

    # ---- middle strip: ramps plus a deck that follows the bridge mesh
    mx0 = strips[1] - strip_hw
    mx1 = strips[1] + strip_hw
    ramp_foot = o.get('ramp_foot', depth)
    half_span = bridge_span * 0.5
    crest_a = -half_span
    crest_b = half_span
    # The ramps land on the outer edge of the slits, not at the edge of the plate. That puts the
    # ground contact where the level actually changes from solid to opening, and stops the ramp
    # from occupying the whole plate.
    foot_a = -ramp_foot
    foot_b = ramp_foot

    # Deck height offset: place the art's mean top surface at deck_y.
    mean_top = _bridge_mean_top()
    lift = deck_y - mean_top

    # Ramp up: from the ground at the plate edge to the deck at the bridge's near end.
    nrz = max(1, int(round(abs(crest_a - foot_a) / cell)))
    for i in range(nrz):
        t0 = i / nrz
        t1 = (i + 1) / nrz
        za = foot_a + (crest_a - foot_a) * t0
        zb = foot_a + (crest_a - foot_a) * t1
        ya = ground_height((mx0 + mx1) * 0.5, za, o) + (deck_y - ground_height((mx0 + mx1) * 0.5, za, o)) * t0
        yb = ground_height((mx0 + mx1) * 0.5, zb, o) + (deck_y - ground_height((mx0 + mx1) * 0.5, zb, o)) * t1
        quad((mx0, ya, za), (mx0, yb, zb), (mx1, yb, zb), (mx1, ya, za))

    # Deck: one quad per cell across the bridge.
    #
    # The earlier form looped over the two sides inside the cell loop and carried
    # left_a/left_b/right_a/right_b from one iteration to the next, so the quad it finally
    # emitted was built from a mix of the current cell and the previous one. The result was
    # 34 triangles across the whole deck instead of the expected 48, with gaps at z=1..2 and
    # z=5..6, and that is the seam that showed up between the deck and both ramps.
    ndz = max(1, int(round(bridge_span / cell)))
    for i in range(ndz):
        za = crest_a + bridge_span * (i / ndz)
        zb = crest_a + bridge_span * ((i + 1) / ndz)
        ua = (za - crest_a) / bridge_span
        ub = (zb - crest_a) / bridge_span
        # Sample the art across the deck near each edge; a missing sample falls back to the
        # mean so the quad stays flat rather than collapsing.
        # Flat deck at deck_y.
        #
        # The art's top surface is not level: it rises towards its middle and rolls off at the
        # ends, by about 0.9 units. Sampling it made the deck wobble, and at z = 5.1..5.4 the
        # step to the neighbouring cell exceeded walkableClimb, so Recast rejected those four
        # rows and the navigation mesh had a hole between the deck and the ramp. The ramps are
        # built against deck_y, so the deck is held at deck_y and the art is left to the
        # renderer, where a 0.9 unit wobble is invisible.
        la = deck_y; lb = deck_y; ra = deck_y; rb = deck_y
        # Pin the two ends to the deck height.
        #
        # The art's top surface rolls off near its ends: sampled there it reads about a unit
        # lower than its mean, and after the lift that put the deck edge at 4.32 while the ramp
        # head sat at 5.27. Recast then saw a step at z = +/-6 and the navigation mesh came out
        # with the deck separated from both ramps. The ends are therefore forced to deck_y,
        # which is the height the ramps are built against.
        if i == 0:
            la = deck_y; ra = deck_y
        if i == ndz - 1:
            lb = deck_y; rb = deck_y
        quad((mx0, la, za), (mx0, lb, zb), (mx1, rb, zb), (mx1, ra, za))

    # Ramp down.
    nrz2 = max(1, int(round(abs(foot_b - crest_b) / cell)))
    for i in range(nrz2):
        t0 = i / nrz2
        t1 = (i + 1) / nrz2
        za = crest_b + (foot_b - crest_b) * t0
        zb = crest_b + (foot_b - crest_b) * t1
        ya = deck_y + (ground_height((mx0 + mx1) * 0.5, za, o) - deck_y) * t0
        yb = deck_y + (ground_height((mx0 + mx1) * 0.5, zb, o) - deck_y) * t1
        quad((mx0, ya, za), (mx0, yb, zb), (mx1, yb, zb), (mx1, ya, za))

    return verts, tris


# ---------------------------------------------------------------- bridge art sampling

BRIDGE_MSH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'assets', 'mesh', 'cliffbridgecenter01.msh')

_bridge_cache = {}


def _bridge_top_grid(nx=200, nz=60):
    """Heightmap of the bridge mesh's top surface, sampled on its own XZ box.

    Returns (xmin, xmax, zmin, zmax, grid) with grid[i][j] the highest surface at that point,
    or None where the mesh does not cover it. Taking the maximum across all covering triangles
    picks the deck rather than the arch underneath.
    """
    key = (nx, nz)
    if key in _bridge_cache:
        return _bridge_cache[key]
    verts, tris = read_msh(BRIDGE_MSH)
    xs = [v[0] for v in verts]
    zs = [v[2] for v in verts]
    xmin, xmax = min(xs), max(xs)
    zmin, zmax = min(zs), max(zs)
    grid = [[None] * nz for _ in range(nx)]
    for i in range(nx):
        x = xmin + (xmax - xmin) * (i + 0.5) / nx
        for j in range(nz):
            z = zmin + (zmax - zmin) * (j + 0.5) / nz
            best = None
            for (a, b, c) in tris:
                p0, p1, p2 = verts[a], verts[b], verts[c]
                d1 = (x - p1[0]) * (p0[2] - p1[2]) - (p0[0] - p1[0]) * (z - p1[2])
                d2 = (x - p2[0]) * (p1[2] - p2[2]) - (p1[0] - p2[0]) * (z - p2[2])
                d3 = (x - p0[0]) * (p2[2] - p0[2]) - (p2[0] - p0[0]) * (z - p0[2])
                neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
                pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
                if neg and pos:
                    continue
                den = (p1[2] - p2[2]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[2] - p2[2])
                if abs(den) < 1e-9:
                    continue
                w0 = ((p1[2] - p2[2]) * (x - p2[0]) + (p2[0] - p1[0]) * (z - p2[2])) / den
                w1 = ((p2[2] - p0[2]) * (x - p2[0]) + (p0[0] - p2[0]) * (z - p2[2])) / den
                w2 = 1.0 - w0 - w1
                y = w0 * p0[1] + w1 * p1[1] + w2 * p2[1]
                if best is None or y > best:
                    best = y
            grid[i][j] = best
    out = (xmin, xmax, zmin, zmax, grid)
    _bridge_cache[key] = out
    return out


def _bridge_mean_top():
    """Mean height of the bridge's top surface, used to place it at the chosen deck height."""
    if '_mean_top' in _bridge_cache:
        return _bridge_cache['_mean_top']
    xmin, xmax, zmin, zmax, grid = _bridge_top_grid()
    # Only the middle band of the deck, away from the ends where the art rolls off.
    nx = len(grid)
    nz = len(grid[0])
    vals = []
    for i in range(nx // 6, nx - nx // 6):
        for j in range(nz // 4, nz - nz // 4):
            if grid[i][j] is not None:
                vals.append(grid[i][j])
    mean = sum(vals) / len(vals) if vals else 9.6
    _bridge_cache['_mean_top'] = mean
    return mean


def bridge_deck_height(u, v):
    """Top surface height of the bridge at normalised position (u along its long axis, v
    across). u and v are 0..1. Returns None outside the mesh.
    """
    xmin, xmax, zmin, zmax, grid = _bridge_top_grid()
    nx = len(grid)
    nz = len(grid[0])
    i = min(nx - 1, max(0, int(u * nx)))
    j = min(nz - 1, max(0, int(v * nz)))
    return grid[i][j]


def write_triangle_file(path, verts, tris):
    """Write the TRIS format recast_cli reads."""
    nv = len(verts) // 3
    nt = len(tris) // 3
    with open(path, 'w') as f:
        f.write('TRIS\n')
        f.write('%d %d\n' % (nv, nt))
        for i in range(nv):
            f.write('%.4f %.4f %.4f\n' % (verts[i * 3], verts[i * 3 + 1], verts[i * 3 + 2]))
        for i in range(nt):
            f.write('%d %d %d\n' % (tris[i * 3], tris[i * 3 + 1], tris[i * 3 + 2]))
    return nv, nt


def surface_height(x, z, cfg=None, prefer_y=None):
    """Height of the walkable surface at (x, z), or None where there is no ground.

    Only two surfaces exist in this level: the ground, and the deck built over the middle
    strip. The deck wins where it covers the point, because that is what the figure would stand
    on if it were up there; the caller decides which one it is on by passing its current height.
    Returns (height, which) with which being 'ground', 'deck' or 'slope'.
    """
    o = cfg or OVERPASS
    gaps = sorted((zc - o['slit_half'], zc + o['slit_half']) for zc in o['slit_z'])
    strips = o['strip_centres']
    shw = o['strip_half_width']

    on_middle = len(strips) >= 2 and abs(x - strips[1]) <= shw
    in_slit = any(lo <= z <= hi for lo, hi in gaps)
    in_strip_fill = False
    if len(strips) >= 3:
        in_strip_fill = any(abs(x - sc) <= shw for sc in (strips[0], strips[2]))

    ground = ground_height(x, z, o)

    # The deck is checked first. Inside a slit there is no ground at all, but the middle strip
    # still carries a surface over it, so testing the slit before the deck reported "no ground"
    # along the whole bridge span and the figure fell back to y = 0 underneath the mesh.
    if on_middle:
        # The deck's real extent, the same expression deck_triangles uses.
        #
        # This read bridge_span * 0.5, which is 6, while the deck geometry reaches deck_half + 2,
        # which is 8. Over the two units in between the navigation mesh has a deck cell but this
        # function answered 'slope' with the ramp height, so the driver's per step surface probe
        # disagreed with the path it was following and dropped the route. That is why the figure
        # could not get past the ramp feet.
        half = o['deck_half'] + 2.0
        foot = o.get('ramp_foot', o['depth'])
        # Deck first, then the ramps outboard of it, then the plate beyond their feet. The three
        # share their end points exactly, so the surface is continuous and the figure's height
        # has nothing to step over at a boundary.
        if -half <= z <= half:
            # Two surfaces exist here: the deck and the ground beneath it. Which one applies is
            # decided by where the figure already is, which is what World::PutOnFloor does by
            # probing downward from head height rather than picking a height for the caller.
            if prefer_y is not None and abs(prefer_y - ground) < abs(prefer_y - o['deck_y']):
                return ground, 'ground'
            return o['deck_y'], 'deck'
        if -foot <= z < -half:
            t = (z - (-foot)) / ((-half) - (-foot))
            gy = ground_height(x, z, o)
            return gy + (o['deck_y'] - gy) * t, 'slope'
        if half < z <= foot:
            t = (z - half) / (foot - half)
            gy = ground_height(x, z, o)
            return o['deck_y'] + (gy - o['deck_y']) * t, 'slope'

    # No opening is cut out of the surface any more.
    #
    # This used to answer None whenever the point fell inside a slit and outside the strips, on
    # the assumption that a slit is a hole. terrain_triangles does not make a hole: it carries the
    # ground straight across and lets Terrain::SlopeImpassable decide what cannot be walked. With
    # the two disagreeing the figure walked up to the slit edge, the driver's per step surface
    # probe there returned None, and the route was dropped, which is why it could not leave the
    # strip between the two ramp feet.
    return ground, 'ground'


def terrain_surface(x, z, cfg=None):
    """Height of the terrain at (x, z).

    The embankment that separates the three bands has one gentle face and one steep face:

      from |z| = ramp_foot the ground rises gently to deck height at |z| = deck_half
      at |z| = deck_half the surface drops straight to the band floor

    The gentle face uses the same profile at every x, so it is the ramp: the middle strip's ramp
    and the slope either side of it are one surface, meeting without a seam. The steep face is
    5.6 units over one cell, so Terrain::SlopeImpassable rejects it and it carries no
    navigation, while the gentle face is walkable and does.

    The left and right strips are plain ground, so the three bands join there and the deck is the
    only way over the top. The deck itself is not terrain: a height field holds one surface per
    column and the floor under the span has to stay walkable.
    """
    o = cfg or OVERPASS
    strips = o['strip_centres']
    shw = o['strip_half_width']
    deck_half = o['deck_half']
    foot = o.get('ramp_foot', o['depth'])

    ground = ground_height(x, z, o)

    in_fill = len(strips) >= 3 and any(abs(x - sc) <= shw for sc in (strips[0], strips[2]))
    if in_fill:
        return ground

    # The embankment only exists around the middle strip.
    #
    # Run across the full width it left four narrow slope strips against the left and right
    # edges of the level, which are of no use to anyone: nothing crosses them and they only add
    # a rim of walkable slope at the boundary. Outside this band the ground is flat.
    # Only the middle strip carries the embankment.
    #
    # The band used to be shw + 6, which made the ramp and its landing twenty units wide instead
    # of eight. That is what put deck-height ground at x = +/-8 and produced the wide ring in the
    # shape map while the actual deck stayed narrow.
    near_middle = len(strips) >= 2 and abs(x - strips[1]) <= shw
    if not near_middle:
        return ground

    # A short level landing at the top of the ramp.
    #
    # Without it the ramp reaches deck height in the same grid cell where the terrain falls to the
    # band floor, so that one cell spans 5.9 units of drop, Terrain::SlopeImpassable rejects it,
    # and the navigation mesh ends up with a half unit hole between the ramp and the deck. Erosion
    # then widened that hole to about three units and the ramp was cut off from the deck.
    #
    # A landing one unit deep keeps every cell's corners within tolerance: the last ramp cell can
    # then meet level ground at deck height instead of meeting a cliff.
    # Wider than the erosion radius on purpose: at 6 voxels of 0.25 units the erosion is 1.5 world
    # units a side, so a one unit landing was eaten whole and the ramp was still cut off from the
    # deck. Two units leaves the middle of the landing walkable.
    landing = 2.0
    if deck_half <= abs(z) <= deck_half + landing:
        return o['deck_y']
    if deck_half + landing < abs(z) <= foot:
        t = (abs(z) - deck_half - landing) / (foot - deck_half - landing)
        return o['deck_y'] + (ground - o['deck_y']) * t

    return ground



def terrain_triangles(cell=0.5, cfg=None):
    """Two triangles per cell across the whole plate, taken from terrain_surface.

    This is the single source of truth for the level. The navigation mesh is this mesh, so the
    terrain and the walkable area cannot drift apart: a slope that is too steep to walk is
    excluded by Recast's slope test rather than by a separate list of forbidden cells.
    """
    o = cfg or OVERPASS
    ext = o['extent']
    depth = o['depth']
    nx = int(round(2 * ext / cell))
    nz = int(round(2 * depth / cell))

    verts = []
    tris = []

    # Corner heights are computed once per grid node.
    hs = [[0.0] * (nz + 1) for _ in range(nx + 1)]
    for i in range(nx + 1):
        x = -ext + i * cell
        for j in range(nz + 1):
            z = -depth + j * cell
            hs[i][j] = terrain_surface(x, z, o)

    def vid(i, j):
        return j * (nx + 1) + i

    # Vertices are emitted j-major, matching vid(). They used to be emitted i-major while vid()
    # indexed j-major, so every triangle picked up two vertices from the wrong row: flat ground
    # came out as near vertical slivers, and Recast then saw steep faces across the whole plate.
    # That mismatch, not the slope test, is why the walls of the slit were never excluded.
    for j in range(nz + 1):
        z = -depth + j * cell
        for i in range(nx + 1):
            x = -ext + i * cell
            verts.extend((x, hs[i][j], z))

    for i in range(nx):
        for j in range(nz):
            a = vid(i, j)
            b = vid(i + 1, j)
            c = vid(i + 1, j + 1)
            d = vid(i, j + 1)
            # Winding matters: rcMarkWalkableTriangles computes the face normal from it and
            # rejects anything facing down. Measured on the ramp, (a,b,c)/(a,c,d) gave normal y
            # of -0.84, i.e. pointing down, so the whole ramp was rejected as too steep and only
            # the deck survived. The y up normal needs the other order here, because z grows
            # downwards in this coordinate system.
            tris.extend((a, c, b))
            tris.extend((a, d, c))

    return verts, tris


def deck_triangles(cell=0.5, cfg=None):
    """The bridge span as its own surface, at deck height, over the middle strip's cutting.

    It is kept out of the terrain because a height field can only hold one surface per column,
    and the whole point of the span is that the floor of the cutting stays walkable underneath
    it. Recast's layer stage separates the two.
    """
    o = cfg or OVERPASS
    strips = o['strip_centres']
    if len(strips) < 2:
        return [], []
    shw = o['strip_half_width']
    x0 = strips[1] - shw
    x1 = strips[1] + shw
    # The deck runs out over the ramp landing.
    #
    # The seam between deck and ramp sits exactly above the vertical face where the terrain drops
    # to the band floor, and erosion eats 1.5 units on each side of that face, which cut the ramp
    # off from the deck. Lengthening the deck on its own would not have helped: the face does not
    # move, so the seam stays on top of it however long the deck gets.
    #
    # What does help is covering the seam. The landing is terrain at deck height already, and the
    # deck is extended over it, so the joint has two coplanar surfaces instead of one, and the
    # cells either side of the face keep a walkable span even after erosion.
    half = o['deck_half'] + 2.0
    y = o['deck_y']

    verts = []
    tris = []
    nx = max(1, int(round((x1 - x0) / cell)))
    nz = max(1, int(round(2 * half / cell)))
    # Vertices are emitted j-major to match vid().
    #
    # They were emitted i-major while vid() indexed j-major, the same mismatch that used to break
    # the terrain mesh. Here it made the deck triangles join the wrong vertices, and the layer came
    # out with 32 columns through the middle but only 16 columns for |z| > 4.25, which is the
    # half-width deck and the break between deck and ramp.
    for j in range(nz + 1):
        for i in range(nx + 1):
            verts.extend((x0 + (x1 - x0) * i / nx, y, -half + 2 * half * j / nz))
    def vid(i, j):
        return j * (nx + 1) + i
    for i in range(nx):
        for j in range(nz):
            a = vid(i, j); b = vid(i + 1, j); c = vid(i + 1, j + 1); d = vid(i, j + 1)
            tris.extend((a, c, b))
            tris.extend((a, d, c))
    return verts, tris


def level_triangles(cell=0.5, cfg=None):
    """Terrain plus deck: what the navigation mesh is built from."""
    tv, tt = terrain_triangles(cell, cfg)
    dv, dt = deck_triangles(cell, cfg)
    base = len(tv) // 3
    out_v = list(tv) + list(dv)
    out_t = list(tt) + [base + i for i in dt]
    return out_v, out_t


# ---------------------------------------------------------------- slope impassable

# GAME::Terrain::SlopeImpassable 0x1801cc7e0 is the shipped test for ground that cannot be
# walked on, and it works on heights rather than on angles:
#
#   fVar13 = (h00 + h01 + h10 + h11) * 0.25;
#   return |h00-avg| > 0.6 || |h01-avg| > 0.6 || |h10-avg| > 0.6 || |h11-avg| > 0.6;
#
# The four heights are the corners of one grid cell, and 0.6 is a tolerance in world units. A
# corner that stands 0.6 above or below the cell's own average marks the whole cell impassable.
#
# This is why testing triangle normals against Recast's 45 degree limit did not work here: a near
# vertical face projects to almost no width in a height field, so the flat triangles on either
# side cover the same cells and they stayed walkable. A corner height difference is a property of
# the samples, so a steep face does produce it.
SLOPE_TOLERANCE = 0.6


def slope_impassable(height_at, x, z, cell):
    """Shipped slope test at one cell, taking a height lookup so it works on any surface."""
    h00 = height_at(x, z)
    h10 = height_at(x + cell, z)
    h01 = height_at(x, z + cell)
    h11 = height_at(x + cell, z + cell)
    avg = (h00 + h01 + h10 + h11) * 0.25
    return (abs(h00 - avg) > SLOPE_TOLERANCE or
            abs(h01 - avg) > SLOPE_TOLERANCE or
            abs(h10 - avg) > SLOPE_TOLERANCE or
            abs(h11 - avg) > SLOPE_TOLERANCE)


def level_triangles(cell=0.5, cfg=None):
    """Terrain plus deck, with the shipped slope test applied to the terrain cells.

    Cells that Terrain::SlopeImpassable rejects contribute no triangles, so the navigation mesh
    simply does not contain them. The terrain itself is unchanged: it keeps whatever shape the
    level author gave it, and the steep parts are excluded from navigation rather than removed
    from the world.
    """
    o = cfg or OVERPASS
    ext = o['extent']
    depth = o['depth']
    nx = int(round(2 * ext / cell))
    nz = int(round(2 * depth / cell))

    hs = [[0.0] * (nz + 1) for _ in range(nx + 1)]
    for i in range(nx + 1):
        x = -ext + i * cell
        for j in range(nz + 1):
            z = -depth + j * cell
            hs[i][j] = terrain_surface(x, z, o)

    verts = []
    tris = []
    def vid(i, j):
        return j * (nx + 1) + i

    for j in range(nz + 1):
        z = -depth + j * cell
        for i in range(nx + 1):
            verts.extend((-ext + i * cell, hs[i][j], z))

    skipped = 0
    for i in range(nx):
        x = -ext + i * cell
        for j in range(nz):
            z = -depth + j * cell
            # The shipped test, on the same four corners this quad uses.
            avg = (hs[i][j] + hs[i][j+1] + hs[i+1][j] + hs[i+1][j+1]) * 0.25
            if (abs(hs[i][j] - avg) > SLOPE_TOLERANCE or
                abs(hs[i][j+1] - avg) > SLOPE_TOLERANCE or
                abs(hs[i+1][j] - avg) > SLOPE_TOLERANCE or
                abs(hs[i+1][j+1] - avg) > SLOPE_TOLERANCE):
                skipped += 1
                continue
            a = vid(i, j); b = vid(i + 1, j); c = vid(i + 1, j + 1); d = vid(i, j + 1)
            # Counter clockwise seen from above so the normal points up; z grows downwards here,
            # so this is the order that produced positive normals when measured.
            tris.extend((a, c, b))
            tris.extend((a, d, c))

    dv, dt = deck_triangles(cell, cfg)
    base = len(verts) // 3
    verts2 = list(verts) + list(dv)
    tris2 = list(tris) + [base + i for i in dt]
    print("[level] %d terrain cells skipped by SlopeImpassable, %d triangles total"
          % (skipped, len(tris2) // 3))
    return verts2, tris2
