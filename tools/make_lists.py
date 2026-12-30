#!/usr/bin/env python3
"""Lists the props and textures of your own copy of Mount & Blade: Warband. Needs Python 3.11 and nothing else.
从你自己的《骑马与砍杀：战团》里列出场景物体和贴图。只需要 Python 3.11。

  python tools/make_lists.py --obj bucket_b spr_tavern_barrel
      Saves original meshes as refs/<mesh>.obj, to compare size, origin and outline in Blender. If a mesh has a
      collision body, it is saved as refs/<mesh>_body.obj. They stay on your computer: git ignores refs/.
      把原来的网格存成 refs/<网格>.obj，在 Blender 里对照大小、原点和轮廓。有碰撞体的另存 refs/<网格>_body.obj。
      只留在自己电脑上，git 会忽略 refs/。

  python tools/make_lists.py
      Writes lists/props.csv, textures.csv and scenes.csv again, and adds new rows to categories.csv.
      重新写出 lists/ 里的 props.csv、textures.csv、scenes.csv，并给 categories.csv 补上新的行。

  --game "C:/Games/MountBlade Warband"   The game folder. Found in Steam or in OPENWARBAND_GAME if left out.
                                         游戏文件夹。不写就从 Steam 和环境变量 OPENWARBAND_GAME 里找。
  --module Native                        Another module, whose lists go to lists-<module>/.
                                         换一个模组，清单写到 lists-<模组>/。

Lengths are metres, as Blender shows them: front is -Y, Z is up.
长度单位是米，和 Blender 里看到的一样：正面朝 -Y，Z 朝上。"""

import argparse
import collections
import csv
import os
import pathlib
import re
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import HOME, say, stop


class Reader:
    def __init__(self, data): self.data, self.at = data, 0

    def raw(self, n):
        part = self.data[self.at:self.at + n]
        if len(part) != n: raise ValueError("the file is cut off")
        self.at += n
        return part

    def word(self): return struct.unpack("<I", self.raw(4))[0]
    def text(self): return self.raw(self.word()).decode("cp1252")
    def points(self): return list(struct.iter_unpack("<3f", self.raw(12 * self.word())))


def read_body(r):
    """Collision bodies as surfaces. Spheres and capsules are given as the box around them."""
    kind = r.text()
    if kind == "composite": return [piece for _ in range(r.word()) for piece in read_body(r)]
    if kind == "manifold":
        points, faces = r.points(), []
        for _ in range(r.word()):
            r.raw(8)
            faces.append(struct.unpack(f"<{(n := r.word())}I", r.raw(4 * n)))
        return [(points, faces)]
    if kind == "face":
        points = r.points()
        r.raw(4)
        return [(points, [tuple(range(len(points)))])]
    if kind not in ("sphere", "capsule"): raise ValueError(f"unknown collision body {kind}")
    radius, *ends = struct.unpack("<4f" if kind == "sphere" else "<7f", r.raw(16 if kind == "sphere" else 28))
    r.raw(4)
    sides = [(min(ends[i::3]) - radius, max(ends[i::3]) + radius) for i in range(3)]
    points = [(x, y, z) for x in sides[0] for y in sides[1] for z in sides[2]]
    return [(points, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])]


def read_brf(path):
    """Materials with their five textures, meshes, and collision bodies."""
    r, materials, meshes, bodies, new = Reader(path.read_bytes()), {}, [], {}, False
    while True:
        kind = r.text().strip()
        if kind == "rfver":
            r.word()
            new = True
            continue
        if kind not in ("texture", "shader", "material", "mesh", "body"): return materials, meshes, bodies
        for _ in range(r.word()):
            name = r.text()
            if kind == "texture": r.word()
            elif kind == "body": bodies[name] = read_body(r)
            elif kind == "shader":
                r.raw(8)
                r.text()
                for _ in range(r.word()): r.text()
                r.raw(16 * r.word())
            elif kind == "material":
                r.word()
                r.text()
                materials[name] = [r.text() for _ in range(5)]
                r.raw(16)
            else:
                flags, material, points = r.word(), r.text(), r.points()
                for _ in range(r.word()):
                    r.word()
                    r.raw(8 * r.word())
                for _ in range(r.word()):
                    r.word()
                    r.raw(12 * r.word())
                    r.raw(12 * r.word())
                stride = 36 if not new else 41 if flags & 0x10000 else 28
                corners = r.raw(stride * r.word())
                meshes.append((name, material, points, corners, stride, r.raw(12 * r.word())))


# The game has X to the right, Y to the front and Z up. An OBJ and a GLB have Y up and the front at +Z.
def file_axes(x, y, z): return -x, z, y


def write_obj(path, pieces):
    lines, base = [], 1
    for number, (material, _, points, corners, stride, faces) in enumerate(pieces):
        lines.append(f"o part{number}_{material}")
        for at in range(0, len(corners), stride):
            point, _, *normal = struct.unpack_from("<2I3f", corners, at)
            u, v = struct.unpack_from("<2f", corners, at + (33 if stride == 41 else 20))
            lines += ["v {:.5f} {:.5f} {:.5f}".format(*file_axes(*points[point])),
                      "vn {:.4f} {:.4f} {:.4f}".format(*file_axes(*normal)), f"vt {u:.5f} {1 - v:.5f}"]
        lines += ["f " + " ".join(f"{i + base}/{i + base}/{i + base}" for i in face) for face in struct.iter_unpack("<3I", faces)]
        base += len(corners) // stride
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_body(path, pieces):
    lines, base = ["o collision"], 1
    for points, faces in pieces:
        lines += ["v {:.5f} {:.5f} {:.5f}".format(*file_axes(*point)) for point in points]
        lines += ["f " + " ".join(str(i + base) for i in face) for face in faces]
        base += len(points)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def find_game(given):
    steam = "steamapps/common/MountBlade Warband"
    home = pathlib.Path.home()
    places = [given] if given else [
        os.environ.get("OPENWARBAND_GAME"),
        *(f"{drive}:/{folder}/{steam}" for drive in "CDEFG" for folder in ("Program Files (x86)/Steam", "Steam", "SteamLibrary", "Program Files/Steam")),
        home / "Library/Application Support/Steam" / steam, home / ".steam/steam" / steam, home / ".local/share/Steam" / steam]
    for place in filter(None, places):
        if (pathlib.Path(place) / "CommonRes").is_dir(): return pathlib.Path(place)
    stop("The game was not found. Give its folder, the one with CommonRes and Modules in it: --game \"C:/Games/MountBlade Warband\"",
         "找不到游戏。请写出游戏文件夹，里面有 CommonRes 和 Modules：--game \"C:/Games/MountBlade Warband\"")


class Game:
    def __init__(self, folder, module):
        self.folder, self.root = folder, folder / "Modules" / module
        if not (self.root / "module.ini").exists(): stop(f"{self.root} has no module.ini", f"{self.root} 里没有 module.ini")
        self.materials, self.bodies, self.meshes, self.skipped = {}, {}, collections.defaultdict(list), []
        for line in (self.root / "module.ini").read_text("latin1").splitlines():
            found = re.match(r"\s*(load_resource|load_mod(?:ule)?_resource)\s*=\s*([^\s#]+)", line)
            if not found: continue
            path = (folder / "CommonRes" if found[1] == "load_resource" else self.root / "Resource") / (found[2] + ".brf")
            try: materials, meshes, bodies = read_brf(path)
            except (OSError, ValueError, struct.error) as why:
                self.skipped.append(f"{path.name}: {why}")
                continue
            for name, maps in materials.items(): self.materials.setdefault(name, maps)
            for name, body in bodies.items(): self.bodies.setdefault(name, body)
            for name, *rest in meshes: self.meshes[name].append((rest[0], path.stem, *rest[1:]))
        self.parts = collections.defaultdict(list)
        for name in self.meshes: self.parts[re.sub(r"\.\d+$", "", name)].append(name)
        self.props = [line.split() for line in (self.root / "scene_props.txt").read_text("latin1").splitlines() if line.startswith("spr_")]
        self.props = [words for words in self.props if len(words) >= 6]

    def pieces(self, mesh):
        """A prop called `cart` is drawn with cart, cart.1, cart.2 and so on."""
        names = set(self.parts.get(mesh, [])) | ({mesh} if mesh in self.meshes else set())
        return [piece for name in sorted(names) for piece in self.meshes[name]]

    def save(self, names):
        folder = HOME / "refs"
        folder.mkdir(exist_ok=True)
        rows = {words[0].lower(): (words[3], words[4]) for words in self.props}
        rows |= {mesh.lower(): (mesh, body) for mesh, body in rows.values()}
        for name in names:
            mesh, body = rows.get(name.lower(), (name, "0"))
            pieces, out = self.pieces(mesh), folder / f"{mesh.lower()}.obj"
            if not pieces:
                print(say(f"{name}: no such mesh or prop", f"{name}：没有这个网格或物体"))
                continue
            write_obj(out, pieces)
            print(f"refs/{out.name}: " + say(f"{sum(len(p[5]) // 12 for p in pieces)} triangles", f"{sum(len(p[5]) // 12 for p in pieces)} 个三角形"))
            if body in self.bodies:
                write_body(folder / f"{mesh.lower()}_body.obj", self.bodies[body])
                print(f"refs/{mesh.lower()}_body.obj: " + say("where people stand and bump into it", "人站得上去、会撞到的面"))

    def scenes(self):
        """The room of each scene and what was placed in it. In a scene file, a name comes after its length."""
        mesh_of, out = {words[0]: words[3] for words in self.props}, {}
        for line in (self.root / "scenes.txt").read_text("latin1").splitlines():
            words = line.split()
            if len(words) < 8 or not words[0].startswith("scn_"): continue
            here = out[words[0]] = collections.Counter()
            if words[3] in self.parts: here[words[3]] += 1
            path = self.root / "SceneObj" / f"{words[0]}.sco"
            if not path.exists(): continue
            data = path.read_bytes()
            for found in re.finditer(rb"spr_", data):
                length = int.from_bytes(data[found.start() - 4:found.start()], "little")
                mesh = mesh_of.get(data[found.start():found.start() + length].decode("latin1")) if length < 128 else None
                if mesh and self.pieces(mesh): here[mesh] += 1
        return out

    def textures(self):
        """Size and compression of every texture, by its name in lower case."""
        out = {}
        for folder in (self.folder / "Textures", self.folder / "TexturesHD", self.root / "Textures"):
            for path in sorted(folder.glob("*.[dD][dD][sS]")):
                head = path.open("rb").read(88)
                if head[:4] != b"DDS ": continue
                height, width = struct.unpack("<II", head[12:20])
                out[stem(path.name)] = (width, height, head[84:88].decode("latin1") if head[80] & 4 else "rgb")
        return out


def stem(name): return re.sub(r"\.\w+$", "", name).lower()


def write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(header)
        table.writerows(rows)


def lists(game, out):
    scenes = game.scenes()
    placed, where = collections.Counter(), collections.Counter()
    for here in scenes.values():
        placed.update(here)
        where.update(here.keys())
    props = collections.defaultdict(list)
    bodies = {}
    for words in game.props:
        if game.pieces(words[3]):
            props[words[3]].append(words[0])
            if words[4] != "0": bodies.setdefault(words[3], words[4])
    icons = [line.split() for line in (game.root / "map_icons.txt").read_text("latin1").splitlines()]
    icons = {words[2] for words in icons if len(words) > 4 and game.pieces(words[2])}
    rows, uses = [], collections.defaultdict(lambda: [0, set()])
    for mesh in set(props) | {mesh for here in scenes.values() for mesh in here} | icons:
        pieces = game.pieces(mesh)
        points = [(-x, -y, z) for piece in pieces for x, y, z in piece[2]] or [(0, 0, 0)]
        corners = [f"{pick(axis):.3f}" for pick in (min, max) for axis in zip(*points)]
        materials = sorted({piece[0] for piece in pieces})
        used = sorted({stem(t) for m in materials for t in game.materials.get(m, []) if t and t != "none"})
        for texture in used:
            uses[texture][0] += placed[mesh]
            uses[texture][1].add(mesh.lower())
        kind = "prop" if mesh in props else "room" if mesh in placed else "icon"
        rows.append([mesh.lower(), kind, placed[mesh], where[mesh], *corners, sum(len(p[5]) // 12 for p in pieces), len(pieces),
                     bodies.get(mesh, ""), " ".join(materials), " ".join(used), pieces[0][1], " ".join(props.get(mesh, []))])
    rows.sort(key=lambda row: (-row[2], row[0]))
    if len({row[0] for row in rows}) != len(rows): stop("Two meshes differ only in capital letters.", "有两个网格只差大小写。")
    write(out / "props.csv", ["mesh", "used_as", "placed", "scenes", "min_x", "min_y", "min_z", "max_x", "max_y", "max_z", "triangles",
                              "parts", "body", "materials", "textures", "resource", "props"], rows)
    write(out / "scenes.csv", ["scene", "mesh", "count"],
          [[scene, mesh.lower(), count] for scene in sorted(scenes) for mesh, count in sorted(scenes[scene].items(), key=lambda item: (-item[1], item[0]))])
    roles = collections.defaultdict(set)
    for maps in game.materials.values():
        for role, picture in zip(("color", "second", "normal", "environment", "specular"), maps):
            if picture and picture != "none": roles[stem(picture)].add(role)
    pictures = [[name, uses[name][0], *size, " ".join(sorted(roles[name])), len(uses[name][1]), " ".join(sorted(uses[name][1])[:5])]
                for name, size in game.textures().items()]
    pictures.sort(key=lambda row: (-row[1], row[0]))
    write(out / "textures.csv", ["texture", "placed", "width", "height", "format", "used_as", "meshes", "examples"], pictures)
    path, known = out / "categories.csv", {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as file: known = {(row["kind"], row["name"]): row["category"] for row in csv.DictReader(file)}
    names = [("prop", row[0]) for row in rows] + [("texture", row[0]) for row in pictures]
    new = [name for name in names if name not in known]
    write(path, ["kind", "name", "category"], [[*name, known.get(name, "other")] for name in sorted(names)])
    for why in game.skipped: print(say(f"skipped {why}", f"跳过 {why}"))
    print(say(f"{len(rows)} meshes placed {sum(row[2] for row in rows)} times in {len(scenes)} scenes, {len(pictures)} textures, {len(new)} new rows without a category",
              f"{len(rows)} 个网格，在 {len(scenes)} 个场景里一共放了 {sum(row[2] for row in rows)} 次；{len(pictures)} 张贴图；{len(new)} 行还没有分类"))


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--game")
    options.add_argument("--module", default="Native")
    options.add_argument("--obj", nargs="+", metavar="MESH")
    options = options.parse_args()
    game = Game(find_game(options.game), options.module)
    if options.obj: game.save(options.obj)
    else: lists(game, HOME / ("lists" if options.module == "Native" else f"lists-{options.module}"))
