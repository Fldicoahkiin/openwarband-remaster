"""Renders a finished prop from its GLB and the pictures in materials/, in the same light for everybody.
把做好的物体渲染出来：读它的 GLB 和 materials/ 里的贴图，所有人用一样的光。

    blender -b --python-exit-code 1 -P tools/render.py -- bucket_b [--fast]

Writes props/<mesh>/preview.webp, four views that go into the pull request, and larger ones into renders/<mesh>/:
front, back, side (next to a person of 1.75 m), near, and lods with all levels next to each other.
写出 props/<网格>/preview.webp（四个角度，随 PR 提交），大图在 renders/<网格>/：front 正面，back 背面，side 侧面（旁边有 1.75 米的人），
near 近看，lods 各级细节并排。--fast 画得粗一点，改的时候用。

If refs/<mesh>.obj is there, original_front and original_side show the original from the same places. Keep them to yourself.
有 refs/<网格>.obj 时，original_front 和 original_side 是原版在同样位置的样子。只留给自己看，不要发布。"""

import argparse
import math
import pathlib
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import HOME, LEVELS, NAME, inside, material_name, plain as words, stop

SIDE = 900


def picture(material, kind):
    """The full size if it is on this computer, otherwise what is in the repository."""
    for place, end in (("originals", "png"), ("materials", "webp"), ("materials", "png")):
        path = inside(HOME / place / material / f"{kind}.{end}", HOME / place)
        if path.exists(): return bpy.data.images.load(str(path), check_existing=True)


def paint(material):
    """Gives a material that only has a name its pictures."""
    name = material_name(material.name)
    if not name or not inside(HOME / "materials" / name, HOME / "materials").is_dir():
        stop(f"The material {words(material.name, 60)!r} is unknown. It has to be materials/<name>, with a folder of that name.", f"不认识材质 {words(material.name, 60)!r}。名字要写成 materials/<名字>，并有同名文件夹。")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    shader, out = nodes.new("ShaderNodeBsdfPrincipled"), nodes.new("ShaderNodeOutputMaterial")
    # The game does not draw the back of a face, so faces that point the wrong way are holes here too.
    side, hole, both = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeMixShader")
    links.new(side.outputs["Backfacing"], both.inputs[0])
    links.new(shader.outputs[0], both.inputs[1])
    links.new(hole.outputs[0], both.inputs[2])
    links.new(both.outputs[0], out.inputs[0])

    def load(kind):
        image = picture(name, kind)
        if not image: return None
        node = nodes.new("ShaderNodeTexImage")
        node.image = image
        image.colorspace_settings.name = "sRGB" if kind in ("color", "emission") else "Non-Color"
        return node

    color, normal, orm, emission = map(load, ("color", "normal", "orm", "emission"))
    links.new(color.outputs[0], shader.inputs["Base Color"])
    if color.image.channels == 4 and color.image.depth in (32, 64): links.new(color.outputs[1], shader.inputs["Alpha"])
    if normal:
        slope = nodes.new("ShaderNodeNormalMap")
        links.new(normal.outputs[0], slope.inputs["Color"])
        links.new(slope.outputs[0], shader.inputs["Normal"])
    if orm:
        split = nodes.new("ShaderNodeSeparateColor")
        links.new(orm.outputs[0], split.inputs[0])
        links.new(split.outputs[1], shader.inputs["Roughness"])
        links.new(split.outputs[2], shader.inputs["Metallic"])
    if emission:
        links.new(emission.outputs[0], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 1


def plain(name, color, rough=0.9):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (*color, 1), rough
    return material


def stage(scene, reach, floor):
    """A grey floor under a soft sky, with one warm light from the front left."""
    world = scene.world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    back = nodes["Background"]
    sky = pathlib.Path(bpy.utils.system_resource("DATAFILES", path="studiolights/world") or "") / "courtyard.exr"
    if sky.exists():
        image = nodes.new("ShaderNodeTexEnvironment")
        image.image = bpy.data.images.load(str(sky))
        links.new(image.outputs[0], back.inputs[0])
        back.inputs[1].default_value = 0.55
        # The sky lights the object and is mirrored in it, but the camera sees plain grey behind it.
        seen, behind, both = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeMixShader")
        behind.inputs[0].default_value = (0.30, 0.30, 0.32, 1)
        links.new(seen.outputs["Is Camera Ray"], both.inputs[0])
        links.new(back.outputs[0], both.inputs[1])
        links.new(behind.outputs[0], both.inputs[2])
        links.new(both.outputs[0], nodes["World Output"].inputs[0])
    else: back.inputs[0].default_value, back.inputs[1].default_value = (0.55, 0.62, 0.72, 1), 0.6
    for turn, power, warm, wide in (((52, 0, -38), 2.8, (1, 0.96, 0.90), 6), ((60, 0, 150), 0.9, (0.8, 0.88, 1), 25)):
        light = bpy.data.lights.new("light", "SUN")
        light.energy, light.color, light.angle = power, warm, math.radians(wide)
        lamp = bpy.data.objects.new("light", light)
        lamp.rotation_euler = [math.radians(v) for v in turn]
        scene.collection.objects.link(lamp)
    bpy.ops.mesh.primitive_plane_add(size=max(400, reach * 60), location=(0, 0, floor - 0.0005))
    bpy.context.object.data.materials.append(plain("floor", (0.20, 0.19, 0.18)))


def person(at, floor):
    """A figure of 1.75 m, to see how large the object is."""
    grey, pieces = plain("person", (0.32, 0.33, 0.35)), []
    for x, z, wide, high in ((0, 1.62, 0.085, 0.125), (0, 1.17, 0.19, 0.33), (-0.09, 0.43, 0.075, 0.44), (0.09, 0.43, 0.075, 0.44), (-0.25, 1.10, 0.05, 0.33), (0.25, 1.10, 0.05, 0.33)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=(at.x + x, at.y, floor + z))
        bpy.context.object.scale = wide, wide * 0.75, high
        bpy.ops.object.shade_smooth()
        bpy.context.object.data.materials.append(grey)
        pieces.append(bpy.context.object)
    return pieces


def shoot(scene, path, middle, reach, turn, height, near=1.0, lens=60):
    """Looks at the middle from `turn` degrees to the right of the front and `height` degrees above."""
    if not scene.camera:
        scene.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        scene.collection.objects.link(scene.camera)
    camera, a, b = scene.camera, math.radians(turn), math.radians(height)
    camera.data.lens, camera.data.clip_end, camera.data.clip_start = lens, 5000, 0.005
    far = reach / math.sin(math.atan(18 / lens)) * 1.06 * near
    camera.location = middle + Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b))) * far
    camera.rotation_euler = (middle - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def pixels(path):
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    out = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(out)
    return out.reshape(image.size[1], image.size[0], -1)[..., :3]


def main(name, fast):
    source = HOME / "props" / name / f"{name}.glb"
    if not source.exists(): stop(f"{source.relative_to(HOME)} is missing", f"缺少 {source.relative_to(HOME)}")
    folder = HOME / "renders" / name
    folder.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    levels = [bpy.data.objects[name + level] for level in LEVELS if name + level in bpy.data.objects]
    for material in {slot.material for piece in levels for slot in piece.material_slots if slot.material}: paint(material)
    corners = [levels[0].matrix_world @ Vector(c) for c in levels[0].bound_box]
    low, high = Vector(map(min, zip(*corners))), Vector(map(max, zip(*corners)))
    middle, reach = (low + high) / 2, (high - low).length / 2
    scene = bpy.context.scene
    stage(scene, reach, low.z)
    scene.render.engine = "CYCLES"
    try:
        settings = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            if kind not in {item[0] for item in settings.get_device_types(bpy.context)}: continue
            settings.compute_device_type = kind
            settings.refresh_devices()
            if any(device.type == kind for device in settings.devices):
                for device in settings.devices: device.use = True
                scene.cycles.device = "GPU"
                break
    except (KeyError, TypeError, ValueError): pass
    scene.cycles.samples, scene.cycles.use_denoising = 24 if fast else 96, True
    scene.render.resolution_x = scene.render.resolution_y = SIDE // 2 if fast else SIDE
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    for piece in levels[1:]: piece.hide_render = True
    views = {"front": (28, 16, 1.0), "back": (207, 32, 1.0), "side": (90, 6, 1.0), "near": (-24, 24, 0.42)}
    for view, (turn, height, near) in views.items():
        look, wide = middle.copy(), reach
        people = []
        if view == "side":
            people = person(Vector((middle.x, high.y + 0.45, 0)), low.z)
            if reach < 2:
                top = max(high.z - low.z, 1.8)
                look, wide = Vector((middle.x, (low.y + high.y + 0.7) / 2, low.z + top / 2)), max(top, high.y - low.y + 0.8) / 2
        if view == "near": look = Vector((middle.x, low.y * 0.4 + middle.y * 0.6, middle.z + (high.z - middle.z) * 0.45))
        shoot(scene, folder / f"{view}.png", look, wide, turn, height, near)
        for piece in people: bpy.data.objects.remove(piece)
    sheet = np.vstack([np.hstack([pixels(folder / f"{view}.png") for view in row]) for row in (("side", "near"), ("front", "back"))])
    image = bpy.data.images.new("preview", sheet.shape[1], sheet.shape[0])
    image.pixels.foreach_set(np.dstack([sheet, np.ones(sheet.shape[:2], np.float32)]).astype(np.float32).ravel())
    image.update()
    out, image.file_format = HOME / "props" / name / "preview.webp", "WEBP"
    image.save(filepath=str(out), quality=82)
    reference = HOME / "refs" / f"{name}.obj"
    if reference.exists():
        bpy.ops.wm.obj_import(filepath=str(reference))
        old, clay = list(bpy.context.selected_objects), plain("clay", (0.4, 0.38, 0.35))
        for piece in old:
            piece.data.materials.clear()
            piece.data.materials.append(clay)
        levels[0].hide_render = True
        for view in ("front", "side"): shoot(scene, folder / f"original_{view}.png", middle, reach, *views[view])
        for piece in old: bpy.data.objects.remove(piece)
    # Levels of detail, from the full one on the left to the coarsest on the right.
    step = (high.x - low.x) + reach * 0.35
    for number, piece in enumerate(levels):
        piece.hide_render = False
        piece.location.x += step * number
    scene.render.resolution_x, scene.render.resolution_y = (SIDE, SIDE // 3) if fast else (SIDE * 2, SIDE * 2 // 3)
    width = step * (len(levels) - 1)
    shoot(scene, folder / "lods.png", middle + Vector((width / 2, 0, 0)), (width / 2 + reach), 0, 14)
    print(f"{out.relative_to(HOME)}, renders/{name}/")


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("mesh")
    options.add_argument("--fast", action="store_true")
    options = options.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not NAME.fullmatch(options.mesh): stop("Give the name of a mesh, such as barrel.", "要写网格名，例如 barrel。")
    main(options.mesh, options.fast)
