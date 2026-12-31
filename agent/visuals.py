"""Rich LinkedIn visuals in the style of top DevOps/IT creators (cheat-sheet table, command grid, roadmap,
acronym, notebook one-pager, photo cover). Every image carries his small photo + name card. Real face only."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .leader import FONTS, F, _wrap, face_avatar

W, H = 1080, 1350
NAVY = (17, 32, 84)
INK = (15, 23, 42)
SUB = (71, 85, 105)
COLORS = [(37, 99, 235), (22, 163, 74), (234, 88, 12), (147, 51, 234), (220, 38, 38), (8, 145, 178), (202, 138, 4),
          (219, 39, 119), (79, 70, 229), (13, 148, 136)]


def MONO(size, bold=True):
    return ImageFont.truetype(str(FONTS / f"JetBrainsMono-{'Bold' if bold else 'Medium'}.ttf"), size)


def HAND(size):
    return ImageFont.truetype(str(FONTS / "PatrickHand-Regular.woff"), size)


def mix(a, b, k):
    return tuple(int(x * k + y * (1 - k)) for x, y in zip(a, b))


def fit_font(d, text, maker, max_w, size, min_size):
    while size > min_size and d.textlength(text, font=maker(size)) > max_w:
        size -= 1
    return maker(size)


def clip(d, text, font, max_w):
    if d.textlength(text, font=font) <= max_w:
        return text
    while text and d.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


def wrap_fit(d, text, maker, max_w, max_h, size, min_size, line=1.3):
    while size >= min_size:
        f = maker(size)
        lines = _wrap(d, text, f, max_w)
        if len(lines) * size * line <= max_h:
            return f, lines, size
        size -= 1
    f = maker(min_size)
    lines = _wrap(d, text, f, max_w)
    n = max(1, int(max_h // (min_size * line)))
    if len(lines) > n:
        lines = lines[:n]
        lines[-1] = clip(d, lines[-1] + "…", f, max_w)
    return f, lines, min_size


def name_card(img, d, photo, name, title, y, x0=90, x1=W - 90, dark=False):
    """Rounded card with his small round photo, name and title (like top creators sign their visuals)."""
    h = 104
    fill = (30, 41, 59) if dark else (255, 255, 255)
    d.rounded_rectangle([x0, y, x1, y + h], radius=22, fill=fill, outline=(203, 213, 225) if not dark else (71, 85, 105),
                        width=2)
    av = 76
    ax = x0 + 18
    if photo and Path(photo).exists():
        face = face_avatar(photo, av)
        d.ellipse([ax - 3, y + 14 - 3, ax + av + 3, y + 14 + av + 3], fill=(37, 99, 235))
        img.paste(face, (ax, y + 14), face)
    tx = ax + av + 24
    d.text((tx, y + (16 if title else 30)), name, font=F("Bold", 34), fill=(255, 255, 255) if dark else INK)
    d.text((tx, y + 60), clip(d, title, F("Regular", 22), x1 - tx - 20), font=F("Regular", 22),
           fill=(148, 163, 184) if dark else SUB)
    return y + h


def _save(img, out):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=95)
    return out


def _title(d, title, subtitle, y=50, color=NAVY, pill=True):
    tf = fit_font(d, title.upper(), lambda s: F("Bold", s), W - 120, 62, 34)
    d.text((W // 2, y), title.upper(), font=tf, fill=color, anchor="mt")
    y += tf.size + 22
    if subtitle:
        sf = F("Medium", 24)
        sw = d.textlength(subtitle, font=sf)
        if pill:
            d.rounded_rectangle([W // 2 - sw / 2 - 24, y, W // 2 + sw / 2 + 24, y + 44], radius=22,
                                outline=mix(color, (255, 255, 255), 0.5), width=2)
        d.text((W // 2, y + 22), subtitle, font=sf, fill=SUB, anchor="mm")
        y += 64
    return y


# 1. cheat-sheet table: COMMAND | PURPOSE | EXAMPLE
def table(out, title, subtitle, rows, name, role, photo):
    img = Image.new("RGB", (W, H), (244, 247, 253))
    d = ImageDraw.Draw(img)
    y = _title(d, title, subtitle)
    rows = [r for r in rows if r.get("cmd")][:18]
    x0, x1 = 40, W - 40
    c1, c2, c3 = x0 + 20, x0 + 250, x0 + 560
    d.rounded_rectangle([x0, y, x1, y + 52], radius=12, fill=NAVY)
    for x, t in ((c1 + 40, "COMMAND"), (c2, "PURPOSE"), (c3 + 30, "EXAMPLE")):
        d.text((x, y + 26), t, font=F("Bold", 22), fill=(255, 255, 255), anchor="lm")
    y += 62
    avail = H - y - 150
    rh = min(96, avail // max(len(rows), 1))
    k = rh / 66
    for i, r in enumerate(rows):
        col = COLORS[i % len(COLORS)]
        ry = y + i * rh
        if i % 2 == 0:
            d.rectangle([x0, ry, x1, ry + rh - 4], fill=(255, 255, 255))
        cy = ry + (rh - 4) // 2
        b = int(15 * min(k, 1.3))
        d.rounded_rectangle([c1, cy - b, c1 + 2 * b, cy + b], radius=7, fill=col)
        d.text((c1 + b, cy), r["cmd"].strip()[0].upper(), font=F("Bold", int(18 * min(k, 1.3))), fill=(255, 255, 255), anchor="mm")
        cf = fit_font(d, r["cmd"], lambda s: MONO(s), c2 - c1 - 60, int(26 * min(k, 1.25)), 16)
        d.text((c1 + 44, cy), r["cmd"], font=cf, fill=mix(col, (0, 0, 0), 0.75), anchor="lm")
        pf, pl, ps = wrap_fit(d, r.get("purpose", ""), lambda s: F("Regular", s), c3 - c2 - 20, rh - 10, int(22 * min(k, 1.3)), 15, 1.15)
        py = cy - len(pl) * ps * 1.15 / 2
        for l in pl:
            d.text((c2, py), l, font=pf, fill=SUB)
            py += ps * 1.15
        eh = int(21 * min(k, 1.3))
        d.rounded_rectangle([c3, cy - eh, x1 - 14, cy + eh], radius=8, fill=(13, 17, 23))
        ef = fit_font(d, r.get("example", ""), lambda s: MONO(s, False), x1 - 14 - c3 - 28, int(21 * min(k, 1.2)), 13)
        d.text((c3 + 14, cy), clip(d, r.get("example", ""), ef, x1 - c3 - 40), font=ef, fill=(134, 239, 172), anchor="lm")
    name_card(img, d, photo, name, role, H - 130)
    return _save(img, out)


# 2. big command grid in coloured sections
def grid(out, title, subtitle, sections, name, role, photo, tips=None):
    img = Image.new("RGB", (W, H), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 170], fill=(15, 23, 42))
    tf = fit_font(d, title, lambda s: F("Bold", s), W - 80, 58, 32)
    d.text((W // 2, 36), title, font=tf, fill=(250, 204, 21), anchor="mt")
    if subtitle:
        d.text((W // 2, 36 + tf.size + 18), subtitle, font=F("SemiBold", 26), fill=(255, 255, 255), anchor="mt")
    sections = [s for s in sections if s.get("items")][:9]
    cols = 3
    rows = (len(sections) + cols - 1) // cols
    gx, gy, gap = 24, 190, 14
    bottom = H - 150 - (70 if tips else 0)
    cw = (W - 2 * gx - gap * (cols - 1)) // cols
    ch = (bottom - gy - gap * (rows - 1)) // max(rows, 1)
    n = 1
    for i, s in enumerate(sections):
        col = COLORS[i % len(COLORS)]
        x0, y0 = gx + (i % cols) * (cw + gap), gy + (i // cols) * (ch + gap)
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=12, fill=mix(col, (255, 255, 255), 0.07),
                            outline=mix(col, (255, 255, 255), 0.5), width=2)
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + 40], radius=12, fill=col)
        d.rectangle([x0, y0 + 28, x0 + cw, y0 + 40], fill=col)
        hf = fit_font(d, f"{i + 1}. {s['title']}", lambda z: F("SemiBold", z), cw - 20, 21, 14)
        d.text((x0 + 12, y0 + 20), f"{i + 1}. {s['title']}", font=hf, fill=(255, 255, 255), anchor="lm")
        items = s["items"][:10]
        lh = min(34, (ch - 54) // max(len(items), 1))
        for j, it in enumerate(items):
            cmd, mean = (it[0], it[1]) if isinstance(it, (list, tuple)) else (it.get("cmd", ""), it.get("meaning", ""))
            iy = y0 + 50 + j * lh
            d.text((x0 + 10, iy), f"{n}", font=F("Medium", 15), fill=SUB)
            cf = MONO(max(13, min(18, lh - 12)))
            d.text((x0 + 42, iy), cmd, font=cf, fill=mix(col, (0, 0, 0), 0.7))
            cwid = d.textlength(cmd, font=cf)
            mf = F("Regular", max(12, min(16, lh - 14)))
            d.text((x0 + 48 + cwid, iy + 1), clip(d, "– " + mean, mf, cw - 58 - cwid), font=mf, fill=SUB)
            n += 1
    if tips:
        ty = bottom + 10
        d.rounded_rectangle([gx, ty, W - gx, ty + 56], radius=12, fill=(254, 243, 199), outline=(250, 204, 21), width=2)
        tf2 = fit_font(d, "Tip: " + tips, lambda z: F("Medium", z), W - 2 * gx - 30, 22, 14)
        d.text((gx + 16, ty + 28), "Tip: " + tips, font=tf2, fill=INK, anchor="lm")
    name_card(img, d, photo, name, role, H - 130)
    return _save(img, out)


# 3. roadmap with numbered steps on a road
def roadmap(out, title, subtitle, steps, name, role, photo, note=""):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    tf, tl, ts = wrap_fit(d, title, lambda s: F("Bold", s), W - 120, 150, 58, 36, 1.1)
    y = 40
    for l in tl:
        d.text((60, y), l, font=tf, fill=INK)
        y += ts * 1.1
    if subtitle:
        d.text((60, y + 6), "> " + subtitle, font=F("Medium", 24), fill=(37, 99, 235))
        y += 48
    steps = steps[:7]
    top, bottom = y + 20, H - 150 - (70 if note else 0)
    sh = (bottom - top) // max(len(steps), 1)
    rx = 120
    d.line([rx, top + 10, rx, bottom - 10], fill=(55, 65, 81), width=34)
    for yy in range(int(top) + 20, int(bottom) - 10, 40):
        d.line([rx, yy, rx, yy + 18], fill=(255, 255, 255), width=4)
    for i, s in enumerate(steps):
        col = COLORS[i % len(COLORS)]
        cy = top + i * sh + sh // 2
        d.ellipse([rx - 36, cy - 36, rx + 36, cy + 36], fill=(255, 255, 255), outline=col, width=6)
        d.text((rx, cy), str(i + 1), font=F("Bold", 34), fill=col, anchor="mm")
        bx0, bx1 = rx + 64, W - 50
        bh = sh - 18
        d.rounded_rectangle([bx0, cy - bh // 2, bx1, cy + bh // 2], radius=16, fill=mix(col, (255, 255, 255), 0.06),
                            outline=col, width=3)
        d.text((bx0 + 22, cy - bh // 2 + 12), s.get("title", "").upper(), font=F("Bold", 30), fill=col)
        items = s.get("items", [])[:6]
        half = (len(items) + 1) // 2
        for k, it in enumerate(items):
            colx = bx0 + 22 + (k // half) * ((bx1 - bx0 - 40) // 2) if len(items) > 3 else bx0 + 22
            row = k % half if len(items) > 3 else k
            step = max(28, min(40, (bh - 70) // max(min(len(items), 3), 1)))
            iy = cy - bh // 2 + 56 + row * step
            if iy + 24 > cy + bh // 2:
                continue
            itf = fit_font(d, "• " + it, lambda z: F("Regular", z), (bx1 - bx0 - 60) // (2 if len(items) > 3 else 1),
                           min(28, step - 6), 14)
            d.text((colx, iy), "• " + it, font=itf, fill=SUB)
    if note:
        ny = bottom + 8
        d.rounded_rectangle([50, ny, W - 50, ny + 56], radius=10, fill=(30, 58, 138))
        nf = fit_font(d, "> " + note, lambda z: F("SemiBold", z), W - 140, 26, 15)
        d.text((W // 2, ny + 28), "> " + note, font=nf, fill=(255, 255, 255), anchor="mm")
    name_card(img, d, photo, name, role, H - 130)
    return _save(img, out)


# 4. acronym (e.g. LEADER, SCALE, DEPLOY)
def acronym(out, letters, name, role, photo, title=""):
    img = Image.new("RGB", (W, H), (244, 243, 238))
    d = ImageDraw.Draw(img)
    y = 30
    if title:
        tf = fit_font(d, title, lambda s: F("Bold", s), W - 100, 44, 28)
        d.text((W // 2, y), title, font=tf, fill=(15, 94, 89), anchor="mt")
        y += tf.size + 24
    letters = letters[:7]
    rh = (H - 150 - y) // max(len(letters), 1)
    for i, L in enumerate(letters):
        ry = y + i * rh
        d.line([40, ry, W - 40, ry], fill=(214, 211, 200), width=2)
        d.text((110, ry + rh // 2), L["word"][0].upper(), font=F("Bold", min(120, int(rh * 0.75))), fill=(15, 94, 89),
               anchor="mm")
        d.line([210, ry + 12, 210, ry + rh - 12], fill=(214, 211, 200), width=2)
        d.text((250, ry + 18), L["word"], font=F("Bold", min(48, int(rh * 0.3))), fill=(15, 94, 89))
        bf, bl, bs = wrap_fit(d, L.get("text", ""), lambda s: F("Regular", s), W - 300, rh - int(rh * 0.3) - 40, 26, 16)
        by = ry + 26 + min(48, int(rh * 0.3))
        for l in bl:
            d.text((250, by), l, font=bf, fill=(55, 65, 81))
            by += bs * 1.3
    name_card(img, d, photo, name, role, H - 130)
    return _save(img, out)


# 5. handwritten notebook one-pager
def notebook(out, title, intro, left_title, left, right_title, right, checklist, name, role, photo):
    paper = (252, 252, 249)
    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)
    for yy in range(60, H - 140, 34):
        d.line([0, yy, W, yy], fill=(226, 232, 240), width=1)
    d.line([90, 0, 90, H], fill=(252, 165, 165), width=2)
    blue, red, green = (30, 64, 175), (185, 28, 28), (21, 128, 61)
    tf, tl, ts = wrap_fit(d, title, HAND, W - 160, 120, 64, 40, 1.05)
    y = 40
    for l in tl:
        d.text((120, y), l, font=tf, fill=blue)
        y += ts * 1.05
    d.line([120, y + 4, 120 + min(560, d.textlength(tl[0], font=tf)), y + 4], fill=red, width=4)
    y += 22
    if intro:
        f, ls_, s = wrap_fit(d, intro, HAND, W - 170, 80, 32, 24, 1.15)
        for l in ls_:
            d.text((120, y), l, font=f, fill=INK)
            y += s * 1.15
    y += 16
    colw = (W - 170) // 2
    d.text((120, y), left_title, font=HAND(36), fill=red)
    d.text((120 + colw + 20, y), right_title, font=HAND(36), fill=green)
    y += 46
    d.line([120, y, W - 50, y], fill=INK, width=2)
    ytop = y
    yl = yr = y + 12
    hf = HAND(27)
    for it in left[:6]:
        for k, l in enumerate(_wrap(d, "• " + it, hf, colw - 20)[:3]):
            d.text((124, yl), l, font=hf, fill=INK)
            yl += 31
        yl += 6
    for it in right[:6]:
        for k, l in enumerate(_wrap(d, "• " + it, hf, colw - 30)[:3]):
            d.text((120 + colw + 20, yr), l, font=hf, fill=INK)
            yr += 31
        yr += 6
    y = max(yl, yr) + 10
    d.line([120 + colw + 5, ytop, 120 + colw + 5, y], fill=INK, width=2)
    y += 30
    if checklist:
        d.text((120, y), "Before you hit Post", font=HAND(36), fill=green)
        y += 48
        for it in checklist[:6]:
            if y > H - 190:
                break
            d.rectangle([124, y + 6, 146, y + 28], outline=INK, width=2)
            d.text((160, y), clip(d, it, HAND(28), W - 220), font=HAND(28), fill=INK)
            y += 38
    name_card(img, d, photo, name, role, H - 130)
    return _save(img, out)


# 6. photo cover: his cut-out photo + bold headline (dark & gold)
def cover(out, top_label, headline, highlight, sub, name, role, photo, page=""):
    bg = (10, 14, 28)
    gold = (234, 179, 8)
    img = Image.new("RGB", (W, H), bg)
    glow = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(glow).ellipse([40, 150, 230, 330], fill=150)
    img = Image.composite(Image.new("RGB", (W, H), (60, 48, 12)), img, glow.filter(ImageFilter.GaussianBlur(25)).resize((W, H)))
    d = ImageDraw.Draw(img)
    for x in range(0, W, 90):
        d.line([x, 0, x, H], fill=(18, 24, 42), width=1)
    y = 60
    if top_label:
        lf = F("SemiBold", 26)
        lw = d.textlength(top_label.upper(), font=lf)
        d.rounded_rectangle([W / 2 - lw / 2 - 26, y, W / 2 + lw / 2 + 26, y + 50], radius=25, outline=gold, width=2)
        d.text((W // 2, y + 25), top_label.upper(), font=lf, fill=gold, anchor="mm")
        y += 80
    hf, hl, hs = wrap_fit(d, headline.upper(), lambda s: F("Bold", s), W - 120, 260, 84, 46, 1.05)
    for l in hl:
        d.text((W // 2, y), l, font=hf, fill=(255, 255, 255), anchor="mt")
        y += hs * 1.05
    if highlight:
        gf, gl, gs = wrap_fit(d, highlight, lambda s: F("Bold", s), W - 140, 150, 56, 34, 1.1)
        y += 10
        for l in gl:
            d.text((W // 2, y), l, font=gf, fill=gold, anchor="mt")
            y += gs * 1.1
    if sub:
        sf = fit_font(d, sub, lambda s: F("SemiBold", s), W - 140, 34, 22)
        d.text((W // 2, y + 12), sub, font=sf, fill=(226, 232, 240), anchor="mt")
        y += 60
    # his photo, background removed, bottom centre
    if photo and Path(photo).exists():
        try:
            from rembg import new_session, remove
            im = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
            cut = remove(im, session=new_session("u2net_human_seg"))
            bbox = cut.getbbox()
            cut = cut.crop(bbox)
            ph = int(H - y - 120)
            pw = int(cut.width * ph / cut.height)
            if pw > W - 120:
                pw = W - 120
                ph = int(cut.height * pw / cut.width)
            cut = cut.resize((pw, ph), Image.LANCZOS)
            img.paste(cut, ((W - pw) // 2, H - ph - 100), cut)
        except Exception:
            av = 300
            face = face_avatar(photo, av)
            img.paste(face, ((W - av) // 2, H - av - 160), face)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([W // 2 - 260, H - 120, W // 2 + 260, H - 60], radius=30, fill=gold)
    nf = fit_font(d, name, lambda s: F("Bold", s), 480, 26, 16)
    d.text((W // 2, H - 90), name, font=nf, fill=bg, anchor="mm")
    if page:
        d.text((W // 2, H - 30), page, font=F("Medium", 22), fill=(148, 163, 184), anchor="mm")
    return _save(img, out)


def _plain_arrows(x):
    """Poppins has no → glyph; use -> so nothing renders as an empty box."""
    if isinstance(x, str):
        return x.replace("→", "->").replace("⇒", "=>")
    if isinstance(x, list):
        return [_plain_arrows(i) for i in x]
    if isinstance(x, dict):
        return {k: _plain_arrows(i) for k, i in x.items()}
    return x


def render_visual(out, v, name, role, photo):
    """v = {'type': ..., ...} as written by the writer."""
    v = _plain_arrows(v)
    t = v.get("type")
    if t in ("quiz", "quiz_gif"):  # Claude sometimes shortens the key; without questions the quiz is an empty scoreboard
        v = {**v, "questions": [{**q, "question": q.get("question") or q.get("q") or ""} for q in v.get("questions") or []]}
        if len([q for q in v["questions"] if q["question"] and len(q.get("options") or []) >= 2]) < 2:
            raise ValueError("quiz without usable questions")
    if t == "bespoke":  # drawn for this one post only
        from . import bespoke
        return bespoke.render(out, v, name)
    if t == "look":
        from . import premium
        return premium.render(out, v, name)
    if t in ("numbers", "new_year"):
        from . import premium, specials
        try:
            return (premium.deck if t == "numbers" else premium.new_year)(out, v, name)
        except (RuntimeError, OSError, __import__("subprocess").SubprocessError) as e:  # no Chrome: the older design still works
            print("Premium design failed, using the older one:", e)
        return getattr(specials, t)(out, v, name, role, photo)
    if t == "table":
        return table(out, v["title"], v.get("subtitle", ""), v.get("rows", []), name, role, photo)
    if t == "grid":
        return grid(out, v["title"], v.get("subtitle", ""), v.get("sections", []), name, role, photo, v.get("tip"))
    if t == "roadmap":
        return roadmap(out, v["title"], v.get("subtitle", ""), v.get("steps", []), name, role, photo, v.get("note", ""))
    if t == "acronym":
        return acronym(out, v.get("letters", []), name, role, photo, v.get("title", ""))
    if t == "notebook":
        return notebook(out, v["title"], v.get("intro", ""), v.get("left_title", "What I see"), v.get("left", []),
                        v.get("right_title", "What works"), v.get("right", []), v.get("checklist", []), name, role, photo)
    if t == "cover":
        return cover(out, v.get("label", ""), v["title"], v.get("highlight", ""), v.get("subtitle", ""), name, role, photo)
    if t == "carousel":
        return carousel(out, v, name, role, photo)
    if t == "gif":
        return terminal_gif(out, v, name, role, photo)
    if t == "chat":
        return chat(out, v, name, role, photo)
    if t == "blocks":
        from .design import render_blocks
        return render_blocks(out, v, name, role, photo, seed=str(out))
    if t == "quiz":
        return game_quiz(out, v, name, role, photo)
    if t == "quiz_gif":
        return quiz_gif(out, v, name, role, photo)
    if t == "incident":
        return incident(out, v, name, role, photo)
    if t == "poll":  # preview card for Telegram (and the fallback image if LinkedIn refuses the poll)
        from . import premium
        try:
            return premium.ballot(out, v, name)
        except (RuntimeError, OSError, __import__("subprocess").SubprocessError) as e:
            print("Premium design failed, using the older one:", e)
        from .design import render_blocks
        opts = [o if isinstance(o, str) else o.get("text", "") for o in v.get("options", [])][:4]
        pv = {"type": "blocks", "family": "poll_preview", "label": v.get("label") or "QUICK POLL",
              "title": v.get("question", ""), "subtitle": v.get("subtitle") or "Vote, then tell me why in the comments",
              "blocks": [{"kind": "grid", "items": [{"title": f"Option {'ABCD'[i]}", "text": o} for i, o in enumerate(opts)]},
                         {"kind": "callout", "text": "Vote in the poll below this post"}]}
        return render_blocks(out, pv, name, role, photo, seed=str(out))
    raise ValueError(f"unknown visual type {t}")


# 7. swipeable carousel (LinkedIn document post): cover + one idea per slide with a real example + summary
def _wrap_mono(d, t, f, inner):
    out = []
    while d.textlength(t, font=f) > inner:
        cut = len(t)
        while cut > 1 and d.textlength(t[:cut], font=f) > inner:
            cut -= 1
        sp = t.rfind(" ", 0, cut)
        cut = sp if sp > 8 else cut
        out.append(t[:cut])
        t = "    " + t[cut:].lstrip()
    out.append(t)
    return out


def _terminal(d, x0, y0, x1, cmd, output, max_h):
    """Dark terminal box: $ command, then its real output; long lines wrap instead of shrinking. Returns bottom y."""
    cl = [c for c in (cmd or "").splitlines() if c.strip()]
    raw = [(("$ " if i == 0 else "  ") + c, (134, 239, 172)) for i, c in enumerate(cl)]
    raw += [(o, (226, 232, 240)) for o in (output or "").splitlines()]
    inner = x1 - x0 - 60

    def wrap(f):
        out = []
        for t, col in raw:
            while d.textlength(t, font=f) > inner:
                cut = len(t)
                while cut > 1 and d.textlength(t[:cut], font=f) > inner:
                    cut -= 1
                sp = t.rfind(" ", 0, cut)
                cut = sp if sp > 8 else cut
                out.append((t[:cut], col))
                t = "    " + t[cut:].lstrip()
            out.append((t, col))
        return out

    size = 34
    while True:
        f = MONO(size, bold=False)
        lh = size * 1.45
        lines = wrap(f)
        if len(lines) * lh + 90 <= max_h or size <= 20:
            break
        size -= 1
    n = max(1, int((max_h - 90) // lh))
    lines = lines[:n]
    h = int(len(lines) * lh + 90)
    d.rounded_rectangle([x0, y0, x1, y0 + h], radius=22, fill=(15, 23, 42))
    for k, c in enumerate([(248, 113, 113), (250, 204, 21), (74, 222, 128)]):
        d.ellipse([x0 + 26 + k * 30, y0 + 22, x0 + 44 + k * 30, y0 + 40], fill=c)
    y = y0 + 64
    for t, col in lines:
        d.text((x0 + 30, y), clip(d, t, f, inner), font=f, fill=col, features=["-calt", "-liga"])
        y += lh
    return y0 + h


def _footer(img, d, photo, name, role, page, total):
    y = H - 132
    name_card(img, d, photo, name, role, y, x0=60, x1=W - 260)
    d.rounded_rectangle([W - 230, y + 22, W - 60, y + 82], radius=30, fill=NAVY)
    d.text((W - 145, y + 52), f"{page}/{total} →" if page < total else f"{page}/{total}", font=MONO(28),
           fill=(255, 255, 255), anchor="mm")


def carousel_slide(s, k, total, name, role, photo, color):
    img = Image.new("RGB", (W, H), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=color)
    d.ellipse([60, 60, 150, 150], fill=color)
    d.text((105, 105), str(k), font=F("Bold", 48), fill=(255, 255, 255), anchor="mm")
    tf, tl, ts = wrap_fit(d, s.get("title", ""), lambda z: F("Bold", z), W - 240, 140, 58, 36, 1.1)
    y = 70
    for l in tl:
        d.text((180, y), l, font=tf, fill=INK)
        y += ts * 1.1
    y = max(y, 170) + 30
    # in simple words
    sf, sl, ss = wrap_fit(d, s.get("simple", ""), lambda z: F("Medium", z), W - 200, 260, 44, 28, 1.35)
    bh = int(len(sl) * ss * 1.35 + 80)
    d.rounded_rectangle([60, y, W - 60, y + bh], radius=22, fill=(255, 255, 255), outline=mix(color, (255, 255, 255), 0.35), width=3)
    d.text((90, y + 18), "IN SIMPLE WORDS", font=F("Bold", 22), fill=color)
    yy = y + 56
    for l in sl:
        d.text((90, yy), l, font=sf, fill=INK)
        yy += ss * 1.35
    y += bh + 30
    # example
    if s.get("example") or s.get("output"):
        d.text((60, y), "EXAMPLE", font=F("Bold", 22), fill=color)
        y = _terminal(d, 60, y + 36, W - 60, s.get("example", ""), s.get("output", ""), H - 170 - y - 36 - (150 if s.get("analogy") else 0)) + 26
    # real-life comparison
    if s.get("analogy") and y < H - 300:
        af, al, as_ = wrap_fit(d, "💡 " + s["analogy"], lambda z: F("SemiBold", z), W - 200, H - 180 - y - 50, 38, 24, 1.3)
        ah = int(len(al) * as_ * 1.3 + 40)
        d.rounded_rectangle([60, y, W - 60, y + ah], radius=20, fill=mix(color, (255, 255, 255), 0.12))
        yy = y + 20
        for l in al:
            d.text((90, yy), l.replace("💡 ", ""), font=af, fill=INK)
            yy += as_ * 1.3
    _footer(img, d, photo, name, role, k + 1, total)
    return img


def carousel_end(summary, question, name, role, photo, total):
    img = Image.new("RGB", (W, H), (10, 14, 28))
    d = ImageDraw.Draw(img)
    gold = (234, 179, 8)
    d.text((W // 2, 110), "QUICK RECAP", font=F("Bold", 64), fill=gold, anchor="mt")
    y = 230
    for i, s in enumerate(summary[:7]):
        f, ls, sz = wrap_fit(d, s, lambda z: F("SemiBold", z), W - 260, 110, 38, 26, 1.25)
        d.text((90, y), "✓", font=MONO(40), fill=(74, 222, 128))
        for l in ls:
            d.text((150, y), l, font=f, fill=(255, 255, 255))
            y += sz * 1.25
        y += 26
    if question:
        y += 20
        qf, ql, qs = wrap_fit(d, question, lambda z: F("Bold", z), W - 200, H - 200 - y - 60, 40, 26, 1.25)
        h = int(len(ql) * qs * 1.25 + 50)
        d.rounded_rectangle([60, y, W - 60, y + h], radius=24, outline=gold, width=3)
        yy = y + 25
        for l in ql:
            d.text((W // 2, yy), l, font=qf, fill=gold, anchor="mt")
            yy += qs * 1.25
    y = H - 132
    name_card(img, d, photo, name, role, y, x0=60, x1=W - 60, dark=True)
    return img


def carousel(out, v, name, role, photo):
    """Saves the cover as `out` (jpg preview) and all pages as out.pdf. Returns the pdf path."""
    slides = [s for s in v.get("slides", []) if s.get("title")][:8]
    total = len(slides) + 2
    cover(out, v.get("label", "Swipe →"), v["title"], v.get("highlight", ""), v.get("subtitle", ""), name, role, photo,
          page=f"1/{total}  ·  swipe to read  >>")
    pages = [Image.open(out).convert("RGB")]
    for k, s in enumerate(slides, 1):
        pages.append(carousel_slide(s, k, total, name, role, photo, COLORS[(k - 1) % len(COLORS)]))
    pages.append(carousel_end(v.get("summary", []), v.get("question", ""), name, role, photo, total))
    pdf = Path(out).with_suffix(".pdf")
    pages[0].save(pdf, save_all=True, append_images=pages[1:], resolution=150)
    return pdf


# 8. animated terminal GIF: commands type themselves, output appears, plain-English note under each step
def terminal_gif(out, v, name, role, photo):
    S = 1080
    steps = [s for s in v.get("steps", []) if s.get("cmd")][:5]
    base = Image.new("RGB", (S, S), (241, 245, 249))
    d = ImageDraw.Draw(base)
    tf = fit_font(d, v.get("title", ""), lambda z: F("Bold", z), S - 120, 56, 30)
    d.text((S // 2, 50), v.get("title", ""), font=tf, fill=NAVY, anchor="mt")
    tx0, ty0, tx1, ty1 = 50, 140, S - 50, S - 300
    d.rounded_rectangle([tx0, ty0, tx1, ty1], radius=24, fill=(15, 23, 42))
    for k, c in enumerate([(248, 113, 113), (250, 204, 21), (74, 222, 128)]):
        d.ellipse([tx0 + 26 + k * 30, ty0 + 22, tx0 + 44 + k * 30, ty0 + 40], fill=c)
    name_card(base, d, photo, name, role, S - 130, x0=50, x1=S - 50)
    f = MONO(26, bold=False)
    lh = 38
    maxl = int((ty1 - ty0 - 80) // lh)
    frames, durs = [], []
    shown = []  # (text, colour)

    inner = tx1 - tx0 - 60

    def wrapped(items):
        return [(w, col) for t, col in items for w in _wrap_mono(d, t, f, inner)]

    def frame(note, cursor_line=None, hold=90):
        img = base.copy()
        dd = ImageDraw.Draw(img)
        lines = wrapped(shown + ([cursor_line] if cursor_line else []))[-maxl:]
        y = ty0 + 64
        for t, col in lines:
            dd.text((tx0 + 30, y), clip(dd, t, f, tx1 - tx0 - 60), font=f, fill=col, features=["-calt", "-liga"])
            y += lh
        if note:
            nf, nl, ns = wrap_fit(dd, note, lambda z: F("SemiBold", z), S - 140, 120, 36, 24, 1.25)
            yy = ty1 + 24
            for l in nl:
                dd.text((S // 2, yy), l, font=nf, fill=INK, anchor="mt")
                yy += ns * 1.25
        frames.append(img.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG))
        durs.append(hold)

    for s in steps:
        cmd = "$ " + s["cmd"].splitlines()[0]
        note = s.get("note", "")
        n = max(3, min(10, len(cmd) // 4))
        for i in range(1, n + 1):
            frame(note, (cmd[: len(cmd) * i // n] + "_", (134, 239, 172)), 70)
        shown.append((cmd, (134, 239, 172)))
        for o in (s.get("output") or "").splitlines()[:6]:
            shown.append((o, (226, 232, 240)))
        frame(note, None, 2600)
        shown.append(("", (0, 0, 0)))
    frame(v.get("final", ""), None, 3500)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    gif = Path(out).with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=False)
    frames[-1].convert("RGB").save(out, quality=92)  # still preview
    return gif


# 9. chat comic: a junior and a senior (his photo) talking it through, Slack-style bubbles
def chat(out, v, name, role, photo):
    img = Image.new("RGB", (W, H), (237, 242, 247))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 120], fill=(74, 21, 75))
    d.text((60, 60), "# " + v.get("channel", "ask-a-senior"), font=F("Bold", 36), fill=(255, 255, 255), anchor="lm")
    tf, tl, ts = wrap_fit(d, v.get("title", ""), lambda z: F("Bold", z), W - 120, 110, 46, 30, 1.15)
    y = 150
    for l in tl:
        d.text((W // 2, y), l, font=tf, fill=INK, anchor="mt")
        y += ts * 1.15
    y += 20
    msgs = v.get("messages", [])[:6]
    junior = v.get("junior", "Junior engineer")
    avail = H - 180 - y
    # measure at decreasing sizes until everything fits
    for size in range(34, 17, -1):
        f, mf = F("Medium", size), MONO(size - 3, bold=False)
        blocks = []
        for m in msgs:
            tl_ = _wrap(d, m.get("text", ""), f, 760) if m.get("text") else []
            cl_ = [w for c in (m.get("code") or "").splitlines() for w in _wrap_mono(d, c, mf, 740)]
            h = 60 + len(tl_) * size * 1.35 + (len(cl_) * (size - 3) * 1.45 + 30 if cl_ else 0) + 20
            blocks.append((m, tl_, cl_, h))
        if sum(b[3] + 18 for b in blocks) <= avail:
            break
    for m, tl_, cl_, h in blocks:
        me = m.get("from") == "senior"
        av = 64
        ax = W - 60 - av if me else 60
        bx0, bx1 = (W - 50 - av - 16 - 810, W - 50 - av - 16) if me else (50 + av + 16, 50 + av + 16 + 810)
        ax = W - 50 - av if me else 50
        if me and photo and Path(photo).exists():
            face = face_avatar(photo, av)
            img.paste(face, (ax, int(y)), face)
        else:
            d.ellipse([ax, y, ax + av, y + av], fill=(234, 88, 12) if not me else NAVY)
            d.text((ax + av // 2, y + av // 2), v.get("junior_initials", "JR") if not me else name[:1], font=F("Bold", 24), fill=(255, 255, 255), anchor="mm")
        fill = (219, 234, 254) if me else (255, 255, 255)
        d.rounded_rectangle([bx0, y, bx1, y + h], radius=22, fill=fill, outline=(203, 213, 225), width=2)
        d.text((bx0 + 24, y + 16), name if me else junior, font=F("Bold", 22), fill=NAVY if me else (234, 88, 12))
        yy = y + 52
        for l in tl_:
            d.text((bx0 + 24, yy), l, font=f, fill=INK)
            yy += size * 1.35
        if cl_:
            ch = len(cl_) * (size - 3) * 1.45 + 20
            d.rounded_rectangle([bx0 + 16, yy + 6, bx1 - 16, yy + 6 + ch], radius=12, fill=(15, 23, 42))
            cy = yy + 16
            for c in cl_:
                d.text((bx0 + 32, cy), c, font=mf, fill=(134, 239, 172), features=["-calt", "-liga"])
                cy += (size - 3) * 1.45
        y += h + 18
    name_card(img, d, photo, name, role, H - 130)
    return _save(img, out)


# 10. guess-the-output / find-the-bug quiz carousel: question slide, then answer slide
def _quiz_q(q, k, n, page, total, name, role, photo):
    img = Image.new("RGB", (W, H), (254, 249, 195))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([60, 60, 420, 120], radius=30, fill=INK)
    d.text((240, 90), f"QUESTION {k} OF {n}", font=F("Bold", 26), fill=(250, 204, 21), anchor="mm")
    qf, ql, qs = wrap_fit(d, q["question"], lambda z: F("Bold", z), W - 120, 180, 50, 30, 1.2)
    y = 150
    for l in ql:
        d.text((60, y), l, font=qf, fill=INK)
        y += qs * 1.2
    y += 20
    code = q.get("code", "")
    if q.get("line_numbers"):
        code = "\n".join(f"{i + 1:>2}  {c}" for i, c in enumerate(code.splitlines()))
        y = _terminal(d, 60, y, W - 60, "", code, 470)
    else:
        y = _terminal(d, 60, y, W - 60, code, "", 470)
    y += 30
    opts = q.get("options", [])[:4]
    oh = min(100, (H - 170 - y) // max(len(opts), 1) - 14)
    for i, o in enumerate(opts):
        d.rounded_rectangle([60, y, W - 60, y + oh], radius=18, fill=(255, 255, 255), outline=INK, width=3)
        d.ellipse([80, y + oh / 2 - 26, 132, y + oh / 2 + 26], fill=INK)
        d.text((106, y + oh / 2), "ABCD"[i], font=F("Bold", 28), fill=(250, 204, 21), anchor="mm")
        of = fit_font(d, o, lambda z: MONO(z, False), W - 260, 30, 18)
        d.text((160, y + oh / 2), o, font=of, fill=INK, anchor="lm", features=["-calt", "-liga"])
        y += oh + 14
    _footer(img, d, photo, name, role, page, total)
    return img


def _quiz_a(q, k, page, total, name, role, photo):
    img = Image.new("RGB", (W, H), (240, 253, 244))
    d = ImageDraw.Draw(img)
    ans = q.get("answer", 0)
    opts = q.get("options", [])
    d.rounded_rectangle([60, 60, 380, 120], radius=30, fill=(22, 163, 74))
    d.text((220, 90), f"ANSWER {k}: {'ABCD'[ans]}", font=F("Bold", 28), fill=(255, 255, 255), anchor="mm")
    if ans < len(opts):
        of = fit_font(d, opts[ans], lambda z: MONO(z), W - 160, 40, 22)
        d.rounded_rectangle([60, 150, W - 60, 240], radius=18, fill=(255, 255, 255), outline=(22, 163, 74), width=4)
        d.text((90, 195), opts[ans], font=of, fill=(21, 128, 61), anchor="lm", features=["-calt", "-liga"])
    y = 280
    d.text((60, y), "WHY, IN SIMPLE WORDS", font=F("Bold", 24), fill=(22, 163, 74))
    wf, wl, ws = wrap_fit(d, q.get("why", ""), lambda z: F("Medium", z), W - 120, 330, 40, 26, 1.35)
    y += 44
    for l in wl:
        d.text((60, y), l, font=wf, fill=INK)
        y += ws * 1.35
    y += 30
    if q.get("fix"):
        d.text((60, y), "THE RIGHT WAY", font=F("Bold", 24), fill=(22, 163, 74))
        _terminal(d, 60, y + 40, W - 60, q["fix"], q.get("fix_output", ""), H - 180 - y - 40)
    _footer(img, d, photo, name, role, page, total)
    return img


def quiz(out, v, name, role, photo):
    qs = [q for q in v.get("questions", []) if q.get("question")][:4]
    total = 2 * len(qs) + 2
    img = Image.new("RGB", (W, H), (250, 204, 21))
    d = ImageDraw.Draw(img)
    d.text((W // 2, 140), v.get("label", "QUIZ").upper(), font=F("Bold", 34), fill=INK, anchor="mt")
    tf, tl, ts = wrap_fit(d, v["title"], lambda z: F("Bold", z), W - 140, 420, 110, 60, 1.05)
    y = 230
    for l in tl:
        d.text((W // 2, y), l, font=tf, fill=INK, anchor="mt")
        y += ts * 1.05
    sf, sl, ss = wrap_fit(d, v.get("subtitle", ""), lambda z: F("SemiBold", z), W - 160, 160, 40, 26, 1.25)
    y += 30
    for l in sl:
        d.text((W // 2, y), l, font=sf, fill=(66, 32, 6), anchor="mt")
        y += ss * 1.25
    d.rounded_rectangle([W // 2 - 230, y + 50, W // 2 + 230, y + 130], radius=40, fill=INK)
    d.text((W // 2, y + 90), "SWIPE TO PLAY  >>", font=F("Bold", 32), fill=(250, 204, 21), anchor="mm")
    _footer(img, d, photo, name, role, 1, total)
    pages = [img]
    p = 2
    for k, q in enumerate(qs, 1):
        pages.append(_quiz_q(q, k, len(qs), p, total, name, role, photo))
        pages.append(_quiz_a(q, k, p + 1, total, name, role, photo))
        p += 2
    pages.append(carousel_end(v.get("summary", []), v.get("question", ""), name, role, photo, total))
    pages[0].save(out, quality=95)
    pdf = Path(out).with_suffix(".pdf")
    pages[0].save(pdf, save_all=True, append_images=pages[1:], resolution=150)
    return pdf


# 11. incident report: impact numbers, timeline, root cause, what to copy
def incident(out, v, name, role, photo):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 210], fill=(127, 29, 29))
    d.text((60, 40), "INCIDENT REPORT", font=MONO(26), fill=(254, 202, 202))
    d.text((W - 60, 40), v.get("date", ""), font=MONO(26), fill=(254, 202, 202), anchor="ra")
    tf, tl, ts = wrap_fit(d, v["title"], lambda z: F("Bold", z), W - 120, 120, 54, 32, 1.1)
    y = 82
    for l in tl:
        d.text((60, y), l, font=tf, fill=(255, 255, 255))
        y += ts * 1.1
    y = 236
    stats = v.get("stats", [])[:3]
    if stats:
        bw = (W - 120 - 20 * (len(stats) - 1)) // len(stats)
        for i, s in enumerate(stats):
            x = 60 + i * (bw + 20)
            d.rounded_rectangle([x, y, x + bw, y + 130], radius=18, fill=(254, 242, 242))
            nf = fit_font(d, s.get("value", ""), lambda z: F("Bold", z), bw - 30, 52, 26)
            d.text((x + bw // 2, y + 22), s.get("value", ""), font=nf, fill=(185, 28, 28), anchor="mt")
            lf, ll, lsz = wrap_fit(d, s.get("label", ""), lambda z: F("Medium", z), bw - 30, 50, 22, 15, 1.15)
            ly = y + 84
            for l in ll:
                d.text((x + bw // 2, ly), l, font=lf, fill=SUB, anchor="mt")
                ly += lsz * 1.15
        y += 160
    d.text((60, y), "TIMELINE", font=F("Bold", 24), fill=(185, 28, 28))
    y += 40
    ev = v.get("timeline", [])[:7]
    rest = 330
    eh = min(78, (H - 150 - rest - y) // max(len(ev), 1))
    d.line([210, y + 10, 210, y + eh * len(ev) - 20], fill=(254, 202, 202), width=4)
    for e in ev:
        d.text((60, y + 4), e.get("time", ""), font=MONO(22), fill=INK)
        d.ellipse([201, y + 8, 219, y + 26], fill=(220, 38, 38))
        ef, el, es = wrap_fit(d, e.get("event", ""), lambda z: F("Medium", z), W - 310, eh - 6, 26, 17, 1.2)
        yy = y
        for l in el:
            d.text((240, yy), l, font=ef, fill=INK)
            yy += es * 1.2
        y += eh
    y += 10
    for label, key, col, bg in (("ROOT CAUSE, IN SIMPLE WORDS", "cause", (185, 28, 28), (254, 242, 242)),
                                ("WHAT ANY TEAM CAN COPY", "lesson", (21, 128, 61), (240, 253, 244))):
        txt = v.get(key, "")
        if isinstance(txt, list):
            txt = "  •  ".join(txt)
        bh = (H - 150 - y - 20) // 2 if key == "cause" else H - 150 - y
        d.rounded_rectangle([60, y, W - 60, y + bh], radius=18, fill=bg)
        d.text((84, y + 16), label, font=F("Bold", 22), fill=col)
        tf2, tl2, ts2 = wrap_fit(d, txt, lambda z: F("Medium", z), W - 170, bh - 70, 28, 17, 1.25)
        yy = y + 54
        for l in tl2:
            d.text((84, yy), l, font=tf2, fill=INK)
            yy += ts2 * 1.25
        y += bh + 20
    name_card(img, d, photo, name, role, H - 130)
    return _save(img, out)


# 12. quiz as a game: levels, difficulty bars, score, boss level, scoreboard; plus an animated countdown GIF
GAME_BG = (11, 16, 32)
LEVELS = [("LEVEL 1", "EASY", (74, 222, 128)), ("LEVEL 2", "MEDIUM", (56, 189, 248)),
          ("LEVEL 3", "HARD", (251, 146, 60)), ("BOSS LEVEL", "ONLY THE BEST", (248, 113, 113))]


def _level(k, n):
    return LEVELS[-1] if k == n else LEVELS[min(k - 1, len(LEVELS) - 2)]


def _game_bg():
    img = Image.new("RGB", (W, H), GAME_BG)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 54):
        for y in range(0, H, 54):
            d.point((x, y), fill=(40, 50, 80))
    return img, d


def _game_footer(img, d, photo, name, role, page, total):
    y = H - 132
    if not page:
        name_card(img, d, photo, name, role, y, x0=60, x1=W - 60, dark=True)
        return
    name_card(img, d, photo, name, role, y, x0=60, x1=W - 260, dark=True)
    d.rounded_rectangle([W - 230, y + 22, W - 60, y + 82], radius=30, fill=(250, 204, 21))
    d.text((W - 145, y + 52), f"{page}/{total} →" if page < total else f"{page}/{total}", font=MONO(28), fill=GAME_BG,
           anchor="mm")


def _game_header(d, k, n, col, label, sub):
    d.rounded_rectangle([60, 56, 60 + d.textlength(label, font=F("Bold", 34)) + 50, 118], radius=14, fill=col)
    d.text((85, 87), label, font=F("Bold", 34), fill=GAME_BG, anchor="lm")
    # difficulty bar
    for i in range(4):
        d.rounded_rectangle([W - 60 - (4 - i) * 52, 70, W - 60 - (4 - i) * 52 + 40, 104], radius=6,
                            fill=col if i < min(k, 4) else (40, 50, 80))
    d.text((W - 60, 128), sub, font=F("Bold", 22), fill=col, anchor="ra")


def _gq(q, k, n, page, total, name, role, photo, reveal=None, countdown=None):
    lv, sub, col = _level(k, n)
    img, d = _game_bg()
    _game_header(d, k, n, col, lv, sub)
    qf, ql, qs = wrap_fit(d, q["question"], lambda z: F("Bold", z), W - 120, 140, 50, 30, 1.2)
    y = 170
    for l in ql:
        d.text((60, y), l, font=qf, fill=(255, 255, 255))
        y += qs * 1.2
    y += 16
    code = q.get("code", "")
    if q.get("line_numbers"):
        code = "\n".join(f"{i + 1:>2}  {c}" for i, c in enumerate(code.splitlines()))
        y = _terminal(d, 60, y, W - 60, "", code, 420)
    elif len(code.splitlines()) > 1:  # a small script: show it as written, no $ prompts
        y = _terminal(d, 60, y, W - 60, "", code, 420)
    else:
        y = _terminal(d, 60, y, W - 60, code, "", 420)
    y += 26
    opts = q.get("options", [])[:4]
    gap = 18
    bw = (W - 120 - gap) // 2
    bh = min(200, (H - 330 - y) // 2 - gap)
    for i, o in enumerate(opts):
        x = 60 + (i % 2) * (bw + gap)
        yy = y + (i // 2) * (bh + gap)
        right = reveal is not None and i == q.get("answer")
        wrong = reveal is not None and i != q.get("answer")
        fill = (22, 163, 74) if right else (30, 41, 59) if wrong else (30, 41, 59)
        d.rounded_rectangle([x, yy, x + bw, yy + bh], radius=22, fill=fill,
                            outline=(74, 222, 128) if right else col, width=4 if not wrong else 2)
        d.ellipse([x + 20, yy + bh / 2 - 30, x + 80, yy + bh / 2 + 30], fill=(250, 204, 21) if not wrong else (71, 85, 105))
        d.text((x + 50, yy + bh / 2), "ABCD"[i], font=F("Bold", 32), fill=GAME_BG, anchor="mm")
        of, ol, os_ = wrap_fit(d, o, lambda z: MONO(z), bw - 120, bh - 20, 34, 18, 1.25)
        oy = yy + bh / 2 - len(ol) * os_ * 1.25 / 2
        for l in ol:
            d.text((x + 100, oy), l, font=of, fill=(255, 255, 255) if not wrong else (148, 163, 184),
                   features=["-calt", "-liga"])
            oy += os_ * 1.25
    y += 2 * (bh + gap)
    if countdown is not None:
        d.ellipse([W // 2 - 70, y + 10, W // 2 + 70, y + 150], outline=(250, 204, 21), width=8)
        d.text((W // 2, y + 80), f"{countdown}", font=F("Bold", 84), fill=(250, 204, 21), anchor="mm")
    elif reveal is not None:
        d.text((W // 2, y + 6), f"ANSWER: {'ABCD'[q.get('answer', 0)]}", font=F("Bold", 56), fill=(74, 222, 128), anchor="mt")
        y += 80
        rf, rl, rs = wrap_fit(d, reveal, lambda z: F("SemiBold", z), W - 140, H - 160 - y - 20, 38, 22, 1.25)
        yy = y + 10
        for l in rl:
            d.text((W // 2, yy), l, font=rf, fill=(255, 255, 255), anchor="mt")
            yy += rs * 1.25
    else:
        d.text((W // 2, y + 30), "Comment your answer, then swipe  >>", font=F("Bold", 32), fill=(250, 204, 21),
               anchor="mt")
    if page:
        _game_footer(img, d, photo, name, role, page, total)
    else:
        name_card(img, d, photo, name, role, H - 132, x0=60, x1=W - 60, dark=True)
    return img


def _ga(q, k, n, page, total, name, role, photo):
    lv, sub, col = _level(k, n)
    img, d = _game_bg()
    _game_header(d, k, n, col, lv, "ANSWER")
    ans = q.get("answer", 0)
    opts = q.get("options", [])
    d.text((W // 2, 170), f"+1 POINT if you said {'ABCD'[ans]}", font=F("Bold", 58), fill=(74, 222, 128), anchor="mt")
    if ans < len(opts):
        of = fit_font(d, opts[ans], lambda z: MONO(z), W - 200, 44, 22)
        d.rounded_rectangle([60, 260, W - 60, 350], radius=20, fill=(22, 163, 74))
        d.text((W // 2, 305), opts[ans], font=of, fill=(255, 255, 255), anchor="mm", features=["-calt", "-liga"])
    y = 390
    d.rounded_rectangle([60, y, W - 60, y + 330], radius=22, fill=(30, 41, 59), outline=(250, 204, 21), width=3)
    d.text((90, y + 22), "THE TRAP", font=F("Bold", 26), fill=(250, 204, 21))
    wf, wl, ws = wrap_fit(d, q.get("why", ""), lambda z: F("Medium", z), W - 180, 250, 38, 24, 1.35)
    yy = y + 66
    for l in wl:
        d.text((90, yy), l, font=wf, fill=(255, 255, 255))
        yy += ws * 1.35
    y += 360
    if q.get("fix"):
        d.text((60, y), "THE RIGHT WAY", font=F("Bold", 26), fill=(74, 222, 128))
        _terminal(d, 60, y + 44, W - 60, q["fix"], q.get("fix_output", ""), H - 180 - y - 44)
    _game_footer(img, d, photo, name, role, page, total)
    return img


def _game_cover(v, n, total, name, role, photo):
    img, d = _game_bg()
    d.text((W // 2, 90), v.get("label", "").upper(), font=F("Bold", 30), fill=(148, 163, 184), anchor="mt")
    tf, tl, ts = wrap_fit(d, v["title"].upper(), lambda z: F("Bold", z), W - 120, 300, 120, 60, 1.0)
    y = 160
    for l in tl:
        d.text((W // 2, y), l, font=tf, fill=(250, 204, 21), anchor="mt")
        y += ts
    sf, sl, ss = wrap_fit(d, v.get("subtitle", ""), lambda z: F("SemiBold", z), W - 160, 120, 40, 26, 1.25)
    y += 20
    for l in sl:
        d.text((W // 2, y), l, font=sf, fill=(255, 255, 255), anchor="mt")
        y += ss * 1.25
    y += 40
    for k in range(1, n + 1):
        lv, sub, col = _level(k, n)
        d.rounded_rectangle([200, y, W - 200, y + 74], radius=37, outline=col, width=4)
        d.text((240, y + 37), lv, font=F("Bold", 32), fill=col, anchor="lm")
        d.text((W - 240, y + 37), sub, font=F("SemiBold", 24), fill=(203, 213, 225), anchor="rm")
        y += 92
    y += 20
    d.rounded_rectangle([W // 2 - 260, y, W // 2 + 260, y + 84], radius=42, fill=(250, 204, 21))
    d.text((W // 2, y + 42), "PRESS START  >>", font=F("Bold", 36), fill=GAME_BG, anchor="mm")
    _game_footer(img, d, photo, name, role, 1, total)
    return img


def _game_end(v, n, total, name, role, photo):
    img, d = _game_bg()
    d.text((W // 2, 90), "YOUR SCORE", font=F("Bold", 72), fill=(250, 204, 21), anchor="mt")
    ranks = v.get("ranks") or [f"{n}/{n}  Bash ninja. Teach your team", f"{n - 1}/{n}  Senior level. One trap away",
                              f"{max(n - 2, 1)}/{n}  Getting there. Save this post",
                              f"0/{n}  Perfect time to start. Follow the series"]
    y = 220
    cols = [(74, 222, 128), (56, 189, 248), (251, 146, 60), (248, 113, 113)]
    for i, r in enumerate(ranks[:4]):
        sc, _, txt = r.partition("  ")
        d.rounded_rectangle([60, y, W - 60, y + 110], radius=22, fill=(30, 41, 59))
        d.text((110, y + 55), sc, font=F("Bold", 48), fill=cols[i], anchor="lm")
        tf = fit_font(d, txt, lambda z: F("SemiBold", z), W - 380, 34, 22)
        d.text((300, y + 55), txt, font=tf, fill=(255, 255, 255), anchor="lm")
        y += 130
    y += 30
    if v.get("summary"):
        d.text((60, y), "TODAY'S 4 TRAPS", font=F("Bold", 26), fill=(148, 163, 184))
        y += 44
        for s in v["summary"][:4]:
            d.text((60, y), "✓", font=MONO(32), fill=(74, 222, 128))
            d.text((110, y), clip(d, s, F("SemiBold", 32), W - 170), font=F("SemiBold", 32), fill=(255, 255, 255))
            y += 50
    if v.get("question"):
        qf, ql, qs = wrap_fit(d, v["question"], lambda z: F("Bold", z), W - 200, H - 190 - y - 40, 38, 24, 1.25)
        y += 24
        h = int(len(ql) * qs * 1.25 + 40)
        d.rounded_rectangle([60, y, W - 60, y + h], radius=22, outline=(250, 204, 21), width=3)
        yy = y + 20
        for l in ql:
            d.text((W // 2, yy), l, font=qf, fill=(250, 204, 21), anchor="mt")
            yy += qs * 1.25
    _game_footer(img, d, photo, name, role, total, total)
    return img


def game_quiz(out, v, name, role, photo):
    qs = [q for q in v.get("questions", []) if q.get("question")][:4]
    n = len(qs)
    total = 2 * n + 2
    pages = [_game_cover(v, n, total, name, role, photo)]
    p = 2
    for k, q in enumerate(qs, 1):
        pages.append(_gq(q, k, n, p, total, name, role, photo))
        pages.append(_ga(q, k, n, p + 1, total, name, role, photo))
        p += 2
    pages.append(_game_end(v, n, total, name, role, photo))
    pages[0].save(out, quality=95)
    pdf = Path(out).with_suffix(".pdf")
    pages[0].save(pdf, save_all=True, append_images=pages[1:], resolution=150)
    return pdf


def quiz_gif(out, v, name, role, photo):
    """Animated version: each question, a 5-4-3-2-1 countdown, then the right answer lights up green."""
    qs = [q for q in v.get("questions", []) if q.get("question")][:4]
    n = len(qs)
    frames, durs = [], []

    def add(img, ms):
        im = img.resize((864, 1080), Image.LANCZOS)
        frames.append(im.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG))
        durs.append(ms)

    add(_game_cover(v, n, 0, name, role, photo), 2500)
    for k, q in enumerate(qs, 1):
        for c in (5, 4, 3, 2, 1):
            add(_gq(q, k, n, 0, 0, name, role, photo, countdown=c), 1000)
        short = q.get("short_why") or q.get("why", "").split(". ")[0] + "."
        add(_gq(q, k, n, 0, 0, name, role, photo, reveal=short), 4000)
    add(_game_end(v, n, 0, name, role, photo), 4000)
    gif = Path(out).with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=False)
    frames[0].convert("RGB").save(out, quality=92)
    return gif
