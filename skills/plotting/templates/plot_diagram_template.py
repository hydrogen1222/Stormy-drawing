#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "numpy", "typst>=0.12"]
# ///
"""__FIGURE_NAME__

说明: __WHAT_IT_SHOWS__
来源: __WHERE_THE_CONTENT_CAME_FROM__
改动:
"""
# 图画在 diagram.typ 里（Typst + fletcher，函数见 references/diagrams.md），这里只编译和检查。
# 来源 = 流程、模块名、参数取自哪篇论文、哪个计算目录，或"用户口述"。
# 运行: uv run plot.py（或 python plot.py）；边改边看：VS Code 装 Tinymist，打开 diagram.typ
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_style"))
import pubstyle as ps  # noqa: E402
import pubdiagram as pd  # noqa: E402

ps.require_filled(__file__)

WIDTH = "double"             # 按原大印刷时最宽：single 8.3 cm / onehalf 12 cm / double 17.4 cm
MODES = ("normal", "soft")   # 用户选定色调后只留一个，如 ("soft",)，文件名就不带后缀

pd.render(HERE, WIDTH, MODES)
