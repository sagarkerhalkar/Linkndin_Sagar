"""Content engine: the text-side twin of design.py.

Every post gets a fresh "blueprint" (hook style x body structure x closing x voice x length) that was not used
recently, and a list of phrases that already repeated across his recent posts, which the writer must avoid.
14 x 14 x 10 x 5 x 3 = 29,400 blueprints.
"""
import json
import random
import re
from collections import Counter
from pathlib import Path

HOOKS = [
    ("number", "open with one surprising real number or result from the story"),
    ("myth", "open by quoting a common belief and saying plainly that it is wrong"),
    ("pain", "open with a small pain every engineer has felt (a 2 AM alert, a script that 'worked yesterday')"),
    ("contrarian", "open with a true claim most people would disagree with at first"),
    ("challenge", "open with a challenge: 'Only 1 in 5 people get this right' style, about the post's real example"),
    ("question_gap", "open with a curiosity gap: name the outcome first, hide the reason until the body"),
    ("analogy", "open with an everyday comparison (cooking, cricket, traffic, a school exam) that explains the idea"),
    ("one_line_rule", "open with a short rule of thumb in 6-10 words, then why it matters"),
    ("before_after", "open with a before/after contrast in 2 short lines"),
    ("mistake", "open with a common mistake people make with this, shown as the exact command/setting"),
    ("prediction", "open with a clear prediction about where this goes in the next 12 months"),
    ("quote", "open with a short real quote from the source (official blog, docs, release notes), credited"),
    ("list_tease", "open with 'N things ...' where N is small and the last item is the surprise"),
    ("plain_news", "open with the news itself in plain words, like telling a friend, no hype"),
]
BODIES = [
    ("steps", "numbered steps (3-6), each with a concrete example"),
    ("myth_fact", "2-4 myth vs fact pairs"),
    ("qa", "3-4 short questions a beginner would ask, each answered in 1-2 lines"),
    ("deep_one", "one idea only, explained deeply with one real example and what it prints"),
    ("compare", "a side-by-side comparison of two options in plain lines (X does..., Y does...)"),
    ("do_dont", "do / don't pairs"),
    ("checklist", "a short checklist the reader can copy"),
    ("timeline", "what happened in order, with times or dates"),
    ("three_lessons", "exactly three lessons, each one line plus an example"),
    ("explain_kid", "explain it like to a smart 12-year-old, then one technical line for engineers"),
    ("case", "break down one real public case (from the sources) into cause, effect, fix"),
    ("table_text", "a mini table written as aligned lines (term : meaning : example)"),
    ("story_analogy", "carry one everyday analogy through the whole post"),
    ("decision", "a decision guide: if this, then that"),
]
CLOSINGS = [
    ("their_setup", "end with a specific question about the reader's own setup"),
    ("vote", "end by asking people to pick A or B in the comments"),
    ("try_it", "end with one command or step they can try today, no question"),
    ("takeaway", "end with a one-line takeaway they can remember, no question"),
    ("save", "end by telling them who this is useful for (no 'save this post' cliche)"),
    ("disagree", "end by inviting people who disagree to say why"),
    ("stand", "end with a plain statement of where he stands now"),
    ("next_day", "end with a teaser of what comes next"),
    ("score", "end by asking them to comment their score or answer"),
    ("tag_friend", "end by asking which teammate needs to see this (no 'tag 3 friends' spam)"),
    ("their_story", "end by asking for the reader's own short story or memory about this; anyone can answer in one line"),
    ("advice", "end by asking what one piece of advice the reader would give someone facing this"),
]
# Every post must invite a reply (he wants more people involved); the others stay for old history entries.
INVITING = {"their_setup", "vote", "disagree", "their_story", "advice"}
VOICES = [
    ("mentor", "calm senior mentor, warm, very simple words"),
    ("punchy", "short punchy lines, lots of white space, one idea per line"),
    ("curious", "curious and exploring, honest about what he doesn't know yet"),
    ("direct", "direct and opinionated, clear yes/no, no hedging"),
    ("friendly", "friendly conversation, like explaining to a colleague over tea"),
]
# the DevOps posts that got the most answers for their number of followers had about 60 to 130 words (read on LinkedIn, 31 Dec 2026)
LENGTHS = [("short", "50-80 words"), ("medium", "80-110 words"), ("long", "110-140 words")]

TOTAL_BLUEPRINTS = len(HOOKS) * len(BODIES) * len(CLOSINGS) * len(VOICES) * len(LENGTHS)
HIST = Path(__file__).resolve().parent.parent / "data" / "content_history.json"
WINDOW = {"hook": 8, "body": 6, "closing": 5, "voice": 2, "length": 1}

STOP = set("a an the and or but of to in on for with is are was were be it this that as at by from your you i "
           "my we our they he she its if so not no do does did can will would just than then there here".split())
ALWAYS_BANNED = ["here's the one i'd", "here's how i'd explain", "i'd start with", "in simple words 👇", "report back", "i'm not planning anything",
                 "the reason is in the fine print", "that's the one", "let that sink in", "game changer",
                 "here's the thing", "in today's fast-paced"]


def _hist():
    try:
        return json.loads(HIST.read_text())
    except Exception:
        return []


def pick_blueprint(kind="post", lock=None):
    """A blueprint whose parts were not used recently. lock={'closing': 'score'} forces a part (e.g. quizzes)."""
    hist = _hist()
    rng = random.Random()
    parts = {"hook": HOOKS, "body": BODIES, "closing": CLOSINGS, "voice": VOICES, "length": LENGTHS}
    bp = {}
    for k, opts in parts.items():
        if lock and k in lock:
            bp[k] = next((o for o in opts if o[0] == lock[k]), opts[0])
            continue
        if k == "closing":
            opts = [o for o in opts if o[0] in INVITING]
        recent = [h.get(k) for h in hist[-WINDOW[k]:]]
        pool = [o for o in opts if o[0] not in recent] or opts
        bp[k] = rng.choice(pool)
    if kind == "series":
        bp["length"] = LENGTHS[1]  # room for one example, short enough for everyone to finish
    return bp


def record(bp):
    hist = (_hist() + [{k: v[0] for k, v in bp.items()}])[-200:]
    HIST.parent.mkdir(parents=True, exist_ok=True)
    HIST.write_text(json.dumps(hist))


def instructions(bp, skip_body=False):
    s = (f"CONTENT BLUEPRINT for this post (it must feel different from his last posts): "
         f"OPENING: {bp['hook'][1]}. ")
    if not skip_body:
        s += f"BODY: {bp['body'][1]}. "
    s += (f"ENDING: {bp['closing'][1]}. VOICE: {bp['voice'][1]}. LENGTH: {bp['length'][1]} before the hashtags. "
          "Still use simple words and a real example for every point.")
    return s


def _body(t):
    t = re.sub(r"#\w+", " ", t)
    lines = t.lower().splitlines()
    return " ".join(l for l in lines if not re.match(r".+ · day \d+/\d+$", l.strip()))


def repeated_phrases(texts, top=25):
    """3-5 word phrases that already appear in 3+ of his recent posts (his readers notice those)."""
    cnt = Counter()
    for t in texts:
        w = re.findall(r"[a-z0-9'$#./-]+", _body(t))
        seen = set()
        for n in (3, 4, 5):
            for i in range(len(w) - n + 1):
                g = w[i:i + n]
                if sum(x in STOP for x in g) >= n - 1:
                    continue
                seen.add(" ".join(g))
        cnt.update(seen)
    rep = [p for p, c in cnt.most_common(400) if c >= 3]
    out = []
    for p in rep:  # keep the longest form only
        if not any(p in q for q in out):
            out = [q for q in out if q not in p] + [p]
    return (ALWAYS_BANNED + out)[:top + len(ALWAYS_BANNED)]


def hits(text, banned):
    low = _body(text)
    return [p for p in banned if p in low]
