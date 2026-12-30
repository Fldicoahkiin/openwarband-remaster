#!/usr/bin/env python3
"""Builds the packs that players install, one for each size of textures. Needs numpy and Pillow.
打出给玩家用的包，每种贴图大小一个。需要 numpy 和 Pillow。

  python tools/build.py --size 1024                From the pictures in the repository    用仓库里的图
  python tools/build.py --size 1024 2048 4096      Also downloads the full-size pictures to originals/
                                                   另外把大图下载到 originals/

Writes dist/openwarband-remaster-<size>.zip. It holds one plugin of OpenWarband, the folder openwarband-remaster:
写出 dist/openwarband-remaster-<大小>.zip，里面是 OpenWarband 的一个插件，文件夹 openwarband-remaster：

  remaster/meshes/<mesh>.glb
  remaster/materials/<name>/color.webp, normal.webp, orm.webp, emission.webp
  remaster/replace.lua      which shared material stands in for which original one    哪种共用材质代替哪种原版材质
  remaster/CREDITS.txt      who made what, and under which license    谁做了什么，用什么许可证"""

import argparse
import io
import json
import pathlib
import sys
import tomllib
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from PIL import Image

import originals
from common import HOME, REPOSITORY, plain, stop

SIZES = (1024, 2048, 4096)
# The engine does not use height maps yet.
KINDS = ("color", "normal", "orm", "emission")
FOLDER = "openwarband-remaster/remaster"


def forms(kind, form):
    """Finished props or materials by name, with what their form says."""
    return {path.parent.name: tomllib.loads(path.read_text(encoding="utf-8")) for path in sorted((HOME / kind).glob(f"*/{form}"))}


def picture(name, kind, size):
    """One picture of a material, no larger than `size`: the ending of the file and its bytes. None if there is none."""
    here = next((path for path in (HOME / "materials" / name / f"{kind}{end}" for end in (".webp", ".png")) if path.exists()), None)
    full = originals.noted(name).get(kind, {}).get("size", 0)
    if size == 1024 or not full: return here and (here.suffix, here.read_bytes())
    with Image.open(HOME / "originals" / name / f"{kind}.png") as image: values = np.asarray(image)
    if full > size: values = originals.shrink(kind, values, full // size)
    out = io.BytesIO()
    Image.fromarray(values).save(out, "WEBP", quality={"normal": 94, "orm": 88}.get(kind, 90), method=4, use_sharp_yuv=True)
    return ".webp", out.getvalue()


def replacements(materials):
    out = {}
    for name, form in materials.items():
        for old in form.get("replaces", []):
            if old in out: stop(f"Both {out[old]} and {name} want to replace {plain(old)}. Take it out of one material.toml.", f"{out[old]} 和 {name} 都要代替 {plain(old)}。从其中一个 material.toml 里去掉。")
            out[old] = name
    return "return {\n" + "".join(f"    [{json.dumps(old)}] = {json.dumps(out[old])},\n" for old in sorted(out)) + "}\n"


def credit(props, materials):
    lines = ["OpenWarband Remaster", f"https://github.com/{REPOSITORY}", "Not connected to TaleWorlds Entertainment.", ""]
    for title, things in (("Models", props), ("Materials", materials)):
        lines += [title, ""]
        for name, form in things.items():
            lines.append(f"{name}: {plain(form['author'])} (https://github.com/{plain(form['github'])}), {plain(form['license'])}")
            lines += [f"    with {plain(source['name'])} by {plain(source['author'])}, {plain(source['license'])}, {plain(source['url'], 300)}" for source in form.get("sources", [])]
        lines.append("")
    return "\n".join([*lines, "CC-BY-4.0: https://creativecommons.org/licenses/by/4.0/", "CC0-1.0: https://creativecommons.org/publicdomain/zero/1.0/", ""])


def build(size, out):
    props, materials = forms("props", "asset.toml"), forms("materials", "material.toml")
    path = out / f"openwarband-remaster-{size}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as pack:
        def put(name, data): pack.writestr(zipfile.ZipInfo(f"{FOLDER}/{name}", (2026, 1, 1, 0, 0, 0)), data)

        for name in props: put(f"meshes/{name}.glb", (HOME / "props" / name / f"{name}.glb").read_bytes())
        for name in materials:
            if size > 1024: originals.download(name)
            for kind in KINDS:
                if found := picture(name, kind, size): put(f"materials/{name}/{kind}{found[0]}", found[1])
        put("replace.lua", replacements(materials))
        put("CREDITS.txt", credit(props, materials))
    print(f"{out.name}/{path.name}: {path.stat().st_size / 1e6:.1f} MB")
    return path


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--size", type=int, nargs="+", choices=SIZES, default=[1024])
    options = options.parse_args()
    (HOME / "dist").mkdir(exist_ok=True)
    for size in options.size: build(size, HOME / "dist")
