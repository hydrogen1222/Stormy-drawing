"""Composite figures (a)(b)(c) for the `plotting` skill: several figures of the project and
pictures from other programs (VESTA, VMD, OVITO, photos) on one page.

    import pubcompose as pc

    PANELS = {"a": "interface.png",      # a picture in this folder's data/
              "b": "LPSC_DOS",           # a figure of this project (its _src/ folder, number optional)
              "c": "LPSC_MSD",
              "d": "LPSC_RDF"}
    LAYOUT = ["aab",                     # one string per row; a letter takes the cells it covers,
              "cdd"]                     # "." leaves a cell empty
    pc.compose(HERE, PANELS, LAYOUT, width="double", rows=[5.5, 5.0])

Figures are REDRAWN at the size they have on the page by running the draw() of their own
plot.py. Nothing is shrunk: axis titles stay 7 pt, tick numbers 6 pt, lines 1 pt, and the
margins are the same number of cm in every cell, so the frames of a row or column line up.
Every panel uses the colour mode and the axis style given here, whatever its own plot.py says.

Pictures are fitted into their cell without distortion (empty borders cut off first) and must
have at least 300 dpi at that size. Diagrams, structure figures and schematics of this project
are placed as pictures, at 100 % size when they fit.

Checks: everything check_figure() looks at, on the whole page, plus: a panel that spills into
its neighbour, pictures below 300 dpi, tick numbers that touch, page taller than 23 cm.
"""
from __future__ import annotations

import io
import re
import runpy
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

import pubstyle as ps

COMPOSE_VERSION = "1.0.0"
WIDTH_CM = {"single": 8.3, "onehalf": 12.0, "double": 17.4}
MAX_HEIGHT_CM = 23.0
GUTTER_CM = 0.25          # empty strip between neighbouring cells
LABEL_ROOM_CM = 0.45      # strip above a picture for its (a), so the letter never covers it
MIN_DPI, KEEP_DPI = 300, 600
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".tif", ".tiff")
LABEL_STYLES = {"(a)": lambda k: f"({k})", "a": lambda k: k, "A": lambda k: k.upper()}


# ---------------------------------------------------------------- layout

def cells(layout, width_cm: float, rows) -> tuple[dict, float]:
    """{letter: (x, y, w, h) in cm from the bottom left} and the page height."""
    layout = [r.replace(" ", "") for r in layout]
    ncol = len(layout[0]) if layout else 0
    if not ncol or any(len(r) != ncol for r in layout):
        raise ValueError(f"every row of LAYOUT must have the same number of letters, got {layout}")
    grid = np.array([list(r) for r in layout])
    col_w = width_cm / ncol
    if rows is None:
        rows = [_row_height(row, grid, col_w) for row in grid]
    elif isinstance(rows, (int, float)):
        rows = [float(rows)] * len(layout)
    if len(rows) != len(layout):
        raise ValueError(f"ROWS has {len(rows)} heights for {len(layout)} rows of LAYOUT")
    tops = np.concatenate([[0.0], np.cumsum(rows)])
    total = float(tops[-1])
    out = {}
    for k in dict.fromkeys(grid.ravel()):
        if k == ".":
            continue
        r, c = np.where(grid == k)
        if (grid[r.min():r.max() + 1, c.min():c.max() + 1] != k).any():
            raise ValueError(f"panel {k!r} is not a rectangle in LAYOUT {layout}")
        g = GUTTER_CM / 2
        x0, x1 = c.min() * col_w, (c.max() + 1) * col_w
        y0, y1 = total - tops[r.max() + 1], total - tops[r.min()]
        x0 += g if c.min() > 0 else 0
        x1 -= g if c.max() < ncol - 1 else 0
        y0 += g if r.max() < len(rows) - 1 else 0
        y1 -= g if r.min() > 0 else 0
        out[k] = (x0, y0, x1 - x0, y1 - y0)
    return out, total


def _row_height(row, grid, col_w) -> float:
    """Default height: three quarters of the narrowest panel of the row, 4.5 to 6.5 cm."""
    widths = [np.ptp(np.where(grid == k)[1]) + 1 for k in set(row) if k != "."]
    return float(np.clip(0.75 * min(widths or [1]) * col_w, 4.5, 6.5))


# ---------------------------------------------------------------- panels

def _figure_folder(src: Path, name: str) -> Path:
    dirs = [d for d in src.iterdir() if d.is_dir() and not d.name.startswith("_")]
    hits = [d for d in dirs if d.name == name] or \
           [d for d in dirs if re.sub(r"^\d{2,3}_", "", d.name) == name]
    if len(hits) != 1:
        raise SystemExit(f"PANELS: {'no' if not hits else 'more than one'} figure called {name!r}; there are: "
                         + ", ".join(sorted(d.name for d in dirs))
                         + ". A picture from another program goes into data/ and is given with its ending, "
                         "e.g. \"interface.png\".")
    return hits[0]


def _collect(folder: Path):
    """What a figure's plot.py would save: ("draw", function, ...) or ("picture", None, ...)."""
    got = []
    ps._STATE["capture"] = got
    argv, sys.argv = sys.argv, [str(folder / "plot.py")]
    try:
        runpy.run_path(str(folder / "plot.py"), run_name="__main__")
    finally:
        ps._STATE["capture"] = None
        sys.argv = argv
    if len(got) != 1:
        raise SystemExit(f"{folder.name}/plot.py saved {len(got)} figures; a panel must save exactly one "
                         "(ps.save_modes, pd.render or pst.save at the end)")
    return got[0]


def _load_picture(path: Path, trim: bool = True):
    """RGB array on white, uniform borders cut off."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(path) as im:
        rgba = im.convert("RGBA")
        page = Image.new("RGBA", rgba.size, "white")
        a = np.asarray(Image.alpha_composite(page, rgba).convert("RGB"))
    if trim:
        away = np.abs(a.astype(int) - a[0, 0].astype(int)).max(axis=2) > 8
        r, c = np.where(away.any(axis=1))[0], np.where(away.any(axis=0))[0]
        if len(r) and len(c):
            a = a[r[0]:r[-1] + 1, c[0]:c[-1] + 1]
    return a


def _place_picture(fig, a, cell, page, native_dpi=None):
    """Fit the picture into its cell (100 % size when native_dpi is known and it fits)."""
    from PIL import Image
    x, y, w, h = cell
    h -= LABEL_ROOM_CM
    ph, pw = a.shape[:2]
    scale = min(w / pw, h / ph)                               # cm per pixel
    if native_dpi and 2.54 / native_dpi <= scale:
        scale = 2.54 / native_dpi
    dpi = 2.54 / scale
    if dpi > KEEP_DPI * 1.05 and not native_dpi:              # no use for more, and the PDF stays small
        k = KEEP_DPI / dpi
        a = np.asarray(Image.fromarray(a).resize((max(1, round(pw * k)), max(1, round(ph * k))),
                                                 Image.LANCZOS))
    W, H = page
    cw, ch = pw * scale, ph * scale
    ax = fig.add_axes(((x + (w - cw) / 2) / W, (y + (h - ch) / 2) / H, cw / W, ch / H))
    ax.imshow(a, interpolation="none", aspect="auto")
    ax.axis("off")
    ax._pubstyle_picture = True
    return dpi


# ---------------------------------------------------------------- the page

def compose(folder, panels: dict, layout, width="double", rows=None, label: str = "(a)",
            modes=ps.MODES, axis=None, formats=None, trim: bool = True) -> dict[str, list[str]]:
    """Draw the composite and save it like any other figure (figures/<folder name>.png, .pdf).

    panels   {"a": figure name or picture file in data/, ...}
    layout   rows of letters, see the top of this file
    width    "single" 8.3 cm, "onehalf" 12 cm, "double" 17.4 cm, or a number in cm
    rows     height of each row in cm (list), one number for all, or None = automatic
    label    "(a)", "a" or "A"
    trim     cut uniform borders off pictures"""
    folder = Path(folder).resolve()
    src = folder.parent
    W = WIDTH_CM.get(width, width)
    if not isinstance(W, (int, float)) or not 4 <= W <= 25:
        raise ValueError(f"width must be one of {tuple(WIDTH_CM)} or a number of cm, got {width!r}")
    if label not in LABEL_STYLES:
        raise ValueError(f"label must be one of {tuple(LABEL_STYLES)}, got {label!r}")
    where, H = cells(layout, W, rows)
    if set(where) != set(panels):
        raise ValueError(f"LAYOUT uses {sorted(where)} but PANELS defines {sorted(panels)}")

    jobs = {}
    for k, what in panels.items():
        if Path(what).suffix.lower() in IMAGE_SUFFIXES:
            f = folder / "data" / what
            if not f.exists():
                raise SystemExit(f"panel {k}: data/{what} is missing in {folder}; copy the picture there")
            jobs[k] = ("image", f)
        else:
            d = _figure_folder(src, what)
            if d == folder:
                raise SystemExit(f"panel {k}: a composite cannot contain itself")
            how, fn = _collect(d)[:2]
            jobs[k] = (how, fn, d)

    def draw():
        mode = ps._STATE["mode"]
        fig = plt.figure(figsize=(W * ps.CM, H * ps.CM))
        fig._pubstyle_canvas = "composite"
        fig._pubstyle_panels, fig._pubstyle_dpi = {}, {}
        for k, job in jobs.items():
            x, y, w, h = where[k]
            before = set(map(id, fig.axes))
            if job[0] == "image":
                fig._pubstyle_dpi[k] = _place_picture(fig, _load_picture(job[1], trim), where[k], (W, H))
            elif job[0] == "picture":
                fig._pubstyle_dpi[k] = _place_picture(fig, _load_picture(_own_picture(job[2], mode)),
                                                      where[k], (W, H), native_dpi=KEEP_DPI)
            else:
                ps._STATE["host"] = dict(fig=fig, x=x, y=y, w=w, h=h, W=W, H=H)
                try:
                    made = job[1]()
                finally:
                    ps._STATE["host"] = None
                if made is not fig:               # a draw() with a canvas of its own: placed as a picture
                    buf = io.BytesIO()
                    made.savefig(buf, format="png", dpi=KEEP_DPI, facecolor="white")
                    plt.close(made)
                    fig._pubstyle_dpi[k] = _place_picture(fig, _load_picture(buf), where[k], (W, H),
                                                          native_dpi=KEEP_DPI)
            fig._pubstyle_panels[k] = (where[k], [a for a in fig.axes if id(a) not in before])
            fig.text((x + 0.02) / W, (y + h - 0.02) / H, LABEL_STYLES[label](k), fontsize=ps.PANEL_PT,
                     fontweight="bold", ha="left", va="top", gid="panel")
        return fig

    return ps.save_modes(draw, folder.name, folder, modes, formats=formats, axis=axis)


def _own_picture(folder: Path, mode: str) -> Path:
    root = ps.figure_root(folder) or folder
    for f in (root / f"{folder.name}_{mode}.png", root / f"{folder.name}.png"):
        if f.exists():
            return f
    raise SystemExit(f"{folder.name} has no finished picture in {root}; run its plot.py first")


def check_page(fig, renderer) -> list[str]:
    """The composite-only checks; called by ps.check_figure."""
    out = []
    W, H = fig.get_figwidth() / ps.CM, fig.get_figheight() / ps.CM
    px = fig.dpi / 2.54
    for k, (cell, axes) in fig._pubstyle_panels.items():
        x, y, w, h = cell
        for ax in axes:
            if getattr(ax, "_pubstyle_picture", False):
                continue
            bb = ax.get_tightbbox(renderer)
            over = max(x * px - bb.x0, y * px - bb.y0, bb.x1 - (x + w) * px, bb.y1 - (y + h) * px) / px
            if over > 0.05:
                out.append(f"FAIL panel {k}: spills out of its cell by {over:.2f} cm; give it more letters "
                           "in LAYOUT, a taller row, or shorter tick numbers")
        boxes = [(t, t.get_window_extent(renderer)) for ax in axes if not getattr(ax, "_pubstyle_part", False)
                 for t in ax.texts if t.get_visible() and t.get_text().strip()]
        for ax in axes:
            boxes += [(lab, lab.get_window_extent(renderer)) for lab in (ax.xaxis.label, ax.yaxis.label)
                      if ax.axison and lab.get_text()]
        for t in fig.texts:
            if t.get_gid() == "panel" and any(ps._overlaps(t.get_window_extent(renderer), b) for _, b in boxes) \
                    and x * px - 1 <= t.get_window_extent(renderer).x0 <= (x + w) * px \
                    and y * px <= t.get_window_extent(renderer).y0 <= (y + h) * px:
                out.append(f"FAIL panel {k}: its letter touches an axis title; make the row taller")
    for k, dpi in fig._pubstyle_dpi.items():
        if dpi < MIN_DPI * 0.98:
            out.append(f"FAIL picture {k}: only {dpi:.0f} dpi at this size (journals ask {MIN_DPI}); export "
                       "it larger or give it a smaller cell")
    if H > MAX_HEIGHT_CM:
        out.append(f"FAIL page: {H:.1f} cm is taller than a journal page leaves room for ({MAX_HEIGHT_CM:g} cm)")
    out.append(f"NOTE page: {W:.1f} x {H:.1f} cm, print at 100 %"
               + "".join(f"; picture {k} {d:.0f} dpi" for k, d in fig._pubstyle_dpi.items()))
    return out or ["PASS page"]
