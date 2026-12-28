# Stormy-drawing

给 AI agent 用的科研绘图 skill。让 Claude Code、Codex、Qwen Code、Kimi、pi、opencode、Antigravity（agy）等 agent 画出 Origin 风格、可以直接投稿的图和流程图，并且每张图都能随时重画。Linux、macOS、Windows 都能用。

作者：**Storm**（[@hydrogen1222](https://github.com/hydrogen1222)）与 **Claude**（Anthropic）。

> English summary: a skill that teaches AI coding agents to make publication-quality matplotlib figures in one fixed, Origin-like style (bold Arial, outward major and minor ticks, closed frame), plus flowcharts and architecture diagrams in the same style (Typst + fletcher), and to keep every figure reproducible: finished pictures lie directly in `figures/`, their scripts and copied data in `figures/_src/`. Built for computational materials science (DOS from VASP, CP2K and Multiwfn, band structures, NEB barriers, RDF, MSD, Arrhenius plots, MLIP parity plots, voltage profiles, equations of state, crystal structures with polyhedra, interface schematics) and ML/CS workflow diagrams, with multi-panel composites redrawn at final size. Install with `install.sh` (Linux, macOS) or `install.ps1` (Windows), see below.

![组图示例](docs/composite_example.png)

*组图示例，数据是编的。六个面板各有自己的脚本，拼图时按最终尺寸重画，不是把图片缩小了贴上去。*

## 它解决什么问题

- **样式**：matplotlib 默认的图有网格线、刻度难看、字体不对。这里一次定死：Arial 全加粗、刻度朝外且有主次刻度、闭合图框、Lancet 六色配色。
- **找得到，也能重画**：`figures/` 里只有图，打开就能翻；每张图的脚本和数据在 `figures/_src/` 的同名文件夹里，数据来源和处理写在 `plot.py` 开头。

  ```
  figures/
    01_LPSC_DOS.png  01_LPSC_DOS.pdf
    02_LPSC_MSD.png  02_LPSC_MSD.pdf
    Fig1.png         Fig1.pdf
    _src/01_LPSC_DOS/{plot.py, data/}  ...
  ```
- **组图**：`--compose` 把几张图和外部图片拼成带 (a)(b)(c) 的一张，字号和线宽不变，图框自动对齐。
- **自动检查**：每次保存都量一遍图上实际的东西：每段文字的字体、字号、是否加粗，每条线的线宽，刻度、图框，文字有没有被裁掉或压住曲线。不过关的图不会出现在 `figures/` 里。

## 包含什么

```
skills/plotting/
  SKILL.md                    skill 正文：目录结构、命令、样式规则、自查清单
  scripts/init_figure.py      新建图、改名、留旧版、更新样式、把老项目转成新目录结构
  scripts/pubstyle.py         样式、画布、颜色登记、检查和保存；VASP 态密度和能带
  scripts/pubplots.py         CP2K 和 Multiwfn 态密度、MSD、阿伦尼乌斯、精度图、收敛测试、电压、EOS
  scripts/pubcompose.py       组图
  scripts/pubstruct.py        晶体和分子结构图、配位多面体
  scripts/pubscene.py         界面和电极示意图
  scripts/pubdiagram.py       流程图（样式在 stormy.typ，Typst + fletcher）
  scripts/pubparts.py         单独的色标条、图例、坐标轴、比例尺等矢量部件
  templates/                  各类图的 plot.py 模板
  references/                 分类说明：图型、组图、结构图、示意图、流程图、安装字体
  examples/                   用合成数据画出全部图型的例子；demo_project.py 建一个完整项目
install.sh  install.ps1       安装脚本（Linux、macOS；Windows）
tests/                        自动测试
```

## 安装

先把仓库克隆到任意位置（只需一次）：

```bash
git clone https://github.com/hydrogen1222/Stormy-drawing.git ~/src/Stormy-drawing
```

**装进某个课题项目（推荐）**：进入项目目录再运行。

```bash
cd ~/projects/你的课题
~/src/Stormy-drawing/install.sh
```

skill 会被复制到 `./.agents/skills/plotting`，并让 Claude Code（`.claude/skills`）、Qwen Code（`.qwen/skills`）、Codex、Kimi、pi、opencode、Antigravity 等都能找到。复制的好处是每个项目固定在安装时的版本，以后改了 skill 也不会悄悄改变老项目的图。

**和 AI-Computational-Chemist 一起用**：在同一个项目目录里两个都装上即可，顺序不限。两者共用 `.agents/skills/`，互不覆盖。

**Windows**：在 PowerShell 里做同样的事，脚本是 `install.ps1`，选项写法改成 `-Global`、`-Harness claude,codex`、`-Target`、`-Mode link`、`-AgentsMd`、`-Force`、`-DryRun`。Windows 默认不允许直接运行脚本，所以前面加 `powershell -ExecutionPolicy Bypass -File`（只对这一次运行生效，不改系统设置）：

```powershell
git clone https://github.com/hydrogen1222/Stormy-drawing.git $HOME\src\Stormy-drawing
cd C:\projects\你的课题
powershell -ExecutionPolicy Bypass -File $HOME\src\Stormy-drawing\install.ps1
```

Windows 上默认复制，不需要管理员权限，也不需要打开"开发者模式"；`-Mode link` 用目录联接（junction）代替符号链接，同样不需要管理员权限。

**全局安装**（对你所有项目生效）：

```bash
~/src/Stormy-drawing/install.sh --global                      # 所有支持的 agent
~/src/Stormy-drawing/install.sh --global --harness claude,codex
```

**其他 agent**：把 skill 装进它的 skill 文件夹。

```bash
~/src/Stormy-drawing/install.sh --target /path/to/that/agent/skills
```

常用选项：`--agents-md` 在项目的 `AGENTS.md` 里加一段说明，让不会自动发现 skill 的 agent 也知道画图要读它；`--mode link` 用链接代替复制，`git pull` 后所有安装同时更新；`--force` 覆盖已有安装；`--dry-run` 只显示要做什么。完整说明见 `./install.sh --help`。

装好后重启或刷新 agent，让它重新读取 skill。

**更新**：`git pull` 之后，在每个项目里用 `--force`（Windows 用 `-Force`）重装，然后：

```bash
python .agents/skills/plotting/scripts/init_figure.py --update .              # 1.0.0 之后建的项目
python .agents/skills/plotting/scripts/init_figure.py --migrate . --dry-run   # 1.0.0 以前的项目：先看会怎么改
python .agents/skills/plotting/scripts/init_figure.py --migrate .             # 确认后再转
```

`--migrate` 把 `001_xxx/` 这样的文件夹搬进 `_src/`，把图放到最外层，`plot.py` 不用改就能继续运行；老的 `README.md` 留在各图的文件夹里。除了 `_preview/` 里的图片副本，它不删东西，旧版本和旧样式文件都在 `_src/_old/`。图框默认值从 1 磅变成 0.75 磅，想保持原样就在 `plot.py` 里写 `AXIS = "black_1.0pt"`。

## 第一次在某台机器上画图

1. **Arial 字体**。Windows 和 macOS 自带，不用管。Linux 服务器上要装一次：Arial 是商业字体，不能随仓库分发，从 Windows 的 `C:\Windows\Fonts\` 拷出 `arial.ttf`、`arialbd.ttf`、`ariali.ttf`、`arialbi.ttf`，放进服务器的 `~/.local/share/fonts/`，再清掉 matplotlib 的字体缓存。不需要管理员权限，步骤见 `skills/plotting/references/setup.md`。没有 Arial 时脚本会直接报错，不会偷偷换字体。
2. **Python 环境**：需要 `matplotlib>=3.8` 和 `numpy`；结构图和组图再加 `ase scipy pillow`，流程图再加 `typst`（第一次编译会联网下载 Typst 包 fletcher）。有 [uv](https://docs.astral.sh/uv/) 的话直接 `uv run plot.py`，依赖自动装。

## 测试

```bash
sh tests/smoke_test.sh                              # 机器上有 Arial 时
PUBSTYLE_ALLOW_STANDIN=1 sh tests/smoke_test.sh     # 没有 Arial 时，用字宽相同的替身字体测试
```

Windows：

```powershell
powershell -ExecutionPolicy Bypass -File tests\smoke_test.ps1
```

## 引用和许可

本仓库使用 MIT 许可证，见 `LICENSE`。引用信息见 `CITATION.cff`。

还没有在真实数据上验证的部分：CP2K `.pdos` 的读取（格式按 CP2K 源代码核对，用合成文件测试），以及结构图里 povray、ovito、jmol 三个可选的包。
