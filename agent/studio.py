"""Professional photo from YOUR REAL photo: cut you out, place you on a studio/office-style background,
fix light and colour. Your face is never changed or generated."""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

W, H = 1080, 1350  # 4:5, LinkedIn's best-performing portrait size

BACKDROPS = [  # (centre light, edge colour)
    ((92, 104, 128), (14, 20, 34)),    # navy studio
    ((120, 120, 124), (24, 24, 28)),   # charcoal studio
    ((70, 110, 140), (8, 26, 44)),     # deep blue
    ((150, 140, 125), (40, 34, 28)),   # warm grey
    ((96, 120, 112), (14, 30, 28)),    # teal executive
    ((235, 236, 240), (150, 156, 168)),  # bright white studio
]

_SESSION = {}


def _cutout(photo_path):
    from rembg import new_session, remove
    if "s" not in _SESSION:
        _SESSION["s"] = new_session("u2net_human_seg")
    im = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB")
    cut = remove(im, session=_SESSION["s"], post_process_mask=True)
    box = cut.getbbox()
    if not box:
        raise RuntimeError("couldn't find a person in the photo")
    return cut.crop(box)


def _backdrop(center, edge, seed):
    rnd = random.Random(seed)
    bg = Image.new("RGB", (W, H), edge)
    glow = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(glow)
    cx, cy = W // 2 + rnd.randint(-120, 120), int(H * 0.38)
    for r in range(900, 0, -12):
        d.ellipse([cx - r, cy - int(r * 1.1), cx + r, cy + int(r * 1.1)], fill=int(255 * (1 - r / 900) ** 1.4))
    bg = Image.composite(Image.new("RGB", (W, H), center), bg, glow.filter(ImageFilter.GaussianBlur(60)))
    # soft "office window" light streaks for depth, heavily blurred like a shallow depth-of-field background
    streaks = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(streaks)
    for _ in range(rnd.randint(3, 6)):
        x = rnd.randint(0, W)
        sd.rectangle([x, 0, x + rnd.randint(40, 140), H], fill=rnd.randint(18, 40))
    bg = Image.composite(Image.new("RGB", (W, H), (255, 255, 255)), bg, streaks.filter(ImageFilter.GaussianBlur(45)))
    noise = Image.effect_noise((W, H), 6).convert("RGB")
    return Image.blend(bg, noise, 0.03)


def _white_balance(rgb, alpha, strength=0.6):
    """Remove strong colour casts (e.g. yellow wedding lights) using a gray-world estimate on the person."""
    import numpy as np
    a = np.asarray(rgb).astype("float32")
    m = np.asarray(alpha) > 128
    if m.sum() < 100:
        return rgb
    means = a[m].mean(axis=0)
    gain = means.mean() / np.maximum(means, 1)
    gain = 1 + (gain - 1) * strength
    return Image.fromarray(np.clip(a * gain, 0, 255).astype("uint8"))


def make_studio_photo(photo_path, out_path, seed=None, framing=0.62):
    """framing = how much of your body to show from the head down (0.45 = chest up, 1.0 = full length)."""
    seed = seed if seed is not None else random.randint(0, 10**6)
    person = _cutout(photo_path)
    pw, ph = person.size
    # full-length photos: crop to upper body so the face is bigger; close-ups keep everything
    if ph / pw > 2.2:
        person = person.crop((0, 0, pw, int(ph * framing)))
        person = person.crop(person.getbbox())
        pw, ph = person.size
    scale = min((H * 0.9) / ph, (W * 0.85) / pw)
    person = person.resize((int(pw * scale), int(ph * scale)), Image.LANCZOS)
    rgb, alpha = person.convert("RGB"), person.getchannel("A")
    rgb = _white_balance(rgb, alpha)
    alpha = alpha.filter(ImageFilter.MinFilter(5))  # trim the coloured halo from the old background
    rgb = ImageEnhance.Contrast(ImageEnhance.Brightness(rgb).enhance(1.04)).enhance(1.06)
    rgb = ImageEnhance.Color(rgb).enhance(0.95).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
    alpha = alpha.filter(ImageFilter.GaussianBlur(1.2))
    center, edge = BACKDROPS[seed % len(BACKDROPS)]
    bg = _backdrop(center, edge, seed)
    x = (W - rgb.width) // 2
    y = H - rgb.height
    shadow = Image.new("L", (W, H), 0)
    shadow.paste(alpha, (x + 14, y + 10))
    bg = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), bg,
                         shadow.filter(ImageFilter.GaussianBlur(25)).point(lambda v: v * 0.35))
    bg.paste(rgb, (x, y), alpha)
    # gentle vignette
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.25, -H * 0.15, W * 1.25, H * 1.2], fill=255)
    bg = Image.composite(bg, ImageEnhance.Brightness(bg).enhance(0.7), vig.filter(ImageFilter.GaussianBlur(120)))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    bg.save(out_path, quality=95)
    return out_path
