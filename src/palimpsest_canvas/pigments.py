"""A palette of historical pigments, approximated in sRGB."""

from __future__ import annotations

Color = tuple[float, float, float]

PIGMENTS: dict[str, Color] = {
    "ultramarine": (36, 60, 138),
    "azurite": (56, 98, 148),
    "indigo": (38, 46, 76),
    "vermilion": (196, 62, 40),
    "red ochre": (156, 72, 46),
    "madder": (164, 58, 78),
    "rose madder": (206, 132, 128),
    "yellow ochre": (200, 148, 62),
    "lead-tin yellow": (226, 194, 96),
    "saffron": (222, 160, 58),
    "verdigris": (58, 128, 112),
    "malachite": (82, 138, 92),
    "terre verte": (118, 132, 100),
    "burnt umber": (98, 68, 48),
    "lamp black": (40, 37, 36),
    "lead white": (238, 231, 216),
}

# Groups that tend to sit well together; a layer draws its colours from one.
SCHEMES: tuple[tuple[str, ...], ...] = (
    ("ultramarine", "vermilion", "lead-tin yellow", "lead white"),
    ("indigo", "rose madder", "burnt umber", "yellow ochre"),
    ("red ochre", "madder", "saffron", "lamp black"),
    ("verdigris", "red ochre", "lead white", "burnt umber"),
    ("azurite", "yellow ochre", "terre verte", "madder"),
    ("malachite", "vermilion", "lamp black", "lead-tin yellow"),
    ("madder", "indigo", "saffron", "verdigris"),
    ("terre verte", "rose madder", "burnt umber", "lead white"),
    ("lamp black", "vermilion", "lead white", "yellow ochre"),
    ("ultramarine", "saffron", "madder", "terre verte"),
)


def mix(a: Color, b: Color, t: float) -> Color:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def tint(name: str, t: float) -> Color:
    """Mix a pigment with lead white."""
    return mix(PIGMENTS[name], PIGMENTS["lead white"], t)
