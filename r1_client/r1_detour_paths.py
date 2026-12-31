"""Query the R1 Recast-based navigation helper in world coordinates.

The helper checks straight travel across connected walkable cells and searches
for a route around blocked segments. Returned heights identify the walkable layer.
"""
from __future__ import annotations

import math
import os
import subprocess
import time

def write_triangles(path, triangles):
    """Stage Recast's input before handing the ready file to the serving process."""
    verts, tris = triangles
    with open(path, 'w') as f:
        f.write('TRIS\n')
        f.write('%d %d\n' % (len(verts) // 3, len(tris) // 3))
        for i in range(0, len(verts), 3):
            f.write('%.4f %.4f %.4f\n' % (verts[i], verts[i + 1], verts[i + 2]))
        for i in range(0, len(tris), 3):
            f.write('%d %d %d\n' % (tris[i], tris[i + 1], tris[i + 2]))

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

    def __init__(self, walkable_cells=None, exe_path=None, work_dir=None, triangles=None, *,
                 session_dir=None, prepared=False):
        """triangles, when given, is (verts, tris) as flat lists and is used instead of cells.

        A cell list can only describe one flat surface at a time, which cannot express the
        layered level this client now builds. Passing the level's triangles lets Recast see the
        real geometry. walkable_cells remains supported for the flat test grid, and is still
        what the collision machinery works on: carve_cells and validate_path are cell based and
        do not change.
        """
        self.exe = exe_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), 'recast_cli.exe')
        self.session_dir = session_dir
        work_dir = session_dir or work_dir or os.environ.get('TEMP', '.')
        self.cell_file = os.path.join(work_dir, 'r1_detour_cells.txt')
        if prepared:
            if not session_dir or triangles is not None or walkable_cells is not None:
                raise ValueError('prepared navigation needs a private session directory only')
            self.cells = []
        elif triangles is not None:
            write_triangles(self.cell_file, triangles)
            self.cells = []
        else:
            self.cells = sorted((c.x, c.z) for c in (walkable_cells or []))
            with open(self.cell_file, 'w') as f:
                f.write("\n".join("%d %d" % c for c in self.cells) + "\n")
        self.available = os.path.exists(self.exe)
        self.last_error = '' if self.available else f'navigation executable missing: {self.exe}'
        self.calls = 0
        self.failures = 0
        self._proc = None
        self._build_seconds = 0.0
        if self.available:
            self._start()

    def _start(self):
        """Spawn the CLI and wait for it to finish building."""
        t0 = time.perf_counter()
        # The CLI opens narrow paths. Start it in the session directory with an ASCII basename
        # so the geometry input and its generated overlay can live under a Unicode user path.
        input_name = os.path.basename(self.cell_file) if self.session_dir else self.cell_file
        try:
            self._proc = subprocess.Popen(
                [self.exe, '--serve', input_name, '0'], cwd=self.session_dir,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, bufsize=1,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError as exc:
            self.available = False
            self.last_error = 'spawn failed: %s' % exc
            return
        while True:
            line = self._proc.stdout.readline()
            if not line:
                self.available = False
                self.last_error = f'navigation exited during build (code {self._proc.wait()})'
                return
            if line.strip() in ('[serve] ready', 'ready'):
                self._build_seconds = time.perf_counter() - t0
                return
            if 'fail' in line:
                self.available = False
                self.last_error = 'build failed: %s' % line.strip()
                return

    def require_running(self):
        if not self.available or self._proc is None:
            raise RuntimeError(self.last_error or 'navigation unavailable')
        code = self._proc.poll()
        if code is not None:
            raise RuntimeError(f'navigation process exited (code {code})')

    @property
    def build_seconds(self):
        return self._build_seconds

    def query(self, start_world, goal_world, radius=0.0):
        """Return world-space waypoints, or None.

        start_world and goal_world are (x, y, z). The final waypoint is the clicked
        position when walkable, or its projection onto the selected navigation cell.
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
            if head == 'fail':
                # Each response occupies one block, including unsuccessful queries.
                self._proc.stdout.readline()
                self.last_error = 'no path'
                self.failures += 1
                return None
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
                parts = line.split()
                if len(parts) >= 3:
                    # x y z. Y is the layer the search walked. Dropping it made the caller
                    # resample from the figure's height and stay on the floor under the deck.
                    pts.append((float(parts[0]), float(parts[1]), float(parts[2])))
                else:
                    x, z = parts
                    pts.append((float(x), None, float(z)))
            self._proc.stdout.readline()   # trailing blank line
            self.last_error = ''
            return pts or None
        except (OSError, ValueError) as exc:
            self.available = False
            self.last_error = 'io failed: %s' % exc
            self.failures += 1
            return None

    def close(self):
        if self._proc is None:
            return
        try:
            self._proc.stdin.close()
        except OSError:
            pass
        try:
            self._proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.wait()
        self._proc.stdout.close()
        self._proc = None
