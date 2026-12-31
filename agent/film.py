"""A drawn page that really moves: normal HTML/SVG with CSS @keyframes, filmed as an MP4.

An element starts its movement at --d (style="--d:3.2s"); the outermost element says how long the film is (data-film="24", seconds).
Every picture is the page at one exact moment, so the film is the same on every computer."""
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import premium

FPS, TALL, MOST = 25, 8, 90  # pictures a second; pages in one screenshot (it can't be taller than 16,384 px); longest film in seconds
CSS = ("*{animation-play-state:paused!important;animation-fill-mode:both!important;"
       "animation-delay:calc(var(--d,0s) - var(--t))!important}")


def seconds(source):
    m = re.search(r"\bdata-film=['\"]?(\d+(?:\.\d+)?)", source or "")
    return min(MOST, float(m.group(1))) if m else 0


def pictures(page, css, times):
    """The page at each of these moments."""
    parts = [times[k:k + TALL] for k in range(0, len(times), TALL)]
    with ThreadPoolExecutor(4) as pool:
        for shots in pool.map(lambda some: premium.shoot([f"<div style='--t:{t:.3f}s'>{page}</div>" for t in some], css + CSS), parts):
            yield from shots


def ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def video(page, css, out, length=0, fps=FPS, tail=(), hold=9):
    """-> path of the MP4 (H.264, no sound). `tail`: pictures that stay `hold` seconds each at the end."""
    length = length or seconds(page)
    times = [k / fps for k in range(round(length * fps))]
    out = Path(out).with_suffix(".mp4")
    with tempfile.TemporaryDirectory() as t:
        for k, im in enumerate(pictures(page, css, times)):
            im.save(Path(t) / f"{k:05d}.png", compress_level=1)
        n = len(times)
        for im in tail:
            im.save(Path(t) / f"{n:05d}.png")
            for k in range(n + 1, n + hold * fps):
                shutil.copy(Path(t) / f"{n:05d}.png", Path(t) / f"{k:05d}.png")
            n += hold * fps
        subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-framerate", str(fps), "-i", f"{t}/%05d.png", "-c:v", "libx264", "-preset", "medium",
                        "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], check=True, capture_output=True, timeout=600)
    return out
