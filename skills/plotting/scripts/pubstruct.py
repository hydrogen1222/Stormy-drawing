#!/usr/bin/env python3
"""Structure figures for the `plotting` skill: crystals and molecules as balls, bonds and
half-transparent coordination polyhedra, colours from the project's registry.

    import pubstruct as pst
    pst.save(HERE, "structure.cif", polyhedra={("P", "S"): 2.4}, view=(25, 15))

The built-in renderer `raycast` needs only numpy, ase and scipy: orthographic view, shaded balls,
cell frame, polyhedra completed across the cell faces. With packages=None (and no polyhedra)
the same structure is drawn with every drawing package that is installed, and ONE overview
puts the pictures side by side, so the user can pick the best-looking one.

Files, like every other figure: figures/<name>[_<mode>].png. In the comparison the overview is
that picture; the single ones are in _src/<name>/packages/<mode>_<package>.png, with
packages.txt saying which ran and why others were skipped.

Packages (tag = file suffix):
  raycast       own numpy ray-caster, orthographic; the only one with polyhedra   crystal, molecule
  ase           ase.io.write png (plain flat discs, the baseline)           crystal, molecule
  povray        ase + the POV-Ray program (ray-traced)                       crystal, molecule
  ovito         ovito Python module, Tachyon renderer (needs a Vulkan driver) crystal, molecule
  jmol          Jmol jar through java (set JMOL_JAR or put `jmol` on PATH)   crystal, molecule
  materia       Typst package @preview/materia (python package `typst`)     crystal, molecule
  rdkit         RDKit 2D skeletal formula (needs a SMILES or a mol file)     molecule
  typed-smiles  Typst package @preview/typed-smiles                          molecule
Tested here: raycast, ase, materia, rdkit, typed-smiles. povray, ovito and jmol could not be
run where this module was written (no program / no Vulkan driver); they are written from the
documentation and skip themselves when the program is missing. Fix them on first real use.
"""
from __future__ import annotations

import itertools
import math
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

STRUCT_VERSION = "1.0.0"   # 1.0.0: polyhedra, flat layout (save); 0.2.0: overview of all packages

ALL_PACKAGES = ("raycast", "ase", "povray", "ovito", "jmol", "materia", "rdkit", "typed-smiles")
WIDTH_CM = 8.0            # same width as the standard canvas of pubstyle
DPI = 600
BOND_FACTOR = 1.15        # automatic bonds: different elements closer than factor x (r_cov + r_cov)
DEFAULT_RADIUS_SCALE = 0.40   # displayed radius = scale x covalent radius, unless RADII says otherwise
BOUNDARY_TOL = 0.02       # fractional distance to a cell face that counts as "on the face"


class Skip(Exception):
    """A package that cannot run here; the message says why."""


@dataclass
class Row:
    tag: str
    status: str                   # OK, SKIPPED or FAILED
    note: str = ""
    files: list = field(default_factory=list)
    version: str = ""


# ------------------------------------------------------------------ structure input

@dataclass
class Scene:
    atoms: object                 # ase.Atoms, cell + positions in the camera-independent frame
    periodic: bool
    colors: dict                  # element -> "#RRGGBB"
    radii: dict                   # element -> displayed radius, Å
    bonds: list                   # (i, j) index pairs into atoms
    rules: list                   # [(el_a, el_b, cutoff)], for packages that bond by rule
    view: tuple                   # (azimuth, elevation) degrees
    smiles: str | None
    molfile: str | None
    px: int = round(WIDTH_CM / 2.54 * DPI)
    note: str = ""
    polyhedra: list = field(default_factory=list)   # [(centre element, (n, 3) corner positions)]
    cell_frame: bool = True


def _hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def view_basis(view):
    """Right, up and viewing direction (orthographic) for (azimuth, elevation) in degrees.
    Azimuth 0 looks along +y, positive azimuth turns the camera toward +x; elevation lifts
    the camera above the xy plane."""
    az, el = (math.radians(a) for a in view)
    cam = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    d = -cam
    right = _unit(np.cross(d, [0, 0, 1]))
    up = np.cross(right, d)
    return right, up, d


def read_structure(path: str | Path | None, smiles: str | None = None, molfile: str | None = None):
    """ase.Atoms from a structure file (CIF, POSCAR/CONTCAR, xyz, ...), or from a SMILES /
    mol file through RDKit (one 3D conformer, random but fixed seed). Returns (atoms, note)."""
    if path:
        from ase.io import read
        atoms = read(str(path))
        return atoms, ""
    from rdkit import Chem
    from rdkit.Chem import AllChem
    mol = Chem.MolFromMolFile(str(molfile), removeHs=False) if molfile else Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("RDKit could not read the SMILES / mol file")
    mol = Chem.AddHs(mol)
    if AllChem.EmbedMolecule(mol, randomSeed=7) != 0:
        raise ValueError("RDKit could not make a 3D conformer for this molecule")
    from ase import Atoms
    conf = mol.GetConformer()
    atoms = Atoms([a.GetSymbol() for a in mol.GetAtoms()],
                  positions=[list(conf.GetAtomPosition(i)) for i in range(mol.GetNumAtoms())])
    return atoms, "3D coordinates are an arbitrary RDKit conformer, not a computed structure"


def expand_boundary(atoms, tol: float = BOUNDARY_TOL):
    """Add the periodic images of atoms lying on a cell face, as VESTA does, so a corner atom
    appears at all eight corners. Atoms elsewhere are untouched."""
    from ase import Atoms
    frac = atoms.get_scaled_positions(wrap=True)
    sym = atoms.get_chemical_symbols()
    out_f, out_s = [], []
    for f, s in zip(frac, sym):
        axes = [[0.0, 1.0] if x < tol or x > 1 - tol else [x] for x in f]
        for combo in itertools.product(*axes):
            out_f.append(combo)
            out_s.append(s)
    return Atoms(out_s, scaled_positions=out_f, cell=atoms.cell, pbc=False)


def auto_bonds(atoms, rules, periodic: bool = False, factor: float = BOND_FACTOR):
    """Index pairs to draw as bonds. rules = {("Li", "S"): 2.6} gives the cutoff (Å) per
    element pair; rules=None bonds atoms closer than factor x (r_cov + r_cov). In a crystal
    only different elements are bonded automatically (so Li2S gets no Li-Li bonds); in a
    molecule every pair is (C-C needs it)."""
    from ase.data import atomic_numbers, covalent_radii
    pos, sym = atoms.get_positions(), atoms.get_chemical_symbols()
    cut = {}
    for (a, b), c in (rules or {}).items():
        cut[frozenset((a, b))] = c
    pairs = []
    for i, j in itertools.combinations(range(len(atoms)), 2):
        key = frozenset((sym[i], sym[j]))
        if rules is not None:
            c = cut.get(key)
        elif periodic and sym[i] == sym[j]:
            c = None
        else:
            c = factor * (covalent_radii[atomic_numbers[sym[i]]] + covalent_radii[atomic_numbers[sym[j]]])
        if c is not None and np.linalg.norm(pos[i] - pos[j]) < c:
            pairs.append((i, j))
    return pairs


def find_polyhedra(unit, shown, rules: dict):
    """Coordination polyhedra {(centre, ligand): cutoff in Å} of a structure.

    unit = the periodic ase.Atoms, shown = the atoms that are drawn (boundary images included).
    Corners are looked up in the periodic crystal, so a polyhedron at a cell face is complete;
    corner atoms that are not drawn yet are returned too. Returns (polyhedra, extra atoms as
    [(symbol, position)], {rule: sorted coordination numbers})."""
    from ase.neighborlist import primitive_neighbor_list
    cell = np.asarray(unit.cell)
    sym, pos = np.array(unit.get_chemical_symbols()), unit.get_positions()
    have = shown.get_positions()
    ssym, frac = shown.get_chemical_symbols(), None
    periodic = bool(unit.pbc.any())
    inv = np.linalg.inv(cell) if periodic else None
    polys, extra, numbers = [], [], {}
    for (centre, ligand), cutoff in rules.items():
        i, j, D = primitive_neighbor_list("ijD", unit.pbc, cell, pos, float(cutoff))
        ok = (sym[i] == centre) & (sym[j] == ligand)
        i, D = i[ok], D[ok]
        for a in np.where(sym == centre)[0]:
            vec = D[i == a]
            numbers.setdefault((centre, ligand), set()).add(len(vec))
            if len(vec) < 4:
                continue
            for k, p in enumerate(have):              # every drawn copy of this atom gets its polyhedron
                if ssym[k] != centre:
                    continue
                d = p - pos[a]
                if periodic:
                    f = d @ inv
                    if np.abs(f - np.round(f)).max() > 1e-3:
                        continue
                elif np.abs(d).max() > 1e-3:
                    continue
                corners = p + vec
                polys.append((centre, corners))
                for c in corners:
                    known = np.vstack([have] + [np.array([q for _, q in extra])] if extra else [have])
                    if np.linalg.norm(known - c, axis=1).min() > 0.05:
                        extra.append((ligand, c))
    return polys, extra, {r: sorted(n) for r, n in numbers.items()}


def default_radii(elements, scale=DEFAULT_RADIUS_SCALE, overrides=None):
    from ase.data import atomic_numbers, covalent_radii
    out = {e: scale * float(covalent_radii[atomic_numbers[e]]) for e in elements}
    out.update(overrides or {})
    return out


def elements_of(path: str | Path | None, smiles: str | None = None, molfile: str | None = None):
    atoms, _ = read_structure(path, smiles, molfile)
    return sorted(set(atoms.get_chemical_symbols()), key=lambda e: atoms.get_chemical_symbols().index(e))


def make_scene(path, colors, *, smiles=None, molfile=None, radii=None, bonds=None,
               supercell=(1, 1, 1), view=(25.0, 15.0), px=None, polyhedra=None, hide=(),
               cell_frame=True) -> Scene:
    atoms, note = read_structure(path, smiles, molfile)
    periodic = bool(atoms.pbc.any() and atoms.cell.volume > 1e-6)
    if not periodic:
        atoms.set_pbc(False)
    if periodic:
        if tuple(supercell) != (1, 1, 1):
            atoms = atoms.repeat(tuple(supercell))
        unit = atoms
        atoms = expand_boundary(atoms)
    else:
        unit = atoms
    polys = []
    if polyhedra:
        polys, extra, cn = find_polyhedra(unit, atoms, polyhedra)
        for sy, p in extra:
            atoms.append(sy)
            atoms.positions[-1] = p
        for (c, l), n in cn.items():
            note += f"{'; ' if note else ''}{c}-{l} coordination within {polyhedra[(c, l)]:g} Å: {', '.join(map(str, n))}"
        if not polys:
            raise ValueError(f"no atom has 4 or more neighbours within the polyhedra cutoffs {polyhedra} ({note})")
    if hide:
        del atoms[[k for k, e in enumerate(atoms.get_chemical_symbols()) if e in hide]]
    elems = sorted(set(atoms.get_chemical_symbols()), key=atoms.get_chemical_symbols().index)
    missing = [e for e in elems if e not in colors]
    if missing:
        raise ValueError(f"no color for {missing}: pass colors={{element: '#RRGGBB'}} "
                         "(plot.py takes them from the color registry)")
    rules = [(a, b, c) for (a, b), c in bonds.items()] if bonds else []
    s = Scene(atoms=atoms, periodic=periodic, colors={e: colors[e] for e in elems},
              radii=default_radii(elems, overrides=radii), bonds=auto_bonds(atoms, bonds, periodic),
              rules=rules, view=tuple(view), smiles=smiles, molfile=molfile, note=note,
              polyhedra=polys, cell_frame=cell_frame)
    if px:
        s.px = int(px)
    return s


def _camera_atoms(s: Scene):
    """Copy of the atoms (and cell) rotated into the camera frame: x right, y up, z to the viewer."""
    right, up, d = view_basis(s.view)
    R = np.array([right, up, -d])
    a = s.atoms.copy()
    a.positions = s.atoms.positions @ R.T
    a.cell = np.asarray(s.atoms.cell) @ R.T
    return a, R


def _extent(s: Scene):
    """Projected size of the picture in Å: (xmin, xmax, ymin, ymax), atoms with their radii."""
    a, _ = _camera_atoms(s)
    r = np.array([s.radii[e] for e in a.get_chemical_symbols()])
    p = a.positions[:, :2]
    return (p[:, 0] - r).min(), (p[:, 0] + r).max(), (p[:, 1] - r).min(), (p[:, 1] + r).max()


def _version(mod: str) -> str:
    try:
        from importlib.metadata import version
        return version(mod)
    except Exception:
        return ""


# ------------------------------------------------------------------ raycast (own, numpy)

BOND_R, EDGE_R, EDGE_COLOR = 0.13, 0.035, (0.30, 0.30, 0.34)


def _r_raycast(s: Scene, stem: Path):
    a, R = _camera_atoms(s)
    pos, sym = a.positions, a.get_chemical_symbols()
    prims = []
    for p, e in zip(pos, sym):
        prims.append(("s", p, s.radii[e], np.array(_hex_rgb(s.colors[e]))))
    for i, j in s.bonds:
        m = 0.5 * (pos[i] + pos[j])
        prims.append(("c", pos[i], m, BOND_R, np.array(_hex_rgb(s.colors[sym[i]]))))
        prims.append(("c", pos[j], m, BOND_R, np.array(_hex_rgb(s.colors[sym[j]]))))
    if s.periodic and s.cell_frame:
        c = np.asarray(a.cell)
        corner = {k: sum(k[i] * c[i] for i in range(3)) for k in itertools.product([0, 1], repeat=3)}
        for k1, k2 in itertools.combinations(corner, 2):
            if sum(abs(x - y) for x, y in zip(k1, k2)) == 1:
                prims.append(("c", corner[k1], corner[k2], EDGE_R, np.array(EDGE_COLOR)))

    ss = 2
    x0, x1, y0, y1 = _extent(s)
    if s.periodic and s.cell_frame:       # the cell frame belongs to the picture too
        cc = np.array([sum(k[i] * np.asarray(a.cell)[i] for i in range(3)) for k in itertools.product([0, 1], repeat=3)])
        x0, x1 = min(x0, cc[:, 0].min()), max(x1, cc[:, 0].max())
        y0, y1 = min(y0, cc[:, 1].min()), max(y1, cc[:, 1].max())
    pad = 0.04 * max(x1 - x0, y1 - y0)
    x0, x1, y0, y1 = x0 - pad, x1 + pad, y0 - pad, y1 + pad
    w_px, h_px = s.px, max(2, round(s.px * (y1 - y0) / (x1 - x0)))
    W, H = w_px * ss, h_px * ss
    scale = W / (x1 - x0)                 # pixels per Å
    ox, oy = x0, y1

    depth = np.full((H, W), np.inf, np.float32)
    normal = np.zeros((H, W, 3), np.float32)
    color = np.ones((H, W, 3), np.float32)
    hit = np.zeros((H, W), bool)
    ex, ey, ez = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
    d = -ez                               # the camera frame looks along -z

    def px_of(p):
        return (p[0] - ox) * scale, (oy - p[1]) * scale

    for pr in prims:
        if pr[0] == "s":
            _, c, r, col = pr
            cx, cy = px_of(c)
            rp = r * scale
            bb = (cx - rp, cx + rp, cy - rp, cy + rp)
        else:
            _, p0, p1, r, col = pr
            (ax_, ay_), (bx_, by_) = px_of(p0), px_of(p1)
            rp = r * scale
            bb = (min(ax_, bx_) - rp, max(ax_, bx_) + rp, min(ay_, by_) - rp, max(ay_, by_) + rp)
        xa, xb = max(int(bb[0]) - 1, 0), min(int(bb[1]) + 2, W)
        ya, yb = max(int(bb[2]) - 1, 0), min(int(bb[3]) + 2, H)
        if xb <= xa or yb <= ya:
            continue
        xs, ys = np.meshgrid(np.arange(xa, xb) + 0.5, np.arange(ya, yb) + 0.5)
        u, v = xs / scale + ox, oy - ys / scale
        O = np.stack([u, v, np.full_like(u, 50.0)], -1)       # ray origins in front of the scene
        if pr[0] == "s":
            oc = O - c
            b = oc @ d
            disc = b * b - (np.sum(oc * oc, -1) - r * r)
            ok = disc > 0
            t = -b - np.sqrt(np.where(ok, disc, 0))
            P = O + t[..., None] * d
            n = (P - c) / r
        else:
            axis = p1 - p0
            L = np.linalg.norm(axis)
            ax = axis / L
            dd = d - (d @ ax) * ax
            A2 = dd @ dd
            if A2 < 1e-9:
                continue
            oo = (O - p0) - ((O - p0) @ ax)[..., None] * ax
            B2 = 2 * (oo @ dd)
            C2 = np.sum(oo * oo, -1) - r * r
            disc = B2 * B2 - 4 * A2 * C2
            ok = disc > 0
            t = (-B2 - np.sqrt(np.where(ok, disc, 0))) / (2 * A2)
            P = O + t[..., None] * d
            sp = (P - p0) @ ax
            ok &= (sp >= 0) & (sp <= L)
            n = P - p0 - sp[..., None] * ax
            n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
        sl = (slice(ya, yb), slice(xa, xb))
        better = ok & (t < depth[sl])
        depth[sl] = np.where(better, t, depth[sl])
        normal[sl][better] = n[better]
        color[sl][better] = col
        hit[sl] |= better

    key = _unit(ez + 0.9 * ey - 0.7 * ex)
    fill = _unit(ez - 0.5 * ey + 0.8 * ex)
    nd, nf = np.clip(normal @ key, 0, 1), np.clip(normal @ fill, 0, 1)
    spec = np.clip(normal @ _unit(key + ez), 0, 1) ** 60
    img = color * (0.38 + 0.62 * nd + 0.18 * nf)[..., None] + 0.28 * spec[..., None]
    if hit.any():                         # distant atoms fade slightly toward white
        t_n = np.where(hit, (depth - depth[hit].min()) / (np.ptp(depth[hit]) + 1e-9), 0)[..., None]
        img = img * (1 - 0.14 * t_n) + 0.14 * t_n
    img = np.where(hit[..., None], np.clip(img, 0, 1), 1.0).astype(np.float32)
    if s.polyhedra:
        _blend_polyhedra(img, depth, [(e, c @ R.T) for e, c in s.polyhedra], s.colors, px_of, scale, key)
    img = img.reshape(h_px, ss, w_px, ss, 3).mean(axis=(1, 3))
    from matplotlib.image import imsave
    out = stem.with_name(stem.name + "_raycast.png")
    imsave(out, img)
    return [out], "numpy"


POLY_ALPHA, POLY_EDGE = 0.42, 0.045       # opacity of one face; edge radius in Å


def _blend_polyhedra(img, depth, polyhedra, colors, px_of, scale, light):
    """Half-transparent convex polyhedra over the picture, farthest face first. Whatever solid
    (ball, bond) lies in front of a face stays in front; edges are thin solid lines."""
    from scipy.spatial import ConvexHull
    H, W = depth.shape
    faces = []
    for el, P in polyhedra:
        hull = ConvexHull(P)
        base = np.array(_hex_rgb(colors[el]))
        middle = P.mean(axis=0)
        # triangles of one flat face share an equation: only edges between different planes are drawn
        planes = {}
        for tri, eq in zip(hull.simplices, hull.equations):
            planes.setdefault(tuple(np.round(eq, 3)), []).append(tri)
        for eq, tris in planes.items():
            n = np.array(eq[:3])
            shade = 0.55 + 0.45 * abs(float(n @ light))
            col = np.clip(base * shade + 0.10, 0, 1)
            count = {}
            for t in tris:
                for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                    count[frozenset((a, b))] = count.get(frozenset((a, b)), 0) + 1
            rim = [tuple(e) for e, k in count.items() if k == 1]
            faces.append((P[np.unique(np.concatenate(tris))].mean(axis=0)[2], [P[t] for t in tris],
                          [(P[a], P[b]) for a, b in rim], col, np.clip(base * 0.55, 0, 1)))
    faces.sort(key=lambda f: f[0])                          # z towards the viewer: far ones first
    for _, tris, rim, col, edge in faces:
        for T in tris:
            _paint(img, depth, np.array([px_of(p) for p in T]), T[:, 2], col, POLY_ALPHA, H, W)
        for a, b in rim:
            (xa, ya), (xb, yb) = px_of(a), px_of(b)
            L = math.hypot(xb - xa, yb - ya)
            if L < 1e-6:
                continue
            off = np.array([-(yb - ya), xb - xa]) / L * POLY_EDGE * scale / 2
            q = np.array([[xa, ya] + off, [xb, yb] + off, [xb, yb] - off, [xa, ya] - off])
            z = np.array([a[2], b[2], b[2], a[2]]) + 0.02
            _paint(img, depth, q[:3], z[:3], edge, 0.85, H, W)
            _paint(img, depth, q[[0, 2, 3]], z[[0, 2, 3]], edge, 0.85, H, W)


def _paint(img, depth, xy, z, color, alpha, H, W):
    """Blend one triangle (pixel corners xy, camera heights z) where nothing solid is in front."""
    xa, xb = max(int(xy[:, 0].min()), 0), min(int(xy[:, 0].max()) + 2, W)
    ya, yb = max(int(xy[:, 1].min()), 0), min(int(xy[:, 1].max()) + 2, H)
    if xb <= xa or yb <= ya:
        return
    (x0, y0), (x1, y1), (x2, y2) = xy
    det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    if abs(det) < 1e-9:
        return
    X, Y = np.meshgrid(np.arange(xa, xb) + 0.5, np.arange(ya, yb) + 0.5)
    l0 = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / det
    l1 = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / det
    l2 = 1 - l0 - l1
    t = 50.0 - (l0 * z[0] + l1 * z[1] + l2 * z[2])          # same depth measure as the ray-caster
    sl = (slice(ya, yb), slice(xa, xb))
    ok = (l0 >= 0) & (l1 > 0) & (l2 > 0) & (t < depth[sl])
    part = img[sl]
    part[ok] = part[ok] * (1 - alpha) + np.asarray(color, np.float32) * alpha


# ------------------------------------------------------------------ ase / povray

def _ase_lists(s: Scene, a):
    sym = a.get_chemical_symbols()
    return [s.radii[e] for e in sym], [_hex_rgb(s.colors[e]) for e in sym]


def _r_ase(s: Scene, stem: Path):
    from ase.io import write
    a, _ = _camera_atoms(s)
    radii, cols = _ase_lists(s, a)
    x0, x1, y0, y1 = _extent(s)
    scale = s.px / ((x1 - x0) * 1.08)
    out = stem.with_name(stem.name + "_ase.png")
    write(str(out), a, format="png", rotation="", radii=radii, colors=cols,
          show_unit_cell=2 if s.periodic else 0, scale=scale, maxwidth=s.px + 50)
    return [out], _version("ase")


def _r_povray(s: Scene, stem: Path):
    if shutil.which("povray") is None:
        raise Skip("the povray program is not installed (ase only writes the scene for it)")
    from ase.io.pov import write_pov
    a, _ = _camera_atoms(s)
    radii, cols = _ase_lists(s, a)
    out = stem.with_name(stem.name + "_povray.png")
    with tempfile.TemporaryDirectory() as tmp:
        pov = write_pov(Path(tmp) / "scene.pov", a, radii=radii, colors=cols, rotation="",
                        povray_settings=dict(canvas_width=s.px, celllinewidth=0.04,
                                             bondatoms=s.bonds, transparent=False,
                                             display=False, pause=False, camera_type="orthographic"))
        pov.render()
        shutil.copy(Path(tmp) / "scene.png", out)
    return [out], "povray"


# ------------------------------------------------------------------ ovito

def _ovito_worker(p: dict) -> None:
    """Runs in a child process (ovito can abort the whole process when its headless Qt
    platform cannot start, which no try/except catches)."""
    from ovito.io import import_file
    from ovito.modifiers import CreateBondsModifier
    from ovito.vis import Viewport, TachyonRenderer
    pipeline = import_file(p["file"])
    types = pipeline.source.data.particles_.particle_types_
    for e, hexc in p["colors"].items():
        t = types.type_by_name_(e)
        t.radius, t.color = p["radii"][e], _hex_rgb(hexc)
    mod = CreateBondsModifier(mode=CreateBondsModifier.Mode.Pairwise)
    for a_, b_, c_ in p["rules"]:
        mod.set_pairwise_cutoff(a_, b_, c_)
    mod.vis.width, mod.vis.use_particle_colors = 2 * BOND_R, True
    pipeline.modifiers.append(mod)
    if p["periodic"]:
        pipeline.source.data.cell_.vis.line_width = 2 * EDGE_R
    pipeline.add_to_scene()
    w, h = p["size"]
    vp = Viewport(type=Viewport.Type.Ortho, camera_dir=tuple(p["dir"]))
    vp.zoom_all((w, h))
    vp.render_image(size=(w, h), filename=p["out"], background=(1, 1, 1),
                    renderer=TachyonRenderer(ambient_occlusion=True, shadows=False))


def _r_ovito(s: Scene, stem: Path):
    import importlib.util
    import json
    if importlib.util.find_spec("ovito") is None:
        raise Skip("python package ovito is not installed")
    from ase.io import write
    right, up, d = view_basis(s.view)
    x0, x1, y0, y1 = _extent(s)
    size = [s.px, max(2, round(s.px * (y1 - y0) / (x1 - x0)))]
    out = stem.with_name(stem.name + "_ovito.png")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        write(str(tmp / "scene.extxyz"), s.atoms, format="extxyz")
        (tmp / "p.json").write_text(json.dumps(dict(
            file=str(tmp / "scene.extxyz"), out=str(out), size=size, dir=[float(x) for x in d],
            colors=s.colors, radii=s.radii, rules=[list(r) for r in s.rules], periodic=s.periodic)))
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        r = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--ovito-worker",
                            str(tmp / "p.json")], env=env, capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not out.exists():
        err = (r.stderr or "").strip()
        if "Vulkan" in err:
            raise Skip("ovito needs a Vulkan driver (e.g. mesa-vulkan-drivers); none found")
        if "Qt platform plugin" in err:
            raise Skip("ovito cannot start its headless Qt platform here")
        raise RuntimeError(err.splitlines()[-1] if err else f"ovito exited with code {r.returncode}")
    return [out], _version("ovito")


# ------------------------------------------------------------------ jmol

def _jmol_command():
    jar = os.environ.get("JMOL_JAR")
    if jar and Path(jar).exists() and shutil.which("java"):
        return ["java", "-jar", jar]
    exe = shutil.which("jmol") or shutil.which("jmol.sh")
    if exe:
        return [exe]
    raise Skip("Jmol not found: put `jmol` on PATH or set JMOL_JAR to Jmol.jar (needs java)")


def _r_jmol(s: Scene, stem: Path):
    cmd = _jmol_command()
    from ase.io import write
    x0, x1, y0, y1 = _extent(s)
    w_px, h_px = s.px, max(2, round(s.px * (y1 - y0) / (x1 - x0)))
    out = stem.with_name(stem.name + "_jmol.png")
    az, el = s.view
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / ("scene.cif" if s.periodic else "scene.xyz")      # a CIF carries the cell
        write(str(src), s.atoms, format="cif" if s.periodic else "xyz")
        lines = [f'load "{src.as_posix()}"', "background white", "set antialiasDisplay true",
                 "wireframe 0.14", "set perspectiveDepth false"]
        for e, hexc in s.colors.items():
            rgb = " ".join(str(int(round(c * 255))) for c in _hex_rgb(hexc))
            lines.append(f"select {e}; color {{{rgb}}}; spacefill {s.radii[e]:.3f}")
        lines.append("select all")
        if s.periodic:
            lines.append("unitcell on")
        # the rotation is an approximation of the (azimuth, elevation) of the other packages
        lines += [f"reset; rotate x {-(90 - el):.2f}; rotate z {-az:.2f}",
                  f'write IMAGE {w_px} {h_px} PNG 2 "{out.as_posix()}"', "exitJmol"]
        (tmp / "draw.spt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        subprocess.run(cmd + ["-n", "-g", f"{w_px}x{h_px}", "-s", str(tmp / "draw.spt")],
                       check=True, capture_output=True, timeout=300)
    if not out.exists():
        raise RuntimeError("Jmol ran but wrote no image")
    return [out], "jmol"


# ------------------------------------------------------------------ typst packages

def _typst():
    try:
        import typst
    except ImportError:
        raise Skip("python package typst is not installed (pip install typst)") from None
    return typst


def _fmt(x):
    return f"{float(x):.6f}"


def _typ_color_dict(s: Scene):
    return "(" + ", ".join(f'"{e}": rgb("{c}")' for e, c in s.colors.items()) + ",)"


def _compile_typ(src: str, stem: Path, tag: str, vector=("svg", "pdf")):
    typst = _typst()
    files = []
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "fig.typ"
        f.write_text(src, encoding="utf-8")
        out = stem.with_name(f"{stem.name}_{tag}.png")
        typst.compile(str(f), output=str(out), format="png", ppi=DPI)
        files.append(out)
        for fmt in vector:
            o = stem.with_name(f"{stem.name}_{tag}.{fmt}")
            typst.compile(str(f), output=str(o), format=fmt)
            files.append(o)
    return files


def _r_materia(s: Scene, stem: Path):
    typst = _typst()
    a = s.atoms
    sym = a.get_chemical_symbols()
    width = f"{WIDTH_CM}cm"
    azel = f"(azimuth: {s.view[0]}deg, elevation: {s.view[1]}deg)"
    colors = _typ_color_dict(s)
    if s.periodic:
        frac = a.get_scaled_positions(wrap=False)
        keep = []                            # materia adds the boundary images itself
        seen = set()
        for i, f in enumerate(np.mod(np.round(frac, 5), 1.0)):
            key = (sym[i],) + tuple(np.round(f, 4))
            if key not in seen:
                seen.add(key)
                keep.append(i)
        cell = np.asarray(a.cell)
        lat = "(" + ", ".join("(" + ", ".join(_fmt(x) for x in v) + ")" for v in cell) + ")"
        atoms = "(" + ", ".join(f'("{sym[i]}", ({", ".join(_fmt(x) for x in np.mod(np.round(frac[i], 5), 1.0))}))'
                                for i in keep) + ",)"
        rules = ("(" + ", ".join(f'(elements: ("{x}", "{y}"), max: {c})' for x, y, c in s.rules) + ",)") if s.rules else "auto"
        body = (f"#let st = structure(lattice: {lat}, atoms: {atoms})\n"
                f"#crystal(st, view: {azel}, bonds: {rules}, colors: {colors}, legend: false, axes: false, width: {width})\n")
        imp = "structure, crystal"
    else:
        atoms = "(" + ", ".join(f'("{e}", ({", ".join(_fmt(x) for x in p)}))'
                                for e, p in zip(sym, a.positions)) + ",)"
        pairs = "(" + ", ".join(f"({i}, {j})" for i, j in s.bonds) + ",)" if s.bonds else "none"
        body = (f"#let st = structure(atoms: {atoms}, bonds: {pairs})\n"
                f"#molecule(st, view: {azel}, colors: {colors}, legend: false, width: {width})\n")
        imp = "structure, molecule"
    src = (f'#import "@preview/materia:0.1.0": {imp}\n#set page(width: auto, height: auto, margin: 4pt)\n' + body)
    return _compile_typ(src, stem, "materia"), "materia 0.1.0, typst " + _version("typst")


def _smiles_of(s: Scene) -> str:
    if s.periodic:
        raise Skip("a periodic crystal has no SMILES / skeletal formula")
    if s.smiles:
        return s.smiles
    if s.molfile:
        from rdkit import Chem
        return Chem.MolToSmiles(Chem.MolFromMolFile(s.molfile))
    raise Skip("give SMILES (or a mol file) for skeletal formulas; coordinates alone do not fix bond orders")


def _r_typed_smiles(s: Scene, stem: Path):
    smi = _smiles_of(s)
    src = ('#import "@preview/typed-smiles:0.13.0": smiles\n'
           "#set page(width: auto, height: auto, margin: 4pt)\n"
           f'#context {{ let c = smiles("{smi}"); scale(8cm / measure(c).width * 100%, c, reflow: true) }}\n')
    return _compile_typ(src, stem, "typed-smiles"), "typed-smiles 0.13.0, typst " + _version("typst")


# ------------------------------------------------------------------ rdkit

def _r_rdkit(s: Scene, stem: Path):
    smi = _smiles_of(s)
    try:
        from rdkit import Chem
        from rdkit.Chem.Draw import rdMolDraw2D
    except ImportError:
        raise Skip("python package rdkit is not installed") from None
    mol = Chem.MolFromMolFile(s.molfile) if s.molfile and not s.smiles else Chem.MolFromSmiles(smi)
    from rdkit.Chem import rdDepictor
    rdDepictor.Compute2DCoords(mol)
    xy = mol.GetConformer().GetPositions()[:, :2]
    span = xy.max(0) - xy.min(0)
    k = s.px / (span[0] + 3.0)                       # pixels per bond-length unit: width = the 8 cm canvas
    w, h = s.px, max(60, int(round(k * (span[1] + 3.0))))
    files = []
    for fmt, make in (("png", rdMolDraw2D.MolDraw2DCairo), ("svg", rdMolDraw2D.MolDraw2DSVG)):
        d = make(w, h)
        d.drawOptions().bondLineWidth = max(2, round(k / 25))
        d.DrawMolecule(mol)
        d.FinishDrawing()
        out = stem.with_name(f"{stem.name}_rdkit.{fmt}")
        if fmt == "png":
            out.write_bytes(d.GetDrawingText())
        else:
            out.write_text(d.GetDrawingText(), encoding="utf-8")
        files.append(out)
    return files, "rdkit " + _version("rdkit")


RENDERERS = {"raycast": _r_raycast, "ase": _r_ase, "povray": _r_povray, "ovito": _r_ovito,
             "jmol": _r_jmol, "materia": _r_materia, "rdkit": _r_rdkit, "typed-smiles": _r_typed_smiles}


# ------------------------------------------------------------------ overview

def compare_sheet(pictures, path, ncols: int = 4, cell_cm: float = 6.0) -> Path:
    """One PNG with every picture side by side and the package name under each, so the
    user compares packages in a single file. pictures = [(label, png path), ...]."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.image import imread
    pictures = list(pictures)
    n = len(pictures)
    ncols = max(1, min(ncols, n))
    nrows = math.ceil(n / ncols)
    cm = 1 / 2.54
    fig, axes = plt.subplots(nrows, ncols, figsize=(ncols * cell_cm * cm, nrows * (cell_cm + 0.6) * cm),
                             squeeze=False)
    for ax in axes.flat:
        ax.axis("off")
    for ax, (label, png) in zip(axes.flat, pictures):
        ax.imshow(imread(png))
        ax.set_title(label, y=-0.08, fontsize=8, fontweight="bold", va="top")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.06, wspace=0.04, hspace=0.12)
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)
    return Path(path)


# ------------------------------------------------------------------ driver

def render_all(path, out_dir, name, colors, *, smiles=None, molfile=None, radii=None, bonds=None,
               supercell=(1, 1, 1), view=(25.0, 15.0), packages=None, px=None, polyhedra=None,
               hide=(), cell_frame=True) -> list[Row]:
    """Draw the structure with every package in `packages` (default: all) that can run.

    path        structure file (CIF, POSCAR/CONTCAR, xyz, ...) or None when smiles/molfile is given
    out_dir     output folder, e.g. <figure folder>/output
    name        file stem, e.g. "003_Li2S_cell_normal"; the package name is appended
    colors      {element: "#RRGGBB"} from the project's color registry (reg.color(el))
    bonds       {("Li", "S"): 2.6} cutoffs in Å per element pair; None = automatic
    Returns one Row per package; writes <name>_packages.txt and, when two or more pictures
    were made, <name>_compare.png into out_dir (the pictures themselves into out_dir/packages/)."""
    out_dir = Path(out_dir)
    tags = tuple(packages or ALL_PACKAGES)
    pic_dir = out_dir / "packages" if len(tags) > 1 else out_dir
    pic_dir.mkdir(parents=True, exist_ok=True)
    for d in {out_dir, pic_dir}:                      # pictures of an earlier run of this name
        for f in d.iterdir():
            if f.is_file() and f.name.startswith(name + "_"):
                f.unlink()
    stem = pic_dir / name
    s = make_scene(path, colors, smiles=smiles, molfile=molfile, radii=radii, bonds=bonds,
                   supercell=supercell, view=view, px=px, polyhedra=polyhedra, hide=hide,
                   cell_frame=cell_frame)
    kind = "crystal" if s.periodic else "molecule"
    rows = []
    for tag in tags:
        if tag not in RENDERERS:
            raise ValueError(f"unknown package {tag!r}; choose from {ALL_PACKAGES}")
        try:
            files, ver = RENDERERS[tag](s, stem)
            rows.append(Row(tag, "OK", files=[f.name for f in files], version=ver))
        except Skip as e:
            rows.append(Row(tag, "SKIPPED", str(e)))
        except Exception as e:                       # one failing package must not stop the others
            rows.append(Row(tag, "FAILED", f"{type(e).__name__}: {str(e)[:300]}"))
    lines = [f"pubstruct {STRUCT_VERSION}  (EXPERIMENTAL)  {kind}, {len(s.atoms)} atoms drawn, "
             f"view azimuth/elevation {s.view[0]}/{s.view[1]} deg"]
    if s.note:
        lines.append("NOTE " + s.note)
    for r in rows:
        extra = f"  [{r.version}]" if r.version else ""
        lines.append(f"{r.status:8s} {r.tag:13s} {', '.join(r.files) if r.files else r.note}{extra}")
    pngs = [(r.tag, pic_dir / f) for r in rows if r.status == "OK" for f in r.files if f.endswith(".png")]
    if len(tags) > 1 and len(pngs) >= 2:
        sheet = out_dir / f"{name}_compare.png"
        compare_sheet(pngs, sheet)
        lines.append(f"overview: {sheet.name} (all pictures side by side, package name under each)")
    (out_dir / f"{name}_packages.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if pic_dir != out_dir and not any(pic_dir.iterdir()):
        pic_dir.rmdir()
    print(f"[{name}]")
    for ln in lines:
        print("  " + ln)
    return rows


def save(folder, structure=None, *, smiles=None, molfile=None, modes=None, packages=None, **settings):
    """Draw the structure of a figure folder and put the picture into figures/, like any other figure.

    structure  file in <folder>/data/ (CONTCAR, CIF, xyz ...); or smiles= / molfile= for a molecule
    packages   None: raycast when polyhedra are asked for, otherwise every installed package for
               the user to compare; ("raycast",): that one only
    settings   polyhedra, view, supercell, bonds, radii, hide, cell_frame (see render_all)"""
    import tempfile
    import pubstyle as ps
    folder = Path(folder).resolve()
    name, modes = folder.name, ps._modes(modes or ps.MODES)
    if ps._STATE["capture"] is not None:               # a composite is collecting its panels
        ps._STATE["capture"].append(("picture", None, name, folder))
        return
    path = folder / "data" / structure if structure else None
    if path is not None and not path.exists():
        sys.exit(f"data/{structure} is missing: copy the structure file into {folder / 'data'}")
    mol = str(folder / "data" / molfile) if molfile else None
    if path is None and not (smiles or mol):
        sys.exit("give a structure file, SMILES or MOLFILE at the top of plot.py")
    if packages is None and settings.get("polyhedra"):
        packages = ("raycast",)
    single = packages is not None and len(packages) == 1
    if settings.get("polyhedra") and tuple(packages) != ("raycast",):
        sys.exit("only raycast draws polyhedra: set PACKAGES = (\"raycast\",) or POLYHEDRA = None")
    keep = folder / "packages"
    if keep.is_dir():
        shutil.rmtree(keep)
    elements = elements_of(path, smiles, mol)
    results = {}
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as stage:
        try:
            for mode in modes:
                ps.apply(mode=mode)
                reg = ps.ColorRegistry()
                out = Path(tmp) / mode
                rows = render_all(path, out, mode, {e: reg.color(e) for e in elements}, smiles=smiles,
                                  molfile=mol, packages=packages, **settings)
                stem = ps.file_stem(name, mode, modes)
                done = [out / f for r in rows if r.status == "OK" for f in r.files] if single else \
                       ([out / f"{mode}_compare.png"] if (out / f"{mode}_compare.png").exists() else
                        [p for p in (out / "packages").glob("*.png")][:1])
                for f in done:
                    shutil.copy2(f, Path(stage) / (stem + f.suffix))
                results[mode] = [f"FAIL {r.tag}: {r.note}" for r in rows if r.status == "FAILED" and single] \
                    or (["PASS picture"] if done else ["FAIL nothing was drawn: " + "; ".join(r.note for r in rows)])
                if not single:
                    keep.mkdir(exist_ok=True)
                    for f in [*(out / "packages").glob("*"), out / f"{mode}_packages.txt"]:
                        shutil.copy2(f, keep / f.name)
        finally:
            ps.apply(mode="normal")
        ps.publish(folder, name, stage, results)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--ovito-worker":
        import json
        _ovito_worker(json.loads(Path(sys.argv[2]).read_text()))
    else:
        sys.exit(__doc__)
