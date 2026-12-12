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


def next_free_date(cfg, state) -> str:
    """Earliest day (today if before post time) that has no approved post yet."""
    taken = {d["scheduled_date"] for d in drafts_with(state, "approved", "posted") if d.get("scheduled_date")}
    day = now_local(cfg).date()
    if past_time(cfg, cfg["post_time"]):
        day += timedelta(days=1)
    while day.isoformat() in taken:
        day += timedelta(days=1)
    return day.isoformat()


def nice_date(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%a %d %b")


def env(name, required=True):
    v = os.environ.get(name, "").strip()
    if required and not v:
        raise RuntimeError(f"Missing environment variable / GitHub secret: {name}")
    return v
