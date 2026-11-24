import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from palimpsest_canvas import MAX_LAYERS
from palimpsest_canvas.compose import FAMILIES, LayerSpec, make_spec, render_layer
from palimpsest_canvas.font import percent, roman, text_width
from palimpsest_canvas.noise import fbm, streaks
from palimpsest_canvas.palimpsest import THUMB, Palimpsest, present, scrape_field
from palimpsest_canvas.pngutil import encode_png
from palimpsest_canvas.raster import Image, downsample
from palimpsest_canvas.render import default_states, render_all
from palimpsest_canvas.sheets import excavation_sheet, states_strip, strata_cards

W, H = 120, 150


def chunks(png: bytes):
    pos, out = 8, []
    while pos < len(png):
        (length,) = struct.unpack(">I", png[pos:pos + 4])
        out.append(png[pos + 4:pos + 8])
        pos += 12 + length
    return out


class PngTest(unittest.TestCase):
    def test_only_image_chunks(self):
        png = encode_png(2, 1, bytes([255, 0, 0, 0, 0, 255]))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(chunks(png), [b"IHDR", b"IDAT", b"IEND"])

    def test_pixels_round_trip(self):
        data = bytes(range(18))
        png = encode_png(3, 2, data)
        idat = png[8 + 25 + 8:-12]
        raw = zlib.decompress(idat)
        self.assertEqual(raw, b"\x00" + data[:9] + b"\x00" + data[9:])

    def test_rejects_bad_sizes(self):
        with self.assertRaises(ValueError):
            encode_png(0, 1, b"")
        with self.assertRaises(ValueError):
            encode_png(2, 2, b"\x00" * 5)


class NoiseTest(unittest.TestCase):
    def test_fbm_range_and_determinism(self):
        a = fbm(40, 30, 10, 3, "x")
        self.assertEqual(a, fbm(40, 30, 10, 3, "x"))
        self.assertNotEqual(a, fbm(40, 30, 10, 3, "y"))
        self.assertTrue(all(0.0 <= v <= 1.0 for v in a))
        self.assertEqual(len(a), 1200)

    def test_streaks_are_anisotropic(self):
        f = streaks(80, 80, 0.0, 60.0, 2.0, "s")
        along = sum(abs(f[40 * 80 + x] - f[40 * 80 + x + 1]) for x in range(79))
        across = sum(abs(f[y * 80 + 40] - f[(y + 1) * 80 + 40]) for y in range(79))
        self.assertGreater(across, along * 3)


class ComposeTest(unittest.TestCase):
    def test_spec_is_deterministic(self):
        self.assertEqual(make_spec(5, 3), make_spec(5, 3))
        self.assertNotEqual(make_spec(5, 3), make_spec(6, 3))

    def test_family_changes_between_consecutive_layers(self):
        prev = None
        for i in range(30):
            spec = make_spec(9, i, prev)
            if prev is not None:
                self.assertNotEqual(spec.family, prev.family)
                self.assertNotEqual(spec.scheme, prev.scheme)
            prev = spec

    def test_every_family_renders_inside_bounds(self):
        for family in FAMILIES:
            spec = LayerSpec(0, family, make_spec(1, 0).scheme, 0.9, f"t:{family}")
            r, g, b, a = render_layer(spec, W, H)
            self.assertEqual(len(a), W * H)
            self.assertTrue(all(0.0 <= v <= 1.0 + 1e-9 for v in a), family)
            self.assertGreater(sum(a) / len(a), 0.05, family)
            covered = [i for i, v in enumerate(a) if v > 0.1]
            self.assertTrue(all(-1 <= r[i] <= 256 for i in covered), family)

    def test_roman(self):
        self.assertEqual([roman(n) for n in (1, 4, 9, 12, 36)], ["I", "IV", "IX", "XII", "XXXVI"])
        self.assertGreater(text_width("XII", 2), text_width("I", 2))

    def test_percent(self):
        self.assertEqual(percent(0.004), "0.4%")
        self.assertEqual(percent(0.0), "0.0%")
        self.assertEqual(percent(0.537), "54%")
        self.assertEqual(percent(1.0), "100%")


class PalimpsestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Palimpsest(11, W, H)
        cls.states = []
        for _ in range(5):
            cls.p.add_layer()
            cls.states.append(cls.p.snapshot())

    def test_deterministic(self):
        q = Palimpsest(11, W, H)
        for _ in range(5):
            q.add_layer()
        self.assertEqual(q.surface.to_bytes(), self.p.surface.to_bytes())

    def test_seed_changes_the_work(self):
        q = Palimpsest(12, W, H)
        q.add_layer()
        self.assertNotEqual(q.surface.to_bytes(), self.states[0].to_bytes())

    def test_each_layer_changes_the_surface(self):
        for a, b in zip(self.states, self.states[1:]):
            self.assertNotEqual(a.to_bytes(), b.to_bytes())

    def test_scrape_field_is_uneven(self):
        s, marks = scrape_field(3, 1, W, H)
        self.assertTrue(all(0.0 <= v <= 0.97 for v in s))
        self.assertLess(min(s), 0.2)
        self.assertGreater(max(s), 0.5)
        self.assertEqual(len(marks), W * H)

    def test_survival_fades_with_age(self):
        surv = self.p.survival()
        self.assertEqual(len(surv), 5)
        shares = []
        for st, w in zip(self.p.strata, surv):
            laid = sum(st.alpha) / 255.0
            shares.append(sum(w) / laid)
            self.assertTrue(all(0.0 <= v <= 1.0 + 1e-9 for v in w))
        self.assertAlmostEqual(shares[-1], 1.0, places=2)
        self.assertLess(shares[0], shares[-1])
        self.assertGreater(shares[0], 0.0)

    def test_old_layers_still_show(self):
        # Some pixels of the first layer survive noticeably, where the blade missed.
        first = self.p.survival()[0]
        self.assertGreater(max(first), 0.05)

    def test_layer_cap(self):
        q = Palimpsest(1, 20, 25)
        for _ in range(MAX_LAYERS):
            q.add_layer()
        with self.assertRaises(ValueError):
            q.add_layer()

    def test_size_must_fit_thumbnails(self):
        with self.assertRaises(ValueError):
            Palimpsest(1, 121, 150)

    def test_sheets(self):
        cards = strata_cards(self.p)
        self.assertEqual(len(cards), 5)
        for alone, survives, share in cards:
            self.assertEqual((alone.width, alone.height), (W // THUMB, H // THUMB))
            self.assertEqual((survives.width, survives.height), (W // THUMB, H // THUMB))
            self.assertTrue(0.0 <= share <= 1.0001)
        sheet = excavation_sheet(self.p)
        self.assertGreater(sheet.width, W)
        strip = states_strip([(1, self.states[0]), (5, self.states[4])], 11)
        self.assertGreater(strip.width, strip.height)
        framed = present(self.p.surface, 11, 10)
        self.assertEqual((framed.width, framed.height), (W + 20, H + 20))


class RasterTest(unittest.TestCase):
    def test_downsample_averages(self):
        self.assertEqual(downsample([0, 2, 4, 6, 1, 1, 1, 1], 4, 2, 2), [1.0, 3.0])

    def test_to_bytes_clamps(self):
        img = Image(2, 1, [-5.0, 300.0], [10.4, 10.6], [0.0, 255.0])
        self.assertEqual(img.to_bytes(), bytes([0, 10, 0, 255, 11, 255]))


class RenderAllTest(unittest.TestCase):
    def test_default_states(self):
        self.assertEqual(default_states(12), (4, 8))
        self.assertEqual(default_states(1), ())

    def test_layers_bounds(self):
        with self.assertRaises(ValueError):
            render_all(1, 0, ".")
        with self.assertRaises(ValueError):
            render_all(1, MAX_LAYERS + 1, ".")

    def test_writes_png_files(self):
        import palimpsest_canvas.render as render

        original = render.Palimpsest
        render.Palimpsest = lambda seed: original(seed, W, H)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                paths = render_all(4, 3, tmp)
                names = sorted(Path(p).name for p in paths)
                self.assertEqual(names, ["excavation.png", "palimpsest.png", "state-01.png", "state-02.png", "strata.png"])
                for p in paths:
                    data = Path(p).read_bytes()
                    self.assertEqual(chunks(data), [b"IHDR", b"IDAT", b"IEND"])
        finally:
            render.Palimpsest = original


if __name__ == "__main__":
    unittest.main()
