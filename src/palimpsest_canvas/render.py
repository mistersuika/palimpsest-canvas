"""Render a palimpsest and its documents to PNG files."""

from __future__ import annotations

import os

from . import DEFAULT_LAYERS, MAX_LAYERS
from .palimpsest import Palimpsest, present
from .pngutil import write_png
from .raster import Image
from .sheets import excavation_sheet, states_strip


def _save(img: Image, path: str) -> str:
    write_png(path, img.width, img.height, img.to_bytes())
    return path


def default_states(layers: int) -> tuple[int, ...]:
    """Two intermediate depths, at roughly a third and two thirds."""
    a, b = max(1, round(layers / 3)), max(1, round(2 * layers / 3))
    return tuple(sorted({d for d in (a, b) if d < layers}))


def render_all(seed: int, layers: int = DEFAULT_LAYERS, out_dir: str = ".") -> list[str]:
    if not 1 <= layers <= MAX_LAYERS:
        raise ValueError(f"layers must be between 1 and {MAX_LAYERS}")
    os.makedirs(out_dir, exist_ok=True)
    p = Palimpsest(seed)
    keep = default_states(layers)
    states: list[tuple[int, Image]] = []
    written = []
    for depth in range(1, layers + 1):
        p.add_layer()
        if depth in keep:
            states.append((depth, p.snapshot()))
            written.append(_save(present(p.surface, seed), os.path.join(out_dir, f"state-{depth:02d}.png")))
    written.append(_save(present(p.surface, seed), os.path.join(out_dir, "palimpsest.png")))
    written.append(_save(excavation_sheet(p), os.path.join(out_dir, "excavation.png")))
    states.append((layers, p.snapshot()))
    written.append(_save(states_strip(states, seed), os.path.join(out_dir, "strata.png")))
    return written


DOCS_SEED = 23


def write_docs(out_dir: str = "docs") -> list[str]:
    """Regenerate the README images from the documentation seed."""
    return render_all(DOCS_SEED, DEFAULT_LAYERS, out_dir)
