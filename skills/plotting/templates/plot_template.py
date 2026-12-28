#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "numpy"]
# ///
"""__FIGURE_NAME__

说明: __WHAT_IT_SHOWS__
来源: __WHERE_THE_DATA_CAME_FROM__
各列: __WHICH_COLUMN_IS_WHAT__
处理: 无
改动:
"""
# 说明 = 一句话；来源 = 机器、计算目录、怎么提取的；各列 = 含义和单位、画在哪根轴；
# 处理 = 能量零点、归一化、展宽、拟合区间等；改动 = 日期、改了什么、为什么。
# 运行: uv run plot.py（或 python plot.py）；投稿加 --submit（另出 SVG、TIFF、透明 PNG）
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_style"))
import pubstyle as ps  # noqa: E402

ps.require_filled(__file__)

MODES = ("normal", "soft")   # 用户选定色调后只留一个，如 ("soft",)，文件名就不带后缀
AXIS = None                  # 图框：None = 0.75 磅黑；其他见 ps.AXIS_STYLES，如 "black_1.0pt"

data = np.loadtxt(HERE / "data" / "__DATA_FILE__", comments="#", encoding="utf-8")
x, y = data[:, 0], data[:, 1]


def draw():
    reg = ps.ColorRegistry()
    fig, ax = ps.new_figure("standard")
    ax.plot(x, y, color=reg.color("__SERIES__"), label="__SERIES__")
    ax.set_xlim(x.min(), x.max())
    ps.nice_limits(ax, y.max())
    ax.set_xlabel(r"__X_LABEL__")          # 物理量 (单位)，如 r"Time (ps)"
    ax.set_ylabel(r"__Y_LABEL__")
    ps.place_legend(ax)                    # 只有一条曲线时删掉
    return fig


ps.save_modes(draw, HERE.name, HERE, MODES, axis=AXIS)
