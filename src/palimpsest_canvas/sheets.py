"""The excavation sheet and the strip of successive states."""

from __future__ import annotations

from .font import draw_text, percent, roman, text_width
from .palimpsest import BACKDROP, THUMB, Palimpsest, present
from .raster import Image, downsample

INK = (226, 214, 188)
DIM = (150, 140, 124)


def _over(base: Image, layer: Image, alpha: list[float]) -> Image:
    out = base.copy()
    for dst, src in zip(out.channels(), layer.channels()):
        dst[:] = [d + (s - d) * a for d, s, a in zip(dst, src, alpha)]
    return out


def strata_cards(p: Palimpsest) -> list[tuple[Image, Image, float]]:
    """For each layer: the layer alone, what survives of it, and the surviving share of its paint."""
    ground = p.ground_thumb()
    cards = []
    for st, weight in zip(p.strata, p.survival()):
        small = downsample(weight, p.width, p.height, THUMB)
        laid = sum(st.alpha) / 255.0
        share = sum(weight) / laid if laid > 0 else 0.0
        alone = _over(ground, st.thumb, st.thumb_alpha)
        # Survival is shown lifted (power 0.45) so faint remains stay readable.
        survives = _over(ground, st.thumb, [min(1.0, v) ** 0.45 for v in small])
        cards.append((alone, survives, share))
    return cards


def excavation_sheet(p: Palimpsest, columns: int = 3) -> Image:
    """The final surface beside every layer alone and what survives of it."""
    final = present(p.surface, p.seed, 0)
    cards = strata_cards(p)
    tw, th = p.width // THUMB, p.height // THUMB
    gap, inner, label = 26, 8, 30
    rows = max(1, -(-len(cards) // columns))
    pad = 48
    grid_w = columns * (2 * tw + inner) + (columns - 1) * gap
    grid_h = rows * (th + label) + (rows - 1) * (gap - 8)
    W = pad + final.width + pad + grid_w + pad
    H = pad + max(final.height, grid_h) + pad
    out = Image.filled(W, H, BACKDROP)
    out.paste(final, pad, pad + (max(final.height, grid_h) - final.height) // 2)
    gx0 = pad + final.width + pad
    gy0 = pad + (max(final.height, grid_h) - grid_h) // 2
    for i, (alone, survives, share) in enumerate(cards):
        cx = gx0 + (i % columns) * (2 * tw + inner + gap)
        cy = gy0 + (i // columns) * (th + label + gap - 8)
        out.paste(alone, cx, cy)
        out.paste(survives, cx + tw + inner, cy)
        draw_text(out, roman(i + 1), cx, cy + th + 9, 2, INK)
        pct = percent(share)
        draw_text(out, pct, cx + 2 * tw + inner - text_width(pct, 2), cy + th + 9, 2, DIM)
    return out


def states_strip(states: list[tuple[int, Image]], seed: int, factor: int = 2) -> Image:
    """Successive states of one sheet, side by side, each labelled with its depth."""
    shown = []
    for depth, img in states:
        small = Image(img.width // factor, img.height // factor,
                      *(downsample(ch, img.width, img.height, factor) for ch in img.channels()))
        shown.append((depth, present(small, seed, 0)))
    pad, gap, label = 40, 28, 34
    w, h = shown[0][1].width, shown[0][1].height
    W = 2 * pad + len(shown) * w + (len(shown) - 1) * gap
    H = 2 * pad + h + label
    out = Image.filled(W, H, BACKDROP)
    for i, (depth, img) in enumerate(shown):
        x = pad + i * (w + gap)
        out.paste(img, x, pad)
        text = roman(depth)
        draw_text(out, text, x + (w - text_width(text, 2)) // 2, pad + h + 14, 2, INK)
    return out
