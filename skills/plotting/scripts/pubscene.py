"""Schematics of interfaces and electrodes for the `plotting` skill: cathode particles,
electrolyte, carbon, interphase layers, ions, electrons and their paths.

    import pubscene as sc

    s = sc.Scene(8.0, 6.0, "LPSC")                      # canvas in cm, filled with electrolyte
    ncm = s.particle(2.3, 3.0, 1.9, "NCM", layers=20)   # layered-oxide particle
    s.interphase(ncm, 0.22, span=(-60, 60))             # CEI on part of its surface
    s.carbon([(3.9, 4.9), (5.6, 5.3)], touch=ncm)       # chain of carbon spheres
    s.path([(7.2, 1.6), (5.5, 2.2), (3.0, 2.8)], "ion")
    s.label(6.4, 0.5, r"Li$_{\\rm 6}$PS$_{\\rm 5}$Cl")
    return s.fig

A schematic is an idea, not data: draw only what the text claims, name every part once, and
keep the same colour for the same material in every schematic of a paper. Everything is
vector except the soft shading. Units are cm on the page; text 6 pt, lines 1 pt.
"""
from __future__ import annotations

import math

import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path as MPath

import pubparts as pp
import pubstyle as ps

SCENE_VERSION = "1.0.0"

# material -> palette colour (index of ps.CATEGORICAL) and how much of it a filled area keeps
MATERIALS = {
    "NCM": (0, 0.62), "LCO": (0, 0.62), "LNO": (0, 0.62), "cathode": (0, 0.62),
    "LPSC": (5, 0.42), "sulfide": (5, 0.42), "electrolyte": (5, 0.42),
    "halide": (2, 0.30), "oxide": (4, 0.32), "glass": (4, 0.22),
    "Li": (4, 0.40), "Li metal": (4, 0.40),
    "CEI": (1, 0.55), "SEI": (3, 0.55), "coating": (2, 0.55),
}
CARBON = "#4A4A4F"
ION, ELECTRON = 2, 1              # palette colours of Li+ and e-


def _color(what, keep=None):
    """(base colour, filled-area colour) of a material name or a colour of your own."""
    if what in MATERIALS:
        i, k = MATERIALS[what]
        base = ps.tone(ps.CATEGORICAL[i])
    else:
        base, k = ps.mpl.colors.to_hex(what), 0.6
    return base, ps.lighten(base, keep if keep is not None else k)


def _smooth(points, n: int = 40, closed: bool = False) -> np.ndarray:
    """Smooth curve through the given points (centripetal Catmull-Rom)."""
    P = np.asarray(points, float)
    if len(P) < 3 and not closed:
        return np.linspace(P[0], P[-1], n)
    P = np.vstack([P[-1], P, P[0], P[1]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for p0, p1, p2, p3 in zip(P, P[1:], P[2:], P[3:]):
        t = np.concatenate([[0], np.cumsum([max(np.linalg.norm(b - a), 1e-6) ** 0.5
                                            for a, b in ((p0, p1), (p1, p2), (p2, p3))])])
        u = np.linspace(t[1], t[2], n, endpoint=False)[:, None]
        a1 = (t[1] - u) / (t[1] - t[0]) * p0 + (u - t[0]) / (t[1] - t[0]) * p1
        a2 = (t[2] - u) / (t[2] - t[1]) * p1 + (u - t[1]) / (t[2] - t[1]) * p2
        a3 = (t[3] - u) / (t[3] - t[2]) * p2 + (u - t[2]) / (t[3] - t[2]) * p3
        b1 = (t[2] - u) / (t[2] - t[0]) * a1 + (u - t[0]) / (t[2] - t[0]) * a2
        b2 = (t[3] - u) / (t[3] - t[1]) * a2 + (u - t[1]) / (t[3] - t[1]) * a3
        out.append((t[2] - u) / (t[2] - t[1]) * b1 + (u - t[1]) / (t[2] - t[1]) * b2)
    return np.vstack(out + ([] if closed else [P[-2][None]]))


class Shape:
    """A closed outline on the scene. at(angle) = point on it, seen from its centre."""

    def __init__(self, outline, centre, color):
        self.outline, self.centre, self.color = np.asarray(outline, float), np.asarray(centre, float), color

    def at(self, angle: float, out: float = 0.0) -> tuple[float, float]:
        """Point on the surface at `angle` degrees (0 = right, 90 = up), `out` cm outside it."""
        d = self.outline - self.centre
        k = int(np.argmin(np.abs(np.angle(np.exp(1j * (np.arctan2(d[:, 1], d[:, 0]) - math.radians(angle)))))))
        r = np.linalg.norm(d[k])
        return tuple(self.centre + d[k] * (r + out) / r)

    def offset(self, dist: float) -> np.ndarray:
        """The outline moved outwards by dist cm along its normals."""
        p = self.outline
        t = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
        n = np.stack([t[:, 1], -t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)
        return p + n * dist


class Scene:
    """Canvas of width x height cm; parts are drawn in the order they are added."""

    def __init__(self, width: float, height: float, background: str | None = None):
        self.fig, self.ax = pp.new_part(width, height)
        self.w, self.h, self._z = width, height, 1.0
        if background:
            self.region(0, 0, width, height, background, edge=False)

    # ---- low level
    def _next(self) -> float:
        self._z += 0.05
        return self._z

    def _fill(self, outline, base, area, radial=None, edge=True, z=None, edge_color=None):
        """Outline filled with a soft gradient (raster, clipped to the vector outline)."""
        outline = np.asarray(outline, float)
        z = z or self._next()
        path = MPath(np.vstack([outline, outline[:1]]), closed=True)
        (x0, y0), (x1, y1) = np.clip(outline.min(0), -1, [self.w + 1, self.h + 1]), \
            np.clip(outline.max(0), -1, [self.w + 1, self.h + 1])
        nx, ny = max(8, int((x1 - x0) * 40)), max(8, int((y1 - y0) * 40))
        X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
        if radial is not None:                         # light from the upper left, darker at the rim
            c, r = radial
            t = np.hypot(X - (c[0] - 0.28 * r), Y - (c[1] + 0.32 * r)) / (1.35 * r)
        else:
            t = (Y.max() - Y) / max(np.ptp(Y), 1e-6) * 0.8
        t = np.clip(t, 0, 1)[..., None] ** 1.4
        light, dark = np.array(pp._mix(area, "white", 0.55)), np.array(pp._mix(area, base, 0.22))
        im = self.ax.imshow(light + (dark - light) * t, extent=(x0, x1, y0, y1), origin="lower",
                            aspect="auto", interpolation="bilinear", zorder=z)
        im.set_clip_path(PathPatch(path, transform=self.ax.transData))
        self.ax.set_xlim(0, self.w)
        self.ax.set_ylim(0, self.h)
        if edge:
            self.ax.add_patch(PathPatch(path, fc="none", ec=edge_color or pp._mix(base, "black", 0.15),
                                        lw=ps.DATA_LW, zorder=z + 0.02))
        return PathPatch(path, transform=self.ax.transData, fc="none", ec="none")

    # ---- materials
    def region(self, x0, y0, x1, y1, material, edge: bool = True) -> Shape:
        """Rectangle of a material: electrolyte, current collector, Li metal ..."""
        base, area = _color(material)
        out = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
        self._fill(out, base, area, edge=edge)
        dense = np.vstack([np.linspace(a, b, 40, endpoint=False) for a, b in zip(out, np.roll(out, -1, axis=0))])
        return Shape(dense, ((x0 + x1) / 2, (y0 + y1) / 2), base)

    def particle(self, x, y, radius, material="NCM", layers: float | None = None, grains: int = 0,
                 roughness: float = 0.05, seed: int = 1) -> Shape:
        """A roundish particle. layers = tilt in degrees of the oxide slabs with Li between
        them (layered cathode); grains = number of primary grains (polycrystal)."""
        rng = np.random.default_rng(seed)
        a = np.linspace(0, 2 * np.pi, 240, endpoint=False)
        r = np.ones_like(a)
        for k in range(2, 6):
            r += roughness / k ** 0.5 * rng.uniform(0.4, 1) * np.cos(k * a + rng.uniform(0, 2 * np.pi))
        out = np.stack([x + radius * r * np.cos(a), y + radius * r * np.sin(a)], 1)
        base, area = _color(material)
        clip = self._fill(out, base, area, radial=((x, y), radius))
        z = self._z + 0.01
        if layers is not None:
            self._slabs(clip, (x, y), radius * 1.25, layers, base, z)
        if grains:
            self._grains(clip, out, grains, base, z, rng)
        return Shape(out, (x, y), base)

    def _slabs(self, clip, c, r, tilt, base, z, step: float = 0.34):
        u = np.array([math.cos(math.radians(tilt)), math.sin(math.radians(tilt))])
        v = np.array([-u[1], u[0]])
        slab, li = pp._mix(base, "white", 0.42), ps.tone(ps.CATEGORICAL[ION])
        n = int(r / step)
        for i in range(-n, n + 1):
            m = np.array(c) + v * i * step
            q = np.array([m - u * r - v * 0.055, m + u * r - v * 0.055, m + u * r + v * 0.055, m - u * r + v * 0.055])
            p = PathPatch(MPath(np.vstack([q, q[:1]]), closed=True), fc=slab, ec="none", lw=0, zorder=z)
            self.ax.add_patch(p)
            p.set_clip_path(clip)
            for j in range(-int(r / 0.42), int(r / 0.42) + 1):
                q = m + v * step / 2 + u * (j + 0.5 * (i % 2)) * 0.42
                dot = Circle(q, 0.045, fc=pp._mix(li, "white", 0.15), ec="none", lw=0, zorder=z)
                self.ax.add_patch(dot)
                dot.set_clip_path(clip)

    def _grains(self, clip, outline, n, base, z, rng):
        from scipy.spatial import Voronoi
        lo, hi = outline.min(0), outline.max(0)
        c, size = (lo + hi) / 2, (hi - lo).max()
        g = max(2, int(round(math.sqrt(n * 4 / math.pi))))
        gx, gy = np.meshgrid(np.arange(-g, g + 1), np.arange(-g, g + 1))
        pts = c + (np.stack([gx.ravel() + 0.5 * (gy.ravel() % 2), gy.ravel()], 1)
                   + rng.uniform(-0.24, 0.24, (gx.size, 2))) * size / g
        vor = Voronoi(pts)
        for a, b in vor.ridge_vertices:
            if a >= 0 and b >= 0:
                ln = self.ax.plot(*vor.vertices[[a, b]].T, color=pp._mix(base, "white", 0.30), lw=ps.DATA_LW, zorder=z)[0]
                ln.set_clip_path(clip)

    def interphase(self, shape: Shape, thickness: float = 0.2, material="CEI", span=(0, 360),
                   inner: float = 0.0) -> Shape:
        """Reaction layer on the surface of a particle or region, over an angle range (degrees),
        thinning out at its ends. inner = start that far outside the surface (second layer)."""
        c = shape.centre
        ang = np.degrees(np.arctan2(*(shape.outline - c).T[::-1]))
        full = abs(span[1] - span[0]) >= 360
        rel = (ang - span[0]) % 360
        sel = np.arange(len(ang)) if full else np.where(rel <= (span[1] - span[0]) % 360)[0]
        sel = sel if full else sel[np.argsort(rel[sel])]
        width = np.ones(len(sel)) if full else np.clip(
            np.minimum(rel[sel], (span[1] - span[0]) - rel[sel]) / 22, 0, 1)
        width = width * width * (3 - 2 * width)         # tapers smoothly to nothing
        a = shape.offset(inner)[sel]
        nrm = shape.offset(inner + 1.0)[sel] - a
        b = a + nrm * (thickness * width)[:, None]
        base, area = _color(material)
        z = self._next()
        ring = np.vstack([a, b[::-1]])
        if full:                                        # ring: two closed outlines
            codes = [MPath.MOVETO] + [MPath.LINETO] * (len(a) - 1) + [MPath.CLOSEPOLY]
            path = MPath(np.vstack([b, b[:1], a[::-1], a[-1:]]), codes * 2)
        else:
            path = MPath(np.vstack([ring, ring[:1]]), closed=True)
        self.ax.add_patch(PathPatch(path, fc=area, ec=pp._mix(base, "black", 0.1), lw=ps.DATA_LW, zorder=z))
        return Shape((a + b) / 2, c, base)

    def carbon(self, points, radius: float = 0.17, touch: Shape | None = None, seed: int = 3) -> list:
        """Carbon black: spheres in contact along the given points. touch = start on the
        surface of that shape. Returns the sphere centres."""
        P = [np.asarray(p, float) for p in points]
        if touch is not None:
            d = P[0] - touch.centre
            P.insert(0, np.array(touch.at(math.degrees(math.atan2(d[1], d[0])), radius * 0.8)))
        rng = np.random.default_rng(seed)
        curve = _smooth(P, 200)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))])
        centres = []
        for d in np.arange(0, s[-1] + 1e-9, radius * 1.65):
            q = np.array([np.interp(d, s, curve[:, 0]), np.interp(d, s, curve[:, 1])])
            centres.append(q + rng.uniform(-0.18, 0.18, 2) * radius * (0 if not centres else 1))
        for q in centres:
            self._ball(q, radius * rng.uniform(0.92, 1.08), CARBON)
        return [tuple(q) for q in centres]

    @staticmethod
    def beside(points, distance: float) -> list:
        """The same course, `distance` cm to its left (negative: right): a path that runs along
        a carbon chain. points = what carbon() returned."""
        P = np.asarray(points, float)
        u = np.linspace(-1, 1, len(P))                   # a low polynomial irons out the zigzag of the spheres
        fit = [np.polynomial.Polynomial.fit(u, P[:, i], min(4, len(P) - 1)) for i in (0, 1)]
        v = np.linspace(-1, 1, max(4, len(P) // 2))
        c, t = (np.stack([(f if k == 0 else f.deriv())(v) for f in fit], 1) for k in (0, 1))
        n = np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)
        return [tuple(q) for q in c + n * distance]

    def fiber(self, points, width: float = 0.22):
        """Carbon nanofibre or nanotube along the given points."""
        c = _smooth(points, 60)
        t = np.gradient(c, axis=0)
        n = np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)
        z = self._next()
        edge, body = pp._mix(CARBON, "black", 0.25), CARBON
        for k, (w, col) in enumerate(((1.0, body), (0.62, pp._mix(body, "white", 0.18)), (0.25, pp._mix(body, "white", 0.42)))):
            o = np.vstack([c + n * width / 2 * w, (c - n * width / 2 * w)[::-1]])
            self.ax.add_patch(PathPatch(MPath(np.vstack([o, o[:1]]), closed=True), fc=col, ec=edge if k == 0 else "none",
                                        lw=ps.DATA_LW if k == 0 else 0, zorder=z + 0.005 * k))

    def _ball(self, q, r, color, z=None):
        z = z or self._next()
        n = len(self.ax.patches)
        pp._ball(self.ax, q[0], q[1], r, color)
        for p in self.ax.patches[n:]:
            p.set_zorder(z)
            p.set_clip_on(True)                          # a chain may run off the canvas
            p.set_clip_path(self.ax.patch)

    # ---- carriers and paths
    def ion(self, x, y, text: str = r"Li$^{\rm +}$", radius: float = 0.13):
        self._ball((x, y), radius, ps.tone(ps.CATEGORICAL[ION]), z=20 + self._next())
        if text:
            self.label(x + radius + 0.07, y, text, ha="left")

    def electron(self, x, y, text: str = r"e$^{\rm {-}}$", radius: float = 0.10):
        self._ball((x, y), radius, ps.tone(ps.CATEGORICAL[ELECTRON]), z=20 + self._next())
        if text:
            self.label(x + radius + 0.07, y, text, ha="left")

    def path(self, points, carrier: str = "ion", blocked: bool = False, color=None):
        """Smooth arrow along the points: "ion" green, "electron" red dashed. blocked = ends
        in a bar instead of an arrow head: the carrier does not get through."""
        c = _smooth(points, 60)
        if color is None:
            color = ps.tone(ps.CATEGORICAL[{"ion": ION, "electron": ELECTRON}[carrier]])
        color = pp._mix(color, "black", 0.18)
        z = 15 + self._next()
        d = c[-1] - c[-8]
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0]])
        end = c[-1]
        keep = np.linalg.norm(c - end, axis=1) > (0.0 if blocked else 0.13)
        self.ax.plot(*c[keep].T, color=color, lw=ps.DATA_LW, ls=(0, (4, 2)) if carrier == "electron" else "-",
                     zorder=z, solid_capstyle="round")
        if blocked:
            self.ax.plot(*np.array([end - n * 0.14, end + n * 0.14]).T, color=color, lw=ps.DATA_LW, zorder=z)
        else:
            tri = np.array([end, end - d * 0.2 + n * 0.085, end - d * 0.2 - n * 0.085])
            self.ax.add_patch(PathPatch(MPath(np.vstack([tri, tri[:1]]), closed=True), fc=color, ec="none", lw=0, zorder=z))

    # ---- words
    def label(self, x, y, text, ha="center", va="center", color="0.1", rotation=0.0):
        t = pp.label(self.ax, x, y, text, ha=ha, va=va, color=color, rotation=rotation)
        t.set_zorder(40)
        return t

    def callout(self, text, xy, text_xy, ha="left"):
        """Label with a thin leader line that ends in a dot on the part it names."""
        gap = -0.09 if ha == "left" else 0.09 if ha == "right" else 0.0
        self.ax.plot([xy[0], text_xy[0] + gap], [xy[1], text_xy[1]], color="0.25", lw=ps.DATA_LW, zorder=38)
        self.ax.add_patch(Circle(xy, 0.045, fc="0.25", ec="none", lw=0, zorder=39))
        return self.label(*text_xy, text, ha=ha)

    def zoom(self, xy, radius, to_xy, to_radius, background="LPSC") -> Shape:
        """Magnifying circle: a small ring at xy, two lines and a large disc at to_xy, filled
        with `background`. Draw the enlarged parts on top of it; frame(disc) redraws its rim."""
        xy, to = np.asarray(xy, float), np.asarray(to_xy, float)
        z = self._next()
        D, d = to - xy, np.linalg.norm(to - xy)
        a0, b = math.atan2(D[1], D[0]), math.acos(np.clip((radius - to_radius) / d, -1, 1))
        for s in (1, -1):
            u = np.array([math.cos(a0 + s * b), math.sin(a0 + s * b)])
            self.ax.plot(*np.array([xy + u * radius, to + u * to_radius]).T, color="0.35", lw=ps.DATA_LW, zorder=z)
        self.ax.add_patch(Circle(xy, radius, fc="none", ec="0.25", lw=ps.DATA_LW, zorder=z + 0.01))
        a = np.linspace(0, 2 * np.pi, 240, endpoint=False)
        out = np.stack([to[0] + to_radius * np.cos(a), to[1] + to_radius * np.sin(a)], 1)
        base, area = _color(background)
        self._fill(out, base, area, radial=(tuple(to), to_radius), edge_color="0.25")
        return Shape(out, to, base)
