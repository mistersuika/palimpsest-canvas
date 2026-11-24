"""Deterministic value noise fields, computed with the standard library only.

A field is a flat list of floats in [0, 1], row-major, ``width * height`` long.
"""

from __future__ import annotations

import math
import random


def smooth(t: float) -> float:
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return t * t * (3.0 - 2.0 * t)


def smoothstep(e0: float, e1: float, x: float) -> float:
    return smooth((x - e0) / (e1 - e0))


def fbm(width: int, height: int, cell: float, octaves: int, seed: str, gain: float = 0.5) -> list[float]:
    """Fractal value noise. ``cell`` is the lattice spacing of the first octave in pixels."""
    out = [0.0] * (width * height)
    amp, total = 1.0, 0.0
    rng = random.Random(seed)
    for _ in range(octaves):
        if cell < 1.5 and total > 0.0:
            break
        cell = max(cell, 1.5)
        gw = int(width / cell) + 3
        gh = int(height / cell) + 3
        lat = [rng.random() for _ in range(gw * gh)]
        xi = [int(x / cell) for x in range(width)]
        xt = [smooth(x / cell - int(x / cell)) for x in range(width)]
        for y in range(height):
            fy = y / cell
            yi = int(fy)
            ty = smooth(fy - yi)
            r0 = lat[yi * gw:(yi + 1) * gw]
            r1 = lat[(yi + 1) * gw:(yi + 2) * gw]
            row = [a + (b - a) * ty for a, b in zip(r0, r1)]
            base = y * width
            seg = out[base:base + width]
            out[base:base + width] = [
                o + amp * (row[i] + (row[i + 1] - row[i]) * t) for o, i, t in zip(seg, xi, xt)
            ]
        total += amp
        amp *= gain
        cell /= 2.0
    inv = 1.0 / total
    return [v * inv for v in out]


def streaks(width: int, height: int, angle: float, along: float, across: float, seed: str) -> list[float]:
    """Anisotropic noise stretched along ``angle`` (radians): long thin marks like a blade's."""
    rng = random.Random(seed)
    c, s = math.cos(angle), math.sin(angle)
    diag = math.hypot(width, height)
    nu = int(2 * diag / along) + 4
    nv = int(2 * diag / across) + 4
    lat = [rng.random() for _ in range(nu * nv)]
    ou = diag / along + 1
    ov = diag / across + 1
    inv_u, inv_v = 1.0 / along, 1.0 / across
    out = [0.0] * (width * height)
    for y in range(height):
        ys, yc = y * s, y * c
        base = y * width
        for x in range(width):
            u = (x * c + ys) * inv_u + ou
            v = (yc - x * s) * inv_v + ov
            iu, iv = int(u), int(v)
            tu, tv = u - iu, v - iv
            k = iv * nu + iu
            a = lat[k] + (lat[k + 1] - lat[k]) * tu
            b = lat[k + nu] + (lat[k + nu + 1] - lat[k + nu]) * tu
            out[base + x] = a + (b - a) * tv
    return out
