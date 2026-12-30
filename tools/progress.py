#!/usr/bin/env python3
"""Counts what is finished, in review, claimed and free, and builds the page that shows it. Needs numpy and Pillow.
统计做完的、审查中的、有人在做的和没人做的，并生成展示它们的网页。需要 numpy 和 Pillow。

  python tools/progress.py                  Asks GitHub with the command line gh, and writes site-build/
                                            用 gh 问 GitHub，写出 site-build/
  python tools/progress.py --activity FILE  Takes the answers of GitHub from a file instead    改从文件读 GitHub 的回答
  python tools/progress.py --offline        Only what is in the repository    只看仓库里的

To look at the page: python -m http.server -d site-build    查看网页：python -m http.server -d site-build"""

import argparse
import collections
import datetime
import json
import pathlib
import re
import shutil
import sys
import tomllib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import Image

import glb
import originals
from common import BUDGETS, CLAIM, HOME, LEVELS, NAME, PROPS, REPOSITORY, SKIPPED, TEXTURES, box, budget, categories, gh, material_name, stop, table

LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:\[bot\])?")
PULLS = """query($owner: String!, $name: String!, $after: String) { repository(owner: $owner, name: $name) {
  pullRequests(states: [OPEN, MERGED], first: 50, after: $after, orderBy: {field: CREATED_AT, direction: ASC}) { pageInfo { hasNextPage endCursor }
    nodes { number state author { login } files(first: 50) { nodes { path } } reviews(first: 30, states: [APPROVED]) { nodes { author { login } } } } } } }"""
ISSUES = """query($owner: String!, $name: String!, $after: String) { repository(owner: $owner, name: $name) {
  issues(states: [OPEN], first: 100, after: $after, orderBy: {field: CREATED_AT, direction: ASC}) { pageInfo { hasNextPage endCursor }
    nodes { number title author { login } } } } }"""


def ask(query, what):
    owner, name = REPOSITORY.split("/")
    after, out = None, []
    while True:
        text = gh("api", "graphql", "-f", f"query={query}", "-f", f"owner={owner}", "-f", f"name={name}", *(["-f", f"after={after}"] if after else []))
        if text is None: stop("GitHub did not answer. Run `gh auth login`, or use --offline.", "GitHub 没有回答。运行 `gh auth login`，或者加 --offline。")
        page = json.loads(text)["data"]["repository"][what]
        out += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]: return out
        after = page["pageInfo"]["endCursor"]


def login(person):
    name = (person or {}).get("login") or ""
    return name if LOGIN.fullmatch(name) else ""


def touched(pull):
    """Props that a pull request changes."""
    parts = [file["path"].split("/") for file in pull["files"]["nodes"]]
    return {part[1] for part in parts if len(part) > 2 and part[0] == "props" and NAME.fullmatch(part[1])}


def finished(name):
    """Facts about a prop in the repository: triangles of each level, video memory, who made it."""
    folder = HOME / "props" / name
    tree = glb.File(folder / f"{name}.glb").tree
    counts = {node["name"]: sum(tree["accessors"][piece["indices"]]["count"] // 3 for piece in tree["meshes"][node["mesh"]]["primitives"]) for node in tree["nodes"] if "mesh" in node}
    memory = 0
    for material in filter(None, (material_name(material["name"]) for material in tree["materials"])):
        place, large = HOME / "materials" / material, originals.noted(material)
        for kind in ("color", "normal", "orm", "emission"):
            picture = next((path for path in (place / f"{kind}.webp", place / f"{kind}.png") if path.exists()), None)
            if not picture: continue
            with Image.open(picture) as image: memory += (large[kind]["size"] if kind in large else image.width) ** 2 * 4 / 3
    form = tomllib.loads((folder / "asset.toml").read_text(encoding="utf-8"))
    return {"triangles": [counts[name + level] for level in LEVELS if name + level in counts], "memory": round(memory / 1e6), "author": form["author"], "github": form["github"]}


def share(done, total): return {"done": done, "total": total, "share": round(done / total, 4) if total else 0}


def gather(pulls, issues):
    rows, kinds = table("props"), categories("prop")
    review, claimed = {}, {}
    for pull in pulls:
        if pull["state"] == "OPEN":
            for name in touched(pull): review.setdefault(name, (pull["number"], login(pull["author"])))
    for issue in issues:
        if found := CLAIM.fullmatch(issue["title"].strip()): claimed.setdefault(found[1].lower(), (issue["number"], login(issue["author"])))
    items, made, names = [], collections.Counter(), {}
    for row in rows:
        name, kind = row["mesh"], kinds[row["mesh"]]
        if kind in SKIPPED: continue
        low, high = box(row)
        item = {"name": name, "category": kind, "state": "open", "size": [round(b - a, 2) for a, b in zip(low, high)], "placed": int(row["placed"]),
                "scenes": int(row["scenes"]), "aim": BUDGETS[budget(row, kind)], "original": int(row["triangles"])}
        if (HOME / "props" / name / f"{name}.glb").exists():
            item |= {"state": "done", **finished(name)}
            made[item["github"].lower()] += 1
            names[item["github"].lower()] = item["github"], item["author"]
        elif name in review: item |= {"state": "review", "number": review[name][0], "github": review[name][1]}
        elif name in claimed: item |= {"state": "claimed", "number": claimed[name][0], "github": claimed[name][1]}
        items.append(item)
    reviewed = collections.Counter()
    for pull in pulls:
        if pull["state"] != "MERGED" or not touched(pull): continue
        for person in {login(one["author"]) for one in pull["reviews"]["nodes"]} - {"", login(pull["author"])}:
            reviewed[person.lower()] += 1
            names.setdefault(person.lower(), (person, person))
    state = {item["name"]: item["state"] for item in items}
    scenes = collections.defaultdict(dict)
    for row in table("scenes"):
        if row["mesh"] in state: scenes[row["scene"]][row["mesh"]] = int(row["count"])

    def tally(some):
        done = [item for item in some if item["state"] == "done"]
        return {"kinds": share(len(done), len(some)), "placed": share(sum(item["placed"] for item in done), sum(item["placed"] for item in some))}

    groups = collections.defaultdict(list)
    for item in items: groups[item["category"]].append(item)
    pictures = collections.Counter(categories("texture").values())
    return {
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "repository": REPOSITORY,
        "total": tally(items) | {"states": {name: sum(one == name for one in state.values()) for name in ("done", "review", "claimed", "open")}},
        "categories": [{"id": kind, "en": "workshops, stalls and tools" if kind == "workshops" else kind.replace("_", " "), "zh": PROPS[kind], **tally(groups[kind])} for kind in PROPS],
        "first": [step | {"missing": [name for name in scenes[step["scene"]] if state[name] != "done"]} for step in table("order")],
        "scenes": [{"id": scene, "kinds": share(sum(state[name] == "done" for name in here), len(here)), "placed": share(sum(count for name, count in here.items() if state[name] == "done"), sum(here.values()))} for scene, here in scenes.items()],
        "people": sorted(({"github": names[who][0], "author": names[who][1], "made": made[who], "reviewed": reviewed[who]} for who in names), key=lambda person: (-person["made"], -person["reviewed"], person["github"].lower())),
        "textures": [{"id": kind, "en": kind.replace("_", " "), "zh": TEXTURES[kind], "total": pictures[kind]} for kind in TEXTURES],
        "items": items,
    }, scenes


def badge(part):
    text = f"{part['share']:.1%}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="150" height="20" role="img" aria-label="scenes remade: {text}"><title>scenes remade: {text}</title>
<rect width="150" height="20" rx="3" fill="#3a3f44"/><path d="M98 0h49a3 3 0 0 1 3 3v14a3 3 0 0 1-3 3H98z" fill="#2f7a68"/>
<g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" text-anchor="middle"><text x="49" y="14">scenes remade</text><text x="124" y="14">{text}</text></g></svg>
"""


def write(folder, data, scenes):
    if folder.exists(): shutil.rmtree(folder)
    shutil.copytree(HOME / "site", folder)
    (folder / "previews").mkdir()
    for item in data["items"]:
        if item["state"] != "done": continue
        # The upper left quarter is the view from the front.
        with Image.open(HOME / "props" / item["name"] / "preview.webp") as image:
            image.convert("RGB").crop((0, 0, image.width // 2, image.height // 2)).resize((400, 400), Image.LANCZOS).save(folder / "previews" / f"{item['name']}.webp", quality=80)
    for name, value in (("progress", data), ("scenes", scenes)): (folder / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (folder / "badge.svg").write_text(badge(data["total"]["placed"]), encoding="utf-8")


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--activity", type=pathlib.Path)
    options.add_argument("--offline", action="store_true")
    options = options.parse_args()
    if options.offline: pulls, issues = [], []
    elif options.activity: pulls, issues = (json.loads(options.activity.read_text(encoding="utf-8"))[kind] for kind in ("pulls", "issues"))
    else: pulls, issues = ask(PULLS, "pullRequests"), ask(ISSUES, "issues")
    data, scenes = gather(pulls, issues)
    write(HOME / "site-build", data, scenes)
    print("site-build/: " + ", ".join(f"{state} {count}" for state, count in data["total"]["states"].items()) + f", {data['total']['placed']['share']:.1%}")
