# Palimpsest Canvas

A generative work about memory and replacement. Abstract compositions are laid on a sheet of parchment one after another. Before each new one, the previous surface is scraped away, unevenly and never completely, so every earlier work still shows faintly beneath the newest one.

![The sheet after twelve works](docs/palimpsest.png)

## The idea

Parchment was expensive. In the Middle Ages, old manuscripts were often washed and scraped so the leaf could be written on again, yet the earlier text tended to survive as a faint trace under the new one. Such a reused leaf is called a palimpsest.

This piece applies that practice to abstract images. Each new work replaces the previous one, but replacement is never clean: fragments survive where the blade missed, pigment has sunk into the leaf, and the oldest works linger as pale strata. The result is less a single picture than a record of everything that was covered.

## How it works

- **The leaf.** A warm parchment ground is generated with broad stains, fine mottling, fibres, follicle specks, a few foxing spots, darker edges and faint ruling lines.
- **The works.** Six families of abstract composition, each a homage rather than a copy: soft stacked colour fields (after Mark Rothko), nested squares (after Josef Albers), pale bands and ruled graphite lines (after Agnes Martin), split discs and concentric arcs (after the geometric works of Hilma af Klint), and vertical bands. Colours come from a palette of historical pigments such as ultramarine, vermilion, verdigris, lead-tin yellow and madder. Two consecutive works never share a family or a colour scheme.
- **The scraping.** Before each new work, everything already on the leaf is scraped. The strength of the scraping varies across the sheet: broad uneven passes, directional blade marks, patches the blade missed, and areas where the leaf holds ink stubbornly for every scraping. What remains of the old paint browns slightly, and the leaf itself is abraded along the marks.
- **The paint.** A new work is laid partly as body colour and partly as a glaze, so what lies beneath tints it. A small share of every paint sinks into the leaf and is never scraped off.
- **Determinism.** Everything is derived from a seed. The same seed and number of layers always give the same images.

## Excavation

Because every operation is known, the work can be taken apart again. The excavation sheet shows the final surface next to each work on its own and what survives of it, with the share of its paint that still shows. Survival is drawn slightly lifted so that faint remains are visible; the percentages are not.

![Each layer alone and what survives of it](docs/excavation.png)

The strata image shows the same sheet at intermediate depths.

![The sheet after four, eight and twelve works](docs/strata.png)

## Running it

Requires Python 3.10 or newer. There are no dependencies to install.

Render a sheet, its excavation and two intermediate states:

```sh
PYTHONPATH=src python3 -m palimpsest_canvas render --seed 23 --layers 12 -o out
```

This writes `palimpsest.png`, `excavation.png`, `strata.png` and `state-NN.png` files to `out/`. A full render at the default size takes around half a minute.

Open the local viewer, where each click scrapes the sheet and lays a new work over it:

```sh
PYTHONPATH=src python3 -m palimpsest_canvas serve
```

Then open http://127.0.0.1:8770/ in a browser. The viewer can also show the excavation of the current sheet. A sheet can take at most 36 works.

Regenerate the images in `docs/`:

```sh
PYTHONPATH=src python3 -m palimpsest_canvas docs
```

The project can also be installed with `pip install .`, which provides the `palimpsest-canvas` command.

## Tests

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```

## Privacy and security

Rendering reads no input other than the seed and writes only the requested PNG files, which contain image data and no metadata. The viewer listens on `127.0.0.1` only, uses no JavaScript and no cookies, keeps no logs and holds its single sheet in memory. See [SECURITY.md](SECURITY.md) for details.

## Project layout

```
src/palimpsest_canvas/
  palimpsest.py   the leaf, the scraping and the laying of each work
  compose.py      the six families of abstract composition
  pigments.py     historical pigment palette
  noise.py        value noise and blade-mark fields
  sheets.py       excavation sheet and strata strip
  render.py       rendering to files
  raster.py       image helpers
  font.py         small pixel font for labels
  pngutil.py      minimal PNG encoder
  pages.py        HTML pages for the viewer
  server.py       local HTTP viewer
  cli.py          command line
tests/            unit tests
docs/             images used in this README
```
