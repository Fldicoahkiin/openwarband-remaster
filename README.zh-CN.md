# OpenWarband Remaster

[English](README.md) · **简体中文**

[![场景换新了多少](https://fldicoahkiin.github.io/openwarband-remaster/badge.svg)](https://fldicoahkiin.github.io/openwarband-remaster/?lang=zh)

给《骑马与砍杀：战团》的场景重新做的模型和材质：房屋、城堡、家具、木桶、面包。全部由玩家从头制作，由开源引擎 [OpenWarband](https://github.com/Fldicoahkiin/openwarband) 读取。

![木桶的四个角度](props/barrel/preview.webp)

<a id="state"></a>
## 做到哪了

[进度页](https://fldicoahkiin.github.io/openwarband-remaster/?lang=zh)按场景和分类列出哪些做好了、哪些有人在做、哪些等人认领，每次有变化都会重新统计。一共有 961 种场景物体、68 间室内和 179 个大地图图标。盔甲、武器、马、人、地面、植物和界面的贴图放在第二阶段，[`lists/textures.csv`](lists/textures.csv) 已经列好。

**在游戏里看：** `python tools/build.py` 把做好的打成 `dist/openwarband-remaster-1024.zip`，解压到 OpenWarband 的[插件文件夹](https://github.com/Fldicoahkiin/openwarband/blob/main/docs/zh-CN/remaster.md#use)就行。加上 `--size 2048 4096`，贴图更细。给玩家直接下载的包以后放在 [Releases](https://github.com/Fldicoahkiin/openwarband-remaster/releases)。

<a id="join"></a>
## 来做一件

可以自己动手，也可以让 Claude Code、Codex 这类 AI 在 Blender 里做。

| 你想 | 读 |
|---|---|
| 挑一件 | [进度页](https://fldicoahkiin.github.io/openwarband-remaster/?lang=zh&state=open)，上面有认领按钮 |
| 做一件物体或一种材质 | [CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md)，从挑选到合并一步步写 |
| 让自己的 AI 来做 | 对它说：“读 AGENTS.md，做下一件没人做的。” |
| 审查别人做的 | [REVIEW.zh-CN.md](REVIEW.zh-CN.md) |

第一个目标是[把一间酒馆全部换新](CONTRIBUTING.zh-CN.md#order)。

<a id="license"></a>
## 许可证

代码用 [MIT 许可证](LICENSE)。模型和材质用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans) 或 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.zh-hans)，每个文件夹里的 `asset.toml` 或 `material.toml` 写明用哪一种、谁做的。

这是非官方项目，和 TaleWorlds Entertainment 没有关系，也不附带游戏的文件。Mount & Blade（骑马与砍杀）是 TaleWorlds Entertainment 的商标。
