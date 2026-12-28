---
name: plotting
description: Make publication-quality figures for computational materials-science projects with matplotlib (DOS from VASP, CP2K or Multiwfn, band structures, NEB barriers, RDF, MSD, Arrhenius plots, MLIP parity plots, convergence tests, voltage profiles, equations of state, 2D maps, bar charts), crystal structures with coordination polyhedra, interface schematics, flowcharts, and multi-panel composite figures with (a)(b)(c), each reproducible from its own script. Use for any figure, plot, chart, diagram or figure layout, including redrawing a rejected one.
---

# 绘图（plotting）

这个 skill 规定课题里的图怎么画、放在哪、怎么保证以后能重画。任何画图、改图、重画、拼图的任务都先读这一页。

可以单独使用，也可以和 AI-Computational-Chemist 装在同一个项目里；两边的画图规则（那边的 `knowledge/scientific-visualization.md`、`report` skill）冲突时，**以本 skill 为准**。

来源：https://github.com/hydrogen1222/Stormy-drawing ，作者 Stormy 与 Claude。Linux、macOS、Windows 都能用；下文的 `python` 在有的系统上叫 `py` 或 `python3`。

## 目录结构

```
figures/
  01_LPSC_DOS.png   01_LPSC_DOS.pdf      所有图都直接在这一层，打开就能翻
  02_LPSC_MSD.png   02_LPSC_MSD.pdf
  Fig1.png          Fig1.pdf             组图，按论文里的图号命名
  _src/
    01_LPSC_DOS/    plot.py  data/       这张图的来源：脚本和复制来的数据
    Fig1/           plot.py  data/
    _style/                              样式模块和颜色登记 colors.json（自动维护）
    _old/                                旧版本（有才出现）
```

- 最外层**只有图**（投稿时多一个 `_submit/`）。脚本、数据、草稿、旧版本都在 `_src/`。不往最外层放别的文件，不建别的文件夹。
- **命名**：`两位编号_体系_图型`，编号自动加，后面最多三个词，如 `01_LPSC_DOS`、`02_NCM_voltage`。细节写进说明，不塞进名字。元素符号和泛函用标准写法（Cl、PBE）。组图叫 `Fig1`、`FigS2`，不编号。
- 还没选定色调时是 `01_LPSC_DOS_normal.png` 和 `_soft.png` 两份；用户选定后只剩一份，不带后缀。
- **说明写在 `plot.py` 开头**，只有五行：说明、来源、各列、处理、改动。没填完脚本会拒绝运行。没有 README。
- 数据一律**复制**进 `data/`，不用软链接，`plot.py` 不许读计算目录里的文件。图不放进计算目录。
- 有 FAIL 的图不会出现在最外层：它和 `checks.txt` 一起放在 `_src/<图名>/draft/`，修好后自动消失，最外层原来的好图不动。
- 用户有自己的绘图文件夹（如 `Draw`）时，第一次加 `--dir Draw`，以后自动认出。

## 命令（`python <skill>/scripts/init_figure.py ...`）

| 要做的事 | 命令 |
|---|---|
| 新建一张图 | `<项目> LPSC_DOS`，按图的种类加下表里的选项 |
| 重画前留一份旧的 | `--keep-old <项目> LPSC_DOS` |
| 改名（图、文件夹、组图里的引用一起改） | `--rename <项目> LPSC_DOS LPSC_PDOS` |
| 把样式更新到本 skill 的版本 | `--update <项目>` |
| 1.0.0 以前的老项目转成新目录结构 | `--migrate <项目> --dry-run` 先看，给用户看过再去掉 `--dry-run` |

## 画什么，读哪里

| 图 | 选项和函数 | 约定在 |
|---|---|---|
| 态密度、能带、能垒、RDF、MSD、阿伦尼乌斯、MLIP 精度图、收敛测试、电压、EOS、二维色图、柱状图 | 无选项 | `references/figure-types.md` 对应的那一节（**只读那一节**） |
| Multiwfn 平面图（ELF、电子密度切片） | `--plane` | `references/figure-types.md` 的"二维色图" |
| 晶体、分子结构，配位多面体 | `--structure` | `references/structures.md` |
| 界面、电极示意图（颗粒、电解质、碳、CEI、离子和电子路径） | `--scene` | `references/scenes.md` |
| 流程图、网络结构（框 + 箭头） | `--diagram` | `references/diagrams.md` |
| **组图**：几张图拼成带 (a)(b)(c) 的一张 | `--compose` | `references/compose.md` |
| 给 VMD/VESTA 图配的色标条、图例、比例尺 | 无选项，`pubparts.py` | `references/figure-types.md` 的"矢量部件" |
| 只想**看一眼**数据 | 不建文件夹：用 `pubstyle` 画一张 PNG 放系统临时目录给用户看 | — |
| 第一次在某台机器上画图 | — | `references/setup.md` |

## 画一张新图

1. 一句话说清这张图要说明什么。说不出来先别画。
2. `init_figure.py <项目> <名字>` 建好文件夹，把数据复制进 `data/`。
3. 填 `plot.py` 开头的说明，按约定改 `draw()`，运行。
4. 终端里每个 FAIL 都要修掉，然后**亲眼看一遍 PNG**（见"自查"）。
5. 向用户报告：给出 `figures/` 里图的路径，一句话说图说明了什么，请他在 normal 和 soft 里选一个。**不要**贴检查结果、文件清单或做了哪些步骤。
6. 用户选定后把 `MODES` 改成那一个再运行。同一篇论文用同一种色调和同一种轴样式。
7. 投稿时 `python plot.py --submit`，SVG、TIFF（1200 DPI）和透明底 PNG 放在 `figures/_submit/`。

重画被退回的图：先 `--keep-old`，读懂 `plot.py` 再改，在"改动"一行写上日期、改了什么、用户的原话。

## 样式（`pubstyle.py` 已实现，不要在 `plot.py` 里另设）

字体
- 只用 **Arial，全部加粗**。没装 Arial 脚本直接报错，不许换字体（`references/setup.md`）。
- 轴标题 7 磅，刻度数字、图例、图中文字 6 磅，组图的 (a) 8 磅。按画布原大印刷就是这个大小。
- 物理量斜体，单位和文字下标正体；上下标、希腊字母用公式写法：`r"$E-E_{\rm VBM}$ (eV)"`、`r"cm$^{\rm 2}$"`。不许用 ² ₁₀ 这类 Unicode 小字符。负指数写 `{-}1`。
- 轴标题写"物理量 (单位)"，全英文。不加图标题。

坐标轴
- 闭合方框，刻度朝外，主刻度之间一个次刻度，没有网格线。刻度只在左边和下边；例外：阿伦尼乌斯图顶部的温度轴、双纵轴柱状图的右轴。
- 图框和刻度线默认 **0.75 磅黑色，刻度长 2.5/1.4 磅**。用户要换就改 `plot.py` 的 `AXIS`：`"black_1.0pt"`（投 Nat. Commun. 时用，它要求线不细于 1 磅）、`"black_0.5pt"`、`"black_1.5pt"`、`"charcoal_1.0pt"`、`"gray_0.75pt"`、`"navy_1.0pt"`，或 `dict(lw=1.2, color="#333333")`。刻度长度随粗细变。
- 轴的终点用 `ps.nice_limits`：最大值加约 10%，取到带数字的主刻度，4–6 个数字。有自然零点的量从 0 开始，柱状图**必须**从 0 开始。对比图范围一致。
- 不许出现轴角的"×10⁻⁵"，数量级写进轴标题，或者用对数轴。

画布
- `standard` 8 × 6 cm（默认）、`tall` 6 × 8 cm（能带）、`strip` 3 × 8 cm（能带旁的态密度）、`square` 方框（精度图）。带顶轴、色标条、右轴分别加 `top_axis=True`、`colorbar=True`、`right_axis=True`。
- 要拼图用 `--compose`，不要把单张图缩小了拼：缩小会让字小于期刊下限。

线、点、文字
- 数据线、误差棒 1 磅。离散数据点空心圆，外推点实心菱形。参考线用 `**ps.REFERENCE_LINE`。
- 图例一律 `ps.place_legend(ax)`，图中文字用 `ps.place_text`（区域名）或 `ps.label_point`（某个点），它们自己避开曲线。手写 `ax.legend` 会报 FAIL。只有一条曲线时不放图例。
- 两个因素交叉（界面 × 方法）时用 `ps.factor_legend`：颜色代表一个，线型代表另一个。

颜色
- 从登记文件取：`reg.color("S")`（元素）、`reg.color("Li-S", "pair")`、`reg.color("Br-doped", "structure")`、`reg.color("Linear fit", "series")`。第一次用时分配，以后不变。元素有十种颜色（NCM | LPSC | 碳的九种元素各有一种），其他组各六种；用完了改用线型或拆图，不许造新颜色。
- 不能只靠颜色区分：红/绿、青/紫在色盲眼里接近，相近的曲线要再加线型或标记。
- 有顺序的量（温度、浓度）用 `ps.ordered_colors(n)`，越大越深。有正负的量用 `ps.DIVERGING`，范围对称。ELF 用 `turbo`，0 到 1。
- soft 模式色相和明度不变、饱和度降到 60%。

## 自查（每张图）

自动检查量的是图上实际的东西：字体、字号、线宽、刻度、图框、文字有没有被裁或压住数据、刻度数字有没有挤在一起。通过之后还要亲眼看：
- 一眼能看出"说明"里那句话吗？
- 曲线、标注、图例之间舒服吗？数值位数合理吗（能量一般两位小数）？
- 坐标范围有没有藏掉数据？对比图之间一致吗？
- 用替身字体画的图（检查里 font 是 NOTE）只能当草稿，正式图要在有 Arial 的机器上重画。

## 禁止

- 不许编造或"美化"数据：不手调数值、不删点、不在"处理"一行没写明的情况下平滑或拟合。
- 不许在 `plot.py` 里覆盖样式设置。确实要例外先问用户，写进说明。
- 不改 `_src/_style/` 里的文件；样式要变先问用户，改到 skill 仓库里。
