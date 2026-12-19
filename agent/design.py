"""Generative design engine: Claude composes a layout from building blocks, and the look (palette, heading font,
background, card style, header style) is picked from thousands of combinations that are never reused within the
last 80 posts. Every image carries his small photo + name card."""
import hashlib
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .leader import F, _wrap, face_avatar
from .visuals import HAND, MONO, W, H, clip, wrap_fit, _wrap_mono

PALETTES = [  # name, bg, surface, ink, sub, accent, accent2
    ("ocean", (240, 247, 255), (255, 255, 255), (12, 35, 64), (71, 85, 105), (37, 99, 235), (14, 165, 233)),
    ("forest", (240, 253, 244), (255, 255, 255), (20, 46, 30), (63, 98, 72), (22, 163, 74), (132, 204, 22)),
    ("sunset", (255, 247, 237), (255, 255, 255), (67, 20, 7), (124, 70, 40), (234, 88, 12), (225, 29, 72)),
    ("grape", (250, 245, 255), (255, 255, 255), (46, 16, 101), (91, 70, 130), (147, 51, 234), (219, 39, 119)),
    ("midnight", (15, 23, 42), (30, 41, 59), (241, 245, 249), (148, 163, 184), (56, 189, 248), (250, 204, 21)),
    ("carbon", (17, 17, 17), (38, 38, 38), (250, 250, 250), (163, 163, 163), (34, 197, 94), (244, 63, 94)),
    ("sand", (250, 246, 238), (255, 253, 248), (41, 37, 36), (87, 83, 78), (180, 83, 9), (21, 128, 61)),
    ("mint", (236, 253, 245), (255, 255, 255), (6, 78, 59), (55, 110, 90), (13, 148, 136), (79, 70, 229)),
    ("rose", (255, 241, 242), (255, 255, 255), (76, 5, 25), (120, 60, 75), (225, 29, 72), (245, 158, 11)),
    ("steel", (241, 245, 249), (255, 255, 255), (15, 23, 42), (71, 85, 105), (71, 85, 105), (2, 132, 199)),
    ("navygold", (11, 22, 51), (22, 36, 74), (255, 255, 255), (165, 180, 210), (250, 204, 21), (96, 165, 250)),
    ("terminal", (8, 12, 10), (18, 28, 22), (220, 252, 231), (134, 239, 172), (74, 222, 128), (250, 204, 21)),
    ("lemon", (254, 252, 232), (255, 255, 255), (54, 45, 5), (102, 90, 30), (202, 138, 4), (37, 99, 235)),
    ("coral", (255, 245, 240), (255, 255, 255), (60, 20, 10), (110, 70, 60), (249, 115, 22), (8, 145, 178)),
    ("indigo", (238, 242, 255), (255, 255, 255), (30, 27, 75), (79, 70, 129), (79, 70, 229), (236, 72, 153)),
    ("plum", (36, 18, 48), (56, 30, 72), (250, 240, 255), (196, 170, 210), (232, 121, 249), (45, 212, 191)),
]
HEAD_FONTS = ["sans", "mono", "hand"]
BACKGROUNDS = ["plain", "dots", "grid", "stripes", "glow", "corners"]
CARDS = ["rounded", "outline", "sharp", "shadow"]
HEADERS = ["band", "leftbar", "center", "pill"]
FRAMES = ["none", "thin", "double", "brackets"]
DECOR = ["none", "topstrip", "sidestrip", "cornertri"]
TOTAL_LOOKS = len(PALETTES) * len(HEAD_FONTS) * len(BACKGROUNDS) * len(CARDS) * len(HEADERS) * len(FRAMES) * len(DECOR)

FAMILIES = {  # suggested block mixes; Claude composes the actual layout
    "stat_card": "one huge real number (stat) + what it means (callout) + 3-item list",
    "before_after": "compare block: BEFORE vs AFTER, 3-5 items each, then a callout",
    "checklist": "title + list(style check) of 6-9 concrete items + callout",
    "flowchart": "steps block (5-7 boxes joined by arrows) + callout",
    "decision_tree": "tree block: one question, 2-4 branches each with an answer",
    "timeline": "timeline block with 5-7 time/event rows + callout",
    "quote_card": "quote block (a real, attributed quote or his own line) + 2-3 item list",
    "qa": "3-4 qa blocks (question, plain answer)",
    "bar_chart": "bars block with 4-7 REAL numbers from the post + callout",
    "myth_fact": "compare block with left title MYTH (style cross) and right title FACT (style check)",
    "scorecard": "bars block scoring options 1-10 + callout on the winner",
    "do_dont": "compare block: DO vs DON'T",
    "cheat_code": "code blocks (2-3 real commands with real output) + list",
    "story_slides": "pages: 4-6 pages, each with a title + one short text + one example (code or callout)",
    "mind_map": "tree block: the central idea and 4-6 branches",
    "three_pillars": "stats or compare with 3 columns: use grid of 3 callouts",
    "poster": "title + one big callout + small list; very bold, few words",
    "notes": "handwritten study notes on notebook paper: title + list + 1-2 code or qa blocks, like a student's neat notes",
    "animated_flow": "ANIMATED (set \"animate\": true): a steps block of 4-7 short steps that appear one by one, then a callout",
    "animated_tree": "ANIMATED (set \"animate\": true): a tree block whose branches appear one by one",
    "animated_timeline": "ANIMATED (set \"animate\": true): a timeline block whose events appear one by one",
    "fun_puzzle": "Sunday fun: a riddle or puzzle (qa block with the answer hidden as 'Answer in comments' or on page 2)",
    "fun_facts": "Sunday fun: 4-6 surprising but TRUE tech facts as a grid or list, light and playful",
    "poll_preview": "preview of a LinkedIn poll: the question as title, a list of the 2-4 options",
    "tech_meme": "Sunday fun: a text meme layout using compare (e.g. 'What I tell the manager' vs 'What actually happened'), clean, never mean",
}

STATE_FILE = Path(__file__).resolve().parent.parent / "data" / "design_history.json"


def pick_look(seed_text=""):
    """A look not used in the last 80 posts."""
    hist = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else []
    rng = random.Random(hashlib.md5((seed_text + str(len(hist))).encode()).hexdigest())
    recent_pal = [h.split("|")[0] for h in hist[-3:]]
    for _ in range(500):
        look = (rng.randrange(len(PALETTES)), rng.choice(HEAD_FONTS), rng.choice(BACKGROUNDS), rng.choice(CARDS),
                rng.choice(HEADERS), rng.choice(FRAMES), rng.choice(DECOR))
        key = "|".join(map(str, look))
        if key not in hist and str(look[0]) not in recent_pal:  # never the same look twice (last 200 posts)
            break
    hist = (hist + [key])[-200:]
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(hist))
    return look


class Look:
    def __init__(self, look):
        p = PALETTES[look[0]]
        self.name, self.bg, self.surface, self.ink, self.sub, self.acc, self.acc2 = p
        self.font, self.bgstyle, self.card, self.header = look[1:5]
        self.frame, self.decor = (look[5:7] if len(look) >= 7 else ("none", "none"))
        self.dark = sum(self.bg) < 300
        self.notes = False

    def body(self, weight, size):
        if self.notes:
            return HAND(int(size * 1.2))
        return F(weight, size)

    def head(self, size):
        if self.font == "mono":
            return MONO(int(size * 0.9))
        if self.font == "hand":
            return HAND(int(size * 1.15))
        return F("Bold", size)


def _background(L):
    img = Image.new("RGB", (W, H), L.bg)
    d = ImageDraw.Draw(img)
    faint = tuple(int(c * 0.92 + (255 if not L.dark else 60) * 0.08) for c in L.bg) if not L.dark else \
        tuple(min(255, c + 14) for c in L.bg)
    if L.bgstyle == "dots":
        for x in range(20, W, 40):
            for y in range(20, H, 40):
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=faint)
    elif L.bgstyle == "grid":
        for x in range(0, W, 60):
            d.line([x, 0, x, H], fill=faint)
        for y in range(0, H, 60):
            d.line([0, y, W, y], fill=faint)
    elif L.bgstyle == "stripes":
        for k in range(-H, W, 70):
            d.line([k, 0, k + H, H], fill=faint, width=14)
    elif L.bgstyle == "glow":
        g = Image.new("L", (W // 4, H // 4), 0)
        ImageDraw.Draw(g).ellipse([W // 8, -40, W // 4 + 60, H // 8], fill=120)
        img = Image.composite(Image.new("RGB", (W, H), L.acc), img, g.filter(ImageFilter.GaussianBlur(30)).resize((W, H)).point(lambda v: v // 3))
    elif L.bgstyle == "paper":
        img = Image.new("RGB", (W, H), (255, 253, 240))
        d = ImageDraw.Draw(img)
        for y in range(150, H, 52):
            d.line([0, y, W, y], fill=(186, 209, 240), width=2)
        d.line([110, 0, 110, H], fill=(240, 150, 150), width=3)
        for y in range(120, H, 260):
            d.ellipse([30, y, 62, y + 32], fill=(225, 225, 215))
    elif L.bgstyle == "corners":
        d.ellipse([-260, -260, 150, 150], fill=L.acc)
        d.ellipse([W - 200, H - 420, W + 240, H + 20], fill=L.acc2)
    d = ImageDraw.Draw(img)
    if L.bgstyle != "paper":
        if L.decor == "topstrip":
            d.rectangle([0, 0, W, 12], fill=L.acc)
            d.rectangle([0, 12, W // 3, 18], fill=L.acc2)
        elif L.decor == "sidestrip":
            d.rectangle([0, 0, 14, H], fill=L.acc)
            d.rectangle([14, 0, 20, H // 3], fill=L.acc2)
        elif L.decor == "cornertri":
            d.polygon([(W - 90, 0), (W, 0), (W, 90)], fill=L.acc)
            d.polygon([(0, H), (0, H - 60), (60, H)], fill=L.acc2)
        if L.frame == "thin":
            d.rectangle([24, 24, W - 24, H - 24], outline=L.sub, width=2)
        elif L.frame == "double":
            d.rectangle([20, 20, W - 20, H - 20], outline=L.acc, width=3)
            d.rectangle([30, 30, W - 30, H - 30], outline=L.sub, width=1)
        elif L.frame == "brackets":
            for (x, y, dx, dy) in ((24, 24, 1, 1), (W - 24, 24, -1, 1), (24, H - 24, 1, -1), (W - 24, H - 24, -1, -1)):
                d.line([x, y, x + 70 * dx, y], fill=L.acc, width=5)
                d.line([x, y, x, y + 70 * dy], fill=L.acc, width=5)
    return img


def _card(d, L, box, accent=None):
    x0, y0, x1, y1 = box
    a = accent or L.acc
    if L.card == "shadow":
        d.rounded_rectangle([x0 + 8, y0 + 10, x1 + 8, y1 + 10], radius=20, fill=tuple(max(0, c - 40) for c in L.bg))
        d.rounded_rectangle(box, radius=20, fill=L.surface)
    elif L.card == "outline":
        d.rounded_rectangle(box, radius=18, fill=L.surface, outline=a, width=3)
    elif L.card == "sharp":
        d.rectangle(box, fill=L.surface)
        d.rectangle([x0, y0, x0 + 8, y1], fill=a)
    else:
        d.rounded_rectangle(box, radius=26, fill=L.surface)


def _header(img, d, L, title, sub, label):
    y = 50
    if L.header == "band":
        d.rectangle([0, 0, W, 200], fill=L.acc)
        tf, tl, ts = wrap_fit(d, title, L.head, W - 120, 120, 62, 32, 1.1)
        yy = 40 if not label else 60
        if label:
            d.text((60, 22), label.upper(), font=F("Bold", 22), fill=L.surface if not L.dark else L.bg)
        for l in tl:
            d.text((60, yy), l, font=tf, fill=(255, 255, 255))
            yy += ts * 1.1
        y = 230
    else:
        if label:
            lf = F("Bold", 24)
            if L.header == "pill":
                lw = d.textlength(label.upper(), font=lf)
                d.rounded_rectangle([W / 2 - lw / 2 - 24, y, W / 2 + lw / 2 + 24, y + 48], radius=24, fill=L.acc)
                d.text((W / 2, y + 24), label.upper(), font=lf, fill=(255, 255, 255), anchor="mm")
            else:
                d.text((60 if L.header == "leftbar" else W // 2, y + 10), label.upper(), font=lf, fill=L.acc,
                       anchor="lm" if L.header == "leftbar" else "mm")
            y += 70
        tf, tl, ts = wrap_fit(d, title, L.head, W - 140, 200, 70, 34, 1.08)
        if L.header == "leftbar":
            d.rectangle([40, y, 52, y + len(tl) * ts * 1.08], fill=L.acc)
        for l in tl:
            if L.header == "leftbar":
                d.text((76, y), l, font=tf, fill=L.ink)
            else:
                d.text((W // 2, y), l, font=tf, fill=L.ink, anchor="mt")
            y += ts * 1.08
        y += 14
    if sub:
        sf, sl, ss = wrap_fit(d, sub, lambda z: L.body("Medium", z), W - 140, 90, 32, 22, 1.25)
        for l in sl:
            d.text((60 if L.header in ("leftbar", "band") else W // 2, y), l, font=sf, fill=L.sub,
                   anchor="la" if L.header in ("leftbar", "band") else "ma")
            y += ss * 1.25
        y += 16
    return y


def _footer(img, d, L, photo, name, role, page=None):
    from .visuals import name_card
    name_card(img, d, photo, name, role, H - 128, x0=60, x1=W - (250 if page else 60), dark=L.dark)
    if page:
        d.rounded_rectangle([W - 220, H - 106, W - 60, H - 46], radius=30, fill=L.acc)
        d.text((W - 140, H - 76), page, font=MONO(26), fill=(255, 255, 255), anchor="mm")


# ---- blocks: each takes (img, d, L, block, x0, y0, x1, max_h, measure) and returns used height ----
def _text_lines(d, text, font_maker, width, max_h, size, mn, lh=1.3):
    return wrap_fit(d, text, font_maker, width, max_h, size, mn, lh)


def b_text(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    f, ls, s = _text_lines(d, b.get("text", ""), lambda z: L.body("Medium", z), x1 - x0, mh, int(38 * k), 22)
    if not m:
        for l in ls:
            d.text((x0, y), l, font=f, fill=L.ink)
            y += s * 1.3
    return len(ls) * s * 1.3


def b_callout(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    f, ls, s = _text_lines(d, b.get("text", ""), lambda z: L.body("Bold", z), x1 - x0 - 70, mh - 50, int(40 * k), 22)
    h = len(ls) * s * 1.3 + 50
    if not m:
        d.rounded_rectangle([x0, y, x1, y + h], radius=22, fill=L.acc)
        yy = y + 25
        for l in ls:
            d.text((x0 + 35, yy), l, font=f, fill=(255, 255, 255))
            yy += s * 1.3
    return h


def b_list(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    items = b.get("items", [])[:10]
    style = b.get("style", "check")
    mark = {"check": "✓", "cross": "✗", "arrow": "→", "dot": "•"}.get(style)
    n = max(len(items), 1)
    per = mh / n
    size = int(min(36 * k, per / 1.5))
    total = 0
    for i, it in enumerate(items):
        f, ls, s = _text_lines(d, it, lambda z: L.body("Medium", z), x1 - x0 - 80, per - 8, size, 18)
        h = max(len(ls) * s * 1.3, s * 1.3) + 14
        if not m:
            col = L.acc if style != "cross" else (220, 38, 38)
            if style == "number":
                d.ellipse([x0, y + 2, x0 + 46, y + 48], fill=col)
                d.text((x0 + 23, y + 25), str(i + 1), font=F("Bold", 24), fill=(255, 255, 255), anchor="mm")
            else:
                d.text((x0 + 8, y), mark, font=MONO(int(s * 1.1)), fill=col)
            yy = y
            for l in ls:
                d.text((x0 + 70, yy), l, font=f, fill=L.ink)
                yy += s * 1.3
            y += h
        total += h
    return total


def b_stat(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    vf = fit_big(d, b.get("value", ""), L, x1 - x0, int(200 * k))
    lf, ll, ls = _text_lines(d, b.get("label", ""), lambda z: L.body("SemiBold", z), x1 - x0 - 40, 120, int(36 * k), 22)
    h = vf.size * 1.1 + len(ll) * ls * 1.3 + 20
    if not m:
        d.text(((x0 + x1) // 2, y), b.get("value", ""), font=vf, fill=L.acc, anchor="mt")
        yy = y + vf.size * 1.1
        for l in ll:
            d.text(((x0 + x1) // 2, yy), l, font=lf, fill=L.sub, anchor="mt")
            yy += ls * 1.3
    return h


def fit_big(d, text, L, w, size):
    while size > 40 and d.textlength(text, font=L.head(size)) > w:
        size -= 4
    return L.head(size)


def b_compare(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    gap = 24
    cw = (x1 - x0 - gap) // 2
    sides = [b.get("left", {}), b.get("right", {})]
    cols = [(220, 38, 38) if "myth" in sides[0].get("title", "").lower() or "don" in sides[0].get("title", "").lower()
             or "before" in sides[0].get("title", "").lower() else L.acc2, L.acc]
    hmax = 0
    for i, sd in enumerate(sides):
        cx = x0 + i * (cw + gap)
        items = sd.get("items", [])[:6]
        f = F("Medium", int(30 * k))
        lines = [(it, _wrap(d, it, f, cw - 70)) for it in items]
        h = 90 + sum(len(ls) * f.size * 1.3 + 14 for _, ls in lines)
        size = int(30 * k)
        while h > mh and size > 18:
            size -= 1
            f = F("Medium", size)
            lines = [(it, _wrap(d, it, f, cw - 70)) for it in items]
            h = 90 + sum(len(ls) * size * 1.3 + 14 for _, ls in lines)
        hmax = max(hmax, h)
        if not m:
            _card(d, L, (cx, y, cx + cw, y + min(h, mh)), cols[i])
            d.rounded_rectangle([cx, y, cx + cw, y + 66], radius=18, fill=cols[i])
            d.text((cx + cw // 2, y + 33), sd.get("title", "").upper(), font=F("Bold", 30), fill=(255, 255, 255), anchor="mm")
            yy = y + 86
            mk = "✗" if cols[i] == (220, 38, 38) else "✓"
            for it, ls in lines:
                d.text((cx + 20, yy), mk, font=MONO(size), fill=cols[i])
                for l in ls:
                    d.text((cx + 56, yy), l, font=f, fill=L.ink)
                    yy += size * 1.3
                yy += 14
    return min(hmax, mh)


def b_steps(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    items = b.get("items", [])[:7]
    n = max(len(items), 1)
    bh = min(120 * k, (mh - (n - 1) * 30) / n)
    show = b.get("_show", len(items))
    for i, it in enumerate(items):
        if not m and i < show:
            col = [L.acc, L.acc2][i % 2]
            _card(d, L, (x0 + 60, y, x1, y + bh), col)
            d.ellipse([x0, y + bh / 2 - 26, x0 + 52, y + bh / 2 + 26], fill=col)
            d.text((x0 + 26, y + bh / 2), str(i + 1), font=F("Bold", 26), fill=(255, 255, 255), anchor="mm")
            f, ls, s = _text_lines(d, it, lambda z: L.body("SemiBold", z), x1 - x0 - 120, bh - 16, int(32 * k), 18, 1.2)
            yy = y + bh / 2 - len(ls) * s * 1.2 / 2
            for l in ls:
                d.text((x0 + 90, yy), l, font=f, fill=L.ink)
                yy += s * 1.2
            if i < min(n, show) - 1:
                d.polygon([(x0 + 26 - 12, y + bh + 6), (x0 + 26 + 12, y + bh + 6), (x0 + 26, y + bh + 24)], fill=L.sub)
        y += bh + 30
    return n * bh + (n - 1) * 30


def b_code(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    from .visuals import _terminal
    if m:
        tmp = Image.new("RGB", (W, H))
        return _terminal(ImageDraw.Draw(tmp), x0, 0, x1, b.get("cmd", ""), b.get("output", ""), mh)
    return _terminal(d, x0, y, x1, b.get("cmd", ""), b.get("output", ""), mh) - y


def b_quote(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    f, ls, s = _text_lines(d, "“" + b.get("text", "") + "”", L.head, x1 - x0 - 40, mh - 60, int(54 * k), 28, 1.2)
    h = len(ls) * s * 1.2 + 60
    if not m:
        d.rectangle([x0, y, x0 + 10, y + h - 40], fill=L.acc)
        yy = y
        for l in ls:
            d.text((x0 + 36, yy), l, font=f, fill=L.ink)
            yy += s * 1.2
        if b.get("by"):
            d.text((x0 + 36, yy + 10), "— " + b["by"], font=F("SemiBold", 28), fill=L.sub)
    return h


def b_qa(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    qf, ql, qs = _text_lines(d, b.get("q", ""), lambda z: L.body("Bold", z), x1 - x0 - 100, mh * 0.35, int(34 * k), 20, 1.2)
    af, al, as_ = _text_lines(d, b.get("a", ""), lambda z: L.body("Medium", z), x1 - x0 - 100, mh * 0.6, int(30 * k), 18, 1.3)
    h = len(ql) * qs * 1.2 + len(al) * as_ * 1.3 + 50
    if not m:
        _card(d, L, (x0, y, x1, y + h))
        d.text((x0 + 22, y + 18), "Q", font=F("Bold", 36), fill=L.acc)
        yy = y + 20
        for l in ql:
            d.text((x0 + 70, yy), l, font=qf, fill=L.ink)
            yy += qs * 1.2
        d.text((x0 + 22, yy + 4), "A", font=F("Bold", 36), fill=L.acc2)
        yy += 8
        for l in al:
            d.text((x0 + 70, yy), l, font=af, fill=L.sub if not L.dark else L.ink)
            yy += as_ * 1.3
    return h


def b_timeline(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    items = b.get("items", [])[:8]
    n = max(len(items), 1)
    rh = min(110 * k, mh / n)
    if not m:
        d.line([x0 + 170, y + 10, x0 + 170, y + rh * n - 20], fill=L.acc, width=4)
    show = b.get("_show", len(items))
    for j, it in enumerate(items):
        if not m and j < show:
            d.text((x0, y + 4), it.get("time", ""), font=MONO(24), fill=L.sub)
            d.ellipse([x0 + 160, y + 8, x0 + 180, y + 28], fill=L.acc)
            f, ls, s = _text_lines(d, it.get("text", ""), lambda z: L.body("Medium", z), x1 - x0 - 210, rh - 8, int(30 * k), 17, 1.2)
            yy = y
            for l in ls:
                d.text((x0 + 205, yy), l, font=f, fill=L.ink)
                yy += s * 1.2
        y += rh
    return rh * n


def b_bars(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    items = b.get("items", [])[:8]
    n = max(len(items), 1)
    rh = min(100 * k, mh / n)
    mx = max([float(i.get("value", 0) or 0) for i in items] + [1])
    for i, it in enumerate(items):
        if not m:
            lf = fit_font_simple(d, it.get("label", ""), x1 - x0 - 20, 28)
            d.text((x0, y), it.get("label", ""), font=lf, fill=L.ink)
            bw = (x1 - x0 - 160) * float(it.get("value", 0) or 0) / mx
            d.rounded_rectangle([x0, y + 40, x0 + max(bw, 12), y + rh - 14], radius=10, fill=[L.acc, L.acc2][i % 2])
            d.text((x0 + max(bw, 12) + 14, y + 40 + (rh - 54) / 2), str(it.get("shown", it.get("value", ""))),
                   font=F("Bold", 28), fill=L.ink, anchor="lm")
        y += rh
    return rh * n


def fit_font_simple(d, text, w, size):
    while size > 16 and d.textlength(text, font=F("SemiBold", size)) > w:
        size -= 1
    return F("SemiBold", size)


def b_tree(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    br = b.get("branches", [])[:6]
    rf, rl, rs = _text_lines(d, b.get("root", ""), lambda z: L.body("Bold", z), x1 - x0 - 120, 120, int(38 * k), 22, 1.2)
    rh = len(rl) * rs * 1.2 + 40
    n = max(len(br), 1)
    bh = min(150 * k, (mh - rh - 40) / n - 16)
    if not m:
        d.rounded_rectangle([x0 + 60, y, x1 - 60, y + rh], radius=24, fill=L.acc)
        yy = y + 20
        for l in rl:
            d.text(((x0 + x1) // 2, yy), l, font=rf, fill=(255, 255, 255), anchor="mt")
            yy += rs * 1.2
        cy = y + rh + 40
        d.line([x0 + 40, y + rh, x0 + 40, cy + (n - 1) * (bh + 16) + bh / 2], fill=L.sub, width=4)
        for i, bb in enumerate(br):
            if i >= b.get("_show", len(br)):
                break
            d.line([x0 + 40, cy + bh / 2, x0 + 90, cy + bh / 2], fill=L.sub, width=4)
            _card(d, L, (x0 + 90, cy, x1, cy + bh), [L.acc2, L.acc][i % 2])
            lab = bb.get("label", "")
            lf = fit_font_simple(d, lab, x1 - x0 - 140, 30)
            d.text((x0 + 116, cy + 16), lab, font=lf, fill=[L.acc2, L.acc][i % 2])
            f, ls, s = _text_lines(d, bb.get("leaf", ""), lambda z: L.body("Medium", z), x1 - x0 - 150, bh - 60, int(28 * k), 16, 1.2)
            yy = cy + 56
            for l in ls:
                d.text((x0 + 116, yy), l, font=f, fill=L.ink)
                yy += s * 1.2
            cy += bh + 16
    return rh + 40 + n * (bh + 16)


def b_grid(img, d, L, b, x0, y, x1, mh, m, k=1.0):
    items = b.get("items", [])[:6]
    cols = 3 if len(items) in (3, 6) else 2
    rows = (len(items) + cols - 1) // cols or 1
    gap = 20
    cw = (x1 - x0 - gap * (cols - 1)) / cols
    ch = min(300 * k, (mh - gap * (rows - 1)) / rows)
    for i, it in enumerate(items):
        cx = x0 + (i % cols) * (cw + gap)
        cy = y + (i // cols) * (ch + gap)
        if not m:
            col = [L.acc, L.acc2][i % 2]
            _card(d, L, (cx, cy, cx + cw, cy + ch), col)
            tf = fit_font_simple(d, it.get("title", ""), cw - 40, 32)
            d.text((cx + 20, cy + 20), it.get("title", ""), font=tf, fill=col)
            f, ls, s = _text_lines(d, it.get("text", ""), lambda z: L.body("Medium", z), cw - 40, ch - 80, int(26 * k), 16, 1.25)
            yy = cy + 66
            for l in ls:
                d.text((cx + 20, yy), l, font=f, fill=L.ink)
                yy += s * 1.25
    return rows * ch + (rows - 1) * gap


BLOCKS = {"text": b_text, "callout": b_callout, "list": b_list, "stat": b_stat, "compare": b_compare, "steps": b_steps,
          "code": b_code, "quote": b_quote, "qa": b_qa, "timeline": b_timeline, "bars": b_bars, "tree": b_tree,
          "grid": b_grid}


def render_page(L, title, sub, label, blocks, name, role, photo, page=None):
    img = _background(L)
    d = ImageDraw.Draw(img)
    y = _header(img, d, L, title, sub, label) + 10
    blocks = [b for b in blocks if b.get("kind") in BLOCKS][:5]
    avail = H - 160 - y
    gap = 26
    # measure, then grow or shrink everything so the page is full but never overflows
    k = 1.0
    for _ in range(12):
        nat = [BLOCKS[b["kind"]](img, d, L, b, 60, 0, W - 60, avail, True, k) for b in blocks]
        total = sum(nat) + gap * max(len(blocks) - 1, 0)
        if total > avail and k > 0.55:
            k -= 0.08
        elif total < avail * 0.8 and k < 1.6:
            k += 0.1
        else:
            break
    nat = [BLOCKS[b["kind"]](img, d, L, b, 60, 0, W - 60, avail, True, k) for b in blocks]
    total = sum(nat) + gap * max(len(blocks) - 1, 0)
    y += max(0, (avail - total) / 2)  # centre what is left over
    for b, h in zip(blocks, nat):
        mh = min(h + 10, H - 160 - y)
        used = BLOCKS[b["kind"]](img, d, L, b, 60, y, W - 60, mh, bool(b.get("_ghost")), k)
        y += used + gap
    _footer(img, d, L, photo, name, role, page)
    return img


def make_look(v, seed):
    L = Look(pick_look(seed or json.dumps(v)[:200]))
    if v.get("family") in ("notes", "handwritten_notes"):  # notebook paper + handwriting
        L.notes, L.font, L.bgstyle, L.header, L.card = True, "hand", "paper", "pill", "outline"
        L.bg, L.surface, L.ink, L.sub = (255, 253, 240), (255, 253, 240), (30, 41, 99), (60, 70, 120)
        L.dark = False
    return L


def render_blocks(out, v, name, role, photo, seed=""):
    """v = {"type":"blocks","family":..., "title","subtitle","label","blocks":[...]} or with "pages":[{title,blocks}]"""
    if v.get("animate"):
        return render_animated(out, v, name, role, photo, seed)
    L = make_look(v, seed)
    pages = v.get("pages")
    if pages:
        n = len(pages) + 1
        imgs = [render_page(L, v.get("title", ""), v.get("subtitle", ""), v.get("label", ""),
                            [{"kind": "callout", "text": v.get("hook", "Swipe to read  >>")}], name, role, photo, f"1/{n}")]
        for i, p in enumerate(pages[:8], 2):
            imgs.append(render_page(L, p.get("title", ""), p.get("subtitle", ""), "", p.get("blocks", []), name, role,
                                    photo, f"{i}/{n}"))
        imgs[0].save(out, quality=95)
        pdf = Path(out).with_suffix(".pdf")
        imgs[0].save(pdf, save_all=True, append_images=imgs[1:], resolution=150)
        return pdf
    img = render_page(L, v.get("title", ""), v.get("subtitle", ""), v.get("label", ""), v.get("blocks", []), name, role, photo)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=95)
    return out


def render_animated(out, v, name, role, photo, seed=""):
    """Animated diagram: the page builds itself one step / branch / event at a time, then holds. GIF."""
    import copy
    L = make_look(v, seed)
    blocks = v.get("blocks", [])
    grow = next((b for b in blocks if b.get("kind") in ("steps", "timeline", "tree")), None)
    n = len((grow or {}).get("items") or (grow or {}).get("branches") or [])
    frames, durs = [], []
    for k in range(0, n + 1):
        vv = copy.deepcopy(blocks)
        for b in vv:
            if b.get("kind") in ("steps", "timeline", "tree"):
                b["_show"] = k
            elif b.get("kind") in ("callout", "list") and k < n:
                b["_ghost"] = True  # keeps its space so the layout never jumps
        page = render_page(L, v.get("title", ""), v.get("subtitle", ""), v.get("label", ""), vv, name, role, photo)
        frames.append(page.resize((864, 1080), Image.LANCZOS).convert("RGB"))
        durs.append(900 if k == 0 else 1300 if k < n else 5000)
    # one shared 256-colour palette from the final frame (keeps his face natural, no posterised skin)
    pal = frames[-1].quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for f in frames]
    gif = Path(out).with_suffix(".gif")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=False)
    frames[-1].convert("RGB").save(out, quality=92)
    return gif
