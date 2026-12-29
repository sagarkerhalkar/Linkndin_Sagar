"""Premium picture designs, drawn as web pages and photographed by Chrome (already on GitHub's runners, free).

Each design is a different real-world object or layout, built around ONE idea in large type: a magazine cover, a report
corrected in red ink, a phone lock screen at night, a parcel label. His own photo is part of every design, each time in
another way. render(out, v, name, role) returns the finished file: a picture, or a GIF for the lock screen."""
import html
import os
import re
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
         ("Text", "source-serif-4-latin-400-normal", 400, "normal"), ("Text", "source-serif-4-latin-600-normal", 600, "normal")]

# every element with data-fit="N" shrinks (never below N px) until its text fits its box
FIT = """<script>document.fonts.ready.then(()=>{for(const e of document.querySelectorAll('[data-fit]')){
let s=parseFloat(getComputedStyle(e).fontSize),m=+e.dataset.fit;
while(s>m&&(e.scrollHeight>e.clientHeight+2||e.scrollWidth>e.clientWidth+2)){s-=2;e.style.fontSize=s+'px'}}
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


def cover(v, name, role):
    """Magazine cover: his portrait, large, in front of the headline."""
    bg, ink, pop = v.get("colors") or ("#ff4b1f", "#140b06", "#fff4e6")
    css = f""".c{{background:{bg};color:{ink}}}
.h{{left:44px;top:120px;width:992px;height:560px;font:400 330px/1.04 Tall;text-transform:uppercase;letter-spacing:-4px}}
.h2{{left:56px;bottom:84px;width:600px;height:330px;font:400 92px/.95 Editorial;color:{pop};display:flex;align-items:flex-end}}"""
    return [f"""<div class='c a' style='inset:0'></div>
<div class='a' style='left:56px;right:56px;top:44px;display:flex;justify-content:space-between;font:600 28px Sans;color:{ink};border-bottom:3px solid {ink};padding-bottom:16px'><span>{esc(v.get('label'))}</span><span>{esc(v.get('date'))}</span></div>
<div class='a h' data-fit=120 style='color:{ink}'>{esc(v['headline']).replace(chr(10), '<br>')}</div>
<img class='a' src='{PORTRAIT.as_uri()}' style='width:860px;right:-70px;bottom:-60px;filter:grayscale(1) contrast(1.12);-webkit-mask-image:linear-gradient(90deg,transparent,#000 22%)'>
<div class='a' style='left:0;right:0;bottom:0;height:520px;background:linear-gradient(transparent,rgba(12,6,3,.86) 70%)'></div>
<div class='a h2' data-fit=52><span>{esc(v['line'])}</span></div>
<div class='a' style='left:58px;right:56px;bottom:36px;font:600 27px Sans;color:{pop}'>{esc(name)} <span style='opacity:.72'>&nbsp;{esc(role)}</span></div>"""], css


def redline(v, name, role):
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
<div class='a' style='left:140px;top:1196px;font:600 27px Mono;color:#1c1a17'>{esc(name)} <span style='font-weight:400'>· {esc(role)}</span></div>"""], css


def lockscreen(v, name, role):
    """A phone in a dark room. The notifications arrive one after another; the last one is the point of the post."""
    items = v["items"][:4]
    css = """.n{background:#0a0d1c}.g{left:-200px;top:-260px;width:1480px;height:1100px;background:radial-gradient(closest-side,#3b3f9c,transparent);opacity:.75}
.c{display:flex;gap:26px;align-items:center;margin:0 0 20px;padding:26px 30px;border-radius:38px;background:rgba(255,255,255,.13);color:#fff}
.c.l{background:#ffd23f;color:#17130a}.i{flex:none;width:82px;height:82px;border-radius:22px;display:flex;align-items:center;justify-content:center;font:800 40px Sans}
.c b{display:block;font:800 35px/1.15 Sans}.c span{font:600 30px/1.3 Sans;opacity:.86}.c em{margin-left:auto;align-self:flex-start;font:600 25px Sans;opacity:.65;white-space:nowrap}"""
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
<div class='a' style='left:0;right:0;bottom:44px;text-align:center;color:#fff;font:600 26px Sans;opacity:.75'>{esc(name)} &nbsp;·&nbsp; {esc(role)}</div>""")
    return pages, css


def parcel(v, name, role):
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
<div class='a' style='left:286px;top:958px;width:690px'><div style='font:600 24px Mono'>FROM</div><div style='font:800 42px/1.15 Sans'>{esc(name)}</div><div style='font:600 25px Sans;margin-bottom:12px'>{esc(role)}</div><div data-fit=24 style='font:600 30px/1 Sans;height:62px'>{esc(v.get('note'))}</div></div>
<div class='a' style='left:110px;top:1152px;width:860px;height:42px;overflow:hidden;white-space:nowrap'>{bars}</div>"""], css


DESIGNS = {"cover": cover, "redline": redline, "lockscreen": lockscreen, "parcel": parcel}


def render(out, v, name, role):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    role = re.split(r"\s*\|\s*", role or "")[0]
    pages, css = DESIGNS[v["design"]](v, name, role)
    shots = shoot(pages, css)
    if len(shots) == 1:
        shots[0].save(out, quality=95)
        return out
    pal = shots[-1].resize((864, 1080)).quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    frames = [s.resize((864, 1080), Image.LANCZOS).quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for s in shots]
    gif = out.with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=[700] + [1500] * (len(frames) - 2) + [5000], loop=0)
    shots[-1].save(out, quality=95)
    return gif
