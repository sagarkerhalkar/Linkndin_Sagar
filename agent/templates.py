"""Extra post image designs, so posts don't all look the same. All use his REAL face (no AI faces).
quote    - one big statement in large type, small name tag
photo    - his headshot large on top, headline underneath (personal posts)
stat     - one huge number + what it means
terminal - dark code-window look for DevOps / infra posts
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .leader import ACCENTS, F, _fit, face_avatar

W, H = 1080, 1350
M = 90


def _mix(a, b, k):
    return tuple(int(x * k + y * (1 - k)) for x, y in zip(a, b))


def _name_tag(img, d, photo, name, title, x, y, fg, sub, ring, av=104):
    if photo and Path(photo).exists():
        d.ellipse([x - 4, y - 4, x + av + 4, y + av + 4], fill=ring)
        face = face_avatar(photo, av)
        img.paste(face, (x, y), face)
        x += av + 26
    d.text((x, y + 16), name, font=F("SemiBold", 36), fill=fg)
    d.text((x, y + 62), title, font=F("Regular", 24), fill=sub)


def _save(img, out):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=95)
    return out


def quote_card(out, topic, statement, name, title, photo, dark=True):
    acc = ACCENTS.get(topic, (37, 99, 235))
    bg = (12, 14, 22) if dark else (250, 247, 240)
    fg = (245, 245, 245) if dark else (20, 20, 28)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 18, H], fill=acc)
    d.text((M, 150), "“", font=F("Bold", 260), fill=acc)
    f, lines, s = _fit(d, statement, "SemiBold", W - 2 * M, 84, 48, 7)
    y = 430 + max(0, (560 - len(lines) * int(s * 1.25)) // 2)
    for l in lines:
        d.text((M, y), l, font=f, fill=fg)
        y += int(s * 1.25)
    d.line([M, H - 250, M + 120, H - 250], fill=acc, width=6)
    _name_tag(img, d, photo, name, title, M, H - 200, fg, _mix(fg, bg, 0.6), acc)
    return _save(img, out)


def face_rect(photo, w, h):
    """Rectangular crop around the face (head and shoulders), face never changed."""
    im = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
    box = None
    try:
        import cv2
        import numpy as np
        g = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY)
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        faces = det.detectMultiScale(g, 1.1, 5, minSize=(40, 40))
        if len(faces):
            x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
            bh = int(fh * 2.3)
            bw = int(bh * w / h)
            cx, cy = x + fw // 2, y + int(fh * 0.62)
            box = [cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2]
    except Exception:
        pass
    if box is None:
        bw = min(im.width, int(im.height * w / h))
        bh = int(bw * h / w)
        box = [(im.width - bw) // 2, 0, (im.width + bw) // 2, bh]
    pad = max(0, -box[0], -box[1], box[2] - im.width, box[3] - im.height)
    if pad:
        im = ImageOps.expand(im, pad, fill=im.getpixel((5, 5)))
        box = [v + pad for v in box]
    return im.crop(tuple(box)).resize((w, h), Image.LANCZOS)


def photo_card(out, topic, headline, subline, name, title, photo):
    acc = ACCENTS.get(topic, (37, 99, 235))
    bg = (14, 17, 26)
    img = Image.new("RGB", (W, H), bg)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W // 2 - 460, 20, W // 2 + 460, 820], fill=110)
    img = Image.composite(Image.new("RGB", (W, H), _mix(acc, bg, 0.45)), img, glow.filter(ImageFilter.GaussianBlur(140)))
    d = ImageDraw.Draw(img)
    pw, ph_ = 560, 640
    px, py = (W - pw) // 2, 90
    if photo and Path(photo).exists():
        d.rounded_rectangle([px - 8, py - 8, px + pw + 8, py + ph_ + 8], radius=44, fill=acc)
        pic = face_rect(photo, pw, ph_)
        mask = Image.new("L", (pw, ph_), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw, ph_], radius=38, fill=255)
        img.paste(pic, (px, py), mask)
    y = py + ph_ + 70
    f, lines, s = _fit(d, headline, "Bold", W - 2 * M, 72, 48, 3)
    for l in lines:
        d.text((W // 2, y), l, font=f, fill=(250, 250, 250), anchor="mt")
        y += int(s * 1.2)
    if subline:
        sf, sl, ss = _fit(d, subline, "Regular", W - 2 * M, 32, 26, 2)
        y += 16
        for l in sl:
            d.text((W // 2, y), l, font=sf, fill=(190, 198, 212), anchor="mt")
            y += int(ss * 1.4)
    d.text((W // 2, H - 112), name, font=F("SemiBold", 32), fill=(250, 250, 250), anchor="mt")
    d.text((W // 2, H - 66), title, font=F("Regular", 22), fill=(150, 160, 178), anchor="mt")
    return _save(img, out)


def stat_card(out, topic, number, label, subline, name, title, photo):
    acc = ACCENTS.get(topic, (37, 99, 235))
    bg = _mix(acc, (8, 10, 18), 0.22)
    img = Image.new("RGB", (W, H), bg)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W // 2 - 520, 140, W // 2 + 520, 900], fill=120)
    img = Image.composite(Image.new("RGB", (W, H), _mix(acc, bg, 0.5)), img, glow.filter(ImageFilter.GaussianBlur(160)))
    d = ImageDraw.Draw(img)
    nf, nl, ns = _fit(d, number, "Bold", W - 2 * M, 300, 120, 1)
    d.text((W // 2, 470), nl[0], font=nf, fill=(255, 255, 255), anchor="mm")
    lf, ll, ls = _fit(d, label, "SemiBold", W - 2 * M, 54, 36, 3)
    y = 680
    for l in ll:
        d.text((W // 2, y), l, font=lf, fill=(255, 255, 255), anchor="mt")
        y += int(ls * 1.25)
    if subline:
        sf, sl, ss = _fit(d, subline, "Regular", W - 2 * M - 60, 32, 26, 3)
        y += 30
        for l in sl:
            d.text((W // 2, y), l, font=sf, fill=(205, 212, 225), anchor="mt")
            y += int(ss * 1.4)
    _name_tag(img, d, photo, name, title, M, H - 190, (255, 255, 255), (190, 198, 212), acc, av=96)
    return _save(img, out)


def terminal_card(out, topic, headline, points, name, title, photo):
    acc = ACCENTS.get(topic, (34, 197, 94))
    img = Image.new("RGB", (W, H), (17, 20, 28))
    d = ImageDraw.Draw(img)
    x0, x1 = 56, W - 56
    x = x0 + 54
    hf, hl, hs = _fit(d, headline, "Bold", x1 - x - 54, 76, 48, 4)
    pts = [_fit(d, p, "Medium", x1 - x - 110, 42, 30, 2) for p in points[:3]]
    body = 70 + 60 + len(hl) * int(hs * 1.22) + 50 + sum(len(pl) * int(ps * 1.4) + 30 for _, pl, ps in pts) + 50
    top = max(90, (H - 230 - body) // 2)
    win = [x0, top, x1, top + body]
    d.rounded_rectangle(win, radius=24, fill=(30, 34, 44))
    d.rounded_rectangle([win[0], win[1], win[2], win[1] + 70], radius=24, fill=(42, 47, 60))
    d.rectangle([win[0], win[1] + 46, win[2], win[1] + 70], fill=(42, 47, 60))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([win[0] + 32 + i * 40, win[1] + 24, win[0] + 54 + i * 40, win[1] + 46], fill=c)
    d.text((W // 2, win[1] + 35), "~/infra-notes", font=F("Medium", 24), fill=(150, 156, 170), anchor="mm")
    y = win[1] + 110
    d.text((x, y), "# what I'm working on", font=F("Regular", 28), fill=(110, 118, 135))
    y += 60
    for l in hl:
        d.text((x, y), l, font=hf, fill=(240, 244, 250))
        y += int(hs * 1.22)
    y += 50
    for pf, pl, ps in pts:
        d.text((x, y), "$", font=F("Bold", 40), fill=acc)
        for l in pl:
            d.text((x + 56, y), l, font=pf, fill=(205, 214, 228))
            y += int(ps * 1.4)
        y += 30
    _name_tag(img, d, photo, name, title, M, H - 200, (240, 244, 250), (140, 150, 168), acc, av=100)
    return _save(img, out)


def series_card(out, series_name, ep, total, headline, commands, name, title, photo):
    """Learning-series episode: big DAY number, title, a small code block, progress bar."""
    acc = (16, 185, 129) if "Linux" in series_name else (59, 130, 246)
    bg = (11, 15, 25)
    img = Image.new("RGB", (W, H), bg)
    glow = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(glow).ellipse([W // 4 - 140, -60, W // 4 + 60, 140], fill=140)
    glow = glow.filter(ImageFilter.GaussianBlur(30)).resize((W, H))
    img = Image.composite(Image.new("RGB", (W, H), _mix(acc, bg, 0.5)), img, glow)
    d = ImageDraw.Draw(img)
    d.text((M, 110), series_name.upper(), font=F("SemiBold", 30), fill=acc)
    d.text((M, 150), f"DAY {ep:02d}", font=F("Bold", 170), fill=(255, 255, 255))
    d.text((M + 8, 350), f"of {total}", font=F("Medium", 30), fill=(140, 150, 170))
    # progress bar
    d.rounded_rectangle([M, 410, W - M, 422], radius=6, fill=(38, 46, 64))
    d.rounded_rectangle([M, 410, M + int((W - 2 * M) * ep / max(total, 1)), 422], radius=6, fill=acc)
    f, lines, s = _fit(d, headline, "Bold", W - 2 * M, 70, 46, 3)
    y = 480
    for l in lines:
        d.text((M, y), l, font=f, fill=(245, 247, 250))
        y += int(s * 1.2)
    y += 40
    cmds = [c for c in commands[:3] if c]
    if cmds:
        box_h = 70 + len(cmds) * 64
        d.rounded_rectangle([M, y, W - M, y + box_h], radius=20, fill=(24, 30, 44))
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse([M + 26 + i * 30, y + 22, M + 42 + i * 30, y + 38], fill=c)
        yy = y + 62
        for c in cmds:
            cf, cl, cs = _fit(d, c, "Medium", W - 2 * M - 110, 34, 24, 1)
            d.text((M + 34, yy), "$", font=F("Bold", 34), fill=acc)
            d.text((M + 74, yy), cl[0], font=cf, fill=(214, 222, 235))
            yy += 64
    _name_tag(img, d, photo, name, title, M, H - 190, (245, 247, 250), (140, 150, 168), acc, av=96)
    return _save(img, out)


def MONO(size, bold=False):
    from PIL import ImageFont
    from .leader import FONTS
    return ImageFont.truetype(str(FONTS / f"JetBrainsMono-{'Bold' if bold else 'Medium'}.ttf"), size)


CARD_COLORS = [(37, 99, 235), (16, 185, 129), (234, 88, 12), (147, 51, 234), (220, 38, 38), (8, 145, 178),
               (202, 138, 4), (219, 39, 119)]


def infographic_card(out, title, subtitle, cards, name, title_line, photo, label=""):
    """Dense DevOps cheat-sheet infographic: header, grid of cards (command + meaning), small photo + name."""
    bg, ink, sub = (246, 248, 252), (15, 23, 42), (71, 85, 105)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    # header band (height follows the content)
    tf, tl, ts = _fit(d, title, "Bold", W - 60 - 230, 60, 38, 2)
    hh = (74 if label else 50) + len(tl) * int(ts * 1.15) + (44 if subtitle else 0) + 30
    hh = max(hh, 200)
    d.rectangle([0, 0, W, hh], fill=(15, 23, 42))
    if label:
        d.text((60, 38), label.upper(), font=F("SemiBold", 24), fill=(96, 165, 250))
    y = 74 if label else 50
    for l in tl:
        d.text((60, y), l, font=tf, fill=(255, 255, 255))
        y += int(ts * 1.15)
    if subtitle:
        sf, sl, ss = _fit(d, subtitle, "Regular", W - 60 - 230, 26, 20, 1)
        d.text((60, y + 8), sl[0], font=sf, fill=(165, 180, 200))
    # small photo + name, top right
    av = 92
    if photo and Path(photo).exists():
        face = face_avatar(photo, av)
        d.ellipse([W - 60 - av - 4, 40 - 4, W - 60 + 4, 40 + av + 4], fill=(96, 165, 250))
        img.paste(face, (W - 60 - av, 40), face)
    nf = F("SemiBold", 22)
    d.text((W - 60 - av // 2, 40 + av + 12), name.split()[0], font=nf, fill=(255, 255, 255), anchor="mt")
    # grid
    cards = [c for c in cards if c.get("title")][:8]
    cols = 2
    rows = max(1, (len(cards) + 1) // 2)
    gx, gy, gap = 44, hh + 30, 22
    cw = (W - 2 * gx - gap) // cols
    ch = (H - gy - 80 - gap * (rows - 1)) // rows
    for i, c in enumerate(cards):
        col, row = i % cols, i // cols
        x0, y0 = gx + col * (cw + gap), gy + row * (ch + gap)
        accent = CARD_COLORS[i % len(CARD_COLORS)]
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=18, fill=(255, 255, 255), outline=(226, 232, 240), width=2)
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + 10], radius=5, fill=accent)
        # command line in mono on a tinted strip
        cmd = c["title"]
        size = 30
        while size > 18 and d.textlength(cmd, font=MONO(size, True)) > cw - 48:
            size -= 2
        mf = MONO(size, True)
        d.rounded_rectangle([x0 + 18, y0 + 28, x0 + cw - 18, y0 + 28 + size + 26], radius=10,
                            fill=_mix(accent, (255, 255, 255), 0.10))
        d.text((x0 + 30, y0 + 28 + 12), cmd if d.textlength(cmd, font=mf) <= cw - 60 else cmd[:40] + "…",
               font=mf, fill=_mix(accent, (0, 0, 0), 0.8))
        by = y0 + 28 + size + 26 + 16
        avail = ch - (by - y0) - 16
        bs = 29
        while bs >= 17:
            bf = F("Regular", bs)
            from .leader import _wrap
            bl = _wrap(d, c.get("body", ""), bf, cw - 52)
            if len(bl) * int(bs * 1.35) <= avail:
                break
            bs -= 1
        for l in bl[: max(1, avail // int(bs * 1.35))]:
            d.text((x0 + 26, by), l, font=bf, fill=sub)
            by += int(bs * 1.35)
    # footer
    d.text((60, H - 58), f"{name} · {title_line}", font=F("Medium", 22), fill=(100, 116, 139))
    return _save(img, out)
