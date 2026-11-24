"""Query real Detour for a path, through recast_cli.exe.

The pipeline behind this is the one the game runs: Recast builds the tile from the
walkable quads, Detour answers findNearestPoly, findPath and findStraightPath. See
.tooling/recast_cli.cpp for the ten step recipe and the two bugs that took it from
intermittent to deterministic.

Why a process and not a DLL: the DLL route was abandoned after a string of faults
that turned out to be my own mistakes (a zeroed dtQueryFilter vtable, dtAllocSetCustom
breaking Detour's allocator, uninitialised triangle area flags, reversed winding).
A process boundary sidesteps all of that, and for click driven pathing the launch
cost is invisible: clicks are human paced, and this is never called per frame.

Coordinates: the CLI works in cell units; the caller works in world units. CELL is the
recovered 8.0 world units per cell, so the conversion is exact and applied in one
place only, here.
"""
from __future__ import annotations

import math
import os
import subprocess

# Grid pitch used by query(), which converts world coordinates to cell coordinates before
# calling the CLI. It must equal the pitch the walkable cells were built at, or every query is
# rescaled and the path cuts straight through obstacles: with cells at 1 unit and this still at
# 8, requests landed 8 times further out than they should.
try:
    from r1_collider import WORLD_UNITS_PER_CELL as CELL
except Exception:
    CELL = 1.0


class DetourPaths:
    """Keeps one recast_cli process alive and asks it for paths.

    Rebuilding the navigation mesh per query cost 10.08 seconds on the 410857 cell collision
    grid, which made click to move unusable no matter how cheap the path itself was. The CLI
    therefore has a --serve mode: it builds once, prints "ready", then reads "sx sz gx gz" per
    line and answers with "ok <n>" and n coordinate lines followed by a blank line. Measured in
    that mode, queries take 0.16 to 2.2 ms.
    """

    def __init__(self, walkable_cells=None, exe_path=None, work_dir=None, triangles=None):
        """triangles, when given, is (verts, tris) as flat lists and is used instead of cells.

        A cell list can only describe one flat surface at a time, which cannot express the
        layered level this client now builds. Passing the level's triangles lets Recast see the
        real geometry. walkable_cells remains supported for the flat test grid, and is still
        what the collision machinery works on: carve_cells and validate_path are cell based and
        do not change.
        """
        self.exe = exe_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), 'recast_cli.exe')
        work_dir = work_dir or os.environ.get('TEMP', '.')
        self.cell_file = os.path.join(work_dir, 'r1_detour_cells.txt')
        if triangles is not None:
            verts, tris = triangles
            with open(self.cell_file, 'w') as f:
                f.write('TRIS\n')
                f.write('%d %d\n' % (len(verts) // 3, len(tris) // 3))
                for i in range(0, len(verts), 3):
                    f.write('%.4f %.4f %.4f\n' % (verts[i], verts[i + 1], verts[i + 2]))
                for i in range(0, len(tris), 3):
                    f.write('%d %d %d\n' % (tris[i], tris[i + 1], tris[i + 2]))
            self.cells = []
        else:
            self.cells = sorted((c.x, c.z) for c in (walkable_cells or []))
            with open(self.cell_file, 'w') as f:
                f.write("\n".join("%d %d" % c for c in self.cells) + "\n")
        self.available = os.path.exists(self.exe)
        self.last_error = ''
        self.calls = 0
        self.failures = 0
        self._proc = None
        self._build_seconds = 0.0
        if self.available:
            self._start()

    def _start(self):
        """Spawn the CLI and wait for it to finish building."""
        import subprocess, time
        t0 = time.perf_counter()
        try:
            self._proc = subprocess.Popen(
                [self.exe, '--serve', self.cell_file, '0'],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, bufsize=1)
        except OSError as exc:
            self.available = False
            self.last_error = 'spawn failed: %s' % exc
            return
        while True:
            line = self._proc.stdout.readline()
            if not line:
                self.available = False
                self.last_error = 'cli closed during build'
                return
            if 'ready' in line:
                self._build_seconds = time.perf_counter() - t0
                return
            if 'fail' in line:
                self.available = False
                self.last_error = 'build failed: %s' % line.strip()
                return

    @property
    def build_seconds(self):
        return self._build_seconds

    def query(self, start_world, goal_world, radius=0.0):
        """Return world-space waypoints, or None.

        start_world and goal_world are (x, y, z). The result is in Detour's straight-path form,
        with the clicked point as the final waypoint rather than a snapped cell centre.
        """
        if not self.available or self._proc is None:
            self.last_error = 'recast_cli.exe missing or not running'
            return None
        # Six values, in world units, no scaling. The CLI builds its mesh from the level's
        # triangles now, so its coordinates are world coordinates; the old form divided by CELL
        # and sent four numbers, which put every request at the wrong place and dropped the
        # start and goal heights, so a query from the ground could resolve onto the deck.
        sx = start_world[0]
        sy = start_world[1] if len(start_world) > 1 else 0.5
        sz = start_world[2]
        gx = goal_world[0]
        gy = goal_world[1] if len(goal_world) > 1 else 0.5
        gz = goal_world[2]
        self.calls += 1
        try:
            self._proc.stdin.write('%.6f %.6f %.6f %.6f %.6f %.6f\n'
                                   % (sx, sy, sz, gx, gy, gz))
            self._proc.stdin.flush()
            head = self._proc.stdout.readline()
            if not head:
                self.available = False
                self.last_error = 'cli exited'
                self.failures += 1
                return None
            head = head.strip()
            if not head.startswith('ok'):
                self.last_error = head or 'no status'
                self.failures += 1
                return None
            count = int(head.split()[1])
            pts = []
            for _ in range(count):
                line = self._proc.stdout.readline().strip()
                if not line:
                    break
                x, z = line.split()
                # Height comes from the surface lookup in the caller, not from here: the CLI
                # reports x and z only, and inventing y = 0 put the figure under the deck.
                pts.append((float(x), None, float(z)))
            self._proc.stdout.readline()   # trailing blank line
            return pts or None
        except (OSError, ValueError) as exc:
            self.available = False
            self.last_error = 'io failed: %s' % exc
            self.failures += 1
            return None

    def close(self):
        if self._proc is not None:
            try:
                self._proc.stdin.write('0 0 0 0\n')
                self._proc.stdin.flush()
                self._proc.wait(timeout=3)
            except Exception:
                pass
            self._proc = None
