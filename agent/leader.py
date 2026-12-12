"""Premium 'thought-leader' post image: profile header with your real face (round avatar from your best photo),
big clear headline, 3 numbered takeaways, clean footer. Like posts from top LinkedIn creators and CEOs."""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
W, H = 1080, 1350
M = 84  # margin

THEMES = {
    "light": dict(bg=(248, 249, 252), card=(255, 255, 255), text=(15, 23, 42), sub=(71, 85, 105),
                  muted=(148, 163, 184), line=(226, 232, 240)),
    "dark": dict(bg=(9, 13, 26), card=(20, 28, 50), text=(241, 245, 249), sub=(203, 213, 225),
                 muted=(100, 116, 139), line=(39, 52, 78)),
}
ACCENTS = {
    "ai_it_news": (124, 58, 237), "cloud": (2, 132, 199), "devops_tools": (5, 150, 105),
    "devops_culture": (37, 99, 235), "infra_softdev": (234, 88, 12), "devops_news": (225, 29, 72),
    "nexttoppers": (217, 119, 6), "it_hardware": (71, 85, 105), "networking": (8, 145, 178),
    "onprem_infra": (180, 83, 9), "cloud_infra": (14, 116, 144), "devops_practice": (22, 163, 74),
    "ai_infra": (147, 51, 234), "security_infra": (220, 38, 38), "software_dev": (79, 70, 229),
}


def F(weight, size):
    return ImageFont.truetype(str(FONTS / f"Poppins-{weight}.ttf"), size)


def _wrap(d, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _fit(d, text, weight, max_w, size, min_size, max_lines):
    while size >= min_size:
        f = F(weight, size)
        lines = _wrap(d, text, f, max_w)
        if len(lines) <= max_lines:
            return f, lines, size
        size -= 4
    f = F(weight, min_size)
    lines = _wrap(d, text, f, max_w)[:max_lines]
    lines[-1] = lines[-1].rstrip(".,;: ") + "…"
    return f, lines, min_size


def face_avatar(photo_path, size):
    """Round crop centred on your face (OpenCV face detection); the face itself is untouched."""
    im = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB")
    box = None
    try:
        import cv2
        import numpy as np
        g = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY)
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        faces = det.detectMultiScale(g, 1.1, 5, minSize=(40, 40))
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            s = int(max(w, h) * 1.75)
            cx, cy = x + w // 2, y + int(h * 0.58)
            box = (cx - s // 2, cy - s // 2, cx + s // 2, cy + s // 2)
    except Exception:
        pass
    if box is None:
        s = min(im.size)
        box = ((im.width - s) // 2, 0, (im.width + s) // 2, s)
    # pad if the box goes outside the photo
    pad = max(0, -box[0], -box[1], box[2] - im.width, box[3] - im.height)
    if pad:
        im = ImageOps.expand(im, pad, fill=im.getpixel((0, 0)))
        box = tuple(v + pad for v in box)
    face = im.crop(box).resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size * 4, size * 4], fill=255)
    face.putalpha(mask.resize((size, size), Image.LANCZOS))
    return face


def make_leader_card(out_path, topic_key, tag, headline, points, name, title, photo_path, theme="light", seed=0,
                     subline=""):
    t = THEMES[theme]
    acc = ACCENTS.get(topic_key, (37, 99, 235))
    mix = lambda a, b, k: tuple(int(x * k + y * (1 - k)) for x, y in zip(a, b))
    # background: soft diagonal gradient + accent glows + faint dot grid
    img = Image.new("RGB", (W, H), t["bg"])
    g = Image.linear_gradient("L").rotate(-35, expand=False).resize((W, H))
    img = Image.composite(Image.new("RGB", (W, H), mix(acc, t["bg"], 0.10)), img, g)
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W - 420, -320, W + 380, 420], fill=150)
    gd.ellipse([-380, H - 360, 340, H + 300], fill=90)
    img = Image.composite(Image.new("RGB", (W, H), mix(acc, t["bg"], 0.35)), img, glow.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(img)
    dot = mix(acc, t["bg"], 0.18)
    for x in range(W - 300, W - 40, 26):
        for y0 in range(H - 330, H - 160, 26):
            d.ellipse([x - 2, y0 - 2, x + 2, y0 + 2], fill=dot)
    # content card with shadow
    card = [44, 270, W - 44, H - 150]
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle([card[0] + 6, card[1] + 14, card[2] + 6, card[3] + 14], radius=36, fill=70)
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, sh.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(card, radius=36, fill=t["card"])
    d.rounded_rectangle([card[0], card[1], card[0] + 12, card[3]], radius=6, fill=acc)

    # header: avatar + name + title
    av = 156
    y = 80
    if photo_path and Path(photo_path).exists():
        d.ellipse([M - 6, y - 6, M + av + 6, y + av + 6], fill=acc)
        face = face_avatar(photo_path, av)
        img.paste(face, (M, y), face)
    nx = M + av + 34
    d.text((nx, y + 28), name, font=F("SemiBold", 46), fill=t["text"])
    d.text((nx, y + 92), title, font=F("Regular", 27), fill=t["sub"])

    # measure the content so it sits centred between header and footer
    tf = F("SemiBold", 24)
    hf, hlines, hs = _fit(d, headline, "Bold", W - 2 * M, 88, 56, 4)
    pts = [_fit(d, pt, "Medium", W - 2 * M - 110, 40, 30, 2) for pt in points[:3]]
    qf, qlines, qs = _fit(d, subline, "Medium", W - 2 * M - 60, 32, 26, 3) if subline else (None, [], 0)
    h_tag, h_head = 50 + 40, len(hlines) * int(hs * 1.2)
    h_pts = 34 + 3 + 44 + sum(len(pl) * int(ps * 1.35) + 26 for _, pl, ps in pts)
    h_quote = (30 + len(qlines) * int(qs * 1.4) + 40) if qlines else 0
    top, bottom = 300, H - 180
    y = top + max(0, (bottom - top - (h_tag + h_head + h_pts + h_quote)) // 2)

    tw = d.textlength(tag, font=tf)
    d.rounded_rectangle([M, y, M + tw + 40, y + 50], radius=25,
                        fill=tuple(int(c * 0.14 + b * 0.86) for c, b in zip(acc, t["bg"])))
    d.text((M + 20, y + 9), tag, font=tf, fill=acc)
    y += 90
    for i, l in enumerate(hlines):
        d.text((M, y), l, font=hf, fill=acc if i == len(hlines) - 1 and len(hlines) > 1 else t["text"])
        y += int(hs * 1.2)
    y += 34
    d.line([M, y, W - M, y], fill=t["line"], width=3)
    y += 44
    for n, (pf, plines, ps) in enumerate(pts, 1):
        d.rounded_rectangle([M, y - 2, M + 72, y + 56], radius=16, fill=mix(acc, t["card"], 0.14))
        d.text((M + 36, y + 27), f"{n:02d}", font=F("Bold", 32), fill=acc, anchor="mm")
        for l in plines:
            d.text((M + 110, y), l, font=pf, fill=t["text"])
            y += int(ps * 1.35)
        y += 26
    if qlines:
        y += 30
        qh = len(qlines) * int(qs * 1.4) + 28
        d.rounded_rectangle([M, y, W - M, y + qh], radius=18, fill=mix(acc, t["card"], 0.07))
        d.rectangle([M, y, M + 8, y + qh], fill=acc)
        yy = y + 14
        for l in qlines:
            d.text((M + 40, yy), l, font=qf, fill=t["sub"])
            yy += int(qs * 1.4)

    # footer
    fy = H - 122
    d.text((M, fy + 34), "Repost if this was useful", font=F("Medium", 28), fill=t["muted"])
    ft = f"Follow {name.split()[0]} for more"
    fw = d.textlength(ft, font=F("SemiBold", 28))
    d.text((W - M - fw, fy + 34), ft, font=F("SemiBold", 28), fill=acc)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=95)
    return out_path
