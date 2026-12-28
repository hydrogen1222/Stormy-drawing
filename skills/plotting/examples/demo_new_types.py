#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "numpy", "pillow", "fonttools"]
# ///
"""Draw the figure types of pubplots.py and the schematic of pubscene.py from SYNTHETIC data.

    python demo_new_types.py <output_dir>

Everything here is made up to show the style and to test the code; it must never be used as a
result. The .pdos and DOS_curve.txt files are written in the formats of CP2K 2026.2 and Multiwfn.
"""
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pubstyle as ps  # noqa: E402
import pubplots as pl  # noqa: E402
import pubscene as sc  # noqa: E402

root = Path(sys.argv[1] if len(sys.argv) > 1 else "demo_output")
KB = pl.KB_EV


def write_cp2k_pdos(folder: Path) -> None:
    """A made-up antiferromagnetic NiO-like cell: kinds Ni1 (up), Ni2 (down), O."""
    rng = np.random.default_rng(5)
    levels = np.sort(np.concatenate([rng.normal(-0.02, 0.05, 70), rng.normal(0.19, 0.03, 26)]))
    levels[:70] = np.minimum(levels[:70], 0.055)
    levels[70:] = np.maximum(levels[70:], 0.165)
    for spin, name in enumerate(("ALPHA", "BETA")):
        occupied = levels < 0.1
        mix = np.clip(np.where(occupied, 0.45 + 2.0 * (levels + 0.02), 0.2), 0.05, 0.9)
        own = np.where(occupied, 0.85 if spin == 0 else 0.15, 0.1 if spin == 0 else 0.9)
        parts = {"Ni1": (1 - mix) * own, "Ni2": (1 - mix) * (1 - own), "O": mix}
        for k, (kind, w) in enumerate(parts.items(), 1):
            share = {"s": 0.06, "p": 0.06, "d": 0.88} if kind != "O" else {"s": 0.07, "p": 0.91, "d": 0.02}
            with open(folder / f"NiO-{name}_k{k}-1.pdos", "w", encoding="utf-8") as f:
                f.write(f"# Projected DOS for atomic kind {kind} at iteration step i = 0\n"
                        "# E(Fermi) =     0.055000 a.u. =     1.496626 eV\n"
                        "# E(HOCO)  =     0.055000 a.u. =     1.496626 eV\n"
                        "#          MO Energy[a.u.]      Occupation             Total" + "".join(f"{c:>18s}" for c in "spd") + "\n")
                for i, (e, ww) in enumerate(zip(levels, w), 1):
                    f.write(f"{i:8d}  {e:16.6f}{float(e < 0.1):16.6f}  {ww:16.8f}"
                            + "".join(f"  {ww * share[c]:16.8f}" for c in "spd") + "\n")


def write_multiwfn(path: Path) -> None:
    e = np.linspace(-6, 4, 800)
    g = lambda c, w, a: a * np.exp(-((e - c) / w) ** 2)  # noqa: E731
    f1, f2 = g(-1.2, 0.7, 30) + g(1.4, 0.4, 14), g(-2.4, 0.8, 22) + g(1.3, 0.5, 9)
    op = g(-2.2, 0.8, 4) - g(-0.5, 0.4, 1.6) - g(1.35, 0.4, 3)
    table = np.zeros((len(e), 13))
    table[:, 0], table[:, 1], table[:, 2], table[:, 3], table[:, 4] = e, f1 + f2 + g(-4, 0.9, 12), op, f1, f2
    np.savetxt(path, table, fmt="%12.6f")


def figures(tmp: Path) -> dict:
    """{name: draw function}; the data are made once, outside draw()."""
    rng = np.random.default_rng(1)
    write_cp2k_pdos(tmp)
    write_multiwfn(tmp / "DOS_curve.txt")
    cp2k = pl.read_cp2k_pdos(tmp, formula_units=2)
    by_kind = pl.read_cp2k_pdos(tmp, formula_units=2, by="kind")
    mwfn = pl.read_multiwfn_dos(tmp / "DOS_curve.txt", ["S 3p", "S* 3p"])

    def dos_spin():
        fig, ax = ps.new_figure()
        ps.plot_dos(ax, cp2k, ps.ColorRegistry(tmp / "colors.json"))
        ps.place_legend(ax)
        return fig

    def dos_kinds():
        reg = ps.ColorRegistry(tmp / "colors.json")
        fig, ax = ps.new_figure()
        ps.plot_dos(ax, by_kind, reg, kind={"Ni1": ["d"], "Ni2": ["d"], "O": ["p"]}, total=False)
        ps.place_legend(ax)
        return fig

    def opdos():
        fig, ax = ps.new_figure()
        pl.plot_opdos(ax, mwfn, xlim=(-6, 4))
        ps.place_legend(ax)
        return fig

    lag = np.geomspace(0.05, 1000, 300)
    T = np.array([600, 700, 800, 900, 1000])
    D = 0.05 * np.exp(-0.25 / KB * (1 / T - 1 / 1000))              # Å^2/ps
    msd = {f"{t} K": 6 * d * lag + 1.1 * (1 - np.exp(-lag / 0.3)) for t, d in zip(T, D)}

    def msd_lag():
        fig, ax = ps.new_figure()
        colors = dict(zip(msd, ps.ordered_colors(len(msd))))
        pl.msd(ax, lag, dict(reversed(msd.items())), colors, fit=(50, 400))
        ps.place_legend(ax)
        return fig

    noise = rng.normal(0, 0.06, 5)

    def arrhenius():
        fig, ax = ps.new_figure(top_axis=True)
        y = D * 1e-4 * np.exp(noise)
        ea, err, _ = pl.arrhenius(ax, T, y, err=0.15 * y, label="MLMD", extrapolate=300)
        ps.place_text(ax, rf"$E_{{\rm a}}$ = {ea:.2f} ± {err:.2f} eV", x_range=(1.0, 2.4), y_range=(6e-9, 1e-6))
        ps.place_legend(ax)
        return fig

    el = rng.choice(["Li", "P", "S", "Cl"], 9000, p=[0.46, 0.08, 0.38, 0.08])
    f_ref = rng.normal(0, np.vectorize({"Li": 0.35, "P": 1.7, "S": 0.9, "Cl": 0.5}.get)(el))
    f_ml = f_ref + rng.normal(0, 0.05 + 0.03 * np.abs(f_ref))

    def parity_density():
        fig, ax = ps.new_figure("square", colorbar=True)
        pl.parity(fig, ax, f_ref, f_ml)
        return fig

    def parity_elements():
        fig, ax = ps.new_figure("square")
        pl.parity(fig, ax, f_ref, f_ml, species=el, reg=ps.ColorRegistry(tmp / "colors.json"))
        ps.place_legend(ax, locs=("lower right",))
        return fig

    cut = np.arange(300, 1300, 100)
    de = 90 * np.exp(-(cut - 300) / 95) * np.where(np.arange(10) % 3 == 1, 0.25, 1) + 0.02
    de[-1] = 0

    def convergence():
        fig, ax = ps.new_figure()
        pl.convergence(ax, cut, de, 1.0, "CUTOFF (Ry)", r"$|\Delta E|$ (meV/atom)")
        return fig

    x = np.array([0, 0.25, 1 / 3, 0.5, 2 / 3, 0.75, 1])
    mu = -1.90

    def energy(v1, v0, bow, extra):
        """E(x) whose average voltage falls from v1 (empty) to v0 (full), with ordering energies."""
        return -(v1 * x - (v1 - v0) * x ** 2 / 2) + mu * x - bow * x * (1 - x) + extra
    ex = np.array([0, 0, -0.03, -0.05, -0.02, 0.03, 0])
    ni, _ = pl.voltage_profile(x, energy(4.4, 3.4, 0.05, ex), mu)
    co, _ = pl.voltage_profile(x, energy(4.9, 3.8, 0.05, 0.7 * ex), mu)

    def voltage():
        reg = ps.ColorRegistry(tmp / "colors.json")
        fig, ax = ps.new_figure()
        for name, seg in ((r"Li$_x$CoO$_{\rm 2}$", co), (r"Li$_x$NiO$_{\rm 2}$", ni)):
            pl.plot_voltage(ax, seg, color=reg.color(name, "structure"), label=name)
        ps.place_legend(ax)
        return fig

    V = np.linspace(0.94, 1.06, 7)
    eos = {}
    for name, v0, b in (("CP2K", 47.2, 0.24), ("VASP", 47.0, 0.25), ("WIEN2k", 47.1, 0.246)):
        v = V * v0
        eta = (v0 / v) ** (2 / 3)
        eos[name] = (v, 9 * v0 * b / 16 * ((eta - 1) ** 3 * 4.2 + (eta - 1) ** 2 * (6 - 4 * eta)))

    def eos_curves():
        reg = ps.ColorRegistry(tmp / "colors.json")
        fig, ax = ps.new_figure()
        pl.plot_eos(ax, eos, {k: reg.color(k, "series") for k in eos}, atoms=3)
        ps.place_legend(ax, locs=("upper center", "upper right"))
        return fig

    def scene():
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

    def scene_zoom():
        s = sc.Scene(8.0, 5.0, "LPSC")
        for cx, cy, r, seed in ((1.0, 3.6, 0.95, 2), (2.5, 1.5, 1.05, 5), (0.5, 1.0, 0.7, 8)):
            s.particle(cx, cy, r, "NCM", grains=14, seed=seed)
        s.fiber([(1.9, 3.7), (2.8, 3.2), (3.4, 2.2), (4.2, 1.0)])
        disc = s.zoom((3.38, 2.0), 0.30, (6.0, 2.6), 1.75, "LPSC")
        disc_clip = sc.PathPatch(sc.MPath(disc.outline), transform=s.ax.transData)
        n = len(s.ax.patches), len(s.ax.images), len(s.ax.lines)
        wall = s.region(4.0, -3.0, 5.25, 8.2, "NCM")
        s.interphase(wall, 0.22, "CEI", span=(-84, 84))
        s.interphase(wall, 0.18, "SEI", span=(-84, 84), inner=0.22)
        for art in [*s.ax.patches[n[0]:], *s.ax.images[n[1]:], *s.ax.lines[n[2]:]]:
            art.set_clip_path(disc_clip)
        s.path([(7.2, 2.6), (6.3, 2.5), (4.9, 2.6)], "ion")
        s.path([(4.8, 1.9), (5.35, 1.9)], "electron", blocked=True)
        s.label(4.88, 3.45, "NCM")
        s.label(6.7, 1.6, "LPSC")
        return s.fig

    return {"spin_DOS_CP2K": dos_spin, "spin_DOS_by_kind": dos_kinds, "OPDOS_Multiwfn": opdos, "MSD_lag_time": msd_lag,
            "Arrhenius": arrhenius, "parity_density": parity_density, "parity_elements": parity_elements,
            "cutoff_convergence": convergence, "voltage_steps": voltage, "EOS": eos_curves, "scene_interface": scene,
            "scene_zoom": scene_zoom}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        for name, draw in figures(Path(t)).items():
            folder = root / f"{name}_synthetic"
            folder.mkdir(parents=True, exist_ok=True)
            ps.save_modes(draw, folder.name, folder, formats=ps.SUBMIT_FORMATS)
