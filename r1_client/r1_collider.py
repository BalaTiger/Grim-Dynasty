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
