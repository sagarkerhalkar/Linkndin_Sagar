"""Builds the 1200x1200 branded image with your photo."""
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

W = H = 1200
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu/", "C:/Windows/Fonts/", "/Library/Fonts/"]

THEMES = {  # background top, background bottom, accent
    "ai_it_news": ((14, 10, 40), (52, 20, 90), (170, 110, 255)),
    "cloud": ((6, 28, 60), (10, 70, 120), (0, 170, 255)),
    "devops_tools": ((8, 30, 34), (10, 80, 80), (0, 210, 170)),
    "devops_culture": ((12, 24, 60), (25, 50, 110), (0, 160, 255)),
    "infra_softdev": ((20, 20, 26), (45, 50, 70), (255, 160, 40)),
    "devops_news": ((40, 10, 20), (90, 25, 45), (255, 90, 110)),
    "nexttoppers": ((30, 20, 6), (80, 50, 10), (255, 190, 40)),
}


def _font(bold, size):
    names = ["DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"] if bold else ["DejaVuSans.ttf", "arial.ttf", "Arial.ttf"]
    for d in FONT_DIRS:
        for n in names:
            p = Path(d) / n
            if p.exists():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size)


def _fit_lines(draw, text, bold, max_w, start_size, max_lines):
    size = start_size
    while size > 30:
        f = _font(bold, size)
        for width in range(40, 8, -1):
            lines = textwrap.wrap(text, width, break_on_hyphens=False)
            if all(draw.textlength(l, font=f) <= max_w for l in lines):
                break
        if len(lines) <= max_lines:
            return f, lines, size
        size -= 6
    return f, lines[:max_lines], size


def make_image(out_path, topic_key, tag, headline, subline, name, title, photo_path=None):
    top, bottom, accent = THEMES.get(topic_key, THEMES["devops_culture"])
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    grid = tuple(min(255, c + 14) for c in top)
    for i in range(0, W, 60):
        d.line([(i, 0), (i, H)], fill=grid)
        d.line([(0, i), (W, i)], fill=grid)
    d.rectangle([0, 0, W, 14], fill=accent)
    d.rectangle([0, H - 14, W, H], fill=accent)

    tf = _font(True, 30)
    tw = d.textlength(tag, font=tf)
    d.rounded_rectangle([70, 80, 70 + tw + 40, 135], radius=27, fill=accent)
    d.text((90, 88), tag, font=tf, fill="white")

    hf, hlines, hs = _fit_lines(d, headline, True, W - 140, 84, 4)
    y = 180
    for l in hlines:
        d.text((70, y), l, font=hf, fill="white")
        y += int(hs * 1.18)
    y += 20
    sf, slines, ss = _fit_lines(d, subline, False, W - 140, 38, 3)
    for l in slines:
        d.text((70, y), l, font=sf, fill=(205, 215, 235))
        y += int(ss * 1.35)

    cx, cy, r = W - 260, H - 300, 190
    d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=accent)
    if photo_path and Path(photo_path).exists():
        p = ImageOps.fit(ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB"), (2 * r, 2 * r), centering=(0.5, 0.35))
        mask = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 2 * r, 2 * r], fill=255)
        img.paste(p, (cx - r, cy - r), mask)
    else:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(70, 80, 110))
        d.text((cx, cy), "YOUR\nPHOTO", font=_font(True, 44), fill="white", anchor="mm", align="center")

    d.text((70, H - 200), name, font=_font(True, 46), fill="white")
    d.text((70, H - 140), title, font=_font(False, 32), fill=(205, 215, 235))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=95)
    return out_path
