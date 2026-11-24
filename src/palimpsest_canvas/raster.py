"""Small helpers for images held as three flat lists of floats (0-255)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Image:
    width: int
    height: int
    r: list[float]
    g: list[float]
    b: list[float]

    @classmethod
    def filled(cls, width: int, height: int, color) -> "Image":
        n = width * height
        return cls(width, height, [float(color[0])] * n, [float(color[1])] * n, [float(color[2])] * n)

    def copy(self) -> "Image":
        return Image(self.width, self.height, list(self.r), list(self.g), list(self.b))

    def channels(self):
        return (self.r, self.g, self.b)

    def to_bytes(self) -> bytes:
        out = bytearray(self.width * self.height * 3)
        for ch, src in enumerate(self.channels()):
            out[ch::3] = bytes(0 if v < 0 else 255 if v > 255 else int(v + 0.5) for v in src)
        return bytes(out)

    def paste(self, other: "Image", x0: int, y0: int, mask: list[float] | None = None) -> None:
        """Copy ``other`` into this image at (x0, y0), optionally through a coverage mask."""
        for y in range(other.height):
            ty = y0 + y
            if ty < 0 or ty >= self.height:
                continue
            xa = max(0, -x0)
            xb = min(other.width, self.width - x0)
            if xb <= xa:
                continue
            s0 = y * other.width
            d0 = ty * self.width + x0
            for dst, src in zip(self.channels(), other.channels()):
                if mask is None:
                    dst[d0 + xa:d0 + xb] = src[s0 + xa:s0 + xb]
                else:
                    seg = dst[d0 + xa:d0 + xb]
                    dst[d0 + xa:d0 + xb] = [
                        d + (s - d) * m for d, s, m in zip(seg, src[s0 + xa:s0 + xb], mask[s0 + xa:s0 + xb])
                    ]

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, color, alpha: float = 1.0) -> None:
        x0, x1 = max(0, x0), min(self.width, x1)
        y0, y1 = max(0, y0), min(self.height, y1)
        for y in range(y0, y1):
            a = y * self.width + x0
            b = y * self.width + x1
            for dst, c in zip(self.channels(), color):
                if alpha >= 1.0:
                    dst[a:b] = [float(c)] * (x1 - x0)
                else:
                    dst[a:b] = [d + (c - d) * alpha for d in dst[a:b]]


def downsample(values: list[float], width: int, height: int, factor: int) -> list[float]:
    """Box-filter a field by an integer factor."""
    ow, oh = width // factor, height // factor
    inv = 1.0 / (factor * factor)
    out = []
    for oy in range(oh):
        acc = [0.0] * ow
        for dy in range(factor):
            row = values[(oy * factor + dy) * width:(oy * factor + dy) * width + ow * factor]
            for dx in range(factor):
                acc = [a + v for a, v in zip(acc, row[dx::factor])]
        out.extend(a * inv for a in acc)
    return out


def downsample_image(img: Image, factor: int) -> Image:
    return Image(
        img.width // factor,
        img.height // factor,
        *(downsample(ch, img.width, img.height, factor) for ch in img.channels()),
    )
