"""Premium picture designs, drawn as web pages and photographed by Chrome (already on GitHub's runners, free).

Each design is a different real-world object or layout, built around ONE idea in large type: a magazine cover, a report
corrected in red ink, a phone lock screen, a parcel label, a receipt. His own photo is part of every design, each time in
another way. The picture shows his name only, never a job title (he asked). render(out, v, name) returns the finished file: a picture, or a GIF for the ANIMATED ones."""
import html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "assets" / "fonts" / "web"
PORTRAIT = ROOT / "assets" / "brand" / "portrait.png"   # his real headshot, background removed
W, H = 1080, 1350

FACES = [("Editorial", "instrument-serif-latin-400-normal", 400, "normal"), ("Editorial", "instrument-serif-latin-400-italic", 400, "italic"),
         ("Black", "archivo-black-latin-400-normal", 400, "normal"), ("Tall", "anton-latin-400-normal", 400, "normal"),
         ("Sans", "bricolage-grotesque-latin-600-normal", 600, "normal"), ("Sans", "bricolage-grotesque-latin-800-normal", 800, "normal"),
         ("Mono", "ibm-plex-mono-latin-400-normal", 400, "normal"), ("Mono", "ibm-plex-mono-latin-600-normal", 600, "normal"),
         ("Text", "source-serif-4-latin-400-normal", 400, "normal"), ("Text", "source-serif-4-latin-600-normal", 600, "normal"), ("Round", "bagel-fat-one-latin-400-normal", 400, "normal"),
         ("Poster", "big-shoulders-display-latin-900-normal", 900, "normal"), ("Hand", "caveat-latin-700-normal", 700, "normal"),
         ("Soft", "fraunces-latin-900-normal", 900, "normal"), ("Pixel", "pixelify-sans-latin-700-normal", 700, "normal"),
         ("Wide", "syne-latin-800-normal", 800, "normal")]

# every element with data-fit="N" shrinks (never below N px) until its text fits its box
FIT = """<script>document.fonts.ready.then(()=>{for(const e of document.querySelectorAll('[data-fit]')){
let s=parseFloat(getComputedStyle(e).fontSize),m=+e.dataset.fit;
while(s>m&&(e.scrollHeight>e.clientHeight+s*.3||e.scrollWidth>e.clientWidth+2)){s-=2;e.style.fontSize=s+'px'}}
document.body.dataset.done=1})</script>"""


def chrome():
    for c in (os.environ.get("CHROME_BIN"), "google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if c and shutil.which(c):
            return shutil.which(c)
    raise RuntimeError("Chrome not found")


def esc(s):
    return html.escape(str(s or ""))


def shoot(pages, css):
    """[page html] -> [picture]. All pages are one tall screenshot, cut into 1080x1350 pieces."""
    faces = "".join(f"@font-face{{font-family:{n};font-weight:{w};font-style:{s};src:url('{(WEB / f).as_uri()}.woff2')}}"
                    for n, f, w, s in FACES)
    faces += f"@font-face{{font-family:Deva;font-weight:600;src:url('{(WEB.parent / 'Poppins-SemiBold.ttf').as_uri()}')}}"
    doc = (f"<!doctype html><meta charset=utf-8><style>{faces}*{{box-sizing:border-box;margin:0;padding:0}}"
           f"body{{width:{W}px;background:#fff;font-family:Sans,'Noto Color Emoji',sans-serif;-webkit-font-smoothing:antialiased}}"
           f".p{{position:relative;width:{W}px;height:{H}px;overflow:hidden}}.a{{position:absolute}}{css}</style>"
           + "".join(f"<div class='p'>{p}</div>" for p in pages) + FIT)
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "x.html").write_text(doc, encoding="utf-8")
        shot = Path(t) / "x.png"
        subprocess.run([chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--allow-file-access-from-files", f"--user-data-dir={t}/u", "--virtual-time-budget=4000",
                        f"--window-size={W},{H * len(pages) + 200}", f"--screenshot={shot}", (Path(t) / "x.html").as_uri()],
                       check=True, capture_output=True, timeout=90)
        im = Image.open(shot).convert("RGB")
    return [im.crop((0, k * H, W, (k + 1) * H)) for k in range(len(pages))]


def cover(v, name):
    """Magazine cover: his portrait, large, in front of the headline."""
    bg, ink, pop = _tone(v, [("#ff4b1f", "#140b06", "#fff4e6"), ("#ffd02b", "#17120a", "#fff8dd"), ("#29c4a9", "#06201b", "#eafff9"),
                             ("#8f7bff", "#120a33", "#f1edff")])
    css = f""".c{{background:{bg};color:{ink}}}
.h{{left:44px;top:120px;width:992px;height:560px;font:400 330px/1.04 Tall;text-transform:uppercase;letter-spacing:-4px}}
.h2{{left:56px;bottom:84px;width:560px;height:230px;font:400 68px/1 Editorial;color:{pop};display:flex;align-items:flex-end}}"""
    return [f"""<div class='c a' style='inset:0'></div>
<div class='a' style='left:56px;right:56px;top:44px;display:flex;justify-content:space-between;font:600 28px Sans;color:{ink};border-bottom:3px solid {ink};padding-bottom:16px'><span>{esc(v.get('label'))}</span><span>{esc(v.get('date'))}</span></div>
<div class='a h' data-fit=120 style='color:{ink}'>{esc(v['headline']).replace(chr(10), '<br>')}</div>
<img class='a' src='{PORTRAIT.as_uri()}' style='width:860px;right:-70px;bottom:-60px;filter:grayscale(1) contrast(1.12);-webkit-mask-image:linear-gradient(90deg,transparent,#000 22%)'>
<div class='a' style='left:0;right:0;bottom:0;height:520px;background:linear-gradient(transparent,rgba(12,6,3,.86) 70%)'></div>
<div class='a h2' data-fit=40><span>{esc(v['line'])}</span></div>
<div class='a' style='left:58px;right:56px;bottom:36px;font:600 27px Sans;color:{pop}'>{esc(name)}</div>"""], css


def redline(v, name):
    """A typed statement corrected by hand in red ink: what was said first, and what turned out to be true."""
    css = """.pp{inset:0;background:#e9e4d8}.sh{left:70px;top:70px;width:940px;height:1210px;background:#fffdf7;box-shadow:0 30px 60px rgba(60,45,20,.22)}
.t{font:400 60px/1.3 Text;color:#1c1a17}.w{position:relative;white-space:nowrap}.w svg{position:absolute;left:-3%;top:18%;width:106%;height:80%;overflow:visible}
.r{font:italic 400 176px/.92 Editorial;color:#d3131f}"""
    before, wrong, after = esc(v.get("before")), esc(v["wrong"]), esc(v.get("after"))
    return [f"""<div class='a pp'></div><div class='a sh'></div>
<div class='a' style='left:140px;right:140px;top:140px;display:flex;justify-content:space-between;font:600 27px Mono;color:#1c1a17'><span>{esc(v.get('label'))}</span><span>{esc(v.get('date'))}</span></div>
<div class='a' style='left:140px;right:140px;top:196px;border-top:3px solid #1c1a17'></div>
<div class='a t' data-fit=40 style='left:140px;top:250px;width:800px;height:330px;font-size:84px;line-height:1.22'>{before} <span class='w'>{wrong}<svg viewBox='0 0 100 40' preserveAspectRatio=none><path d='M1 24 C20 14 38 27 58 17 S88 22 99 12 M3 31 C30 20 60 31 97 20' fill=none stroke='#d3131f' stroke-width=6 vector-effect=non-scaling-stroke stroke-linecap=round /></svg></span> {after}</div>
<div class='a r' data-fit=80 style='left:140px;top:560px;width:800px;height:330px;display:flex;align-items:center;transform:rotate(-3deg)'><span>{esc(v['truth'])}</span></div>
<div class='a t' data-fit=30 style='left:140px;top:965px;width:560px;height:190px;font-size:40px'>{esc(v.get('note'))}</div>
<div class='a' style='left:740px;top:930px;width:210px;height:250px;overflow:hidden;background:#d8d2c3;transform:rotate(4deg);border:10px solid #fff;box-shadow:0 12px 26px rgba(60,45,20,.35)'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:300px;left:-55px;bottom:-34px'></div>
<div class='a' style='left:140px;top:1196px;font:600 27px Mono;color:#1c1a17'>{esc(name)}</div>"""], css


def lockscreen(v, name):
    """A phone in a dark room. The notifications arrive one after another; the last one is the point of the post."""
    items = v["items"][:4]
    css = """.n{background:#0a0d1c}.g{left:-200px;top:-260px;width:1480px;height:1100px;background:radial-gradient(closest-side,#3b3f9c,transparent);opacity:.75}
.c{display:flex;gap:26px;align-items:center;margin:0 0 20px;padding:26px 30px;border-radius:38px;background:rgba(255,255,255,.13);color:#fff}
.c.l{background:#ffd23f;color:#17130a}.i{flex:none;width:82px;height:82px;border-radius:22px;display:flex;align-items:center;justify-content:center;font:800 40px Sans}
.c b,.c span{max-height:78px;overflow:hidden}.c b{display:block;font:800 35px/1.15 Sans}.c span{font:600 30px/1.3 Sans;opacity:.86}.c em{margin-left:auto;align-self:flex-start;font:600 25px Sans;opacity:.65;white-space:nowrap}"""
    cols = ["#ff5a4f", "#4f8cff", "#2fbf8f"]
    pages = []
    for k in range(len(items) + 1):
        rows = ""
        for i, x in enumerate(items):
            last = i == len(items) - 1
            pic = (f"<div class=i style='background:#17130a;overflow:hidden;position:relative'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:118px;left:-19px;bottom:-22px'></div>"
                   if last else f"<div class=i style='background:{cols[i % 3]}'>{esc(x.get('icon') or '!')}</div>")
            rows += (f"<div class='c{' l' if last else ''}' style='visibility:{'visible' if i < k else 'hidden'}'>{pic}"
                     f"<div><b>{esc(x['title'])}</b><span>{esc(x['text'])}</span></div><em>{esc(x.get('time'))}</em></div>")
        clock = items[max(0, k - 1)].get("time") or v.get("clock", "")
        pages.append(f"""<div class='a n' style='inset:0'></div><div class='a g'></div>
<div class='a' style='left:0;right:0;top:84px;text-align:center;color:#fff;font:600 38px Sans;opacity:.85'>{esc(v.get('day'))}</div>
<div class='a' style='left:0;right:0;top:112px;text-align:center;color:#fff;font:600 270px/1.1 Sans;letter-spacing:-10px'>{esc(clock)}</div>
<div class='a' style='left:64px;right:64px;top:480px'>{rows}</div>
<div class='a' data-fit=34 style='left:64px;right:64px;bottom:100px;height:170px;display:flex;align-items:center;justify-content:center;text-align:center;color:#fff;font:400 72px/1.1 Editorial;visibility:{'visible' if k == len(items) else 'hidden'}'><span>{esc(v.get('line'))}</span></div>
<div class='a' style='left:0;right:0;bottom:44px;text-align:center;color:#fff;font:600 26px Sans;opacity:.75'>{esc(name)}</div>""")
    return pages, css


def parcel(v, name):
    """A shipping label on a parcel with one stamp for every stop of the journey."""
    bars = "".join(f"<i style='display:inline-block;height:100%;width:{2 + (ord(c) * 7 + i * 5) % 9}px;margin-right:{3 + (ord(c) + i) % 6}px;background:#111'></i>"
                   for i, c in enumerate((v["headline"] * 3)[:58]))
    css = """.b{inset:0;background:#c99a62;background-image:repeating-linear-gradient(0deg,rgba(90,55,15,.06) 0 2px,transparent 2px 9px)}
.tp{left:430px;top:0;width:220px;height:1350px;background:rgba(238,214,170,.55)}
.l{left:70px;top:84px;width:940px;height:1130px;background:#fff;box-shadow:0 18px 40px rgba(70,40,5,.35);color:#111}
.s{border:7px solid;border-radius:16px;padding:12px 26px;font:400 66px/1 Black;text-transform:uppercase;letter-spacing:1px;opacity:.88;mix-blend-mode:multiply}"""
    pos = [(115, 625, -6, "#1746c9"), (440, 722, 4, "#c81e2b"), (130, 806, 3, "#0c7a43")]
    stamps = "".join(f"<div class='a s' style='left:{x}px;top:{y}px;transform:rotate({r}deg);color:{c}'>{esc(s)}</div>"
                     for (x, y, r, c), s in zip(pos, v.get("stamps", [])))
    return [f"""<div class='a b'></div><div class='a tp'></div><div class='a l'></div>
<div class='a' style='left:70px;top:84px;width:940px;height:104px;background:#111;color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 40px;font:600 30px Mono'><span>{esc(v.get('label'))}</span><span>{esc(v.get('code'))}</span></div>
<div class='a' data-fit=70 style='left:110px;top:222px;width:860px;height:380px;font:400 132px/.95 Black;letter-spacing:-5px'>{esc(v['headline'])}</div>
{stamps}
<div class='a' style='left:70px;width:940px;top:930px;border-top:4px dashed #111'></div>
<div class='a' style='left:110px;top:962px;width:150px;height:180px;background:#ffd23f;overflow:hidden'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:228px;left:-39px;bottom:-22px'></div>
<div class='a' style='left:286px;top:958px;width:690px'><div style='font:600 24px Mono'>FROM</div><div style='font:800 42px/1.15 Sans'>{esc(name)}</div><div style='height:22px'></div><div data-fit=24 style='font:600 30px/1 Sans;height:62px'>{esc(v.get('note'))}</div></div>
<div class='a' style='left:110px;top:1152px;width:860px;height:42px;overflow:hidden;white-space:nowrap'>{bars}</div>"""], css


def giant(v, name):
    """One number so large that it fills the picture."""
    bg, ink, pop = _tone(v, [("#d9ff3d", "#10140a", "#10140a"), ("#1f3cff", "#ffffff", "#ffe14d"), ("#f3d9ff", "#2b0a3d", "#7a12b8"),
                             ("#0f2e23", "#f4efe2", "#ffb52e")])
    css = f""".g{{background:{bg};color:{ink}}}.x{{left:44px;top:120px;width:992px;height:640px;font:400 760px/1 Tall;letter-spacing:-10px;
display:flex;align-items:center;white-space:nowrap;color:{pop}}}"""
    return [f"""<div class='a g' style='inset:0'></div>
<div class='a' style='left:56px;right:56px;top:48px;font:600 30px Sans;color:{ink}'>{esc(v.get('label'))}</div>
<div class='a x' data-fit=120><span>{esc(v['big'])}</span></div>
<div class='a' style='left:56px;right:56px;top:800px;border-top:5px solid {ink}'></div>
<div class='a' data-fit=40 style='left:56px;top:830px;width:640px;height:270px;font:400 84px/1 Editorial;color:{ink}'>{esc(v['line'])}</div>
<div class='a' data-fit=24 style='left:56px;top:1125px;width:600px;height:110px;font:600 32px/1.3 Sans;color:{ink};opacity:.85'>{esc(v.get('note'))}</div>
<div class='a' style='left:56px;bottom:44px;font:800 28px Sans;color:{ink}'>{esc(name)}</div>
<div class='a' style='right:0;bottom:0;width:330px;height:470px;overflow:hidden;background:{ink}'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:520px;left:-95px;bottom:0;filter:grayscale(1) contrast(1.12) brightness(1.08)'></div>"""], css


def versus(v, name):
    """Two halves, two opposite choices, his face on the line between them."""
    a, b, ink = _tone(v, [("#ff7ab8", "#1b1036", "#1b1036"), ("#ffc93d", "#123a8c", "#141414"), ("#8fe3c0", "#3a0d2e", "#10231b"),
                          ("#ffb199", "#0b3b3c", "#2a0f06")])

    def half(x, top, col, flip):
        return (f"<div class='a' style='left:60px;top:{top}px;width:960px;height:470px;color:{col};display:flex;flex-direction:column;"
                f"justify-content:{'flex-end' if flip else 'flex-start'}'><div data-fit=60 style='max-height:320px;font:400 150px/1 Black;"
                f"letter-spacing:-5px'>{esc(x['title'])}</div><div data-fit=28 style='max-height:130px;margin-top:22px;"
                f"width:{680 if not flip else 900}px;font:600 38px/1.25 Sans'>{esc(x.get('text'))}</div></div>")
    css = f""".u{{inset:0;background:{a}}}.d{{inset:0;background:{b};clip-path:polygon(0 56%,100% 44%,100% 100%,0 100%)}}"""
    return [f"""<div class='a u'></div><div class='a d'></div>{half(v['left'], 70, ink, False)}{half(v['right'], 800, '#fff', True)}
<div class='a' style='right:74px;top:548px;width:250px;height:250px;border-radius:50%;overflow:hidden;background:#fff;border:12px solid #fff'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:300px;left:-37px;bottom:-54px'></div>
<div class='a' style='left:60px;bottom:28px;font:600 27px Sans;color:#fff;opacity:.85'>{esc(name)}</div>"""], css


def receipt(v, name):
    """A shop receipt that prints line by line: what something really consists of, or really takes. Animated."""
    items = v["items"][:6]
    tone = _tone(v, ["#1f7a5c", "#e2543a", "#3b49c4", "#7b3fa0"])
    css = f""".bg{{inset:0;background:{tone}}}.r{{left:170px;width:740px;background:#fffef9;color:#151515;box-shadow:0 26px 50px rgba(0,0,0,.3);
clip-path:polygon(0 0,100% 0,100% calc(100% - 22px),{",".join(f"{100 - k * 5}% calc(100% - {0 if k % 2 else 22}px)" for k in range(1, 20))},0 calc(100% - 22px))}}
.row{{display:flex;justify-content:space-between;gap:24px;font:600 34px/1.25 Mono;margin-bottom:20px}}.row b{{white-space:nowrap;font-weight:600}}"""
    pages = []
    for k in range(1, len(items) + 2):
        done = k > len(items)
        rows = "".join(f"<div class=row style='visibility:{'visible' if i < k else 'hidden'}'><span>{esc(x['name'])}</span><b>{esc(x.get('value'))}</b></div>"
                       for i, x in enumerate(items))
        see = "visible" if done else "hidden"
        pages.append(f"""<div class='a bg'></div>
<div class='a r' style='top:70px;height:1210px;padding:54px 56px'>
<div data-fit=44 style='height:170px;font:400 78px/1.05 Black;letter-spacing:-3px;text-align:center'>{esc(v['title'])}</div>
<div style='text-align:center;font:400 27px Mono;margin:14px 0 26px'>{esc(v.get('label'))}</div><div style='border-top:4px dashed #151515;margin-bottom:28px'></div>
<div data-fit=20 style='height:420px'>{rows}</div>
<div style='visibility:{see}'><div style='border-top:4px dashed #151515;padding-top:22px;display:flex;justify-content:space-between;align-items:baseline;font:600 40px Mono'><span>TOTAL</span></div>
<div data-fit=34 style='height:130px;margin-top:6px;font:400 64px/1 Editorial'>{esc(v['total'])}</div></div>
<div style='position:absolute;left:56px;bottom:62px;display:flex;align-items:center;gap:22px;font:600 28px Mono'><div style='position:relative;width:120px;height:120px;background:{tone};overflow:hidden'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:170px;left:-25px;bottom:-16px'></div><span>Served by<br>{esc(name)}</span></div></div>""")
    return pages, css


def flood(v, name):
    """A wall of the same harmless message with the one that matters lost in it, then lit up. Animated."""
    css = """.bk{inset:0;background:#0f1512}.m{position:absolute;white-space:nowrap;padding:13px 24px;border-radius:14px;font:600 29px Mono;background:#1c2a23;color:#7fd6a4}
.m.h{background:#ff4a3d;color:#fff}"""
    pages, cols = [], 3
    for k in (0, 1, 2):
        wall = ""
        for i in range(17 * cols):
            row, col = divmod(i, cols)
            hit = i == 7 * cols + 1
            show = f"opacity:{1 if hit and k else (.5 if k < 2 else .22) if not hit else .5}"
            wall += (f"<div class='m{' h' if hit and k else ''}' style='left:{-70 + col * 400 + (row % 2) * 60}px;top:{-10 + row * 74}px;width:380px;overflow:hidden;{show}"
                     f"{';transform:scale(1.35);z-index:3;overflow:visible;width:auto' if hit and k else ''}'>{esc(v['signal'] if hit else v['noise'])}</div>")
        last = "visible" if k == 2 else "hidden"
        pages.append(f"""<div class='a bk'></div>{wall}
<div class='a' style='inset:0;visibility:{last};background:linear-gradient(transparent 50%,#0f1512 78%)'></div>
<div class='a' data-fit=50 style='visibility:{last};left:60px;top:860px;width:700px;height:360px;display:flex;align-items:flex-end;font:400 112px/.98 Editorial;color:#fff'><span>{esc(v['line'])}</span></div>
<div class='a' style='left:60px;bottom:48px;visibility:{last};font:600 27px Sans;color:#fff;opacity:.8'>{esc(name)}</div>
<img class='a' src='{PORTRAIT.as_uri()}' style='visibility:{last};width:440px;right:-60px;bottom:0;filter:grayscale(1) contrast(1.1);-webkit-mask-image:linear-gradient(90deg,transparent,#000 20%)'>""")
    return pages, css


def _tone(v, tones):
    """Colours that stay the same for one post and change from post to post."""
    import hashlib
    return tones[int(hashlib.md5(str(v.get("headline") or v.get("line") or v.get("title") or v.get("left")).encode()).hexdigest(), 16) % len(tones)]


DESIGNS = {"cover": cover, "redline": redline, "lockscreen": lockscreen, "parcel": parcel, "giant": giant, "versus": versus,
           "receipt": receipt, "flood": flood}
ANIMATED = {"lockscreen", "receipt", "flood"}

SPECS = {  # what Claude fills in; every word limit keeps the type large
    "cover": 'a magazine cover with his portrait: {"label":"section, max 3 words","date":"e.g. 22 Dec 2026","headline":"max 7 short '
             'words, line breaks as \\n, 2-3 lines","line":"the fact behind it, max 14 words"}',
    "redline": 'a printed statement corrected by hand in red ink, for something people believed or were told that turned out '
               'different: {"label":"max 3 words","date":"max 18 characters","before":"start of the sentence, max 4 words","wrong":'
               '"the wrong part, max 3 words","after":"rest of the sentence or empty","truth":"what is true, max 6 words","note":'
               '"max 20 words"}. before + wrong + after must read as one sentence',
    "lockscreen": 'an animated phone lock screen where 4 notifications arrive one by one and tell a small story, the last one being '
                  'the point: {"day":"weekday","items":[{"title":"max 4 words","text":"max 6 words","time":"e.g. 3:07","icon":"one '
                  'character: ! ? ✓ ☎ or a letter"} x4],"line":"the lesson, max 9 words"}. A picture of a common situation, never '
                  'claimed as a real message',
    "parcel": 'a parcel with a shipping label and stamps, for anything that moves through stages: {"label":"max 4 words","code":"max 8 '
              'characters","headline":"max 6 words","stamps":["max 10 characters" x3],"note":"max 11 words"}',
    "giant": 'one REAL number filling the picture: {"label":"max 4 words","big":"the number with its unit, max 5 characters","line":'
             '"what it is, max 9 words","note":"who says so and when, max 14 words"}',
    "versus": 'the picture split into two opposite choices: {"left":{"title":"max 3 words","text":"max 10 words"},"right":{"title":'
              '"max 3 words","text":"max 10 words"}}',
    "receipt": 'a shop receipt that prints line by line, showing what something really takes or really consists of: {"title":"max 4 '
               'words","label":"max 5 words","items":[{"name":"max 3 words","value":"max 8 characters, facts from the post, no '
               'invented figures and no money"} x4-6],"total":"the punchline, max 8 words"}',
    "flood": 'an animated wall of one harmless message repeated many times, with the single one that matters lost in it: {"noise":"max '
             '18 characters","signal":"max 18 characters","line":"the point, max 7 words"}',
}


def spec(design):
    return ('a premium picture with ONE idea in large type, understood in 2 seconds by anyone. Few everyday words, no list of tips, '
            f'only facts from the post. {SPECS[design]}. Add "type":"look","design":"{design}" to that JSON.')


# ---- the number deck (one moving picture): every page gets its own picture of the number ----
FIELDS = [("#ff4b1f", "#170a05", "#fff1e6"), ("#10131f", "#f5f2ea", "#7cf5c4"), ("#ffd02b", "#17120a", "#d3131f"), ("#e9e4d8", "#1c1a17", "#d3131f"),
          ("#1f3cff", "#ffffff", "#ffe14d"), ("#5b1220", "#ffe9e4", "#ff7a5c"), ("#bfe3ff", "#0a2036", "#0b56c9"), ("#0f2e23", "#f4efe2", "#ffb52e")]


def _art(s, ink, pop):
    """A drawing that shows the number, 968 x 470. s['art'] = [kind, values...]; unknown or missing = no drawing."""
    kind, *a = s.get("art") or [""]
    svg = lambda x: f"<svg viewBox='0 0 968 470' width=968 height=470 style='display:block;overflow:visible'>{x}</svg>"
    if kind == "dots":  # a[0] of 100 people
        n = round(float(a[0]))
        return svg("".join(f"<circle cx={24 + (i % 20) * 48.4} cy={50 + (i // 20) * 92} r=19 fill='{pop if i < n else 'none'}' stroke='{pop if i < n else ink}' stroke-width=4 />"
                           for i in range(100)))
    if kind == "clock":  # a[0] minutes of an hour
        import math
        t = float(a[0]) / 60 * 2 * math.pi
        x, y = 484 + 215 * math.sin(t), 235 - 215 * math.cos(t)
        ticks = "".join(f"<line x1=484 y1=8 x2=484 y2={34 if i % 5 else 52} stroke='{ink}' stroke-width={4 if i % 5 else 9} transform='rotate({i * 6} 484 235)'/>" for i in range(60))
        return svg(f"{ticks}<path d='M484 235 L484 20 A215 215 0 0 1 {x:.0f} {y:.0f} Z' fill='{pop}'/><circle cx=484 cy=235 r=14 fill='{ink}'/>")
    if kind == "drop":  # a[0] percent less than before
        h = 440 * (1 - float(a[0]) / 100)
        return svg(f"<rect x=0 y=20 width=460 height=440 fill='{ink}'/><rect x=508 y=20 width=460 height=440 fill='none' stroke='{ink}' stroke-width=4 stroke-dasharray='14 12'/>"
                   f"<rect x=508 y={460 - h:.0f} width=460 height={h:.0f} fill='{pop}'/>")
    if kind == "crowd":  # a wall of 2,500 squares
        return svg("".join(f"<rect x={(i % 100) * 9.7:.1f} y={(i // 100) * 18.6:.1f} width=6.6 height=13 fill='{pop if (i * 7919) % 11 else ink}'/>" for i in range(2500)))
    if kind == "escape":  # something leaves its box
        return svg(f"<path d='M560 60 H60 V430 H560 V310 M560 190 V60' fill=none stroke='{ink}' stroke-width=18 />"
                   f"<path d='M310 245 C420 245 470 250 560 250 S760 330 880 150' fill=none stroke='{pop}' stroke-width=8 stroke-dasharray='4 22' stroke-linecap=round /><circle cx=890 cy=135 r=46 fill='{pop}'/>")
    if kind == "missing":  # one of many is gone
        return svg("".join(f"<circle cx={60 + (i % 8) * 121} cy={60 + (i // 8) * 118} r=46 " + (f"fill=none stroke='{pop}' stroke-width=7 stroke-dasharray='12 12'" if i == 13 else f"fill='{ink}'") + "/>"
                           for i in range(32)))
    if kind == "hours":  # a whole day, hour by hour
        return svg("".join(f"<rect x={i * 40.6:.0f} y={70 + (i * 37) % 60} width=29 height={390 - (i * 37) % 60} rx=6 fill='{pop}'/>" for i in range(24)))
    if kind == "names":  # old name struck out, new one next to it
        rows = "".join(f"<div style='display:flex;gap:34px;align-items:baseline;margin-bottom:44px;white-space:nowrap'><span style='opacity:.6;text-decoration:line-through {pop} 9px'>{esc(o)}</span>"
                       f"<span style='color:{pop};font-style:italic'>{esc(n)}</span></div>" for o, n in a)
        return f"<div style='font:400 90px/1 Editorial;padding-top:90px'>{rows}</div>"
    return ""


def deck(out, v, name):
    slides = [s for s in v.get("slides", []) if s.get("big") and s.get("title")][:8]
    if len(slides) < 3:
        raise ValueError("a number deck needs at least 3 slides")
    n, face = len(slides), PORTRAIT.as_uri()
    pages = [f"""<div class='a' style='inset:0;background:#ff4b1f'></div>
<div class='a' style='left:56px;right:56px;top:44px;display:flex;justify-content:space-between;font:600 30px Sans;color:#170a05;border-bottom:3px solid #170a05;padding-bottom:16px'><span>{esc(v.get('label'))}</span><span>{n} numbers</span></div>
<div class='a' data-fit=160 style='left:40px;top:110px;width:1000px;height:640px;display:flex;align-items:center;justify-content:center;white-space:nowrap;font:400 640px/1 Tall;letter-spacing:-14px;color:#170a05'><span>{esc(v['title'])}</span></div>
<img class='a' src='{face}' style='width:900px;left:90px;bottom:-70px;filter:grayscale(1) contrast(1.12)'>
<div class='a' style='left:0;right:0;bottom:0;height:480px;background:linear-gradient(transparent,rgba(12,6,3,.92) 62%)'></div>
<div class='a' data-fit=50 style='left:56px;right:56px;bottom:112px;height:170px;display:flex;align-items:flex-end;font:400 92px/.95 Editorial;color:#fff1e6'><span>{esc(v.get('subtitle'))}</span></div>
<div class='a' style='left:58px;right:56px;bottom:44px;display:flex;justify-content:space-between;font:600 28px Sans;color:#fff1e6'><span>{esc(name)}</span><span>Swipe &rarr;</span></div>"""]
    for k, s in enumerate(slides):
        bg, ink, pop = FIELDS[(k + 1) % len(FIELDS)]
        art = _art(s, ink, pop)
        top, size = (560, 250) if art else (130, 560)
        pages.append(f"""<div class='a' style='inset:0;background:{bg}'></div>
<div class='a' style='left:56px;right:56px;top:40px;display:flex;justify-content:space-between;font:600 30px Sans;color:{ink}'><span>{esc(s.get('tag'))}</span><span>{k + 1} / {n}</span></div>
<div class='a' style='left:56px;top:100px;width:968px;height:470px;color:{ink}'>{art}</div>
<div class='a' data-fit=90 style='left:52px;top:{top + 20}px;width:976px;height:{size}px;display:flex;align-items:center;white-space:nowrap;font:400 {int(size * .9)}px/1 Tall;letter-spacing:-4px;color:{ink}'><span>{esc(s['big'])}</span></div>
<div class='a' data-fit=44 style='left:56px;top:846px;width:968px;height:170px;font:400 80px/1 Editorial;color:{ink}'>{esc(s['title'])}</div>
<div class='a' data-fit=28 style='left:56px;top:1036px;width:940px;height:150px;font:600 36px/1.32 Sans;color:{ink};opacity:.88'>{esc(s.get('text'))}</div>
<div class='a' style='left:56px;right:56px;bottom:40px;display:flex;align-items:center;gap:20px;border-top:3px solid {ink};padding-top:20px;color:{ink}'><div style='position:relative;width:64px;height:64px;border-radius:50%;overflow:hidden;background:{pop}'><img src='{face}' style='position:absolute;width:84px;left:-10px;bottom:-10px'></div><span style='font:800 27px Sans;white-space:nowrap'>{esc(name)}</span><span style='margin-left:auto;font:600 23px Sans;opacity:.8;text-align:right'>{esc(s.get('source'))}</span></div>""")
    cells = "".join(f"<div data-fit=50 style='height:172px;border-top:4px solid #170a05;padding-top:6px;white-space:nowrap;font:400 138px/1.1 Tall;letter-spacing:-3px'>{esc(s['big'])}</div>" for s in slides)
    pages.append(f"""<div class='a' style='inset:0;background:#ffd02b'></div>
<div class='a' data-fit=60 style='left:56px;top:56px;width:968px;height:250px;font:400 132px/.95 Editorial;color:#170a05'>{esc(v.get('question'))}</div>
<div class='a' style='left:56px;top:350px;width:968px;display:grid;grid-template-columns:1fr 1fr;column-gap:36px;row-gap:14px;color:#170a05'>{cells}</div>
<div class='a' style='right:56px;bottom:0;width:230px;height:226px;overflow:hidden'><img src='{face}' style='position:absolute;width:270px;left:-20px;bottom:0;filter:grayscale(1) contrast(1.12)'></div>
<div class='a' style='left:56px;bottom:56px;width:640px;font:600 34px/1.35 Sans;color:#170a05'>Write just the number in the comments.<br><span style='font-weight:800'>{esc(name)}</span></div>""")
    shots = shoot(pages, "")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shots[-1].save(out, quality=95)  # the last page has all numbers
    gif = out.with_suffix(".gif")  # no PDF since 31 Dec 2026: one page that changes by itself
    frames = [s.resize((864, 1080), Image.LANCZOS).quantize(colors=256, kmeans=2) for s in shots]
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=[3000] * (len(frames) - 1) + [7000], loop=0)
    return gif


# ---- New Year: midnight travels around the world on a departure board, then the greeting ----
CITIES = [("AUCKLAND", "Happy New Year"), ("TOKYO", "Akemashite omedeto"), ("MANILA", "Manigong Bagong Taon"), ("MUMBAI", "नया साल मुबारक"),
          ("BERLIN", "Frohes neues Jahr"), ("LAGOS", "Happy New Year"), ("SÃO PAULO", "Feliz Ano Novo"), ("NEW YORK", "Happy New Year")]  # in the order midnight arrives


def new_year(out, v, name):
    css = """.bd{inset:0;background:#0d0e10}.ro{display:flex;align-items:center;height:112px;border-bottom:3px solid #24272c;font:600 48px Mono;color:#f3efe4}
.ro span{flex:none;width:370px;letter-spacing:3px}.ro b{font:600 40px Mono,Deva;color:#f2a83b;white-space:nowrap}.ro.y b{color:#0d0e10;background:#ffd02b;padding:12px 20px}"""
    year, pages, ms = esc(v["year"]), [], []
    for k in range(len(CITIES) + 1):
        for flip in ((1, 0) if k else (0,)):
            rows = ""
            for i, (city, wish) in enumerate(CITIES):
                on = i < k - flip
                txt = "-/-:-/-/:-/-" if flip and i == k - 1 else wish if on else "ON CALL"
                rows += f"<div class='ro{' y' if on else ''}'><span>{city}</span><b>{txt}</b></div>"
            pages.append(f"""<div class='a bd'></div><div class='a' style='left:64px;right:64px;top:56px;display:flex;justify-content:space-between;align-items:flex-end;color:#f3efe4'><span style='font:400 104px/1 Tall;letter-spacing:-1px'>NOW ARRIVING</span><span style='font:400 104px/1 Tall;color:#ffd02b'>{year}</span></div>
<div class='a' style='left:64px;right:64px;top:214px;border-top:3px solid #24272c'>{rows}</div>
<div class='a' style='left:64px;bottom:48px;right:64px;display:flex;align-items:center;gap:20px;font:600 29px Sans;color:#f3efe4'><div style='position:relative;width:76px;height:76px;border-radius:50%;overflow:hidden;background:#ffd02b'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:100px;left:-12px;bottom:-12px'></div>{esc(name)}</div>""")
            ms.append(160 if flip else 1400 if not k else 750)
    ms[-1] = 1500
    pages.append(f"""<div class='a' style='inset:0;background:#ffd02b'></div>
<div class='a' data-fit=100 style='left:40px;top:36px;width:1000px;height:640px;display:flex;align-items:center;justify-content:center;white-space:nowrap;font:400 640px/1 Tall;letter-spacing:-14px;color:#17120a'><span>{year}</span></div>
<img class='a' src='{PORTRAIT.as_uri()}' style='width:720px;left:180px;bottom:130px;filter:grayscale(1) contrast(1.12)'>
<div class='a' style='left:0;right:0;bottom:0;height:520px;background:linear-gradient(transparent,rgba(16,12,4,.96) 42%)'></div>
<div class='a' style='left:56px;bottom:250px;font:italic 400 124px/1 Editorial;color:#ffd02b'>{esc((v.get('greetings') or ['Happy New Year'])[0])}</div>
<div class='a' data-fit=40 style='left:58px;bottom:166px;width:960px;height:90px;font:400 62px/1.1 Editorial;color:#fff8dd'>{esc(v['title'])}</div>
<div class='a' style='left:58px;right:56px;bottom:52px;display:flex;justify-content:space-between;gap:30px;font:600 30px Sans;color:#fff8dd'><span>{esc(v.get('subtitle'))}</span><span style='white-space:nowrap;opacity:.8'>{esc(name)}</span></div>""")
    ms.append(5000)
    shots = [s for i in range(0, len(pages), 8) for s in shoot(pages[i:i + 8], css)]
    small = [s.resize((864, 1080), Image.LANCZOS) for s in shots]
    both = Image.new("RGB", (1728, 1080))
    both.paste(small[-1], (0, 0))
    both.paste(small[-2], (864, 0))
    pal = both.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    frames = [s.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG if s is small[-1] else Image.Dither.NONE) for s in small]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    gif = out.with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=ms, loop=0)
    shots[-1].save(out, quality=95)
    return gif


def ballot(out, v, name):
    """Telegram preview of a native poll, and the picture if LinkedIn refuses the poll."""
    opts = [o if isinstance(o, str) else o.get("text", "") for o in v.get("options", [])][:4]
    rows = "".join(f"<div style='display:flex;align-items:center;gap:30px;height:128px;border-top:3px solid #1c1a17'><i style='flex:none;width:62px;height:62px;border:6px solid #1c1a17'></i>"
                   f"<div data-fit=30 style='width:640px;max-height:110px;font:800 44px/1.1 Sans'>{esc(o)}</div></div>" for o in opts)
    page = f"""<div class='a' style='inset:0;background:#d3131f'></div><div class='a' style='left:120px;top:80px;width:840px;height:1050px;background:#fffdf7;color:#1c1a17;transform:rotate(-1.5deg);box-shadow:0 30px 60px rgba(60,0,5,.4);padding:50px 54px'>
<div style='font:600 28px Mono;margin-bottom:26px'>{esc(v.get('label') or 'YOUR VOTE')}</div><div data-fit=50 style='height:330px;font:400 100px/1 Editorial'>{esc(v['question'])}</div><div style='margin-top:24px'>{rows}</div></div>
<div class='a' style='left:0;right:0;bottom:0;height:200px;background:#1c1a17'></div><div class='a' style='left:240px;right:240px;bottom:176px;height:22px;border-radius:11px;background:#000'></div>
<div class='a' style='left:64px;right:64px;bottom:44px;display:flex;align-items:center;gap:22px;color:#fffdf7;font:800 32px Sans'><div style='position:relative;width:100px;height:100px;border-radius:50%;overflow:hidden;background:#ffd02b'><img src='{PORTRAIT.as_uri()}' style='position:absolute;width:132px;left:-16px;bottom:-16px'></div>{esc(name)}<span style='margin-left:auto;font:600 28px Sans'>Vote in the poll</span></div>"""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shoot([page], "")[0].save(out, quality=95)
    return out


def render(out, v, name):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pages, css = DESIGNS[v["design"]](v, name)
    shots = shoot(pages, css)
    if len(shots) == 1:
        shots[0].save(out, quality=95)
        return out
    pal = shots[-1].resize((864, 1080)).quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    frames = [s.resize((864, 1080), Image.LANCZOS).quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for s in shots]
    gif = out.with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=[900] + [1300] * (len(frames) - 2) + [5000], loop=0)
    shots[-1].save(out, quality=95)
    return gif
