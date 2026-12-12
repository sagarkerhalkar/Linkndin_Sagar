"""Builds the 1200x1200 branded image with your photo."""
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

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
    while size >= 24:
        f = _font(bold, size)
        for width in range(40, 8, -1):
            lines = textwrap.wrap(text, width, break_on_hyphens=False)
            if all(draw.textlength(l, font=f) <= max_w for l in lines):
                break
        if len(lines) <= max_lines:
            return f, lines, size
        size -= 6
    lines = lines[:max_lines]
    lines[-1] = lines[-1].rstrip('.,;: ') + '…'
    return f, lines, size


STYLES = ["portrait", "portrait_left", "circle"]


def _background(top, bottom, accent):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    grid = tuple(min(255, c + 12) for c in top)
    for i in range(0, W, 60):
        d.line([(i, 0), (i, H)], fill=grid)
        d.line([(0, i), (W, i)], fill=grid)
    return img


def _load_photo(photo_path, size):
    """Your photo, cropped to `size` and focused on the face area; a neutral silhouette if missing."""
    w, h = size
    if photo_path and Path(photo_path).exists():
        p = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB")
        p = ImageOps.fit(p, (w, h), method=Image.LANCZOS, centering=(0.5, 0.3))
        return ImageEnhance.Contrast(ImageEnhance.Color(p).enhance(1.05)).enhance(1.05)
    p = Image.new("RGB", (w, h), (58, 66, 88))
    d = ImageDraw.Draw(p)
    d.ellipse([w * 0.3, h * 0.18, w * 0.7, h * 0.18 + w * 0.4], fill=(120, 130, 150))
    d.ellipse([w * 0.08, h * 0.55, w * 0.92, h * 1.3], fill=(120, 130, 150))
    d.text((w / 2, h * 0.93), "YOUR PHOTO", font=_font(True, 36), fill="white", anchor="mm")
    return p


def _fade_mask(w, h, fade, side):
    """Opaque photo with a soft fade on one side, so it blends into the background."""
    m = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(m)
    for x in range(fade):
        a = int(255 * (x / fade) ** 1.6)
        xx = x if side == "left" else w - 1 - x
        d.line([(xx, 0), (xx, h)], fill=a)
    return m


def _text_block(d, x, y, max_w, tag, headline, subline, accent, head_size):
    tf = _font(True, 28)
    tw = d.textlength(tag, font=tf)
    d.rounded_rectangle([x, y, x + tw + 36, y + 52], radius=26, fill=accent)
    d.text((x + 18, y + 9), tag, font=tf, fill="white")
    y += 100
    hf, hlines, hs = _fit_lines(d, headline, True, max_w, head_size, 5)
    for l in hlines:
        d.text((x, y), l, font=hf, fill="white")
        y += int(hs * 1.16)
    d.rectangle([x, y + 18, x + 90, y + 24], fill=accent)
    y += 50
    sf, slines, ss = _fit_lines(d, subline, False, max_w, 36, 4)
    for l in slines:
        d.text((x, y), l, font=sf, fill=(210, 220, 238))
        y += int(ss * 1.35)


def make_image(out_path, topic_key, tag, headline, subline, name, title, photo_path=None, style="portrait"):
    top, bottom, accent = THEMES.get(topic_key, THEMES["devops_culture"])
    img = _background(top, bottom, accent)

    if style in ("portrait", "portrait_left"):
        pw = 620
        photo = _load_photo(photo_path, (pw, H))
        if style == "portrait":
            img.paste(photo, (W - pw, 0), _fade_mask(pw, H, 260, "left"))
            tx = 70
        else:
            img.paste(photo, (0, 0), _fade_mask(pw, H, 260, "right"))
            tx = pw - 40
        d = ImageDraw.Draw(img)
        # dark band at the bottom for the name
        band = Image.new("L", (W, 260), 0)
        bd = ImageDraw.Draw(band)
        for y in range(260):
            bd.line([(0, y), (W, y)], fill=int(200 * (y / 260)))
        img.paste(Image.new("RGB", (W, 260), (5, 8, 18)), (0, H - 260), band)
        d = ImageDraw.Draw(img)
        _text_block(d, tx, 90, 600, tag, headline, subline, accent, 74)
        nx = 70 if style == "portrait" else tx
    else:  # circle
        d = ImageDraw.Draw(img)
        _text_block(d, 70, 80, W - 140, tag, headline, subline, accent, 84)
        cx, cy, r = W - 260, H - 300, 190
        d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=accent)
        p = _load_photo(photo_path, (2 * r, 2 * r))
        mask = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 2 * r, 2 * r], fill=255)
        img.paste(p, (cx - r, cy - r), mask)
        nx = 70

    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 12], fill=accent)
    d.rectangle([0, H - 12, W, H], fill=accent)
    d.rectangle([nx, H - 196, nx + 6, H - 96], fill=accent)
    d.text((nx + 26, H - 200), name, font=_font(True, 46), fill="white")
    d.text((nx + 26, H - 140), title, font=_font(False, 30), fill=(210, 220, 238))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=95)
    return out_path
