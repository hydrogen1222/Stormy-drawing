"""Vector parts for assembling figures in an image editor (Photoshop, Illustrator,
Affinity, Inkscape) -- the things a VMD / VESTA / OVITO picture needs around it.

Every part is a small figure in the project's style (Arial bold, 1 pt lines, the
colour mode of pubstyle) with a transparent background; save it with
ps.save_modes like any other figure and drag the PDF or SVG into the layout.
Sizes are given in cm and are real: a part saved as 3.0 cm stays 3.0 cm.

    import pubstyle as ps
    import pubparts as pp

    def draw():
        return pp.colorbar(-0.05, 0.05, r"ESP (a.u.)")          # Turbo, like VMD

    ps.save_modes(draw, HERE.name, HERE)

Parts (each returns a figure; the drawing helpers at the bottom put arrows,
dashed boxes and distance lines onto a part from new_part):

  colorbar            colour bar of a colour scale (default "turbo" = VMD's Turbo;
                      cmap="bwr" / "rwb" / "bgr" = VMD's BWR / RWB / BGR)
  nci_colorbar        sign(lambda2)rho bar for IRI / NCI / IGMH pictures, with the
                      attraction / vdW / repulsion brackets and the chemical-bond arrow
  isosurface_legend   coloured swatches with the isovalues, e.g. +0.002 / -0.002
  element_legend      atom colour dots with element symbols
  axes_triad          x/y/z (or a/b/c) arrows for a given view; VMD rotate_matrix works
  scale_bar           length bar with a label, e.g. 5 Angstrom
  region_strip        Crystal | Glass style strips with dashed boundaries
  level_diagram       energy levels per column (HOMO/LUMO, band edges), with links
  add_inset           zoom inset with connector lines for any ordinary figure
  new_part, label, arrow, dashed_box, dashed_circle, dimension, line   free layout
"""
from __future__ import annotations

import math

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import Colormap, ListedColormap, Normalize
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

import pubstyle as ps

CM = ps.CM
INK = "0.15"                      # the dark grey of every line and label in the parts
DASH = (0, (4, 3))                # dashed lines, in units of the line width
# Sign colours of isosurfaces and charge-difference maps: the ends of ps.DIVERGING
# (negative blue, positive red), so a legend matches a map drawn with it.
SIGN_COLORS = {"+": "#A8322A", "-": "#2D4F8F"}


# ---------------------------------------------------------------- canvas and drawing helpers

def new_part(width_cm: float, height_cm: float, own_canvas: bool = False):
    """Empty transparent canvas of exactly width x height cm. Returns (fig, ax); ax
    uses cm as its units, origin bottom left, nothing is drawn but what you add. In a
    composite the part sits at its real size in the middle of its cell."""
    if not (0.3 <= width_cm <= 30 and 0.3 <= height_cm <= 30):
        raise ValueError(f"part size {width_cm} x {height_cm} cm is outside 0.3 to 30 cm; "
                         "check that you passed cm, not pixels or Angstrom")
    if ps._STATE["font"] is None:
        ps.apply()
    host = None if own_canvas else ps._STATE["host"]
    if host:                               # panel of a composite: real size, centred in its cell
        if width_cm > host["w"] + 0.01 or height_cm > host["h"] + 0.01:
            raise ValueError(f"this part is {width_cm:.1f} x {height_cm:.1f} cm, its cell only "
                             f"{host['w']:.1f} x {host['h']:.1f} cm; give it a larger cell")
        fig, W, H = host["fig"], host["W"], host["H"]
        x0 = host["x"] + (host["w"] - width_cm) / 2
        y0 = host["y"] + (host["h"] - height_cm) / 2
        ax = fig.add_axes((x0 / W, y0 / H, width_cm / W, height_cm / H))
    else:
        fig = plt.figure(figsize=(width_cm * CM, height_cm * CM))
        fig.patch.set_alpha(0)
        ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, width_cm)
    ax.set_ylim(0, height_cm)
    ax.axis("off")
    ax._pubstyle_part = True          # lets check_figure treat it as a free layout
    fig._pubstyle_canvas = "part"
    return fig, ax


def label(ax, x: float, y: float, text: str, ha: str = "left", va: str = "center",
          size: float = ps.ANNOT_PT, italic: bool = False, rotation: float = 0.0, color=INK):
    """Bold label at (x, y) cm."""
    return ax.text(x, y, text, ha=ha, va=va, fontsize=size, fontweight="bold",
                   fontstyle="italic" if italic else "normal", rotation=rotation,
                   color=color, clip_on=False)


def line(ax, p0, p1, dashed: bool = False, color=INK):
    return ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=color, lw=ps.DATA_LW,
                   ls=DASH if dashed else "-", solid_capstyle="butt", clip_on=False)[0]


def arrow(ax, p0, p1, color=INK, both: bool = False):
    """Arrow from p0 to p1 (cm), 1 pt shaft, small closed head."""
    style = "<|-|>" if both else "-|>"
    return ax.annotate("", xy=p1, xytext=p0, annotation_clip=False,
                       arrowprops=dict(arrowstyle=style, lw=ps.DATA_LW, color=color,
                                       shrinkA=0, shrinkB=0, mutation_scale=6))


def dashed_box(ax, x: float, y: float, w: float, h: float, color=INK):
    """Dashed rectangle with lower-left corner (x, y), for marking a region of a picture."""
    r = Rectangle((x, y), w, h, fill=False, ec=color, lw=ps.DATA_LW, ls=DASH, clip_on=False)
    ax.add_patch(r)
    return r


def dashed_circle(ax, cx: float, cy: float, radius: float, color=INK):
    c = Circle((cx, cy), radius, fill=False, ec=color, lw=ps.DATA_LW, ls=DASH, clip_on=False)
    ax.add_patch(c)
    return c


def dimension(ax, p0, p1, text: str, offset: float = 0.0, cap: float = 0.10, gap: float = 0.12,
              color=INK):
    """Distance annotation: a line from p0 to p1 with end caps and the text beside its
    middle. offset moves the whole dimension line sideways (cm, left of p0->p1 is +)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    n = np.hypot(*d)
    if n == 0:
        raise ValueError("dimension: the two end points are the same")
    u = d / n
    nrm = np.array([-u[1], u[0]])
    a, b = p0 + nrm * offset, p1 + nrm * offset
    line(ax, a, b, color=color)
    for p in (a, b):
        line(ax, p - nrm * cap / 2, p + nrm * cap / 2, color=color)
    mid = (a + b) / 2 + nrm * gap
    ang = math.degrees(math.atan2(u[1], u[0]))
    ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
    return label(ax, *mid, text, ha="center", va="bottom", rotation=ang, color=color)


def _text_cm(text: str, size: float = ps.ANNOT_PT) -> float:
    """Width of a bold label in cm, measured with the real font."""
    if ps._STATE["font"] is None:
        ps.apply()
    fig = plt.figure(figsize=(1, 1))
    t = fig.text(0, 0, text, fontsize=size, fontweight="bold")
    w = t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi * 2.54
    plt.close(fig)
    return w


def _nice_ticks(vmin, vmax, n=5):
    loc = mpl.ticker.MaxNLocator(n, steps=[1, 2, 2.5, 5, 10])
    return [t for t in loc.tick_values(vmin, vmax) if vmin - 1e-12 <= t <= vmax + 1e-12]


# ---------------------------------------------------------------- 1. colour bar

def _vmd_bgr(midpoint: float = 0.5) -> ListedColormap:
    """VMD's BGR colour scale (Graphics > Colors > Color Scale, method BGR): pure blue at
    the minimum, pure green at the midpoint, pure red at the maximum, linear in between."""
    t = np.linspace(0, 1, 257)                     # odd count: 0.5 is an exact entry
    lo = t < midpoint
    a = np.where(lo, t / midpoint, (t - midpoint) / (1 - midpoint))
    rgb = np.stack([np.where(lo, 0, a), np.where(lo, a, 1 - a), np.where(lo, 1 - a, 0)], axis=1)
    return ListedColormap(rgb, name="vmd_bgr")


def _vmd_white_centred(blue_first: bool, midpoint: float = 0.5) -> ListedColormap:
    """VMD's BWR (blue, white, red) or RWB (red, white, blue): pure end colours at the
    minimum and maximum, white at the midpoint, linear in RGB in between (so BWR is the
    ramp (a, a, 1) up to the midpoint and (1, 1-a, 1-a) after it)."""
    t = np.linspace(0, 1, 257)                     # odd count: 0.5 is an exact entry
    lo = t < midpoint
    a = np.where(lo, t / midpoint, (t - midpoint) / (1 - midpoint))
    one, ramp_up, ramp_down = np.ones_like(t), a, 1 - a
    if blue_first:      # blue -> white -> red
        rgb = np.stack([np.where(lo, ramp_up, one), np.where(lo, ramp_up, ramp_down),
                        np.where(lo, one, ramp_down)], axis=1)
    else:               # red -> white -> blue
        rgb = np.stack([np.where(lo, one, ramp_down), np.where(lo, ramp_up, ramp_down),
                        np.where(lo, ramp_up, one)], axis=1)
    return ListedColormap(rgb, name="vmd_bwr" if blue_first else "vmd_rwb")


VMD_BGR = _vmd_bgr()
VMD_BWR = _vmd_white_centred(True)
VMD_RWB = _vmd_white_centred(False)

# VMD colour scales (Graphics > Colors > Color Scale > Method) that the colour bar can
# draw by their VMD name; "vmd_" in front of the name is accepted too.
_VMD_SCALES = {
    "bgr": (VMD_BGR, _vmd_bgr),
    "bwr": (VMD_BWR, lambda m: _vmd_white_centred(True, m)),
    "rwb": (VMD_RWB, lambda m: _vmd_white_centred(False, m)),
}


def _cmap(cmap, midpoint: float = 0.5):
    """Colormap for colorbar(): a Colormap object, a VMD scale name (bgr, bwr, rwb; the
    VMD Midpoint slider is `midpoint`), or any matplotlib name (turbo, ...)."""
    if not (math.isfinite(midpoint) and 0 < midpoint < 1):
        raise ValueError(f"midpoint {midpoint} must be between 0 and 1 (VMD's slider range)")
    if isinstance(cmap, Colormap):
        if midpoint != 0.5:
            raise ValueError("midpoint only applies to the VMD scales 'bgr', 'bwr' and 'rwb'")
        return cmap
    key = str(cmap).lower()
    key = key[4:] if key.startswith("vmd_") else key
    if key in _VMD_SCALES:
        default, make = _VMD_SCALES[key]
        return default if midpoint == 0.5 else make(midpoint)
    if midpoint != 0.5:
        raise ValueError("midpoint only applies to the VMD scales 'bgr', 'bwr' and 'rwb'")
    return plt.get_cmap(cmap)


def colorbar(vmin: float, vmax: float, title: str, cmap="turbo", orientation: str = "vertical",
             length_cm: float = 6.0, thickness_cm: float = 0.22, ticks=None,
             decimals: int | None = None, bands: int | None = None, reverse: bool = False,
             extend: str = "neither", midpoint: float = 0.5):
    """Colour bar for a colour scale. The default "turbo" is the scale VMD 1.9.4 calls
    Turbo (Google's table, 256 entries). Give the same vmin / vmax as the Color Scale
    Data Range in VMD: the first value is the first colour, the last value the last
    colour, in between linear. It never follows the soft colour mode: a colour bar must
    stay identical to the picture it belongs to.

    cmap: "turbo" (default), the VMD scales "bwr" (blue-white-red, for ESP and other
    signed maps), "rwb" (red-white-blue) and "bgr", or any matplotlib colormap name or
    object. Name the scale like VMD's Method box; matplotlib's own "bwr" is the same ramp.
    midpoint: VMD's Midpoint slider (default 0.50), only for bgr / bwr / rwb; the middle
    colour sits there. VMD's Offset slider is not supported: keep it at 0.00 in VMD.

    Things to adjust (cm; all the text stays at the style's fixed sizes):
      length_cm, thickness_cm   size of the bar itself (long and thin: 6 x 0.22 by default)
      ticks      None = about 5 round values; an int n = n equal steps from vmin to vmax
                 (VMD's own bar uses 11); or an explicit list of values
      decimals   digits after the decimal point on the tick labels (0 = integers);
                 None = as short as the values allow
      bands      n flat colour bands (VMD's posterize); reverse=True swaps the ends
      extend     "min" / "max" / "both" adds an arrow-like end for out-of-range values
    The canvas is cut to the content (0.12 cm margin), so the part's size is the size of
    what is drawn. Tick labels that would touch each other are an error, not a surprise:
    use fewer ticks, fewer decimals or a longer bar."""
    if not (math.isfinite(vmin) and math.isfinite(vmax) and vmin < vmax):
        raise ValueError(f"vmin {vmin} must be smaller than vmax {vmax}")
    if orientation not in ("vertical", "horizontal"):
        raise ValueError("orientation must be 'vertical' or 'horizontal'")
    if extend not in ("neither", "min", "max", "both"):
        raise ValueError("extend must be neither, min, max or both")
    if not (1.0 <= length_cm <= 20.0):
        raise ValueError("length_cm must be between 1 and 20 cm")
    if not (0.05 <= thickness_cm <= 2.0):
        raise ValueError("thickness_cm must be between 0.05 and 2 cm")
    if decimals is not None and not (0 <= int(decimals) <= 6):
        raise ValueError("decimals must be between 0 and 6")
    base = _cmap(cmap, float(midpoint))
    if bands is not None:
        if bands < 2 or bands > 64:
            raise ValueError("bands must be between 2 and 64")
        base = ListedColormap(base(np.linspace(0, 1, bands)))
    if reverse:
        base = base.reversed()
    if ticks is None:
        tick_values = _nice_ticks(vmin, vmax)
    elif isinstance(ticks, (int, np.integer)) and not isinstance(ticks, bool):
        if not (2 <= ticks <= 30):
            raise ValueError("ticks as a number must be between 2 and 30")
        tick_values = list(np.linspace(vmin, vmax, int(ticks)))
    else:
        tick_values = [float(t) for t in ticks]
        if any(not (vmin - 1e-9 <= t <= vmax + 1e-9) for t in tick_values):
            raise ValueError("every tick must lie between vmin and vmax")
    formatter = None
    if decimals is not None:
        formatter = mpl.ticker.FuncFormatter(
            lambda v, _pos, d=int(decimals): f"{v:.{d}f}".replace("-", "\u2212"))

    def build(canvas_w, canvas_h, x0, y0):
        """x0, y0: lower-left corner of the bar on the canvas (cm)."""
        fig, _ = new_part(canvas_w, canvas_h, own_canvas=True)
        fig.delaxes(fig.axes[0])
        bw, bh = (thickness_cm, length_cm) if orientation == "vertical" else (length_cm, thickness_cm)
        cax = fig.add_axes((x0 / canvas_w, y0 / canvas_h, bw / canvas_w, bh / canvas_h))
        cax._pubstyle_colorbar = True
        cb = fig.colorbar(mpl.cm.ScalarMappable(Normalize(vmin, vmax), base), cax=cax,
                          orientation=orientation, extend=extend, ticks=tick_values,
                          format=formatter)
        cb.set_label(title, fontsize=ps.LABEL_PT)
        _, axis_lw, axis_color = ps.current_axis()          # same frame as the figures (axis style)
        cb.outline.set_linewidth(axis_lw)
        cb.outline.set_edgecolor(axis_color)
        cb.ax.tick_params(direction="out", width=axis_lw, length=ps.tick_lengths(axis_lw)[0], color=axis_color)
        cb.ax.minorticks_off()
        fig._pubstyle_part_name = "colorbar"
        return fig, cax

    # pass 1 on a roomy canvas to measure the real extent, pass 2 cuts the canvas to it
    big = 30.0
    fig, cax = build(big, big, 10.0, 10.0)
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    labels = [t for t in (cax.get_yticklabels() if orientation == "vertical" else cax.get_xticklabels())
              if t.get_text() and t.get_visible()]
    boxes = sorted((t.get_window_extent(r) for t in labels),
                   key=lambda b: b.y0 if orientation == "vertical" else b.x0)
    gap_px = 0.08 / 2.54 * fig.dpi                           # 0.08 cm of air between neighbours
    for b0, b1 in zip(boxes, boxes[1:]):
        touching = (b0.y1 + gap_px > b1.y0) if orientation == "vertical" else (b0.x1 + gap_px > b1.x0)
        if touching:
            plt.close(fig)
            raise ValueError("colorbar tick labels touch each other; use fewer ticks "
                             "(ticks=5), fewer decimals (decimals=0) or a longer bar (length_cm)")
    tb = fig.get_tightbbox(r)                                # inches
    x_lo, x_hi, y_lo, y_hi = (v * 2.54 for v in (tb.x0, tb.x1, tb.y0, tb.y1))
    plt.close(fig)
    margin = 0.12
    w = x_hi - x_lo + 2 * margin
    h = y_hi - y_lo + 2 * margin
    fig, _ = build(w, h, 10.0 - x_lo + margin, 10.0 - y_lo + margin)
    return fig


# ---------------------------------------------------------------- 1b. sign(lambda2)rho bar

# Default Color Scale Data Range of Tian Lu's VMD scripts in Multiwfn's examples folder:
# RDGfill.vmd / IRIfill.vmd use -0.04 to 0.02, IGM_inter.vmd / IGM_intra.vmd -0.05 to 0.05.
# Labels, bracket positions (fractions of the bar) and the bond arrow follow Lu's own
# legends: the IRI one (Chemistry-Methods 2021) and the IGMH one (sobereva.com/621).
_IRI_STYLE = {
    "range": (-0.04, 0.02),
    "spans": ((0.0, 0.45), (0.455, 0.775), (0.78, 1.0)),
    "labels": ("Notable attraction:\nH-bond, halogen bond...",
               "vdW\ninteraction",
               "Notable repulsion:\nsteric effect in\nring and cage..."),
    "bond": "Chemical bond",
}
_IGMH_STYLE = {
    "range": (-0.05, 0.05),
    "spans": ((0.01, 0.34), (0.37, 0.62), (0.65, 0.99)),
    "labels": ("Prominent attractive\nweak interaction\n(H-bond, halogen bond...),\nand purely ionic bond",
               "van der Waals\ninteraction",
               "Prominent repulsive\ninteraction (steric effect\nin ring and cage...)"),
    "bond": "Bond with\nnonnegligible\ncovalency",
}
NCI_STYLES = {"iri": _IRI_STYLE, "nci": dict(_IRI_STYLE, bond=None), "rdg": dict(_IRI_STYLE, bond=None),
              "igmh": _IGMH_STYLE, "igm": _IGMH_STYLE}
NCI_PRESETS = {k: (*v["range"], v["bond"] is not None) for k, v in NCI_STYLES.items()}
# Colours of the three braces, after Lu's legends (blue, green, dark red).
NCI_BRACE_COLORS = ("#4A72C4", "#3A9A3A", "#A33A4A")


def _brace(ax, x0: float, x1: float, y: float, depth: float, color):
    """Curly brace opening upward (towards a bar above it), tip pointing down at the
    middle; y is the top of the brace, depth its height (cm)."""
    from matplotlib.path import Path as MPath
    from matplotlib.patches import PathPatch
    xm, d = (x0 + x1) / 2, depth
    q = min(d * 0.5, (x1 - x0) / 4)
    verts = [(x0, y), (x0, y - d / 2), (x0 + q, y - d / 2), (x0 + q, y - d / 2),
             (xm - q, y - d / 2), (xm - q, y - d / 2), (xm, y - d / 2), (xm, y - d),
             (xm, y - d / 2), (xm + q, y - d / 2), (xm + q, y - d / 2),
             (x1 - q, y - d / 2), (x1 - q, y - d / 2), (x1, y - d / 2), (x1, y)]
    codes = [MPath.MOVETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO,
             MPath.LINETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3,
             MPath.CURVE3, MPath.CURVE3, MPath.LINETO,
             MPath.LINETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3]
    ax.add_patch(PathPatch(MPath(verts, codes), fill=False, ec=color, lw=ps.DATA_LW,
                           capstyle="round", clip_on=False))


def nci_colorbar(method: str = "iri", vmin: float | None = None, vmax: float | None = None,
                 unit: str = "a.u.", labels="default", spans=None, boundaries=None,
                 bond: bool | None = None, bond_label: str | None = None, header: bool = True,
                 brace_colors=NCI_BRACE_COLORS, length_cm: float = 9.0,
                 thickness_cm: float = 0.4, decimals: int | None = None):
    """Horizontal BGR bar for sign(lambda2)rho-coloured isosurfaces (IRI, NCI/RDG, IGM,
    IGMH), drawn after Tian Lu's legends: the rho / lambda2 rows with the two arrows
    above the bar, end values beside it, coloured braces with the kind of interaction
    below it, and a dashed arrow for rho >> 0 (bonds) beyond the blue end.

      method       "iri", "nci"/"rdg" (-0.04 .. 0.02, IRI wording) or "igmh"/"igm"
                   (-0.05 .. 0.05, IGMH wording): ranges of the VMD scripts in Multiwfn
      vmin, vmax   override the range; they must equal VMD's Color Scale Data Range
      unit         written after both end values ("" for none)
      labels       "default" = Lu's wording for the method; three texts (blue, green,
                   red part, "\\n" breaks a line); None = no braces
      spans        three (start, end) fractions of the bar under the braces; or give
      boundaries   (b1, b2) in a.u. for three touching braces. Qualitative, not thresholds
      bond         dashed arrow for rho >> 0; default on for IRI and IGMH, off for NCI
      bond_label   text under it (default: Lu's wording for the method)
      header       the rho > 0 / lambda2 < 0 ... rows and arrows above the bar
    The colours never follow the soft mode. Texts that would run into each other are
    an error: use a longer bar, shorter labels or more line breaks."""
    key = str(method).lower()
    if key not in NCI_STYLES:
        raise ValueError(f"method must be one of {sorted(NCI_STYLES)}")
    st = NCI_STYLES[key]
    vmin = st["range"][0] if vmin is None else float(vmin)
    vmax = st["range"][1] if vmax is None else float(vmax)
    bond = (st["bond"] is not None) if bond is None else bool(bond)
    bond_label = bond_label or st["bond"] or _IRI_STYLE["bond"]
    if not (math.isfinite(vmin) and math.isfinite(vmax) and vmin < vmax):
        raise ValueError(f"vmin {vmin} must be smaller than vmax {vmax}")
    if not (4.0 <= length_cm <= 20.0):
        raise ValueError("length_cm must be between 4 and 20 cm")
    if not (0.1 <= thickness_cm <= 1.5):
        raise ValueError("thickness_cm must be between 0.1 and 1.5 cm")
    if isinstance(labels, str):
        if labels != "default":
            raise ValueError('labels must be "default", three texts or None')
        labels = st["labels"]
    if labels is not None and len(labels) != 3:
        raise ValueError("labels needs three texts: attraction, vdW, repulsion")
    if boundaries is not None:
        b1, b2 = (float(b) for b in boundaries)
        if not (vmin < b1 < b2 < vmax):
            raise ValueError(f"boundaries must satisfy vmin < b1 < b2 < vmax, got {boundaries}")
        f1, f2 = (b1 - vmin) / (vmax - vmin), (b2 - vmin) / (vmax - vmin)
        spans = ((0.0, f1), (f1, f2), (f2, 1.0))
    spans = [tuple(map(float, s)) for s in (spans or st["spans"])]
    if len(spans) != 3 or any(not (0 <= a < b <= 1) for a, b in spans) \
            or any(spans[i][1] > spans[i + 1][0] for i in range(2)):
        raise ValueError("spans must be three ordered, non-overlapping (start, end) "
                         "fractions between 0 and 1")

    def fmt(v):
        txt = f"{v:.{int(decimals)}f}" if decimals is not None else f"{v:g}"
        txt = ("+" if v > 0 else "") + txt.replace("-", "−")
        return f"{txt} {unit}" if unit else txt

    L, T, gap = length_cm, thickness_cm, 0.12
    row = 0.34                                                # one line of 6 pt text plus air, cm

    def build(canvas_w, canvas_h, x0, y0):
        """Draw with the bar's lower-left corner at (x0, y0) cm; returns fig and the
        list of text artists that must not touch each other."""
        fig, ax = new_part(canvas_w, canvas_h)
        fig._pubstyle_part_name = "nci_colorbar"
        ax.imshow(np.linspace(0, 1, 512)[None, :], cmap=VMD_BGR, aspect="auto",
                  extent=(x0, x0 + L, y0, y0 + T), interpolation="bilinear", zorder=1)
        ax.add_patch(Rectangle((x0, y0), L, T, fill=False, ec=INK, lw=ps.DATA_LW, zorder=2,
                               clip_on=False))
        ym = y0 + T / 2
        texts = [label(ax, x0 - gap, ym, fmt(vmin), ha="right"),
                 label(ax, x0 + L + gap, ym, fmt(vmax), ha="left")]
        if header:
            y_lam = y0 + T + 0.12
            y_rho = y_lam + row
            xc = x0 + L / 2
            for x, rho, lam in ((x0, r"$\rho$ > 0", r"$\lambda_2$ < 0"),
                                (xc, r"$\rho \approx$ 0", r"$\lambda_2 \approx$ 0"),
                                (x0 + L, r"$\rho$ > 0", r"$\lambda_2$ > 0")):
                texts.append(label(ax, x, y_rho, rho, ha="center", va="bottom"))
                texts.append(label(ax, x, y_lam, lam, ha="center", va="bottom"))
            ya = y_lam + 0.11
            half = max(_text_cm(r"$\lambda_2 \approx$ 0"), _text_cm(r"$\rho \approx$ 0")) / 2 + 0.15
            end = max(_text_cm(r"$\lambda_2$ < 0"), _text_cm(r"$\rho$ > 0")) / 2 + 0.15
            arrow(ax, (xc - half, ya), (x0 + end, ya))
            arrow(ax, (xc + half, ya), (x0 + L - end, ya))
            for xa, xb, word in ((x0 + end, xc - half, "decreases"), (xc + half, x0 + L - end, "increases")):
                texts.append(label(ax, (xa + xb) / 2, ya + 0.07, r"sign($\lambda_2$)$\rho$ " + word,
                                   ha="center", va="bottom"))
        bottom = []
        if bond:
            yb = y0 - 0.32
            x_end = x0 - gap - max(1.3, max(_text_cm(s) for s in bond_label.split("\n")) * 0.9)
            line(ax, (x0 - gap, yb), (x_end + 0.16, yb), dashed=True, color=NCI_BRACE_COLORS[0])
            arrow(ax, (x_end + 0.17, yb), (x_end, yb), color=NCI_BRACE_COLORS[0])
            xm = (x0 - gap + x_end) / 2
            # "much greater than" built from two ">" of the style font: Arial has no U+226B,
            # and mathtext's \gg falls back to Computer Modern (thin, and its PDF text maps
            # to the wrong character, so Inkscape garbles the label on import).
            texts.append(label(ax, xm, yb + 0.07, r"$\rho$ $>\!\!\!\!>$ 0", ha="center", va="bottom"))
            bottom.append(label(ax, xm, yb - 0.1, bond_label, ha="center", va="top"))
        if labels:
            yt = y0 - 0.08
            for (fa, fb), text, col in zip(spans, labels, brace_colors):
                xa, xb = x0 + fa * L + 0.03, x0 + fb * L - 0.03
                _brace(ax, xa, xb, yt, 0.26, col)
                bottom.append(label(ax, (xa + xb) / 2, yt - 0.34, text, ha="center", va="top"))
        return fig, texts + bottom

    def check(fig, texts):
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        pad = 0.03 / 2.54 * fig.dpi
        boxes = [t.get_window_extent(r) for t in texts]
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a.x0 < b.x1 + pad and b.x0 < a.x1 + pad and a.y0 < b.y1 + pad and b.y0 < a.y1 + pad:
                    plt.close(fig)
                    raise ValueError(f"nci_colorbar texts run into each other ({texts[i].get_text()!r} "
                                     f"and {texts[j].get_text()!r}); use a longer bar (length_cm), "
                                     "shorter labels or more line breaks (\\n)")

    big = 30.0
    fig, texts = build(big, big, 10.0, 15.0)
    check(fig, texts)
    r = fig.canvas.get_renderer()
    ax = fig.axes[0]
    from matplotlib.transforms import Bbox
    parts = [a.get_window_extent(r) for a in ax.texts + ax.patches + ax.lines + ax.images]
    ann = [c for c in ax.get_children() if type(c).__name__ == "Annotation"]
    parts += [c.arrow_patch.get_window_extent(r) for c in ann if c.arrow_patch is not None]
    tb = Bbox.union(parts)
    x_lo, x_hi, y_lo, y_hi = (v / fig.dpi * 2.54 for v in (tb.x0, tb.x1, tb.y0, tb.y1))
    plt.close(fig)
    m = 0.12
    fig, _ = build(x_hi - x_lo + 2 * m, y_hi - y_lo + 2 * m, 10.0 - x_lo + m, 15.0 - y_lo + m)
    return fig


# ---------------------------------------------------------------- 2. isosurface legend

def _fmt_level(v: float) -> str:
    s = f"{abs(v):g}"
    return ("+" if v > 0 else "−" if v < 0 else "") + s


def isosurface_legend(levels, unit: str = "", title: str | None = None,
                      orientation: str = "horizontal"):
    """Swatches with isovalues. levels = [(0.002, "#A8322A"), (-0.002, "#2D4F8F")] or just
    [0.002, -0.002] (then the sign colours SIGN_COLORS are used). unit e.g.
    r"e $\\rm\\AA^{-3}$"; title e.g. "Isovalue". Colours follow the colour mode."""
    items = []
    for lv in levels:
        v, c = (lv if isinstance(lv, (tuple, list)) else (lv, None))
        if not math.isfinite(v):
            raise ValueError(f"isovalue {v!r} is not a finite number")
        items.append((v, c or SIGN_COLORS["+" if v > 0 else "-"]))
    if not items:
        raise ValueError("levels is empty")
    txt = [(_fmt_level(v) + (f" {unit}" if unit else "")) for v, _ in items]
    sw, pad, row = 0.32, 0.12, 0.5
    width_txt = max(_text_cm(s) for s in txt) + 0.05
    if orientation == "horizontal":
        w = 0.1 + len(items) * (sw + pad + width_txt + 0.25) - 0.15
        h = row + (0.45 if title else 0.1)
    else:
        w = 0.1 + sw + pad + width_txt + 0.1
        h = len(items) * row + (0.45 if title else 0.1)
    fig, ax = new_part(w, h)
    y_top = h - (0.45 if title else 0.05)
    if title:
        label(ax, 0.1, h - 0.2, title)
    for i, ((v, c), s) in enumerate(zip(items, txt)):
        if orientation == "horizontal":
            x, y = 0.1 + i * (sw + pad + width_txt + 0.2), y_top - row / 2
        else:
            x, y = 0.1, y_top - row / 2 - i * row
        ax.add_patch(FancyBboxPatch((x, y - sw / 2), sw, sw, boxstyle="round,pad=0,rounding_size=0.06",
                                    fc=ps.tone(c), ec=INK, lw=ps.DATA_LW, clip_on=False))
        label(ax, x + sw + pad, y, s)
    return fig


# ---------------------------------------------------------------- 3. element legend

# Covalent radii (Angstrom, Cordero 2008). Only the *relative* size matters: they scale
# the legend balls (radii="covalent"), like the atom sizes of a structure picture.
COVALENT_RADII = {
    "H": 0.31, "Li": 1.28, "Be": 0.96, "B": 0.84, "C": 0.76, "N": 0.71, "O": 0.66, "F": 0.57,
    "Na": 1.66, "Mg": 1.41, "Al": 1.21, "Si": 1.11, "P": 1.07, "S": 1.05, "Cl": 1.02,
    "K": 2.03, "Ca": 1.76, "Ti": 1.60, "Mn": 1.39, "Fe": 1.32, "Co": 1.26, "Ni": 1.24,
    "Cu": 1.32, "Zn": 1.22, "Ga": 1.22, "Ge": 1.20, "As": 1.19, "Se": 1.20, "Br": 1.20,
    "Zr": 1.75, "Nb": 1.64, "Sn": 1.39, "Sb": 1.39, "I": 1.39, "La": 2.07, "Ta": 1.70, "W": 1.62,
}
LEGEND_STYLES = ("flat", "ball")
LEGEND_LABELS = ("right", "below")
BALL_R_CM = 0.15          # radius of every dot when radii is not given
BALL_CM_PER_ANG = 0.16    # radii="covalent": radius in cm per Angstrom of covalent radius
BALL_R_RANGE = (0.07, 0.30)


def _mix(color, other, t: float) -> tuple:
    """Colour `t` of the way from `color` to `other` (sRGB), as an rgb tuple."""
    a, b = np.array(mpl.colors.to_rgb(color)), np.array(mpl.colors.to_rgb(other))
    return tuple(a + (b - a) * t)


def _ball(ax, x: float, y: float, r: float, color, steps: int = 28):
    """A shaded ball made of vector circles: dark rim, the given colour in the middle,
    a soft white highlight towards the upper left. No raster image, so it stays sharp
    and every circle can be recoloured in an editor."""
    rim = _mix(color, "black", 0.35)
    ax.add_patch(Circle((x, y), r, fc=rim, ec="none", lw=0, clip_on=False))
    for i in range(1, steps + 1):
        s = i / steps
        c = _mix(rim, color, s / 0.40) if s < 0.40 else _mix(color, "white", 0.85 * (s - 0.40) / 0.60)
        rad = r * (1 - 0.90 * s)
        ax.add_patch(Circle((x - 0.30 * r * s, y + 0.34 * r * s), rad, fc=c, ec="none", lw=0,
                            clip_on=False))


def _legend_radii(names, radii, scale: float) -> list:
    if radii is None:
        out = [BALL_R_CM] * len(names)
    elif isinstance(radii, str):
        if radii != "covalent":
            raise ValueError("radii must be None, 'covalent' or a dict {element: radius in cm}")
        missing = [n for n in names if n not in COVALENT_RADII]
        if missing:
            raise ValueError(f"no covalent radius for {missing}; give radii={{'{missing[0]}': 0.15, ...}} "
                             "(radius in cm) for those elements")
        lo, hi = BALL_R_RANGE
        out = [min(max(BALL_CM_PER_ANG * COVALENT_RADII[n], lo), hi) for n in names]
    elif isinstance(radii, dict):
        missing = [n for n in names if n not in radii]
        if missing:
            raise ValueError(f"radii has no entry for {missing}")
        out = [float(radii[n]) for n in names]
    else:
        raise ValueError("radii must be None, 'covalent' or a dict {element: radius in cm}")
    out = [r * scale for r in out]
    if not all(0.03 <= r <= 0.6 for r in out):
        raise ValueError("a legend ball radius is outside 0.03 to 0.6 cm; radii are in cm "
                         "(not Angstrom), scale shrinks or enlarges them all")
    return out


def element_legend(elements, reg=None, colors: dict | None = None, orientation: str = "horizontal",
                   ncols: int | None = None, style: str = "flat", radii=None,
                   labels: str = "right", scale: float = 1.0):
    """Coloured dots with element symbols. Colours come from the project's colour
    registry (the same as in the curves) unless given in `colors`, e.g. to match the
    atom colours of the picture: colors={"Li": "#7B3FA0"} (exact hex, not softened).

    style   "flat" (default) plain dots; "ball" shaded balls with a highlight, like the
            atoms of a VESTA / VMD picture.
    radii   None = all dots the same size; "covalent" = sized by covalent radius (Li large,
            H small, like the atoms in the picture); or {element: radius in cm}.
    labels  "right" (default) symbol beside the dot; "below" symbol centred under it,
            the dots sit on one line (the look of the legend in many papers).
    scale   multiplies every radius (0.3 to 3).

    A legend as in a paper:  element_legend(["O", "C", "H", "Li", "S", "P"],
        colors=VESTA_COLORS, style="ball", radii="covalent", labels="below")"""
    names = [ps.element_symbol(e) for e in elements]
    if not names:
        raise ValueError("elements is empty")
    if len(set(names)) != len(names):
        raise ValueError(f"elements has duplicates: {names}")
    if style not in LEGEND_STYLES:
        raise ValueError(f"style must be one of {LEGEND_STYLES}")
    if labels not in LEGEND_LABELS:
        raise ValueError(f"labels must be one of {LEGEND_LABELS}")
    if not 0.3 <= scale <= 3:
        raise ValueError("scale must be between 0.3 and 3")
    if colors is None:
        reg = reg or ps.ColorRegistry()
    cols = [(colors or {}).get(n) or reg.color(n) for n in names]
    if orientation not in ("horizontal", "vertical"):
        raise ValueError("orientation must be 'horizontal' or 'vertical'")
    ncols = ncols or (len(names) if orientation == "horizontal" else 1)
    nrows = math.ceil(len(names) / ncols)
    rs = _legend_radii(names, radii, scale)
    rmax = max(rs)
    tw = max(_text_cm(n) for n in names)
    if labels == "right":
        dx, dy = 2 * rmax + 0.12 + tw + 0.3, max(0.5, 2 * rmax + 0.1)
        fig, ax = new_part(0.15 + ncols * dx - 0.2, nrows * dy + 0.1)
    else:
        dx, dy = max(2 * rmax, tw) + 0.3, 2 * rmax + 0.45
        fig, ax = new_part(0.15 + ncols * dx - 0.3 + 0.15, nrows * dy + 0.1)
    for i, (n, c, r) in enumerate(zip(names, cols, rs)):
        row, col = divmod(i, ncols)
        top = nrows * dy + 0.05 - row * dy
        if labels == "right":
            x, y = 0.15 + rmax + col * dx, top - dy / 2
            label(ax, x + rmax + 0.12, y, n)
        else:
            x, y = 0.15 + (dx - 0.3) / 2 + col * dx, top - 0.05 - rmax
            label(ax, x, y - rmax - 0.08, n, ha="center", va="top")
        if style == "ball":
            _ball(ax, x, y, r, c)
        else:
            ax.add_patch(Circle((x, y), r, fc=c, ec=INK, lw=ps.DATA_LW, clip_on=False))
    return fig


# ---------------------------------------------------------------- 4. axes triad and scale bar

def _rotation3(rotation):
    if rotation is None:
        return np.eye(3)
    m = np.asarray(rotation, float)
    if m.shape == (4, 4):
        m = m[:3, :3]
    if m.shape != (3, 3):
        raise ValueError("rotation must be 3x3 or the 4x4 matrix from VMD "
                         "(molinfo top get rotate_matrix)")
    if not np.allclose(m @ m.T, np.eye(3), atol=1e-3):
        raise ValueError("rotation is not a pure rotation (rows must be orthonormal)")
    return m


def axes_triad(rotation=None, labels=("x", "y", "z"), length_cm: float = 1.0,
               vectors=None):
    """Three arrows for the viewing direction. rotation: 3x3 or VMD's 4x4 rotate_matrix
    (screen = R @ v, x right, y up, z toward the viewer); default is the straight view.
    vectors: the three axes as Cartesian vectors (rows), e.g. the lattice vectors for
    a, b, c of a non-orthogonal cell; default x, y, z. Axes pointing at the viewer are
    drawn short, as they are in the picture."""
    R = _rotation3(rotation)
    V = np.eye(3) if vectors is None else np.asarray(vectors, float)
    if V.shape != (3, 3) or abs(np.linalg.det(V)) < 1e-9:
        raise ValueError("vectors must be three independent 3-vectors (one per row)")
    V = V / np.linalg.norm(V, axis=1)[:, None]
    if len(labels) != 3:
        raise ValueError("labels needs three entries")
    screen = (R @ V.T).T                       # (3, 3): x, y, depth per axis
    pad = 0.45
    size = 2 * (length_cm + pad)
    fig, ax = new_part(size, size)
    c = np.array([size / 2, size / 2])
    for i in np.argsort(screen[:, 2]):         # far first, near last
        d = screen[i, :2] * length_cm
        n = np.hypot(*d)
        tip = c + d
        if n < 0.12:                           # (almost) along the view axis: a dot
            ax.add_patch(Circle(c, 0.05, fc=INK, ec=INK, lw=ps.DATA_LW, clip_on=False))
            dirn = np.array([0.7, 0.7])
        else:
            arrow(ax, c, tip)
            dirn = d / n
        label(ax, *(tip + dirn * 0.22), labels[i], ha="center", va="center", italic=True)
    return fig


def scale_bar(length: float, unit: str, cm_per_unit: float):
    """Bar of `length` (in `unit`, e.g. 5 and "Å") for a picture in which one unit is
    cm_per_unit cm long on the final page: measure a known distance (a cell edge) in
    the placed picture and divide. The part is exactly that long."""
    if not (length > 0 and cm_per_unit > 0 and math.isfinite(length * cm_per_unit)):
        raise ValueError("length and cm_per_unit must be positive numbers")
    bar = length * cm_per_unit
    if bar > 25:
        raise ValueError(f"the bar would be {bar:.1f} cm long; check cm_per_unit")
    txt = f"{length:g} {unit}"
    w = max(bar + 0.3, len(txt) * 0.2 + 0.3)
    fig, ax = new_part(w, 0.85)
    x0 = (w - bar) / 2
    line(ax, (x0, 0.22), (x0 + bar, 0.22))
    for x in (x0, x0 + bar):
        line(ax, (x, 0.12), (x, 0.32))
    label(ax, w / 2, 0.55, txt, ha="center", va="center")
    fig._pubstyle_bar_cm = bar
    return fig


# ---------------------------------------------------------------- 5. region strips

def region_strip(regions, total_cm: float = 7.0, height_cm: float = 0.55,
                 axis_label: str | None = None, boundary_extra_cm: float = 0.0):
    """Strips side by side with a dashed line at every boundary, for crystal | glass
    interfaces and layered models. regions = [("Crystal", 15.0), ("Glass", 15.0)]
    (name, length in any unit, only the ratios matter); a third item is the grey level
    (0 black .. 1 white). boundary_extra_cm lets the dashed lines reach beyond the strip
    so they can run through a picture or a plot placed above or below. axis_label, if
    given, adds a double arrow underneath with that text, e.g. r"$\\zeta$ (Å)"."""
    if not regions:
        raise ValueError("regions is empty")
    lens = [float(r[1]) for r in regions]
    if min(lens) <= 0:
        raise ValueError("every region needs a positive length")
    greys = [r[2] if len(r) > 2 else (0.93 if i % 2 == 0 else 0.82) for i, r in enumerate(regions)]
    ex = boundary_extra_cm
    below = 0.55 if axis_label else 0.0
    w, h = total_cm + 0.2, height_cm + 2 * ex + 0.1 + below
    fig, ax = new_part(w, h)
    y0 = below + ex + 0.05
    x = 0.1
    xs = [x]
    for (name, *_), ln, g in zip(regions, lens, greys):
        wd = total_cm * ln / sum(lens)
        ax.add_patch(Rectangle((x, y0), wd, height_cm, fc=str(g), ec=INK, lw=ps.DATA_LW, clip_on=False))
        label(ax, x + wd / 2, y0 + height_cm / 2, name, ha="center", va="center")
        x += wd
        xs.append(x)
    for xb in xs[1:-1]:
        line(ax, (xb, y0 - ex), (xb, y0 + height_cm + ex), dashed=True)
    if axis_label:
        arrow(ax, (0.1, 0.2), (0.1 + total_cm, 0.2), both=True)
        label(ax, w / 2, 0.42, axis_label, ha="center", va="center")
    return fig


# ---------------------------------------------------------------- 6. energy level diagram

def level_diagram(columns, ylabel: str = "Energy (eV)", links=(), reg=None):
    """Energy levels, one column per system. columns = [{"name": "Host", "levels":
    [(-6.1, "HOMO"), (-2.3, "LUMO")], "color": key}, ...]; the colour key goes through
    the colour registry (group "series"), default dark grey. links = [(col_a, level_i,
    col_b, level_j), ...] draws dashed lines between levels (indices from 0). It is an
    ordinary framed figure, so the usual checks apply."""
    if not columns:
        raise ValueError("columns is empty")
    reg = reg or ps.ColorRegistry()
    fig, ax = ps.new_figure("standard")
    n = len(columns)
    allv = [lv[0] for c in columns for lv in c["levels"]]
    if not allv:
        raise ValueError("no levels given")
    half = 0.28
    pos = {}
    for i, col in enumerate(columns):
        colour = reg.color(col["color"], "series") if col.get("color") else INK
        for j, (e, name) in enumerate(col["levels"]):
            ax.plot([i + 1 - half, i + 1 + half], [e, e], color=colour, lw=ps.DATA_LW,
                    solid_capstyle="butt")
            pos[(i, j)] = (i + 1, e)
            if name:
                ps.label_point(ax, i + 1 + half, e, name)
    for a, i, b, j in links:
        (xa, ea), (xb, eb) = pos[(a, i)], pos[(b, j)]
        ax.plot([xa + half, xb - half], [ea, eb], color="0.45", lw=ps.DATA_LW, ls=DASH, zorder=0.5)
    span = max(allv) - min(allv) or 1.0
    ax.set_xlim(0.4, n + 0.9)
    ax.set_ylim(min(allv) - 0.15 * span, max(allv) + 0.15 * span)
    ax.set_xticks(range(1, n + 1), [c["name"] for c in columns])
    ax.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    ax.yaxis.set_major_locator(mpl.ticker.MaxNLocator(6, steps=[1, 2, 2.5, 5, 10]))
    ax.set_ylabel(ylabel)
    return fig


# ---------------------------------------------------------------- 7. zoom inset

def add_inset(ax, region, rect, xlabel: str | None = None, ylabel: str | None = None):
    """Zoom inset in an ordinary figure. region = (x0, x1, y0, y1) in data units of ax;
    rect = (x, y, w, h) of the inset as fractions of ax. Draws a dashed box around the
    region and connector lines, and returns the inset axes: plot the same data into it.
    Put it where the curves leave room (the checker reports covered data)."""
    x0, x1, y0, y1 = region
    if not (x0 < x1 and y0 < y1):
        raise ValueError("region must be (x0, x1, y0, y1) with x0 < x1 and y0 < y1")
    if not (0 <= rect[0] and 0 <= rect[1] and rect[0] + rect[2] <= 1 and rect[1] + rect[3] <= 1):
        raise ValueError("rect must lie inside the axes (fractions 0..1)")
    iax = ax.inset_axes(rect)
    iax.set_xlim(x0, x1)
    iax.set_ylim(y0, y1)
    iax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(3))
    iax.yaxis.set_major_locator(mpl.ticker.MaxNLocator(3))
    iax.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    iax.yaxis.set_minor_locator(mpl.ticker.NullLocator())
    if xlabel:
        iax.set_xlabel(xlabel)
    if ylabel:
        iax.set_ylabel(ylabel)
    patch, conns = ax.indicate_inset_zoom(iax, edgecolor="0.45", alpha=1.0)
    for a in [patch, *conns]:
        a.set_linewidth(ps.DATA_LW)
        a.set_linestyle(DASH)
    return iax
