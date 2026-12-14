import json
import os
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "data" / "state.json"
LEARNINGS_FILE = ROOT / "data" / "learnings.md"
IMAGES_DIR = ROOT / "data" / "images"


def load_config():
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_state():
    with open(STATE_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def now_local(cfg) -> datetime:
    return datetime.now(ZoneInfo(cfg["timezone"]))


def parse_hhmm(s):
    h, m = s.split(":")
    return int(h), int(m)


def past_time(cfg, hhmm) -> bool:
    n = now_local(cfg)
    h, m = parse_hhmm(hhmm)
    return (n.hour, n.minute) >= (h, m)


def drafts_with(state, *statuses):
    return [d for d in state["drafts"] if d["status"] in statuses]


def find_draft(state, did):
    for d in state["drafts"]:
        if d["id"] == did:
            return d
    return None


def day_slots(cfg, state, day_iso):
    """Posting times for a day: your custom plan for that day, else one post at post_time (3 PM)."""
    return state.get("day_slots", {}).get(day_iso) or [cfg["post_time"]]


def slot_of(cfg, d):
    return d.get("scheduled_date"), d.get("scheduled_time") or cfg["post_time"]


def next_free_slot(cfg, state):
    """Earliest free (date, time) slot that is still in the future."""
    taken = {slot_of(cfg, d) for d in drafts_with(state, "approved", "posted") if d.get("scheduled_date")}
    taken |= {tuple(d["reserved_slot"]) for d in drafts_with(state, "pending") if d.get("reserved_slot")}
    now = now_local(cfg)
    soon = (now + timedelta(minutes=5)).strftime("%H:%M")
    day = now.date()
    for _ in range(400):
        iso = day.isoformat()
        for t in day_slots(cfg, state, iso):
            if iso == now.date().isoformat() and t <= soon:
                continue
            if (iso, t) not in taken:
                return iso, t
        day += timedelta(days=1)
    raise RuntimeError("no free slot")


def plan_days(cfg, state, count, days, start_offset=0):
    """e.g. count=5, days=1 -> 5 posts today; count=3, days=3 -> 3 posts a day for 3 days.
    Times are spread between 10:00 and 21:00 (from now on, for today)."""
    now = now_local(cfg)
    plan = state.setdefault("day_slots", {})
    out = {}
    for i in range(days):
        day = now.date() + timedelta(days=start_offset + i)
        start = now.replace(hour=10, minute=0, second=0, microsecond=0)
        start = start.replace(year=day.year, month=day.month, day=day.day)
        end = start.replace(hour=21, minute=0)
        if day == now.date():
            start = max(start, now + timedelta(minutes=10))
            if end - start < timedelta(minutes=45 * max(count - 1, 0)):
                end = start + timedelta(minutes=45 * max(count - 1, 0))
        if count == 1:
            times = [cfg["post_time"]] if day != now.date() or (now.strftime("%H:%M") < cfg["post_time"]) \
                else [start.strftime("%H:%M")]
        else:
            step = (end - start) / (count - 1)
            times = [(start + step * k).strftime("%H:%M") for k in range(count)]
        times = sorted(set(t for t in times if t <= "23:59"))
        plan[day.isoformat()] = times
        out[day.isoformat()] = times
    return out


def nice_date(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%a %d %b")


def env(name, required=True):
    v = os.environ.get(name, "").strip()
    if required and not v:
        raise RuntimeError(f"Missing environment variable / GitHub secret: {name}")
    return v
