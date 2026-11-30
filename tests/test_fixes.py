import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "b2b-ui-designer"
sys.path.insert(0, str(SKILL / "scripts"))
import check_page as cp  # noqa: E402
import contrast as c  # noqa: E402
import fixes as fx  # noqa: E402

SLOPPY = (ROOT / "tests" / "fixtures" / "sloppy.html").read_text()


def png(w, h):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" * (w * 3 + 1) * h)) + chunk(b"IEND", b""))


def rules(res):
    return {i["rule"] for i in res["errors"] + res["warnings"]}


class Suggestions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = cp.check(SLOPPY)

    def test_every_rule_has_a_fix(self):
        rule_ids = set(re.findall(r'rep\.add\("(?:error|warning)", "([a-z0-9-]+)"', (SKILL / "scripts" / "check_page.py").read_text()))
        self.assertEqual(rule_ids - set(fx.FIX), set())

    def test_every_finding_carries_fix_and_autofix(self):
        for item in self.res["errors"] + self.res["warnings"]:
            with self.subTest(item["rule"]):
                self.assertTrue(item["fix"].strip())
                self.assertEqual(item["autofix"], item["rule"] in fx.AUTO)

    def test_contrast_fix_colour_passes(self):
        fixes = [i["fix"] for i in self.res["errors"] if i["rule"] == "a11y-contrast"]
        self.assertTrue(fixes)
        for f in fixes:
            colour = re.search(r"#[0-9a-f]{6}", f).group(0)
            self.assertGreaterEqual(c.ratio(colour, "#ffffff"), 4.5, f)

    def test_fill_alternative_only_for_coloured_backgrounds(self):
        grey = cp.check(cp_page(".x{color:#999;background-color:#fff}"))
        self.assertNotIn("fill", next(i["fix"] for i in grey["errors"] if i["rule"] == "a11y-contrast"))
        button = cp.check(cp_page(".b{color:#fff;background-color:#ffb020}"))
        self.assertIn("fill to #", next(i["fix"] for i in button["errors"] if i["rule"] == "a11y-contrast"))

    def test_dynamic_suggestions(self):
        buzz = next(i for i in self.res["warnings"] if i["rule"] == "slop-buzzwords")
        self.assertIn('"seamless" →', buzz["fix"])
        heading = next(i for i in self.res["warnings"] if i["rule"] == "slop-generic-heading")
        self.assertIn("[audience]", heading["fix"])
        label = next(i for i in self.res["errors"] if i["rule"] == "a11y-label")
        self.assertIn('<label for="email">Email</label>', label["fix"])

    def test_text_output_shows_fixes(self):
        text = cp.to_text(self.res)
        self.assertIn("fix: ", text)
        self.assertIn("(--fix can do this)", text)


def cp_page(css):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>T</title><style>{css}</style></head><body><main><h1>T</h1></main></body></html>')


class AutoFix(unittest.TestCase):
    def test_sloppy_page(self):
        fixed, changes, after = cp.fix_page(SLOPPY)
        done = {ch["rule"] for ch in changes}
        for r in ("html-doctype", "html-lang", "html-charset", "html-viewport", "perf-fonts", "perf-blocking-script",
                  "css-100vh", "motion-reduced", "motion-autoplay", "b2b-form-autocomplete"):
            self.assertIn(r, done, r)
        left = rules(after)
        for r in ("html-doctype", "html-lang", "html-charset", "html-viewport", "perf-blocking-script", "css-100vh",
                  "motion-reduced", "motion-autoplay"):
            self.assertNotIn(r, left, r)
        # judgement calls stay with a person
        for r in ("a11y-img-alt", "a11y-label", "a11y-contrast", "slop-buzzwords", "slop-gradient", "b2b-proof"):
            self.assertIn(r, left, r)
        self.assertIn('lang="en"', fixed)
        self.assertIn("display=swap", fixed)
        self.assertIn('src="/analytics.js" defer', fixed)

    def test_idempotent(self):
        once, _, _ = cp.fix_page(SLOPPY)
        twice, changes, _ = cp.fix_page(once)
        self.assertEqual(changes, [])
        self.assertEqual(once, twice)

    def test_clean_examples_unchanged(self):
        for ex in sorted((SKILL / "examples").glob("*.html")):
            html = ex.read_text()
            fixed, changes, _ = cp.fix_page(html, ex.parent)
            with self.subTest(ex.name):
                self.assertEqual(changes, [])
                self.assertEqual(fixed, html)

    def test_images(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "hero.png").write_bytes(png(40, 20))
            (Path(d) / "below.png").write_bytes(png(12, 8))
            html = cp_page("").replace("<main><h1>T</h1></main>", (
                '<main><section data-section="hero"><h1>T</h1><img src="hero.png" alt="" loading="lazy"></section>'
                '<section data-section="proof"><img src="below.png" alt=""><img src="https://cdn.example/x.png" alt=""></section></main>'))
            fixed, changes, after = cp.fix_page(html, d)
        self.assertRegex(fixed, r'<img src="hero.png" alt="" fetchpriority="high" width="40" height="20">')
        self.assertRegex(fixed, r'<img src="below.png" alt="" loading="lazy" decoding="async" width="12" height="8">')
        self.assertRegex(fixed, r'<img src="https://cdn.example/x.png" alt="" loading="lazy" decoding="async">')
        self.assertNotIn("perf-lazy-hero", rules(after))
        self.assertNotIn("perf-lazy-below", rules(after))

    def test_preconnect_untouched(self):
        html = cp_page("").replace("<title>", '<link rel="preconnect" href="https://fonts.googleapis.com"><title>')
        self.assertEqual(fx.apply(html)[1], [])

    def test_nothing_inside_scripts_or_comments(self):
        html = cp_page("") + '<!-- <img src="a.png"> --><script>const t = "<img src=b.png>";</script>'
        fixed, changes = fx.apply(html)
        self.assertEqual(changes, [])


class ImageSize(unittest.TestCase):
    def check(self, data, expected):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(data)
        try:
            self.assertEqual(fx.image_size(f.name), expected)
        finally:
            Path(f.name).unlink()

    def test_png(self):
        self.check(png(321, 123), (321, 123))

    def test_gif(self):
        self.check(b"GIF89a" + struct.pack("<HH", 64, 48) + b"\x00" * 20, (64, 48))

    def test_jpeg(self):
        app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + b"\x00" * 9
        sof = b"\xff\xc0" + struct.pack(">HBHH", 17, 8, 300, 640) + b"\x03" + b"\x00" * 9
        self.check(b"\xff\xd8" + app0 + sof + b"\xff\xd9", (640, 300))

    def test_webp_vp8x(self):
        body = b"VP8X" + struct.pack("<I", 10) + b"\x00" * 4 + (799).to_bytes(3, "little") + (599).to_bytes(3, "little")
        self.check(b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body, (800, 600))

    def test_unknown(self):
        self.check(b"not an image", None)


class Cli(unittest.TestCase):
    def test_fix_writes_copy_and_keeps_original(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "page.html"
            src.write_text(SLOPPY)
            cp.main([str(src), "--fix"])
            self.assertEqual(src.read_text(), SLOPPY)
            self.assertIn("<!doctype html>", (Path(d) / "page.fixed.html").read_text())
            cp.main([str(src), "--fix", "--in-place"])
            self.assertNotEqual(src.read_text(), SLOPPY)


if __name__ == "__main__":
    unittest.main()
