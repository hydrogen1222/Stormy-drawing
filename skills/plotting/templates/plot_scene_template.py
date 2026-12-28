#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "numpy", "scipy"]
# ///
"""__FIGURE_NAME__

说明: __WHAT_IT_SHOWS__
来源: __WHICH_RESULT_OR_PAPER_SUPPORTS_IT__
改动:
"""
# 界面/电极示意图。画的是观点，不是数据：图上每条路径、每一层都要在"来源"里有依据。
# 部件和参数见 references/scenes.md；坐标单位是 cm，左下角是原点，后画的盖住先画的。
# 运行: uv run plot.py（或 python plot.py）
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_style"))
import pubstyle as ps  # noqa: E402
import pubscene as sc  # noqa: E402

ps.require_filled(__file__)

MODES = ("normal", "soft")   # 用户选定色调后只留一个，如 ("soft",)，文件名就不带后缀


def draw():
    s = sc.Scene(8.0, 5.6, "LPSC")
    ncm = s.particle(2.1, 2.9, 1.75, "NCM", layers=18)
    s.interphase(ncm, 0.20, "CEI", span=(-85, 38))
    chain = s.carbon([(4.0, 4.4), (5.6, 4.6), (8.2, 4.2)], touch=ncm)
    s.path([(7.0, 1.35), (5.6, 1.6), (3.0, 2.3)], "ion")
    s.path([(2.7, 3.5), *s.beside(chain[:14], -0.34)[1:]], "electron")
    s.ion(7.15, 1.35)
    s.electron(6.75, 3.95)
    s.label(2.1, 0.55, "NCM")
    s.label(5.6, 0.45, r"Li$_{\rm 6}$PS$_{\rm 5}$Cl")
    s.callout("Carbon", chain[9], (5.7, 5.2))
    s.callout("CEI", ncm.at(-8, 0.1), (4.7, 2.95))
    return s.fig


ps.save_modes(draw, HERE.name, HERE, MODES)
