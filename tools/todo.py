#!/usr/bin/env python3
"""Finds something to make. Needs Python 3.11 and nothing else, and asks GitHub what is taken.
找一件可以做的。只需要 Python 3.11，会去 GitHub 上查哪些已经有人在做。

  python tools/todo.py                                The next ten that nobody works on, most wanted first
                                                      接下来最该做、还没人做的十件
  python tools/todo.py --scene scn_town_1_tavern      Everything in one scene, and what is missing
                                                      一个场景里的全部物体，还差哪些
  python tools/todo.py --category furniture           One category from lists/categories.csv    只看一类
  python tools/todo.py bucket_b                       All about one object, and whether it is free
                                                      一件物体的全部数据，有没有人在做"""

import argparse
import collections
import json
import os
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import BUDGETS, CLAIM, HOME, PROPS, REMAKE, REPOSITORY, SKIPPED, box, budget, categories, chinese, gh, say, stop, table


def taken():
    """What has an open claim or pull request: name to (state, number). None if GitHub does not answer."""
    out = {}
    for page in range(1, 11):
        path = f"repos/{REPOSITORY}/issues?state=open&sort=created&direction=asc&per_page=100&page={page}"
        text = gh("api", path, timeout=20)
        if text is None:
            request = urllib.request.Request(f"https://api.github.com/{path}", headers={"Accept": "application/vnd.github+json", "User-Agent": "openwarband-remaster"})
            try: text = urllib.request.urlopen(request, timeout=20).read(20_000_000)
            except OSError: return None
        things = json.loads(text)
        for thing in things:
            title = str(thing.get("title", "")).strip()
            found = CLAIM.fullmatch(title) or REMAKE.fullmatch(title)
            if not found: continue
            name = found[1].lower()
            state = "review" if "pull_request" in thing else "claimed"
            if name not in out or state == "review" and out[name][0] == "claimed": out[name] = state, int(thing["number"])
        if len(things) < 100: break
    return out


STATES = {"done": "已完成", "review": "审查中", "claimed": "有人在做", "open": "等人认领", "skip": "不用做"}


def main(options):
    rows, kinds = {row["mesh"]: row for row in table("props")}, categories("prop")
    busy = taken()
    if busy is None: print(say("GitHub did not answer, so claims are not shown. Look before you start: ", "GitHub 没有回答，看不到谁认领了什么。动手前先看：") + f"https://github.com/{REPOSITORY}/issues\n", file=sys.stderr)

    def state(mesh):
        if kinds[mesh] in SKIPPED: return "skip"
        if (HOME / "props" / mesh / f"{mesh}.glb").exists(): return "done"
        return (busy or {}).get(mesh, ("open",))[0]

    def line(mesh, count):
        low, high = box(rows[mesh])
        size = " × ".join(f"{b - a:.2f}" for a, b in zip(low, high))
        kind = PROPS.get(kinds[mesh], kinds[mesh]) if chinese() else kinds[mesh]
        print(f"{count:>6}  {mesh:<34} {size:<22} {say(state(mesh), STATES[state(mesh)]):<8} {kind}")

    if options.mesh:
        mesh = options.mesh.lower()
        mesh = next((row["mesh"] for row in rows.values() if mesh in row["props"].lower().split()), mesh)
        if mesh not in rows: stop(f"{mesh} is not in lists/props.csv.", f"lists/props.csv 里没有 {mesh}。")
        row, (low, high) = rows[mesh], box(rows[mesh])
        few, many = BUDGETS[budget(row, kinds[mesh])]
        where = [r for r in table("scenes") if r["mesh"] == mesh]
        number = (busy or {}).get(mesh)
        facts = [("state", "状态", say(state(mesh), STATES[state(mesh)]) + (f"  https://github.com/{REPOSITORY}/issues/{number[1]}" if number else "")),
                 ("category", "分类", say(kinds[mesh], (PROPS | SKIPPED)[kinds[mesh]])),
                 ("smallest corner x y z", "最小角 x y z", " ".join(f"{v:.3f}" for v in low)), ("largest corner x y z", "最大角 x y z", " ".join(f"{v:.3f}" for v in high)),
                 ("size x y z", "长宽高 x y z", " ".join(f"{b - a:.3f}" for a, b in zip(low, high))),
                 ("triangles to aim for", "面数范围", f"{few:,} – {many:,}"), ("original triangles", "原来的面数", row["triangles"]),
                 ("original materials", "原来的材质", row["materials"]), ("original textures", "原来的贴图", row["textures"]),
                 ("people bump into it", "会挡人", say("yes" if row["body"] else "no", "是" if row["body"] else "否")),
                 ("placed", "放了几个", f"{row['placed']} · " + " ".join(f"{r['scene']}×{r['count']}" for r in where[:5]) + (" …" if len(where) > 5 else ""))]
        for english, chinese_text, value in facts: print(f"{say(english, chinese_text)}: {value}")
        return 0 if state(mesh) == "open" else 3
    if options.scene:
        here = [(r["mesh"], int(r["count"])) for r in table("scenes") if r["scene"] == options.scene]
        if not here: stop(f"{options.scene} is not in lists/scenes.csv.", f"lists/scenes.csv 里没有 {options.scene}。")
        here = [(mesh, count) for mesh, count in here if state(mesh) != "skip"]
        for mesh, count in here: line(mesh, count)
        tally = collections.Counter(state(mesh) for mesh, _ in here)
        print(say(f"\n{tally['done']} of {len(here)} are done, {tally['review'] + tally['claimed']} are being made, {tally['open']} are free.", f"\n{len(here)} 种里做好 {tally['done']} 种，有人在做 {tally['review'] + tally['claimed']} 种，还没人做 {tally['open']} 种。"))
        return 0
    order = []
    for step in table("order"):
        order += [r["mesh"] for r in table("scenes") if r["scene"] == step["scene"]]
    order += rows
    picks = [mesh for mesh in dict.fromkeys(order) if state(mesh) == "open" and rows[mesh]["used_as"] != "icon" and options.category in (None, kinds[mesh])]
    for mesh in picks[:options.count]: line(mesh, int(rows[mesh]["placed"]))
    return 0


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("mesh", nargs="?")
    options.add_argument("--scene")
    options.add_argument("--category", choices=PROPS)
    options.add_argument("--count", type=int, default=10)
    sys.exit(main(options.parse_args()))
