#!/usr/bin/env python3
"""Moves the full-size pictures of a material between your computer, the repository and GitHub. Needs numpy and Pillow.
在自己电脑、仓库和 GitHub 之间搬材质的大图。需要 numpy 和 Pillow。

  python tools/originals.py old_planks
      Takes originals/old_planks/color.png, normal.png, orm.png (and height.png, emission.png if there are any), writes
      them into materials/old_planks/ with 1024 pixels, and notes size and checksum in material.toml.
      读 originals/old_planks/ 里的 color.png、normal.png、orm.png（height.png、emission.png 可有可无），
      缩成 1024 像素存进 materials/old_planks/，并把大小和校验值写进 material.toml。

  python tools/originals.py old_planks --upload you/openwarband-remaster
      Puts the full-size pictures into the release `originals` of your fork and writes the addresses into material.toml.
      把大图传到你自己 fork 的 Release `originals`，并把地址写进 material.toml。

  python tools/originals.py old_planks --download
      Fetches them again, for example to review or change a material of somebody else.
      再下载回来，例如审查或修改别人的材质时。

  python tools/originals.py --collect owner/openwarband-remaster
      Run by a workflow after merging: copies pictures that are still in forks into this repository's own release.
      合并以后由工作流运行：把还在别人 fork 里的大图搬进本仓库自己的 Release。

Pictures up to 1024 pixels need no upload: what is in the repository is the original.
不超过 1024 像素的图不用上传，仓库里的就是原件。"""

import argparse
import hashlib
import pathlib
import re
import sys
import tomllib
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import HOME, NAME, gh, inside, plain, say, stop

KINDS = ("color", "normal", "orm", "height", "emission")
INSIDE = 1024
MOST_SIDE = 4096
MOST_BYTES = 100 * 1024 * 1024
ADDRESS = re.compile(r"https://github\.com/[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}/releases/download/[A-Za-z0-9._-]{1,80}/[A-Za-z0-9._-]{1,120}")


class OnlyGitHub(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, address):
        parts = urllib.parse.urlsplit(address)
        if parts.scheme != "https" or not (parts.hostname == "github.com" or (parts.hostname or "").endswith(".githubusercontent.com")):
            raise urllib.error.URLError(f"sent on to {plain(parts.hostname)}")
        return super().redirect_request(request, file, code, message, headers, address)


def fetch(address, checksum, path, folder):
    """Downloads one picture from a release on GitHub into `folder`, and keeps it only if the checksum is right."""
    inside(path, folder)
    if not ADDRESS.fullmatch(address): raise ValueError(say("only files in a release on github.com are accepted", "只接受 github.com 的 Release 里的文件"))
    found, size = hashlib.sha256(), 0
    path.parent.mkdir(parents=True, exist_ok=True)
    part = inside(path.with_suffix(".part"), folder)
    with urllib.request.build_opener(OnlyGitHub).open(address, timeout=60) as answer, part.open("wb") as out:
        while piece := answer.read(1 << 20):
            size += len(piece)
            if size > MOST_BYTES: raise ValueError(say("more than 100 MB", "超过 100 MB"))
            found.update(piece)
            out.write(piece)
    if found.hexdigest() != checksum: raise ValueError(say(f"the checksum is {found.hexdigest()}, and material.toml says {plain(checksum)}", f"校验值是 {found.hexdigest()}，material.toml 里写的是 {plain(checksum)}"))
    part.replace(path)


def entries(data):
    """The part [originals] of a form that a stranger may have written, with nothing in it but what belongs there.
    Raises ValueError otherwise."""
    noted = data.get("originals", {})
    if not isinstance(noted, dict): raise ValueError(say("[originals] is damaged", "[originals] 坏了"))
    for kind, original in noted.items():
        if kind not in KINDS: raise ValueError(say(f"[originals] has the unknown name {plain(kind, 40)!r}; only {', '.join(KINDS)} are accepted", f"[originals] 里有不认识的名字 {plain(kind, 40)!r}，只收 {'、'.join(KINDS)}"))
        if not isinstance(original, dict) or set(original) != {"size", "sha256", "url"} or original["size"] not in (2048, 4096) or not re.fullmatch(r"[0-9a-f]{64}", str(original["sha256"])) or not isinstance(original["url"], str):
            raise ValueError(say(f"[originals] {kind} is damaged", f"[originals] 的 {kind} 坏了"))
    return noted


def noted(name):
    path = inside(HOME / "materials" / name / "material.toml", HOME / "materials")
    try: return entries(tomllib.loads(path.read_text(encoding="utf-8")))
    except ValueError as why: stop(f"materials/{name}/material.toml: {why}. Run tools/originals.py {name} again.", f"materials/{name}/material.toml：{why}。重新运行 tools/originals.py {name}。")


def note(name, originals):
    """Writes the part [originals], which is the last one in the file."""
    path = HOME / "materials" / name / "material.toml"
    text = path.read_text(encoding="utf-8").split("\n[originals]")[0].rstrip() + "\n"
    if originals:
        text += "\n[originals]\n" + "".join(f'{kind} = {{ size = {o["size"]}, sha256 = "{o["sha256"]}", url = "{o["url"]}" }}\n' for kind, o in originals.items())
    path.write_text(text, encoding="utf-8")


def shrink(kind, picture, factor):
    import numpy as np
    height, width = picture.shape[:2]
    whole = picture.reshape(height, width, -1).astype(np.float32) / 255
    if kind in ("color", "emission"): whole[..., :3] **= 2.2
    small = whole.reshape(height // factor, factor, width // factor, factor, -1).mean((1, 3))
    if kind in ("color", "emission"): small[..., :3] **= 1 / 2.2
    if kind == "normal":
        small = small * 2 - 1
        small = small / np.maximum(np.linalg.norm(small, axis=-1, keepdims=True), 1e-6) * 0.5 + 0.5
    return (small * 255 + 0.5).astype(np.uint8).squeeze()


def pack(name):
    import numpy as np
    from PIL import Image
    source, target = HOME / "originals" / name, HOME / "materials" / name
    if not (target / "material.toml").exists(): stop(f"First run: python tools/new.py --material {name}", f"先运行：python tools/new.py --material {name}")
    if not (source / "color.png").exists(): stop(f"originals/{name}/color.png is missing", f"缺少 originals/{name}/color.png")
    before, originals = noted(name), {}
    for kind in KINDS:
        path = source / f"{kind}.png"
        if not path.exists(): continue
        with Image.open(path) as image:
            side = image.size
            if side[0] != side[1] or side[0] & side[0] - 1 or not 64 <= side[0] <= MOST_SIDE:
                stop(f"{path.name} has {side[0]}×{side[1]} pixels. It must be a square of 64, 128, … 2048 or 4096.", f"{path.name} 是 {side[0]}×{side[1]} 像素。要正方形，边长 64、128……2048 或 4096。")
            if kind == "height": image = Image.fromarray((np.asarray(image).astype(np.float32) / (257 if image.mode.startswith("I") else 1)).astype(np.uint8)).convert("L")
            picture = np.asarray(image.convert("L" if kind == "height" else "RGBA" if kind == "color" and "A" in image.getbands() else "RGB"))
        small = shrink(kind, picture, max(1, side[0] // INSIDE))
        out = target / f"{kind}.webp"
        Image.fromarray(small).save(out, quality={"normal": 94, "orm": 88}.get(kind, 90), method=6, use_sharp_yuv=True)
        print(f"materials/{name}/{out.name}: {small.shape[1]}, {out.stat().st_size / 1000:.0f} kB")
        if side[0] > INSIDE:
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            old = before.get(kind, {})
            originals[kind] = {"size": side[0], "sha256": checksum, "url": old.get("url", "") if old.get("sha256") == checksum else ""}
    note(name, originals)
    if any(not o["url"] for o in originals.values()):
        print(say(f"Now upload the full size: python tools/originals.py {name} --upload you/openwarband-remaster", f"接着上传大图：python tools/originals.py {name} --upload 你的用户名/openwarband-remaster"))


def shelf(repository, room=len(KINDS)):
    """The release that takes new pictures, and the names in all of them. GitHub allows 1,000 files in one."""
    names, number = set(), 0
    while True:
        number += 1
        release = "originals" if number == 1 else f"originals-{number}"
        here = gh("release", "view", release, "--repo", repository, "--json", "assets", "--jq", ".assets[].name")
        if here is None:
            if gh("release", "create", release, "--repo", repository, "--prerelease", "--title", release.capitalize(), "--notes", "Full-size pictures of materials. 材质的大图。") is None:
                stop(f"Could not create a release in {repository}. Is `gh auth login` done, and is it your fork?", f"没法在 {repository} 里建 Release。运行过 `gh auth login` 吗？它是你的 fork 吗？")
            here = ""
        names |= set(here.split())
        if len(here.split()) + room <= 1000: return release, names


def upload(name, repository):
    """Puts the pictures of a material into a release and notes the addresses. What is there already stays."""
    originals = noted(name)
    release, there = shelf(repository)
    for kind, original in originals.items():
        if original["url"].startswith(f"https://github.com/{repository}/") and original["url"].rsplit("/", 1)[1] in there: continue
        path = inside(HOME / "originals" / name / f"{kind}.png", HOME / "originals")
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != original["sha256"]: stop(f"originals/{name}/{path.name} is missing or has changed. First run: python tools/originals.py {name}", f"originals/{name}/{path.name} 不在或改过了。先运行：python tools/originals.py {name}")
        named = path.with_name(f"{name}_{kind}_{original['sha256'][:12]}.png")
        path.rename(named)
        try: done = gh("release", "upload", release, str(named), "--repo", repository, "--clobber", timeout=900)
        finally: named.rename(path)
        if done is None: stop(f"Could not upload {named.name}", f"{named.name} 没传上去")
        original["url"] = f"https://github.com/{repository}/releases/download/{release}/{named.name}"
        note(name, originals)
        print(original["url"])


def collect(repository):
    """Moves what it can. One material that fails does not keep the others waiting."""
    failed = []
    for path in sorted((HOME / "materials").glob("*/material.toml")):
        name = path.parent.name
        if not NAME.fullmatch(name): continue
        try:
            if all(original["url"].startswith(f"https://github.com/{repository}/") for original in noted(name).values()): continue
            download(name)
            upload(name, repository)
        except (SystemExit, OSError) as why:
            print(f"{name}: {why}", file=sys.stderr)
            failed.append(name)
    if failed: stop(f"Not moved: {', '.join(failed)}", f"没有搬成：{'、'.join(failed)}")


def download(name):
    folder = HOME / "originals"
    inside(folder, HOME)
    for kind, original in noted(name).items():
        path = folder / name / f"{kind}.png"
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == original["sha256"]: continue
        try: fetch(original["url"], original["sha256"], path, folder)
        except (OSError, ValueError) as why: stop(f"{name} {kind}: {why}", f"{name} {kind}：{why}")
        print(path.relative_to(folder.parent))


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("material", nargs="?")
    options.add_argument("--upload", metavar="OWNER/REPOSITORY")
    options.add_argument("--download", action="store_true")
    options.add_argument("--collect", metavar="OWNER/REPOSITORY")
    options = options.parse_args()
    if options.collect: sys.exit(collect(options.collect))
    if not NAME.fullmatch(options.material or ""): stop("A material has a name of small letters, digits and _.", "材质的名字只用小写字母、数字和 _。")
    if options.upload: upload(options.material, options.upload)
    elif options.download: download(options.material)
    else: pack(options.material)
