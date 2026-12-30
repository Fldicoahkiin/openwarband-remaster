# Contributing

**English** · [简体中文](CONTRIBUTING.zh-CN.md)

You make one object, open a pull request, somebody looks at it, and it is in. This page goes through all of it. If an AI does the work, it follows [AGENTS.md](AGENTS.md), and you still do the [signing in](#setup) and the last look.

<a id="setup"></a>
## 1. Get ready

1. Install [Blender](https://www.blender.org/download/) 5.3 or newer, [Python](https://www.python.org/downloads/) 3.11 or newer, [Git](https://git-scm.com/downloads) and the [GitHub command line](https://cli.github.com).
2. Create an account on [GitHub](https://github.com/signup), open a terminal and run `gh auth login`. It opens the browser, where you confirm.
3. Fetch your own copy of this repository, called a fork, and install two Python packages:

```sh
gh repo fork Fldicoahkiin/openwarband-remaster --clone
cd openwarband-remaster
python -m pip install -r tools/requirements.txt
```

If pip refuses because the environment is managed by the system, run `python -m venv .venv` first, and then use `.venv/bin/python` (on Windows `.venv\Scripts\python`) instead of `python`.

`blender` in the commands below stands for the program itself. On macOS that is `/Applications/Blender.app/Contents/MacOS/Blender`, on Windows `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`.

<a id="choose"></a>
## 2. Choose and claim

```sh
python tools/todo.py                              # the next ten that nobody works on
python tools/todo.py --scene scn_town_1_tavern    # everything in one scene, and what is missing
python tools/todo.py bucket_b                     # size, triangles, scenes, and whether it is free
```

[The progress page](https://fldicoahkiin.github.io/openwarband-remaster/?lang=en) shows the same, with filters and pictures.

Then claim it, so that two people do not make the same thing: press **Claim** on that page, or open [a claim](https://github.com/Fldicoahkiin/openwarband-remaster/issues/new?template=claim.yml) and write the name of the mesh. The first claim counts. After 14 days without a word you are asked whether you are still at it, and 7 days later the object is free again; an answer is enough to keep it. Once your pull request is open, there is no limit. If you cannot go on, close the claim.

<a id="order"></a>
### What comes first

Whole scenes come first, so that there is something to see: the tavern `scn_town_1_tavern`, then the village `scn_village_1`, then the castle `scn_castle_1_exterior` and `scn_castle_1_interior`. After that, whatever is placed most often. `todo.py` goes by this order, which is written in [`lists/order.csv`](lists/order.csv). You are free to choose something else.

<a id="make"></a>
## 3. Make it

```sh
python tools/new.py bucket_b
python tools/make_lists.py --obj bucket_b
```

The first command creates `props/bucket_b/` with a form to fill in, `asset.toml`, and a script to begin with, `make.py`. The second one takes the original out of your own copy of the game and saves it as `refs/bucket_b.obj`, next to `refs/<mesh>_body.obj` if people can bump into it. Import both into Blender to compare size and outline. **They stay on your computer.** Without the game you can work from the numbers that `todo.py` prints.

This is a new object, not a smoother old one: new model, new UVs, new materials. Four things have to agree with the original, because scenes are built around them:

| | |
|---|---|
| Name | The folder and the file have the name of the original mesh, in small letters. If the original consists of `name.1` and `name.2`, one GLB called `name` replaces all of them |
| Size and origin | Each side of the box around it is off by 3 cm or 3 % at most, whichever is more |
| Direction | The front is -Y in Blender, Z is up, 1 unit is 1 metre |
| Outline | Roughly the same. Where people stand and where they bump into it, stay within 3 cm of `_body.obj`: the game keeps using the original collision |

You can write a script, as [`props/barrel/make.py`](props/barrel/make.py) does with the helpers in [`tools/kit.py`](tools/kit.py), or model by hand. A model made by hand is exported with File > Export > glTF 2.0, format GLB, with normals and UVs, without pictures and animations. `make.py` is not needed then.

<a id="triangles"></a>
### Triangles

| Kind | Triangles of the full model |
|---|---|
| Small things: cups, vegetables, bread | 500 – 3,000 |
| Furniture, barrels, baskets | 3,000 – 10,000 |
| Carts, siege engines, market stalls | 10,000 – 40,000 |
| Houses, parts of castles | 20,000 – 150,000 |
| Whole rooms | 20,000 – 400,000 |

Spend them where they change the outline: round edges, gaps between boards, a rope that sags. Fine grain and scratches belong into the normal map. A plain shape may have fewer.

The file holds several levels of detail, as separate objects: `bucket_b`, `bucket_b.lod1`, `bucket_b.lod2`, and `bucket_b.lod3` if you like. Each has about a third of the triangles of the one before.

<a id="materials"></a>
### Materials

**Use what is in [`materials/`](materials) first.** Old boards, stone, iron and cloth are shared by many objects, because textures take up most of the video memory. In the GLB, a material is only a name, `materials/old_planks`. The pictures are never inside the GLB.

A new material gets its own folder: `python tools/new.py --material tarred_rope`. Put your pictures as PNG into `originals/tarred_rope/`, then run `python tools/originals.py tarred_rope`.

| File | Contents |
|---|---|
| `color` | Color in sRGB, without light, shadow or highlights. Dirt and wear belong here. With an alpha channel for holes |
| `normal` | Normal map in tangent space, green points up (OpenGL) |
| `orm` | Red: ambient occlusion. Green: roughness. Blue: metal, 0 or 1 |
| `height` | Optional. Bright is high |
| `emission` | Optional. For what glows |

- The sides are powers of two, up to 4096. Materials that many objects share, and very large objects, may have 4096. For a picture that only one barrel or stool uses, 1024 or 2048 is enough.
- Things that people see up close get 1,024 pixels per metre, buildings 512. Large walls and floors use a picture that repeats.
- Roughness changes across a surface. Wood, stone, iron and cloth must be easy to tell apart.

The repository only keeps pictures of up to 1024 pixels. Larger originals go into a release of your fork:

```sh
python tools/originals.py tarred_rope --upload YOUR-NAME/openwarband-remaster
```

This writes address and checksum into `material.toml`. Pictures of 1024 pixels or less need no upload.

<a id="style"></a>
### Style

The thirteenth century, made by hand, used for years. No fantasy ornaments, and nothing as regular as from a modern factory. Color and brightness stay close to the original, because new and old objects will stand next to each other for a long time.

<a id="forms"></a>
### The form

| Field in `asset.toml` and `material.toml` | What to write |
|---|---|
| `author` | The name for the credits |
| `github` | Your name on GitHub |
| `license` | `CC-BY-4.0` or `CC0-1.0` |
| `made_with` | The programs |
| `ai` | Which AI tool did what, or `none` |
| `notes` | Anything the reviewer should know. May be empty |
| `[[sources]]` | One block with `name`, `author`, `url` and `license` for everything you did not make yourself |
| `metres` (material) | What one repeat of the picture covers. Leave it out for a picture that does not repeat |
| `replaces` (material) | Original materials it can stand in for on objects that nobody has remade |

You do not write down triangles, memory or scenes. The tools work them out.

<a id="rights"></a>
### What you may use

Your own work, and material whose license lets everybody pass it on: CC0, for example from [Poly Haven](https://polyhaven.com/license) and [ambientCG](https://docs.ambientcg.com/license/), or CC BY. AI tools are fine if their terms allow you to publish the result for everybody to use. Never use anything taken out of a game, this one included, nor its textures enlarged by an AI.

<a id="check"></a>
## 4. Look at it and check it

```sh
blender -b --python-exit-code 1 -P tools/render.py -- bucket_b
python tools/check.py bucket_b
```

The first command renders `props/bucket_b/preview.webp` from four sides, and larger pictures into `renders/bucket_b/`. Look at them closely before you go on. The second one says what does not fit the rules, and how to repair it. The model must have no errors; read the notes and decide.

<a id="pull-request"></a>
## 5. Open a pull request

One object for each pull request, together with the materials that are new for it.

```sh
git switch -c bucket_b
git add props/bucket_b materials
git commit -m "feat: remake bucket_b"
git push -u origin bucket_b
gh pr create --web --title "feat: remake bucket_b"
```

The browser opens with a form. It asks for the number of your claim and what `check.py` printed. The title must be exactly `feat: remake <mesh>`, because the lists of finished work go by it. A material without a prop is called `feat: material <name>`.

<a id="review"></a>
## 6. Review and merging

GitHub runs `check.py` again. If it fails, the page of the check says why. Then at least one person looks at the object by the points in [REVIEW.md](REVIEW.md) and may ask for changes. Change your files, commit and push once more; the pull request follows by itself. After merging, your name is in the credits.

<a id="repository"></a>
## Changing the tools or the lists

A wrong category in [`lists/categories.csv`](lists/categories.csv) is corrected with an ordinary pull request. The other lists are written by `tools/make_lists.py`. Changes to the tools come in a pull request of their own, with `python -m unittest discover -s tools` passing. Commits follow [Conventional Commits](https://www.conventionalcommits.org). Pages in English and Chinese change together.
