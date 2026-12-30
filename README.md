# OpenWarband Remaster

**English** · [简体中文](README.zh-CN.md)

[![Scenes remade](https://fldicoahkiin.github.io/openwarband-remaster/badge.svg)](https://fldicoahkiin.github.io/openwarband-remaster/?lang=en)

New models and materials for the scenes of Mount & Blade: Warband: houses, castles, furniture, barrels, bread. Everything is made from scratch by players and loaded by the open source engine [OpenWarband](https://github.com/Fldicoahkiin/openwarband).

![The barrel, from four sides](props/barrel/preview.webp)

<a id="state"></a>
## Where it stands

[The progress page](https://fldicoahkiin.github.io/openwarband-remaster/?lang=en) shows what is finished, what somebody is making and what is free, for each scene and category, and is counted anew after every change. In all there are 961 scene props, 68 rooms and 179 icons of the campaign map. The textures of armor, weapons, horses, people, ground, plants and menus follow in a second stage; [`lists/textures.csv`](lists/textures.csv) lists them already.

**To see it in the game,** `python tools/build.py` packs what is finished into `dist/openwarband-remaster-1024.zip`. Unpack it into the [folder of plugins](https://github.com/Fldicoahkiin/openwarband/blob/main/docs/remaster.md#use) of OpenWarband. `--size 2048 4096` gives finer textures. Packs for players to download will be in the [releases](https://github.com/Fldicoahkiin/openwarband-remaster/releases).

<a id="join"></a>
## Make something

You can work by hand, or let an AI such as Claude Code or Codex do it in Blender.

| You want to | Read |
|---|---|
| Choose something | [The progress page](https://fldicoahkiin.github.io/openwarband-remaster/?lang=en&state=open), with a button to claim it |
| Make a prop or a material | [CONTRIBUTING.md](CONTRIBUTING.md), step by step from choosing to merging |
| Let your AI do it | Tell it: *Read AGENTS.md and make the next free prop.* |
| Look over the work of others | [REVIEW.md](REVIEW.md) |

The first goal is one complete [tavern](CONTRIBUTING.md#order).

<a id="license"></a>
## Licenses

The code is under the [MIT license](LICENSE). Models and materials are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) or [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/); `asset.toml` and `material.toml` in each folder say which, and who made it.

This is an unofficial project, not connected to TaleWorlds Entertainment, and contains no files of the game. Mount & Blade is a trademark of TaleWorlds Entertainment.
