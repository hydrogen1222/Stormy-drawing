"""More figure types for the `plotting` skill, on top of pubstyle:

    import pubplots as pl

  read_cp2k_pdos      CP2K .pdos files (all kinds, both spins, k-points) -> ps.plot_dos
  read_multiwfn_dos   Multiwfn DOS_curve.txt (TDOS, PDOS fragments, OPDOS) -> ps.plot_dos
  plot_opdos          bonding / antibonding curve of an OPDOS
  msd                 mean-squared displacement against LAG time, slope-1 guide, fit window, D
  arrhenius           D or conductivity on a log axis against 1000/T, temperature on top, Ea
  parity              predicted against reference (MLIP energies, forces) with MAE and RMSE
  read_parity         the numbers for it from one or two extxyz files
  convergence         |change| against cutoff or k-points, tolerance band, first converged value
  voltage_profile     average voltages between the stable compositions; plot_voltage draws the steps
  fit_eos, plot_eos   third-order Birch-Murnaghan fit and curves
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import matplotlib as mpl
from matplotlib.colors import LogNorm

import pubstyle as ps

HARTREE_EV = 27.211386245988
EV_PER_A3_GPA = 160.21766208


# ================================================================ CP2K .pdos

class _Pdos:
    """One .pdos file (last iteration in it): kind, spin (0 up or only, 1 down), efermi [eV];
    states: energy [eV], occ, weight {orbital: (n,)}; curve: energy [eV], weight in states/eV."""


_COLUMN_L = {"s": "s", "p": "p", "d": "d", "f": "f", "g": "g"}


def _read_pdos_file(path: Path) -> _Pdos | None:
    text = path.read_text(encoding="utf-8", errors="replace")
    starts = [m.start() for m in re.finditer(r"^# .*rojected DOS (?:for|in)", text, re.M)]
    if not starts:
        raise ValueError(f"{path.name}: not a CP2K .pdos file (no 'Projected DOS' header)")
    block = text[starts[-1]:].splitlines()            # APPEND: the last iteration counts
    head = [l for l in block if l.startswith("#")]
    title = re.search(r"rojected DOS for atomic kind (\S+)", head[0])
    if not title:
        return None                                   # list / real-space LDOS: part of the same atoms again
    out = _Pdos()
    out.path, out.kind = path, title.group(1)
    out.spin = 1 if re.search(r"BETA", path.name) else 0
    out.polarised = bool(re.search(r"ALPHA|BETA", path.name))
    joined = " ".join(head)
    ef = re.search(r"E\(Fermi\)\s*=\s*(-?[\d.]+)\s*a\.u\.", joined)
    out.efermi = float(ef.group(1)) * HARTREE_EV if ef else None
    data = np.array([[float(x) for x in l.split()] for l in block if l.strip() and not l.startswith("#")])
    names = head[-1].lstrip("#").split()
    out.curve = names[0].startswith("Energy")
    if out.curve:                                     # broadened by CP2K: Energy, total, s, p, d ...
        ev = "[eV]" in names[0]
        unit = 1.0 if ev else HARTREE_EV
        zero = re.search(r"Energy zero:\s*(\w+)", joined)
        ho = re.search(r"E\(HOCO\)\s*=\s*(-?[\d.]+)\s*a\.u\.", joined)
        shift = {"ABSOLUTE": 0.0, "FERMI": out.efermi,
                 "HOCO": float(ho.group(1)) * HARTREE_EV if ho else None}.get(zero.group(1) if zero else "")
        if shift is None:
            raise ValueError(f"{path.name}: cannot tell its energy zero ({zero.group(1) if zero else 'no line'})")
        out.hoco = float(ho.group(1)) * HARTREE_EV if ho else None
        out.energy = data[:, 0] * unit + shift
        out.occ = None
        cols, values = names[2:], data[:, 2:] / unit
    else:                                             # one line per orbital: MO, energy, occupation, ...
        cols = names[names.index("Occupation") + 1:]
        first = 3
        if cols and cols[0].lower() == "total":       # CP2K 2026.2 and newer
            cols, first = cols[1:], 4
        out.energy, out.occ = data[:, 1] * HARTREE_EV, data[:, 2]
        out.hoco = None
        values = data[:, first:]
    if values.shape[1] != len(cols):
        raise ValueError(f"{path.name}: {values.shape[1]} data columns but {len(cols)} orbital names {cols}")
    out.weight = {}
    for c, v in zip(cols, values.T):
        l = _COLUMN_L.get(c[0].lower())
        if l is None:
            raise ValueError(f"{path.name}: unknown orbital column {c!r}")
        out.weight[l] = out.weight.get(l, 0) + v
    return out


def _broaden(energy, weight, grid, fwhm):
    sigma = fwhm / 2.354820045
    out = np.zeros_like(grid)
    for e, w in zip(energy, weight):
        if w > 1e-7:
            i, j = np.searchsorted(grid, (e - 6 * sigma, e + 6 * sigma))
            out[i:j] += w * np.exp(-0.5 * ((grid[i:j] - e) / sigma) ** 2)
    return out / (sigma * math.sqrt(2 * math.pi))


def kind_element(kind: str) -> str:
    """Element of a CP2K kind name: Ni1, Ni_up, NI -> Ni; S_interface -> S."""
    from_table = re.match(r"([A-Za-z]{1,2})", kind)
    s = from_table.group(1) if from_table else kind
    two, one = s[:1].upper() + s[1:].lower(), s[:1].upper()
    if len(s) == 2 and two in _ELEMENTS and (s[1].islower() or kind == s):
        return two
    return one if one in _ELEMENTS else kind


_ELEMENTS = set("""H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se
Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu
Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi""".split())


def read_cp2k_pdos(folder=".", formula_units: float | str | None = None, fwhm: float = 0.2,
                   by: str = "element", zero="auto", pattern: str = "*.pdos") -> ps.Dos:
    """All .pdos files of one CP2K run (copied into `folder`) as one density of states.

    Reads the per-orbital files of every CP2K version (ALPHA/BETA = spin up/down) and the
    broadened *_curve files; k-point runs of CP2K 2026.2 only write the latter.
    formula_units  how many formula units the cell holds, or "cell" to leave the DOS undivided
                   (interface and surface models)
    fwhm           Gaussian broadening in eV for the per-orbital files. CP2K writes discrete
                   levels, so this is needed; write the value into the caption. *_curve files
                   keep the broadening CP2K gave them.
    by             "element" adds kinds of the same element (Ni1 + Ni2); "kind" keeps them
                   apart (antiferromagnets, interface atoms)
    zero           "auto": the highest occupied level, or the Fermi level when occupations are
                   fractional; "vbm", "fermi", or an absolute energy in eV
    The projections add up to exactly 1 per orbital, so the total is the true DOS."""
    if formula_units is None or (formula_units != "cell" and not float(formula_units) > 0):
        raise ValueError('formula_units is required: the number of formula units in the cell, or "cell"')
    if by not in ("element", "kind"):
        raise ValueError('by must be "element" or "kind"')
    folder = Path(folder)
    files = [f for f in (_read_pdos_file(p) for p in sorted(folder.glob(pattern))) if f is not None]
    skipped = len(list(folder.glob(pattern))) - len(files)
    if not files:
        raise FileNotFoundError(f"no {pattern} of an atomic kind in {folder}; copy the .pdos files of the run there")
    if any(not f.curve for f in files):               # both sorts present: broaden the levels ourselves
        files = [f for f in files if not f.curve]
    curve = files[0].curve
    seen = {}
    for f in files:
        key = (f.kind, f.spin)
        if key in seen:
            raise ValueError(f"{seen[key]} and {f.path.name} are the same kind and spin: keep the files of ONE "
                             "run (one iteration) in data/, or choose them with pattern=")
        seen[key] = f.path.name
    nspin = 2 if any(f.polarised for f in files) else 1
    kinds = list(dict.fromkeys(f.kind for f in files))
    if nspin == 2:
        alone = [k for k in kinds if ((k, 0) in seen) != ((k, 1) in seen)]
        if alone:
            raise ValueError(f"only one spin file for kind {', '.join(alone)}; copy both ALPHA and BETA")

    # ---- zero of energy
    per_spin = [next(f for f in files if f.spin == s) for s in range(nspin)]
    fermi = [f.efermi for f in per_spin]
    vbm = cbm = emax = None
    if curve:
        ho = [f.hoco for f in per_spin]
        vbm = max(ho) if all(h is not None and h > -1e6 for h in ho) else None
        metal = zero != "vbm" and (zero == "fermi" or "FERMI" in per_spin[0].path.read_text(errors="replace")[:600]
                                   .split("Energy zero:")[-1][:12])
    else:
        full = max(f.occ.max() for f in per_spin)
        full = 2.0 if nspin == 1 and full > 1.05 else 1.0
        part = [(f.occ > 0.02 * full) & (f.occ < 0.98 * full) for f in per_spin]
        occupied = [f.occ > 0.5 * full for f in per_spin]
        vbm = max(f.energy[o].max() for f, o in zip(per_spin, occupied) if o.any())
        empty = [f.energy[~o] for f, o in zip(per_spin, occupied) if (~o).any()]
        cbm = min(e.min() for e in empty) if empty else None
        emax = min(f.energy.max() for f in per_spin) if empty else vbm
        metal = any(p.any() for p in part) or (cbm is not None and cbm <= vbm)
        if zero == "vbm":
            metal = False
        elif zero == "fermi":
            metal = True
    if isinstance(zero, (int, float)):
        zero_ev = float(zero)
    elif zero not in ("auto", "vbm", "fermi"):
        raise ValueError('zero must be "auto", "vbm", "fermi" or an energy in eV')
    elif metal:
        if any(e is None for e in fermi) or max(fermi) - min(fermi) > 2e-3:
            raise ValueError(f"the two spin channels have different Fermi levels ({fermi} eV; fixed multiplicity?), "
                             "so there is no common zero; choose zero=\"vbm\" or give an energy")
        zero_ev = fermi[0]
    elif vbm is None:
        raise ValueError("the files do not say where the highest occupied level is; give zero= in eV")
    else:
        zero_ev = vbm

    # ---- curves
    if curve:
        lo = min(f.energy.min() for f in files)
        hi = max(f.energy.max() for f in files)
        step = min(np.diff(f.energy[:2])[0] for f in files)
        grid = np.arange(lo, hi + step, step)
    else:
        lo = min(f.energy.min() for f in files) - 3 * fwhm
        hi = max(f.energy.max() for f in files) + 3 * fwhm
        grid = np.arange(lo, hi, fwhm / 12)
    electrons = 2.0 if nspin == 1 else 1.0            # an orbital holds two electrons without spin
    per = electrons / (1.0 if formula_units == "cell" else float(formula_units))
    out = ps.Dos()
    out.elements, out.orbitals = {}, {}
    for f in files:
        name = f.kind if by == "kind" else kind_element(f.kind)
        for l, w in f.weight.items():
            y = np.interp(grid, f.energy, w, left=0, right=0) if curve else _broaden(f.energy, w, grid, fwhm)
            block = out.orbitals.setdefault(name, {}).setdefault(l, np.zeros((nspin, len(grid))))
            block[f.spin] += per * y
    out.elements = {k: sum(o.values()) for k, o in out.orbitals.items()}
    out.total = sum(out.elements.values())
    out.energy, out.zero_eV = grid - zero_ev, float(zero_ev)
    out.nspin, out.metal = nspin, bool(metal)
    out.formula_units = None if formula_units == "cell" else float(formula_units)
    out.vbm = None if metal else (vbm - zero_ev if vbm is not None else 0.0)
    out.cbm = None if metal or cbm is None else float(cbm - zero_ev)
    out.gap = None if metal or cbm is None else float(cbm - vbm)
    out.emax = None if emax is None else float(emax - zero_ev)
    out.source = f"{len(files)} CP2K .pdos files ({', '.join(kinds)})"
    out.note = (("- Broadening: the one CP2K applied (PDOS%CURVE)\n" if curve else
                 f"- Broadening: Gaussian, FWHM {fwhm:g} eV, applied when plotting (CP2K writes discrete levels)\n")
                + "- Projection onto atomic orbitals (Mulliken-type, S^1/2 C); the parts add up to the total\n"
                + (f"- {skipped} file(s) for atom lists or real-space regions were not used\n" if skipped else "")
                + ("" if curve or cbm is not None else
                   "- No empty orbitals in the files (ADDED_MOS / NLUMO), so no gap\n"))
    return out


# ================================================================ Multiwfn DOS_curve.txt

def read_multiwfn_dos(path, fragments, beta=None, unit: str = "eV", zero: float = 0.0,
                      zero_is: str = "vbm", formula_units: float | None = None) -> ps.Dos:
    """Multiwfn's DOS_curve.txt (main function 10, "Export curve data to plain text file").

    fragments  names of fragments 1, 2, ... in the order they were defined, e.g. ["Ni 3d", "S 3p"]
    beta       the file exported with spin set to Beta, when `path` holds Alpha
    unit       "eV" or "a.u.": what Multiwfn said for column 1. A curve per a.u. is converted.
    zero       energy of the highest occupied level (or Fermi level) in that unit; 0 when the
               levels were already shifted in Multiwfn
    zero_is    "vbm" or "fermi", for the axis title
    Columns as Multiwfn writes them: energy, TDOS, [OPDOS], PDOS of fragments 1-10.
    The OPDOS, when there is one, is in .opdos (see plot_opdos)."""
    if unit not in ("eV", "a.u."):
        raise ValueError('unit must be "eV" or "a.u."')
    if zero_is not in ("vbm", "fermi"):
        raise ValueError('zero_is must be "vbm" or "fermi"')
    k = 1.0 if unit == "eV" else HARTREE_EV
    tables = [np.loadtxt(p) for p in ([path] if beta is None else [path, beta])]
    if len(tables) == 2 and (tables[0].shape != tables[1].shape or not np.allclose(tables[0][:, 0], tables[1][:, 0])):
        raise ValueError("the alpha and beta files have different energy grids; export both with the same range")
    ncol = tables[0].shape[1]
    if ncol not in (2, 12, 13):
        raise ValueError(f"{path}: {ncol} columns; DOS_curve.txt has 2 (TDOS), 12 (+ PDOS) or 13 (+ OPDOS). "
                         "Is this DOS_line.txt or a COHP file?")
    first = 3 if ncol == 13 else 2
    if ncol == 2 and fragments:
        raise ValueError("this file holds only the total DOS: define fragments in Multiwfn before exporting")
    used = [i for i in range(first, ncol) if any(np.abs(t[:, i]).max() > 0 for t in tables)]
    if used and max(used) - first + 1 > len(fragments):
        raise ValueError(f"the file has curves for {max(used) - first + 1} fragments but only "
                         f"{len(fragments)} names were given")
    per = 1.0 / k / (formula_units or 1.0)
    pick = lambda i: np.array([t[:, i] for t in tables]) * per  # noqa: E731
    out = ps.Dos()
    out.energy = (tables[0][:, 0] - zero) * k
    out.total = pick(1)
    out.elements = {n: pick(first + i) for i, n in enumerate(fragments)}
    out.orbitals = {}
    out.opdos = pick(2) if ncol == 13 else None
    out.nspin, out.formula_units = len(tables), formula_units
    out.metal = zero_is == "fermi"
    out.vbm, out.cbm, out.gap = None if out.metal else 0.0, None, None
    out.zero_eV = zero * k
    out.emax = float(out.energy.max())
    out.source = "Multiwfn DOS_curve.txt" + (" (alpha and beta)" if beta else "")
    out.note = ("- Broadening and method (Mulliken, SCPA, Hirshfeld ...) as set in Multiwfn: write them here\n")
    return out


def plot_opdos(ax, dos: ps.Dos, xlim=None, label: str = "OPDOS"):
    """OPDOS (or COOP) between two fragments: bonding (positive) red, antibonding (negative)
    blue, zero line. Spins are added. Returns the x limits."""
    if dos.opdos is None:
        raise ValueError("this DOS has no OPDOS column: define fragments 1 and 2 in Multiwfn and export again")
    y, e = dos.opdos.sum(axis=0), dos.energy
    lo, hi = xlim or ps.dos_energy_range(dos)
    sel = (e >= lo) & (e <= hi)
    neg, pos = (ps.mpl.colors.to_hex(ps.DIVERGING(v)) for v in (0.0, 1.0))
    for sign, color, name in ((1, pos, "Bonding"), (-1, neg, "Antibonding")):
        part = np.where(sign * y > 0, y, 0.0)
        ax.fill_between(e[sel], part[sel], color=color, alpha=0.35, lw=0, zorder=1, label=name)
    ax.plot(e[sel], y[sel], color="0.15", zorder=2)
    ax.axhline(0, color="0.15", lw=ps.DATA_LW, zorder=1.5, gid="reference")
    ax.axvline(0, **ps.REFERENCE_LINE)
    ax.set_xlim(lo, hi)
    ax.xaxis.set_major_locator(mpl.ticker.MultipleLocator(ps._nice_step(hi - lo, 7)))
    up, down = max(y[sel].max(), 0.0), max(-y[sel].min(), 0.0)
    step = ps._nice_step((up + down or 1.0) * 1.2, 6)
    ax.set_ylim(-math.ceil(1.1 * down / step) * step, max(1, math.ceil(1.1 * up / step)) * step)
    ps._set_ticks(ax.yaxis, step)
    ax.set_xlabel(r"$E-E_{\rm F}$ (eV)" if dos.metal else r"$E-E_{\rm VBM}$ (eV)")
    ax.set_ylabel(f"{label} (1/eV)")
    return lo, hi


# ================================================================ diffusion: MSD and Arrhenius

def _decades(axis) -> None:
    """Log axis with 10^n at every decade, minor ticks at 2..9, no minor numbers."""
    axis.set_major_locator(mpl.ticker.LogLocator(10, numticks=12))
    axis.set_minor_locator(mpl.ticker.LogLocator(10, subs=np.arange(2, 10), numticks=99))
    axis.set_minor_formatter(mpl.ticker.NullFormatter())
    axis.set_major_formatter(mpl.ticker.FuncFormatter(
        lambda v, _p: rf"$\rm 10^{{{math.log10(v):.0f}}}$".replace("{-", r"{{-}") if v > 0 else ""))


def msd(ax, lag, curves: dict, colors: dict, fit: tuple | None = None, log: bool = True, ion: str = "Li",
        dim: int = 3) -> dict:
    """Mean-squared displacement (Å^2) against lag time (ps).

    The MSD is an average over all time origins, so x is the time BETWEEN two frames, the lag
    time tau, not the simulation time; the axis says so. (For a displacement from the first
    frame only, relabel the axis "Time (ps)" and do not fit it.)
    curves   {label: MSD array}, e.g. {"600 K": ..., "700 K": ...}; colors {label: colour}
    log      log-log axes with a dashed line of slope 1: diffusion is where a curve runs
             parallel to it. False: linear axes from 0.
    fit      (tau0, tau1) in ps: shaded, and D is fitted there. Stay well above the first
             rise and well below the longest lag, where few independent intervals are left.
    Returns {label: D in cm^2/s} (tracer diffusivity, slope / 2 dim), {} without fit."""
    lag = np.asarray(lag, float)
    out, top, low = {}, 0.0, np.inf
    use = lag > 0 if log else lag >= 0
    for name, y in curves.items():
        y = np.asarray(y, float)
        if y.shape != lag.shape:
            raise ValueError(f"msd: {name!r} has {len(y)} values for {len(lag)} lag times")
        ax.plot(lag[use], y[use], color=colors[name], label=name, zorder=2)
        top, low = max(top, y[use].max()), min(low, y[use & (y > 0)].min())
        if fit:
            sel = (lag >= fit[0]) & (lag <= fit[1])
            if sel.sum() < 3:
                raise ValueError(f"msd: fewer than three points in the fit window {fit} ps")
            out[name] = float(np.polyfit(lag[sel], y[sel], 1)[0] / (2 * dim) * 1e-4)     # Å^2/ps -> cm^2/s
    if fit:
        ax.axvspan(*fit, color="0.93", zorder=0, lw=0)
    if log:
        ax.set_xscale("log")
        ax.set_yscale("log")
        x0, x1 = lag[use].min(), lag[use].max()
        ax.set_xlim(x0, x1)
        ax.set_ylim(10.0 ** math.floor(math.log10(low)), 10.0 ** math.ceil(math.log10(top * 1.2)))
        for a in (ax.xaxis, ax.yaxis):
            _decades(a)
        b0, b1 = ax.get_ylim()                         # slope 1, one decade above the bottom right
        gx = np.array([x1 / 30, x1 * 0.8])
        k = b0 * (b1 / b0) ** 0.12 / gx[0]
        ax.plot(gx, k * gx, **{**ps.REFERENCE_LINE, "gid": None})
        ps.label_point(ax, gx[0] * 3, k * gx[0] * 3, "slope\u00a01")
    else:
        ax.set_xlim(0, lag.max())
        ax.xaxis.set_major_locator(mpl.ticker.MultipleLocator(ps._nice_step(lag.max(), 6)))
        ps.nice_limits(ax, top)
    ax.set_xlabel(r"Lag time $\tau$ (ps)")
    ax.set_ylabel(rf"{ion} MSD (${{\rm \AA}}^{{\rm 2}}$)")
    return out


KB_EV = 8.617333262e-5


def arrhenius(ax, T, value, quantity: str = "D", err=None, color=None, label: str | None = None,
              marker: str = "o", extrapolate: float | None = None, top_ticks=None):
    """Arrhenius plot: the quantity itself on a log axis against 1000/T, temperature on top.
    Build the figure with ps.new_figure(top_axis=True); call again on the same ax for a second
    material.

    quantity   "D" (cm^2/s, fitted as ln D) or "sigma" (S/cm, fitted as ln(sigma T), the form
               that gives the same Ea as D through Nernst-Einstein)
    err        standard deviation of each value (drawn, and used as weights)
    extrapolate  temperature in K to which the fit is continued: filled diamond, an estimate,
               not a simulation result; say so in the caption
    Returns (Ea, standard error or None, extrapolated value or None), eV."""
    if quantity not in ("D", "sigma"):
        raise ValueError('quantity must be "D" or "sigma"')
    T, y = np.asarray(T, float), np.asarray(value, float)
    if len(T) < 2 or (y <= 0).any():
        raise ValueError("arrhenius: at least two temperatures with positive values are needed")
    x = 1000 / T
    ln = np.log(y * T) if quantity == "sigma" else np.log(y)
    w = None if err is None else y / np.asarray(err, float)
    if len(T) > 3:
        (k, b), cov = np.polyfit(x, ln, 1, w=w, cov=True)
        ea_err = float(math.sqrt(cov[0, 0]) * KB_EV * 1000)
    else:
        (k, b), ea_err = np.polyfit(x, ln, 1, w=w), None
    fitted = lambda X: np.exp(k * X + b) / (1000 / X if quantity == "sigma" else 1.0)  # noqa: E731
    color = color or ps.tone(ps.CATEGORICAL[0])
    ends = [x.min(), max(x.max(), 1000 / extrapolate if extrapolate else 0)]
    pad = 0.05 * (ends[1] - ends[0])
    X = np.linspace(ends[0] - pad, ends[1] + pad, 100)
    ax.plot(X, fitted(X), color=color, ls="--", zorder=1.8)
    if err is not None:
        ax.errorbar(x, y, yerr=err, fmt="none", ecolor=color, elinewidth=ps.DATA_LW, capsize=2,
                    capthick=ps.DATA_LW, zorder=1.9)
    ax.plot(x, y, marker, color=color, mfc="white", label=label, zorder=3)
    est = None
    if extrapolate:
        est = float(fitted(1000 / extrapolate))
        ax.plot([1000 / extrapolate], [est], "D", color=color, ms=4, zorder=3)
    old = getattr(ax, "_arrhenius", None)
    lo, hi = min(y.min(), est or np.inf, fitted(X).min()), max(y.max(), fitted(X).max())
    xlo, xhi = X[0], X[-1]
    if old:
        lo, hi, xlo, xhi = min(lo, old[0]), max(hi, old[1]), min(xlo, old[2]), max(xhi, old[3])
    ax._arrhenius = (lo, hi, xlo, xhi)
    ax.set_yscale("log")
    ax.set_ylim(10.0 ** math.floor(math.log10(lo)), 10.0 ** math.ceil(math.log10(hi)))
    _decades(ax.yaxis)
    ax.set_xlim(xlo, xhi)
    ps._set_ticks(ax.xaxis, ps._nice_step(xhi - xlo, 6))
    ax.set_xlabel(r"1000/$T$ (K$^{\rm {-}1}$)")
    ax.set_ylabel(r"$D$ (cm$^{\rm 2}$ s$^{\rm {-}1}$)" if quantity == "D" else r"$\sigma$ (S cm$^{\rm {-}1}$)")
    if not old:
        inv = lambda v: 1000 / np.maximum(v, 1e-6)  # noqa: E731
        ax._arrhenius_top = ax.secondary_xaxis("top", functions=(inv, inv))
        ax._arrhenius_top.minorticks_off()
        ax._arrhenius_top.set_xlabel(r"$T$ (K)")
    choices = top_ticks or [2000, 1500, 1200, 1000, 800, 700, 600, 500, 400, 350, 300, 250, 200]
    keep, last = [], -np.inf
    for t in choices:
        if xlo <= 1000 / t <= xhi and (top_ticks or 1000 / t - last > 0.13 * (xhi - xlo)):
            keep.append(t)
            last = 1000 / t
    ax._arrhenius_top.set_xticks(keep, [f"{t:g}" for t in keep])
    return float(-k * KB_EV * 1000), ea_err, est


# ================================================================ parity (MLIP against DFT)

def _property(atoms, key: str):
    for store in (atoms.info, atoms.arrays):
        if key in store:
            return np.asarray(store[key], float)
    res = getattr(atoms.calc, "results", {}) if atoms.calc else {}
    if key in res:
        return np.asarray(res[key], float)
    raise KeyError(f"no {key!r} in this frame; it has "
                   + ", ".join(sorted([*atoms.info, *(k for k in atoms.arrays if k not in ("numbers", "positions")),
                                       *res])))


def read_parity(ref_file, pred_file=None, quantity: str = "forces", ref_key: str | None = None,
                pred_key: str | None = None):
    """(reference, predicted, species) from extxyz files (needs ase).

    One file that holds both: give ref_key and pred_key (e.g. "forces", "mlip_forces").
    Two files with the same frames in the same order: the keys may be left out.
    quantity "forces": every component, eV/Å; species = element of each component.
    quantity "energy": eV/atom relative to the composition average: one energy per element is
    fitted to the REFERENCE energies and subtracted from both, so errors are unchanged but
    the plot shows the scatter between configurations, not the chemical formula."""
    from ase.io import read
    if quantity not in ("forces", "energy"):
        raise ValueError('quantity must be "forces" or "energy"')
    if pred_file is None and (pred_key is None or pred_key == (ref_key or quantity)):
        raise ValueError("one file: give pred_key, the name of the predicted values, different from ref_key")
    A = read(str(ref_file), index=":")
    B = A if pred_file is None else read(str(pred_file), index=":")
    if len(A) != len(B):
        raise ValueError(f"{len(A)} reference frames but {len(B)} predicted frames")
    rk, pk = ref_key or quantity, pred_key or quantity
    ref, pred, spec, counts = [], [], [], []
    for i, (a, b) in enumerate(zip(A, B)):
        if a.get_chemical_symbols() != b.get_chemical_symbols():
            raise ValueError(f"frame {i}: the two files hold different atoms or a different order")
        r, p = _property(a, rk), _property(b, pk)
        if quantity == "forces":
            ref.append(r.ravel())
            pred.append(p.ravel())
            spec += [s for s in a.get_chemical_symbols() for _ in range(3)]
        else:
            ref.append([float(r)])
            pred.append([float(p)])
            counts.append(a.get_chemical_symbols())
    ref, pred = np.concatenate(ref), np.concatenate(pred)
    if quantity == "energy":
        elems = sorted({e for c in counts for e in c})
        N = np.array([[c.count(e) for e in elems] for c in counts], float)
        mu = np.linalg.lstsq(N, ref, rcond=None)[0]
        ref, pred = ((v - N @ mu) / N.sum(axis=1) for v in (ref, pred))
        spec = None
    return ref, pred, None if spec is None else np.array(spec)


def errors(ref, pred) -> tuple[float, float]:
    """(MAE, RMSE) in the unit of the data."""
    d = np.asarray(pred, float) - np.asarray(ref, float)
    return float(np.abs(d).mean()), float(np.sqrt((d ** 2).mean()))


def parity(fig, ax, ref, pred, quantity: str = "Force", unit: str = "eV/Å", species=None, reg=None,
           reference: str = "DFT", model: str = "MLIP", error_unit: str | None = None, limits=None,
           min_step: float | None = None):
    """Predicted against reference on a square frame with the line y = x and MAE / RMSE.

    Without `species` the points are coloured by how many of them share their spot (log
    scale; needs ps.new_figure("square", colorbar=True)). With species (element of each
    point) and reg, one colour per element and the errors of each element in the return
    value; build the figure with ps.new_figure("square").
    Errors are written in meV when the unit starts with eV. Both axes always have the same
    range: a narrower one would hide outliers, so limits=(lo, hi) must contain every point.
    Returns {"all": (mae, rmse), "Li": ...} in the unit of the data."""
    ref, pred = np.asarray(ref, float).ravel(), np.asarray(pred, float).ravel()
    if ref.shape != pred.shape or len(ref) < 2:
        raise ValueError(f"parity: {len(ref)} reference and {len(pred)} predicted values")
    ok = np.isfinite(ref) & np.isfinite(pred)
    if not ok.all():
        raise ValueError(f"parity: {np.sum(~ok)} values are NaN or infinite; find out why before plotting")
    lo, hi = min(ref.min(), pred.min()), max(ref.max(), pred.max())
    if limits:
        if limits[0] > lo or limits[1] < hi:
            raise ValueError(f"limits {limits} would hide points (data run from {lo:.3g} to {hi:.3g})")
        lo, hi = limits
    else:
        pad = 0.02 * (hi - lo)
        step = max(ps._nice_step(hi - lo + 2 * pad, 6), min_step or 0)
        lo, hi = math.floor((lo - pad) / step) * step, math.ceil((hi + pad) / step) * step
    step = max(ps._nice_step(hi - lo, 7), min_step or 0)
    dense = len(ref) > 1500
    size = 1.5 if dense else 7.0
    if species is None:
        nb = 120
        idx = [np.clip(((v - lo) / (hi - lo) * nb).astype(int), 0, nb - 1) for v in (ref, pred)]
        H = np.zeros((nb, nb), int)
        np.add.at(H, (idx[0], idx[1]), 1)
        n = H[idx[0], idx[1]]
        order = np.argsort(n, kind="stable")          # crowded spots on top
        cmap = ps.LinearSegmentedColormap.from_list("count", ps.RAMPS["cool"][0:])
        sc = ax.scatter(ref[order], pred[order], c=n[order], s=size, lw=0, cmap=cmap,
                        norm=LogNorm(1, max(2, n.max())), rasterized=dense, zorder=2)
        cb = ps.add_colorbar(fig, ax, sc, "Points per bin")
        cb.ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _p: f"{v:g}"))
    else:
        species = np.asarray(species)
        if reg is None or species.shape != ref.shape:
            raise ValueError("parity: species needs one element per point, and reg=ps.ColorRegistry()")
        names = [str(s) for s in dict.fromkeys(species)]
        rng = np.random.default_rng(0)                # random drawing order: no element hides another
        order = rng.permutation(len(ref))
        colors = {s: reg.color(s) for s in names}
        ax.scatter(ref[order], pred[order], c=[colors[s] for s in species[order]], s=size, lw=0,
                   rasterized=dense, zorder=2)
        for s in names:
            ax.plot([], [], "o", color=colors[s], ms=3.5, mew=0, label=s)
    ax.plot([lo, hi], [lo, hi], **{**ps.REFERENCE_LINE, "zorder": 3})
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    for axis in (ax.xaxis, ax.yaxis):
        ps._set_ticks(axis, step)
    ax.set_xlabel(f"{reference} {quantity[:1].lower() + quantity[1:]} ({unit})")
    ax.set_ylabel(f"{model} {quantity[:1].lower() + quantity[1:]} ({unit})")
    out = {"all": errors(ref, pred)}
    if species is not None:
        out.update({s: errors(ref[species == s], pred[species == s]) for s in names})
    k, u = (1000.0, "m" + unit) if error_unit is None and unit.startswith("eV") else (1.0, error_unit or unit)
    fmt = lambda v: f"{v * k:.0f}" if v * k >= 99.5 else f"{v * k:.1f}" if v * k >= 9.95 else f"{v * k:.2f}"  # noqa: E731
    mae, rmse = out["all"]
    ax.text(0.04, 0.96, f"MAE {fmt(mae)} {u}\nRMSE {fmt(rmse)} {u}", transform=ax.transAxes, ha="left",
            va="top", fontsize=ps.ANNOT_PT, linespacing=1.3)
    return out


# ================================================================ convergence tests

def convergence(ax, x, change, tolerance: float, xlabel: str, ylabel: str, color=None,
                label: str | None = None, floor: float | None = None):
    """|change| of a quantity (against the finest setting, or the one before) on a log axis.

    The band below `tolerance` is shaded. The converged setting is the first one from which
    ALL finer settings stay inside the tolerance (a single lucky point does not count); it is
    drawn as a filled marker. The reference point itself (change = 0) is left out.
    Call it again on the same ax for a second curve with the same unit and tolerance.
    Returns the converged x, or None."""
    x, y = np.asarray(x, float), np.abs(np.asarray(change, float))
    order = np.argsort(x)
    x, y = x[order], y[order]
    if len(x) != len(y) or len(x) < 3:
        raise ValueError("convergence: at least three settings are needed")
    keep = y > 0
    if floor:
        keep, y = np.ones_like(keep), np.maximum(y, floor)
    inside = y <= tolerance
    first = next((i for i in range(len(x)) if inside[i:].all() and keep[i]), None)
    color = color or ps.tone(ps.CATEGORICAL[0])
    ax.plot(x[keep], y[keep], "-o", color=color, mfc="white", label=label, zorder=2)
    if first is not None:
        ax.plot([x[first]], [y[first]], "o", color=color, zorder=3)
    lows = [y[keep].min(), tolerance]
    highs = [y[keep].max(), tolerance]
    if getattr(ax, "_convergence", None):
        lows.append(ax._convergence[0])
        highs.append(ax._convergence[1])
        ax._convergence_band.remove()
    ax._convergence = (min(lows), max(highs))
    a, b = math.floor(math.log10(ax._convergence[0] * 0.8)), math.ceil(math.log10(ax._convergence[1] * 1.3))
    ax.set_yscale("log")
    ax.set_ylim(10.0 ** a, 10.0 ** b)
    ax._convergence_band = ax.axhspan(10.0 ** a, tolerance, color="0.93", lw=0, zorder=0)
    _decades(ax.yaxis)
    ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _p: f"{v:g}"))
    shown = x[keep]
    span = np.ptp(shown)
    ax.set_xlim(shown.min() - 0.05 * span, shown.max() + 0.05 * span)
    ps._set_ticks(ax.xaxis, ps._nice_step(span, 6))
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    return None if first is None else float(x[first])


# ================================================================ voltage of an intercalation cathode

def voltage_profile(x, energy, mu_li: float):
    """Average voltages against Li/Li+ at 0 K from total energies.

    x        Li content per formula unit of each structure; energy: eV per formula unit
    mu_li    energy of one Li atom in Li metal, eV, same method
    Only the compositions on the lower convex hull take part (the others decompose into
    their neighbours); several structures at one x: the lowest counts.
    Returns (segments, unstable): segments = [(x_low, x_high, voltage), ...] from low to
    high x, unstable = {x: eV per f.u. above the hull}."""
    best = {}
    for xi, e in zip(np.round(np.asarray(x, float), 6), np.asarray(energy, float)):
        best[xi] = min(e, best.get(xi, np.inf))
    pts = sorted(best.items())
    if len(pts) < 2:
        raise ValueError("voltage_profile: at least two different Li contents are needed")
    hull = []
    for p in pts:
        while len(hull) >= 2 and ((hull[-1][0] - hull[-2][0]) * (p[1] - hull[-2][1])
                                  - (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0])) <= 0:
            hull.pop()
        hull.append(p)
    hx, he = np.array(hull).T
    unstable = {xi: float(e - np.interp(xi, hx, he)) for xi, e in pts if xi not in set(hx)}
    segs = [(float(a), float(b), float(-(eb - ea) / (b - a) + mu_li))
            for a, b, ea, eb in zip(hx, hx[1:], he, he[1:])]
    return segs, unstable


def plot_voltage(ax, segments, color=None, label: str | None = None, xlabel: str = r"$x$ in Li$_x$MO$_{\rm 2}$",
                 values: bool = False, experiment=None, headroom: float = 0.10):
    """Voltage steps over Li content. values=True writes each voltage on its step (one
    material). experiment = (x, V) arrays: a measured curve, dashed grey.
    Call it again on the same ax for a second material."""
    color = color or ps.tone(ps.CATEGORICAL[0])
    xs = np.array([v for a, b, _ in segments for v in (a, b)])
    vs = np.array([v for _, _, v in segments for _ in (0, 1)])
    ax.plot(xs, vs, color=color, label=label, zorder=2)
    if experiment is not None:
        ax.plot(*experiment, color="0.45", ls="--", label="Experiment", zorder=1.8)
        vs = np.concatenate([vs, np.asarray(experiment[1], float)])
    old = getattr(ax, "_voltage", None)
    lo, hi = min(vs.min(), old[0] if old else np.inf), max(vs.max(), old[1] if old else -np.inf)
    ax._voltage = (lo, hi)
    ps.nice_limits(ax, hi, data_min=lo, start_at_zero=False, headroom=max(headroom, 0.15 if values else 0))
    ax.set_xlim(0, max(1.0, xs.max()))
    ps._set_ticks(ax.xaxis, 0.2)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(r"Voltage (V vs Li/Li$^{\rm +}$)")
    if values:
        for a, b, v in segments:
            ax.annotate(f"{v:.2f}", xy=((a + b) / 2, v), xytext=(0, 2.5), textcoords="offset points",
                        ha="center", va="bottom", fontsize=ps.ANNOT_PT)


# ================================================================ equation of state

def fit_eos(volume, energy) -> dict:
    """Third-order Birch-Murnaghan fit: {"V0", "E0", "B0" (GPa), "B1", "rms", "E": function}.
    volume in Å^3, energy in eV (both per cell or both per atom). E is a cubic polynomial in
    V^(-2/3), so the fit is linear and needs no starting guess."""
    V, E = np.asarray(volume, float), np.asarray(energy, float)
    if len(V) < 5:
        raise ValueError("fit_eos: at least five volumes are needed")
    c = np.polyfit(V ** (-2 / 3), E, 3)
    p, d1 = np.poly1d(c), np.poly1d(np.polyder(c))
    d2, d3 = np.poly1d(np.polyder(c, 2)), np.poly1d(np.polyder(c, 3))
    roots = [r.real for r in d1.roots if abs(r.imag) < 1e-9 and r.real > 0 and d2(r.real) > 0]
    if len(roots) != 1 or not V.min() <= roots[0] ** -1.5 <= V.max():
        raise ValueError("fit_eos: no energy minimum inside the volume range; add volumes on the other side")
    x = roots[0]
    v0 = x ** -1.5
    e2 = 4 / 9 * x ** 5 * d2(x)                                   # d2E/dV2 at V0
    e3 = -(20 / 9 * x ** 6.5 * d2(x) + 8 / 27 * x ** 7.5 * d3(x))  # d3E/dV3 at V0
    return {"V0": float(v0), "E0": float(p(x)), "B0": float(v0 * e2 * EV_PER_A3_GPA), "B1": float(-1 - v0 * e3 / e2),
            "rms": float(np.sqrt(np.mean((p(V ** (-2 / 3)) - E) ** 2))), "E": lambda v: p(np.asarray(v, float) ** (-2 / 3))}


def plot_eos(ax, data: dict, colors: dict, atoms: int = 1, per: str = "atom") -> dict:
    """E(V) of one or several methods, each relative to its own minimum, with the fitted curve.
    data = {"CP2K": (volumes, energies), ...} per cell; atoms = number of atoms (or formula
    units, then per="f.u.") in that cell. Returns {name: fit per atom}."""
    fits, vmin, vmax, emax = {}, np.inf, -np.inf, 0.0
    markers = ("o", "s", "^", "D", "v", "p")
    if len(data) > len(markers):
        raise ValueError("plot_eos: at most six curves in one figure")
    for (name, (V, E)), mk in zip(data.items(), markers):
        V, E = np.asarray(V, float) / atoms, np.asarray(E, float) / atoms
        f = fits[name] = fit_eos(V, E)
        v = np.linspace(V.min(), V.max(), 200)
        ax.plot(v, 1000 * (f["E"](v) - f["E0"]), color=colors[name], zorder=2)
        ax.plot(V, 1000 * (E - f["E0"]), mk, color=colors[name], mfc="white", zorder=3)
        ax.plot([], [], "-" + mk, color=colors[name], mfc="white", label=name)
        vmin, vmax, emax = min(vmin, V.min()), max(vmax, V.max()), max(emax, 1000 * (E - f["E0"]).max())
    ps.nice_limits(ax, emax, pad_low=0.25)
    ps.nice_limits(ax, vmax, data_min=vmin, axis="x", start_at_zero=False, headroom=0.04)
    ax.set_xlabel(rf"Volume (${{\rm \AA}}^{{\rm 3}}$/{per})")
    ax.set_ylabel(rf"$E-E_{{\rm 0}}$ (meV/{per})")
    return fits
