"""Your photo library: every photo you send is kept; each post picks one (rotating, learning from feedback)."""
import random
from pathlib import Path

from .common import ROOT

PHOTO_DIR = ROOT / "assets" / "photos"


def all_photos(cfg):
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    legacy = ROOT / cfg["photo"]
    if legacy.exists():  # photo sent before the library existed
        legacy.rename(PHOTO_DIR / "photo-000.jpg")
    return sorted(str(p.relative_to(ROOT)) for p in PHOTO_DIR.glob("*.jpg"))


def add_photo(state, download):
    """download(path) saves the image; returns the new file path (relative) or None."""
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    n = state.get("next_photo", 1)
    path = PHOTO_DIR / f"photo-{n:03d}.jpg"
    if not download(path):
        return None
    state["next_photo"] = n + 1
    return str(path.relative_to(ROOT))


def _score(state, f):
    s = state.get("photo_scores", {}).get(f, {})
    fb = max(0.15, 1 + s.get("approved", 0) * 0.5 - s.get("rejected", 0) * 0.4)
    q = state.get("photo_quality", {}).get(f, {}).get("score", 6)
    return fb * (q / 10) ** 3  # best-rated photos come up much more often


def ensure_rated(state, files, rate, log=print):
    """Ask Claude once per photo how good it is for a professional post (cached)."""
    pq = state.setdefault("photo_quality", {})
    try:  # 32 photos came at once on 31 Dec: rated by hand, so that the next draft doesn't wait for 32 ratings
        by_hand = __import__("json").loads((ROOT / "assets" / "photo_notes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        by_hand = {}
    for f, r in by_hand.items():
        if f in files:
            pq.setdefault(f, r)
    for f in [f for f in files if f not in pq][:3]:  # a big batch is rated over several drafts
        try:
            score, reason = rate(str(ROOT / f))
        except Exception as e:
            log(f"rating {f} failed: {e}")
            score, reason = 6, "not rated"
        pq[f] = {"score": score, "reason": reason}


def pick(cfg, state, avoid=()):
    """Weighted random: photos you approved more often come up more, disliked ones less; never repeats
    the photos in `avoid` (the last ones used) when there's a choice."""
    files = all_photos(cfg)
    if not files:
        return None
    good = [f for f in files if state.get("photo_quality", {}).get(f, {}).get("score", 6) >= 5] or files
    choices = [f for f in good if f not in avoid] or good
    return random.choices(choices, weights=[_score(state, f) for f in choices])[0]


def recent_used(state, n=2):
    used = [d.get("photo") for d in state["drafts"] if d.get("photo")]
    return used[-n:]


def feedback(state, f, kind):
    if not f:
        return
    sc = state.setdefault("photo_scores", {}).setdefault(f, {"approved": 0, "rejected": 0})
    sc[kind] += 1


def headshots(cfg, state, min_score=7):
    """Photos sharp/close enough to use as your face on the post (rated by Claude)."""
    q = state.get("photo_quality", {})
    return [f for f in all_photos(cfg) if q.get(f, {}).get("score", 0) >= min_score]


def best_headshot(cfg, state, avoid=()):
    good = headshots(cfg, state)
    if not good:  # fall back to the highest-rated photo
        q = state.get("photo_quality", {})
        files = all_photos(cfg)
        return max(files, key=lambda f: q.get(f, {}).get("score", 0)) if files else None
    choices = [f for f in good if f not in avoid] or good
    return random.choices(choices, weights=[_score(state, f) for f in choices])[0]
