# 参与制作

[English](CONTRIBUTING.md) · **简体中文**

做一件物体，提一个 PR，有人看过就合并。这一页从头讲到尾。让 AI 来做的话，它照 [AGENTS.md](AGENTS.md) 走，你只要[登录](#setup)，最后自己看一眼成品。

<a id="setup"></a>
## 1. 准备

1. 装好 [Blender](https://www.blender.org/download/) 5.3 以上、[Python](https://www.python.org/downloads/) 3.11 以上、[Git](https://git-scm.com/downloads) 和 [GitHub 命令行](https://cli.github.com)。
2. 注册 [GitHub](https://github.com/signup) 账号，打开终端运行 `gh auth login`，在弹出的网页里确认。
3. 把仓库复制一份到自己名下（叫 fork），下载下来，再装两个 Python 包：

```sh
gh repo fork Fldicoahkiin/openwarband-remaster --clone
cd openwarband-remaster
python -m pip install -r tools/requirements.txt
```

pip 说环境由系统管理、不让装时，先运行 `python -m venv .venv`，之后把 `python` 换成 `.venv/bin/python`，Windows 上是 `.venv\Scripts\python`。

下面命令里的 `blender` 指 Blender 程序本身：macOS 上是 `/Applications/Blender.app/Contents/MacOS/Blender`，Windows 上是 `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`。

<a id="choose"></a>
## 2. 挑一件，认领

```sh
python tools/todo.py                              # 接下来最该做、还没人做的十件
python tools/todo.py --scene scn_town_1_tavern    # 一个场景里的全部物体，还差哪些
python tools/todo.py bucket_b                     # 一件的尺寸、面数、所在场景，有没有人在做
```

[进度页](https://fldicoahkiin.github.io/openwarband-remaster/?lang=zh)上也能看，可以筛选，做好的有图。

挑好以后先认领，免得两个人做同一件：在进度页上点“认领”，或者开一个[认领 issue](https://github.com/Fldicoahkiin/openwarband-remaster/issues/new?template=claim.yml)，写上网格名。先认领的算数。14 天没有动静会留言问你还做不做，再过 7 天就放回待认领，回一句话就能留住。PR 提了以后不限时间。做不下去了，把 issue 关掉就行。

<a id="order"></a>
### 先做哪些

先凑齐整个场景，这样很快就能看见成果：先是酒馆 `scn_town_1_tavern`，再是村子 `scn_village_1`，然后是城堡 `scn_castle_1_exterior` 和 `scn_castle_1_interior`。之后按放得多少排。`todo.py` 就照这个先后，写在 [`lists/order.csv`](lists/order.csv) 里。想做别的也可以。

<a id="make"></a>
## 3. 动手做

```sh
python tools/new.py bucket_b
python tools/make_lists.py --obj bucket_b
```

第一条建好 `props/bucket_b/`，里面有要填的表 `asset.toml` 和可以接着写的建模脚本 `make.py`。第二条从你自己的游戏里取出原版，存成 `refs/bucket_b.obj`；会挡人的物体另有 `refs/<网格>_body.obj`。导进 Blender 对照大小和轮廓。**它们只留在你的电脑上。** 没有游戏，也可以照 `todo.py` 列出的数来做。

这是重新做一件，不是把旧的磨圆：新模型、新 UV、新材质。只有四样要和原版对上，因为场景是照它们搭的：

| | |
|---|---|
| 名字 | 文件夹和文件用原版网格的名字，全部小写。原版由 `名字.1`、`名字.2` 拼成的，一个叫 `名字` 的 GLB 换掉全部几块 |
| 大小和原点 | 外框每一边最多差 3 厘米或 3%，取大的那个 |
| 朝向 | 在 Blender 里正面朝 -Y，Z 朝上，1 个单位是 1 米 |
| 轮廓 | 大致一样。人站得上去、会撞到的地方，和 `_body.obj` 相差 3 厘米以内，因为游戏继续用原版的碰撞体 |

可以写脚本，像 [`props/barrel/make.py`](props/barrel/make.py) 那样用 [`tools/kit.py`](tools/kit.py) 里现成的函数，也可以手工建模。手工做的用“文件 > 导出 > glTF 2.0”，格式选 GLB，带法线和 UV，不带图片和动画，这时不需要 `make.py`。

<a id="triangles"></a>
### 面数

| 种类 | 完整模型的三角形 |
|---|---|
| 小东西：杯子、蔬菜、面包 | 500 – 3,000 |
| 家具、桶、筐 | 3,000 – 10,000 |
| 车、攻城器械、摊位 | 10,000 – 40,000 |
| 房屋、城堡的一段 | 20,000 – 150,000 |
| 整间室内 | 20,000 – 400,000 |

面数花在看得出轮廓的地方：磨圆的边、板子之间的缝、垂下来的绳子。细的木纹和划痕交给法线贴图。形状本来就简单的，可以少一些。

文件里有几级细节，各是一个物体：`bucket_b`、`bucket_b.lod1`、`bucket_b.lod2`，愿意的话再加 `bucket_b.lod3`。每一级大约是上一级的三分之一。

<a id="materials"></a>
### 材质

**先用 [`materials/`](materials) 里现成的。** 旧木板、石头、铁、布由很多物体共用，因为显存主要花在贴图上。GLB 里的材质只是一个名字，例如 `materials/old_planks`，图片从不放进 GLB。

新材质有自己的文件夹：`python tools/new.py --material tarred_rope`。把图存成 PNG 放进 `originals/tarred_rope/`，再运行 `python tools/originals.py tarred_rope`。

| 文件 | 内容 |
|---|---|
| `color` | 颜色，sRGB，不画光影和高光。脏和磨损画在这里。有洞的带透明通道 |
| `normal` | 切线空间的法线贴图，绿色朝上（OpenGL） |
| `orm` | 红：环境光遮蔽。绿：粗糙度。蓝：金属度，0 或 1 |
| `height` | 可以没有。越亮越高 |
| `emission` | 可以没有。给会发光的东西 |

- 边长是 2 的幂，最大 4096。很多物体共用的材质和特别大的物体可以用 4096。只给一只桶、一张凳子用的图，1024 或 2048 就够。
- 人凑近看的东西每米 1,024 像素，建筑每米 512 像素。大片的墙和地面用能平铺的图。
- 粗糙度在一片表面上要有变化。木头、石头、铁、布要一眼分得开。

仓库里只存不超过 1024 像素的图。更大的原件放进你自己 fork 的 Release：

```sh
python tools/originals.py tarred_rope --upload 你的用户名/openwarband-remaster
```

它会把地址和校验值写进 `material.toml`。不超过 1024 像素的不用上传。

<a id="style"></a>
### 风格

十三世纪前后，手工做的，用了很多年。不要奇幻装饰，也不要像现代工厂做的那样规整。颜色和明暗接近原版，因为新旧物体会在一起摆很久。

<a id="forms"></a>
### 要填的表

| `asset.toml` 和 `material.toml` 里的项 | 写什么 |
|---|---|
| `author` | 致谢里署的名字 |
| `github` | 你的 GitHub 用户名 |
| `license` | `CC-BY-4.0`（用的人要署你的名）或 `CC0-1.0`（随便用） |
| `made_with` | 用了什么软件 |
| `ai` | 哪个 AI 工具做了什么，没用就写 `none` |
| `notes` | 想告诉审查的人的话，可以空着 |
| `[[sources]]` | 不是自己做的素材，每样一段，写 `name`、`author`、`url`、`license` |
| `metres`（材质） | 图案重复一次盖住多少米。不重复的图不写 |
| `replaces`（材质） | 还没重做的物体上，它能代替哪些原版材质 |

面数、显存、用在哪些场景都不用写，由脚本算。

<a id="rights"></a>
### 哪些素材能用

自己做的，以及许可证允许任何人再分发的：CC0，例如 [Poly Haven](https://polyhaven.com/license) 和 [ambientCG](https://docs.ambientcg.com/license/) 的素材，或者 CC BY。可以用 AI 工具，只要它的条款允许你把结果公开给所有人用。从任何游戏里拆出来的都不能用，包括战团自己的，也包括用 AI 把原版贴图放大得到的。

<a id="check"></a>
## 4. 看一看，查一查

```sh
blender -b --python-exit-code 1 -P tools/render.py -- bucket_b
python tools/check.py bucket_b
```

第一条从四个角度渲染出 `props/bucket_b/preview.webp`，大图在 `renders/bucket_b/`。先仔细看图，再往下走。第二条说出哪里不合规格、怎样改。错误要全部改掉；注意的部分自己看过再决定。

<a id="pull-request"></a>
## 5. 提 PR

一个 PR 只放一件物体，连同为它新做的材质。

```sh
git switch -c bucket_b
git add props/bucket_b materials
git commit -m "feat: remake bucket_b"
git push -u origin bucket_b
gh pr create --web --title "feat: remake bucket_b"
```

浏览器会打开一张表，填上认领 issue 的编号和 `check.py` 的输出。标题要正好是 `feat: remake <网格名>`，完成情况是照标题统计的。单独交一种材质时写 `feat: material <名字>`。

<a id="review"></a>
## 6. 审查和合并

GitHub 会再跑一遍 `check.py`，不通过时，点开检查的页面能看到原因。然后至少有一个人按 [REVIEW.zh-CN.md](REVIEW.zh-CN.md) 看过，可能会请你改。改完再提交、推送一次，PR 会自己更新。合并以后，你的名字就在致谢里。

<a id="repository"></a>
## 改工具或清单

[`lists/categories.csv`](lists/categories.csv) 里分错的类，直接提 PR 改。其余清单由 `tools/make_lists.py` 生成。改工具的 PR 单独提，并让 `python -m unittest discover -s tools` 通过。提交说明按 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/) 写。中英文两份说明一起改。
