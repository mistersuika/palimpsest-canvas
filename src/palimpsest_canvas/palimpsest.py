"""The parchment, the scraping, and the laying of each new work.

The sheet keeps two images: the ground (the parchment itself, which is worn a
little by every scraping) and the current surface. Before a new work is laid,
every earlier one is scraped: the ink that remains above the ground is reduced
by an uneven scrape field, browned slightly as old ink does, and the ground is
abraded along the blade marks. Then the new work is painted over the result,
its paint sitting in the fibres of the parchment.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from . import HEIGHT, MAX_LAYERS, WIDTH
from .compose import LayerSpec, make_spec, render_layer
from .noise import fbm, smoothstep, streaks
from .raster import Image, downsample

THUMB = 5
PARCHMENT = (234, 220, 190)
BACKDROP = (30, 28, 27)
GLAZE = 0.45
HIDE = 1.0 - 0.6 * GLAZE
STAIN = 0.12  # share of each paint that sinks into the parchment and is never scraped off


@dataclass
class Stratum:
    spec: LayerSpec
    alpha: bytes          # effective coverage of the paint when it was laid, 0-255
    scrape: bytes | None  # scrape applied to everything below just before it was laid
    thumb: Image          # the layer alone, at thumbnail size (colour)
    thumb_alpha: list[float]


def _q(values: list[float]) -> bytes:
    return bytes(0 if v <= 0 else 255 if v >= 1 else int(v * 255 + 0.5) for v in values)


def make_ground(seed: int, width: int, height: int) -> tuple[Image, list[float]]:
    """A warm parchment: stains, mottling, fibres, follicle specks, foxing and faint ruling."""
    rng = random.Random(f"ground:{seed}")
    k = width / 600.0
    stain = fbm(width, height, 240 * k, 5, f"stain:{seed}", 0.55)
    mottle = fbm(width, height, 14 * k, 3, f"mottle:{seed}", 0.5)
    fibre = streaks(width, height, rng.uniform(-0.15, 0.15), 70 * k, 1.6 * k, f"fibre:{seed}")
    br, bg, bb = PARCHMENT
    r, g, b = [], [], []
    for y in range(height):
        ny = min(y, height - 1 - y) / height
        for x in range(width):
            j = y * width + x
            nx = min(x, width - 1 - x) / width
            edge = smoothstep(0.0, 0.16, min(nx, ny))
            s = stain[j] - 0.5
            m = mottle[j] - 0.5
            f = fibre[j] - 0.5
            dark = (1.0 - edge) * 26.0 + max(0.0, s) * 30.0
            light = max(0.0, -s) * 14.0
            r.append(br - dark * 0.8 + light + m * 7 + f * 7)
            g.append(bg - dark * 1.0 + light + m * 7 + f * 7)
            b.append(bb - dark * 1.35 + light * 0.8 + m * 7 + f * 6)
    img = Image(width, height, r, g, b)
    # Faint ruling, as on a prepared leaf; it will outlast every work.
    step = 23 * k
    top, bottom = height * 0.09, height * 0.92
    left, right = int(width * 0.11), int(width * 0.89)
    y = top
    while y < bottom:
        yy = int(y)
        for x in range(left, right):
            j = yy * width + x
            a = 0.07 * (0.6 + 0.4 * fibre[j])
            img.r[j] += (150 - img.r[j]) * a
            img.g[j] += (130 - img.g[j]) * a
            img.b[j] += (105 - img.b[j]) * a
        y += step
    for xx in (left, right):
        for yy in range(int(height * 0.05), int(height * 0.95)):
            j = yy * width + xx
            img.r[j] += (150 - img.r[j]) * 0.06
            img.g[j] += (130 - img.g[j]) * 0.06
            img.b[j] += (105 - img.b[j]) * 0.06
    # Hair follicle specks and foxing spots.
    spots = [(rng.uniform(0, width), rng.uniform(0, height), rng.uniform(0.5, 1.1) * k, rng.uniform(0.12, 0.3))
             for _ in range(int(900 * k * k))]
    spots += [(rng.uniform(0, width), rng.uniform(0, height), rng.uniform(3, 11) * k, rng.uniform(0.06, 0.16))
              for _ in range(rng.randint(5, 12))]
    for cx, cy, rad, alpha in spots:
        for yy in range(max(0, int(cy - rad - 1)), min(height, int(cy + rad + 2))):
            for xx in range(max(0, int(cx - rad - 1)), min(width, int(cx + rad + 2))):
                d = math.hypot(xx + 0.5 - cx, yy + 0.5 - cy)
                a = alpha * smoothstep(rad, rad * 0.3, d)
                if a > 0:
                    j = yy * width + xx
                    img.r[j] += (128 - img.r[j]) * a
                    img.g[j] += (92 - img.g[j]) * a
                    img.b[j] += (58 - img.b[j]) * a
    return img, fibre


def resistance(seed: int, width: int, height: int) -> list[float]:
    """Places where the leaf holds ink stubbornly, the same for every scraping of a sheet."""
    k = width / 600.0
    field = fbm(width, height, 110 * k, 3, f"resist:{seed}", 0.5)
    return [smoothstep(0.52, 0.68, v) for v in field]


def scrape_field(seed: int, index: int, width: int, height: int,
                 resist: list[float] | None = None) -> tuple[list[float], list[float]]:
    """How strongly the blade removes earlier ink, per pixel, and where its marks fall.

    Most of the sheet is scraped hard, the blade leaves directional marks, and a
    few patches are missed almost entirely: fragments there survive for many
    generations.
    """
    rng = random.Random(f"scrape:{seed}:{index}")
    k = width / 600.0
    base = rng.uniform(0.36, 0.52)
    broad = fbm(width, height, 200 * k, 4, f"broad:{seed}:{index}", 0.5)
    angle = rng.choice((0.0, 0.0, math.pi / 2)) + rng.uniform(-0.35, 0.35)
    marks = streaks(width, height, angle, rng.uniform(90, 200) * k, rng.uniform(3.0, 7.0) * k, f"marks:{seed}:{index}")
    blobs = fbm(width, height, 130 * k, 3, f"missed:{seed}:{index}", 0.5)
    hi = rng.uniform(0.55, 0.62)
    s, m = [], []
    if resist is None:
        resist = [0.0] * (width * height)
    for b, mk, bl, rs in zip(broad, marks, blobs, resist):
        stroke = smoothstep(0.5, 0.9, mk)
        v = base + (b - 0.5) * 0.7 + stroke * 0.24 - 0.1
        v *= 1.0 - 0.75 * smoothstep(hi, hi + 0.12, bl)
        v *= 1.0 - 0.85 * rs
        s.append(0.0 if v < 0.0 else 0.97 if v > 0.97 else v)
        m.append(stroke)
    return s, m


class Palimpsest:
    def __init__(self, seed: int, width: int = WIDTH, height: int = HEIGHT) -> None:
        if width % THUMB or height % THUMB:
            raise ValueError(f"size must be a multiple of {THUMB}")
        self.seed = seed
        self.width, self.height = width, height
        self.ground, self.fibre = make_ground(seed, width, height)
        self.resist = resistance(seed, width, height)
        self._ground_thumb = Image(width // THUMB, height // THUMB,
                                   *(downsample(ch, width, height, THUMB) for ch in self.ground.channels()))
        self.surface = self.ground.copy()
        self.strata: list[Stratum] = []

    @property
    def depth(self) -> int:
        return len(self.strata)

    def add_layer(self) -> LayerSpec:
        if self.depth >= MAX_LAYERS:
            raise ValueError("the parchment cannot take another scraping")
        idx = self.depth
        previous = self.strata[-1].spec if self.strata else None
        spec = make_spec(self.seed, idx, previous)
        scrape_q = None
        if idx > 0:
            s, marks = scrape_field(self.seed, idx, self.width, self.height, self.resist)
            self._scrape(s, marks)
            scrape_q = _q(s)
        r, g, b, a = render_layer(spec, self.width, self.height)
        op = spec.opacity
        eff = [v * op for v in a]
        fib = self.fibre
        glaze = GLAZE
        for gch, src in zip(self.ground.channels(), (r, g, b)):
            gch[:] = [gd + (c - gd) * e * STAIN for gd, c, e in zip(gch, src, eff)]
        for dst, src, gch in zip(self.surface.channels(), (r, g, b), self.ground.channels()):
            # Part body colour, part glaze: what lies beneath tints the new paint.
            dst[:] = [
                d + (c * (0.95 + 0.08 * f) * (1.0 - glaze + glaze * d / (gd if gd > 1.0 else 1.0)) - d) * e
                for d, c, f, e, gd in zip(dst, src, fib, eff, gch)
            ]
        w, h = self.width, self.height
        ta = downsample(a, w, h, THUMB)
        pre = [downsample([c * v for c, v in zip(ch, a)], w, h, THUMB) for ch in (r, g, b)]
        cols = [[p / t if t > 1e-6 else 0.0 for p, t in zip(ch, ta)] for ch in pre]
        thumb = Image(w // THUMB, h // THUMB, *cols)
        self.strata.append(Stratum(spec, _q(eff), scrape_q, thumb, [v * op for v in ta]))
        return spec

    def _scrape(self, s: list[float], marks: list[float]) -> None:
        gr, gg, gb = self.ground.channels()
        sr, sg, sb = self.surface.channels()
        nr, ng, nb = [], [], []
        for j in range(len(s)):
            keep = 1.0 - s[j]
            dr, dg, db = sr[j] - gr[j], sg[j] - gg[j], sb[j] - gb[j]
            lum = 0.3 * dr + 0.59 * dg + 0.11 * db
            if lum < 0.0:
                # old ink browns as it fades
                dr = dr * 0.75 + lum * 0.25 * 0.85
                dg = dg * 0.75 + lum * 0.25 * 0.98
                db = db * 0.75 + lum * 0.25 * 1.25
            else:
                dr, dg, db = dr * 0.85, dg * 0.85, db * 0.8
            abr = s[j] * marks[j] * 0.05
            gr[j] += (246 - gr[j]) * abr
            gg[j] += (236 - gg[j]) * abr
            gb[j] += (214 - gb[j]) * abr
            nr.append(gr[j] + dr * keep)
            ng.append(gg[j] + dg * keep)
            nb.append(gb[j] + db * keep)
        self.surface.r, self.surface.g, self.surface.b = nr, ng, nb

    # -- excavation ----------------------------------------------------------

    def survival(self) -> list[list[float]]:
        """For each stratum, the weight with which its paint still shows in the surface."""
        n = self.width * self.height
        cover = [1.0] * n   # what later layers and scrapings leave of the paint
        hidden = [1.0] * n  # what later paint leaves of the stain in the leaf
        out: list[list[float]] = [[] for _ in self.strata]
        for i in range(self.depth - 1, -1, -1):
            st = self.strata[i]
            a = [v / 255.0 for v in st.alpha]
            out[i] = [v * (c + STAIN * (h - c)) for c, h, v in zip(cover, hidden, a)]
            # Later paint is partly a glaze, so it hides only part of what lies beneath.
            a = [v * HIDE for v in a]
            hidden = [h * (1.0 - v) for h, v in zip(hidden, a)]
            if st.scrape is not None:
                cover = [c * (1.0 - v) * (1.0 - sv / 255.0) for c, v, sv in zip(cover, a, st.scrape)]
            else:
                cover = [c * (1.0 - v) for c, v in zip(cover, a)]
        return out

    def ground_thumb(self) -> Image:
        """The clean parchment, before any work was laid on it, at thumbnail size."""
        return self._ground_thumb

    def snapshot(self) -> Image:
        return self.surface.copy()


def present(img: Image, seed: int, margin: int = 40) -> Image:
    """Place the sheet on a dark ground with a softly irregular edge and a shadow."""
    w, h = img.width, img.height
    W, H = w + 2 * margin, h + 2 * margin
    out = Image.filled(W, H, BACKDROP)
    edge = fbm(W, H, 18.0, 3, f"deckle:{seed}", 0.5)
    sx, sy = 5, 9
    for y in range(H):
        for x in range(W):
            j = y * W + x
            # shadow
            dx = max(margin + sx - x, x - (margin + sx + w - 1), 0)
            dy = max(margin + sy - y, y - (margin + sy + h - 1), 0)
            d = math.hypot(dx, dy)
            a = 0.55 * smoothstep(22.0, 0.0, d)
            if a > 0:
                out.r[j] *= 1 - a
                out.g[j] *= 1 - a
                out.b[j] *= 1 - a
    for y in range(h):
        for x in range(w):
            inside = min(x + 0.5, w - x - 0.5, y + 0.5, h - y - 0.5)
            j = (y + margin) * W + x + margin
            cov = max(0.0, min(1.0, inside - 4.0 * edge[j] + 0.5))
            if cov <= 0:
                continue
            s = y * w + x
            shade = 1.0 - 0.18 * smoothstep(6.0, 0.0, inside)
            for dst, src in zip(out.channels(), img.channels()):
                dst[j] += (src[s] * shade - dst[j]) * cov
    return out
