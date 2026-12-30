"""Tests of the rules in check.py: a good prop passes, and each fault is found. Run: python -m unittest discover -s tools"""

import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.environ["REMASTER_LANG"] = "en"
import argparse
import datetime
import hashlib
import zipfile

import build
import check
import claims
import common
import glb
import originals
import progress

MESH = "bucket_b"
LOW, HIGH = common.box(next(row for row in common.table("props") if row["mesh"] == MESH))


def block(low, high, cuts):
    """A closed box in the axes of Blender, whose sides are cut into cuts × cuts squares, with UVs in metres."""
    points, normals, uvs, triangles = [], [], [], []
    low, high = np.array(low, float), np.array(high, float)
    for axis in range(3):
        for side in (0, 1):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            if not side: u, v = v, u
            base = len(points)
            for i in range(cuts + 1):
                for j in range(cuts + 1):
                    point = np.where(np.arange(3) == axis, (low, high)[side], 0.0)
                    point[u], point[v] = low[u] + (high[u] - low[u]) * i / cuts, low[v] + (high[v] - low[v]) * j / cuts
                    points.append(point)
                    normals.append(np.eye(3)[axis] * (1 if side else -1))
                    uvs.append((point[u] - low[u], point[v] - low[v]))
            for i in range(cuts):
                for j in range(cuts):
                    a, b, c, d = base + i * (cuts + 1) + j, base + (i + 1) * (cuts + 1) + j, base + (i + 1) * (cuts + 1) + j + 1, base + i * (cuts + 1) + j + 1
                    triangles += [(a, b, c), (a, c, d)]
    return [np.array(part) for part in (points, normals, uvs, triangles)]


def write_glb(path, levels, material="materials/plain", change=None):
    tree = {"asset": {"version": "2.0"}, "nodes": [], "meshes": [], "materials": [{"name": material}], "accessors": [], "bufferViews": [], "buffers": [{}]}
    data = b""

    def add(values, kind, dtype, code):
        nonlocal data
        raw = np.asarray(values, dtype).tobytes()
        tree["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": len(raw)})
        tree["accessors"].append({"bufferView": len(tree["bufferViews"]) - 1, "componentType": code, "count": len(values), "type": kind})
        data += raw
        return len(tree["accessors"]) - 1

    for name, (points, normals, uvs, triangles) in levels.items():
        turn = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
        attributes = {"POSITION": add(points @ turn.T, "VEC3", "<f4", 5126), "NORMAL": add(normals @ turn.T, "VEC3", "<f4", 5126), "TEXCOORD_0": add(uvs, "VEC2", "<f4", 5126)}
        tree["meshes"].append({"primitives": [{"attributes": attributes, "indices": add(triangles.ravel(), "SCALAR", "<u4", 5125), "material": 0}]})
        tree["nodes"].append({"name": name, "mesh": len(tree["meshes"]) - 1})
    tree["buffers"][0]["byteLength"] = len(data)
    if change: change(tree)
    text = json.dumps(tree).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(b"glTF" + struct.pack("<2I", 2, 28 + len(text) + len(data)) + struct.pack("<2I", len(text), 0x4E4F534A) + text + struct.pack("<2I", len(data), 0x004E4942) + data)


FORM = 'author = "A"\ngithub = "a"\nlicense = "CC-BY-4.0"\nmade_with = "x"\nai = "none"\n'


class Rules(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.prop, self.material = self.root / "props" / MESH, self.root / "materials" / "plain"
        for folder in (self.prop, self.material): folder.mkdir(parents=True)
        (self.prop / "asset.toml").write_text(FORM)
        (self.material / "material.toml").write_text(FORM + "metres = 1.0\n")
        x, y = np.meshgrid(np.arange(1024), np.arange(1024))
        wave = np.sin(x * np.pi / 64) * np.sin(y * np.pi / 64)
        self.height = wave
        color = np.dstack([wave * 40 + base for base in (120, 100, 80)]).astype(np.uint8)
        Image.fromarray(color).save(self.material / "color.webp", quality=90)
        Image.fromarray(color).resize((800, 800)).save(self.prop / "preview.webp")
        self.levels = {MESH + level: block(LOW, HIGH, cuts) for level, cuts in (("", 18), (".lod1", 10), (".lod2", 6))}
        self.write()

    def write(self, **more): write_glb(self.prop / f"{MESH}.glb", self.levels, **more)

    def found(self, **more):
        options = argparse.Namespace(**{"names": [MESH, "plain"], "all": False, "changed": None, "originals": False, "root": self.root} | more)
        with contextlib.redirect_stdout(io.StringIO()) as out: code = check.main(options)
        text = out.getvalue()
        self.assertEqual(code, 1 if "ERROR" in text else 0)
        return "\n".join(line for line in text.splitlines() if line.startswith("ERROR"))

    def test_good(self): self.assertEqual(self.found(), "")

    def test_examples_in_the_repository(self): self.assertEqual(self.found(names=[], all=True, root=common.HOME), "")

    def test_too_large(self):
        self.levels[MESH] = block(LOW, (HIGH[0] + 0.05, *HIGH[1:]), 18)
        self.write()
        self.assertRegex(self.found(), "On the x axis it reaches")

    def test_turned_around(self):
        name = "crude_fence_small"
        low, high = common.box(next(row for row in common.table("props") if row["mesh"] == name))
        self.prop.rename(self.root / "props" / name)
        folder = self.root / "props" / name
        (folder / f"{MESH}.glb").unlink()
        turned = (-high[0], -high[1], low[2]), (-low[0], -low[1], high[2])
        write_glb(folder / f"{name}.glb", {name + level: block(*turned, cuts) for level, cuts in (("", 18), (".lod1", 10), (".lod2", 6))})
        self.assertRegex(self.found(names=[name]), "fits when turned by 180")
        write_glb(folder / f"{name}.glb", {name + level: block(low, high, cuts) for level, cuts in (("", 18), (".lod1", 10), (".lod2", 6))})
        self.assertEqual(self.found(names=[name]), "")

    def test_level_missing(self):
        del self.levels[MESH + ".lod2"]
        self.write()
        self.assertRegex(self.found(), r"lod2 is missing")

    def test_level_hardly_smaller(self):
        self.levels[MESH + ".lod1"] = block(LOW, HIGH, 16)
        self.write()
        self.assertRegex(self.found(), "about a third")

    def test_inside_out(self):
        points, normals, uvs, triangles = self.levels[MESH]
        self.levels[MESH] = points, -normals, uvs, triangles[:, ::-1]
        self.write()
        self.assertRegex(self.found(), "inside out")

    def test_normals_against_faces(self):
        points, normals, uvs, triangles = self.levels[MESH]
        self.levels[MESH] = points, -normals, uvs, triangles
        self.write()
        self.assertRegex(self.found(), "normals point against")

    def test_no_uvs(self):
        points, normals, uvs, triangles = self.levels[MESH]
        self.levels[MESH] = points, normals, uvs * 0, triangles
        self.write()
        self.assertRegex(self.found(), "no room in the UVs")

    def test_blurred(self):
        points, normals, uvs, triangles = self.levels[MESH]
        self.levels[MESH] = points, normals, uvs * 0.3, triangles
        self.write()
        self.assertRegex(self.found(), "pixels per metre")

    def test_unknown_material(self):
        self.write(material="Material.001")
        self.assertRegex(self.found(), "is unknown")

    def test_picture_inside(self):
        self.write(change=lambda tree: tree.update(images=[{"uri": "x.png"}]))
        self.assertRegex(self.found(), "contains pictures")

    def test_draco(self):
        self.write(change=lambda tree: tree.update(extensionsRequired=["KHR_draco_mesh_compression"]))
        self.assertRegex(self.found(), "without Draco")

    def test_lying_counts(self):
        def lie(tree): tree["accessors"][0]["count"] = 2_000_000_000
        self.write(change=lie)
        self.assertRegex(self.found(), "damaged")

    def test_many_small_pieces(self):
        """Each piece is allowed, and only their sum is not."""
        def repeat(tree): tree["meshes"][0]["primitives"] *= 60
        self.levels[MESH] = block(LOW, HIGH, 110)
        self.write(change=repeat)
        with unittest.mock.patch.object(glb, "unpack_attributes", side_effect=AssertionError): self.assertRegex(self.found(), "too large when it is unpacked|too many corners")

    def test_sum_of_compressed_data(self):
        def promise(tree):
            view = {"buffer": 0, "byteOffset": 0, "byteLength": 64, "byteStride": 12, "count": 3_000_000, "mode": "ATTRIBUTES"}
            tree["bufferViews"] += [{"buffer": 0, "byteLength": 1, "extensions": {glb.MESHOPT: view}} for _ in range(8)]
        self.write(change=promise)
        file, sizes = glb.File(self.prop / f"{MESH}.glb"), []
        with unittest.mock.patch.object(glb, "unpack_attributes", side_effect=lambda data, count, stride: sizes.append(count * stride) or np.zeros((1, stride), np.uint8)):
            with self.assertRaises(glb.Bad):
                for index in range(12, 20): file.view(index)
        self.assertLessEqual(sum(sizes), glb.MOST_UNPACKED)

    def test_overlapping_views(self):
        """Views that are not compressed are copied too, and may all lie in the same place."""
        self.write(change=lambda tree: tree["bufferViews"].extend([{"buffer": 0, "byteLength": 100_000}] * 400))
        file, copied = glb.File(self.prop / f"{MESH}.glb"), 0
        with unittest.mock.patch.object(glb, "MOST_UNPACKED", 1_000_000), self.assertRaises(glb.Bad):
            for index in range(12, 412): copied += len(file.view(index)[0])
        self.assertLessEqual(copied, 1_000_000)

    def test_too_many_views(self):
        self.write(change=lambda tree: tree["bufferViews"].extend([{"buffer": 0, "byteLength": 1}] * 600))
        self.assertRegex(self.found(), "bufferViews")

    def test_cut_off(self):
        path = self.prop / f"{MESH}.glb"
        path.write_bytes(path.read_bytes()[:2000])
        self.assertRegex(self.found(), "damaged")

    def test_capital_letters(self):
        (self.root / "props" / "Barrel").mkdir()
        self.assertRegex(self.found(), "small letters")

    def test_not_in_the_list(self):
        (self.root / "props" / "spr_barrel").mkdir()
        self.assertRegex(self.found(names=["spr_barrel"]), "called barrel")

    def test_not_needed(self):
        (self.root / "props" / "barrier_8m").mkdir()
        self.assertRegex(self.found(names=["barrier_8m"]), "Nobody has to make")

    def test_link(self):
        (self.prop / "make.py").symlink_to("/etc/hosts")
        self.assertRegex(self.found(), "is a link")

    def test_form(self):
        for text, fault in ((FORM.replace('"none"', '""'), "`ai` is empty"), (FORM.replace("CC-BY-4.0", "CC-BY-NC-4.0"), "is not accepted"),
                            (FORM + '[[sources]]\nname = "x"\n', "author, url, license missing"),
                            (FORM.replace("CC-BY-4.0", "CC0-1.0") + '[[sources]]\nname = "x"\nauthor = "y"\nurl = "https://z"\nlicense = "CC-BY-4.0"\n', "cannot be CC0")):
            (self.prop / "asset.toml").write_text(text)
            self.assertRegex(self.found(), fault)

    def test_huge_picture(self):
        # The header says 60,000 × 60,000 pixels, and there is nothing behind it.
        head = b"IHDR" + struct.pack(">2I5B", 60000, 60000, 8, 2, 0, 0, 0)
        import zlib
        (self.material / "color.webp").unlink()
        (self.material / "color.png").write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + head + struct.pack(">I", zlib.crc32(head)) + struct.pack(">I", 0) + b"IDAT" + struct.pack(">I", zlib.crc32(b"IDAT")))
        self.assertRegex(self.found(), "60000×60000|cannot be read")

    def test_picture_sizes(self):
        Image.new("RGB", (1000, 1000), (90, 80, 70)).save(self.material / "color.webp")
        self.assertRegex(self.found(), "must be a square of")

    def test_seam(self):
        ramp = np.tile(np.linspace(20, 230, 1024), (1024, 1)).astype(np.uint8)
        Image.fromarray(np.dstack([ramp] * 3)).save(self.material / "color.webp")
        self.assertRegex(self.found(), "do not seem to fit together")

    def test_green_points_down(self):
        right, down = np.gradient(self.height * 8, axis=1), np.gradient(self.height * 8, axis=0)
        long = np.sqrt(right ** 2 + down ** 2 + 1)
        for sign, fault in ((1, ""), (-1, "green channel of normal.webp is the wrong way round")):
            normal = np.dstack([-right / long, sign * down / long, 1 / long]) * 127.5 + 127.5
            Image.fromarray(normal.astype(np.uint8)).save(self.material / "normal.webp", quality=95)
            Image.fromarray((self.height * 100 + 128).astype(np.uint8)).save(self.material / "height.png")
            self.assertRegex(self.found(), fault or "^$")

    def test_not_a_normal_map(self):
        shutil.copy(self.material / "color.webp", self.material / "normal.webp")
        self.assertRegex(self.found(), "not a normal map")

    def test_changes_between_commits(self):
        def git(*words): subprocess.run(["git", "-C", str(self.root), "-c", "user.name=x", "-c", "user.email=x@x", "-c", "commit.gpgsign=false", *words], check=True, capture_output=True)
        git("init", "-q")
        git("commit", "-q", "--allow-empty", "-m", "a")
        (self.root / "original.dds").write_bytes(b"DDS ")
        git("add", "-A")
        git("commit", "-q", "-m", "b")
        found = self.found(names=[], changed="HEAD~1")
        self.assertRegex(found, "original.dds: Files of this kind")
        self.assertEqual(len(found.splitlines()), 1)


class Downloads(unittest.TestCase):
    ENTRY = '{ size = 2048, sha256 = "' + "0" * 64 + '", url = "https://github.com/a/b/releases/download/c/d.png" }'

    def test_only_known_names(self):
        """The name becomes a file name, so ../../x would leave the folder."""
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "materials" / "plain").mkdir(parents=True)
            for name in ("../../x", "/tmp/x", "colour", "color.png/../../x"):
                (root / "materials" / "plain" / "material.toml").write_text(FORM + f'[originals]\n"{name}" = {self.ENTRY}\n')
                with unittest.mock.patch.object(originals, "HOME", root), unittest.mock.patch.object(originals.urllib.request, "build_opener", side_effect=AssertionError):
                    with self.assertRaisesRegex(SystemExit, "unknown name"): originals.download("plain")
                report = check.Report()
                check.material(report, root, "plain", set(), True)
                self.assertTrue(any("unknown name" in line[2] for line in report.lines))
            self.assertEqual({path.name for path in root.rglob("*")}, {"materials", "plain", "material.toml"})

    def test_damaged_entries(self):
        for entry in ("5", '{ size = 2048 }', self.ENTRY.replace("2048", "999"), self.ENTRY.replace("0" * 64, "x"), self.ENTRY.replace("}", ', more = "1" }')):
            with self.assertRaisesRegex(ValueError, "damaged"): originals.entries(check.tomllib.loads(f"[originals]\ncolor = {entry}\n"))

    def test_stays_in_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "in").mkdir()
            (root / "in" / "link").symlink_to(root)
            for path in (root / "x.png", root / "in" / ".." / "x.png", root / "in" / "link" / "x.png"):
                with self.assertRaisesRegex(SystemExit, "outside"): originals.fetch("https://github.com/a/b/releases/download/c/d.png", "0" * 64, path, root / "in")
            (root / "materials" / "plain").mkdir(parents=True)
            (root / "materials" / "plain" / "material.toml").write_text(FORM + f"[originals]\ncolor = {self.ENTRY}\n")
            (root / "originals").symlink_to("/tmp")
            with unittest.mock.patch.object(originals, "HOME", root), self.assertRaisesRegex(SystemExit, "outside"): originals.download("plain")
            self.assertEqual(common.inside(root / "in" / "x.png", root / "in"), root / "in" / "x.png")

    def test_names_of_materials(self):
        self.assertEqual([common.material_name(name) for name in ("materials/old_planks", "materials/old_planks.001")], ["old_planks"] * 2)
        for name in ("materials/../../x", "materials//etc", "old_planks", "materials/a/b", "materials/", "materials/A", "materials/a.0001", "materials/a\n", "x/materials/a"): self.assertIsNone(common.material_name(name), name)

    def test_only_releases_on_github(self):
        for address in ("http://github.com/a/b/releases/download/c/d.png", "https://example.com/a/b/releases/download/c/d.png", "https://github.com/a/b/raw/main/d.png",
                        "https://github.com@example.com/a/b/releases/download/c/d.png", "https://github.com/a/b/releases/download/../d.png\n"):
            with self.assertRaises(ValueError): originals.fetch(address, "0" * 64, pathlib.Path("never"), pathlib.Path("."))

    def test_sent_on_elsewhere(self):
        with self.assertRaises(OSError): originals.OnlyGitHub().redirect_request(None, None, 302, "", {}, "https://example.com/x")


class Collecting(unittest.TestCase):
    def test_pictures_move_into_our_release(self):
        picture, calls = b"a picture", []
        checksum = hashlib.sha256(picture).hexdigest()

        def github(*words, timeout=60):
            calls.append(words)
            if words[1] == "view": return "\n".join(f"old_{i}.png" for i in range(998)) if words[2] == "originals" else None
            return ""

        def fetched(address, _, path, folder):
            path.parent.mkdir(parents=True)
            path.write_bytes(picture)

        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            form = root / "materials" / "plain" / "material.toml"
            form.parent.mkdir(parents=True)
            form.write_text(FORM + f'\n[originals]\ncolor = {{ size = 2048, sha256 = "{checksum}", url = "https://github.com/stranger/fork/releases/download/originals/x.png" }}\n')
            with unittest.mock.patch.multiple(originals, HOME=root, gh=github, fetch=fetched), contextlib.redirect_stdout(io.StringIO()):
                originals.collect("us/ours")
                uploads = [call for call in calls if call[1] == "upload"]
                self.assertEqual([call[2] for call in uploads], ["originals-2"])
                self.assertIn(f'url = "https://github.com/us/ours/releases/download/originals-2/plain_color_{checksum[:12]}.png"', form.read_text())
                self.assertTrue(form.read_text().startswith(FORM))
                calls.clear()
                originals.collect("us/ours")
                self.assertEqual(calls, [])


    def test_one_failure_does_not_stop_the_others(self):
        moved = []
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for name, entry in (("a", Downloads.ENTRY), ("b", "5"), ("c", Downloads.ENTRY)):
                (root / "materials" / name).mkdir(parents=True)
                (root / "materials" / name / "material.toml").write_text(FORM + f"\n[originals]\ncolor = {entry}\n")
            with unittest.mock.patch.multiple(originals, HOME=root, download=lambda name: originals.stop("gone", "没了") if name == "a" else None, upload=lambda name, _: moved.append(name)):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(SystemExit, "Not moved: a, b"): originals.collect("us/ours")
        self.assertEqual(moved, ["c"])


class Claims(unittest.TestCase):
    NOW = datetime.datetime(2027, 1, 31, tzinfo=datetime.timezone.utc)

    def decide(self, title="claim: bucket_b", number=5, days=0, comments=(), **more):
        def ago(n): return (self.NOW - datetime.timedelta(days=n)).isoformat().replace("+00:00", "Z")
        issue = {"title": title, "number": number, "created_at": ago(days)}
        written = [{"user": {"login": who}, "body": body, "created_at": ago(n)} for who, body, n in comments]
        return claims.decide(issue, claims.when(issue["created_at"]), written, self.NOW, **({"first": {"bucket_b": 5, "cup": 5}, "finished": {"barrel"}, "reviewed": set(), "wanted": {"bucket_b", "barrel", "cup"}} | more))

    def test_quiet_claims(self):
        reminder = (claims.BOT, claims.REMINDER, 7)
        self.assertIsNone(self.decide(days=13))
        self.assertEqual(self.decide(days=14), "remind")
        self.assertIsNone(self.decide(days=40, comments=[("maker", "Half done", 3)]))
        self.assertIsNone(self.decide(days=20, comments=[(claims.BOT, claims.REMINDER, 6)]))
        self.assertEqual(self.decide(days=21, comments=[reminder]), "free")
        self.assertIsNone(self.decide(days=21, comments=[reminder, ("maker", "Still here", 1)]))
        self.assertEqual(self.decide(days=40, comments=[(claims.BOT, claims.REMINDER, 25), ("maker", "Still here", 20)]), "remind")

    def test_somebody_else_writes_the_mark(self):
        self.assertEqual(self.decide(days=30, comments=[("joker", claims.REMINDER, 20)]), "remind")

    def test_in_review_is_never_quiet(self): self.assertIsNone(self.decide(days=90, reviewed={"bucket_b"}))
    def test_old_issue_with_a_new_title_does_not_push_in(self):
        old = {"title": "claim: cup", "number": 2, "created_at": "2026-01-01T00:00:00Z"}
        def event(kind, day, before=""): return {"event": kind, "created_at": f"2027-01-{day:02}T00:00:00Z", "rename": {"from": before, "to": "claim: cup"}}
        for events, day in (([], None), ([event("labeled", 9)], None), ([event("renamed", 9, "A question")], 9), ([event("renamed", 9, "claim: jug")], 9),
                            ([event("renamed", 9, "Claim: cup ")], None), ([event("renamed", 3, "A question"), event("reopened", 12)], 12)):
            self.assertEqual(claims.claimed_at(old, events), datetime.datetime(2027, 1, day, tzinfo=datetime.timezone.utc) if day else claims.when(old["created_at"]))

        answers = {"issues?": [old | {"labels": [{"name": "claim"}], "comments": 0}, {"title": "claim: cup", "number": 40, "created_at": "2027-01-05T00:00:00Z", "labels": [{"name": "claim"}], "comments": 0}],
                   "issues/2/events": [event("renamed", 9, "A question")], "issues/40/events": []}
        with unittest.mock.patch.object(claims, "pages", side_effect=lambda path: next(answer for part, answer in answers.items() if part in path)), contextlib.redirect_stdout(io.StringIO()) as out:
            claims.main("us/ours", True)
        self.assertIn("#2: double", out.getvalue())
        self.assertNotIn("#40: double", out.getvalue())

    def test_double(self): self.assertEqual(self.decide(number=9), "double")
    def test_finished(self): self.assertEqual(self.decide(title="Claim: barrel"), "done")

    def test_unknown_name(self):
        self.assertEqual(self.decide(title="claim: nothing"), "unknown")
        self.assertIsNone(self.decide(title="claim: nothing", comments=[(claims.BOT, claims.UNKNOWN, 1)]))


class Progress(unittest.TestCase):
    @staticmethod
    def pull(number, state, who, path, reviewers=()):
        return {"number": number, "state": state, "author": who and {"login": who}, "files": {"nodes": [{"path": path}]}, "reviews": {"nodes": [{"author": {"login": one}} for one in reviewers]}}

    def setUp(self):
        pulls = [self.pull(3, "OPEN", "ann", "props/cup/cup.glb"), self.pull(1, "MERGED", "Fldicoahkiin", "props/barrel/barrel.glb", ("bob", "Fldicoahkiin", "bob")),
                 self.pull(2, "MERGED", "ann", "tools/check.py", ("bob",)), self.pull(4, "OPEN", None, "props/../../x/y")]
        issues = [{"number": 7, "title": "claim: bucket_b", "author": {"login": "cy"}}, {"number": 8, "title": "claim: bucket_b", "author": {"login": "dee"}}, {"number": 9, "title": "claim: cup", "author": {"login": "cy"}},
                  {"number": 10, "title": "claim: jug", "author": {"login": '"><script>'}}, {"number": 11, "title": "claim: <img src=x>", "author": {"login": "cy"}}]
        self.data, self.scenes = progress.gather(pulls, issues)
        self.items = {item["name"]: item for item in self.data["items"]}

    def test_states(self):
        self.assertEqual({name: (self.items[name]["state"], self.items[name].get("number"), self.items[name].get("github")) for name in ("cup", "bucket_b", "jug", "sack")},
                         {"cup": ("review", 3, "ann"), "bucket_b": ("claimed", 7, "cy"), "jug": ("claimed", 10, ""), "sack": ("open", None, None)})
        self.assertEqual(self.items["barrel"]["state"], "done")
        self.assertNotIn("barrier_8m", self.items)

    def test_nothing_strange_gets_through(self): self.assertNotRegex(json.dumps(self.data), "script|img src|\\.\\./")

    def test_people(self): self.assertEqual({one["github"]: (one["made"], one["reviewed"]) for one in self.data["people"]}["bob"], (0, 1))

    def test_sums(self):
        placed = {row["mesh"]: int(row["placed"]) for row in common.table("props")}
        total = self.data["total"]
        self.assertEqual(total["placed"]["done"], sum(placed[name] for name, item in self.items.items() if item["state"] == "done"))
        self.assertEqual(total["kinds"]["total"], sum(group["kinds"]["total"] for group in self.data["categories"]))
        self.assertEqual(sum(total["states"].values()), len(self.items))

    def test_page(self):
        with tempfile.TemporaryDirectory() as folder:
            out = pathlib.Path(folder) / "page"
            progress.write(out, self.data, self.scenes)
            self.assertEqual(json.loads((out / "progress.json").read_text(encoding="utf-8"))["total"], self.data["total"])
            self.assertTrue((out / "previews" / "barrel.webp").exists() and (out / "index.html").exists())
            self.assertIn(f"{self.data['total']['placed']['share']:.1%}", (out / "badge.svg").read_text())


class Packs(unittest.TestCase):
    def test_what_the_engine_reads(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            with zipfile.ZipFile(build.build(1024, pathlib.Path(folder))) as pack:
                names = set(pack.namelist())
                self.assertLessEqual({f"openwarband-remaster/remaster/{name}" for name in ("meshes/barrel.glb", "materials/old_planks/color.webp", "materials/old_planks/normal.webp", "materials/old_planks/orm.webp", "replace.lua")}, names)
                self.assertIn('["planks_1"] = "old_planks"', pack.read("openwarband-remaster/remaster/replace.lua").decode())
                self.assertIn("barrel: Flacier", pack.read("openwarband-remaster/remaster/CREDITS.txt").decode())

    def test_two_for_one(self):
        with self.assertRaisesRegex(SystemExit, "Both a and b"): build.replacements({"a": {"replaces": ["planks"]}, "b": {"replaces": ["planks"]}})


class Lists(unittest.TestCase):
    def test_every_name_has_a_category(self):
        for kind, names, allowed in (("prop", [row["mesh"] for row in common.table("props")], common.PROPS), ("texture", [row["texture"] for row in common.table("textures")], common.TEXTURES)):
            sorted_into = common.categories(kind)
            self.assertEqual(set(names), set(sorted_into))
            self.assertLessEqual(set(sorted_into.values()), set(allowed) | set(common.SKIPPED))

    def test_scenes(self):
        meshes, scenes = {row["mesh"] for row in common.table("props")}, common.table("scenes")
        self.assertLessEqual({row["mesh"] for row in scenes}, meshes)
        self.assertLessEqual({row["scene"] for row in common.table("order")}, {row["scene"] for row in scenes})


class Pages(unittest.TestCase):
    def test_both_languages(self):
        for name in ("README", "CONTRIBUTING", "REVIEW"):
            english, chinese = ((common.HOME / f"{name}{end}.md").read_text(encoding="utf-8") for end in ("", ".zh-CN"))
            for part in (r'<a id="([^"]+)">', r"(?m)^(#+) ", r"(?m)^(\|)", r"(?m)^(\d+\.|-) ", r"(```)"): self.assertEqual(re.findall(part, english), re.findall(part, chinese), (name, part))

    def test_links(self):
        for page in common.HOME.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            for target in re.findall(r"\]\((?!https?:)([^)]+)\)", text):
                path, _, anchor = target.partition("#")
                other = page.parent / path if path else page
                self.assertTrue(other.exists(), (page.name, target))
                if anchor: self.assertIn(f'<a id="{anchor}">', other.read_text(encoding="utf-8"), (page.name, target))


if __name__ == "__main__": unittest.main()
