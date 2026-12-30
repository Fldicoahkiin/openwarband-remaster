# Reviewing

**English** · [简体中文](REVIEW.zh-CN.md)

`check.py` has already looked at names, sizes, triangles, UVs, pictures and licenses. You look at what it cannot see: is it good, and does it belong into Warband? One person who did not make it has to approve. An AI may help with the review, but does not approve.

<a id="look"></a>
## How to look

1. Open `preview.webp` in the pull request, at full size.
2. Fetch it with `gh pr checkout <number>` and turn the GLB in Blender, close up and from below. `blender -b -P tools/render.py -- <mesh>` renders it again; the result should look like the preview.
3. If you have the game, compare it with the original: `python tools/make_lists.py --obj <mesh>`.
4. Read the form: author, license, sources, AI. Open every link under `[[sources]]` and compare the license.

**Do not run `make.py` of a stranger before you have read it.** It is a program and can do anything on your computer. The same goes for changes in `tools/` and `.github/`.

<a id="return"></a>
## Send it back

- Something comes from a game, is an enlarged original texture, or has a source that may not be passed on.
- The outline or the parts differ so much that things around it no longer fit: a table that is too low for its cups, a doorway that got narrower.
- Where people stand or bump into it, it is more than 3 cm away from the original collision.
- Faces are missing or inside out, parts float, textures are visibly stretched or have open seams.
- Light and shadow are painted into the color.
- Wood, stone, iron and cloth cannot be told apart, or everything is covered with the same noise.
- It is much brighter, darker or more colorful than the original, so that it stands out in the old scene.
- It has fantasy ornaments, or is as regular as if a machine had made it.
- A new material does what one in `materials/` can already do.

<a id="later"></a>
## Merge, and improve later

- Single spots that nobody sees without searching.
- A bit more or less wear than you would have chosen.
- Levels of detail that change visibly at a distance where few people look. Open an issue.

<a id="write"></a>
## How to write it

Say what you see, where, and what would solve it: "The handle ends 2 cm above the rim in `near`. Let it go through the hole." Name everything in one go. Say what is good, too.

<a id="after"></a>
## After approving

Merge with **Squash and merge**. The title `feat: remake <mesh>` becomes the commit, and the claim closes by itself if the pull request names it.

If the pull request brought full-size pictures, a workflow copies them from the fork into the releases of this repository and opens `chore: take originals from our own release`. Only addresses change in it. Approve its checks and merge it before the contributor deletes the fork.

<a id="packs"></a>
## Making packs for players

```sh
python tools/build.py --size 1024 2048 4096
gh release create <version> dist/*.zip --title "<version>" --generate-notes
```
