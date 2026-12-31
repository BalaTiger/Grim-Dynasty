"""Drive the D3D11 renderer: input, pathing, animation clock.

The split is deliberate and follows where the verified code already is:

  Python owns   click and drag handling, the Detour path query, the route walk, the
                distance driven animation clock, and the action state
  the C side   renders, with GPU skinning, reading only a small state struct per frame

That keeps the parts that were reverse engineered against the runtime in the language
they were verified in, and keeps the renderer free of game rules.

Each window receives character state and baked bone matrices through its named file mapping.

Recovered values driving this:
  run speed      9.5406 world units per second, from the root motion in hero01_run.anm
  run clip       25 frames at 30 fps, one loop per 8.0 unit cell
  drag dead zone 0.025 world units, DefaultRequestMoveAction 0x180163250
  camera         distance 15, pitch 40 degrees, vertical FOV pi/3
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import os
import struct
import sys
import time
import mmap

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
try:
    import r1_anm
    import r1_detour_paths
    import r1_collider as col
    import r1_navmesh as nm
except Exception as exc:
    if __name__ == '__main__' and '--session-id' in sys.argv:
        sys.stderr.reconfigure(encoding='utf-8')
        print(f'driver error: {exc}', file=sys.stderr)
        sys.exit(70)
    raise


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# The walkable grid must cover the area a click can reach. At 8 units per cell a range of 5
# is only plus or minus 40 units, which is smaller than the visible ground, so a click near the
# edge snapped to the boundary and the figure stopped short of it. 20 gives plus or minus 160
# units, comfortably inside the 480 unit visible plate.
# DEMO: how far the test grid extends, and which boxes are carved out of it. Neither is from
# the original: the shipped world has an authored navmesh, not a carved test grid. These exist
# so click to move and steering around a solid can be exercised.
CELL_RANGE = 20
# The two test solids: one mesh, two placements.
#
# The collider is derived from the same mesh the renderer draws, so the drawn rock and the
# blocked area cannot disagree. The scale is chosen so the rock's 1.44 unit footprint becomes
# 2.2 units wide, which is the size the renderer draws.
SOLID_MESH = os.path.join(BASE, 'assets', 'mesh', 'rock02.msh')
SOLID_SCALE = 2.2 / 1.44
# The two rock obstacles are removed. The mechanism that turns a mesh into a blocking footprint
# stays: build_solids() still runs, carve_cells() still carves, validate_path() still detours.
# An empty placement list simply produces no footprints, so the machinery is intact and adding a
# placement back is the only change needed to bring the obstacles back.
SOLID_PLACEMENTS = []


def build_solids():
    """Footprints for the test solids, in world coordinates."""
    return [col.footprint_from_mesh(SOLID_MESH, scale=SOLID_SCALE, offset=p)
            for p in SOLID_PLACEMENTS]

# RECOVERED, by measurement rather than by a constant in the binary.
#
# RUN_SPEED is the root motion in hero01_run.anm: 24 intervals of 0.318019 units is 7.6324
# units per cycle, and the cycle is 24 frames at 30 fps, so 7.6324 / 0.8 = 9.5406 units per
# second. FPS = 30 is the authored rate of the clips, from the same measurement.
RUN_SPEED = 9.5406
FPS = 30.0
# minRotationSpeed and maxRotationSpeed on both player records (malepc01/femalepc01.dbr).
MIN_ROTATION_SPEED = 10.0
MAX_ROTATION_SPEED = 40.0
NAV_CELL_SIZE = 0.25  # kCellSize in native/recast_cli.cpp


def _already_on_leg(position, start, end, surface_height=col.surface_height):
    """True when the actor already stands on this navigation leg and its surface."""
    dx, dz = end[0] - start[0], end[2] - start[2]
    length_sq = dx * dx + dz * dz
    if length_sq == 0.0:
        return False
    x, y, z = position
    t = ((x - start[0]) * dx + (z - start[2]) * dz) / length_sq
    if not 0.0 < t <= 1.0:
        return False
    # The CLI reports cell centres. Within the half-width of the same walkable
    # strip the actor can continue down it without revisiting its centre line.
    if math.hypot(start[0] + t * dx - x, start[2] + t * dz - z) > NAV_CELL_SIZE * 0.5 + 1e-6:
        return False
    route_y = start[1] + (end[1] - start[1]) * t
    surface = surface_height(x, z, prefer_y=route_y)
    return surface is not None and abs(surface[0] - y) <= 1e-4


class Driver:
    def __init__(self, state_path=None, *, session_id=None, work_dir=None, world=None):
        self.state_path = state_path or os.path.join(BASE, 'char_state.bin')
        self._mapping_name = r'Local\GrimDawnR1CharState'
        self._managed = session_id is not None
        if self._managed:
            if not work_dir or not os.path.isdir(work_dir):
                raise ValueError(f'session directory missing: {work_dir}')
            self._mapping_name += f'-{session_id}'

        self.world = world
        self.surface = col.surface_height
        if world is not None:
            world.attach(self, work_dir)
        else:
            # The grid is built at collider resolution, not at the game's 8 unit cell pitch.
            #
            # Measured on rock02: its footprint is 1.44 units wide, which is 0.18 of an 8 unit cell,
            # so no cell centre falls inside it and the obstacle is not blocked at all. At a 1 unit
            # pitch the same obstacle covers 6 cells and is blocked correctly. The cost of the finer
            # grid is small: 103041 cells carve in 2.7 ms and Recast builds in 0.05 s.
            self.solids = build_solids()
            # The walkable extent is a distance in world units, converted to this grid's pitch.
            # Previously the extent was derived from CELL_RANGE times 8, which was right only while
            # one cell measured 8 units.
            step = nm.WORLD_UNITS_PER_CELL
            span = CELL_RANGE * 8.0
            rng = int(round(span / step))
            cells = {(x, z) for x in range(-rng, rng + 1) for z in range(-rng, rng + 1)}
            kept, self.blocked_count = col.carve_cells(cells, self.solids)
            self.blocked_cells = sorted(cells - kept)
            self.walkable = {nm.Cell(x, 0, z) for (x, z) in kept}
            # Navigation is built from the level's triangles, not from the collision grid. The grid
            # is still what the solids carve and what validate_path checks against; those are cell
            # operations and are unchanged. What changed is only the input the mesh is built from,
            # because a cell list cannot express two stacked surfaces.
            # The navigation mesh is built from the level's own triangles: the terrain grid plus the
            # deck. The terrain is therefore the single source of truth, and a slope too steep to
            # walk is excluded by Recast's slope test rather than by a separate list of cells.
            _tv, _tt = col.level_triangles()
            self.detour = r1_detour_paths.DetourPaths(triangles=(_tv, _tt), session_dir=work_dir)
        if self._managed:
            self.detour.require_running()

        run = r1_anm.Clip(os.path.join(BASE, 'assets', 'anims', 'hero01_run.anm'))
        # The run clip stores frames + 1 keys: the last key repeats the first, so the period
        # is (frames - 1) intervals, not frames. Two independent measurements agree. The root
        # motion ramp covers 24 intervals totalling 7.6324 units, and 7.6324 / 0.8 s is 9.5406
        # units per second, the measured run speed, so the cycle really is 24 frames at 30 fps.
        # Treating the period as 25 frames played one extra key per lap: the step from the last
        # key back to the first measured 0.078 world units against a normal step of 0.174, and
        # that short step is the hitch at every loop.
        # The idle clip is read rather than assumed.
        #
        # This was a hardcoded 101, which happens to match hero01_idle.anm today but would
        # silently desynchronise the moment a different clip is used. The same frames-minus-one
        # rule applies for the same reason: the last key repeats the first.
        idle = r1_anm.Clip(os.path.join(BASE, 'assets', 'anims', 'hero01_idle.anm'))
        self.idle_frames = idle.frames - 1
        self.run_frames = run.frames - 1
        self.run_loop = (run.frames - 1) / FPS
        self.idle_loop = (idle.frames - 1) / FPS

        if world is None:
            # closest_cell takes CELL coordinates, not world coordinates: it compares against
            # cell.x and cell.z directly. Passing a world position here put the figure at cell
            # z=-9, that is world z=-72, far outside the area the test obstacles occupy.
            # Cell (0,-1) is world (0,-8), just south of the two carve boxes.
            # Spawn on plain ground in BAND B, clear of the bridge: cell (-15, 0) is world (-15, 0),
            # which is neither inside the middle strip nor inside a slit. Spawning at (0,-8) put the
            # figure inside the bridge span, where the deck is the only surface directly above the
            # ground and the first surface lookup picked the deck, leaving it standing on the roof.
            # closest_cell compares against cell coordinates, so the argument is cells, not world
            # units. Cell (-2, 0) is world (-16, 0): plain ground in BAND B, clear of the bridge
            # strip (world x -4..4) and clear of both slits.
            c0 = nm.closest_cell(self.walkable, -2.0, 0.0)
            _sx, _sz = c0.x * 8.0, c0.z * 8.0
            _sh = col.surface_height(_sx, _sz, prefer_y=0.0)
            self.pos = (_sx, _sh[0] if _sh is not None else 0.0, _sz)
        print("spawn at (%.1f, %.1f, %.1f)" % self.pos)
        self.heading = 0.0
        self.target_heading = self.heading
        self.route = []
        self.route_index = 0
        self.seg_t = 0.0
        self.idle_hold = 0.0
        self._foot_offset = 0.0
        self.walked = 0.0
        self.anim_clock = 0.0
        self.moving = False
        self.last_goal = None
        self._map = None
        self._shm = None
        self._frames_cache = {}
        # Input mapping written by the renderer. The renderer owns the window and the view
        # projection, so it is the side that can turn a pixel into a ground point; Python only
        # decides what a goal means. Reading it here keeps that split intact.
        # Click and drag arrive through a small file written by the renderer. A shared mapping
        # would be tidier, but creating one from inside the renderer kept failing with
        # access denied while the same call succeeded standalone, and a click is a low
        # frequency event that does not need shared memory at all.
        self._click_path = os.path.join(work_dir or BASE, 'input_click.bin')
        self._last_seq = 0

        # Preparing the run clip scans all skinned vertices. Do it before the
        # first pose signals readiness so switching to run cannot stall a frame.
        self._foot_lows(0)
        self._write()

    # ---------------------------------------------------------------- input
    def set_goal(self, wx, wz, respect_deadzone=True):
        """Point the character at a world position, the way a click or a drag would."""
        if respect_deadzone and self.last_goal is not None:
            dx = wx - self.last_goal[0]
            dz = wz - self.last_goal[1]
            if dx * dx + dz * dz <= 0.025 * 0.025:
                return False
        self.last_goal = (wx, wz)
        # The level has two surfaces, so the query has to say which one the figure is on. Without
        # the height the search always snapped to the ground layer and a click from the deck
        # resolved to a point below it, which is why clicking did nothing while the figure stood
        # on a ramp.
        here_y = self.pos[1]
        goal_y = here_y
        sh = self.surface(wx, wz)
        if sh is not None:
            goal_y = sh[0]
        pts = self.detour.query(self.pos, (wx, goal_y, wz))
        if not pts or len(pts) < 2:
            return False

        # Detour's straight path is only constrained by the polygon it is routed through, and
        # with a small hole in a large field it happily returns a leg that crosses the hole: the
        # corridor is wide open on both sides, so nothing forces the leg to bend. Measured on
        # the two test rocks, two of six approach directions came back straight through.
        # Recasting the path against the exact footprints fixes that without depending on
        # Recast's simplification settings.
        # The CLI reports the layer it walked as Y. Snap that onto the surface, using the path
        # height as the preference, so a deck route stays on the deck and a floor route stays
        # under it. Preferring the figure's height at click time pulled a deck route back down
        # onto the ground for the whole span.
        _h = []
        _carry = self.pos[1]
        for _p in pts:
            _prefer = _p[1] if _p[1] is not None else _carry
            _sh = self.surface(_p[0], _p[2], prefer_y=_prefer)
            _y = _sh[0] if _sh is not None else _prefer
            _h.append((_p[0], _y, _p[2]))
            _carry = _y
        pts = _h
        # A drag can replan from halfway along the first grid leg. Walking back to
        # its start on every new mouse event makes a straight run reverse repeatedly.
        first = 1 if math.dist(self.pos, pts[0]) <= 1e-5 else 0
        while first + 1 < len(pts) and _already_on_leg(self.pos, pts[first], pts[first + 1], self.surface):
            first += 1
        self.route = col.validate_path([self.pos] + pts[first:], self.solids)
        self.route_index = 0
        self.seg_t = 0.0
        self.walked = 0.0
        return True

    # ---------------------------------------------------------------- sim
    def poll_input(self):
        """Drain the renderer's click and drag events.

        A new sequence number means a new gesture. A click sets a goal once; a drag keeps
        setting it, which is what makes the destination follow the cursor while the button is
        held. The dead zone is applied inside set_goal, the same 0.025 units the shipped
        DefaultRequestMoveAction uses, so a drag that barely moves does not rebuild the route.
        """
        try:
            with open(self._click_path, 'rb') as f:
                raw = f.read(16)
        except OSError:
            return
        if len(raw) != 16:
            return
        wx, wz, kind, seq = struct.unpack('<ffii', raw)
        if seq == self._last_seq or kind == 0:
            return
        self._last_seq = seq
        if self.world and self.world.event(self, kind, wx, wz):
            return
        self.set_goal(wx, wz, respect_deadzone=(kind == 2))

    def tick(self, dt):
        # Advance along the polyline with a single cursor.
        #
        # The previous version kept a global travelled distance and recomputed how much of
        # the current segment had been covered by subtracting the length of every earlier
        # segment. That recomputation broke whenever the route was replaced, because the new
        # route starts at a slightly different point, so the subtraction produced a wrong
        # residual and the figure jumped along the movement direction. A per segment cursor
        # has no such history to get wrong: seg_t is the fraction of the current segment
        # already walked, and it is reset only when a segment is finished.
        if self.route:
            self.idle_hold = 0.0
            remaining = RUN_SPEED * dt
            guard = 0
            start_x, _, start_z = self.pos
            while remaining > 1e-9 and self.route_index < len(self.route) - 1 and guard < 64:
                guard += 1
                a = self.route[self.route_index]
                b = self.route[self.route_index + 1]
                seg = math.dist(a, b)
                if seg <= 1e-9:
                    self.route_index += 1
                    self.seg_t = 0.0
                    continue
                left = seg * (1.0 - self.seg_t)
                if remaining < left:
                    # Finishes inside this segment.
                    self.seg_t += remaining / seg
                    remaining = 0.0
                    _t = self.seg_t
                    nxt = self._on_surface(a[0] + (b[0] - a[0]) * _t,
                                           a[2] + (b[2] - a[2]) * _t,
                                           prefer_y=a[1] + (b[1] - a[1]) * _t)
                    if nxt is None:
                        print("route dropped: blocked at (%.2f, %.2f) heading to (%.2f, %.2f)"
                              % (self.pos[0], self.pos[2], b[0], b[2]))
                        self.route = []
                        self.seg_t = 0.0
                        remaining = 0.0
                        break
                    self.pos = nxt
                else:
                    # Runs past the end of this segment. Consume what is left of it, step the
                    # cursor, and stop exactly on the segment's end point. The previous code
                    # reset seg_t to zero and then placed the figure at the START of the next
                    # segment, which teleported it backwards by however much it had just walked
                    # and lost the leftover distance. On the final segment that made the figure
                    # stop short of the goal and freeze there.
                    remaining -= left
                    atb = self._on_surface(b[0], b[2], prefer_y=b[1])
                    if atb is not None:
                        self.pos = atb
                    self.route_index += 1
                    self.seg_t = 0.0
                    if self.route_index >= len(self.route) - 1:
                        # Reached the last waypoint; nothing left to consume.
                        remaining = 0.0
            # A tick can cross several short waypoints. Use the displacement that
            # will be published to the renderer, including the final step of a route.
            dx, dz = self.pos[0] - start_x, self.pos[2] - start_z
            if dx * dx + dz * dz > 1e-12:
                self.target_heading = math.atan2(dx, dz)
            if self.route_index >= len(self.route) - 1:
                self.route = []
                self.seg_t = 0.0
                # Keep the run clip for the frame in which the route ends. Switching to the
                # idle clip here writes one idle pose in the middle of a stride, and because
                # a new goal is set on the very next iteration that pose appears for a single
                # frame: a visible snap. The clip only changes once the figure has actually
                # been standing for a moment.
                self.idle_hold = 0.0
            self.moving = bool(self.route) or self.idle_hold < 0.20
            # Time driven, so rebuilding the route does not restart the clip.
            self.anim_clock += dt
        else:
            self.idle_hold += dt
            self.moving = self.moving and self.idle_hold < 0.20
            # The idle clip needs time too, otherwise it cannot animate while standing.
            self.anim_clock += dt

        # Finish the same turn if a short route ends before the figure faces its goal.
        self._turn_toward(dt)
        self._write()

    def _load_frame(self, clip, frame):
        key = (clip, frame)
        cache = self._frames_cache
        if key in cache:
            return cache[key]
        import struct as _st
        with open(os.path.join(BASE, 'assets', 'derived', 'char_anim.bin'), 'rb') as f:
            bones, maxf, clips = _st.unpack('<III', f.read(12))
            off = 12
            data = None
            for c in range(clips):
                _first, cnt = _st.unpack('<II', f.read(8))
                size = cnt * bones * 16 * 4
                blob = f.read(size)
                if c == clip:
                    if frame >= cnt:
                        frame = cnt - 1
                    start = frame * bones * 16 * 4
                    data = list(_st.unpack_from('<%df' % (bones * 16), blob, start))
                    break
                off += 8 + size
        cache[key] = (bones, data)
        return bones, data

    def _foot_lows(self, clip):
        """Lowest skinned vertex per frame of a clip, in the figure's own space.

        The run clip carries no vertical root motion: the bob lives in the bone poses. The
        shipped game drops the figure onto the ground by asking Level::GetGroundHeight
        0x130990 for the height under it. That function is a thin dispatch: if the level has a
        terrain object at +0x30 it forwards to a virtual call at +0x100 of that object, and if
        there is no terrain it returns 0.0.

        This demo has no heightfield, so it is the second case and the ground is exactly y = 0.
        The correct thing to do is therefore to place the lowest point of the pose on y = 0,
        which is what the constant offset below does. Without it the feet hang between 0.06
        and 0.23 units above the floor, and because that gap changes per frame the figure
        reads as bobbing by up to 14 pixels, touching the ground on some frames and floating
        on others.

        Note the address that used to be quoted here, Terrain::GetHeight 0x1cc700, is wrong:
        that address is Terrain::PathingFirstPass. Level::GetGroundHeight 0x130990 is the
        function that actually answers this question.
        """
        key = ('lows', clip)
        if key in self._frames_cache:
            return self._frames_cache[key]
        import struct as _st
        if self.world is not None:
            from ming.wardrobe import foot_vertices
            verts = list(foot_vertices())
        else:
            with open(os.path.join(BASE, 'assets', 'derived', 'char_verts.bin'), 'rb') as f:
                f.read(8)
                raw = f.read()
            verts = []
            for i in range(5486):
                o = i * 52
                pos = _st.unpack_from('<3f', raw, o)
                bi = _st.unpack_from('<4B', raw, o + 32)
                bw = _st.unpack_from('<4f', raw, o + 36)
                verts.append((pos, bi, bw))
        lows = []
        # Both counts are read from the clips rather than restated here. Hardcoding 25 and 101
        # was wrong on both, and it silently desynchronised the moment either clip changed:
        # the run clip's period is 24 intervals and the idle clip has 100.
        frame_count = self.run_frames + 1 if clip == 0 else self.idle_frames + 1
        for fr in range(frame_count):
            _b, mats = self._load_frame(clip, fr)
            lo = 1e9
            for pos, bi, bw in verts:
                y = 0.0
                for k in range(4):
                    w = bw[k]
                    if w <= 0:
                        continue
                    m = mats[bi[k] * 16:(bi[k] + 1) * 16]
                    y += w * (m[4] * pos[0] + m[5] * pos[1] + m[6] * pos[2] + m[7])
                if y < lo:
                    lo = y
            lows.append(lo)
        self._frames_cache[key] = lows
        return lows

    def _bake_placement_bytes(self):
        """Return the bone matrices with the figure's placement folded in.

        Returned as bytes rather than written directly, so the caller can emit the state and
        the bones in a single write.

        A skin matrix maps a bind space vertex to world space for that bone, so placing the
        figure is a left multiply: placed = placement * skin. Doing it here keeps the shader
        and the renderer free of placement entirely.
        """
        clip = 0 if self.moving else 1
        ff = self.frame_float()
        if self.world is not None and os.getenv('MING_CAPTURE') and os.getenv('MING_STRIDE'):
            clip, ff = 0, float(os.environ['MING_STRIDE'])
        n_frames = self.run_frames if clip == 0 else self.idle_frames
        f0 = int(ff) % n_frames
        t = ff - int(ff)
        f1 = (f0 + 1) % n_frames
        bones, m0 = self._load_frame(clip, f0)
        _b1, m1 = self._load_frame(clip, f1)
        # Linear interpolation between the two neighbouring frames. The largest vertex move
        # between adjacent frames is 0.17 world units, so the linear blend is visually
        # indistinguishable from the correct rotational one, and it is exact at the keys.
        mats = [m0[i] + (m1[i] - m0[i]) * t for i in range(len(m0))]

        # Drop the figure onto the flat floor with one constant offset, not a per frame one.
        #
        # Removing each frame's own lowest point pins the deepest foot to the ground every
        # frame, so the body is pushed up whenever a leg extends. That couples body height to
        # leg extension and roughly triples the vertical travel: measured over the clip the
        # body spanned 0.155 units, about 12.8 pixels on screen, against 0.047 units, 3.9
        # pixels, when the offset is constant. A constant offset keeps the animation's own
        # bob and still guarantees no frame sinks through the floor, because it is taken as
        # the lowest point of the whole clip.
        lows = self._foot_lows(clip)
        self._foot_offset = min(lows) if lows else 0.0
        cs, sn = math.cos(self.heading), math.sin(self.heading)
        px, py, pz = self.pos[0], self.pos[1], self.pos[2]
        # Ming already sends the world origin once in CharState. Keep the
        # translations local until after skinning, including the CPU cloth
        # solve. Older renderers and recordings still expect absolute poses.
        if self.world is not None and os.getenv('R1_MING_LOCAL_SKIN')=='1':
            px=py=pz=0.
        out = []
        for b in range(bones):
            m = mats[b * 16:(b + 1) * 16]
            # Placement as a ROW vector matrix, translation in the last row.
            #
            # The whole pipeline multiplies with mul(float4, matrix), which treats the vertex
            # as a row, so a translation belongs in the last row. Having it in the last column
            # made the w component depend on the vertex: w = 1 + x*px + z*pz, which with px near
            # -24 gave values around -11 and distorted every skinned vertex. That is what the
            # skinning fault was.
            #
            # The order also matters. The skin matrix maps bind space to character space, and
            # the placement maps character space to world, so with row vectors the composition
            # is skin * placement. The code multiplied the other way round, placing the vertex
            # before skinning it.
            # Placement in the same column vector layout as the skin matrices, so the two
            # compose without a convention change in between. Translation goes in the last
            # column here, matching char_anim.bin.
            # Y rotation with the sine terms in the positions that send the figure's local
            # +Z towards the walking direction.
            #
            # heading is atan2(dx, dz), so cos(heading) = dz and sin(heading) = dx. Applying
            # the matrix to the local forward axis (0,0,1) must therefore give (sin, cos).
            # The previous form used the opposite signs and sent local +Z to (-sin, cos),
            # which is why the figure ran facing exactly backwards.
            p = [[cs, 0.0, sn, px],
                 [0.0, 1.0, 0.0, py],
                 [-sn, 0.0, cs, pz],
                 [0.0, 0.0, 0.0, 1.0]]
            # The skin matrices in char_anim.bin are stored column vector: their translation
            # sits in the last column and the bottom row is 0 0 0 1. This renderer multiplies
            # with mul(float4, matrix), which treats the vertex as a row, so every skin matrix
            # must be transposed first. Multiplying an untransposed one by the row vector
            # placement folded the translation into the rotation rows and stretched each bone:
            # measured row lengths ran from 2 to 96 instead of 1, which is the distortion that
            # looked like broken skinning.
            # No transpose.
            #
            # HLSL declares matrices column major by default, so a float4x4 in a structured
            # buffer is read as the transpose of the bytes on disk. char_anim.bin already
            # stores column vector matrices, which is exactly that layout, so the bytes can go
            # across untouched. Transposing them first made the shader transpose a second time
            # and run the skinning with an inverted rotation, which flung vertices outward
            # along the bone axes and produced the tentacle shape.
            # Column vector convention: a vertex is transformed as M * v, so applying the
            # skin first and the placement second is placement * skin, not the other way
            # round. Getting the order backwards places the figure before skinning it, which
            # stretches the mesh across several units.
            r = [[0.0] * 4 for _ in range(4)]
            for i in range(4):
                for j in range(4):
                    r[i][j] = sum(p[i][k] * m[k * 4 + j] for k in range(4))
            for row in r:
                out.extend(row)
        # Shift every bone down by the frame's lowest point. A translation in world y is the
        # same for all bones, so it applies after the per bone composition.
        if self._foot_offset:
            # Ming uploads placement * skin. Translation Y is row 1, column 3.
            # Keep the old diagnostic client on its original convention.
            y_index = 7 if self.world is not None else 13
            for bi_ in range(bones):
                out[bi_ * 16 + y_index] -= self._foot_offset
        return struct.pack('<%df' % len(out), *out)

    def frame_float(self):
        """Fractional frame, so the bake can interpolate instead of stepping.

        The clip runs at 30 fps and the driver at about 57 Hz, so an integer frame holds for
        two or three ticks. That quantisation is visible at run speed as a slight judder,
        separate from the loop hitch.
        """
        # Both clips loop. Returning a constant zero for the idle clip froze the figure on
        # frame zero of a 101 frame animation, which reads as a hung program rather than a
        # character standing still. The idle period comes from its own frame count at the same
        # 30 fps the clips are authored at.
        if not self.moving:
            loop = self.idle_loop
            return ((self.anim_clock % loop) / loop * self.idle_frames) % self.idle_frames
        loop = self.run_loop
        return ((self.anim_clock % loop) / loop * self.run_frames) % self.run_frames

    def frame(self):
        n = self.run_frames if self.moving else self.idle_frames
        return int(self.frame_float()) % n

    def _turn_toward(self, dt):
        """Apply the player's angle-dependent yaw rate from Game.dll 05E160."""
        delta = (self.target_heading - self.heading + math.pi) % math.tau - math.pi
        alignment = (1.0 + math.cos(delta)) * 0.5
        rate = MAX_ROTATION_SPEED + (MIN_ROTATION_SPEED - MAX_ROTATION_SPEED) * alignment
        step = rate * dt
        if abs(delta) <= step:
            self.heading = self.target_heading
        else:
            self.heading += math.copysign(step, delta)

    def _on_surface(self, x, z, prefer_y=None):
        """(x, y, z) on the walkable surface, or None when there is no ground here.

        Refusing the step is what keeps the figure out of the slits. The old form kept the
        previous y and returned the requested x/z anyway, so a straight run between two waypoints
        that happened to straddle a slit walked the figure straight over the hole: the path was
        valid at both ends and nothing checked the line between them.

        prefer_y is the height of the route at this point. Using the figure's current height
        instead kept a deck route on the floor underneath until the figure had already climbed.
        """
        if prefer_y is None:
            prefer_y = self.pos[1]
        sh = self.surface(x, z, prefer_y=prefer_y)
        if sh is None:
            # No ground here. Slide along the previous surface instead of stopping dead: the
            # caller advances by a fixed step, and refusing it outright leaves the figure
            # jittering against the edge of a slit while the route still points past it.
            return None
        return (x, sh[0], z)

    def _snap_to_surface(self):
        """Keep the figure on the walkable surface at its current x/z.

        Stands in for World::PutOnFloor 0x180222090, which probes downward from head height and
        returns the floor it hits. Here the level's own surface function answers the same
        question. Without this the figure stayed at y=0 and was buried inside the ramp mesh,
        which is why it disappeared from view.
        """
        sh = self.surface(self.pos[0], self.pos[2], prefer_y=self.pos[1])
        if sh is None:
            return
        y = sh[0]
        if abs(y - self.pos[1]) > 1e-6:
            self.pos = (self.pos[0], y, self.pos[2])

    def _write(self):
        # struct layout must match CharState in d3d_terrain.c: 3 floats, 1 float, 3 ints
        data = struct.pack('<ffffiii',
                           self.pos[0], self.pos[1], self.pos[2],
                           self.heading,
                           0 if self.moving else 1,     # clip: 0 run, 1 idle
                           self.frame(),
                           1 if self.moving else 0)
        # Publish a complete pose only after the navigation helper is ready.
        bones = self._bake_placement_bytes()
        if self._managed:
            self.detour.require_running()
        # Keep original clients and recorded poses byte-compatible. Only the
        # Ming renderer requesting a scene palette reads this live trailer.
        palette=self.world.weather_packet if self.world is not None and os.getenv('R1_MING_SCENE_WEATHER')=='1' else b''
        if self._shm is None:
            self._shm = mmap.mmap(-1, 28 + 56 * 64 + len(palette), tagname=self._mapping_name)
        self._shm.seek(0)
        self._shm.write(data + bones + palette)


def next_pose(deadline):
    """Match the renderer's 60 Hz interpolation, including the work of this tick."""
    deadline += 1.0 / 60.0
    now = time.perf_counter()
    if now >= deadline:
        # No catch-up burst after a pause such as opening the atlas.
        return now
    time.sleep(deadline - now)
    return deadline


def main():
    parser = argparse.ArgumentParser(description='Drive the R1 renderer.')
    parser.add_argument('--session-id', type=int, help='owning renderer process ID')
    parser.add_argument('--work-dir', help='private directory for this window')
    args = parser.parse_args()
    managed = args.session_id is not None or args.work_dir is not None
    if managed:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    driver = None
    try:
        if managed and (not args.session_id or args.session_id < 0 or not args.work_dir):
            raise ValueError('a positive --session-id and a --work-dir are required together')
        world = None
        if os.environ.get("R1_STREAM_SCENE"):
            from ming.runtime import World
            world = World()
        driver = Driver(session_id=args.session_id, work_dir=args.work_dir, world=world)
        print(f'driver ready, mapping {driver._mapping_name}')
        print(f'click input: {driver._click_path}')
        deadline = last = time.perf_counter()
        while True:
            now = time.perf_counter()
            dt = now - last
            last = now
            driver.poll_input()
            if world:
                world.stream(driver)
            driver.tick(min(dt, 0.1))
            if world:
                deadline = next_pose(deadline)
            else:
                time.sleep(1.0 / 60.0)
    except Exception as exc:
        if not managed:
            raise
        print(f'driver error: {exc}', file=sys.stderr, flush=True)
        return 70
    finally:
        if driver is not None:
            driver.detour.close()
            if driver.world:
                driver.world.close()
            if driver._shm is not None:
                driver._shm.close()


if __name__ == '__main__':
    sys.exit(main())
