"""Interactive click-to-path with the hot path in native code.

Why this file exists: the pure Python window ran at about one frame per second
because it shaded every pixel of a 1000x700 frame in the Python interpreter. The
measured fix is to move the two hot kernels into a Zig DLL and call them once per
frame through ctypes:

    raster_frame     fills the frame from projected triangles plus a flat colour
    skin_vertices    blends four bone matrices per vertex and transforms in place

Measured through ctypes on this machine, 2000 triangles covering 1.83 million
pixels take 25.5 ms, so about 39 frames per second, against 2850 ms for the same
work in pure Python. Skinning 5486 vertices costs well under a millisecond.

Everything else stays in Python, because the earlier benchmark showed native code
buys little there and the iteration cost is real:

    asset parsing, the navmesh, A*, string pulling, the animation slots and
    blending, the action queue, and the UI

Recovered values, unchanged:
    run speed   9.5406 world units per second, from the root motion in hero01_run.anm
    cell        8.0 units, GridSystem::defaultCellSpacing 0x41d1f0
    camera      distance 15, pitch 40 deg, FOV pi/3, near 1.0, far 100.0
    slots       Run 5 and AttackIdle 1, from the 52 entry AnimationSet_Type table

Mine, and labelled: the rasteriser, the flat ground, the lighting, the A*.
"""
from __future__ import annotations

import ctypes
import importlib.util
import json
import math
import os
import sys

import numpy as np
import time
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

BASE = r'C:\Users\zhuzi\Documents\Grim-Dynasty\.tooling'
sys.path.insert(0, BASE)
import r1_anm             # noqa: E402
import r1_navmesh as nm  # noqa: E402
import r1_detour_paths  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


s1 = _load(os.path.join(BASE, 'r1-stage1-render.py'), 's1')
s2 = _load(os.path.join(BASE, 'r1-stage2-apply.py'), 's2')
_prev = _load(os.path.join(BASE, 'r1-click-path2.py'), 'prev2')

CELL = nm.WORLD_UNITS_PER_CELL
RUN_SPEED = 9.5406
W, H = 1000, 700
CELL_RANGE = 5
BOXES = [
    nm.ObstacleBox(cx=-2.0, cz=-1.0, half_x=1.1, half_z=1.1),
    nm.ObstacleBox(cx=2.0, cz=1.5, half_x=1.1, half_z=0.9),
]


class Cam:
    """Perspective camera with a ground plane unprojection for clicks."""

    def __init__(self, target, dist, pitch_deg, yaw, width=None, height=None):
        # The size is per instance rather than module global. Camera::Project 0x180044c20
        # reads the live Viewport dimensions for both the aspect term and the final
        # screen mapping, so a resized window must project with the new numbers rather
        # than whatever the window happened to be at import time.
        self.w = W if width is None else width
        self.h = H if height is None else height
        self.target = target
        self.eye = s1.eye_from_target(target, dist, pitch_deg, yaw)
        right, up, back = s1.basis(self.eye, target)
        self.r, self.u = right, up
        self.f = (-back[0], -back[1], -back[2])
        # Vertical FOV, which is what Camera+0x34 holds: only the horizontal axis is
        # divided by the aspect ratio in the shipped projection.
        self.focal = (self.h * 0.5) / math.tan(s1.FOVY * 0.5)

    def project(self, p):
        d = (p[0] - self.eye[0], p[1] - self.eye[1], p[2] - self.eye[2])
        z = d[0] * self.f[0] + d[1] * self.f[1] + d[2] * self.f[2]
        if z <= s1.NEAR or z > s1.FAR:
            return None
        x = d[0] * self.r[0] + d[1] * self.r[1] + d[2] * self.r[2]
        y = d[0] * self.u[0] + d[1] * self.u[1] + d[2] * self.u[2]
        return (self.w * 0.5 + (x / z) * self.focal,
                self.h * 0.5 - (y / z) * self.focal, z)

    def unproject_ground(self, sx, sy):
        fx = (sx - self.w * 0.5) / self.focal
        fy = -(sy - self.h * 0.5) / self.focal
        d = (self.f[0] + self.r[0] * fx + self.u[0] * fy,
             self.f[1] + self.r[1] * fx + self.u[1] * fy,
             self.f[2] + self.r[2] * fx + self.u[2] * fy)
        if abs(d[1]) < 1e-6:
            return None
        t = -self.eye[1] / d[1]
        if t <= 0:
            return None
        return (self.eye[0] + d[0] * t, 0.0, self.eye[2] + d[2] * t)


# ctypes pointer types reused by every pass, so the conversion helpers are not
# rebuilt per frame
F32P = ctypes.POINTER(ctypes.c_float)
U32P = ctypes.POINTER(ctypes.c_uint32)


class Kernels:
    """Thin ctypes binding to r1kernels.dll."""

    def __init__(self, path=None):
        path = path or os.path.join(BASE, 'r1kernels.dll')
        self.dll = ctypes.CDLL(path)
        f32p = ctypes.POINTER(ctypes.c_float)
        u8p = ctypes.POINTER(ctypes.c_uint8)
        u32p = ctypes.POINTER(ctypes.c_uint32)

        self.dll.raster_frame_tex.argtypes = [
            ctypes.c_uint32, ctypes.c_uint32,      # width, height
            f32p, f32p, f32p, f32p,                # xy, z, uv, nrm
            u32p, ctypes.c_uint32,                 # indices, tri count
            u8p, ctypes.c_uint32, ctypes.c_uint32, # tex, tex_w, tex_h
            u8p, ctypes.c_uint32]                  # out, clear_depth
        self.dll.raster_frame_tex.restype = ctypes.c_uint32

        self.dll.skin_vertices.argtypes = [
            ctypes.c_uint32, f32p, f32p, u32p, f32p, f32p]
        self.dll.skin_vertices.restype = ctypes.c_uint32


class Scene:
    """Everything that is not the per pixel loop."""

    def __init__(self):
        self.walkable = {nm.Cell(x, 0, z)
                         for x in range(-CELL_RANGE, CELL_RANGE + 1)
                         for z in range(-CELL_RANGE, CELL_RANGE + 1)}
        self.walkable = nm.carve(self.walkable, BOXES)

        print('pre-skinning slots...')
        self.fp = _prev.FastPoser()
        # flatten each pose once into ctypes friendly arrays
        self.pose_flat = {}
        for slot, info in self.fp.slots.items():
            arrs = []
            for pose in self.fp.poses[slot]:
                a = (ctypes.c_float * (len(pose) * 3))()
                for i, p in enumerate(pose):
                    a[i * 3 + 0] = p[0]
                    a[i * 3 + 1] = p[1]
                    a[i * 3 + 2] = p[2]
                arrs.append(a)
            self.pose_flat[slot] = arrs
        self.tris = self.fp.poser.tris
        self.uv = self.fp.poser.vuv

        # the shipped pipeline: Recast builds the tile, Detour answers the three calls
        self.detour = r1_detour_paths.DetourPaths(self.walkable)
        self.using_detour = self.detour.available

        c0 = nm.closest_cell(self.walkable, -3.0, -3.0)
        self.char_pos = (c0.x * CELL, 0.0, c0.z * CELL)
        self.heading = 0.0
        self.route = []
        self.route_index = 0
        self.walked = 0.0
        # Animation time, independent of route progress. The game advances the run clip
        # by elapsed time times an animation speed multiplier
        # (Actor::GetAnimationSpeedMultiplier, GraphicsAnim::GetAnimSpeed), not by how
        # far along the current route the character has travelled. Tying it to route
        # progress meant every drag event, which rebuilds the route and resets walked,
        # also reset the clip to frame zero, so the animation looked frozen while the
        # button was held.
        self.anim_clock = 0.0
        self.last_click = None
        self.blend_from = None
        self.blend_t = 1.0
        self.blend_seconds = 0.18
        self.idle_frame = 0.0
        self.cam = None


class App:
    def __init__(self, root):
        self.root = root
        root.title('Grim Dawn R1 - click to path (native kernels)')

        # ---- full screen at the desktop resolution, like the shipped game
        #
        # GraphicsEngine::SetResolution 0x1800941d0 stores a width and a height and tells
        # the backend; it never touches the camera. So this resizes the surface and the
        # camera picks the new viewport up on the next projection, which is why the
        # projection formula does not need a special full screen case.
        root.attributes('-fullscreen', True)
        root.update_idletasks()
        self.vw = root.winfo_screenwidth()
        self.vh = root.winfo_screenheight()

        self.k = Kernels()
        self.scene = Scene()
        sc = self.scene

        self.frame_buf = (ctypes.c_uint8 * (self.vw * self.vh * 3))()

        # The original game's own textures, the same two files stage three rendered
        # with: rock_slate_512.png comes from
        # Level Art/terrain/rocks/rock_slateMossy01A_dif.tex (2048x2048 DXT1), and
        # hero02-fixed.png comes from the shipped hero02-fixed.dds. Rendering with a
        # flat colour instead of these was my regression, not a simplification.
        from PIL import Image as _Img
        gt = _Img.open(os.path.join(BASE, 'terrain-all', 'rock_slate_512.png')).convert('RGB')
        ct = _Img.open(os.path.join(BASE, 'r1-tex-fixed', 'hero02-fixed.png')).convert('RGB')
        self.ground_px, self.ground_w, self.ground_h = gt.tobytes(), gt.size[0], gt.size[1]
        self.char_px, self.char_w, self.char_h = ct.tobytes(), ct.size[0], ct.size[1]
        self.ground_buf = (ctypes.c_uint8 * len(self.ground_px)).from_buffer_copy(self.ground_px)
        self.char_buf = (ctypes.c_uint8 * len(self.char_px)).from_buffer_copy(self.char_px)

        self.canvas = tk.Canvas(root, width=self.vw, height=self.vh,
                                bg='#0a0d12', highlightthickness=0)
        self.canvas.pack(side=tk.LEFT)
        self.canvas.bind('<Button-1>', self.on_click)
        # Hold and drag re-issues the path, which is what the game does: on every mouse
        # move while the button is held the player state machine is handed a new target
        # and decides whether the direction changed enough to rebuild the route.
        self.canvas.bind('<B1-Motion>', self.on_drag)

        # No side panel: in full screen it would steal width from the canvas, and the
        # shipped game draws its own overlay on the surface. The strings are kept and
        # painted into the frame instead, see the hud block in render().
        self.info = tk.StringVar(value='click the ground to walk there')
        self.perf = tk.StringVar(value='')

        # The game's dead zone: DefaultRequestMoveAction rejects a target whose squared
        # distance to the previous one is <= 0.00062500004, which is 0.025 world units.
        # Without it a held cursor would rebuild the path on every pixel of jitter.
        self.drag_deadzone = 0.025
        self.drag_last_target = None
        self.dragging = False

        # Escape leaves full screen so the window can be sized by hand; a resize
        # reallocates the frame buffer and the camera follows the new viewport.
        root.bind('<Escape>', self._toggle_fullscreen)
        self.canvas.bind('<Configure>', self._on_resize)

        self.tk_img = None
        self._item = None
        self.fps = 0.0
        self._last = time.time()
        self._n = 0
        self.ms = 0.0
        self.render()
        self.tick()

    # ---------------- input
    def _toggle_fullscreen(self, _ev=None):
        cur = self.root.attributes('-fullscreen')
        self.root.attributes('-fullscreen', not cur)
        return 'break'

    def _on_resize(self, ev):
        w, h = int(ev.width), int(ev.height)
        if w < 64 or h < 64:
            return
        if w == self.vw and h == self.vh:
            return
        self.vw, self.vh = w, h
        self.frame_buf = (ctypes.c_uint8 * (w * h * 3))()

    def on_drag(self, ev):
        """Repath while the button is held.

        Mirrors ControllerPlayerStateMoveTo::RequestMoveAction 0x180166090: the new
        target is compared with the previous one, and the route is only rebuilt when
        the target moved beyond the dead zone. The game additionally tests a direction
        dot product against 0.9999998, which here is approximated by the distance
        test alone: for a cursor that has moved meaningfully the direction differs,
        and for jitter inside the dead zone neither test fires.
        """
        sc = self.scene
        hit = sc.cam.unproject_ground(ev.x, ev.y)
        if hit is None:
            return
        last = self.drag_last_target
        if last is not None:
            dx = hit[0] - last[0]
            dz = hit[2] - last[2]
            if dx * dx + dz * dz <= self.drag_deadzone * self.drag_deadzone:
                return
        self.drag_last_target = hit
        self.dragging = True
        self._build_route(hit)

    def on_click(self, ev):
        sc = self.scene
        hit = sc.cam.unproject_ground(ev.x, ev.y)
        if hit is None:
            return
        self.drag_last_target = hit
        self._build_route(hit)

    def _build_route(self, hit):
        sc = self.scene
        goal = nm.closest_cell(sc.walkable, hit[0] / CELL, hit[2] / CELL)
        here = nm.closest_cell(sc.walkable, sc.char_pos[0] / CELL, sc.char_pos[2] / CELL)
        sc.last_click = hit

        # Ask the shipped pipeline first. It works in cell units internally and hands
        # back straight path waypoints in world units, with the clicked point kept as
        # the final waypoint, so a close click walks a short distance.
        route = None
        source = 'detour'
        if sc.using_detour:
            route = sc.detour.query(sc.char_pos, hit)
            if route is None:
                sc.using_detour = False
                self.info.set('detour failed (%s), falling back to A*' % sc.detour.last_error)

        if route is None:
            # fallback: the approximation I wrote before the pipeline worked
            source = 'A*'
            path = nm.find_path(sc.walkable, here, goal)
            if not path:
                self.info.set('click (%.1f, %.1f): no route' % (hit[0], hit[2]))
                return
            pulled = nm.string_pull(sc.walkable, path)
            route = [(c.x * CELL, 0.0, c.z * CELL) for c in pulled]
            if len(route) <= 1:
                route = [sc.char_pos, hit]
            else:
                route[-1] = hit

        if not route or len(route) < 2:
            self.info.set('click (%.1f, %.1f): no route' % (hit[0], hit[2]))
            return

        sc.route = route
        sc.route_index = 0
        sc.walked = 0.0
        units = sum(math.dist(a, b) for a, b in zip(route, route[1:]))
        self.info.set('click (%.1f, %.1f)\n%s: %d waypoints\n%.2f units, %.2f s @ %.4f u/s\n%s'
                      % (hit[0], hit[2], source, len(route),
                         units, units / RUN_SPEED, RUN_SPEED,
                         sc.detour.stats() if source == 'detour' else 'fallback A*'))

    # ---------------- simulation
    def tick(self):
        sc = self.scene
        dt = 1.0 / 30.0
        if sc.blend_t < 1.0:
            sc.blend_t = min(1.0, sc.blend_t + dt / sc.blend_seconds)
            if sc.blend_t >= 1.0:
                sc.blend_from = None

        was_moving = bool(sc.route)
        if sc.route:
            # nominal clip speed already matches the measured run speed, so the
            # multiplier is 1.0; keep the expression so a slow walk can scale it later
            sc.anim_clock += dt
            step = RUN_SPEED * dt
            while step > 1e-9 and sc.route_index < len(sc.route) - 1:
                a = sc.route[sc.route_index]
                b = sc.route[sc.route_index + 1]
                seg = math.dist(a, b)
                if seg <= 1e-9:
                    sc.route_index += 1
                    continue
                done = sc.walked - sum(math.dist(sc.route[i], sc.route[i + 1])
                                       for i in range(sc.route_index))
                if done + step < seg:
                    t = (done + step) / seg
                    sc.char_pos = (a[0] + (b[0] - a[0]) * t, 0.0, a[2] + (b[2] - a[2]) * t)
                    sc.heading = math.atan2(b[0] - a[0], b[2] - a[2])
                    sc.walked += step
                    step = 0.0
                else:
                    step -= max(0.0, seg - done)
                    sc.route_index += 1
                    sc.char_pos = b
            if sc.route_index >= len(sc.route) - 1:
                sc.route = []
        if was_moving and not sc.route:
            loop = sc.fp.slots[sc.fp.SLOT_RUN]['frames'] / 30.0
            sc.blend_from = ((sc.anim_clock % loop) / loop * sc.fp.frames, sc.fp.SLOT_RUN)
            sc.blend_t = 0.0
            sc.idle_frame = 0.0
        elif not was_moving and sc.route:
            sc.blend_from = (sc.idle_frame, sc.fp.SLOT_IDLE)
            sc.blend_t = 0.0
        if not sc.route and sc.blend_t >= 1.0:
            sc.idle_frame = (sc.idle_frame + 30.0 * dt) % sc.fp.slots[sc.fp.SLOT_IDLE]['frames']

        self.render()
        self.root.after(1, self.tick)

    # ---------------- drawing
    def render(self):
        t0 = time.time()
        sc = self.scene
        travelling = bool(sc.route)

        target = (sc.char_pos[0], 1.05, sc.char_pos[2])
        cam = Cam(target, s1.DIST, s1.PITCH_DEG, math.pi, self.vw, self.vh)
        sc.cam = cam

        # ---- gather triangles: ground quads first, then the character
        xy = []
        zz = []
        uv = []
        col = []
        nrm = []
        idx = []

        def add_tri(p0, p1, p2, c, u0=(0.0, 0.0), u1=(0.0, 0.0), u2=(0.0, 0.0),
                    n0=(0.0, 1.0, 0.0), n1=(0.0, 1.0, 0.0), n2=(0.0, 1.0, 0.0)):
            base = len(xy) // 2
            for p, u, nn in ((p0, u0, n0), (p1, u1, n1), (p2, u2, n2)):
                xy.extend((p[0], p[1]))
                zz.append(p[2])
                uv.extend(u)
                col.extend(c)
                nrm.extend(nn)
            idx.extend((base, base + 1, base + 2))

        far = CELL_RANGE + 3
        cx0 = int(sc.char_pos[0] // CELL)
        cz0 = int(sc.char_pos[2] // CELL)
        quads = []
        for i in range(cx0 - far, cx0 + far + 1):
            for j in range(cz0 - far, cz0 + far + 1):
                pts = [(i * CELL, 0.0, j * CELL), ((i + 1) * CELL, 0.0, j * CELL),
                       ((i + 1) * CELL, 0.0, (j + 1) * CELL), (i * CELL, 0.0, (j + 1) * CELL)]
                pr = [cam.project(p) for p in pts]
                if any(p is None for p in pr):
                    continue
                depth = sum(p[2] for p in pr) * 0.25
                quads.append((depth, pr, i, j))
        quads.sort(key=lambda q: -q[0])
        # Ground batch. Sampled from the game texture rather than a flat colour: uv is
        # world xz divided by the tile size, so the slate moss pattern repeats across
        # the plate the way a terrain material would, and the normal is straight up so
        # the shading term is constant across a flat floor.
        gxy = []; gzz = []; guv = []; gnrm = []; gidx = []
        TILE = 24.0                           # world units per texture repeat

        def add_ground(p0, p1, p2, w0, w1, w2):
            b = len(gxy) // 2
            for p_, w_ in ((p0, w0), (p1, w1), (p2, w2)):
                gxy.extend((p_[0], p_[1]))
                gzz.append(p_[2])
                # Continuous world uv, no modulo here. The kernel wraps with
                # `% tex_w`, so a modulo at this level would make every cell sample the
                # same texel and the whole plate would come out one colour, which is
                # exactly what happened on the first attempt.
                guv.extend((w_[0] / TILE, w_[2] / TILE))
                gnrm.extend((0.0, 1.0, 0.0))
            gidx.extend((b, b + 1, b + 2))

        for depth, pr, gi, gj in quads:
            w0 = (gi * CELL, 0.0, gj * CELL)
            w1 = ((gi + 1) * CELL, 0.0, gj * CELL)
            w2 = ((gi + 1) * CELL, 0.0, (gj + 1) * CELL)
            w3 = (gi * CELL, 0.0, (gj + 1) * CELL)
            add_ground((pr[0][0], pr[0][1], pr[0][2]), (pr[1][0], pr[1][1], pr[1][2]),
                       (pr[2][0], pr[2][1], pr[2][2]), w0, w1, w2)
            add_ground((pr[0][0], pr[0][1], pr[0][2]), (pr[2][0], pr[2][1], pr[2][2]),
                       (pr[3][0], pr[3][1], pr[3][2]), w0, w2, w3)

        ground_tris = len(idx) // 3

        # character: pose selection mirrors the action queue, then transform
        loop = sc.fp.slots[sc.fp.SLOT_RUN]['frames'] / 30.0
        frame_f = ((sc.anim_clock % loop) / loop * sc.fp.frames) if travelling else 0.0
        cur_slot = sc.fp.SLOT_RUN if travelling else sc.fp.SLOT_IDLE
        cur_frame = frame_f if travelling else sc.idle_frame

        def pose_at(f, slot):
            info = sc.fp.slots[slot]
            return sc.pose_flat[slot][int(f) % info['frames']]

        pose_arr = pose_at(cur_frame, cur_slot)
        if sc.blend_from is not None and sc.blend_t < 1.0:
            pf, ps = sc.blend_from
            a = pose_at(pf, ps)
            b = pose_arr
            n = len(a)
            mixed = (ctypes.c_float * n)()
            t = sc.blend_t
            for i in range(n):
                mixed[i] = a[i] + (b[i] - a[i]) * t
            pose_arr = mixed

        # place: rotate about the heading, lift so the lowest vertex sits on the floor
        ca, sa = math.cos(sc.heading), math.sin(sc.heading)
        n = len(pose_arr) // 3
        miny = 1e9
        wx = [0.0] * n
        wy = [0.0] * n
        wz = [0.0] * n
        for i in range(n):
            x = pose_arr[i * 3 + 0]
            y = pose_arr[i * 3 + 1]
            z = pose_arr[i * 3 + 2]
            wx[i] = sc.char_pos[0] + x * ca + z * sa
            wy[i] = y
            wz[i] = sc.char_pos[2] - x * sa + z * ca
            if y < miny:
                miny = y
        proj = []
        for i in range(n):
            proj.append(cam.project((wx[i], wy[i] - miny, wz[i])))

        tris = sc.tris
        for t in range(0, len(tris), 3):
            a_i, b_i, c_i = tris[t], tris[t + 1], tris[t + 2]
            pa, pb, pc = proj[a_i], proj[b_i], proj[c_i]
            if not (pa and pb and pc):
                continue
            add_tri((pa[0], pa[1], pa[2]), (pb[0], pb[1], pb[2]), (pc[0], pc[1], pc[2]),
                    (255, 255, 255), sc.uv[a_i], sc.uv[b_i], sc.uv[c_i],
                    sc.fp.poser.vnrm[a_i], sc.fp.poser.vnrm[b_i], sc.fp.poser.vnrm[c_i])

        # ---- two textured passes sharing one depth buffer
        #
        # Ground and character use different textures, so they cannot share a single
        # call. The first pass clears depth, the second keeps it, which makes the
        # character depth test against the floor instead of being drawn over it or
        # hidden behind it.
        raw = self.frame_buf
        ctypes.memset(raw, 10, self.vw * self.vh * 3)
        covered = 0

        def pass_tex(xs, zs, uvs, nrms, ids, texbuf, tw, th, clear):
            n = len(ids) // 3
            if n == 0:
                return 0
            # numpy rather than (ctype*n)(*list). Building a ctypes array from a Python
            # list copies element by element, which cost about 58 ms of a 105 ms frame
            # at 2560x1440 while the rasteriser itself only took 47 ms. asarray hands
            # over a buffer instead of iterating.
            ax = np.asarray(xs, dtype=np.float32).ctypes.data_as(F32P)
            az_ = np.asarray(zs, dtype=np.float32).ctypes.data_as(F32P)
            au = np.asarray(uvs, dtype=np.float32).ctypes.data_as(F32P)
            an = np.asarray(nrms, dtype=np.float32).ctypes.data_as(F32P)
            ai = np.asarray(ids, dtype=np.uint32).ctypes.data_as(U32P)
            return self.k.dll.raster_frame_tex(self.vw, self.vh, ax, az_, au, an, ai, n,
                                               texbuf, tw, th, raw, 1 if clear else 0)

        covered += pass_tex(gxy, gzz, guv, gnrm, gidx,
                            self.ground_buf, self.ground_w, self.ground_h, True)
        covered += pass_tex(xy, zz, uv, nrm, idx,
                            self.char_buf, self.char_w, self.char_h, False)

        img = Image.frombuffer('RGB', (self.vw, self.vh), raw, 'raw', 'RGB', 0, 1)
        # overlays stay in PIL: they are vector work, a few hundred triangles at most
        from PIL import ImageDraw
        dr = ImageDraw.Draw(img)
        for i in range(cx0 - far, cx0 + far + 2):
            a = cam.project((i * CELL, 0.01, (cz0 - far) * CELL))
            b = cam.project((i * CELL, 0.01, (cz0 + far + 1) * CELL))
            if a and b:
                dr.line([a[:2], b[:2]], fill=(84, 112, 96))
        for j in range(cz0 - far, cz0 + far + 2):
            a = cam.project(((cx0 - far) * CELL, 0.01, j * CELL))
            b = cam.project(((cx0 + far + 1) * CELL, 0.01, j * CELL))
            if a and b:
                dr.line([a[:2], b[:2]], fill=(84, 112, 96))
        for box in BOXES:
            corners = [(box.cx - box.half_x, box.cz - box.half_z),
                       (box.cx + box.half_x, box.cz - box.half_z),
                       (box.cx + box.half_x, box.cz + box.half_z),
                       (box.cx - box.half_x, box.cz + box.half_z)]
            pr = [cam.project((c[0] * CELL, 0.05, c[1] * CELL)) for c in corners]
            if all(pr):
                dr.polygon([p[:2] for p in pr], outline=(200, 70, 70))
        if sc.route:
            pr = [cam.project(p) for p in sc.route[sc.route_index:]]
            pr = [p[:2] for p in pr if p]
            if len(pr) > 1:
                dr.line(pr, fill=(255, 200, 60), width=3)
        if sc.last_click:
            p = cam.project((sc.last_click[0], 0.04, sc.last_click[2]))
            if p:
                dr.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], outline=(120, 220, 255), width=3)

        dr.text((10, 8), 'cell %.1f | run %.4f u/s | %s | %d px'
                % (CELL, RUN_SPEED,
                   'path: Recast+Detour' if sc.using_detour else 'path: A* fallback', covered),
                fill=(190, 210, 195))
        dr.text((10, 26), 'pos (%.2f, %.2f)  heading %.2f  anim %.1f/%d  %s'
                % (sc.char_pos[0], sc.char_pos[2], sc.heading, cur_frame % sc.fp.frames,
                   sc.fp.frames, 'walking' if travelling else 'idle'), fill=(228, 228, 228))
        # info and perf lines, painted on the surface because there is no side panel
        yy = self.vh - 78
        for line in self.info.get().split('\n'):
            if line.strip():
                dr.text((10, yy), line, fill=(210, 220, 205)); yy += 16
        if self.perf.get():
            p1, _, p2 = self.perf.get().partition('\n')
            dr.text((10, self.vh - 22), '%s  %s' % (p1, p2), fill=(160, 185, 170))
        dr.text((10, self.vh - 40), 'left click to walk | hold and drag to steer | Esc toggles full screen',
                fill=(150, 170, 155))

        # Reuse the canvas image item instead of deleting and recreating it every frame.
        # delete('all') plus create_image measured about 6 ms per call, five calls a
        # frame, so roughly 30 ms of a 83 ms frame went on tearing down and rebuilding
        # one item. itemconfig swaps the image in place.
        self.tk_img = ImageTk.PhotoImage(img)
        if self._item is None:
            self._item = self.canvas.create_image(0, 0, anchor='nw', image=self.tk_img)
        else:
            self.canvas.itemconfig(self._item, image=self.tk_img)

        now = time.time()
        self.ms = (now - t0) * 1000.0
        self._n += 1
        if now - self._last > 0.5:
            self.fps = self._n / (now - self._last)
            self._last = now
            self._n = 0
            self.perf.set('render %.1f ms\n%.0f fps' % (self.ms, self.fps))


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()
