"""One-off pictures: every post gets a drawing made only for it, never a template used again (his rule: 'new design in every post').

A design is a small piece of HTML with its own <style>; one page with data-film becomes a film (see film.py).
His photos are used through {{names}} from PHOTOS, so a design can't reach any other file or website."""
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

from . import film, premium

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = {  # name -> (file, largest width in px at which his face stays sharp, what it shows)
    "headshot": (ROOT / "assets/brand/portrait.png", 1230, "cut-out head and shoulders, black polo, serious (1230x1146). The shoulders end "
                 "at the side edges, so cover the lowest quarter or let the canvas or a frame cut it there; never cut the head or an ear"),
    "cables": (ROOT / "assets/photos/photo-012.jpg", 1100, "real photo 964x1280, use it whole and at most 964 px wide: he kneels between cables, plugs and a router "
               "before an event and smiles; face at x 45%, y 41%; other people behind him in the upper left"),
    # his photos of 31 Dec, looked at one by one at full size. Frames only: a cut-out can take away hair or an ear.
    **{f"photo-{n}": (ROOT / f"assets/photos/photo-{n}.jpg", w, "real photo, only in a frame (box with overflow:hidden), never cut out: " + t) for n, w, t in (
        ("026", 960, "960x1280 selfie in a red and gold hall, black embroidered kurta, dark glasses; his head is at x 38-85%, y 36-76%, so keep the right half"),
        ("029", 964, "964x1280, stands at a hill viewpoint at sunset, brown sweater; whole and large only, his face is small (x 45-57%, y 26-37%)"),
        ("034", 577, "577x1280, stands in a conference hall, checked jacket, striped shirt; whole and large only, face at x 28-48%, y 27-38%"),
        ("036", 961, "961x1280, garden at night, checked jacket, blue shirt, hands in pockets, slight smile; crop to x 15-75%, y 5-60% at most, face at x 36-50%, y 10-26%"),
        ("043", 960, "960x1280 close portrait, checked jacket, blue shirt, serious; head at x 25-66%, y 9-52%"),
        ("044", 960, "960x1280 close portrait, checked jacket, blue shirt, looks straight at you; head at x 28-70%, y 2-49%"),
        ("048", 961, "961x1280, turquoise striped T-shirt, hills behind, friendly, casual; head at x 36-63%, y 32-64%"),
        ("051", 958, "958x1280, plain light wall, pale blue shirt, warm smile, from the waist up; head at x 32-57%, y 7-36%; hide the lowest 10% (camera mark)"))},
}  # not used: standing photos where his face is small, and dark or blurred ones. Enlarged or cut out, his face was blurred and an ear was cut (his complaint, 31 Dec)


def photos():
    """The photos a design may use. A photo he sends later joins when it was rated 7 or better; it is used in a frame, never cut out."""
    import json
    out = dict(PHOTOS)
    try:
        q = json.loads((ROOT / "data" / "state.json").read_text(encoding="utf-8")).get("photo_quality", {})
    except (OSError, ValueError):
        q = {}
    for f, r in q.items():
        p, n = ROOT / f, re.search(r"photo-(\d+)", f)
        if n and int(n.group(1)) > 55 and r.get("score", 0) >= 7 and p.exists():  # up to 55: chosen by hand above
            with Image.open(p) as im:
                w, h = im.size
            if min(w, h) >= 900:
                out[p.stem] = (p, w, f"real photo {w}x{h}, only in a frame, never cut out: {r.get('reason', '')[:200]}")
    return out


class _Parts(HTMLParser):
    """Collects what a page would load or run. Words and code shown on the page are free: a lesson may show http://localhost:8080."""
    TAGS = {"script", "iframe", "object", "embed", "link", "meta", "base", "form"}
    LOADS = re.compile(r"javascript:|@import|https?:(?!//www\.w3\.org/)|file:", re.I)

    def __init__(self):
        super().__init__()
        self.bad, self.css = [], False

    def handle_starttag(self, tag, attrs):
        self.css = tag == "style"
        if tag in self.TAGS:
            self.bad.append(f"<{tag}>")
        for k, v in attrs:
            if k.startswith("on"):
                self.bad.append(f"{k}= in <{tag}>")
            elif self.LOADS.search(v or ""):
                self.bad.append(f"{self.LOADS.search(v)[0]} in {k}= of <{tag}>")

    def handle_endtag(self, tag):
        self.css = False

    def handle_data(self, data):
        if self.css and self.LOADS.search(data):
            self.bad.append(f"{self.LOADS.search(data)[0]} in <style>")


def pages_of(source):
    """html source -> ([page], css); refuses anything that could load or run something."""
    parts = _Parts()
    parts.feed(source)
    parts.close()
    hidden = re.search(r"<\s*(script|iframe|object|embed)\b", source, re.I)
    if parts.bad or hidden:
        raise ValueError("design may only hold plain HTML, CSS and inline SVG, not allowed: " + ", ".join(dict.fromkeys(parts.bad or [hidden[0]])) [:200])
    known = photos()
    for tag in re.findall(r"<img[^>]*>", source, re.I):  # a photo larger than its file is a blurred face
        m, w = re.search(r"\{\{([\w-]+)\}\}", tag), re.search(r"[;'\"\s]width:\s*(\d+)px", tag)
        if not m or m.group(1) not in known or not w or int(w.group(1)) > known[m.group(1)][1]:
            raise ValueError("every photo needs a width in px, no larger than the photo itself: " + tag[:120])
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", source, re.S | re.I))
    body = re.sub(r"<style[^>]*>.*?</style>", "", source, flags=re.S | re.I)

    def fill(s):
        def one(m):
            if m.group(1) not in known:
                raise ValueError("unknown photo " + m.group(1))
            return known[m.group(1)][0].as_uri()
        return re.sub(r"\{\{([\w-]+)\}\}", one, s)
    return [fill(p) for p in body.split("<!--page-->") if p.strip()], fill(css)


def draw(source, name):
    """-> pictures: the pages, or 12 moments of a film"""
    if name not in source or "{{" not in source:
        raise ValueError("his name and his photo belong in every picture")
    pages, css = pages_of(source)
    length = film.seconds(source)
    if not length:
        return premium.shoot(pages, css)
    if len(pages) != 1 or length < 8:
        raise ValueError("a film is ONE page and lasts at least 8 seconds")
    return list(film.pictures(pages[0], css, [round((k + .5) * length / 12, 2) for k in range(12)]))


def render(out, v, name):
    """The finished file next to `out` (a still .jpg): .mp4 for a film, .gif for a few pages, else the still itself. Never a PDF: he
    said nobody reads it (31 Dec 2026)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if v.get("film"):  # filmed before and looked at; the still is its last picture, the sheet to save
        shutil.copy(ROOT / v["film"], out.with_suffix(".mp4"))
        shutil.copy((ROOT / v["film"]).with_suffix(".jpg"), out)
        return out.with_suffix(".mp4")
    source = v.get("html") or (ROOT / v["file"]).read_text(encoding="utf-8")
    pages, css = pages_of(source)
    tail = premium.shoot(*pages_of(v["more"])) if v.get("more") else []  # the whole sheet, set by code
    if film.seconds(source):
        draw(source, name)  # same checks as when it was made
        from . import writer
        mp4 = writer.serve_while(lambda: film.video(pages[0], css, out, tail=tail))  # takes minutes
        (tail or list(film.pictures(pages[0], css, [film.seconds(source) - .05])))[-1].save(out, quality=95)
        return mp4
    shots = draw(source, name) + tail
    shots[-1].save(out, quality=95)
    if len(shots) == 1:
        return out
    if v.get("kind") == "swipe":  # drawn as pages before that day: each page long enough to read
        ms = [4000] * (len(shots) - 1) + [7000]
    else:
        ms = [1100] + [650] * (len(shots) - 2) + [5000]
    frames = [s.resize((864, 1080), Image.LANCZOS).quantize(colors=256, kmeans=2) for s in shots]
    gif = out.with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=ms, loop=0)
    return gif
