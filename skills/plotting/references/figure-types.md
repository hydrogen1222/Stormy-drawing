# 各类图的专门约定

> 只读要画的那一节。代码片段假设已经 `import pubstyle as ps`、`import pubplots as pl`；画图写在 `draw()` 里（每种色调调用一次），读数据写在外面。
> "写进说明"都是指 `plot.py` 开头那几行。能运行的例子（合成数据）：`examples/demo_all_types.py`、`examples/demo_new_types.py`。

## 轴标题速查

照高水平论文的写法定的（2026-12 核对过原图，出处在文末）。

| 图 | 横轴 | 纵轴 |
|---|---|---|
| MSD | `Lag time τ (ps)`，对数 | `Li MSD (Å²)`，对数 |
| 阿伦尼乌斯 | `1000/T (K⁻¹)`，顶部加 `T (K)` | `D (cm² s⁻¹)` 或 `σ (S cm⁻¹)`，对数轴直接标数值 |
| 力 / 能量精度图 | `DFT force (eV/Å)` | `<模型名> force (eV/Å)`，两轴范围相同 |
| RDF | `r (Å)` | `g(r)` |
| 态密度 | `E − E_VBM (eV)`，金属 `E − E_F` | `DOS (states/eV/f.u.)`；界面大模型 `DOS (states/eV)` |
| 能垒 | `Migration distance (Å)` | `Relative energy (eV)` |
| 电压 | `x in Li_xMO₂`，0 到 1 | `Voltage (V vs Li/Li⁺)` |

## 态密度（DOS / PDOS）

三种来源读成同一种对象，画法相同：

```python
d = ps.read_dos(HERE / "data", formula_units=4)                       # VASP：DOSCAR、POSCAR、EIGENVAL
d = pl.read_cp2k_pdos(HERE / "data", formula_units=4, fwhm=0.2)       # CP2K：所有 .pdos 文件
d = pl.read_multiwfn_dos(HERE / "data" / "DOS_curve.txt", ["Ni 3d", "S 3p"], zero=-4.21)   # Multiwfn

def draw():
    fig, ax = ps.new_figure()
    ps.plot_dos(ax, d, ps.ColorRegistry())        # 按元素；只画总的 kind="total"；按轨道 kind={"Ni": ["d"], "O": ["p"]}
    ps.place_legend(ax)
    return fig
```

`print(ps.dos_summary(d))` 给出零点、带隙、展宽，抄进说明。

- **自旋极化**：自动识别。自旋向上画正值、向下画负值，同一元素同一颜色，纵轴对称；带隙取两种自旋里最高的占据态到最低的空态。图注写明向下为负是画图约定。
- **零点**：绝缘体放在价带顶（最高占据能级，不用 E-fermi，它在带隙里的位置是随意的）；金属或有分数占据时放在费米能级。要指定就传 `zero="vbm"`、`"fermi"` 或一个能量（CP2K）。
- **归一化**：`formula_units` 必须给，函数不猜。界面、表面模型没有意义明确的化学式单元，用 `formula_units="cell"`，纵轴变成 states/eV。
- **能量范围**：默认从最靠近价带顶的那组价带底部到导带底以上 3 eV；`xlim=(lo, hi)` 可以改。总态密度浅灰填充；带隙自动标双向箭头。

**VASP**：要 `LORBIT = 11`（或 10）。元素曲线是原子球内的投影，加起来不等于总态密度。画图不另加平滑。缺 `EIGENVAL` 会报错；确知是金属才用 `assume_metal=True`。

**CP2K**：把这一次计算的所有 `*.pdos` 复制进 `data/`。
- 认得三种格式：2026.1 及以前的、2026.2 起多了 `Total` 列的、`&CURVE` 输出的 `*_curve-*.pdos`。2026.2 的 k 点计算**只输出 `_curve` 文件**，要在输入里写 `&PDOS` 的 `&CURVE`。
- 分立能级必须展宽才能画，`fwhm`（半高宽，默认 0.2 eV）写进说明和图注。`_curve` 文件保留 CP2K 自己的展宽。
- 自旋文件要 ALPHA 和 BETA 成对。投影加起来正好是总态密度。
- 想看空态要在算的时候给够 `ADDED_MOS` 或 `NLUMO`；画的范围超过算出的最高能级会报错，不会画出假的空白。
- 反铁磁或界面模型里同一元素分了几个 kind（Ni1、Ni2），用 `by="kind"` 分开画。

**Multiwfn**：主功能 10，画出图后选 `Export curve data to plain text file`，得到 `DOS_curve.txt`。
- 片段名按在 Multiwfn 里定义的顺序给。开壳层体系在菜单里切换自旋各导出一次，第二份用 `beta=` 传。
- `zero`：在 Multiwfn 里已经把 HOMO 移到 0 就不用给；没移就给 HOMO 的能量。`unit` 按它屏幕上写的第一列单位。
- 展宽和投影方法（Mulliken、SCPA、Hirshfeld）写进说明。

**OPDOS**（两个片段之间的成键）：定义了片段 1 和 2 再导出，文件会多一列。`pl.plot_opdos(ax, d)`：正值成键（红），负值反键（蓝）。单独画一张，不和态密度叠在一起。

## 能带

- 画布 `tall`（6 cm × 8 cm）。配态密度时，右边另画一张 `strip`（3 cm × 8 cm）的态密度窄条，**两张纵轴范围完全一致**，窄条不显示纵轴数字（`ax.tick_params(labelleft=False)`），横轴是态密度。之后在图像编辑软件里左右拼接。
- 零点同态密度（价带顶），纵轴 `r"$E-E_{\rm VBM}$ (eV)"`，零点画水平参考虚线。
- **读数据和画图直接用 `pubstyle.py` 里的函数**，不要自己写：
  ```python
  b = ps.read_bands(HERE / "data")       # 读 data/ 里的 EIGENVAL、POSCAR（或 CONTCAR）、KPATH.in

  def draw():
      fig, ax = ps.new_figure("tall")
      ps.plot_bands(ax, b)               # 零点、竖线、标签、带边点、带隙标注都在里面
      return fig

  ps.save_modes(draw, HERE.name, HERE)
  # print(ps.bands_summary(b)) 给出零点、带隙，抄进说明
  ```
  把计算目录里的 `EIGENVAL`、`POSCAR`、`KPATH.in`（金属还要 `OUTCAR`）复制进图文件夹的 `data/` 即可。只读普通文本文件，有没有启用 HDF5 都一样，不需要 py4vasp。
- **两种 k 点写法都支持**：普通 PBE 能带（整条路径都有权重）；HSE06 的"SCF 网格 + 零权重路径点"（vaspkit 251）——有零权重点时只画零权重点，网格点不画，但价带顶按所有点（含网格）找。KPOINTS + KPOINTS_OPT 的写法（输出在 vasprun.xml 里）暂不支持。
- 路径中间的断开（如 U|K）自动识别，k 距离按真实倒格矢计算。读数据后先检查 `b.off_path`：为 True 说明带边在 SCF 网格上而不在画出的路径上，说明 要写明。
- 自旋极化（ISPIN=2）自动识别：自旋向上藏青实线，向下红色虚线，图注写明。带隙取两种自旋里的带边。
- **检查数据本身**：硅这类简并点（Γ 处价带顶三重简并）若三条带差 0.02 eV 以上，说明计算没收敛（EDIFF 太松或迭代太少），先告诉用户重算，不要照画。
- 高对称路径用 vaspkit 的 303 功能生成（按晶体对称性自动给路径），路径和 KPATH 文件来源写进说明。
- 高对称点处画灰色细竖线；横轴刻度标签用正确符号：`r"$\rm\Gamma$"`，不能写成 G；路径断开处标成 `"X|U"`。横轴不画次刻度，不写横轴标题。
- 普通能带全部用一种深色（`"0.15"`），线宽 1.0 磅（`ps.DATA_LW`）。价带顶和导带底各画一个小实心圆点（价带顶 `ps.CATEGORICAL[1]`、导带底 `ps.CATEGORICAL[0]`，`clip_on=False`；`ps.plot_bands` 已经这样画），之间用 `ps.gap_arrow(ax, 0.0, e_cbm, y=k位置, vertical=True, text_fmt="{:.2f} eV\n(direct)")` 标带隙，数值和 direct 分两行，免得文字横跨高对称点竖线（间接带隙写 indirect）。
- 带隙和直接/间接取自 EIGENVAL 里**所有** k 点（杂化泛函的 SCF 网格也算），不是只看画出来的路径：直接带隙 = 同一个 k 点同时有价带顶和导带底（简并、对称等价的点按能量相同处理，不按横轴位置比）。带边不在画出的路径上时，图上不画带隙标记和数值，说明里写全局带隙和路径上的带隙（`bands.gap`、`bands.gap_path`）。
- 金属的零点是 OUTCAR 里**最后一个** `E-fermi`；应取产生电荷密度的自洽（SCF）计算的 OUTCAR，非自洽能带计算的 E-fermi 可能有偏移，说明里写明用的是哪一个。
- 能量范围规则同态密度，能带图和窄条用同一个范围。
- 按元素着色的能带只在讨论成键时画。
- 计算方法（PBE 还是 HSE06，HSE06 能带用的是哪种做法）写进说明，图上不写。

## 迁移能垒（NEB）

- 数据来自 VTST 的 `nebresults.pl`（生成 `neb.dat`、`spline.dat`）或 vaspkit 的 NEB 后处理。
- **横轴默认用迁移距离**：`"Migration distance (Å)"`，取 neb.dat 里累计的距离列。备选"Reaction coordinate"（0 到 1，不同路径间无法比较长短）。Å 直接写在文字里即可，它不是上下标。
- 纵轴 `"Relative energy (eV)"`，起点结构能量设为 0。
- 每个中间结构画一个空心圆；连线用 `spline.dat` 的样条插值，不自己拟合。
- **能垒取中间结构里的最高能量**，不取插值曲线的最高点，标在最高点上方，两位小数，写进说明。
- 起点和终点能量不同（不对称路径）时，正向、逆向两个能垒都标出。
- **爬坡图像**：读这次计算的 INCAR，`ps.incar_true(path_to_INCAR_copy, "LCLIMB")`。为真时把最高的那个点画成实心圆；为假时全部空心，并在 说明里写"未使用爬坡图像，能垒可能偏低"。（INCAR 同样要复制进图文件夹。）INCAR 里没写 `LCLIMB` 时，`incar_true` 会报错而不是猜：它的默认值随 VASP/VTST 版本而异，请在 INCAR 副本里明确写出；确实要假定时用 `default=True/False`，并把这个假定写进说明。同一行用分号写的多个标签（`ICHAIN = 0 ; LCLIMB = .TRUE.`）能正确识别。
- 纵轴用 `ps.nice_limits(ax, emax, headroom=0.25, pad_low=0.25)`：上面给数值标注留空，下面不让圆点压在图框上。
- 几条路径比较：放在同一张图，横轴统一用迁移距离，颜色 `reg.color("path A", "structure")` 这类。

## 径向分布函数（RDF）

- 横轴 `r"$r$ (Å)"`，**最远只画到晶胞最短边长的一半**，再往外受周期性边界影响失真。
- 纵轴 `r"$g(r)$"`，从 0 开始，远处应趋于 1；明显不趋于 1 时先查数据，不要直接画。
- 默认原子对 Li–S、Li–Cl、Li–Li（按体系实际情况），图例用短横线"–"连接元素，颜色 `reg.color("Li-S", "pair")`。
- 说明里写清：轨迹来源、丢掉的平衡段时长、用于平均的帧数、分格宽度。
- 配位数曲线 *n*(*r*) 不和 *g*(*r*) 共用一张图（那需要第二根纵轴），单独画。
- 不同温度对比时用 `ps.ordered_colors`。

## 均方位移（MSD）

```python
D = pl.msd(ax, lag, {"800 K": msd_800, "600 K": msd_600}, colors, fit=(50, 400))   # 返回各温度的 D (cm²/s)
```

- **横轴是 lag time（时间间隔 τ），不是模拟时间**：MSD 对所有时间起点取了平均，横轴是"隔了多久"。kinisi、MDAnalysis 这类工具给出的都是这种。只从第一帧算的位移才写 `Time (ps)`，那种曲线噪声大，不用来拟合扩散系数。
- 默认双对数，并画一条斜率为 1 的灰虚线：曲线和它平行的那一段才是扩散区，平台是离子在笼子里振动。`log=False` 画线性轴。
- 拟合区间（浅灰）取在扩散区里：前面避开振动平台，后面避开最长 lag 的一半以后，那里独立样本太少。区间写进说明。
- *D* = 斜率 / 6（三维；层状材料的二维扩散传 `dim=2`）。这是示踪扩散系数。
- 默认画 Li；可另画骨架元素（P、S）说明它们不动。温度越高颜色越深，用 `ps.ordered_colors`。

## 阿伦尼乌斯图

```python
fig, ax = ps.new_figure(top_axis=True)
Ea, err, D300 = pl.arrhenius(ax, T, D, err=sd, label="Crystal", extrapolate=300)
ps.place_text(ax, rf"$E_{{\rm a}}$ = {Ea:.2f} ± {err:.2f} eV")
```

- 纵轴是对数轴，直接标 *D* (cm² s⁻¹) 或 *σ* (S cm⁻¹) 的数值，不写 log₁₀(*D*)。横轴 1000/*T*，顶部自动加温度轴。
- 电导率用 `quantity="sigma"`：按 ln(*σT*) 拟合，和 *D* 得到同一个活化能；直接拟合 ln *σ* 会差几十 meV。
- `extrapolate=300` 把拟合线延长到室温，画实心菱形。图注必须写明是外推值；中间有相变时不能外推。
- 给了 `err`（几次独立模拟的标准差）就画误差棒并按它加权。少于四个温度不给活化能误差。
- 第二种材料在同一个 `ax` 上再调用一次。

## MLIP 精度图（parity）

```python
ref, pred, el = pl.read_parity(HERE / "data" / "test.xyz", ref_key="dft_forces", pred_key="mlip_forces")
fig, ax = ps.new_figure("square", colorbar=True)
pl.parity(fig, ax, ref, pred, model="DPA-4")               # 按点的密度上色
# 按元素上色：ps.new_figure("square")，pl.parity(..., species=el, reg=ps.ColorRegistry())
```

- 自动标 MAE 和 RMSE（meV）。**只用测试集**，说明里写明测试集怎么来的、多少帧，不要把训练集混进去。
- 参考值和预测值分在两个文件时，`read_parity(dft.xyz, mlip.xyz)`，帧和原子顺序必须一致。
- 能量用 `quantity="energy"`：先按参考能量拟合出每种元素的能量，从两边同时减掉。误差不变，但图上看到的是构型之间的差别，而不是化学式的差别。
- 两轴范围相同，且不许小于数据范围：截掉坐标轴会把离群点藏起来，函数会报错。
- 点多时按密度上色（色标是每格的点数）；想说明哪种元素误差大才按元素上色，返回值里有每种元素的误差。
- 比较几个模型的误差用分组柱状图，不要把几个模型叠在一张精度图上。

## 收敛测试

```python
x_ok = pl.convergence(ax, cutoff, dE, 1.0, "CUTOFF (Ry)", r"$|\Delta E|$ (meV/atom)")
```

- `change` 是相对最密那个设置的差；纵轴是绝对值、对数。浅灰区是容差以内。
- 实心点是收敛值：**从它往后全部在容差内**才算，中间碰巧掉进去一次的不算。返回这个值。
- 能量、力、应力单位不同，各画一张，用组图拼在一起。

## 脱锂电压

```python
seg, unstable = pl.voltage_profile(x, E_per_fu, mu_Li)     # mu_Li：锂金属每个原子的能量，同一套方法
pl.plot_voltage(ax, seg, label=r"Li$_x$CoO$_{\rm 2}$")
```

- 只有落在凸包上的组分参与，不稳定的在 `unstable` 里给出高出凸包多少 eV，写进说明。
- 这是 0 K 的平均电压，不含熵，图注写明。实验曲线用 `experiment=(x, V)` 叠上去，灰虚线。
- `values=True` 在每个台阶上标数值，只画一种材料时用。

## 状态方程（EOS）

```python
fits = pl.plot_eos(ax, {"CP2K": (V, E), "VASP": (V2, E2)}, colors, atoms=4)
```

- 三阶 Birch–Murnaghan 拟合，返回每原子的 *V*₀、*B*₀ (GPa)、*B*₀′。各条曲线相对自己的最低点，不比较绝对能量。
- 至少五个体积（建议七个，±6%），最低点要在范围内，否则报错。

## 二维色图

- 有正负的量（差分电荷密度、电荷转移）：`cmap=ps.DIVERGING`，色标范围对称（`vmin=-a, vmax=a`），零点白色。
- 只有正值的量（锂离子概率密度、电荷密度）：`cmap=ps.sequential_cmap()`，零为白色。
- 范围固定、有物理分界的量（ELF 等，0 到 1）例外，用 `cmap="turbo"`，见下面 Multiwfn 平面图一条。
- **从分子动力学轨迹统计的密度图**（例如某一层里锂离子的概率密度）看起来"糊"、一格一格、满是噪点，原因不在图片分辨率，而在数据：分格太粗（0.25 Å 一格时，每个格子在图上就是一个看得见的小方块），每格里的计数又少（帧数少时低密度区全是零星噪点）。做法：
  1. 分格宽度 0.1 Å（`np.histogram2d`，范围取整个晶胞边长）。
  2. 用 `ps.smooth_density(H, sigma_bins=0.2 / 0.1)` 做高斯平滑，σ = 0.2 Å，周期性边界（默认 `periodic=True`）。平滑核归一化，原子总数不变。σ 不要超过 0.3 Å，否则相邻位点会糊在一起。
  3. 平滑之后再换算成密度：除以帧数、每格面积、层厚，单位 nm$^{-3}$。
  4. `ax.imshow(rho.T, origin="lower", extent=..., interpolation="bilinear")`。没平滑的原始计数不许用 bilinear 插值去"抹平"。
  5. 噪点还是多，就多用一些帧（加长轨迹或减小取样间隔），不要加大 σ。
  6. 说明里写清：层的位置和厚度、分格宽度、σ、用了多少帧、色标上限是否截断。
- 横纵轴都是 Å 时 `ax.set_aspect("equal")`，不许拉扁。这时画布可能留白，属正常。
- 用 `ps.new_figure(colorbar=True)` 建图，`ps.add_colorbar(fig, ax, im, label)` 加色标条（右侧，标题写物理量和单位）。对比的几张图色标范围完全一致。
- 切片平面上的原子用小圆点标出（颜色取自登记文件，黑色细描边）。
- 说明里写清：切片平面由哪几个原子或哪个晶面确定、插值方式、色标范围及是否截断。
- **Multiwfn 平面图（ELF、电子密度的切片）**：在 Multiwfn 主功能 4 里选函数、点数和由三个原子定义的平面，关掉图窗后在结果菜单里选 `Export the current plane data to plane.txt`（编号以屏幕为准），把文件复制进 `data/`。导出时屏幕会写 `length unit is in Angstrom`，文件有 6 列：前三列笛卡尔坐标 X Y Z，第 4、5 列是图上的 x、y，最后一列是数值。用 `m = ps.read_plane("data/plane.txt")` 读入：默认坐标是 Å（屏幕写的是 Bohr 就传 `unit="bohr"`），图的横纵轴 `m.u`、`m.v` 与 Multiwfn 的图一致，数值原样返回。
  - 起图用 `init_figure.py <项目> <名字> --plane`：生成的 `plot.py` 读 `data/plane.txt` 和 `data/atoms.txt`（每行 `序号 元素 x y z`，Å，序号与 molden 一致），离平面不超过 `H_MAX`（默认 0.4 Å）的原子自动画点加标签，换一个平面只需换这两个文件。
  - 同一篇文章里几张平面图要放进同一版面时，`WINDOW = (6.5, 6.5)`（Å，各图取同一个值）：每张图都只显示这么大的窗口，所以画布一样大、每厘米对应的 Å 数也一样，图上的原子和字号在 Inkscape 里不会一张大一张小。导出的平面必须不小于 `WINDOW`，否则脚本会报错，不会留白边；不要用把坐标轴硬撑到 0–8 的办法，那会在数据外留白。
  - 清晰度：模板先把格点重采样到 `IMAGE_PX`（默认 1500）像素再用 `interpolation="none"`，矢量文件里就是 1500 像素。ELF 很光滑，格点 0.03 Å 左右（200×200）已经够，不必导出上 GB 的文件。
  - 坐标轴：`u`、`v` 是平面内以 Å 计的位置，原点默认在 Multiwfn 的格点角，数字本身没有物理含义。把 `ORIGIN_ATOM` 设成关键原子（如 `"O337"`），轴上的数就变成离它多远，可以直接读出 Li–O 的距离；几张图（几处接触）用同一种原点约定。
  - ELF 的范围固定为 0 到 1，色标用 Turbo：`im = ax.imshow(m.Z, origin="lower", extent=m.extent, cmap="turbo", vmin=0, vmax=1, interpolation="bilinear")`，色标标题写 `"ELF"`，同一组图（几处接触）色标必须同为 0–1。ELF 是解析光滑的场，可以用 bilinear；上面"不许"针对的是没平滑的原始计数。
  - 为什么这里不用白到深色的 `sequential_cmap()`：ELF 的 0.5（均匀电子气）是有物理意义的分界，文献也习惯用蓝到红的彩虹色读它；白底渐变会把 0.2–0.8 之间的区域糊成一片同色。Turbo 色相顺序是紫蓝、青绿、黄、橙红，近似 Multiwfn 默认的彩虹色（不是同一张色表），也是 VMD 的 Turbo 色标（`pubparts.colorbar` 的默认），和之后画的三维图配得上。`soft` 模式不改它，两种模式的色标一样。
  - Turbo 对红绿色盲不友好：说明里写明色标，图里重要的结论靠位置和原子标注说明，不要只靠颜色。
  - 文件带三维坐标（6 列或 4 列）时，`u, v, h = m.project(xyz)` 把同一结构的原子坐标（Å）投到切片上，`h` 是离平面的距离。只标 `h` 小于约 0.5 Å 的原子（颜色取自登记文件）；离得更远的原子，价层被平面截到也会出现色块，但那不是平面上的原子，不画点。
  - 文件只有两列坐标（`x y 数值`）时 `m.project` 会报错，原子位置从 Multiwfn 带原子标注的图上读，写进说明。
  - 用赝势（如 CP2K 的 GTH）时，Li 的 1s² 作为价电子被显式保留，会出现 ELF≈1 的圆盘；O、S、Cl、P 的内层被赝势替掉，原子核处是低值小点，周围一圈是价层。说明里注明，免得把 Li 圆盘当成键。
- 三维等值面属于结构图，见 `structures.md`。

## 沿某个方向的分布（界面剖面）

- 横轴是到界面的距离，例如 `r"$\zeta$ (Å)"`，界面处 `ax.axvline(0, **ps.REFERENCE_LINE)`；需要基准值（如比值 1）时同样画参考虚线。
- 一侧区域用浅灰背景 `ax.axvspan(x0, 0, color="0.93", zorder=0)`，区域名用 `ps.place_text(ax, "Crystal", x_range=(x0, 0))`，它会自己找空地，不压曲线（曲线挤在下面时加 `prefer="top"`）。
- 不确定度用同色浅色带 `fill_between(alpha=0.15)`，说明里写明带宽代表什么（标准差、几次独立模拟）。
- 两个因素交叉（界面 × 方法）时用 `ps.factor_legend`，见 SKILL.md。

## 柱状图

- 纵轴**必须从 0 开始**。从中间开始会把小差别放大成大差别。
- 柱子之间留空隙，柱子用登记文件的颜色（`group="structure"`），可加 1.0 磅深色描边（`ps.DATA_LW`）。
- 柱顶标数值时位数统一。
- 误差棒带短横帽，线宽 1.0 磅，说明里写明误差棒代表标准差还是标准误差。
- 柱子的填充（`ps.stacked_bars`、`ps.paired_bars` 的 `fill`）：`"solid"` 实心加深色描边（默认，最清楚）；`"pale"` 浅色填充、用本色描边，即文献里常见的低饱和风格；`"gradient"` 从柱端的颜色渐变到底部的浅色，同样本色描边。配 soft 色调模式最安静。用户选定后同一篇文章统一。

## 双纵轴柱状图（每个构型两种量）

用途：每个构型（或体系）有两种单位不同的量，并排成一对柱子，左轴一种、右轴一种。典型是吸附：吸附能 (eV) 和最短接触距离 (Å)；也适用于吸附能和电荷转移。文献里常在每对柱子上方贴吸附构型的结构图。

```python
fig, ax = ps.new_figure(right_axis=True)          # 右边预留和左边一样宽的位置
ps.paired_bars(ax, ["1", "2", "3", "4"], e_ads, d_min,
               r"$E_{\rm ads}$ (eV)", r"$d_{\rm Li{-}O}$ (Å)",   # 左轴、右轴标题
               "Adsorption energy", "Li–O distance",             # 图例里的名字
               reg.color("Adsorption energy", "series"), reg.color("Li-O distance", "series"),
               picture_room=0.4)                  # 顶部 40 % 留给贴结构图
ax.set_xlabel("Configuration")
```

- `ps.paired_bars` 一次做完：两组柱子、两根纵轴的范围和刻度、每根柱子末端的数值（`ps.label_bar`）、顶部一行图例。不要自己用 `ax.twinx()` 拼。
- 两根轴都从图框底边的 0 开始，顶端都是带数字的主刻度。**全为负的量（吸附能、结合能）画在向下的轴上**：底边 0，顶端最负，柱子向上长，结合越强柱子越高，和文献习惯一致。一组数里有正有负时报错（这种图要零线在中间，用普通柱状图）。
- 数值只写数字，单位在轴标题里，不在每根柱子上重复写 “eV”“Å”。位数用 `left_decimals`（默认 2）、`right_decimals`（默认 1）统一设。
- `picture_room`：图框顶部留给结构图的高度比例（0 到 0.7）。图例放在最上面一行，结构图贴在图例和数值之间的空白里。不贴图时用 0（默认），轴顶按“最大值加约 10%”的规则。
- `fill`：`"solid"`（默认）、`"pale"`、`"gradient"`，见上面“柱状图”一节（旧写法 `gradient=True` 等同于 `fill="gradient"`）。
- 轴标题和其他文字一样是黑色。文献里用柱子颜色写轴标题来区分左右轴，这里靠图例区分。
- **一张 8 cm 的图放 4 对柱子比较宽裕，5 对已经很挤，再多放不下。** 数值标签（如 −0.41）比柱子宽，短柱旁边的高柱会挡住它；`ps.label_bar` 会把标签往旁边挪一点，挪不开时检查报 `FAIL overlap`。放不下时先告诉用户（拆成两张图，或者商量用更宽的画布），不要缩小字号。
- 两根轴的量不要互相比较高低（左右刻度不同），图注里写清楚左轴和右轴各是什么。

## 分组柱状图（每个类别几种量并排，每根柱子都标数值）

用途：同一单位的几个量并排比较，每根柱子写出数值，读者不用自己做加法。例如吸附能的总量和它的色散、非色散两部分：

```python
fig, ax = ps.new_figure()
names = ("Total", "Dispersion", "Non-dispersion")   # 每组里从左到右
ps.grouped_bars(ax, ["(111)", "(110)"],
                {"Total": e_ads, "Dispersion": e_disp, "Non-dispersion": e_ads - e_disp},
                {n: reg.color(n, "series") for n in names}, fill="pale")
ax.set_xlabel("Surface facet")
ax.set_ylabel("Adsorption energy (eV)")
```

- 和叠加柱状图的区别：叠加柱只标总量，各段数值看不见；分组柱每个数都标出来。需要读者看到每个数时用分组柱，总量有就要放在每组最左边。
- 所有值同号；全为负时画在向下的轴上。三个量时 8 cm 的图大约放三组，再多数值会挤，检查会报 FAIL。
- 结构图不要贴进柱状图里：两个晶面的 slab 形状不同，贴进去大小、比例都对不上。结构图单独做成面板，放在柱状图旁边拼。

## 叠加柱状图（一个总量拆成几部分）

用途：每个类别一根柱子，柱高是总量，柱子由几段叠成，例如吸附能拆成色散部分和其余部分。

```python
fig, ax = ps.new_figure()
names = ("Dispersion", "Non-dispersion")           # 从下往上
ps.stacked_bars(ax, ["(111)", "(110)"],
                {"Dispersion": e_disp, "Non-dispersion": e_ads - e_disp},
                {n: reg.color(n, "series") for n in names},
                fill="pale")
ax.set_xlabel("Surface")
ax.set_ylabel(r"$E_{\rm ads}$ (eV)")
```

- 各段必须同号。有正有负的几部分不能叠成一根柱子（会报错），改成并排画。全为负（吸附能）时画在向下的轴上，底边 0，柱子向上长。
- 柱顶只写总量（`decimals` 位小数）。各段的数值不写在柱子里面（小段放不下，字压在色块上检查也会报 FAIL），写进 说明 和图注，例如“色散约占 10%”。
- 图例从上到下和柱子里各段从上到下的顺序一致（`stacked_bars` 自动排好）。
- 只有两三个类别时柱子默认宽 0.35，不要加宽；横轴范围固定在每个类别两边各留 0.6。

## 矢量部件（`pubparts.py`）

用途：VMD、VESTA、OVITO 的位图是图的主体，周围的色标条、图例、比例尺等在这里画成矢量，再拖进 PS/AI 里拼。每个部件就是一张普通的图：新建一个图文件夹（如 `ESP_colorbar`），`plot.py` 里 `import pubparts as pp`，`draw()` 返回部件，照常 `ps.save_modes(...)`。尺寸单位是 cm，存成多大放进 PS 就是多大。拼图时用 PDF 或 SVG，文字可编辑，背景透明。

```python
import pubparts as pp
def draw():
    return pp.colorbar(-0.05, 0.05, "ESP (a.u.)")     # 竖的 Turbo 色标条
    # VMD 里 Method 选的是 BWR 时：pp.colorbar(-0.05, 0.05, "ESP (a.u.)", cmap="bwr")
```

**色标条的参数全部来自 VMD 的设置，不许猜，画之前向用户确认这五项**：
1. **Data Range 的 min / max**：Graphics > Representations 窗口里的 Color Scale Data Range 两个框。没有加载分子时看不到，请用户回忆当时设的范围（ESP 通常是对称的 −a 到 a，问 a 是多少）。
2. **单位**：VMD 不记录单位，由数据来源定（Multiwfn 导出的 ESP 是 a.u.）。
3. **Method**（Graphics > Colors > Color Scale）：Turbo 用默认的 `cmap="turbo"`；BWR（蓝白红，带正负的 ESP 常用）写 `cmap="bwr"`；RWB 写 `cmap="rwb"`；BGR 写 `cmap="bgr"`。其他 matplotlib 色标名也可以，但只有这四个和 VMD 的同名色标对得上。
4. **Midpoint**：默认 0.50；改过就传 `midpoint=`（只对 bgr / bwr / rwb 有效）。
5. **Offset**：不支持。VMD 里不是 0.00 时，让用户先调回 0.00 并重新出图，否则色标条和位图对不上。

| 部件 | 函数 | 要点 |
|---|---|---|
| 色标条 | `pp.colorbar(vmin, vmax, title, cmap, orientation, length_cm, thickness_cm, ticks, decimals, bands, reverse, midpoint)` | `cmap` 和 `midpoint` 见上；数值范围必须和 VMD 的 Color Scale Data Range 一致（第一个值对应最左端颜色，最后一个值对应最右端，中间线性）；`bands=n` 对应 VMD 的 posterize，`reverse=True` 对应反转。**不随柔和模式变色**，必须和位图保持一致。拼图前取 VMD 图里几个像素和色标条对一下 |
| 弱相互作用色标条 | `pp.nci_colorbar(method, vmin, vmax, unit, labels, spans, boundaries, bond, header, length_cm)` | IRI / NCI(RDG) / IGMH 的 sign(λ₂)ρ 色标，VMD 的 BGR 配色，照卢天老师的图例画：上方 ρ、λ₂ 两行加 sign(λ₂)ρ 增减箭头，两端标数值和单位，下方三个彩色花括号写相互作用类型，蓝端外虚线箭头标 ρ≫0 的键。`iri`/`nci` 用 IRI 图例的措辞和 −0.04~0.02，`igmh` 用 IGMH 图例的措辞（含纯离子键、"有不可忽略共价性的键"）和 −0.05~0.05。见下方流程 |
| 等值面图例 | `pp.isosurface_legend([0.002, -0.002], unit=..., title="Isovalue")` | 颜色默认正红负蓝（和 `ps.DIVERGING` 两端一致）；VMD 里用了别的颜色就把 `(值, 十六进制色)` 对传进去 |
| 元素图例 | `pp.element_legend(["Li", "P", "S", "Cl"], colors=, style=, radii=, labels=, scale=)` | 颜色取自登记文件（和曲线图一致，随色调模式变）；要和 VESTA / VMD 原子颜色一致时用 `colors={"Li": "#..."}`，给定的色号原样使用（VESTA：Objects → Properties → Atoms，或用吸管）。默认是平的小圆点；论文里常见的那种带高光的球、按原子大小区分、元素符号在球下面：`style="ball", radii="covalent", labels="below"`。`radii` 也可以给字典 `{"Li": 0.2}`（单位 cm），`scale` 整体放大缩小。球是矢量圆层叠出来的，不是位图 |
| 坐标轴三角 | `pp.axes_triad(rotation, labels=("a", "b", "c"), vectors=晶格矢量)` | `rotation` 可直接给 VMD 的 `molinfo top get rotate_matrix`（4×4）；非正交晶胞传 `vectors`；朝向观察者的轴按投影画得很短 |
| 比例尺 | `pp.scale_bar(5, "Å", cm_per_unit)` | `cm_per_unit` = 图放进版面后 1 Å 有多少 cm（量一条已知长度，如晶胞边长，再相除）；条的长度就是这么长 |
| 区域条 | `pp.region_strip([("Crystal", 15), ("Glass", 15)], axis_label=..., boundary_extra_cm=0.4)` | 只看长度比例；虚线边界可延伸出去穿过相邻的图 |
| 能级图 | `pp.level_diagram(columns, links=...)` | 普通带框图，按常规检查；HOMO/LUMO、带边、缺陷态 |
| 放大小图框 | `pp.add_inset(ax, (x0, x1, y0, y1), (x, y, w, h))` | 加在任意普通图里，自动画虚线框和连线，返回小图的坐标轴，把同样的数据画进去 |
| 自由排版 | `pp.new_part(w_cm, h_cm)` 加 `pp.arrow / dashed_box / dashed_circle / dimension / label / line` | 箭头、虚线框、距离线（如 `2.45 Å`）、"Move up 0.6 Å"这类标注；坐标单位是 cm |

**画 VMD 静电势/轨道色标条的流程：**
1. 先向用户要三样：①Color Scale Data Range 的 min 和 max（VMD Tk Console 里 `mol scaleminmax top <repid>` 会返回，点过 Autoscale 的话就是数据的最小最大值）；②单位（a.u. 还是 kcal/mol 等）；③竖放还是横放。没有这两个数就不要猜，色标条数字错了从图上看不出来。
2. 默认是长而细的（长 6 cm、厚 0.22 cm），约 5 个整齐刻度，画布按内容裁掉空白。字号固定（刻度 6 pt、标题 7 pt），和其他图一致，不改。
3. 用户用一句话微调时，对应改这些参数：

| 用户说 | 改什么 |
|---|---|
| 更长/更短/更细/更粗 | `length_cm` / `thickness_cm` |
| 刻度和 VMD 自带的一样（11 个等分） | `ticks=11` |
| 刻度少一点/多一点 | `ticks=n`，或直接给列表 `ticks=[-40, -20, 0, 20, 40]` |
| 数字取整/多保留一位 | `decimals=0` / `decimals=2` |
| 横放 | `orientation="horizontal"` |
| 颜色分成几档（VMD 的 posterize） | `bands=n` |
| 颜色反过来 | `reverse=True` |
| 两端有超出范围的值 | `extend="both"`（或 `"min"` / `"max"`） |
| 改标题或单位 | 改 `title` |

刻度数字互相挤在一起时函数会报错并说明解决办法（少几个刻度、少几位小数、加长色标条），不会生成难看的图。字体的大小不能改：这是仓库的规则，需要缩放就在 PS 里整体缩放。

**画 IRI / NCI / IGMH 色标条的流程：**
1. 先问用户用的是哪种方法，以及 VMD 里 Color Scale Data Range 有没有改过（Representations → Trajectory，或脚本里的 `mol scaleminmax`）。没改过就用 `method` 的默认值，改过就传 `vmin`/`vmax`。
2. 默认横放、色标条长 9 cm，各部分的文字和花括号位置都照卢老师对应方法的图例。花括号的范围是定性划分，不是阈值；用户要改就传 `spans=((起,止),(起,止),(起,止))`（色标长度的比例），或 `boundaries=(b1, b2)`（a.u.，三段相接）。
3. 微调：花括号文字用 `labels=(吸引, vdW, 排斥)`，`\n` 换行，`labels=None` 不画花括号；`header=False` 去掉上方 ρ/λ₂ 两行；`bond=True/False` 开关 ρ≫0 的虚线箭头，文字用 `bond_label`；`unit=""` 去掉两端单位。文字互相挤到时函数报错，按提示加长色标条或换行。
4. 普通 `pp.colorbar` 也能画 BGR：`cmap="bgr"`；BWR、RWB 同理（`cmap="bwr"`、`cmap="rwb"`）。

- 部件的检查：字体、字号、粗体、线宽（含方框、箭头的轮廓）和画布边缘照常检查；自由排版里文字压在线上是故意的，所以不查重叠。
- 所有线 1.0 磅、文字 6 pt（色标条标题 7 pt）、深灰 `0.15`，和其他图一致。
- 全部部件的示例：`examples/demo_parts.py`。

## 轴标题的出处

直接看过原图：MSD 横轴 "Time lag τ" [Chen 2025, Nat. Commun.](https://doi.org/10.1038/s41467-025-56322-x)、"τ" [Gao 2025, Nat. Commun.](https://doi.org/10.1038/s41467-025-65496-3)、"Δτ" [Musaelian 2023, Nat. Commun.](https://doi.org/10.1038/s41467-023-36329-y)，都是双对数；kinisi 的方法论文称它为 time interval（[McCluskey 2025, JCTC](https://doi.org/10.1021/acs.jctc.4c01249)）。*D* 对数轴对 1000/*T*：Gao 2025、[Nam 2025, Nat. Mach. Intell.](https://doi.org/10.1038/s42256-025-01125-4)。电压台阶和自旋态密度：[Chakraborty 2018, npj Comput. Mater.](https://doi.org/10.1038/s41524-018-0117-4)。以上看的都是各篇 arXiv 版本里的图。能垒图的横轴没有逐篇核对，沿用原来的约定。
