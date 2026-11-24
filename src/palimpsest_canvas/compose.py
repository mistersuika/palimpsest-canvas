"""The abstract works that are laid on the parchment, one per layer.

Six families, each a homage rather than a copy: soft stacked colour fields
(after Mark Rothko), nested squares (after Josef Albers), pale bands and ruled
graphite lines (after Agnes Martin), split discs and concentric arcs (after the
geometric works of Hilma af Klint), and vertical bands. A layer is described by
a small spec; its geometry is drawn from a seeded generator in coordinates
relative to the sheet, so it can be rendered at any size.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .noise import fbm, smooth
from .pigments import PIGMENTS, SCHEMES, Color, mix, tint

FAMILIES = ("fields", "squares", "rule", "discs", "arcs", "columns")
GRAPHITE: Color = (72, 68, 64)


@dataclass(frozen=True)
class LayerSpec:
    index: int
    family: str
    scheme: tuple[str, ...]
    opacity: float
    seed: str


def make_spec(sheet_seed: int, index: int, previous: "LayerSpec | None" = None) -> LayerSpec:
    rng = random.Random(f"palimpsest:{sheet_seed}:layer:{index}")
    families = [f for f in FAMILIES if previous is None or f != previous.family]
    family = rng.choice(families)
    schemes = [s for s in SCHEMES if previous is None or s != previous.scheme]
    scheme = list(rng.choice(schemes))
    rng.shuffle(scheme)
    return LayerSpec(index, family, tuple(scheme), round(rng.uniform(0.78, 0.9), 3), f"{sheet_seed}:{index}")


class Paint:
    """A premultiplied RGBA buffer that shapes are composited into."""

    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        n = width * height
        self.r = [0.0] * n
        self.g = [0.0] * n
        self.b = [0.0] * n
        self.a = [0.0] * n

    def put(self, y: int, x0: int, covs, col: Color) -> None:
        if y < 0 or y >= self.h:
            return
        if x0 < 0:
            covs = covs[-x0:]
            x0 = 0
        covs = covs[: self.w - x0]
        r, g, b, a = self.r, self.g, self.b, self.a
        cr, cg, cb = col
        j = y * self.w + x0
        for c in covs:
            if c > 0.0:
                if c > 1.0:
                    c = 1.0
                k = 1.0 - c
                r[j] = r[j] * k + cr * c
                g[j] = g[j] * k + cg * c
                b[j] = b[j] * k + cb * c
                a[j] = a[j] * k + c
            j += 1

    def texture(self, field: list[float], amount: float) -> None:
        """Make the paint uneven, as if laid with a brush."""
        lo = 1.0 - amount
        for ch in (self.r, self.g, self.b, self.a):
            ch[:] = [v * (lo + amount * f) for v, f in zip(ch, field)]

    def straight(self) -> tuple[list[float], list[float], list[float], list[float]]:
        """Un-premultiplied colour and coverage."""
        rr, gg, bb = [], [], []
        for r, g, b, a in zip(self.r, self.g, self.b, self.a):
            if a > 1e-6:
                inv = 1.0 / a
                rr.append(r * inv)
                gg.append(g * inv)
                bb.append(b * inv)
            else:
                rr.append(0.0)
                gg.append(0.0)
                bb.append(0.0)
        return rr, gg, bb, list(self.a)


def _wobble(n: int, rng: random.Random, amp: float, cell: float) -> list[float]:
    pts = [rng.uniform(-1.0, 1.0) for _ in range(int(n / cell) + 3)]
    out = []
    for i in range(n):
        f = i / cell
        k = int(f)
        t = smooth(f - k)
        out.append(amp * (pts[k] + (pts[k + 1] - pts[k]) * t))
    return out


def _ramp(d: float, feather: float) -> float:
    return smooth(d / feather + 0.5)


def soft_rect(p: Paint, rng: random.Random, x0: float, y0: float, x1: float, y1: float,
              col: Color, feather: float, wob: float, alpha: float = 1.0) -> None:
    w, h = p.w, p.h
    pad = int(feather + wob + 2)
    ya, yb = max(0, int(y0) - pad), min(h, int(y1) + pad + 1)
    xa, xb = max(0, int(x0) - pad), min(w, int(x1) + pad + 1)
    if xb <= xa or yb <= ya:
        return
    cell = max(8.0, w / 14.0)
    wl, wr = _wobble(h, rng, wob, cell), _wobble(h, rng, wob, cell)
    wt, wbm = _wobble(w, rng, wob, cell), _wobble(w, rng, wob, cell)
    for y in range(ya, yb):
        left, right = x0 + wl[y], x1 + wr[y]
        covs = []
        for x in range(xa, xb):
            dx = min(x + 0.5 - left, right - x - 0.5)
            dy = min(y + 0.5 - (y0 + wt[x]), (y1 + wbm[x]) - y - 0.5)
            d = dx if dx < dy else dy
            covs.append(alpha * _ramp(d, feather))
        p.put(y, xa, covs, col)


def disc(p: Paint, cx: float, cy: float, r: float, cols: tuple[Color, ...], split: str,
         inner: float = 0.0, rot: float = 0.0, seam: float = 0.8) -> None:
    """A disc divided into halves or quarters by thin seams; ``inner`` > 0 leaves a hole."""
    ya, yb = max(0, int(cy - r - 2)), min(p.h, int(cy + r + 3))
    xa, xb = max(0, int(cx - r - 2)), min(p.w, int(cx + r + 3))
    if xb <= xa or yb <= ya:
        return
    c, s = math.cos(rot), math.sin(rot)
    n = len(cols)
    half = seam / 2.0
    for y in range(ya, yb):
        dy = y + 0.5 - cy
        runs = [[0.0] * (xb - xa) for _ in range(n)]
        for i, x in enumerate(range(xa, xb)):
            dx = x + 0.5 - cx
            rr = math.hypot(dx, dy)
            cov = r - rr + 0.5
            if inner > 0.0:
                cov = min(cov, rr - inner + 0.5)
            if cov <= 0.0:
                continue
            u = dx * c + dy * s
            v = dy * c - dx * s
            if split == "half":
                idx = 0 if u < 0 else 1
                e = abs(u)
            else:
                idx = (0 if u < 0 else 1) + (0 if v < 0 else 2)
                e = min(abs(u), abs(v))
            cov = min(cov, 1.0, e - half + 0.5)
            if cov > 0.0:
                runs[idx % n][i] = cov
        for k in range(n):
            p.put(y, xa, runs[k], cols[k])


def arcs(p: Paint, cx: float, cy: float, r0: float, band: float, gap: float, cols: tuple[Color, ...]) -> None:
    n = len(cols)
    rmax = r0 + band * n
    ya, yb = max(0, int(cy - rmax - 2)), min(p.h, int(cy + rmax + 3))
    xa, xb = max(0, int(cx - rmax - 2)), min(p.w, int(cx + rmax + 3))
    if xb <= xa or yb <= ya:
        return
    half = gap / 2.0
    for y in range(ya, yb):
        dy = y + 0.5 - cy
        runs = [[0.0] * (xb - xa) for _ in range(n)]
        for i, x in enumerate(range(xa, xb)):
            rr = math.hypot(x + 0.5 - cx, dy)
            t = (rr - r0) / band
            if t < 0.0 or t >= n:
                continue
            k = int(t)
            f = (t - k) * band
            cov = min(f - half, band - f - half) + 0.5
            if cov > 0.0:
                runs[k][i] = min(cov, 1.0)
        for k in range(n):
            p.put(y, xa, runs[k], cols[k])


def hline(p: Paint, rng: random.Random, y: float, x0: float, x1: float, col: Color, alpha: float, width: float) -> None:
    wob = _wobble(p.w, rng, 0.35 * width, max(20.0, p.w / 8))
    for yy in range(int(y - width - 1), int(y + width + 2)):
        covs = []
        for x in range(max(0, int(x0)), min(p.w, int(x1))):
            d = width / 2.0 - abs(yy + 0.5 - (y + wob[x]))
            covs.append(alpha * min(1.0, max(0.0, d + 0.5)))
        p.put(yy, max(0, int(x0)), covs, col)


def vline(p: Paint, rng: random.Random, x: float, y0: float, y1: float, col: Color, alpha: float, width: float) -> None:
    wob = _wobble(p.h, rng, 0.35 * width, max(20.0, p.h / 8))
    xa = int(x - width - 1)
    for yy in range(max(0, int(y0)), min(p.h, int(y1))):
        covs = []
        for xx in range(xa, int(x + width + 2)):
            d = width / 2.0 - abs(xx + 0.5 - (x + wob[yy]))
            covs.append(alpha * min(1.0, max(0.0, d + 0.5)))
        p.put(yy, xa, covs, col)


def _cols(spec: LayerSpec) -> list[Color]:
    return [PIGMENTS[n] for n in spec.scheme]


# -- families ---------------------------------------------------------------

def _fields(p: Paint, rng: random.Random, spec: LayerSpec, k: float) -> float:
    w, h = p.w, p.h
    cols = _cols(spec)
    mx, my = rng.uniform(0.07, 0.15) * w, rng.uniform(0.05, 0.1) * h
    feather = rng.uniform(6, 13) * k
    if rng.random() < 0.35:
        soft_rect(p, rng, mx * 0.5, my * 0.5, w - mx * 0.5, h - my * 0.5, cols[0], 18 * k, 5 * k, rng.uniform(0.25, 0.4))
    n = rng.choice((2, 2, 3))
    weights = [rng.uniform(0.6, 1.6) for _ in range(n)]
    gap = rng.uniform(0.02, 0.05) * h
    total = h - 2 * my - gap * (n - 1)
    y = my
    for i, wt in enumerate(weights):
        hh = total * wt / sum(weights)
        soft_rect(p, rng, mx, y, w - mx, y + hh, cols[1 + i % 3], feather, 4 * k, rng.uniform(0.85, 1.0))
        y += hh + gap
    return 0.38


def _squares(p: Paint, rng: random.Random, spec: LayerSpec, k: float) -> float:
    w, h = p.w, p.h
    cols = _cols(spec)
    if rng.random() < 0.5:
        cols = [cols[0], tint(spec.scheme[0], 0.35), tint(spec.scheme[0], 0.62), cols[1]]
    side = rng.uniform(0.6, 0.86) * w
    x0 = (w - side) / 2 + rng.uniform(-0.05, 0.05) * w
    y0 = rng.uniform(0.06 * h, h - side - 0.06 * h)
    n = rng.choice((3, 4))
    step = side / (2 * n + 1.5)
    for i in range(n):
        s = side - 2 * step * i
        top = y0 + step * i * 1.5
        left = x0 + step * i
        soft_rect(p, rng, left, top, left + s, top + s, cols[i % len(cols)], 1.4 * k, 0.8 * k)
    return 0.14


def _rule(p: Paint, rng: random.Random, spec: LayerSpec, k: float) -> float:
    w, h = p.w, p.h
    a, b = spec.scheme[0], spec.scheme[1]
    x0, x1 = rng.uniform(0.06, 0.12) * w, w - rng.uniform(0.06, 0.12) * w
    if rng.random() < 0.5:
        y0, y1 = 0.07 * h, 0.93 * h
    else:
        y0 = rng.uniform(0.05, 0.4) * h
        y1 = min(0.95 * h, y0 + rng.uniform(0.45, 0.6) * h)
    n = rng.randint(5, 10)
    bh = (y1 - y0) / n
    ta, tb = rng.uniform(0.45, 0.7), rng.uniform(0.6, 0.85)
    for i in range(n):
        col = tint(a, ta) if i % 2 == 0 else tint(b, tb)
        soft_rect(p, rng, x0, y0 + i * bh, x1, y0 + (i + 1) * bh, col, 1.6 * k, 0.5 * k, 0.92)
    lw = max(0.8, 1.1 * k)
    for i in range(n + 1):
        hline(p, rng, y0 + i * bh, x0, x1, GRAPHITE, 0.45, lw)
        if i < n and rng.random() < 0.5:
            hline(p, rng, y0 + (i + 0.5) * bh, x0, x1, GRAPHITE, 0.25, lw * 0.8)
    if rng.random() < 0.3:
        m = rng.randint(6, 14)
        for i in range(m + 1):
            vline(p, rng, x0 + (x1 - x0) * i / m, y0, y1, GRAPHITE, 0.16, lw * 0.8)
    return 0.12


def _discs(p: Paint, rng: random.Random, spec: LayerSpec, k: float) -> float:
    w, h = p.w, p.h
    cols = _cols(spec)
    if rng.random() < 0.55:
        cy = rng.uniform(0.35, 0.65) * h
        r = rng.uniform(0.3, 0.42) * w
        if rng.random() < 0.7:
            soft_rect(p, rng, 0.04 * w, cy - r * 0.2, 0.96 * w, cy + r * 0.2, tint(spec.scheme[3], 0.3), 2 * k, 1 * k, 0.9)
        split = rng.choice(("half", "quarter"))
        rot = rng.choice((0.0, math.pi / 2, math.pi / 4))
        disc(p, w / 2, cy, r, (cols[0], cols[1], cols[2], cols[1]), split, rot=rot)
        if rng.random() < 0.7:
            disc(p, w / 2, cy, r * rng.uniform(0.38, 0.55), (cols[1], cols[0], cols[1], cols[2]), split, rot=rot)
    else:
        n = rng.choice((3, 4))
        r = min(0.2 * w, 0.82 * h / (2 * n))
        cx = rng.uniform(0.32, 0.68) * w
        span = h - 2 * r - 0.12 * h
        rot = rng.choice((0.0, math.pi / 2))
        vline(p, rng, cx, 0.04 * h, 0.96 * h, cols[3], 0.85, max(2.0, 3 * k))
        for i in range(n):
            cy = 0.06 * h + r + span * i / (n - 1)
            pair = (cols[i % 3], cols[(i + 1) % 3])
            disc(p, cx, cy, r, pair, "half", rot=rot + (math.pi if i % 2 else 0.0))
    return 0.14


def _arcs(p: Paint, rng: random.Random, spec: LayerSpec, k: float) -> float:
    w, h = p.w, p.h
    names = list(spec.scheme)
    cols: list[Color] = []
    n = rng.randint(4, 7)
    for i in range(n):
        name = names[i % len(names)]
        cols.append(tint(name, rng.choice((0.0, 0.0, 0.0, 0.3))))
    anchor = rng.choice(("bottom", "corner", "side", "top"))
    if anchor == "bottom":
        cx, cy = w * rng.uniform(0.4, 0.6), h * rng.uniform(0.95, 1.1)
    elif anchor == "top":
        cx, cy = w * rng.uniform(0.4, 0.6), -h * rng.uniform(0.0, 0.1)
    elif anchor == "side":
        cx, cy = rng.choice((-0.05, 1.05)) * w, h * rng.uniform(0.35, 0.65)
    else:
        cx, cy = rng.choice((0.0, 1.0)) * w, rng.choice((0.0, 1.0)) * h
    reach = rng.uniform(0.55, 0.85) * math.hypot(w, h) * (0.75 if anchor == "corner" else 0.6)
    r0 = reach * rng.uniform(0.1, 0.3)
    band = (reach - r0) / n
    arcs(p, cx, cy, r0, band, rng.uniform(1.5, 6) * k, tuple(cols))
    return 0.16


def _columns(p: Paint, rng: random.Random, spec: LayerSpec, k: float) -> float:
    w, h = p.w, p.h
    names = spec.scheme
    x0, x1 = rng.uniform(0.04, 0.14) * w, w - rng.uniform(0.04, 0.14) * w
    y0 = rng.uniform(0.04, 0.3) * h
    y1 = h - rng.uniform(0.04, 0.3) * h
    n = rng.randint(3, 7)
    widths = [rng.uniform(0.3, 1.8) for _ in range(n)]
    gap = rng.choice((0.0, 2.0, 5.0)) * k
    total = x1 - x0 - gap * (n - 1)
    x = x0
    for i, wt in enumerate(widths):
        ww = total * wt / sum(widths)
        col = tint(names[i % len(names)], rng.choice((0.0, 0.0, 0.4)))
        soft_rect(p, rng, x, y0, x + ww, y1, col, 1.5 * k, 1.2 * k, rng.uniform(0.85, 1.0))
        x += ww + gap
    return 0.2


_FAMILY_FN = {
    "fields": _fields,
    "squares": _squares,
    "rule": _rule,
    "discs": _discs,
    "arcs": _arcs,
    "columns": _columns,
}


def render_layer(spec: LayerSpec, width: int, height: int):
    """Return (r, g, b, alpha) flat lists for one layer, colour un-premultiplied."""
    rng = random.Random(f"geometry:{spec.seed}")
    p = Paint(width, height)
    k = width / 600.0
    cloud = _FAMILY_FN[spec.family](p, rng, spec, k)
    brush = fbm(width, height, max(6.0, 90.0 * k), 4, f"brush:{spec.seed}", 0.55)
    p.texture(brush, cloud)
    return p.straight()
