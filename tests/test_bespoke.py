"""One-off designs: they draw, they can't load anything from outside, and his photo is never enlarged into a blur.
Run: python -m unittest discover tests"""
import tempfile
import unittest
from pathlib import Path

from agent import bespoke, visuals
from tests.test_premium import has_chrome

IMG = "<img src='{{headshot}}' style='width:%dpx'>"


class BespokeTest(unittest.TestCase):
    def test_unsafe_or_blurred_designs_are_refused(self):
        for bad in ("<script>1</script>", "<img src='https://x.y/a.png' style='width:9px'>", "<p onclick=1>", "<img src='file:///etc/passwd' style='width:9px'>",
                    "<style>a{background:url(https://x.y)}</style>", IMG % 1400, "<img src='{{headshot}}'>", "<img src='{{nobody}}' style='width:9px'>"):
            with self.assertRaises(ValueError, msg=bad):
                bespoke.pages_of(bad)
        pages, css = bespoke.pages_of("<style>.a{top:0}</style>" + IMG % 600 + "<!--page--><svg xmlns='http://www.w3.org/2000/svg'/>")
        self.assertEqual((len(pages), css), (2, ".a{top:0}"))
        # a lesson shows addresses and settings as words (Day 8, Jenkins: 4 films were lost because of http://localhost:8080)
        self.assertEqual(len(bespoke.pages_of("<p>Open http://localhost:8080, file: Jenkinsfile, online = true</p>")[0]), 1)
        with self.assertRaisesRegex(ValueError, "https: in src= of <img>"):  # the next try must know what to change
            bespoke.pages_of("<img src='https://x.y/a.png' style='width:9px'>")

    @unittest.skipUnless(has_chrome(), "needs Chrome")
    def test_every_saved_design_draws(self):
        with tempfile.TemporaryDirectory() as t:
            for f in sorted((bespoke.ROOT / "assets" / "bespoke").glob("*.html")):
                out = visuals.render_visual(Path(t) / f"{f.stem}.jpg", {"type": "bespoke", "file": str(f.relative_to(bespoke.ROOT))}, "Sagar Kerhalkar", "", None)
                self.assertTrue(Path(out).exists())
                self.assertEqual(Path(out).suffix, ".gif" if "<!--page-->" in f.read_text() else ".jpg")
            with self.assertRaises(ValueError):  # his name and photo are part of every picture
                bespoke.render(Path(t) / "x.jpg", {"html": "<p>hi</p>"}, "Sagar Kerhalkar")


if __name__ == "__main__":
    unittest.main()
