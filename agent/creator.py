"""Creator-style LinkedIn post image: topic headline + key points + YOUR REAL photo (cut out, face unchanged)."""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from .image import THEMES, _fit_lines, _font
from . import studio

W, H = 1080, 1350


def _network(img, accent, rnd):
    """Subtle tech 'network' pattern (nodes + links) behind the text."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(rnd.randint(0, W), rnd.randint(0, int(H * 0.75))) for _ in range(26)]
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            if math.dist(p, q) < 230:
                d.line([p, q], fill=accent + (38,), width=2)
    for p in pts:
        r = rnd.choice([3, 4, 6])
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=accent + (90,))
    img.alpha_composite(layer)


def _person(photo_path, framing):
    person = studio._cutout(photo_path)
    pw, ph = person.size
    if ph / pw > 2.2:  # full-length photo: keep head to waist/thigh
        person = person.crop((0, 0, pw, int(ph * framing)))
        person = person.crop(person.getbbox())
    rgb, a = person.convert("RGB"), person.getchannel("A")
    rgb = studio._white_balance(rgb, a)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.06).filter(ImageFilter.UnsharpMask(2, 60, 3))
    a = a.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    rgb.putalpha(a)
    return rgb


def make_creator_card(out_path, topic_key, tag, headline, points, name, title, photo_path, seed=0, framing=0.6):
    rnd = random.Random(seed)
    top, bottom, accent = THEMES.get(topic_key, THEMES["devops_culture"])
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))
    # big soft accent glow behind the person
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.45, H * 0.35, W * 1.25, H * 1.1], fill=110)
    img = Image.composite(Image.new("RGBA", (W, H), accent + (255,)), img, glow.filter(ImageFilter.GaussianBlur(140)))
    _network(img, accent, rnd)
    d = ImageDraw.Draw(img)

    # person on the right, anchored at the bottom
    if photo_path and Path(photo_path).exists():
        p = _person(photo_path, framing)
        scale = min((H * 0.66) / p.height, (W * 0.52) / p.width)
        p = p.resize((int(p.width * scale), int(p.height * scale)), Image.LANCZOS)
        x, y = W - p.width - 20, H - p.height - 150
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh = Image.new("RGBA", p.size, (0, 0, 0, 110))
        shadow.paste(sh, (x + 12, y + 12), p.getchannel("A"))
        img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
        img.alpha_composite(p, (x, y))

    # tag
    tf = _font(True, 28)
    tw = d.textlength(tag, font=tf)
    d.rounded_rectangle([60, 64, 60 + tw + 36, 116], radius=26, fill=accent + (255,))
    d.text((78, 73), tag, font=tf, fill="white")
    # headline (left, may run full width on top lines)
    hf, lines, hs = _fit_lines(d, headline, True, 600, 76, 5)
    y = 150
    for l in lines:
        d.text((60, y), l, font=hf, fill="white")
        y += int(hs * 1.14)
    d.rectangle([60, y + 14, 150, y + 21], fill=accent + (255,))
    y += 58
    # key points with check badges
    pf = _font(False, 34)
    for pt in points[:3]:
        _, plines, ps = _fit_lines(d, pt, False, 470, 34, 2)
        d.ellipse([60, y + 4, 96, y + 40], fill=accent + (255,))
        d.text((78, y + 22), "✓", font=_font(True, 26), fill="white", anchor="mm")
        for l in plines:
            d.text((114, y), l, font=pf, fill=(225, 232, 245))
            y += int(ps * 1.3)
        y += 22

    # bottom band with name
    band = Image.new("RGBA", (W, 150), (6, 10, 22, 235))
    img.alpha_composite(band, (0, H - 150))
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 150, W, H - 144], fill=accent + (255,))
    d.text((60, H - 122), name, font=_font(True, 44), fill="white")
    d.text((60, H - 66), title, font=_font(False, 30), fill=(205, 215, 235))
    d.text((W - 60, H - 96), "Follow for more  →", font=_font(True, 28), fill=accent + (255,), anchor="rm")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, quality=95)
    return out_path
