"""Helpers for scripts that run inside Blender: shapes with UVs in metres, and an export that fits this repository.

    blender -b --python-exit-code 1 -P props/barrel/make.py

Lengths are metres. The front of an object is -Y, and Z is up. See props/barrel/make.py for a complete example."""

import math
import pathlib
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import HOME, LEVELS, box as bounds, budget, categories, stop, table, BUDGETS


def details(material):
    """What materials/<name>/material.toml says."""
    path = HOME / "materials" / material / "material.toml"
    if not path.exists(): stop(f"There is no materials/{material}/", f"没有 materials/{material}/")
    return tomllib.loads(path.read_text(encoding="utf-8"))


def board(material, index):
    """Left and right edge in metres of one board of a wood material, and where it begins along the grain."""
    boards = details(material)["boards"]
    return boards[index % len(boards)]


def slot(material):
    """A Blender material that only has a name. The pictures stay in materials/<name>/."""
    details(material)
    name = f"materials/{material}"
    if name in bpy.data.materials: return bpy.data.materials[name]
    out = bpy.data.materials.new(name)
    out.use_nodes = out.use_backface_culling = True
    shader = out.node_tree.nodes["Principled BSDF"]
    for value, number in (("Base Color", (1, 1, 1, 1)), ("Metallic", 1), ("Roughness", 1)): shader.inputs[value].default_value = number
    return out


def mesh(name, points, faces, material, uvs, sharp=40):
    """A piece from points and faces. `uvs` has one list for each face, with (across, along) in metres for each corner:
    how far to the right, and how far down the picture. Edges steeper than `sharp` degrees stay sharp."""
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(map(float, p)) for p in points], [], [tuple(f) for f in faces])
    metres = details(material).get("metres", 1.0)
    layer = data.uv_layers.new(name="UVMap").data
    for polygon, corners in zip(data.polygons, uvs):
        for loop, (across, along) in zip(polygon.loop_indices, corners): layer[loop].uv = across / metres, 1 - along / metres
    data.materials.append(slot(material))
    for polygon in data.polygons: polygon.use_smooth = True
    data.set_sharp_from_angle(angle=math.radians(sharp))
    piece = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(piece)
    return piece


def grid(name, rows, material, uvs, closed=False, sharp=40):
    """A piece from rows of points, like a net. Seen from its front, rows go up and points go to the right.
    `uvs` has (across, along) for every point. `closed` joins the last point of each row to the first."""
    wide = len(rows[0])
    points = [p for row in rows for p in row]
    flat = [uv for row in uvs for uv in row]
    faces, corners = [], []
    for r in range(len(rows) - 1):
        for c in range(wide if closed else wide - 1):
            d = (c + 1) % wide
            faces.append((r * wide + c, r * wide + d, r * wide + wide + d, r * wide + wide + c))
            step = len(uvs[r]) // wide
            corners.append([flat[i] for i in faces[-1]] if not closed else [uvs[r][c], uvs[r][c + 1], uvs[r + 1][c + 1], uvs[r + 1][c]])
    return mesh(name, points, faces, material, corners, sharp)


def box(name, low, high, material, bevel=0.0, along=None, turn=None, index=0, start=0.0):
    """A block between two corners, with rounded edges if `bevel` is above 0. The grain follows its longest side, or the
    axis `along` ("x", "y" or "z"). `turn` is a mathutils Matrix that moves it into place afterwards."""
    low, high = Vector(low), Vector(high)
    points = [(x, y, z) for z in (low.z, high.z) for y in (low.y, high.y) for x in (low.x, high.x)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    piece = mesh(name, points, faces, material, [[(0, 0)] * 4] * 6)
    if bevel: round_edges(piece, bevel)
    wrap(piece, material, along, index, start)
    if turn: piece.data.transform(turn)
    return piece


def round_edges(piece, width, segments=2, angle=30):
    """Rounds every edge steeper than `angle` degrees, and keeps flat sides flat."""
    bevel = piece.modifiers.new("bevel", "BEVEL")
    bevel.width, bevel.segments, bevel.limit_method, bevel.angle_limit = width, segments, "ANGLE", math.radians(angle)
    bevel.harden_normals = False
    piece.modifiers.new("normals", "WEIGHTED_NORMAL").keep_sharp = True
    apply(piece)
    for polygon in piece.data.polygons: polygon.use_smooth = True


def apply(piece):
    """Turns the modifiers of a piece into real triangles."""
    data = bpy.data.meshes.new_from_object(piece.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    piece.modifiers.clear()
    piece.data = data


def wrap(piece, material, along=None, index=0, start=0.0):
    """Flat UVs in true size for every face, with the grain along the longest side or the axis `along`. If the material
    has boards, the piece is cut from board number `index`, `start` metres after its beginning."""
    data, metres = piece.data, details(material).get("metres", 1.0)
    points = np.array([v.co for v in data.vertices])
    low, size = points.min(0), np.ptp(points, 0)
    grain = "xyz".index(along) if along else int(size.argmax())
    left, right, end = board(material, index) if "boards" in details(material) else (0.0, 0.0, 0.0)
    layer = data.uv_layers.active.data
    for polygon in data.polygons:
        facing = [abs(v) for v in polygon.normal]
        others = [axis for axis in range(3) if axis != grain]
        if facing[grain] > 0.7: across, down = others
        else: across, down = min(others, key=lambda axis: facing[axis]), grain
        middle = max((left + right - size[across]) / 2, left + 0.012) if right else 0.0
        for loop in polygon.loop_indices:
            at = points[data.loops[loop].vertex_index] - low
            layer[loop].uv = (middle + at[across]) / metres, 1 - (end + start + 0.06 * bool(right) + at[down]) / metres


def sweep(name, path, outline, material, closed=False, scale=None, sharp=40, turn_uv=False, index=0):
    """Pulls an outline along a path: ropes, handles, bands, legs. `outline` is a list of (sideways, up) in metres, counter-
    clockwise. `scale` gives a factor for each point of the path. Open ends are closed with a flat cap."""
    path = [Vector(p) for p in path]
    count = len(path)
    ahead = [(path[(i + 1) % count] - path[i - 1] if closed or 0 < i < count - 1 else path[min(i + 1, count - 1)] - path[max(i - 1, 0)]).normalized() for i in range(count)]
    up = Vector((0, 0, 1)) if abs(ahead[0].z) < 0.9 else Vector((0, -1, 0))
    side = ahead[0].cross(up).normalized()
    rows, far, left = [], [0.0], board(material, index)[0] + 0.02 if "boards" in details(material) else 0.0
    for i in range(count):
        if i:
            side = (ahead[i - 1].rotation_difference(ahead[i]) @ side).normalized()
            far.append(far[-1] + (path[i] - path[i - 1]).length)
        lift, factor = side.cross(ahead[i]), scale[i] if scale else 1
        rows.append([path[i] + side * x * factor + lift * y * factor for x, y in outline])
    ring = [0.0]
    for a, b in zip(outline, outline[1:] + outline[:1]): ring.append(ring[-1] + math.dist(a, b))
    if closed:
        rows.append(rows[0])
        far.append(far[-1] + (path[0] - path[-1]).length)
    points = [p for row in rows for p in row]
    n, faces, uvs = len(outline), [], []
    for r in range(len(rows) - 1):
        for c in range(n):
            d = (c + 1) % n
            faces.append((r * n + d, r * n + c, r * n + n + c, r * n + n + d))
            corners = [(ring[c + 1], far[r]), (ring[c], far[r]), (ring[c], far[r + 1]), (ring[c + 1], far[r + 1])]
            uvs.append([(left + a, b) if not turn_uv else (b, left + a) for a, b in corners])
    if not closed:
        for face in (tuple(range(n)), tuple(reversed(range((len(rows) - 1) * n, len(rows) * n)))):
            faces.append(face)
            uvs.append([(left + outline[i % n][0] + 0.05, outline[i % n][1] + 0.05) for i in face])
    return mesh(name, points, faces, material, uvs, sharp)


def join(pieces, name):
    """Makes one object of many. Corners in the same place are kept apart where materials or UVs differ."""
    for piece in pieces:
        if piece.modifiers: apply(piece)
        piece.data.transform(piece.matrix_world)
        piece.matrix_world = Matrix()
        if piece.data.users > 1: piece.data = piece.data.copy()
    with bpy.context.temp_override(active_object=pieces[0], object=pieces[0], selected_objects=pieces, selected_editable_objects=pieces): bpy.ops.object.join()
    pieces[0].name = name
    return pieces[0]


def triangles(piece):
    piece.data.calc_loop_triangles()
    return len(piece.data.loop_triangles)


def simplify(piece, most):
    """Takes out the triangles that change the shape least, until about `most` are left."""
    now = triangles(piece)
    if now > most:
        less = piece.modifiers.new("fewer", "DECIMATE")
        less.ratio, less.use_collapse_triangulate = most / now, True
        apply(piece)


def save(name, build, levels=3):
    """Calls build(0), build(1), … and writes props/<name>/<name>.glb. Each level should have about a third of the triangles
    of the one before. If build returns more than half, the rest is taken out by simplify."""
    folder = HOME / "props" / name
    bpy.ops.wm.read_factory_settings(use_empty=True)
    done, last = [], None
    for level in range(levels):
        piece = join(list(build(level)), name + LEVELS[level])
        if last and triangles(piece) > last * 0.5: simplify(piece, max(last // 3, 12))
        solid = piece.modifiers.new("triangles", "TRIANGULATE")
        solid.min_vertices = 4
        apply(piece)
        last = triangles(piece)
        piece.data.name = piece.name
        done.append(piece)
        print(f"{piece.name}: {last} triangles")
    export(folder / f"{name}.glb", done)


def export(path, pieces):
    """Writes finished objects into one GLB, for models that were made by hand as well."""
    for thing in bpy.context.scene.objects: thing.select_set(thing in pieces)
    options = dict(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=True, export_animations=False,
                   export_tangents=False, export_image_format="NONE", export_materials="EXPORT", export_extras=False, export_cameras=False,
                   export_lights=False, export_vertex_color="NONE")
    try:
        import io_scene_gltf2.io.exp.meshopt as meshopt
        # 12 bits, the usual setting, moves the corners of a house by a centimetre.
        meshopt.EXP_FILTER_BITS = 16
        options["export_meshopt_compression_enable"] = True
    except ImportError: print("This Blender cannot compress meshes with meshopt, so the file will be larger.")
    known = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{key: value for key, value in options.items() if key in known})
    print(f"{path.relative_to(HOME)}: {path.stat().st_size / 1000:.0f} kB")
