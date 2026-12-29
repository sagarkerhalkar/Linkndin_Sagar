"""Full-colour designs for special days; the number deck is also used in the learning series.
numbers: a full-colour swipe PDF, one giant number per slide. new_year: an animated greeting for people everywhere."""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .visuals import F, H, MONO, W, fit_font, name_card, wrap_fit

# background, giant number, text
COLOURS = [((79, 70, 229), (253, 224, 71), (255, 255, 255)), ((225, 29, 72), (255, 255, 255), (255, 228, 230)),
           ((5, 46, 38), (52, 211, 153), (236, 253, 245)), ((250, 204, 21), (23, 23, 23), (41, 37, 36)),
           ((2, 132, 199), (255, 255, 255), (224, 242, 254)), ((124, 45, 18), (253, 186, 116), (255, 247, 237)),
           ((17, 24, 39), (244, 114, 182), (243, 244, 246)), ((13, 148, 136), (254, 249, 195), (240, 253, 250))]


def _shapes(img, k, bg):
    """Big soft shapes behind the number; a different arrangement on every slide."""
    rnd = random.Random(k * 7 + 3)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    tone = (255, 255, 255, 22) if sum(bg) < 420 else (0, 0, 0, 16)
    cx, cy = rnd.choice([(W, 120), (0, 200), (W, H - 300), (60, H - 260)])
    for r in range(180, 900, 120):
        if k % 2:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=tone, width=34)
        else:
            d.regular_polygon((cx, cy, r), 4, rotation=k * 11, outline=tone, width=30)
    img.paste(lay, (0, 0), lay)


def _progress(d, k, total, col):
    w = (W - 120 - (total - 1) * 10) / total
    for i in range(total):
        x = 60 + i * (w + 10)
        d.rounded_rectangle([x, 44, x + w, 54], radius=5, fill=col if i <= k else tuple(int(c * .55) for c in col))


def _lines(d, text, maker, y, w, h, size, mn, fill, lh=1.15, x=60):
    f, ls, s = wrap_fit(d, text, maker, w, h, size, mn, lh)
    for l in ls:
        d.text((x, y), l, font=f, fill=fill)
        y += s * lh
    return y


def numbers(out, v, name, role, photo):
    """v: {label, title, subtitle, slides: [{tag, big, title, text, source}], question, end}"""
    slides = [s for s in v.get("slides", []) if s.get("big") and s.get("title")]
    if len(slides) < 3:
        raise ValueError("numbers deck needs at least 3 slides")
    total = len(slides) + 2
    pages = []

    def page(k, bg):
        img = Image.new("RGB", (W, H), bg)
        _shapes(img, k, bg)
        return img, ImageDraw.Draw(img)

    # cover: the year as a wall, each slide's number already teasing in the background
    bg = (9, 9, 20)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    y, i = 70, 0
    while y < H - 170:
        x = -40 - (i * 97) % 260
        while x < W:
            s = slides[i % len(slides)]["big"]
            col = COLOURS[i % len(COLOURS)][0]
            f = F("Bold", 104)
            d.text((x, y), s, font=f, fill=tuple(int(c * .34 + b * .66) for c, b in zip(col, bg)))
            x += d.textlength(s, font=f) + 46
            i += 1
        y += 138
    _progress(d, 0, total, (253, 224, 71))
    big = fit_font(d, v["title"], lambda z: F("Bold", z), W - 100, 430, 120)
    box = d.textbbox((W // 2, 520), v["title"], font=big, anchor="mm")
    d.rectangle([0, box[1] - 70, W, box[3] + 250], fill=(253, 224, 71))
    d.text((W // 2, 520), v["title"], font=big, fill=(9, 9, 20), anchor="mm")
    sf = fit_font(d, v.get("subtitle", ""), lambda z: F("Bold", z), W - 120, 62, 30)
    d.text((W // 2, box[3] + 60), v.get("subtitle", ""), font=sf, fill=(9, 9, 20), anchor="mm")
    d.text((W // 2, box[3] + 150), "SWIPE  >>", font=F("Bold", 44), fill=(225, 29, 72), anchor="mm")
    name_card(img, d, photo, name, role, H - 132, x0=60, x1=W - 60, dark=True)
    pages.append(img)

    for k, s in enumerate(slides, 1):
        bg, num, txt = COLOURS[(k - 1) % len(COLOURS)]
        img, d = page(k, bg)
        _progress(d, k, total, num)
        d.text((60, 100), s.get("tag", "").upper(), font=F("Bold", 40), fill=txt)
        f = fit_font(d, s["big"], lambda z: F("Bold", z), W - 110, 400, 110)
        bb = d.textbbox((0, 0), s["big"], font=f)
        d.text((52 - bb[0], 420 - (bb[1] + bb[3]) / 2), s["big"], font=f, fill=num)
        y = _lines(d, s["title"], lambda z: F("Bold", z), 670, W - 120, 260, 68, 42, txt)
        _lines(d, s.get("text", ""), lambda z: F("Medium", z), y + 24, W - 120, 1130 - y - 24, 40, 28, txt, 1.3)
        if s.get("source"):
            d.text((60, H - 178), "Source: " + s["source"], font=fit_font(d, "Source: " + s["source"], lambda z: F("Medium", z), W - 120, 24, 14), fill=txt)
        name_card(img, d, photo, name, role, H - 132, x0=60, x1=W - 60, dark=sum(bg) < 420)
        pages.append(img)

    img = Image.new("RGB", (W, H), (253, 224, 71))
    d = ImageDraw.Draw(img)
    _progress(d, total - 1, total, (9, 9, 20))
    y = _lines(d, v.get("question", ""), lambda z: F("Bold", z), 120, W - 120, 380, 92, 50, (9, 9, 20), 1.1)
    y += 50
    cw = (W - 120 - 20) // 2
    for i, s in enumerate(slides[:8]):
        x, yy = 60 + (i % 2) * (cw + 20), y + (i // 2) * 172
        bg, num, _ = COLOURS[i % len(COLOURS)]
        d.rounded_rectangle([x, yy, x + cw, yy + 150], radius=24, fill=bg)
        d.text((x + cw // 2, yy + 75), s["big"], font=fit_font(d, s["big"], lambda z: F("Bold", z), cw - 50, 80, 28),
               fill=num, anchor="mm")
    name_card(img, d, photo, name, role, H - 132, x0=60, x1=W - 60)
    pages.append(img)

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(out, quality=95)
    pdf = Path(out).with_suffix(".pdf")
    pages[0].save(pdf, save_all=True, append_images=pages[1:], resolution=150)
    return pdf


def new_year(out, v, name, role, photo):
    """v: {year, greetings: [..], title, subtitle}. The year is built from the lights of a network; greetings change."""
    rnd = random.Random(2027)
    year = str(v["year"])
    hello = [g for g in v.get("greetings", []) if g] or ["Happy New Year"]
    # points that lie on the digits
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    yf = fit_font(md, year, lambda z: F("Bold", z), W - 130, 460, 200)
    md.text((W // 2, 560), year, font=yf, fill=255, anchor="mm")
    px = mask.load()
    inside = [(x, y) for x in range(40, W - 40, 13) for y in range(300, 820, 13) if px[x, y] > 128]
    rnd.shuffle(inside)
    start = [(rnd.randint(-100, W + 100), rnd.randint(-100, H)) for _ in inside]
    cols = [(253, 224, 71), (244, 114, 182), (56, 189, 248), (52, 211, 153), (255, 255, 255)]
    pc = [rnd.choice(cols) for _ in inside]
    base = Image.new("RGB", (W, H), (8, 10, 28))
    glow = Image.new("RGB", (W, H), (8, 10, 28))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([60, 200, W - 60, 940], fill=(38, 30, 96))
    base = Image.blend(base, glow.filter(ImageFilter.GaussianBlur(150)), 1.0)
    bd = ImageDraw.Draw(base)
    for _ in range(170):
        x, y = rnd.randint(0, W), rnd.randint(0, 1180)
        bd.ellipse([x, y, x + 2, y + 2], fill=(120, 130, 180))
    links = [(a, b) for a in range(0, len(inside), 3) for b in range(a + 1, min(a + 60, len(inside)))
             if math.dist(inside[a], inside[b]) < 30][:420]
    frames, durs = [], []

    def frame(t, greet, bright, ms, words):
        img = base.copy()
        d = ImageDraw.Draw(img)
        e = 1 - (1 - t) ** 3
        pts = [(sx + (x - sx) * e, sy + (y - sy) * e) for (x, y), (sx, sy) in zip(inside, start)]
        if t >= 1:
            for a, b in links:
                d.line([pts[a], pts[b]], fill=(96, 90, 190), width=2)
        for i, (x, y) in enumerate(pts):
            r = 6 if (i + bright) % 5 else 9
            d.ellipse([x - r, y - r, x + r, y + r], fill=pc[(i + bright) % len(pc)])
        if greet:
            f = fit_font(d, greet, lambda z: F("Bold", z), W - 120, 92, 40)
            d.text((W // 2, 190), greet, font=f, fill=(255, 255, 255), anchor="mm")
        if words:
            y = 880
            for text, size, col in ((v["title"], 60, (253, 224, 71)), (v.get("subtitle", ""), 38, (226, 232, 240))):
                f, ls, s = wrap_fit(d, text, lambda z: F("Bold" if size > 50 else "Medium", z), W - 140, 170, size, 26, 1.2)
                for l in ls:
                    d.text((W // 2, y), l, font=f, fill=col, anchor="mt")
                    y += s * 1.2
                y += 18
        name_card(img, d, photo, name, role, H - 132, x0=60, x1=W - 60, dark=True)
        frames.append(img)
        durs.append(ms)

    for i in range(11):
        frame(i / 10, "", 0, 80, False)
    for n, g in enumerate(hello):
        frame(1, g, n * 2 + 1, 600, True)
        frame(1, g, n * 2 + 2, 600, True)
    frame(1, hello[0], 0, 3000, True)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    frames[-1].save(out, quality=95)
    small = [f.resize((864, 1080), Image.LANCZOS) for f in frames]
    pal = small[-1].quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in small]
    gif = Path(out).with_suffix(".gif")
    q[0].save(gif, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=False)
    return gif
