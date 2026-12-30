# OpenWarband Remaster

**English** · [简体中文](README.zh-CN.md)

New models and materials for the scenes of Mount & Blade: Warband: houses, castles, furniture, barrels, bread. Everything is made from scratch by players and loaded by the open source engine [OpenWarband](https://github.com/Fldicoahkiin/openwarband).

![The barrel, from four sides](props/barrel/preview.webp)

<a id="state"></a>
## Where it stands

It has just begun. One prop is finished, the barrel, with the two materials it needs. [`lists/props.csv`](lists/props.csv) names what there is to do: 981 meshes of scene props, 68 rooms and 179 icons of the campaign map. The textures of armor, weapons, horses, people, ground, plants and menus follow in a second stage; [`lists/textures.csv`](lists/textures.csv) lists them already.

**Players cannot install it yet.** The engine is still learning to load it. When that works, the [releases](https://github.com/Fldicoahkiin/openwarband-remaster/releases) will hold packs with textures of 1024, 2048 and 4096 pixels.

<a id="join"></a>
## Make something

You can work by hand, or let an AI such as Claude Code or Codex do it in Blender.

| You want to | Read |
|---|---|
| Make a prop or a material | [CONTRIBUTING.md](CONTRIBUTING.md), step by step from choosing to merging |
| Let your AI do it | Tell it: *Read AGENTS.md and make the next free prop.* |
| Look over the work of others | [REVIEW.md](REVIEW.md) |

The first goal is one complete [tavern](CONTRIBUTING.md#order).

<a id="license"></a>
## Licenses

The code is under the [MIT license](LICENSE). Models and materials are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) or [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/); `asset.toml` and `material.toml` in each folder say which, and who made it.

This is an unofficial project, not connected to TaleWorlds Entertainment, and contains no files of the game. Mount & Blade is a trademark of TaleWorlds Entertainment.
