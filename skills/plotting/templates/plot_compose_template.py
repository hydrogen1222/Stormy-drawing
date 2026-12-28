#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "numpy", "pillow"]
# ///
"""__FIGURE_NAME__

说明: __WHAT_IT_SHOWS__
来源: 本项目的图按最终尺寸重画；data/ 里的图片：__WHERE_THE_PICTURES_CAME_FROM__
改动:
"""
# 组图。字号、线宽不会被缩小：每个面板用它自己 plot.py 里的 draw() 按格子大小重画。
# 运行: uv run plot.py（或 python plot.py）；投稿加 --submit。没有外部图片时来源写"无"。
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_style"))
import pubstyle as ps  # noqa: E402
import pubcompose as pc  # noqa: E402

ps.require_filled(__file__)

# 字母 -> 本项目的图名（编号可省略），或 data/ 里的图片文件名（VESTA、VMD、OVITO 导出的）
PANELS = {
    "a": "structure.png",
    "b": "LPSC_DOS",
    "c": "LPSC_MSD",
}
# 一行一个字符串；同一个字母占几格就有多大，可以跨行；"." 留空
LAYOUT = ["ab",
          "ac"]
WIDTH = "double"             # single 8.3 cm / onehalf 12 cm / double 17.4 cm，或直接写厘米数
ROWS = None                  # 每行高度 (cm)，如 [5.5, 5.0]；None = 自动
LABEL = "(a)"                # "(a)" / "a" / "A"
MODES = ("normal", "soft")   # 用户选定色调后只留一个，如 ("soft",)，文件名就不带后缀
AXIS = None                  # 所有面板统一用这一种图框；None = 0.75 磅黑

pc.compose(HERE, PANELS, LAYOUT, WIDTH, ROWS, LABEL, MODES, AXIS)
