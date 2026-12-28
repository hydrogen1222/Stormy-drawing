# 组图（`--compose`）

把项目里的图和外部图片（VESTA、VMD、OVITO、照片）拼成一张带 (a)(b)(c) 的图。

**原理**：不是把 PNG 缩小了贴上去，而是运行每张图自己的 `plot.py` 里的 `draw()`，按它在版面上的实际大小重画。所以字号永远是 7/6 磅、线永远 1 磅，同一行、同一列的图框自动对齐，PDF 里仍是矢量。所有面板用同一种色调和轴样式。

```bash
python <skill>/scripts/init_figure.py <项目> Fig1 --compose
```

```python
PANELS = {"a": "structure.png",      # data/ 里的图片，写完整文件名
          "b": "LPSC_DOS",           # 本项目的图，编号可省略
          "c": "LPSC_MSD",
          "d": "LPSC_RDF"}
LAYOUT = ["aab",                     # 一行一个字符串；字母占几格就多大，可以跨行
          "cdd"]                     # "." 留空
WIDTH = "double"                     # single 8.3 / onehalf 12 / double 17.4 cm
ROWS = [5.5, 5.0]                    # 每行高度 cm；None = 自动
```

## 排版建议

- 双栏一行放 **2–3 张**曲线图。面板宽度不要小于 5 cm，否则刻度数字会挤，检查报 `FAIL ticks`。
- 想要不等宽就多写几个字母：`"aaabbbbb"` 是 3:5。
- 能带加态密度窄条：`"bbbs"`，两张图的纵轴范围设成一样。
- 顺序从左到右、从上到下，和正文里提到的顺序一致；(a) 放最能抓住人的那张。
- 三维结构图、照片这类位图放宽一点，曲线图可以窄。

## 哪些面板怎么处理

| 面板 | 处理 |
|---|---|
| 普通曲线、柱状、色图、示意图（`--scene`） | 按格子重画，矢量 |
| 外部图片 | 自动裁掉四周空白，等比放进格子；在这个大小下低于 300 dpi 报 FAIL，要导出更大的图 |
| 结构图（`--structure`）、流程图（`--diagram`） | 用 `figures/` 里已画好的 PNG，先单独运行过它们的 `plot.py`；流程图按 100% 大小放，放不下才缩小 |

## 常见 FAIL

- `panel b spills out of its cell`：轴标题或刻度数字太长。把这一行加高、多给一个字母，或缩短标题。
- `picture c: only 180 dpi`：VESTA 导出时把放大倍数调高；VMD 用 Tachyon 渲染更大的图。
- `page: ... taller than`：超过 23 cm，拆成两张图。
- `the cell is too small`：图框会小于 1.5 cm，换版面。

改了某张图的数据或样式后，组图要重新运行一次才会跟着变。
