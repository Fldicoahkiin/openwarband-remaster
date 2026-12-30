#!/usr/bin/env python3
"""Checks whether props and materials fit the rules in CONTRIBUTING.md. Needs numpy and Pillow, but not the game.
检查物体和材质合不合 CONTRIBUTING.zh-CN.md 里的规格。需要 numpy 和 Pillow，不需要游戏。

  python tools/check.py bucket_b old_planks    These props and materials, with the materials that the props use
                                               检查这几件，连同物体用到的材质
  python tools/check.py --all                  Everything    全部
  python tools/check.py --changed origin/main  What differs from another commit    和另一个提交不同的部分
  --originals                                  Also downloads the full-size pictures and compares them
                                               另外下载大图来核对"""

import argparse
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import tomllib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import BUDGETS, HOME, LEVELS, NAME, SKIPPED, box, budget, categories, plain, say, table

try:
    import numpy as np
    from PIL import Image
except ImportError: sys.exit(say("First run: python -m pip install -r tools/requirements.txt", "先运行：python -m pip install -r tools/requirements.txt"))
import glb
import originals

LICENSES = ("CC-BY-4.0", "CC0-1.0")
SOURCE_LICENSES = (*LICENSES, "CC-BY-3.0")
KINDS = originals.KINDS
NOT_HERE = {".obj", ".fbx", ".blend", ".brf", ".dds", ".sco", ".tga", ".psd", ".zip", ".7z", ".rar", ".exe", ".dll"}
MB = 1024 * 1024
Image.MAX_IMAGE_PIXELS = 4096 * 4096


class Report:
    """What was found, in both languages. Errors have to be repaired, notes are for the reviewer to look at."""

    def __init__(self): self.lines, self.facts, self.wrong = [], [], 0

    def error(self, where, english, chinese):
        self.lines.append((say("ERROR", "错误"), where, say(english, chinese)))
        self.wrong += 1

    def note(self, where, english, chinese): self.lines.append((say("note", "注意"), where, say(english, chinese)))
    def fact(self, where, english, chinese): self.facts.append((where, say(english, chinese)))


def files_of(report, folder, where, allowed):
    """The files of a folder by name. Links and everything unexpected are refused before anything is opened."""
    out = {}
    if folder.is_symlink(): return report.error(where, "The folder is a link.", "文件夹是一个链接。") or out
    for path in sorted(folder.iterdir()):
        name = plain(path.name, 60)
        if path.is_symlink() or not path.is_file(): report.error(where, f"{name} is a link or a folder. Only plain files belong here.", f"{name} 是链接或文件夹。这里只放普通文件。")
        elif path.name not in allowed: report.error(where, f"{name} does not belong here. Expected: {', '.join(allowed)}.", f"{name} 不该放在这里。应该有的是：{'、'.join(allowed)}。")
        else: out[path.name] = path
    return out


def form(report, path, where):
    """The form that a person filled in: who made it, under which license, and from what."""
    if path is None or path.stat().st_size > 65536: return report.error(where, "The form asset.toml or material.toml is missing or too long. Make one with tools/new.py.", "缺少 asset.toml 或 material.toml，或者太长。用 tools/new.py 生成。")
    try: data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (ValueError, RecursionError) as why: return report.error(where, f"{path.name} cannot be read: {plain(why)}", f"{path.name} 读不了：{plain(why)}")

    def words(name, english, chinese, most=200):
        value = data.get(name)
        if not isinstance(value, str) or not value.strip() or len(value) > most:
            report.error(where, f"{path.name}: `{name}` is empty or too long. {english}", f"{path.name}：`{name}` 没写或太长。{chinese}")
            return ""
        return value

    words("author", "Write the name for the credits.", "写要署的名字。", 80)
    if (login := words("github", "Write your name on GitHub.", "写你的 GitHub 用户名。")) and not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", login): report.error(where, "`github` is not a name on GitHub.", "`github` 不是 GitHub 用户名。")
    mine = words("license", f"Write one of {', '.join(LICENSES)}.", f"写 {'、'.join(LICENSES)} 之一。")
    if mine and mine not in LICENSES: report.error(where, f"The license {plain(mine, 40)} is not accepted. Use {' or '.join(LICENSES)}.", f"不收许可证 {plain(mine, 40)}。用 {' 或 '.join(LICENSES)}。")
    words("made_with", "Name the programs you worked with.", "写用了什么软件。", 400)
    words("ai", 'Name the AI tool and what it did, or write "none".', "写 AI 工具的名字和它做了什么；没用就写 \"none\"。", 400)
    sources = data.get("sources", [])
    if not isinstance(sources, list) or len(sources) > 50 or not all(isinstance(source, dict) for source in sources): return report.error(where, "`sources` must be written as [[sources]].", "`sources` 要写成 [[sources]]。") or data
    for source in sources:
        name = plain(source.get("name", "?"), 60)
        missing = [key for key in ("name", "author", "url", "license") if not isinstance(source.get(key), str) or not source[key].strip()]
        if missing: report.error(where, f"Source {name}: {', '.join(missing)} missing.", f"素材 {name}：没写 {'、'.join(missing)}。")
        elif not source["url"].startswith("https://"): report.error(where, f"Source {name}: the address must begin with https://.", f"素材 {name}：地址要以 https:// 开头。")
        elif source["license"] not in SOURCE_LICENSES: report.error(where, f"Source {name}: the license {plain(source['license'], 40)} is not accepted. Accepted: {', '.join(SOURCE_LICENSES)}.", f"素材 {name}：不收许可证 {plain(source['license'], 40)}。可以用：{'、'.join(SOURCE_LICENSES)}。")
        elif source["license"].startswith("CC-BY") and mine == "CC0-1.0": report.error(where, f"Source {name} asks to be named, so the whole cannot be CC0. Use CC-BY-4.0.", f"素材 {name} 要求署名，整件就不能是 CC0，请用 CC-BY-4.0。")
    return data


def picture(report, path, where, kind, side, most, sides):
    """Opens a picture after looking at its size. `side` is what it must have, or None."""
    name = plain(path.name, 60)
    if path.stat().st_size > most: return report.error(where, f"{name} has {path.stat().st_size / MB:.1f} MB, and {most / MB:g} is the most.", f"{name} 有 {path.stat().st_size / MB:.1f} MB，最多 {most / MB:g} MB。")
    try:
        with Image.open(path, formats=("WEBP", "PNG")) as image:
            wide, high = image.size
            if wide != high or wide not in sides or side and wide != side:
                return report.error(where, f"{name} has {wide}×{high} pixels. It must be a square of {side or ' or '.join(map(str, sides))}.", f"{name} 是 {wide}×{high} 像素。要正方形，边长 {side or ' 或 '.join(map(str, sides))}。")
            if getattr(image, "n_frames", 1) != 1: return report.error(where, f"{name} is an animation.", f"{name} 是动图。")
            profile = image.info.get("icc_profile")
            if profile and (kind not in ("color", "emission") or b"sRGB" not in profile and b"s\0R\0G\0B" not in profile):
                report.error(where, f"{name} carries a color profile. Save it without one; color is sRGB, the others are plain numbers.", f"{name} 带着颜色配置文件。存成不带的；颜色贴图是 sRGB，其他是原始数值。")
            bands = image.getbands()
            wanted = {"color": (("R", "G", "B"), ("R", "G", "B", "A")), "height": (("L",), ("R", "G", "B"), ("I;16",), ("I",))}.get(kind, (("R", "G", "B"),))
            if bands not in wanted: return report.error(where, f"{name} has the channels {''.join(bands)}. Expected {' or '.join(''.join(b) for b in wanted)}.", f"{name} 的通道是 {''.join(bands)}。应该是 {' 或 '.join(''.join(b) for b in wanted)}。")
            image.load()
            values = np.asarray(image)
            return values.astype(np.float32) / (65535 if values.dtype != np.uint8 else 255)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as why: return report.error(where, f"{name} cannot be read: {plain(why)}", f"{name} 读不了：{plain(why)}")


def look(report, where, kind, values, repeats, height):
    """Whether the numbers in a picture make sense for what it is."""
    name = f"{kind}.webp"
    if kind == "color":
        grey = values[..., :3].mean(-1)
        if grey.std() < 0.01: report.note(where, "The color is nearly the same everywhere.", "颜色贴图几乎是一种颜色。")
        if (grey < 0.04).mean() > 0.10: report.note(where, f"{(grey < 0.04).mean():.0%} of the color is nearly black. Shadows do not belong into the color.", f"颜色贴图有 {(grey < 0.04).mean():.0%} 接近全黑。阴影不要画进颜色贴图。")
        if (grey > 0.95).mean() > 0.10: report.note(where, f"{(grey > 0.95).mean():.0%} of the color is nearly white. Highlights do not belong into the color.", f"颜色贴图有 {(grey > 0.95).mean():.0%} 接近全白。高光不要画进颜色贴图。")
    if kind == "normal":
        slope = values * 2 - 1
        long = np.linalg.norm(slope, axis=-1)
        if slope[..., 2].mean() < 0.5 or abs(slope[..., :2].mean((0, 1))).max() > 0.15 or abs(long - 1).mean() > 0.1:
            report.error(where, "normal.webp is not a normal map in tangent space: it should be mostly light blue. Bake it in tangent space and save it as Non-Color.", "normal.webp 不是切线空间的法线贴图：应该大体是淡蓝色。烘焙时选切线空间，保存时选 Non-Color。")
        elif abs(slope[..., :2]).mean() < 0.004: report.note(where, "The normal map is almost flat.", "法线贴图几乎是平的。")
        if height is not None and height.shape[:2] == slope.shape[:2]:
            level = height if height.ndim == 2 else height[..., 0]
            up, right = np.roll(level, 1, 0) - np.roll(level, -1, 0), np.roll(level, -1, 1) - np.roll(level, 1, 1)
            for channel, rise, english, chinese in ((1, up, "green", "绿"), (0, right, "red", "红")):
                strong = abs(rise) > max(np.quantile(abs(rise), 0.9), 1e-6)
                if strong.sum() < 100 or slope[..., channel][strong].std() < 1e-6: continue
                match = float(np.corrcoef(-rise[strong], slope[..., channel][strong])[0, 1])
                if match < -0.3: report.error(where, f"The {english} channel of normal.webp is the wrong way round, compared with height.webp. Green has to point up (OpenGL). Invert the channel.", f"和 height.webp 对照，normal.webp 的{chinese}色通道反了。绿色要朝上（OpenGL）。把这个通道反相。")
                elif match < 0.1: report.note(where, f"The {english} channel of normal.webp does not follow height.webp.", f"normal.webp 的{chinese}色通道和 height.webp 对不上。")
    if kind == "orm":
        shade, rough, metal = (values[..., i] for i in range(3))
        if rough.std() < 0.02: report.note(where, "The roughness is nearly the same everywhere. Worn, wet and dirty places should differ.", "粗糙度几乎处处一样。磨过的、湿的、脏的地方应该不同。")
        if ((metal > 0.2) & (metal < 0.8)).mean() > 0.35: report.note(where, "Much of the blue channel is neither metal nor not. A surface is one or the other; only edges of rust are in between.", "蓝色通道很多地方不上不下。表面要么是金属要么不是，只有锈的边缘在中间。")
        if shade.mean() < 0.4: report.note(where, "The occlusion in the red channel is very dark. Is it in the right channel? Red is occlusion, green roughness, blue metal.", "红色通道的环境光遮蔽很暗。通道放对了吗？红是遮蔽，绿是粗糙度，蓝是金属度。")
    if repeats and kind == "color":
        for axis, english, chinese in ((1, "left and right", "左右"), (0, "upper and lower", "上下")):
            steps = abs(np.diff(values[..., :3], axis=axis)).mean((1 - axis, 2))
            jump = abs(np.take(values[..., :3], 0, axis) - np.take(values[..., :3], -1, axis)).mean() / max(np.quantile(steps, 0.95), 0.008)
            if jump > 2: (report.error if jump > 4 else report.note)(where, f"The {english} edges of {name} do not seem to fit together. Make it tileable, or take `metres` out if it is not meant to repeat.", f"{name} 的{chinese}两边好像接不上。改成能平铺的；本来就不重复的，删掉 `metres`。")


def material(report, root, name, known, get_originals):
    where, folder = f"materials/{name}", root / "materials" / name
    found = files_of(report, folder, where, ["material.toml", *(f"{kind}.{end}" for kind in KINDS for end in ("webp", "png")), "make.py"])
    data = form(report, found.get("material.toml"), where)
    if data is None: return
    metres, replaces = data.get("metres"), data.get("replaces", [])
    if metres is not None and (type(metres) not in (int, float) or not 0.05 <= metres <= 100): metres = report.error(where, "`metres` must be a number from 0.05 to 100: what one repeat of the picture covers.", "`metres` 要是 0.05 到 100 的数：图案重复一次盖住多少米。")
    if not isinstance(replaces, list) or any(not isinstance(one, str) or one not in known for one in replaces): report.error(where, "`replaces` names an original material that is not in lists/props.csv.", "`replaces` 里有 lists/props.csv 没有的原版材质。")
    if not {"color.webp", "color.png"} & set(found): report.error(where, "color.webp is missing.", "缺少 color.webp。")
    noted = data.get("originals", {})
    if not isinstance(noted, dict): noted = report.error(where, "[originals] is damaged. Run tools/originals.py again.", "[originals] 坏了。重新运行 tools/originals.py。") or {}
    values, memory, full = {}, 0, 0
    for kind in ("height", "color", "normal", "orm", "emission"):
        paths = [found[file] for file in (f"{kind}.webp", f"{kind}.png") if file in found]
        if len(paths) > 1: report.error(where, f"{kind} is there twice, as WebP and as PNG.", f"{kind} 有两份，WebP 和 PNG 只留一份。")
        if not paths:
            if kind in noted: report.error(where, f"{kind} has an original but no picture in the repository. Run tools/originals.py {name}.", f"{kind} 只有大图，仓库里没有对应的图。运行 tools/originals.py {name}。")
            elif kind in ("normal", "orm"): report.note(where, f"There is no {kind}.webp.", f"没有 {kind}.webp。")
            continue
        values[kind] = picture(report, paths[0], where, kind, None, 1.5 * MB, (64, 128, 256, 512, 1024))
        if values[kind] is None: continue
        look(report, where, kind, values[kind], metres is not None, values.get("height"))
        size, original = values[kind].shape[0], noted.get(kind)
        if original is not None:
            if not isinstance(original, dict) or original.get("size") not in (2048, 4096) or not re.fullmatch(r"[0-9a-f]{64}", str(original.get("sha256"))):
                report.error(where, f"[originals] {kind} is damaged. Run tools/originals.py {name}.", f"[originals] 的 {kind} 坏了。运行 tools/originals.py {name}。")
                continue
            if size != 1024: report.error(where, f"{kind} has an original of {original['size']}, so the picture here must have 1024.", f"{kind} 的大图是 {original['size']}，仓库里的图要 1024。")
            elif not originals.ADDRESS.fullmatch(str(original.get("url"))): report.error(where, f"The full-size {kind} is not uploaded. Run tools/originals.py {name} --upload you/openwarband-remaster.", f"{kind} 的大图还没上传。运行 tools/originals.py {name} --upload 你的用户名/openwarband-remaster。")
            elif get_originals: compare(report, where, kind, original, values[kind])
            size = original["size"]
        if kind == "color": full = size
        if kind != "height": memory += size * size * 4 / 3
    if full == 4096 and metres is None: report.note(where, "4096 pixels for one object only. 1024 or 2048 is enough, except for something as large as a house.", "一件物体单独用 4096。除了房子那么大的，1024 或 2048 就够。")
    report.fact(where, f"{full} pixels, {memory / 1e6:.0f} MB of video memory" + (f", {full / metres:.0f} pixels per metre" if metres else ""), f"{full} 像素，占显存 {memory / 1e6:.0f} MB" + (f"，每米 {full / metres:.0f} 像素" if metres else ""))
    return {"pixels": full, "memory": memory}


def compare(report, where, kind, original, small):
    """Downloads the original and makes sure that it is the same picture as the small one."""
    with tempfile.TemporaryDirectory() as folder:
        path = pathlib.Path(folder) / f"{kind}.png"
        try: originals.fetch(original["url"], original["sha256"], path)
        except (OSError, ValueError) as why: return report.error(where, f"The full-size {kind} cannot be downloaded: {plain(why)}", f"{kind} 的大图下载不了：{plain(why)}")
        large = picture(report, path, where, kind, original["size"], originals.MOST_BYTES, (2048, 4096))
    if large is None: return
    again = originals.shrink(kind, (large * 255).astype(np.uint8), original["size"] // 1024).astype(np.float32) / 255
    if again.ndim < small.ndim: small = small[..., 0]
    if again.shape != small.shape or abs(again - small).mean() > 0.03: report.error(where, f"The full-size {kind} is another picture than {kind}.webp. Run tools/originals.py again.", f"{kind} 的大图和 {kind}.webp 不是同一张。重新运行 tools/originals.py。")


def shapes(points, triangles):
    """Which connected piece each triangle belongs to. Corners in the same place count as one."""
    _, same = np.unique(np.round(points, 5), axis=0, return_inverse=True)
    welded = same.reshape(-1)[triangles]
    label = np.arange(welded.max() + 1)
    while True:
        new = label.copy()
        np.minimum.at(new, welded.ravel(), np.repeat(label[welded].min(1), 3))
        new = new[new]
        if (new == label).all(): return welded, label[welded[:, 0]]
        label = new


def surface(report, where, points, normals, triangles, inside):
    """Whether the outside is outside."""
    a, b, c = (points[triangles[:, i]] for i in range(3))
    cross = np.cross(b - a, c - a)
    area = np.linalg.norm(cross, axis=1) / 2
    whole = max(area.sum(), 1e-12)
    if (area < 1e-10).mean() > 0.02: report.note(where, f"{(area < 1e-10).mean():.0%} of the triangles have no area. Merge by distance.", f"{(area < 1e-10).mean():.0%} 的三角形没有面积。按距离合并顶点。")
    if (abs(np.linalg.norm(normals, axis=1) - 1) > 0.1).mean() > 0.001: report.error(where, "Some normals do not have the length 1. Recalculate them and export again.", "有些法线的长度不是 1。重新计算法线再导出。")
    against = area[(cross * normals[triangles].sum(1)).sum(1) < 0].sum() / whole
    if against > 0.01: report.error(where, f"On {against:.0%} of the surface the normals point against the triangles. In Blender: Mesh > Normals > Recalculate Outside, and clear custom normals.", f"{against:.0%} 的表面法线和三角形朝向相反。在 Blender 里：网格 > 法线 > 重新计算外侧，并清除自定义法线。")
    if inside: return
    welded, piece = shapes(points, triangles)
    names, piece = np.unique(piece, return_inverse=True)
    count = len(names)
    edges = np.concatenate([welded[:, [0, 1]], welded[:, [1, 2]], welded[:, [2, 0]]])
    _, back, times = np.unique(edges.min(1).astype(np.int64) * (welded.max() + 1) + edges.max(1), return_inverse=True, return_counts=True)
    closed = np.bincount(np.tile(piece, 3), times[back.reshape(-1)] != 2, count) == 0
    middle, weight = (a + b + c) / 3, np.maximum(np.bincount(piece, area, count), 1e-12)
    arm = middle - (np.stack([np.bincount(piece, middle[:, i] * area, count) for i in range(3)], 1) / weight[:, None])[piece]
    out = np.bincount(piece, (arm * cross).sum(1) / 2, count)
    turned = closed & (out < 0)
    if (share := weight[turned].sum() / whole) > 0.001: report.error(where, f"{turned.sum()} closed pieces ({share:.0%} of the surface) are inside out. In Blender: Mesh > Normals > Recalculate Outside.", f"有 {turned.sum()} 块封闭的部件（占表面 {share:.0%}）里外翻了。在 Blender 里：网格 > 法线 > 重新计算外侧。")
    maybe = weight[~closed & (out < -0.3 * np.bincount(piece, np.linalg.norm(arm, axis=1) * area, count))].sum() / whole
    if maybe > 0.03: report.note(where, f"{maybe:.0%} of the surface seems to face inwards. Correct for the inside of a cup; otherwise recalculate the normals.", f"{maybe:.0%} 的表面像是朝里的。杯子的内壁这样是对的，否则要重新计算法线。")


def unwrap(report, where, points, uvs, triangles, owner, used, aim):
    """How many pixels a metre gets, and whether the picture is stretched."""
    a, b, c = (points[triangles[:, i]] for i in range(3))
    p, q = b - a, c - a
    area = np.linalg.norm(np.cross(p, q), axis=1) / 2
    s, t = (uvs[triangles[:, i]] - uvs[triangles[:, 0]] for i in (1, 2))
    flat = s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0]
    good = (area > 1e-9) & (abs(flat) > 1e-12)
    empty = area[(area > 1e-9) & ~good].sum() / max(area.sum(), 1e-12)
    if empty > 0.02: report.error(where, f"{empty:.0%} of the surface has no room in the UVs, so one pixel is drawn out over it. Unwrap it again.", f"{empty:.0%} 的表面在 UV 里没有面积，一个像素被拉满整片。重新展 UV。")
    if not good.any(): return
    right = (p * t[:, 1:] - q * s[:, 1:])[good] / flat[good, None]
    down = (q * s[:, :1] - p * t[:, :1])[good] / flat[good, None]
    e, f, g = (right * right).sum(1), (right * down).sum(1), (down * down).sum(1)
    root = np.sqrt((e - g) ** 2 + 4 * f * f)
    far, near = np.sqrt((e + g + root) / 2), np.sqrt(np.maximum((e + g - root) / 2, 1e-18))
    share = area[good] / area[good].sum()
    if (stretched := share[far / near > 3].sum()) > 0.08: report.note(where, f"On {stretched:.0%} of the surface the picture is stretched to more than three times its width.", f"{stretched:.0%} 的表面上，贴图被拉长到三倍以上。")
    dense = np.array([one["pixels"] if one else 0 for one in used] + [0])[np.clip(owner[good], -1, len(used))] / np.sqrt(far * near)
    order = np.argsort(dense)
    half, least = (float(dense[order][min(np.searchsorted(np.cumsum(share[order]), at), len(order) - 1)]) for at in (0.5, 0.05))
    report.fact(where, f"{half:.0f} pixels per metre, {least:.0f} at the coarsest", f"每米 {half:.0f} 像素，最稀的地方 {least:.0f}")
    if aim and half < aim * 0.6: report.error(where, f"Only {half:.0f} pixels per metre. Aim for {aim}: scale the UVs up, or use a larger picture.", f"每米只有 {half:.0f} 像素。目标是 {aim}：把 UV 放大，或者用更大的贴图。")
    elif aim and least < aim * 0.4: report.note(where, f"Some places only have {least:.0f} pixels per metre; the aim is {aim}.", f"有些地方每米只有 {least:.0f} 像素，目标是 {aim}。")


def prop(report, root, name, rows, kinds, checked):
    where, folder = f"props/{name}", root / "props" / name
    row = rows.get(name)
    if not row:
        near = next((r["mesh"] for r in rows.values() if name.lower() in (r["mesh"], *r["props"].lower().split())), None)
        return report.error(where, f"{name} is not in lists/props.csv." + (f" The mesh is called {near}." if near else " The folder must have the name of the original mesh, in small letters."), f"lists/props.csv 里没有 {name}。" + (f"网格的名字是 {near}。" if near else "文件夹要用原版网格的名字，全部小写。"))
    kind = kinds.get(name, "other")
    if kind in SKIPPED: return report.error(where, f"Nobody has to make {name}: {kind}.", f"{name} 不用做：{SKIPPED[kind]}。")
    found = files_of(report, folder, where, ["asset.toml", f"{name}.glb", "preview.webp", "make.py"])
    form(report, found.get("asset.toml"), where)
    if "preview.webp" not in found: report.error(where, f"preview.webp is missing. Render it: blender -b -P tools/render.py -- {name}", f"缺少 preview.webp。渲染一张：blender -b -P tools/render.py -- {name}")
    else: preview(report, found["preview.webp"], where)
    if f"{name}.glb" not in found: return report.error(where, f"{name}.glb is missing.", f"缺少 {name}.glb。")
    try: model(report, root, name, row, kind, found[f"{name}.glb"], checked)
    except glb.Bad as why: report.error(where, *why.args)
    except (KeyError, TypeError, IndexError, ValueError, OverflowError, AttributeError, MemoryError, ArithmeticError) as why: report.error(where, f"{name}.glb is damaged ({type(why).__name__}). Export it again with kit.save.", f"{name}.glb 坏了（{type(why).__name__}）。用 kit.save 重新导出。")


def preview(report, path, where):
    if path.stat().st_size > 0.6 * MB: return report.error(where, "preview.webp is larger than 600 kB.", "preview.webp 超过 600 KB。")
    try:
        with Image.open(path, formats=("WEBP",)) as image:
            if not all(400 <= side <= 2400 for side in image.size): report.error(where, "preview.webp must have 400 to 2400 pixels on each side.", "preview.webp 每边要 400 到 2400 像素。")
            elif np.asarray(image.convert("L")).std() < 4: report.error(where, "preview.webp is empty. Render it again.", "preview.webp 是空的。重新渲染。")
    except (OSError, ValueError, SyntaxError) as why: report.error(where, f"preview.webp cannot be read: {plain(why)}", f"preview.webp 读不了：{plain(why)}")


def model(report, root, name, row, kind, path, checked):
    where, file = f"props/{name}", glb.File(path)
    for thing, english, chinese in (("images", "pictures", "贴图"), ("animations", "animations", "动画"), ("skins", "bones", "骨架"), ("cameras", "cameras", "相机")):
        if file.tree[thing]: report.error(where, f"The GLB contains {english}. Export it with kit.save; pictures belong into materials/.", f"GLB 里带着{chinese}。用 kit.save 导出；贴图放进 materials/。")
    materials, used = [str(one.get("name", "")) for one in file.tree["materials"]], []
    for title in materials:
        short = re.sub(r"\.\d+$", "", title).removeprefix("materials/")
        if not title.startswith("materials/") or not NAME.fullmatch(short) or not (root / "materials" / short).is_dir():
            report.error(where, f"The material {plain(title, 60)!r} is unknown. Name it materials/<name>, with a folder of that name in materials/.", f"不认识材质 {plain(title, 60)!r}。名字写成 materials/<名字>，并在 materials/ 里有同名文件夹。")
            used.append(None)
            continue
        if title != f"materials/{short}": report.error(where, f"The material {plain(title, 60)} has a number at the end. Use materials/{short} for all pieces.", f"材质 {plain(title, 60)} 末尾带编号。所有部件都用 materials/{short}。")
        used.append(checked(short))
    levels = {}
    for title, *shape in file.meshes():
        if title not in {name + level for level in LEVELS}: report.error(where, f"The object {plain(title, 60)!r} has a wrong name. Expected {name}, {name}.lod1, {name}.lod2 and perhaps {name}.lod3.", f"物体 {plain(title, 60)!r} 名字不对。应该是 {name}、{name}.lod1、{name}.lod2，可以再有 {name}.lod3。")
        elif title in levels: report.error(where, f"{title} is there twice.", f"{title} 有两个。")
        else: levels[title] = shape
    for level in LEVELS[:3]:
        if name + level not in levels: report.error(where, f"{name + level} is missing. Every prop needs the full model, .lod1 and .lod2.", f"缺少 {name + level}。每件都要有完整模型、.lod1 和 .lod2。")
    if name not in levels: return
    low, high = (np.array(corner) for corner in box(row))
    allowed = np.maximum(0.03, 0.03 * (high - low))
    counts, last, size = [], 0, budget(row, kind)
    for level in LEVELS:
        if name + level not in levels: continue
        points, normals, uvs, triangles, owner = levels[name + level]
        here, count = name + level, len(triangles)
        lows, highs = points[triangles].min((0, 1)), points[triangles].max((0, 1))
        off = np.maximum(abs(lows - low), abs(highs - high))
        room = allowed if not level else allowed * 2
        if (off > room).any():
            axis = int((off - room).argmax())
            turned = np.maximum(abs(-highs[:2] - low[:2]), abs(-lows[:2] - high[:2]))
            fits = bool((turned <= room[:2]).all() and off[2] <= room[2])
            report.error(here, f"On the {'xyz'[axis]} axis it reaches from {lows[axis]:.3f} to {highs[axis]:.3f}, and the original from {low[axis]:.3f} to {high[axis]:.3f}. {room[axis] * 100:.0f} cm of difference are allowed." + " It fits when turned by 180°: the front has to be -Y in Blender." * fits,
                         f"{'xyz'[axis]} 轴上从 {lows[axis]:.3f} 到 {highs[axis]:.3f}，原版从 {low[axis]:.3f} 到 {high[axis]:.3f}。最多差 {room[axis] * 100:.0f} 厘米。" + "转 180° 就对得上：在 Blender 里正面要朝 -Y。" * fits)
        if not level:
            report.fact(where, f"the box around it differs from the original by {off.max() * 100:.1f} cm at most", f"外框和原版最多差 {off.max() * 100:.1f} 厘米")
            few, many = BUDGETS[size]
            if count > many: report.error(here, f"{count:,} triangles. {many:,} is the most for this kind of object.", f"{count:,} 个三角形。这类物体最多 {many:,}。")
            elif count < few: report.note(here, f"{count:,} triangles; {few:,} and more is usual for this kind. Fine if it is a plain shape, otherwise the outline may look angular.", f"{count:,} 个三角形，这类一般在 {few:,} 以上。形状本来就简单的没关系，否则轮廓会有棱角。")
            surface(report, here, points, normals, triangles, size == "interior")
            unwrap(report, where, points, uvs, triangles, owner, used, 0 if kind == "map_icons" else 512 if size in ("building", "interior") else 1024)
        elif last and not 0.15 <= count / last <= 0.5: report.error(here, f"{count:,} triangles after {last:,}. Each level should have about a third of the one before.", f"上一级 {last:,} 个三角形，这一级 {count:,} 个。每级大约是上一级的三分之一。")
        if (owner < 0).any() or owner.max() >= len(materials): report.error(here, "Some triangles have no material.", "有些三角形没有材质。")
        counts.append(f"{count:,}")
        last = count
    memory = sum(one["memory"] for one in {id(one): one for one in used if one}.values())
    report.fact(where, f"{' → '.join(counts)} triangles, {path.stat().st_size / 1000:.0f} kB, {len(materials)} materials with {memory / 1e6:.0f} MB of video memory", f"{' → '.join(counts)} 个三角形，{path.stat().st_size / 1000:.0f} KB，{len(materials)} 种材质，占显存 {memory / 1e6:.0f} MB")


def changed(report, root, base):
    """Props and materials that differ from another commit. Files that never belong here are named at once."""
    done = subprocess.run(["git", "-C", str(root), "diff", "--name-only", "-z", "--no-renames", f"{base}...HEAD", "--"], capture_output=True, timeout=120)
    if done.returncode: sys.exit(done.stderr.decode(errors="replace"))
    props, materials, others = set(), set(), []
    for name in filter(None, done.stdout.decode(errors="replace").split("\0")):
        path, parts = root / name, name.split("/")
        if path.is_symlink(): report.error(plain(name), "This is a link. Only plain files are accepted.", "这是链接。只收普通文件。")
        elif path.suffix.lower() in NOT_HERE and path.exists(): report.error(plain(name), "Files of this kind are not kept here. Files of the game never are.", "仓库里不放这种文件。游戏的文件更不能放。")
        elif path.is_file() and path.stat().st_size > glb.MOST_BYTES: report.error(plain(name), "The file is larger than 8 MB.", "文件超过 8 MB。")
        if parts[0] in ("props", "materials") and len(parts) > 2:
            if not NAME.fullmatch(parts[1]): report.error(plain("/".join(parts[:2])), "A folder has a name of small letters, digits and _.", "文件夹名只用小写字母、数字和 _。")
            elif (root / parts[0] / parts[1]).is_dir(): (props if parts[0] == "props" else materials).add(parts[1])
        else: others.append(name)
    if (props or materials) and others: report.note(plain(", ".join(others), 200), "Changes outside of props/ and materials/. The reviewer reads them line by line.", "改了 props/ 和 materials/ 以外的文件。审查的人要逐行看。")
    if len(props) > 1: report.note("props", f"{len(props)} props in one pull request. One is easier to review.", f"一个 PR 里有 {len(props)} 件物体。一件一个更好审查。")
    return props, materials


def main(options):
    report, root = Report(), options.root.resolve()
    rows, kinds = {row["mesh"]: row for row in table("props")}, categories("prop")
    known = {one for row in rows.values() for one in row["materials"].split()}
    folders = {}
    for kind in ("props", "materials"):
        names = folders[kind] = {path.name for path in (root / kind).glob("*") if path.is_dir() and not path.name.startswith(".")}
        for name in sorted(names):
            if name != name.lower(): report.error(f"{kind}/{plain(name)}", "Names are written in small letters. On Windows, two names that differ only in capital letters overwrite each other.", "名字一律小写。Windows 不分大小写，只差大小写的两个会互相覆盖。")
    if options.changed: props, materials = changed(report, root, options.changed)
    elif options.all: props, materials = folders["props"], folders["materials"]
    else:
        props, materials = (set(options.names) & folders[kind] for kind in ("props", "materials"))
        for name in sorted(set(options.names) - props - materials): report.error(plain(name), "There is no such folder in props/ or materials/.", "props/ 和 materials/ 里都没有这个文件夹。")
    seen = {}

    def checked(name):
        if name not in seen: seen[name] = material(report, root, name, known, options.originals)
        return seen[name]

    for name in sorted(materials): checked(name)
    for name in sorted(props): prop(report, root, name, rows, kinds, checked)
    for where, what in report.facts: print(f"{where}: {what}")
    for kind, where, what in report.lines: print(f"{kind}  {where}: {what}")
    print(say(f"\n{len(props)} props and {len(seen)} materials checked, {report.wrong} errors.", f"\n检查了 {len(props)} 件物体、{len(seen)} 种材质，{report.wrong} 处错误。"))
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        def cell(text): return re.sub(r"([\\`*_\[\]<>|#@!&])", r"\\\1", text).replace("\n", " ")
        with open(summary, "a", encoding="utf-8") as out:
            out.write("| | | |\n|---|---|---|\n" + "".join(f"| {cell(kind)} | {cell(where)} | {cell(what)} |\n" for kind, where, what in [*report.lines, *(("", *fact) for fact in report.facts)]))
    return 1 if report.wrong else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("names", nargs="*")
    options.add_argument("--all", action="store_true")
    options.add_argument("--changed", metavar="COMMIT")
    options.add_argument("--originals", action="store_true")
    options.add_argument("--root", type=pathlib.Path, default=HOME, help=argparse.SUPPRESS)
    options = options.parse_args()
    if not (options.names or options.all or options.changed): sys.exit(__doc__)
    sys.exit(main(options))
