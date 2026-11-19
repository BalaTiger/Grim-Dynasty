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

CELL = 8.0


class DetourPaths:
    """Caches the cell file and answers path queries from the native pipeline."""

    def __init__(self, walkable_cells, exe_path=None, work_dir=None):
        self.exe = exe_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), 'recast_cli.exe')
        work_dir = work_dir or os.environ.get('TEMP', '.')
        self.cell_file = os.path.join(work_dir, 'r1_detour_cells.txt')
        self.cells = sorted((c.x, c.z) for c in walkable_cells)
        with open(self.cell_file, 'w') as f:
            f.write("\n".join("%d %d" % c for c in self.cells) + "\n")
        self.available = os.path.exists(self.exe)
        self.last_error = ''
        self.calls = 0
        self.failures = 0

    def query(self, start_world, goal_world, radius=0.0):
        """Return world-space waypoints, or None.

        start_world and goal_world are (x, y, z) in world units. The result is a list
        of (x, y, z) in world units, already in Detour's straight-path form: the
        clicked point is the final waypoint rather than a snapped cell centre, which
        is what makes a close click walk a short distance.
        """
        if not self.available:
            self.last_error = 'recast_cli.exe missing'
            return None
        sx = start_world[0] / CELL
        sz = start_world[2] / CELL
        gx = goal_world[0] / CELL
        gz = goal_world[2] / CELL
        self.calls += 1
        try:
            r = subprocess.run(
                [self.exe, self.cell_file, '%.6f' % sx, '%.6f' % sz,
                 '%.6f' % gx, '%.6f' % gz, '%.4f' % radius],
                capture_output=True, text=True, timeout=60)
        except Exception as exc:                      # noqa: BLE001
            self.last_error = 'launch failed: %s' % exc
            self.failures += 1
            return None
        lines = [l for l in r.stdout.strip().split('\n') if l]
        head = next((l for l in lines if l.startswith('ok ') or l.startswith('fail ')), '')
        if not head.startswith('ok '):
            self.last_error = head.strip() or 'no output'
            self.failures += 1
            return None
        pts = []
        for l in lines:
            if l.startswith('[') or l.startswith('ok ') or l.startswith('fail '):
                continue
            try:
                a, b = l.split()
                pts.append((float(a) * CELL, 0.0, float(b) * CELL))
            except ValueError:
                continue
        if not pts:
            self.last_error = 'empty path'
            self.failures += 1
            return None
        return pts

    def stats(self):
        return 'detour calls %d, failed %d' % (self.calls, self.failures)
