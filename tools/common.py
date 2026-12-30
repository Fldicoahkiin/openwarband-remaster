"""What the tools share: the folders, the lists, and messages in both languages."""

import csv
import locale
import os
import pathlib
import re
import subprocess
import sys

HOME = pathlib.Path(__file__).resolve().parent.parent
NAME = re.compile(r"[a-z0-9_]{1,63}")
REPOSITORY = "Fldicoahkiin/openwarband-remaster"
# Titles of issues and pull requests that belong to one prop.
CLAIM = re.compile(r"claim: *([a-z0-9_]{1,63})", re.I)
REMAKE = re.compile(r"feat: remake ([a-z0-9_]{1,63})")
LEVELS = ("", ".lod1", ".lod2", ".lod3")

# Kinds of props and textures in lists/categories.csv, with their Chinese names.
PROPS = {
    "furniture": "家具", "containers": "容器", "food_and_goods": "食物和杂物", "lights": "灯火",
    "fences": "围栏和路障", "doors": "门和闸", "houses": "房屋", "castles": "城堡和城墙",
    "interiors": "室内", "siege": "攻城器械", "carts_and_ships": "车和船", "workshops": "作坊、摊位和工具",
    "cloth": "旗帜和布", "nature": "石头和自然", "ruins": "废墟", "map_icons": "大地图图标", "other": "其他",
}
TEXTURES = {
    "props": "场景物体", "ground": "地面", "plants": "植物", "sky_and_water": "天空和水", "armor": "盔甲和衣服",
    "weapons_and_shields": "武器和盾", "horses": "马", "faces_and_hair": "人的脸和头发", "banners": "旗帜",
    "interface": "界面", "effects": "特效", "map": "大地图",
}
# Rows of these kinds are in the list and nobody has to make them.
SKIPPED = {"invisible": "看不见的辅助物和假影子", "low_copy": "低画质时用的缩小副本"}

# Triangles of the full model, from few to many.
BUDGETS = {
    "small": (500, 3_000), "medium": (3_000, 10_000), "large": (10_000, 40_000),
    "building": (20_000, 150_000), "interior": (20_000, 400_000),
}


def chinese():
    choice = os.environ.get("REMASTER_LANG") or (locale.getlocale()[0] or "") + os.environ.get("LANG", "")
    return choice.lower().startswith(("zh", "chinese"))


def say(english, chinese_text):
    """Both languages on GitHub, the one of the system elsewhere. REMASTER_LANG=en or zh decides."""
    if os.environ.get("CI") and "REMASTER_LANG" not in os.environ: return f"{english}\n    {chinese_text}"
    return chinese_text if chinese() else english


def stop(english, chinese_text):
    sys.exit(say(english, chinese_text))


def plain(text, most=120):
    """Words from a file of somebody else, on one line and without control characters."""
    text = "".join(c if c.isprintable() else " " for c in str(text))
    return text if len(text) <= most else text[:most] + "…"


def inside(path, folder):
    """The path, if it stays in the folder after every link and .. is followed."""
    if not path.resolve().is_relative_to(folder.resolve()): stop(f"{plain(path)} lies outside of {folder.name}/.", f"{plain(path)} 不在 {folder.name}/ 里。")
    return path


def material_name(title):
    """`old_planks` for a material called materials/old_planks, and None for any other name. Blender may add .001."""
    found = re.fullmatch(r"materials/([a-z0-9_]{1,63})(?:\.\d{3})?", title)
    return found and found[1]


def table(name, root=HOME):
    with (root / "lists" / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def categories(kind, root=HOME):
    return {row["name"]: row["category"] for row in table("categories", root) if row["kind"] == kind}


def box(row):
    """The two corners of a mesh in metres, as Blender shows them: front is -Y, Z is up."""
    return [[float(row[f"{end}_{axis}"]) for axis in "xyz"] for end in ("min", "max")]


def budget(row, category):
    """Which range of BUDGETS a mesh belongs to."""
    low, high = box(row)
    longest = max(b - a for a, b in zip(low, high))
    if category == "interiors": return "interior"
    if longest < 0.45: return "small"
    if category in ("houses", "castles", "ruins") and longest >= 3: return "building"
    if category in ("furniture", "containers", "cloth", "lights", "map_icons") or longest < 2.6: return "medium"
    if category in ("food_and_goods", "nature", "other") and longest < 8: return "medium"
    return "large"


def gh(*words, timeout=60):
    """Runs the GitHub command line. Every word is one argument, and nothing goes through a shell."""
    try: done = subprocess.run(["gh", *words], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired): return None
    return done.stdout if done.returncode == 0 else None
