# 晶体和分子结构图（`--structure`）

```bash
python <skill>/scripts/init_figure.py <项目> LPSC_structure --structure
```

把**弛豫后的**结构（CONTCAR、CIF、xyz）复制进 `data/`，在 `plot.py` 里设下面几项，运行。默认用自带的 `raycast`：正交投影、立体球、半透明多面体，只要 numpy、ase、scipy，元素颜色取自颜色登记，和其他图一致。

| 设置 | 说明 |
|---|---|
| `POLYHEDRA` | 配位多面体，`{("P", "S"): 2.4, ("Ni", "O"): 2.3}`：中心原子、配位原子、截断距离 (Å)。晶胞边上的多面体会自动补全。终端会打印实际配位数，和预期不符（PS₄ 应为 4，NiO₆ 应为 6）就改截断 |
| `VIEW` | `(方位角, 仰角)`，度。层状结构用小仰角，如 `(20, 12)` |
| `SUPERCELL` | 如 `(3, 3, 1)`。原子超过一两百个就该缩小范围，画多了看不清 |
| `BONDS` | `{("Li", "S"): 2.6}`；`None` 自动；`{}` 不画键。画了多面体通常设 `{}` |
| `HIDE` | 不画的元素，如 `("Li",)`，突出骨架时用 |
| `RADII` | 球的显示半径 (Å)，只是画图用的大小 |
| `CELL_FRAME` | 要不要晶胞框 |

规矩：
- 对比几种结构时，视角、超胞、半径、多面体设置完全一致。
- 说明里写清结构文件来源和多面体截断距离。
- 共边多面体（Li₂S 里的 LiS₄）会糊成一片，不画多面体。
- 只有 SMILES 的分子，三维坐标是 RDKit 随机构象，**不能当计算结果**。
- 图例用 `pubparts.element_legend(..., style="ball", labels="below")` 单独画，或在组图里加一格。

## 用户想比较几种绘图包（实验性）

`PACKAGES = None`：所有装了的包各画一遍（raycast、ase、povray、ovito、jmol、materia、rdkit、typed-smiles），`figures/` 里的那张图就是并排的总览，下面写着包名；单张图和 `packages.txt`（哪些跑了、哪些因为什么跳过）在 `_src/<图名>/packages/`。用户选定后写 `PACKAGES = ("materia",)`。只有 raycast 会画多面体。povray、ovito、jmol 还没有在真机上测过。

## 要用 VESTA 或 OVITO 出图时

- 用户自己在 VESTA 里调好的图，导出 PNG（放大倍数调高）放进组图的 `data/`，不用重画。
- **不要从零手写 .vesta 文件**：格式没有公开说明，以前手写的在 VESTA 里只显示一个晶胞框。
- 三维等值面（差分电荷、轨道）用 VMD 或 VESTA 出图，色标条和图例用 `pubparts.py` 配。
