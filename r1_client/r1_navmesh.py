"""Navigation mesh built the way the game builds it.

The rules come from decompiled code, not from inference:

  NavMeshBuilder::Create(Level const*, NavMesh*&)  0x180106cc0
      writes a vertex as integer cell index plus a float sub cell offset:
        X = (float)(region+0x3c) + (region->f70 - region->f7c)
        Z = (float)(region+0x40) + (region->f74 - region->f80)
        Y = (float)(region+0x44) + (region->f78 - region->f84)

  NavMeshBuilder::AddQuadXZ(center, halfExtent)     0x180105b20
      emits four corners at centre plus/minus the parameter in X and Z while
      leaving Y untouched, then six index bytes all carrying the area value 1
      so a call with 1.0 yields a quad 2.0 across, in cell units

  the vertex append helper                          0x180044170
      appends twelve bytes per vertex but reuses an existing vertex when the
      incoming pointer lies inside the array, which is how adjacent quads share
      corners and produce one stitched mesh

So the navigation mesh lives in cell space with one unit per cell. Stage one
recovered the world side of that: GridSystem::defaultCellSpacing is 8.0 world
units per cell, and terrain blocks advance 9 cells while spanning 10, a
deliberate one cell overlap to hide seams. The navigation quads overlap by a
cell in exactly the same way, which is an independent cross check on this reading.

What is reconstructed here and what is not
------------------------------------------
Reconstructed: the cell space layout, the quad emission rule, the one cell
overlap, the four corner order, the per face area byte, and corner sharing.

Not reconstructed: the game's own Recast build. The game hands these quads to
NavManager::CreateNavigationData together with obstacle boxes, area types and
portals, and Detour builds the tiled structure internally. This module therefore
does not call into the game; it produces the same quads and then runs its own
A* over them, which is a reconstruction of the input to that pipeline rather
than a copy of the pipeline.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Cell space
# ---------------------------------------------------------------------------

# GridSystem::defaultCellSpacing 0x41d1f0 returns (8.0, 8.0, 8.0).
# Grid pitch, in world units. Taken from the collider module so there is one definition: three
# copies of this number drifted apart and produced paths that walked through obstacles.
try:
    from r1_collider import WORLD_UNITS_PER_CELL
except Exception:
    WORLD_UNITS_PER_CELL = 1.0

# The half extent passed by NavMeshBuilder::Create when it calls AddQuadXZ.
QUAD_HALF_EXTENT = 1.0


@dataclass(frozen=True)
class Cell:
    """One walkable cell, addressed exactly as the game addresses it."""

    x: int
    y: int
    z: int


@dataclass
class Quad:
    """One emitted quad, holding four corner indices into the shared vertex list."""

    corners: tuple[int, int, int, int]
    area: int = 1


@dataclass
class NavMeshData:
    """Vertices plus quads plus the per face area bytes, in cell space."""

    vertices: list[tuple[float, float, float]] = field(default_factory=list)
    quads: list[Quad] = field(default_factory=list)
    _lookup: dict[tuple[float, float, float], int] = field(default_factory=dict)

    def _vertex(self, p: tuple[float, float, float]) -> int:
        """Deduplicate, mirroring the pointer-inside-array reuse in 0x180044170."""
        key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        got = self._lookup.get(key)
        if got is not None:
            return got
        index = len(self.vertices)
        self.vertices.append(key)
        self._lookup[key] = index
        return index

    def add_quad_xz(self, centre: tuple[float, float, float], half: float = QUAD_HALF_EXTENT) -> None:
        """Emit one quad exactly as AddQuadXZ does.

        The decompiled corner order is (-x,-z), (+x,+z), (+x,-z), (-x,+z), with Y
        constant. The order matters only for winding, and the game reverses
        winding elsewhere, so it is preserved here for fidelity rather than for
        rendering.
        """
        cx, cy, cz = centre
        a = self._vertex((cx - half, cy, cz - half))
        b = self._vertex((cx + half, cy, cz + half))
        c = self._vertex((cx + half, cy, cz - half))
        d = self._vertex((cx - half, cy, cz + half))
        self.quads.append(Quad(corners=(a, b, c, d), area=1))

    def triangles(self) -> list[tuple[int, int, int]]:
        out = []
        for q in self.quads:
            a, b, c, d = q.corners
            # two triangles per quad: (a,b,c) and (a,c,d)
            out.append((a, b, c))
            out.append((a, c, d))
        return out

    def area_bytes(self) -> list[int]:
        """One byte per triangle, matching SetFaceData's stride."""
        return [q.area for q in self.quads for _ in (0, 1)]


# ---------------------------------------------------------------------------
# Build from a walkable grid
# ---------------------------------------------------------------------------


def build_from_grid(
    walkable: set[Cell],
    heights: dict[tuple[int, int], float] | None = None,
) -> NavMeshData:
    """Emit one quad per walkable cell, at the cell position plus its offset.

    heights maps (x, z) to the cell's Y, standing in for the two floats the game
    reads at region+0x78 and region+0x84. When a cell has no entry it sits at
    Y = 0, which is what a flat plane means.
    """
    mesh = NavMeshData()
    for cell in sorted(walkable, key=lambda c: (c.x, c.z)):
        y = 0.0 if heights is None else float(heights.get((cell.x, cell.z), 0.0))
        # exactly the game's composition: integer cell index plus float offset
        centre = (float(cell.x) + 0.0, y + float(cell.y), float(cell.z) + 0.0)
        mesh.add_quad_xz(centre)
    return mesh


# ---------------------------------------------------------------------------
# Obstacles: carve holes the way an oriented box does
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ObstacleBox:
    """An axis aligned stand in for OBBox, which NavManager::AddDynamicObstacle takes.

    A real OBBox carries a rotation; this keeps the axis aligned case, which is
    what a flat test scene needs. The name says so rather than pretending to be
    the general form.
    """

    cx: float
    cz: float
    half_x: float
    half_z: float

    def blocks(self, x: float, z: float) -> bool:
        return abs(x - self.cx) <= self.half_x and abs(z - self.cz) <= self.half_z


def carve(walkable: set[Cell], boxes: list[ObstacleBox]) -> set[Cell]:
    """Remove cells whose centre falls inside any obstacle box."""
    out = set()
    for cell in walkable:
        blocked = False
        for b in boxes:
            if b.blocks(float(cell.x), float(cell.z)):
                blocked = True
                break
        if not blocked:
            out.add(cell)
    return out


# ---------------------------------------------------------------------------
# Pathfinding over the quads, in cell space
# ---------------------------------------------------------------------------

NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def closest_cell(walkable: set[Cell], x: float, z: float) -> Cell | None:
    """Stand in for FindClosestPointOnPathMesh 0x150a40.

    The game snaps a clicked point onto the path mesh within a radius. This
    snaps to the nearest walkable cell centre, which is the same operation on a
    cell grid.
    """
    best = None
    best_d = None
    for cell in walkable:
        d = (cell.x - x) ** 2 + (cell.z - z) ** 2
        if best_d is None or d < best_d:
            best_d = d
            best = cell
    return best


def find_path(walkable: set[Cell], start: Cell, goal: Cell) -> list[Cell] | None:
    """A* with an octile admissible heuristic, standing in for FindPath 0x150590."""
    if start not in walkable or goal not in walkable:
        return None

    def h(a: Cell, b: Cell) -> float:
        dx = abs(a.x - b.x)
        dz = abs(a.z - b.z)
        return (dx + dz) + (math.sqrt(2) - 2.0) * min(dx, dz)

    open_heap: list[tuple[float, int, Cell]] = [(h(start, goal), 0, start)]
    came: dict[Cell, Cell] = {}
    cost: dict[Cell, float] = {start: 0.0}
    counter = 1
    while open_heap:
        _, _, cur = heapq.heappop(open_heap)
        if cur == goal:
            path = [cur]
            while cur in came:
                cur = came[cur]
                path.append(cur)
            path.reverse()
            return path
        for dx, dz in NEIGHBOURS + ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            nxt = Cell(cur.x + dx, cur.y, cur.z + dz)
            if nxt not in walkable:
                continue
            # no corner cutting: a diagonal needs both orthogonal neighbours
            if dx and dz:
                if Cell(cur.x + dx, cur.y, cur.z) not in walkable:
                    continue
                if Cell(cur.x, cur.y, cur.z + dz) not in walkable:
                    continue
            step = math.sqrt(2.0) if (dx and dz) else 1.0
            new_cost = cost[cur] + step
            if nxt not in cost or new_cost < cost[nxt]:
                cost[nxt] = new_cost
                came[nxt] = cur
                heapq.heappush(open_heap, (new_cost + h(nxt, goal), counter, nxt))
                counter += 1
    return None


def segment_walkable(walkable: set[Cell], a: tuple[float, float], b: tuple[float, float],
                     width_cells: float = 0.35) -> bool:
    """Is the straight segment from a to b walkable, in cell units?

    This stands in for dtNavMeshQuery::raycast, which the game reaches through
    findStraightPath. Detour casts a ray through the polygon corridor; on a cell
    grid the equivalent is to sample along the segment and require every sample to
    land on a walkable cell.

    width_cells samples two points either side of the centre line so a route cannot
    squeeze through a one cell gap that the character would not fit through. That is
    a coarse stand in for the agent radius Detour bakes into the walkable area; the
    number is a choice, not a recovered value, and is labelled as such.
    """
    dx = b[0] - a[0]
    dz = b[1] - a[1]
    dist = math.hypot(dx, dz)
    if dist <= 1e-9:
        return True
    # perpendicular offset for the width samples
    px = -dz / dist * width_cells
    pz = dx / dist * width_cells
    steps = max(2, int(math.ceil(dist / 0.25)))
    for k in range(steps + 1):
        t = k / steps
        cx = a[0] + dx * t
        cz = a[1] + dz * t
        for ox, oz in ((0.0, 0.0), (px, pz), (-px, -pz)):
            cell = Cell(int(round(cx + ox)), 0, int(round(cz + oz)))
            if cell not in walkable:
                return False
    return True


def string_pull(walkable: set[Cell], path: list[Cell]) -> list[Cell]:
    """Pull a cell path taut, the way findStraightPath pulls a polygon corridor.

    The game runs dtNavMeshQuery::findStraightPath after findPath, so its routes are
    straight wherever the corridor allows and only bend at real obstacles. A raw A*
    returns one cell centre per step, which looks like a staircase. This greedy pass
    keeps the furthest point that is still reachable in a straight walkable line.

    It is not Detour's algorithm: Detour works over convex polygons and carries a
    portal chain. This works over cells, so the resulting route is a straight line
    approximation with the same visible property, which is that it cuts corners.
    """
    if not path or len(path) < 3:
        return list(path)
    pts = [(float(c.x), float(c.z)) for c in path]
    out_idx = [0]
    i = 0
    n = len(pts)
    while i < n - 1:
        best = i + 1
        j = n - 1
        while j > i + 1:
            if segment_walkable(walkable, pts[i], pts[j]):
                best = j
                break
            j -= 1
        out_idx.append(best)
        i = best
    return [path[k] for k in out_idx]


def path_to_world(path: list[Cell], cell_height=0.0) -> list[tuple[float, float, float]]:
    """Convert a cell path to world coordinates using the recovered spacing."""
    return [(c.x * WORLD_UNITS_PER_CELL,
             cell_height + c.y * WORLD_UNITS_PER_CELL,
             c.z * WORLD_UNITS_PER_CELL) for c in path]


def path_length_cells(path: list[Cell]) -> float:
    total = 0.0
    for a, b in zip(path, path[1:]):
        dx = abs(a.x - b.x)
        dz = abs(a.z - b.z)
        total += math.sqrt(2.0) if (dx and dz) else 1.0
    return total


if __name__ == '__main__':
    # a small self check: a 9 by 9 plate with a wall in the middle
    walkable = {Cell(x, 0, z) for x in range(-4, 5) for z in range(-4, 5)}
    wall = {Cell(0, 0, z) for z in range(-4, 2)}   # leave one gap at z = 3, 4
    walkable -= wall

    mesh = build_from_grid(walkable)
    print('cells      =', len(walkable))
    print('vertices   =', len(mesh.vertices), '(deduplicated corners)')
    print('quads      =', len(mesh.quads))
    print('triangles  =', len(mesh.triangles()))
    print('face bytes =', len(mesh.area_bytes()))
    print('vertices per quad if not shared would be', len(mesh.quads) * 4)

    start = closest_cell(walkable, -3.0, -3.0)
    goal = closest_cell(walkable, 3.0, 3.0)
    path = find_path(walkable, start, goal)
    print()
    print('start', start, 'goal', goal)
    print('path cells =', len(path) if path else None)
    print('length in cells =', round(path_length_cells(path), 2) if path else None)
    if path:
        print('route:', [(c.x, c.z) for c in path])
