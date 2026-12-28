# 界面和电极示意图（`--scene`）

画颗粒、电解质、碳、界面层和离子/电子路径，用于讲机理、讲计算方案。框 + 箭头的流程图不归这里，用 `--diagram`。

**先想清楚再画**：示意图画的是观点。图上的每一层、每条路径都要在 `plot.py` 的"来源"里有依据（哪个计算、哪篇论文）；还只是猜想的，画成虚线并在图注里写明。一张图只讲一件事。

```python
s = sc.Scene(8.0, 5.6, "LPSC")                     # 画布 cm，整个铺成电解质
ncm = s.particle(2.1, 2.9, 1.75, "NCM", layers=18)  # 圆心 x, y, 半径；layers = 层状结构的倾角
s.interphase(ncm, 0.20, "CEI", span=(-85, 38))     # 界面层：厚度 cm，从 -85° 到 38°（0° 朝右，90° 朝上）
chain = s.carbon([(4.0, 4.4), (5.6, 4.6)], touch=ncm)   # 炭黑链，从颗粒表面开始
s.path([(7.0, 1.35), (5.6, 1.6), (3.0, 2.3)], "ion")    # 弯箭头，经过这些点
```

坐标是 cm，左下角为原点，**后画的盖住先画的**。字 6 磅、线 1 磅，和曲线图一致。

| 部件 | 写法 | 说明 |
|---|---|---|
| 一块材料 | `s.region(x0, y0, x1, y1, "Li metal")` | 矩形：锂金属、集流体、第二种电解质 |
| 颗粒 | `s.particle(x, y, r, "NCM", layers=18)`、`grains=14` | `layers` 画层状氧化物（层间有 Li）；`grains` 画多晶；`seed` 换形状，`roughness` 调圆度 |
| 界面层 | `s.interphase(shape, 厚度, "CEI", span=(起, 止), inner=0)` | 不写 `span` 就包一整圈；第二层用 `inner=` 第一层的厚度 |
| 炭黑 | `s.carbon(点, radius=0.17, touch=颗粒)` | 返回各小球中心；可以画出画布外 |
| 碳纤维、碳管 | `s.fiber(点, width=0.22)` | |
| 路径 | `s.path(点, "ion" 或 "electron", blocked=False)` | 离子绿色实线，电子红色虚线；`blocked=True` 末端画一道横杠，表示过不去 |
| 沿着碳链走 | `s.beside(chain, -0.34)` | 返回与碳链平行的一串点，交给 `s.path` |
| 载流子 | `s.ion(x, y)`、`s.electron(x, y)` | 小球加 Li⁺ / e⁻ |
| 文字 | `s.label(x, y, "NCM")`、`s.callout("CEI", 指向的点, 文字位置)` | 每个部件只标一次 |
| 局部放大 | `disc = s.zoom((x, y), 0.3, (X, Y), 1.75, "LPSC")` | 小圈、两条连线和一个大圆，之后把放大的内容画在大圆上 |
| 表面上的点 | `ncm.at(30)`、`ncm.at(30, 0.1)` | 30° 方向的表面点，第二个数是再往外多少 cm |

材料名决定颜色：`NCM LCO LNO cathode`（藏青）、`LPSC sulfide electrolyte`（桃色）、`halide`（浅绿）、`oxide glass`（青）、`Li metal`、`CEI`（红）、`SEI`（紫）、`coating`（绿）。也可以直接给十六进制色。同一篇论文里同一种材料保持同一种颜色。

看图时查：箭头有没有说清从哪到哪；电子路径是否真的走在碳上而不是穿过电解质；文字压没压住边界（这里不自动检查重叠）。

完整例子在 `examples/demo_new_types.py` 的 `scene` 和 `scene_zoom`。
