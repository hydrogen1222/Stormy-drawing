#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "numpy", "ase", "scipy"]
# ///
"""__FIGURE_NAME__

说明: __WHAT_IT_SHOWS__
来源: __WHERE_THE_STRUCTURE_CAME_FROM__
处理: 无
改动:
"""
# 结构图：球、键、半透明配位多面体，颜色取自项目的颜色登记。来源 = 机器和路径（用弛豫后的
# CONTCAR）；只给 SMILES 的分子，三维坐标是 RDKit 随机构象，不是计算结果，要在"处理"里写明。
# 运行: uv run plot.py（或 python plot.py）
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_style"))
import pubstyle as ps  # noqa: E402
import pubstruct as pst  # noqa: E402

ps.require_filled(__file__)

STRUCTURE = "structure.cif"  # data/ 里的 CONTCAR、POSCAR、CIF、xyz；只有 SMILES 时写 None
SMILES = None
POLYHEDRA = None             # 配位多面体 {(中心, 配位原子): 截断 Å}，如 {("P", "S"): 2.4, ("Ni", "O"): 2.3}
VIEW = (25.0, 15.0)          # (方位角, 仰角)，正交投影
SUPERCELL = (1, 1, 1)
BONDS = None                 # {("Li", "S"): 2.6}；None = 自动；{} = 不画键
RADII = {}                   # 球的显示半径 Å，如 {"Li": 0.4}；默认 0.4 × 共价半径
HIDE = ()                    # 不画的元素，如 ("Li",)
CELL_FRAME = True
PACKAGES = ("raycast",)      # None = 用所有装了的绘图包各画一遍，拼成一张总览给用户挑
MODES = ("normal", "soft")   # 用户选定色调后只留一个，如 ("soft",)，文件名就不带后缀

pst.save(HERE, STRUCTURE, smiles=SMILES, modes=MODES, packages=PACKAGES, polyhedra=POLYHEDRA, view=VIEW,
         supercell=SUPERCELL, bonds=BONDS, radii=RADII, hide=HIDE, cell_frame=CELL_FRAME)
