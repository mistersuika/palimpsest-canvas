"""HTML pages for the local viewer. No scripts; every dynamic value is a number."""

from __future__ import annotations

import base64
from html import escape

from . import MAX_LAYERS
from .font import roman

STYLE = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: #1e1c1b; color: #e2d6bc; font: 16px/1.55 Georgia, "Times New Roman", serif; }
main { max-width: 1180px; margin: 0 auto; padding: 40px 28px 56px; }
h1 { font-weight: normal; font-size: 26px; letter-spacing: 0.06em; margin: 0 0 6px; }
p { margin: 0 0 14px; color: #b9ad95; max-width: 640px; }
.sheet { display: flex; gap: 40px; align-items: flex-start; flex-wrap: wrap; }
.sheet img { display: block; max-width: 100%; height: auto; }
.side { flex: 1 1 260px; min-width: 240px; padding-top: 24px; }
.depth { font-size: 44px; letter-spacing: 0.08em; color: #e2d6bc; margin: 0 0 4px; }
.muted { color: #8c826f; font-size: 14px; }
form { margin: 0 0 12px; }
button, a.button { display: inline-block; font: inherit; font-size: 15px; color: #1e1c1b; background: #e2d6bc;
  border: 0; padding: 10px 18px; cursor: pointer; text-decoration: none; letter-spacing: 0.03em; }
button.quiet, a.quiet { background: transparent; color: #e2d6bc; border: 1px solid #5a5248; }
button:disabled { opacity: 0.4; cursor: default; }
.wide img { display: block; max-width: 100%; height: auto; margin: 24px 0; }
"""


def _img(png: bytes, size: tuple[int, int], alt: str) -> str:
    data = base64.b64encode(png).decode("ascii")
    return f'<img src="data:image/png;base64,{data}" width="{int(size[0])}" height="{int(size[1])}" alt="{escape(alt)}">'


def _page(title: str, body: str) -> bytes:
    return (
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<meta name=\"referrer\" content=\"no-referrer\">"
        f"<title>{escape(title)}</title><link rel=\"stylesheet\" href=\"/style.css\"></head>"
        f"<body><main>{body}</main></body></html>\n"
    ).encode("utf-8")


def sheet_page(depth: int, png: bytes, size: tuple[int, int]) -> bytes:
    full = depth >= MAX_LAYERS
    label = roman(depth) if depth else "&nbsp;"
    if depth == 0:
        status = "A bare leaf. Lay the first work on it."
    elif depth == 1:
        status = "One work. The next will be laid over a scraped trace of it."
    else:
        status = f"{depth} works, each laid over the scraped remains of the ones before."
    if full:
        status += " The parchment cannot take another scraping."
    disabled = " disabled" if full else ""
    excavate = (
        '<p><a class="button quiet" href="/excavation">Excavate the layers</a></p>' if depth else ""
    )
    body = f"""
<h1>Palimpsest</h1>
<p>Each new abstract work is laid over the one before. The old one is scraped away, never completely.</p>
<div class="sheet">
{_img(png, size, f"The parchment after {depth} layers")}
<div class="side">
<div class="depth">{label}</div>
<p>{escape(status)}</p>
<form method="post" action="/add"><input type="hidden" name="layer" value="{int(depth)}">
<button type="submit"{disabled}>Scrape and lay a new work</button></form>
{excavate}
<form method="post" action="/new"><input type="hidden" name="begin" value="1">
<button class="quiet" type="submit">Begin a new parchment</button></form>
<p class="muted">Nothing leaves this computer. The sheet exists only in memory and is lost when the viewer stops.</p>
</div>
</div>
"""
    return _page("Palimpsest", body)


def excavation_page(depth: int, png: bytes, size: tuple[int, int]) -> bytes:
    body = f"""
<h1>Excavation</h1>
<p>Left: the parchment as it is now. Right: each of the {int(depth)} works on its own, beside what is left of it
in the parchment, with the share of its paint that still shows.</p>
<div class="wide">{_img(png, size, "Each layer alone and what survives of it")}</div>
<p><a class="button quiet" href="/">Back to the parchment</a></p>
"""
    return _page("Excavation", body)
