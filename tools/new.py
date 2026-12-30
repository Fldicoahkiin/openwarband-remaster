#!/usr/bin/env python3
"""Starts a new prop or material: makes its folder with a form to fill in, and for a prop a script to begin with.
新建一件物体或一种材质：建好文件夹和要填的表；物体另有一个可以接着写的建模脚本。

  python tools/new.py bucket_b                 props/bucket_b/asset.toml, make.py
  python tools/new.py --material tarred_rope   materials/tarred_rope/material.toml"""

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import HOME, NAME, box, gh, say, stop, table

FORM = '''# The name players will see in the credits. 玩家在致谢里看到的名字。
author = {author}
# Your name on GitHub. 你的 GitHub 用户名。
github = {github}
# CC-BY-4.0: anyone may use it and has to name you. CC0-1.0: anyone may use it. 前一种用了要署你的名，后一种随便用。
license = "CC-BY-4.0"
# Programs you worked with. 用了什么软件。
made_with = ""
# Which AI did what, with the name of the tool. "none" if there was no AI. 哪个 AI 做了什么，写工具名；没用就写 "none"。
ai = ""
# Anything the reviewer should know. 想告诉审查的人的话。
notes = ""
'''
SOURCES = '''
# One block for everything you did not make yourself. The license must allow everybody to pass it on.
# 不是自己做的素材，每样写一段。许可证要允许任何人再分发。
# [[sources]]
# name = ""
# author = ""
# url = ""
# license = "CC0-1.0"
'''
MATERIAL = '''
# How many metres one repeat of the picture covers. Take this line out if the picture is for one object only.
# 图案重复一次盖住多少米。只给一件物体用、不重复的贴图，删掉这一行。
metres = 2.0
# Original materials it can stand in for, on objects that nobody has remade. Names are in lists/props.csv.
# 还没重做的物体上，它能代替哪些原版材质。名字在 lists/props.csv 里。
replaces = []
'''
MAKE = '''"""Builds {mesh}.glb. Run from the root of the repository: blender -b --python-exit-code 1 -P props/{mesh}/make.py"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
import kit

# The original reaches from {low} to {high}. Metres, front is -Y, Z is up.
LOW, HIGH = {low}, {high}


def build(level):
    """Returns the pieces. Level 0 is the full model; 1, 2 and 3 are for looking from further away."""
    return [kit.box("block", LOW, HIGH, "old_planks", bevel=0.01 if level == 0 else 0)]


kit.save("{mesh}", build)
'''


def write(path, text):
    if path.exists(): stop(f"{path.relative_to(HOME)} exists already.", f"{path.relative_to(HOME)} 已经有了。")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(path.relative_to(HOME))


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("name")
    options.add_argument("--material", action="store_true")
    options = options.parse_args()
    name = options.name
    if not NAME.fullmatch(name): stop("A name has only small letters, digits and _.", "名字只用小写字母、数字和 _。")
    login = (gh("api", "user", "--jq", ".login") or "").strip()
    form = FORM.format(author=json.dumps(login), github=json.dumps(login))
    if options.material: write(HOME / "materials" / name / "material.toml", form + MATERIAL + SOURCES)
    else:
        row = next((row for row in table("props") if row["mesh"] == name), None)
        if not row: stop(f"{name} is not in lists/props.csv.", f"lists/props.csv 里没有 {name}。")
        low, high = (tuple(corner) for corner in box(row))
        write(HOME / "props" / name / "asset.toml", form + SOURCES)
        write(HOME / "props" / name / "make.py", MAKE.format(mesh=name, low=low, high=high))
