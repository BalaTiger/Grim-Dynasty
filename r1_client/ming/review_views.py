"""Blender background review of the existing wardrobe at two measured display sizes.

From r1_client use blender -b ming/行装.blend --python-exit-code 1 -P ming/review_views.py
Append -- --trim for rear, chest and shared equipment inspection, -- --loadout
for the group alone or -- --face for face and profile. -- --courier --wrap
shows the courier's opposite temple and knot. Add --courier after the
separator to update only the light outfit. Only the in-memory scene changes.
No game process or save needed.
"""
import json
import math
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


HERE = Path(__file__).resolve().parent
OUT = HERE / 'preview' / 'late_ming' / 'views'
scene = bpy.context.scene


def idle_matrices():
    """Read frame zero of the client's idle clip. R1 is Y up, Blender is Z up."""
    with (HERE.parent / 'assets/derived/char_anim.bin').open('rb') as anim:
        bones, _, clips = struct.unpack('<III', anim.read(12))
        if clips < 2 or bones != 56:
            raise ValueError('Unexpected char_anim.bin skeleton or clips')
        _, steps = struct.unpack('<II', anim.read(8))
        anim.seek(64 * bones * steps, 1)
        _, count = struct.unpack('<II', anim.read(8))
        if not count:
            raise ValueError('Empty idle animation')
        convert = Matrix.Rotation(math.pi / 2, 4, 'X')
        return [convert @ Matrix(list(struct.iter_unpack('<4f', anim.read(64)))) @ convert.transposed()
                for _ in range(bones)]


def pose_displays():
    # Use the same four largest bone weights as the real-time exporter.
    indices = json.loads(scene['r1_indices'])
    transforms = idle_matrices()
    displays = []
    for group in ('01 · 夜行', '02 · 戍边', '03 · 司天'):
        collection = bpy.data.collections[group]
        if '--courier' in sys.argv and displays:
            collection.hide_render = True
            continue
        displays.append(collection)
        for obj in collection.objects:
            if obj.type != 'MESH':
                continue
            obj.modifiers.clear()
            offset = obj.location.copy() - Vector((2.24*(len(displays)-1), 0, 0))
            obj.location = (0, 0, 0)
            if obj.data.users > 1:
                obj.data = obj.data.copy()
            bones = [transforms[indices[g.name]] for g in obj.vertex_groups]
            for v in obj.data.vertices:
                weights = sorted(((g.weight, g.group) for g in v.groups if g.weight > 0),
                                 reverse=True)[:4]
                total = sum(w for w, _ in weights)
                v.co = sum(((bones[i] @ (v.co+offset)) * (w / total) for w, i in weights), Vector())
            obj.data.update()
        # Place the pose on the floor without changing the camera to fit it.
        floor = min(v.co.z for obj in collection.objects if obj.get('slot') == 'Feet'
                    for v in obj.data.vertices)
        for obj in collection.objects:
            if obj.type == 'MESH':
                obj.location.z = -floor
    return displays


def aim(obj, eye, target):
    obj.location = eye
    obj.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()


def softbox(position, color, diameter):
    light = bpy.data.lights.new('柔光', 'AREA')
    light.shape = 'DISK'
    light.size = diameter
    obj = bpy.data.objects.new(light.name, light)
    scene.collection.objects.link(obj)
    aim(obj, position, (0, 0, 1.85))
    light.color = color
    return light


def camera(view, menu):
    # Use a 512 x 760 crop starting at (1024, 516) of the 2560 x 1440 view.
    # The shifted principal point preserves full-screen perspective and framing.
    cam = view.data
    cam.sensor_fit = 'VERTICAL'
    if menu:
        def relative(p):
            x, y, z = Vector(p) - Vector((94, 18.9, 107.2))
            return Matrix.Rotation(math.radians(-75), 3, 'Z') @ Vector((x, -z, y)) / 1.45

        aim(view, relative((100.5, 24, 110.8)), relative((50, 9, 82)))
        cam.lens = cam.sensor_height * (1440 / 760) / (2 * math.tan(math.radians(30)))
        cam.shift_y = (720 - 516 - 380) / 760
        width, height = 512, 760
    else:
        # Assume targetOffset is relative to targetPoint. The preview yaw is set
        # to face front for this test, independently of the menu yaw.
        aim(view, (0, -11.5, 3), (0, 0, 1.4))
        cam.lens = cam.sensor_height / (2 * math.tan(math.radians(7)))
        cam.shift_y = 0
        width, height = 177, 273
    scene.render.resolution_x, scene.render.resolution_y = width, height


def measure(view, group):
    """Estimate visible eye area with a 4x4 grid of rays per output pixel."""
    bpy.context.view_layer.update()
    width, height = scene.render.resolution_x, scene.render.resolution_y
    projection = view.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=width, y=height)
    transform = projection @ view.matrix_world.inverted()
    inverse = transform.inverted()

    def project(p):
        q = transform @ p.to_4d()
        return (1 + q.x / q.w) * width / 2, (1 - q.y / q.w) * height / 2

    eyes = {'眼白', '虹膜', '瞳仁', '泪阜'}
    points, faces, kinds, eye_vertices = [], [], [], set()
    for obj in group.objects:
        if obj.type != 'MESH':
            continue
        base = len(points)
        points.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        mats = [m.name for m in obj.data.materials]
        for poly in obj.data.polygons:
            kind = mats[poly.material_index]
            indices = tuple(base + i for i in poly.vertices)
            kinds.append(kind)
            faces.append(indices)
            if kind in eyes:
                eye_vertices.update(indices)

    pixels = [project(p) for p in points]
    xs, ys = zip(*pixels)
    a, b = zip(*(pixels[i] for i in eye_vertices))
    tree = BVHTree.FromPolygons(points, faces)
    visible = [[], []]
    mid = (min(a) + max(a))/2
    for j in range(math.floor(min(b)*4), math.ceil(max(b)*4)):
        for i in range(math.floor(min(a)*4), math.ceil(max(a)*4)):
            x, y = (i+.5)/4, (j+.5)/4
            q = inverse @ Vector((2*x/width-1, 1-2*y/height, 0, 1))
            ray = q.to_3d() / q.w - view.location
            hit = tree.ray_cast(view.location, ray.normalized())[2]
            if 0 <= x < width and 0 <= y < height and hit is not None and kinds[hit] in eyes:
                visible[x >= mid].append(y)
    return dict(size=[width, height], bounds=[round(t, 2) for t in (min(xs), min(ys), max(xs), max(ys))],
                eyes_area_px2=sum(map(len, visible))/16,
                each_eye_span_y_px=[max(e) - min(e) + .25 if e else 0 for e in visible],
                eye_center_px=[round(mid, 2), round((min(b) + max(b))/2, 2)])


def trim_views(view, displays, lights):
    """Supplement the two full-body views with fixed wardrobe inspection angles."""
    view.data.shift_y = 0
    view.data.sensor_fit = 'VERTICAL'
    for name, eye, target, span, powers in (
            ('侧后', (-3.85, 5.6, 2.7), (-.11, .17, 1.52), 2.35, (175, 230, 85, 40, 275)),
            ('衣襟', (-1.35, -6.1, 2.41), (0, 0, 1.57), 1.47, (120, 330, 270, 48, 0))):
        for light, power in zip(lights, powers):
            light.energy = power
        aim(view, eye, target)
        view.data.lens = view.data.sensor_height * (Vector(eye)-Vector(target)).length / span
        scene.render.resolution_x, scene.render.resolution_y = 768, 976
        for group in displays:
            for other in displays:
                other.hide_render = other != group
            scene.render.filepath = str(OUT / (name + '-' + group.name.split()[-1] + '.png'))
            bpy.ops.render.render(write_still=True)


def loadout_view(view, displays, lights):
    """Same-scale rear silhouettes with the entire right-hand weapon in view."""
    for light, power in zip(lights, (205, 250, 120, 55, 305)):
        light.energy = power
    aim(view, (-5.4, 6.1, 2.48), (0, 0, 1.34))
    view.data.type = 'ORTHO'
    view.data.sensor_fit = 'HORIZONTAL'
    view.data.ortho_scale = 6.87
    right = view.rotation_euler.to_matrix() @ Vector((1, 0, 0))
    for i, group in enumerate(displays):
        group.hide_render = False
        for obj in group.objects:
            if obj.type == 'MESH':
                obj.location += right * (2.26*(i-1)-.42)
    scene.render.resolution_x, scene.render.resolution_y = 2100, 884
    scene.render.filepath = str(OUT / '三装-持刀与文书.png')
    bpy.ops.render.render(write_still=True)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    displays = pose_displays()
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 192
    scene.cycles.adaptive_threshold = .012
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.cycles.filter_width = 1.1
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.world = bpy.data.worlds.new('底色')
    if not scene.world.node_tree:
        scene.world.use_nodes = True
    background = next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND')
    background.inputs[0].default_value = (.009, .014, .022, 1)
    scene.view_settings.view_transform = 'AgX'
    view = bpy.data.objects.new('审片', bpy.data.cameras.new('审片'))
    scene.collection.objects.link(view)
    scene.camera = view
    warm = softbox((-3.1, -1.8, 2.05), (1, .42, .17), 2.3)
    cool = softbox((2.2, 1.4, 3.8), (.32, .58, 1), 2.5)
    key = softbox((1.35, -3.8, 4.35), (1, .93, .82), 3.1)
    fill = softbox((0, -3, 1.25), (.62, .78, 1), 3.5)
    if '--wrap' in sys.argv:
        # Reverse angle for the roots, the two converging ends and the knot.
        for other in displays[1:]:
            other.hide_render = True
        scene.cycles.samples = 64
        scene.render.resolution_x, scene.render.resolution_y = 960, 800
        rear = softbox((-.3, 3.4, 3.1), (1., .83, .69), 2.6)
        for light, power in zip((warm, cool, key, fill, rear), (112, 196, 233, 36, 180)):
            light.energy = power
        view.data.sensor_fit = 'VERTICAL'
        for label, eye in [('扎巾侧面', (-2.12, -.44, 2.43)), ('扎巾系结', (-1.28, 2.18, 2.6))]:
            target = (0, .074, 2.397)
            aim(view, eye, target)
            view.data.lens = view.data.sensor_height * (Vector(eye)-Vector(target)).length / .406
            scene.render.filepath = str(OUT / (label + '.png'))
            bpy.ops.render.render(write_still=True)
        return
    if '--face' in sys.argv:
        # Fixed eye-height lens, with enough raking light to judge the
        # alar fold and the break between the two lips in either build.
        scene.cycles.samples = 72
        scene.render.resolution_x, scene.render.resolution_y = 720, 800
        for light, power in zip((warm, cool, key, fill), (95, 275, 242, 39)):
            light.energy = power
        view.data.sensor_fit = 'VERTICAL'
        target = (0, -.04, 2.36)
        for label, eye in [('面部', (-.43, -2.15, 2.38)), ('侧脸', (1.87, -1.01, 2.32))]:
            aim(view, eye, target)
            view.data.lens = view.data.sensor_height * (Vector(eye)-Vector(target)).length / .46
            for group in displays:
                for other in displays:
                    other.hide_render = other != group
                scene.render.filepath = str(OUT / (label+'-'+group.name.split()[-1]+'.png'))
                bpy.ops.render.render(write_still=True)
        return
    if '--trim' in sys.argv or '--loadout' in sys.argv:
        scene.cycles.samples = 64
        rear = softbox((-.3, 3.4, 3.1), (1., .83, .69), 2.6)
        if '--trim' in sys.argv:
            trim_views(view, displays, (warm, cool, key, fill, rear))
        if len(displays) == 3:
            loadout_view(view, displays, (warm, cool, key, fill, rear))
        return
    report = {}
    for menu, powers in [(True, (480, 780, 118, 42)), (False, (0, 115, 510, 85))]:
        camera(view, menu)
        for light, power in zip((warm, cool, key, fill), powers):
            light.energy = power
        for group in displays:
            for other in displays:
                other.hide_render = other != group
            label = ('选角' if menu else '背包') + '-' + group.name.split()[-1]
            report[label] = measure(view, group)
            scene.render.filepath = str(OUT / (label + '.png'))
            bpy.ops.render.render(write_still=True)
    path = OUT / 'projection.json'
    if '--courier' in sys.argv and path.exists():
        report = json.loads(path.read_text(encoding='utf8')) | report
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
