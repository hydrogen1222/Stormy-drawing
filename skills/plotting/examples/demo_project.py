#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "numpy", "ase", "scipy", "pillow"]
# ///
"""Build a small project the way an agent does it and end with a composite figure.

    python demo_project.py <new or empty folder> [--submit]

Makes figures/ with six numbered figures and Fig1 (a to f) out of them. SYNTHETIC data and an
idealised structure: it shows the layout and tests init_figure.py, every plot.py and pubcompose.py
together; none of it is a result.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"

HEAD = '''"""{name}

说明: 示例，合成数据
来源: examples/demo_project.py 生成，不是计算结果
处理: 无
改动:
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_style"))
import pubstyle as ps  # noqa: E402
import pubplots as pl  # noqa: E402

MODES = ("normal", "soft")

'''
SAVE = "\n\nps.save_modes(draw, HERE.name, HERE, MODES)\n"

PLOTS = {
    "NiO_DOS": '''dos = pl.read_cp2k_pdos(HERE / "data", formula_units=2)


def draw():
    fig, ax = ps.new_figure()
    ps.plot_dos(ax, dos, ps.ColorRegistry())
    ps.place_legend(ax)
    return fig''',
    "LPSC_MSD": '''table = np.loadtxt(HERE / "data" / "msd.dat")
lag, temps = table[:, 0], (1000, 800, 600)


def draw():
    fig, ax = ps.new_figure()
    curves = {f"{T} K": table[:, i] for i, T in enumerate(temps, 1)}
    pl.msd(ax, lag, curves, dict(zip(curves, reversed(ps.ordered_colors(3)))), fit=(50, 400))
    ps.place_legend(ax)
    return fig''',
    "LPSC_Arrhenius": '''T, D, err = np.loadtxt(HERE / "data" / "diffusivity.dat").T


def draw():
    fig, ax = ps.new_figure(top_axis=True)
    ea, e, _ = pl.arrhenius(ax, T, D, err=err, extrapolate=300)
    ps.place_text(ax, rf"$E_{{\\rm a}}$ = {ea:.2f} ± {e:.2f} eV", x_range=(1.0, 2.6), y_range=(3e-9, 1e-7))
    return fig''',
    "LPSC_parity": '''ref, pred = np.loadtxt(HERE / "data" / "forces.dat").T


def draw():
    fig, ax = ps.new_figure("square", colorbar=True)
    pl.parity(fig, ax, ref, pred)
    return fig''',
}


def run(*args) -> str:
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode:
        sys.exit(f"{' '.join(map(str, args))}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def main(root: Path, extra) -> str:
    spec = importlib.util.spec_from_file_location("demo_new_types", HERE / "demo_new_types.py")
    demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(demo)
    root.mkdir(parents=True, exist_ok=True)
    src = root / "figures" / "_src"
    log, folders = "", {}

    def new(name, *kind):
        run(SCRIPTS / "init_figure.py", root, name, *kind)
        folders[name] = next(d for d in src.iterdir() if d.name.endswith(name))
        return folders[name]

    def fill(folder, **changes):
        plot = folder / "plot.py"
        text = plot.read_text(encoding="utf-8")
        for a in ("__WHAT_IT_SHOWS__", "__WHERE_THE_STRUCTURE_CAME_FROM__", "__WHICH_RESULT_OR_PAPER_SUPPORTS_IT__",
                  "__WHERE_THE_PICTURES_CAME_FROM__"):
            text = text.replace(a, "示例")
        for key, value in changes.items():
            lines = text.split("\n")
            i = next(i for i, l in enumerate(lines) if l.startswith(f"{key} = "))
            j = i
            while lines[i].rstrip().endswith(("{", "[", ",")) and not lines[j].rstrip().endswith(("}", "]")):
                j += 1                                  # a setting written over several lines
            lines[i:j + 1] = [f"{key} = {value}"]
            text = "\n".join(lines)
        plot.write_text(text, encoding="utf-8")

    f = new("LPSC_structure", "--structure")
    from ase.io import write
    from ase.spacegroup import crystal
    write(f / "data" / "structure.cif", crystal(
        ["P", "S", "S", "Cl", "Li"], spacegroup=216, cellpar=[9.86] * 3 + [90] * 3,
        basis=[(0, 0, .5), (.1195, -.1195, .6195), (.25, .25, .25), (0, 0, 0), (.25, .25, 0)]))
    fill(f, POLYHEDRA='{("P", "S"): 2.4}', BONDS="{}")
    fill(new("NCM_interface", "--scene"))

    rng = np.random.default_rng(1)
    for name, body in PLOTS.items():
        f = new(name)
        (f / "plot.py").write_text(HEAD.format(name=f.name) + body + SAVE, encoding="utf-8")
    demo.write_cp2k_pdos(folders["NiO_DOS"] / "data")
    lag = np.geomspace(0.05, 1000, 200)
    D = lambda T: 0.05 * np.exp(-0.25 / 8.617e-5 * (1 / T - 1 / 1000))  # noqa: E731
    np.savetxt(folders["LPSC_MSD"] / "data" / "msd.dat",
               np.column_stack([lag, *(6 * D(T) * lag + 1.1 * (1 - np.exp(-lag / 0.3)) for T in (1000, 800, 600))]))
    T = np.array([600, 700, 800, 900, 1000.])
    d = D(T) * 1e-4 * np.exp(rng.normal(0, 0.06, 5))
    np.savetxt(folders["LPSC_Arrhenius"] / "data" / "diffusivity.dat", np.column_stack([T, d, 0.12 * d]))
    ref = rng.normal(0, 0.9, 6000)
    np.savetxt(folders["LPSC_parity"] / "data" / "forces.dat",
               np.column_stack([ref, ref + rng.normal(0, 0.05 + 0.03 * np.abs(ref))]))
    for f in folders.values():
        log += run(f / "plot.py", *extra)

    fig1 = new("Fig1", "--compose")
    fill(fig1, PANELS='{"a": "LPSC_structure", "b": "NCM_interface", "c": "NiO_DOS",\n'
                      '          "d": "LPSC_parity", "e": "LPSC_MSD", "f": "LPSC_Arrhenius"}',
         LAYOUT='["aaabbbb", "aaabbbb"]', ROWS="None")
    text = (fig1 / "plot.py").read_text(encoding="utf-8")
    text = text.replace('LAYOUT = ["aaabbbb", "aaabbbb"]', 'LAYOUT = ["aaaaaabbbbbb",\n          "ccccccdddddd",\n          "eeeeeeffffff"]')
    text = text.replace("ROWS = None", "ROWS = [6.2, 5.6, 5.8]")
    (fig1 / "plot.py").write_text(text, encoding="utf-8")
    log += run(fig1 / "plot.py", *extra)
    return log


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print(main(Path(sys.argv[1]).resolve(), sys.argv[2:]))
