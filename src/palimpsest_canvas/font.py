"""A tiny pixel font for the labels of the excavation sheet: Roman numerals, digits, point and %."""

from __future__ import annotations

from .raster import Image

GLYPHS = {
    "I": ("111", "010", "010", "010", "010", "010", "111"),
    "V": ("10001", "10001", "10001", "10001", "01010", "01010", "00100"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "%": ("11001", "11001", "00010", "00100", "01000", "10011", "10011"),
    ".": ("00", "00", "00", "00", "00", "11", "11"),
    " ": ("000",) * 7,
}


def roman(n: int) -> str:
    out = []
    for value, sym in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                       (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out.append(sym)
            n -= value
    return "".join(out)


def text_width(text: str, scale: int) -> int:
    return sum((len(GLYPHS[ch][0]) + 1) * scale for ch in text if ch in GLYPHS) - scale


def draw_text(img: Image, text: str, x: int, y: int, scale: int, color, alpha: float = 1.0) -> None:
    for ch in text:
        glyph = GLYPHS.get(ch)
        if glyph is None:
            continue
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    img.fill_rect(x + gx * scale, y + gy * scale, x + (gx + 1) * scale, y + (gy + 1) * scale, color, alpha)
        x += (len(glyph[0]) + 1) * scale


def percent(share: float) -> str:
    """A share as a percentage, with one decimal below ten so faint remains never read as zero."""
    pct = max(0.0, share) * 100.0
    if pct < 9.95:
        return f"{pct:.1f}%"
    return f"{round(pct)}%"
