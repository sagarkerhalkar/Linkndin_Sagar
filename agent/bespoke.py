"""One-off pictures: every post gets a drawing made only for it, never a template used again (his rule: 'new design in every post').

A design is a small piece of HTML with its own <style>; several pages separated by <!--page--> become a moving picture.
His photos are used through {{names}} from PHOTOS, so a design can't reach any other file or website."""
import re
from pathlib import Path

from PIL import Image

from . import premium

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


def pages_of(source):
    """html source -> ([page], css); refuses anything that could load or run something."""
    if re.search(r"<\s*(script|iframe|object|embed|link|meta|base|form)\b|\bon\w+\s*=|javascript:|@import|https?:(?!//www\.w3\.org/)|file:", source, re.I):
        raise ValueError("design may only hold plain HTML, CSS and inline SVG")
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
    if name not in source or "{{" not in source:
        raise ValueError("his name and his photo belong in every picture")
    return premium.shoot(*pages_of(source))


def render(out, v, name):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shots = draw(v.get("html") or (ROOT / v["file"]).read_text(encoding="utf-8"), name)
    if v.get("more"):  # a drawn cover and pages set by code, each with its own styles
        shots += premium.shoot(*pages_of(v["more"]))
    if v.get("kind") == "swipe":
        shots[0].save(out, quality=95)
        pdf = out.with_suffix(".pdf")
        shots[0].save(pdf, save_all=True, append_images=shots[1:], resolution=150, quality=92)
        return pdf
    shots[-1].save(out, quality=95)
    if len(shots) == 1:
        return out
    pal = shots[-1].resize((864, 1080)).quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    frames = [s.resize((864, 1080), Image.LANCZOS).quantize(palette=pal, dither=Image.Dither.NONE) for s in shots]
    gif = out.with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=[1100] + [650] * (len(frames) - 2) + [5000], loop=0)
    return gif
