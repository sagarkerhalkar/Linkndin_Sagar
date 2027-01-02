"""One run of the agent. GitHub Actions runs this every 15 minutes.

1. Read your Telegram replies (approve / change / reject / new / list, Hinglish OK).
2. Keep a few drafts waiting for your approval (post text + image sent to Telegram).
3. At 3 PM IST, publish the post approved for today to LinkedIn.
Nothing is ever posted without your approval.
"""
import contextlib
import json
import os
import re
from pathlib import Path
import sys
import traceback

from . import aiphoto, content, creator, hfphoto, image, leader, linkedin, photos, studio, telegram, templates, visuals, writer
from .designer import fact_line
from .common import (IMAGES_DIR, ROOT, drafts_with, find_draft, load_config, load_state, next_free_slot, plan_days, slot_of,
                     nice_date, now_local, past_time, save_state)

HELP = """🤖 Commands (English / Hinglish, spelling galat ho to bhi chalega):

✍️ POST BANAO
post chahiye / new post        → naya post
next toppers post              → Next Toppers pe post
shell scripting / series post  → learning series ka next episode (Linux → DevOps)
docker pe post / kubernetes post / networking post → us topic pe post
idea: <aapki soch>             → aapke idea pe post

✅ APPROVE / POST
approve 1 / approve all        → approve (roz 3 PM)
post now 1 / abhi post karo 1  → turant LinkedIn pe
change 1 thoda short karo      → usi post ko better banao (aaj ka post wahi rahega)
photo badlo 1                  → sirf image change
reject 1 / list / unschedule 1
aaj 5 post bhejo / next 3 din roz 3 post → plan
pause / resume                 → posting rokna / chalu

📊 ANALYSIS
linkedin analysis / meri posts ka analysis → aapke LinkedIn posts ka analysis
next toppers analysis          → Next Toppers YouTube/Insta/FB analysis
stats 35 1200 views 30 likes   → (optional) post ke numbers
analytics delete karo          → saari analysis delete
help                           → ye list
"""


HOLD = {"on": False}


def draft_caption(d):
    return f"📝 Draft #{d['id']} · {d['subject']}"


def card_buttons(d):
    """(what the card shows now, its buttons), so that one look at the card tells him whether his tap counted."""
    i = d["id"]
    note = lambda text: [(text, f"status:{i}")]
    if d["status"] == "approved":
        when = f"{nice_date(d['scheduled_date'])} {d.get('scheduled_time') or ''}".strip() if d.get("scheduled_date") else ""
        text = f"✅ Approved · {when}"
        return text, [note(text), [("🚀 Post now", f"post_now:{i}"), ("🗑️ Reject", f"reject:{i}")]]
    if d["status"] == "posted":
        return "posted", [note("🚀 LinkedIn pe post ho gaya")]
    if d["status"] != "pending":
        return "rejected", [note("🗑️ Rejected · naya draft ban raha hai")]
    return "pending", [[("✅ Approve", f"approve:{i}"), ("🚀 Post now", f"post_now:{i}")],
                       [("🖼️ Change photo", f"image:{i}"), ("✏️ Edit text", f"edit:{i}"), ("🗑️ Reject", f"reject:{i}")]]


def send_draft(d, note="", force=False):
    """Sends the draft's card. Only one card per draft stays in the chat: the older ones are deleted."""
    if HOLD["on"] and not force:
        return  # held: the setup chat checks it first, then sends it with resend_after
    d["text"] = writer.with_company_tag(d["text"])  # he approves exactly what will be posted
    old, ids = d.get("tg_cards") or [], []
    if d.get("media") and (ROOT / d["media"]).exists():
        kind = {".pdf": "🎞️ Swipeable carousel (PDF)", ".mp4": "🎬 Video"}.get(Path(d["media"]).suffix, "🎬 Animated GIF")
        try:
            ids.append(telegram.send_file(ROOT / d["media"], f"{draft_caption(d)} · {kind}"))
        except Exception:
            traceback.print_exc()
            if d.get("image"):
                ids.append(telegram.send_photo(ROOT / d["image"], draft_caption(d)))
    elif d.get("image"):
        ids.append(telegram.send_photo(ROOT / d["image"], draft_caption(d)))
    else:
        note = "📝 Text-only post (no image, like many top creators do; tap Change photo to add one)\n\n" + note
    src = ("\n\nSources:\n" + "\n".join(d["sources"])) if d.get("sources") else ""
    if d.get("viral_tip"):
        src += f"\n\n🚀 Viral tip: {d['viral_tip']}"
    shown, rows = card_buttons(d)
    mid = telegram.send_buttons(f"{note}{d.get('repeat_note', '')}{d.get('lesson_note', '')}{d.get('design_note', '')}{fact_line(d)}Draft #{d['id']} · {d['subject']}\n\n{d['text']}{src}", rows)
    if mid:
        d["tg_cards"], d["tg_buttons"], d["tg_shown"] = [x for x in ids if x] + [mid], mid, shown
        for x in old:
            telegram.delete(x)


def refresh_cards(state):
    """Every card shows its draft's real state; the card of a draft that is gone is deleted."""
    changed = False
    for d in state["drafts"]:
        if not d.get("tg_buttons"):
            continue
        if d["status"] not in ("pending", "approved", "posted") and not d.get("being_replaced"):
            for x in d.pop("tg_cards", None) or [d["tg_buttons"]]:
                telegram.delete(x)
            d.pop("tg_buttons")
            d.pop("tg_shown", None)
            changed = True
            continue
        shown, rows = card_buttons(d)
        if d.get("tg_shown") != shown:
            wait = telegram.set_buttons(d["tg_buttons"], rows)[2]
            if not wait:  # "slow down": try again in the next loop
                d["tg_shown"] = shown
                changed = True
    if changed:
        save_state(state)


def refresh_cards_step(cfg, state):
    refresh_cards(state)


def clean_old_cards(cfg, state, per_loop=40, reach=1500):
    """Once: go back through the chat, delete the cards of drafts that are gone and every older copy of the others."""
    import re as _re
    import time
    sw = state.get("card_sweep")
    if sw is None:
        first = telegram.send_text("🧹 Purane drafts chat se hata raha hoon, 2-3 minute...")
        if not first:
            return
        sw = state["card_sweep"] = {"next": first - 1, "left": reach, "start": first, "deleted": 0}
    if sw["left"] <= 0:
        return
    known = {x for d in state["drafts"] for x in d.get("tg_cards") or []}
    served = time.time()
    for _ in range(per_loop):
        if time.time() - served > 3:  # Telegram takes about a second for each message: his taps come first
            quick_taps(cfg, state)
            served = time.time()
        mid = sw["next"]
        if mid > 0 and mid not in known:
            ok, res, wait = telegram.set_buttons(mid, [])  # works only on the bot's own messages that still have buttons
            if wait:
                sw["pause"] = wait
                break
            m = _re.search(r"Draft #(\d+) ·", res.get("text", "")) if ok and isinstance(res, dict) else None
            d = find_draft(state, int(m.group(1))) if m else None
            if d:
                keep = d["status"] in ("pending", "approved") and not d.get("tg_buttons")
                # the picture is the message just before; the caption call fails on anything else, so nothing else is deleted
                ok, res, _ = telegram.try_call("editMessageCaption", message_id=mid - 1,
                                               caption=draft_caption(d) if keep else "🗑️")
                pic = [mid - 1] if ok or "not modified" in str(res) else []
                if keep:
                    d["tg_cards"], d["tg_buttons"], d["tg_shown"] = pic + [mid], mid, None
                elif d["status"] != "posted":
                    sw["deleted"] += sum(telegram.delete(x) for x in pic + [mid])
                elif pic:
                    telegram.try_call("editMessageCaption", message_id=mid - 1, caption=draft_caption(d))
        sw["next"], sw["left"] = mid - 1, sw["left"] - 1
        if sw["next"] <= 0:
            sw["left"] = 0
        if sw["left"] <= 0:
            break
    if sw["left"] <= reach - 320 and not state.get("summary_date"):  # today's part of the chat is clean: show where things stand
        telegram.delete(sw["start"])
        send_summary(cfg, state)
        state["summary_date"] = "first"
    save_state(state)


def post_label(d):
    """A name he recognises: the headline on the picture, not our internal subject."""
    sr, title = d.get("series"), d.get("headline") or d["subject"]
    return f"🎓 {sr['name'].split(' from')[0]} Day {sr['ep']}: {title}" if sr else title


def coming_plan(cfg, state, also=()):
    """{date: [(time, what)]} of everything still to come, with what is planned but not written yet for the next two
    days and the dates in `also`."""
    from datetime import date, timedelta
    now = now_local(cfg)
    today = now.date().isoformat()
    plan = {}
    for d in drafts_with(state, "pending", "approved"):
        slot = slot_of(cfg, d) if d["status"] == "approved" and d.get("scheduled_date") else tuple(d.get("reserved_slot") or ())
        if slot and slot[0] >= today:
            plan.setdefault(slot[0], []).append(
                (slot[1], post_label(d) + (" ✅ approved" if d["status"] == "approved" else f" ⏳ {'naya design, ' if d.get('approved_version') else ''}aapke Approve ka wait (#{d['id']})"), d))
    for iso in sorted({(now.date() + timedelta(days=n)).isoformat() for n in (1, 2)} | {x for x in also if x > today}):
        day = date.fromisoformat(iso)
        have = plan.setdefault(iso, [])
        if not any(d.get("series") for _, _, d in have):
            have.append((cfg.get("series_time", "13:00"), "🎓 Learning series 📝 draft ek din pehle aayega", {}))
        times = {name: t for t, kind, name in day_plan(cfg, day) if kind == "lane"}
        for l in cfg.get("daily_lanes") or []:
            if l["key"] in times and not any(d.get("lane") == l["key"] for _, _, d in have):
                when = f"usi din {l['draft_from']} baje" if l.get("draft_from") else "ek din pehle"
                have.append((times[l["key"]], f"{l['key'].replace('it_', 'IT ').replace('_', ' ')} 📝 draft {when} aayega", {}))
        for key, name, item, _ in special_posts(day):
            if not any(d.get("special") == key for _, _, d in have):
                have.append((item["time"], f"🎉 {name} 📝 draft ek din pehle aayega", {}))
    return {iso: [(t, what) for t, what, _ in sorted(plan[iso], key=lambda x: x[0])] for iso in sorted(plan)}


def posted_lines(state, iso):
    out = sorted((d for d in drafts_with(state, "posted") if (d.get("posted_at") or "")[:10] == iso), key=lambda d: d["posted_at"])
    return [f"• {d['posted_at'][11:16]} {post_label(d)}" for d in out]


def day_line(iso, items):
    """"Wed 30 Dec: 2 approved, 1 approval pending", because he wants to see for each day what is still open."""
    n = sum(what.endswith("✅ approved") for _, what in items)
    wait = sum("aapke Approve ka wait" in what for _, what in items)
    rest = len(items) - n - wait
    return f"{nice_date(iso)}: {len(items)} post, {n} approved" + (f", {wait} approval pending" if wait else "") + \
        (f", {rest} draft aana baaki" if rest else "")


def plan_text(cfg, state, day=""):
    """The answer to "kal kaun se post hain": that day only, or everything that is coming."""
    plan = coming_plan(cfg, state, also=[day] if day else [])
    if not day:
        return "\n".join(["📅 Aage ye aayega:"] + [x for iso in plan if plan[iso] for x in
                                                   [day_line(iso, plan[iso])] + [f"• {t} {what}" for t, what in plan[iso]]])
    done, todo = posted_lines(state, day), [f"• {t} {what}" for t, what in plan.get(day, [])]
    return "\n".join(["📅 " + (day_line(day, plan[day]) if plan.get(day) else nice_date(day))] + ([*done, "(ye post ho chuke)"] if done else []) + todo
                     + ([] if done or todo else ["• Is din ke liye koi post nahi hai"]))


def send_summary(cfg, state):
    """One message: what went out today and what comes next, day by day."""
    today = now_local(cfg).date().isoformat()
    telegram.send_text("\n".join([f"📋 Aaj ka hisaab, {nice_date(today)}", "", "🚀 Aaj post ho gaya:"]
                                 + (posted_lines(state, today) or ["• Abhi kuch nahi"]) + ["", plan_text(cfg, state)]))


def daily_summary(cfg, state):
    today = now_local(cfg).date().isoformat()
    if state.get("summary_date") == today or not past_time(cfg, cfg.get("summary_time", "21:30")):
        return
    state["summary_date"] = today
    save_state(state)
    send_summary(cfg, state)


def learn(state, event):
    """Remember it for later: learning takes Claude a minute and must never delay the answer to a tap."""
    state.setdefault("to_learn", []).append(event)


def learn_waiting(cfg, state):
    events = state.get("to_learn")
    if events:
        state["to_learn"] = []
        writer.update_learnings(" | ".join(events[-10:]))


NO_TITLE = ""  # his wish: only his name on a picture, never the job title


def fresh_design(cfg, d, state, wish="", again=False):
    """Every post gets its own drawing. Changes d['visual'] only when the drawing is finished; without Claude, or when no drawing is
    good enough, one of the older premium designs steps in, so a post never waits for its picture."""
    v = d.get("visual") if isinstance(d.get("visual"), dict) else None
    if not v or v.get("type") == "poll" or not (again or (v.get("type") == "bespoke" and not any(v.get(k) for k in ("html", "file", "film")))):
        return
    kind = "moving" if v.get("kind") in ("moving", "swipe") else "image"
    near = sorted((x for x in (state or {}).get("drafts", []) if x is not d and x.get("image") and x["status"] in ("posted", "approved", "pending")),
                  key=slot_key, reverse=True)[:8]
    from . import designer
    d.pop("design_note", None)
    if d.get("sheet_pages"):  # a command sheet: Claude draws the film, the page with all commands is set by code
        from . import sheets
        try:
            drawn = designer.design(d, "moving", [ROOT / x["image"] for x in near], now_local(cfg).date().isoformat(), cfg["name"], wish)
        except Exception:
            traceback.print_exc()
            if again:
                raise
            drawn = None
            d["design_note"] = "⚠️ Video nahi ban paya, saare commands ek picture me hain. Video chahiye to Change photo dabao.\n\n"
        d["visual"] = sheets.finish(d, drawn, cfg["name"])
        return
    for form in dict.fromkeys((kind, "image")):  # no film? then one new picture, before any of the older designs
        try:
            d["visual"] = designer.design(d, form, [ROOT / x["image"] for x in near], now_local(cfg).date().isoformat(), cfg["name"], wish)
            if form != kind and d.get("series"):
                d["design_note"] = "⚠️ Video nahi ban paya, isme sirf ek picture hai. Reject karo to naya lesson banega.\n\n"
            return
        except Exception:
            traceback.print_exc()
            if again:
                raise
            if d.get("lesson"):
                writer.drop_lesson(d)
    d["design_note"] = "⚠️ Nayi drawing nahi ban payi, ye purana design hai. Naya chahiye to Change photo dabao.\n\n"
    from . import premium
    used = recent_visuals(state or {"drafts": []}, 8)
    design = next((k for k in premium.DESIGNS if k not in used), "cover")
    d.pop("visual")
    writer.ensure_visual(d, "look:" + design)


def render(cfg, d, extra="", state=None, new_photo=False):
    """Post picture: your real photo on a professional background (default), or AI / card modes."""
    if new_photo and isinstance(d.get("visual"), dict) and d["visual"].get("type") in ("look", "bespoke"):
        fresh_design(cfg, d, state, wish=extra or "He does not like this picture. Make a completely different one.", again=True)
        new_photo = False
    else:
        fresh_design(cfg, d, state)
    for old in (d.get("image"), d.get("media")):
        if old and (ROOT / old).exists():
            (ROOT / old).unlink()  # keep the repo small
    d.pop("media", None)
    if state is not None:
        photos.ensure_rated(state, photos.all_photos(cfg), writer.rate_photo)
    if state is not None and (new_photo or not d.get("photo") or not (ROOT / d["photo"]).exists()):
        avoid = set(photos.recent_used(state)) | ({d["photo"]} if d.get("photo") else set())
        d["photo"] = photos.pick(cfg, state, avoid=avoid)
    photo = ROOT / (d.get("photo") or cfg["photo"])
    mode = cfg.get("photo_mode", "leader")
    if mode == "leader":
        # clean thought-leader card: your face from your sharpest headshot + headline + 3 takeaways
        if new_photo or "photo_seed" not in d:
            d["photo_seed"] = __import__("random").randint(0, 10**6)
            d["theme"] = ("dark" if d.get("theme") == "light" else "light") if d.get("theme") else \
                ("dark" if d["id"] % 2 else "light")
        if state is not None:
            d["photo"] = photos.best_headshot(cfg, state, avoid={d.get("photo")} if new_photo else set())
        path = IMAGES_DIR / f"post-{d['id']}-{d['photo_seed']}.jpg"
        if not d.get("points"):
            try:
                d["points"] = writer.make_points(d["text"])
            except Exception:
                traceback.print_exc()
        theme = cfg.get("card_theme", "auto")
        theme = d.get("theme", "light") if theme == "auto" else theme
        style = d.get("image_style", "leader")
        ph = ROOT / d["photo"] if d.get("photo") else None
        if isinstance(d.get("visual"), dict) and d["visual"].get("type") and not new_photo:
            try:
                av = ROOT / cfg["avatar_photo"] if cfg.get("avatar_photo") else ph  # clear face for the small name card
                out = visuals.render_visual(path, d["visual"], cfg["name"], NO_TITLE, av if av and av.exists() else ph)
                d["image"] = str(path.relative_to(ROOT))
                if out and str(out).endswith((".pdf", ".gif", ".mp4")):
                    d["media"] = str(Path(out).relative_to(ROOT))
                return
            except Exception:
                traceback.print_exc()  # fall back to the older designs
        if style == "none" and not new_photo:
            d["image"] = None
            return
        if style == "none":
            style = d["image_style"] = "photo"
        if style == "series" and d.get("series") and len(d.get("tg_cards") or []) >= 4:
            sr = d["series"]
            templates.infographic_card(path, d["headline"], d.get("subline", ""), d["tg_cards"], cfg["name"], NO_TITLE,
                                       ph, label=f"{sr['name'].replace(' from Zero', '')} · Day {sr['ep']}/{sr['total']}")
            d["image"] = str(path.relative_to(ROOT))
            return
        if style == "series" and d.get("series"):
            sr = d["series"]
            templates.series_card(path, sr["name"], sr["ep"], sr["total"], d["headline"], d.get("points") or [],
                                  cfg["name"], NO_TITLE, ph)
            d["image"] = str(path.relative_to(ROOT))
            return
        if style == "stat" and not d.get("big_number"):
            style = "quote"
        if style != "leader":
            try:
                if style == "quote":
                    templates.quote_card(path, d["topic"], d.get("statement") or d["headline"], cfg["name"],
                                         NO_TITLE, ph, dark=theme == "dark")
                elif style == "photo":
                    templates.photo_card(path, d["topic"], d["headline"], d.get("subline", ""), cfg["name"],
                                         NO_TITLE, ph)
                elif style == "stat":
                    templates.stat_card(path, d["topic"], d["big_number"], d.get("big_number_label") or d["headline"],
                                        d.get("subline", ""), cfg["name"], NO_TITLE, ph)
                elif style == "terminal":
                    templates.terminal_card(path, d["topic"], d["headline"], d.get("points") or [], cfg["name"],
                                            NO_TITLE, ph)
                d["image"] = str(path.relative_to(ROOT))
                return
            except Exception:
                traceback.print_exc()  # fall back to the leader card
        leader.make_leader_card(path, d["topic"], d["tag"], d["headline"], d.get("points") or [], cfg["name"],
                                NO_TITLE, ROOT / d["photo"] if d.get("photo") else None, theme=theme,
                                subline=d.get("subline", ""))
        d["image"] = str(path.relative_to(ROOT))
        return
    if photo.exists() and mode == "creator":
        # post graphic: headline + key points + your REAL photo (face never changed)
        if new_photo or "photo_seed" not in d:
            d["photo_seed"] = __import__("random").randint(0, 10**6)
        path = IMAGES_DIR / f"post-{d['id']}-{d['photo_seed']}.jpg"
        try:
            if not d.get("points"):
                try:
                    d["points"] = writer.make_points(d["text"])
                except Exception:
                    traceback.print_exc()
            points = d.get("points") or [d.get("subline", "")]
            creator.make_creator_card(path, d["topic"], d["tag"], d["headline"], points, cfg["name"], NO_TITLE,
                                      photo, seed=d["photo_seed"], framing=[0.6, 0.5, 0.7][d["photo_seed"] % 3])
            d["image"] = str(path.relative_to(ROOT))
            return
        except Exception:
            traceback.print_exc()
    if photo.exists() and mode == "studio":
        # your REAL photo on a professional background; your face is never changed
        if new_photo or "photo_seed" not in d:
            d["photo_seed"] = __import__("random").randint(0, 10**6)
        path = IMAGES_DIR / f"post-{d['id']}-{d['photo_seed']}.jpg"
        try:
            framing = [0.62, 0.5, 0.75][d["photo_seed"] % 3]  # vary how close the shot is
            studio.make_studio_photo(photo, path, seed=d["photo_seed"], framing=framing)
            d["image"] = str(path.relative_to(ROOT))
            return
        except Exception:
            traceback.print_exc()
    scene = d.get("scene") or "modern corporate office with city skyline, confident smile"
    if extra:
        scene += ", " + extra
    if photo.exists() and mode == "ai":
        path = IMAGES_DIR / f"post-{d['id']}-ai.jpg"
        try:
            if aiphoto.enabled():
                aiphoto.make_ai_photo(photo, scene, path, model=cfg.get("gemini_image_model", "gemini-3.1-flash-image"))
            else:
                hfphoto.make_ai_photo(photo, scene, path)
            d["image"] = str(path.relative_to(ROOT))
            return
        except Exception:
            traceback.print_exc()
    path = IMAGES_DIR / f"post-{d['id']}.jpg"
    image.make_image(path, d["topic"], d["tag"], d["headline"], d["subline"], cfg["name"], NO_TITLE,
                     photo, style=d.get("style", image.STYLES[0]))
    d["image"] = str(path.relative_to(ROOT))


def build_context(state):
    from . import published
    recent = published.listing(state) + [d["subject"] for d in state["drafts"][-30:] if d["status"] == "rejected"]
    approved = [d["text"] for d in drafts_with(state, "approved", "posted")][-3:]
    return recent, approved


def fresh_content(state, kind="post", new=True, lock=None):
    """Text-side no-repeat (his words: 'content is repeating'): a blueprint not used recently + his worn phrases."""
    texts = [x["text"] for x in state["drafts"][-12:] if x.get("text") and x["status"] in ("posted", "approved", "pending")]
    bp = content.pick_blueprint(kind, lock=lock) if new else None
    writer.CONTENT.update(bp=bp, banned=content.repeated_phrases(texts))
    return bp


def not_told_before(state, data, again, skip=()):
    """The draft, written once more when it repeats something published or waiting. `again(change_request)` -> new data.
    If it still repeats, the card says so and he decides."""
    from . import published
    ask = lambda prompt: writer.parse_json_obj(writer._call("You are a careful editor.", [{"role": "user", "content": prompt}]))
    try:
        hit, why = published.repeats(state, data["text"], ask, skip)
        if hit:
            print(f"Repeats #{hit['id']}: {why}")
            data = again(f"This repeats his post of {published.date_of(hit)} ('{hit['subject']}'): {why} Choose another real story, another example and "
                         "another point, so that nobody feels they have read it before.")
            hit, why = published.repeats(state, data["text"], ask, skip)
        data["repeat_note"] = f"⚠️ #{hit['id']} ({published.date_of(hit)}, {hit['subject']}) se milta-julta hai: {why}\n\n" if hit else ""
    except Exception:  # the check must not cost him the draft, but he should know it wasn't made
        traceback.print_exc()
        data.setdefault("repeat_note", "ℹ️ Purane posts se milaan nahi ho paya, ek baar dekh lena.\n\n")
    return data


def too_similar(data, state):
    """True if the new draft's opening or subject is too close to a recent one."""
    from difflib import SequenceMatcher
    first = data["text"].splitlines()[0].lower()
    words = set(data["subject"].lower().split())
    for d in state["drafts"][-20:]:
        if not d.get("text"):
            continue
        if SequenceMatcher(None, first, d["text"].splitlines()[0].lower()).ratio() > 0.55:
            return True
        if len(words & set(d["subject"].lower().split())) >= 2:
            return True
    return False


# His rule since 31 Dec 2026: a new design in every post. 'fresh:<form>' = drawn for that one post by agent/designer.py and never used
# again; only the form (still, film) comes back. LinkedIn shows no picture on a poll.
# 31 Dec: no PDF ("no one read pdf"). A learning day is a film that shows the subject at work and ends with the page to save.
SERIES_VISUALS = ["fresh:moving"]
POST_VISUALS = ["fresh:moving", "fresh:image", "poll", "fresh:moving", "fresh:image"]
INVOLVING = {"poll", "quiz", "gif", "animated_flow", "animated_timeline", "animated_tree", "story_slides", "numbers",
             "lockscreen", "receipt", "flood", "moving", "swipe"}  # people vote, answer, watch or swipe
NO_REPEAT = 6  # a format can't come back within the last 6 posts (2 days)


def visual_family(t):
    """quiz and quiz_gif look alike to him; treat them as one format. 'blocks:x' and 'look:x' count as family x."""
    t = t or ""
    if t.startswith(("blocks:", "look:", "fresh:")):
        t = t.split(":", 1)[1]
    return {"quiz_gif": "quiz"}.get(t, t)


def medium(t):
    """How the reader gets it: a swipe PDF, a moving picture, a poll or a still image. Two different formats in the
    same medium look the same to him (Day 4 story slides and Day 5 quiz were both swipe PDFs)."""
    if t in ("quiz_gif", "new_year", "numbers"):
        return "gif"
    f = visual_family(t)
    if f == "moving":
        return "gif"
    if f in ("quiz", "carousel", "story_slides", "swipe"):
        return "pdf"
    return "gif" if f in ("gif", "lockscreen", "receipt", "flood") or f.startswith("animated_") else "poll" if f == "poll" else "image"


def neighbour_media(drafts, kind, pos=None):
    """Media of the posts next to this one: the series days before and after it, or the last post outside the series."""
    live = [d for d in drafts if d["status"] in ("posted", "approved", "pending") and isinstance(d.get("visual"), dict)]
    if kind == "series" and pos is not None:
        near = [d for d in live if d.get("series") and abs(spos(d) - pos) == 1]
    else:
        near = sorted((d for d in live if bool(d.get("series")) == (kind == "series")), key=slot_key)[-1:]
    return {medium(d["visual"].get("family") or d["visual"].get("type")) for d in near}


def slot_key(d):
    slot = d.get("reserved_slot") or ["", ""]
    return (d.get("scheduled_date") or slot[0] or d.get("created", "")[:10], d.get("scheduled_time") or slot[1] or "")


def recent_visuals(state, n=4):
    """Formats of the posts around now (posted, approved, pending), newest first, across all 3 daily slots."""
    live = [d for d in state["drafts"] if d["status"] in ("posted", "approved", "pending") and isinstance(d.get("visual"), dict)]
    live.sort(key=slot_key, reverse=True)
    return [visual_family(d["visual"].get("family") or d["visual"].get("type")) for d in live[:n]]


def next_visual(state, kind="post", exclude_id=None, pos=None):
    """Hard rule (his words: 'if one is like this, the next must be different'): the new post's format must differ
    from the last posts across all daily slots, and the posts next to it (series days before and after `pos`)
    must reach people in a different medium too. Only still images may sit side by side when nothing else is free,
    because each of those gets its own design."""
    forced = state.pop("force_visual", None)
    lst = SERIES_VISUALS if kind == "series" else POST_VISUALS
    others = [d for d in state["drafts"] if d.get("id") != exclude_id]
    avoid = set(recent_visuals({"drafts": others}, NO_REPEAT)) - {"image", "moving", "swipe"}  # these are new drawings every time
    if forced and visual_family(forced) not in avoid:
        return forced
    key = f"visual_index_{kind}"
    i = state.get(key, 0)
    near = neighbour_media(others, kind, pos)
    near_all = near | {medium(f) for f in recent_visuals({"drafts": others}, 1)}  # also the newest post of the whole profile
    ring = [(k, lst[(i + k) % len(lst)]) for k in range(len(lst))]
    free = [(k, v) for k, v in ring if visual_family(v) not in avoid]
    apart = [(k, v) for k, v in free if medium(v) not in near_all] or [(k, v) for k, v in free if medium(v) not in near]
    # at least every second post of each kind moves or lets people take part
    mine = [d for d in others if bool(d.get("series")) == (kind == "series")]
    involving = [] if set(recent_visuals({"drafts": mine}, 1)) & INVOLVING else \
        [(k, v) for k, v in apart if visual_family(v) in INVOLVING]
    images = [(k, v) for k, v in free if medium(v) == "image"]
    k, v = (involving or apart or images or free or ring)[0]
    state[key] = i + k + 1
    return v


def next_format(state):
    import random
    best = (state.get("strategy") or {}).get("best_formats") or []
    pool = [f for f in writer.FORMATS if f["name"] in best]
    if pool and random.random() < 0.4:  # lean towards what performed best
        return random.choice(pool)
    i = state.get("format_index", 0)
    state["format_index"] = i + 1
    return writer.FORMATS[i % len(writer.FORMATS)]


IMAGE_STYLES = ["leader", "quote", "photo", "stat", "terminal"]


def series_episodes(cfg):
    return [(sr["name"], i + 1, len(sr["topics"]), t, sr["topics"][i - 1] if i else None,
             sr["topics"][i + 1] if i + 1 < len(sr["topics"]) else None)
            for sr in cfg.get("series", []) for i, t in enumerate(sr["topics"])]


def episode_versions(state, pos):
    """Every earlier version of one series episode (rejected drafts + replaced texts), oldest first."""
    out = []
    for x in state["drafts"]:
        if x.get("series") and x["series"].get("pos", x["series"]["ep"] - 1) == pos:
            out += x.get("old_texts", [])
            if x["status"] == "rejected":
                out.append(x["text"])
    return out


def series_occasion(day):
    """How the learning-series post joins in on a special day (e.g. a New Year edition), or None."""
    import yaml
    if not day:
        return None
    every = yaml.safe_load((ROOT / "assets" / "special_days.yaml").read_text(encoding="utf-8"))["days"]
    e = next((e for key in (day, day[5:]) for e in every if e["date"] == key), None)
    return {**e["series"], "name": e["name"], "date": day} if e and e.get("series") else None


def recent_tags(state):
    return sorted({w for d in state["drafts"][-8:] for w in (d.get("text") or "").split()
                   if w.startswith("#") and w != writer.COMPANY_TAG})


def write_episode(cfg, state, pos, change_request=None, current_text=None, day=None):
    """Write a series episode; when he didn't like earlier versions, use a new style and make sure it's different."""
    name, ep, total, topic, prev, nxt = series_episodes(cfg)[pos]
    avoid = episode_versions(state, pos) + ([current_text] if current_text else [])
    ready = ROOT / "assets" / "series" / f"{re.sub(r'[^a-z0-9]+', '-', name.lower())}-{ep:02d}.json"
    shown = any(d.get("series") and spos(d) == pos and d.get("series_style") == "ready" for d in state["drafts"])
    if ready.exists() and not shown and not change_request and not current_text:  # finished and checked by hand: comes once, whatever he rejected before it was made
        return {**json.loads(ready.read_text(encoding="utf-8")), "series_style": "ready"}
    n = len(writer.SERIES_STYLES)
    styles = state.setdefault("series_style", {})
    style = styles.get(str(pos), pos % n)
    if avoid:
        style += 1
    if str(pos - 1) in styles and style % n == styles[str(pos - 1)] % n:
        style += 1  # never the same style two days in a row
    data = None
    occasion = series_occasion(day)
    vis = (occasion or {}).get("visual") if occasion and not avoid else None
    vis = vis or next_visual(state, "series", pos=pos)
    bp = fresh_content(state, "series", lock={"closing": "score"} if vis in ("quiz", "quiz_gif", "poll") else None)
    tr = state.get("trends") or {}
    fresh = tr.get("date", "") >= (now_local(cfg).date() - __import__("datetime").timedelta(days=2)).isoformat()
    ctx = {"stories": [f"{x['story']} (broke {x['date']}, {x['source']})" for x in tr.get("items", [])
                       if x["area"] != "nexttoppers"][:10] if fresh else [],
           "used": __import__("agent.published", fromlist=["x"]).listing(state),
           "occasion": occasion}
    for _ in range(2):
        state["series_style"][str(pos)] = style
        data = writer.write_series_post(name, ep, total, topic, prev, nxt, now_local(cfg).date().isoformat(),
                                        change_request=change_request, previous=current_text, style_index=style,
                                        avoid_texts=avoid, visual=vis, **ctx)
        if not avoid or max(writer.similarity(data["text"], t) for t in avoid) < 0.45:
            break
        style += 1
        if str(pos - 1) in styles and style % n == styles[str(pos - 1)] % n:
            style += 1  # still too close to a version he didn't like: try a different style
    try:  # only strong posts reach him: a tough reader scores it, and a weak one is written again once
        verdict = writer.winning_check(data["text"])
        if verdict["score"] < 8:
            again = writer.write_series_post(name, ep, total, topic, prev, nxt, now_local(cfg).date().isoformat(),
                                             change_request=change_request, previous=current_text,
                                             style_index=state["series_style"][str(pos)], avoid_texts=avoid, visual=vis,
                                             editor_note=verdict["fix"] + "\n\nYour last version:\n" + data["text"], **ctx)
            if writer.winning_check(again["text"])["score"] >= verdict["score"]:
                data = again
    except Exception:  # the check is a bonus: never lose a finished draft because of it
        traceback.print_exc()
    if not current_text:  # his own change request keeps the story he has seen
        data = not_told_before(state, data, lambda wish: writer.write_series_post(
            name, ep, total, topic, prev, nxt, now_local(cfg).date().isoformat(), change_request=wish, previous=data["text"],
            style_index=state["series_style"][str(pos)], avoid_texts=avoid, visual=vis, **ctx),
            skip={d["id"] for d in state["drafts"] if d.get("series") and spos(d) == pos})
    data = writer.add_lesson(data, topic, vis, now_local(cfg).date().isoformat(), prev, nxt)
    data["text"] = writer.choose_hashtags(data["text"], recent_tags(state))
    if bp:
        content.record(bp)
        data["blueprint"] = {k: v[0] for k, v in bp.items()}
    return data


def series_draft(cfg, state, pos=None, slot=None):
    eps = series_episodes(cfg)
    advance = pos is None
    pos = state.get("series_pos", 0) if pos is None else pos
    if pos >= len(eps):
        telegram.send_text("🎓 Learning series complete! Naya series chahiye to batao.")
        return None
    name, ep, total, topic, prev, nxt = eps[pos]
    data = write_episode(cfg, state, pos, day=slot[0] if slot else None)
    if advance:
        state["series_pos"] = pos + 1
    d = {"id": state["next_id"], "topic": "devops_tools", "tag": f"{name.upper()} · DAY {ep}", "status": "pending",
         "created": now_local(cfg).isoformat(timespec="minutes"), "scheduled_date": None, "feedback": [], **data,
         "format": "series", "image_style": "series", "series": {"name": name, "ep": ep, "total": total, "pos": pos}}
    if slot:
        d["reserved_slot"] = list(slot)
    state["next_id"] += 1
    render(cfg, d, state=state)
    state["drafts"].append(d)
    save_state(state)
    when = f" · approve karo to {nice_date(slot[0])} {slot[1]} ko jayega" if slot else ""
    send_draft(d, note=f"🎓 Learning series: {name}, Day {ep}/{total}{when}\n\n")
    return d


def spos(d):
    return d["series"].get("pos", d["series"]["ep"] - 1)


def series_next_pos(state):
    """The next episode to publish = last POSTED episode + 1 (the only source of truth for the day number)."""
    posted = [spos(d) for d in state["drafts"] if d.get("series") and d["status"] == "posted"]
    return (max(posted) + 1) if posted else 0


def retire_episode_copies(state, done):
    """An episode was posted: any other draft of that same day (or earlier days) must never go out."""
    for x in state["drafts"]:
        if x is not done and x.get("series") and x["status"] in ("pending", "approved") and spos(x) <= spos(done):
            x["status"], x["superseded_by"] = "rejected", done["id"]


def series_draft_due(cfg, day):
    """A day's draft is written `series_days_before` days before it goes out, from `series_draft_from` o'clock on."""
    from datetime import date, timedelta
    now = now_local(cfg)
    first = date.fromisoformat(day) - timedelta(days=cfg.get("series_days_before", 1))
    return (now.date().isoformat(), now.strftime("%H:%M")) >= (first.isoformat(), cfg.get("series_draft_from", "09:00")) \
        or day <= now.date().isoformat()


def ensure_next_series(cfg, state):
    """Strict order: once an episode is posted, the next one is drafted for the next day (series_time)."""
    from datetime import date, timedelta
    sd = [d for d in state["drafts"] if d.get("series")]
    posted = [d for d in sd if d["status"] == "posted" and d.get("posted_at")]
    if not posted:
        return
    for d in posted:  # clean up copies of days that are already out
        retire_episode_copies(state, d)
    pos = series_next_pos(state)
    if pos >= len(series_episodes(cfg)):
        return
    if any(spos(d) == pos and d["status"] in ("pending", "approved") for d in sd):
        return
    last = max(posted, key=spos)
    now = now_local(cfg)
    st = cfg.get("series_time", "11:00")
    due = date.fromisoformat(last["posted_at"][:10]) + timedelta(days=1)
    if due > now.date():
        slot = (due.isoformat(), st)
    elif now.strftime("%H:%M") < st:
        slot = (now.date().isoformat(), st)
    else:  # today's episode is late: offer it for later today instead of skipping a day
        t = now + timedelta(minutes=60)
        slot = (now.date().isoformat(), f"{t.hour:02d}:00") if t.hour < 22 else ((now.date() + timedelta(days=1)).isoformat(), st)
    if not series_draft_due(cfg, slot[0]):
        return
    state["series_pos"] = pos + 1
    series_draft(cfg, state, pos=pos, slot=slot)


def live_episodes(state):
    """Series episodes still to go out, in day order."""
    return sorted((d for d in state["drafts"] if d.get("series") and d["status"] in ("pending", "approved")), key=spos)


def next_series_slot(cfg, state, after=None):
    """First series_time slot in the future, on a later day than `after` and than the last posted episode."""
    from datetime import date, timedelta
    now = now_local(cfg)
    st = cfg.get("series_time", "11:00")
    day = now.date() if now.strftime("%H:%M") < st else now.date() + timedelta(days=1)
    used = [d["posted_at"][:10] for d in state["drafts"] if d.get("series") and d["status"] == "posted" and d.get("posted_at")]
    for last in used + ([after[0]] if after else []):
        day = max(day, date.fromisoformat(last) + timedelta(days=1))
    return day.isoformat(), st


def keep_series_in_order(cfg, state):
    """Many days can wait for approval at once, so a later day must never overtake an earlier one: a day that missed
    its slot moves to the next one and pushes the days behind it."""
    now = now_local(cfg)
    key = (now.date().isoformat(), now.strftime("%H:%M"))
    prev, moved = None, []
    live = live_episodes(state)
    held = [d for d in state["drafts"] if d.get("series") and d.get("being_replaced") and spos(d) not in {spos(x) for x in live}]
    for d in sorted(live + held, key=spos):
        if d.get("being_replaced"):  # rejected a moment ago: its date stays free for the new version
            slot = tuple(d.get("reserved_slot") or ())
            if not slot or slot <= key or (prev and slot[0] <= prev[0]):
                slot = next_series_slot(cfg, state, after=prev)
                d["reserved_slot"] = list(slot)
            prev = slot
            continue
        approved = d["status"] == "approved"
        old_date = d.get("scheduled_date") if approved else (d.get("reserved_slot") or [None])[0]
        slot = slot_of(cfg, d) if approved and d.get("scheduled_date") else tuple(d.get("reserved_slot") or ())
        due_now = approved and prev is None and slot and slot <= key  # publish_due is about to send it
        if not due_now and (not slot or slot <= key or (prev and slot[0] <= prev[0])):
            slot = next_series_slot(cfg, state, after=prev)
            if approved:
                d["scheduled_date"], d["scheduled_time"] = slot
            else:
                d["reserved_slot"] = list(slot)
        elif not due_now and not d.get("own_date"):  # an earlier day went out early ("Post now"): move up, no empty day
            slot = min(tuple(slot), next_series_slot(cfg, state, after=prev))
            if approved:
                d["scheduled_date"], d["scheduled_time"] = slot
            else:
                d["reserved_slot"] = list(slot)
        if old_date and slot[0] != old_date:
            moved.append(f"{'✅' if approved else '⏳'} Day {d['series']['ep']} (#{d['id']}) → {nice_date(slot[0])} {slot[1]}")
        prev = slot
    if moved:
        save_state(state)
        telegram.send_text("📅 Learning series ki sahi dates (✅ approved, ⏳ approve karna baaki):\n" + "\n".join(moved[:7])
                           + (f"\n…aur baaki {len(moved) - 7} din, roz ek post isi order me." if len(moved) > 7 else ""))


def draft_series_ahead(cfg, state):
    """Draft the next missing episode once its time has come (see series_draft_due), one per loop."""
    if state.get("paused") or not any(d.get("series") and d["status"] == "posted" for d in state["drafts"]):
        return
    first = series_next_pos(state)
    have = {spos(d): d for d in live_episodes(state)}
    for pos in range(first, len(series_episodes(cfg))):
        if pos not in have:
            before = have.get(pos - 1)
            after = None
            if before:
                after = slot_of(cfg, before) if before["status"] == "approved" else before.get("reserved_slot")
            slot = next_series_slot(cfg, state, after=after)
            if not series_draft_due(cfg, slot[0]):
                return
            series_draft(cfg, state, pos=pos, slot=slot)
            state["series_pos"] = max(state.get("series_pos", 0), pos + 1)
            return


def withdraw_series(cfg, state, pos):
    """Take back every open series draft from episode `pos` on; each is written again shortly before its date."""
    out = [d for d in live_episodes(state) if spos(d) >= pos]
    if not out:
        return
    for d in out:
        d.update(status="rejected", withdrawn=True, scheduled_date=None)
    save_state(state)
    n = cfg.get("series_days_before", 1)
    telegram.send_text("↩️ Ye purane learning drafts maine wapas le liye. Inka Approve button ab kaam nahi karega:\n"
                       + "\n".join(f"Day {d['series']['ep']} (#{d['id']})" for d in out)
                       + f"\n\nHar din ka bilkul naya draft uski date se {n} din pehle aayega, roz ek. Baaki approved posts "
                       "waise hi hain.")


def pick_topic(cfg, state):
    """Rotate through topics; half the time lean towards the topics that performed best."""
    import random
    topics = [t for t in cfg["topics"] if t["key"] != "fun_tech"]  # fun is Sunday-only
    best = (state.get("strategy") or {}).get("best_topics") or []
    pool = [t for t in topics if t["key"] in best]
    if pool and random.random() < 0.5:
        return dict(random.choice(pool))
    t = dict(topics[state["topic_index"] % len(topics)])
    state["topic_index"] += 1
    return t


def lane_slot(cfg, state, day, t):
    """Slot for a lane on a day; today, a time already gone moves to the next free hour (till 21:00)."""
    from datetime import timedelta
    now = now_local(cfg)
    if day > now.date():
        return t
    taken = {slot_of(cfg, x)[1] for x in drafts_with(state, "approved", "posted") if x.get("scheduled_date") == day.isoformat()}
    taken |= {x["reserved_slot"][1] for x in drafts_with(state, "pending") if (x.get("reserved_slot") or [""])[0] == day.isoformat()}
    earliest = (now + timedelta(minutes=60)).strftime("%H:%M")
    cand = t
    h = int(t[:2])
    while cand < earliest or cand in taken:
        h += 1
        cand = f"{h:02d}:00"
        if h > 21:
            return None
    return cand


def ensure_trends(cfg, state):
    """Once a day: search what is trending across all his subjects, so the news post uses the strongest story."""
    areas = cfg.get("trend_areas") or []
    now = now_local(cfg)
    today = now.date().isoformat()
    if not areas or state.get("paused") or not past_time(cfg, cfg.get("trend_check_time", "07:00")):
        return
    if (state.get("trends") or {}).get("date") == today:
        return
    tries = state.get("trend_tries") or {}
    n = tries.get("n", 0) if tries.get("date") == today else 0
    if n >= 3:  # the news lane falls back to its normal topic order
        return
    from . import published
    recent = published.listing(state)
    try:
        items = writer.find_trends(today, areas, recent, performance_text(state))
    except writer.ClaudeUnavailable:  # not a failed search: doesn't count as a try
        raise
    except Exception:
        state["trend_tries"] = {"date": today, "n": n + 1}
        save_state(state)
        raise
    state["trends"] = {"date": today, "items": items}
    save_state(state)
    print(f"Trend check {today}: {len(items)} stories")


def pick_trend(cfg, state, allowed):
    """Strongest unused story from today's or yesterday's check, not in the same area as the last two news posts."""
    from datetime import date
    tr = state.get("trends") or {}
    if not tr.get("date") or (now_local(cfg).date() - date.fromisoformat(tr["date"])).days > 1:
        return None
    free = [x for x in tr.get("items", []) if x["area"] in allowed and not x.get("used")]
    last = [d["topic"] for d in state["drafts"] if d.get("lane") == "it_news"][-2:]
    return next((x for x in free if x["area"] not in last), free[0] if free else None)


def make_lane_draft(cfg, state, lane, iso, t, note=""):
    state.setdefault("lane_done", {})[f"{iso}:{lane['key']}"] = True
    keys = lane["topics"]
    i = state.setdefault("lane_index", {}).get(lane["key"], 0)
    state["lane_index"][lane["key"]] = i + 1
    key = keys[i % len(keys)]
    trend = pick_trend(cfg, state, keys if lane.get("trending") else [key] if key == "nexttoppers" else [])
    topic = next((dict(x) for x in cfg["topics"] if x["key"] == (trend["area"] if trend else key)), None)
    if not topic:
        return None
    topic["brief"] = f"{topic['brief']} LANE: {lane['brief']}"
    if trend:
        topic["brief"] += (f" TRENDING NOW, build the post on this story: {trend['story']} (broke {trend['date']}, "
                           f"source {trend['source']}). Angle people have a view on: {trend['angle']}. Open the source "
                           "and check the facts first; if they don't hold up, use another real story from this area.")
        note += f"🔥 Trending: {trend['story']}\n\n"
    if lane.get("visuals"):  # e.g. Sunday Fun: puzzle / facts / meme / quiz, rotating
        state["force_visual"] = lane["visuals"][i % len(lane["visuals"])]
    if lane.get("tools"):  # command sheets: one tool after the other; after the last one the next level of each
        topic["sheet"] = lane["tools"][i % len(lane["tools"])]
    try:
        d = new_draft(cfg, state, topic=topic, slot=(iso, t), lane=lane["key"], note=note, **({"visual": "fresh:moving"} if topic.get("sheet") else {}))
        if trend and d:
            trend["used"] = d["id"]
            save_state(state)
        return d
    except writer.ClaudeUnavailable as e:  # not this draft's fault: keep its turn for when Claude is back
        print("Lane draft postponed:", e)
        state["lane_done"].pop(f"{iso}:{lane['key']}", None)
        state["lane_index"][lane["key"]] = i
        return None
    except Exception as e:
        traceback.print_exc()
        fails = state.setdefault("lane_fails", {})
        k = f"{iso}:{lane['key']}"
        fails[k] = fails.get(k, 0) + 1
        if fails[k] < 3:  # try again on the next run, at most 3 times
            state["lane_done"].pop(k, None)
        else:
            telegram.send_text(f"⚠️ {lane['key']} draft {nice_date(iso)} nahi ban paya. 'next draft' likho to dobara banaunga.")
        return None


def special_posts(day):
    """[(key, name, item, moon)] planned for a date in assets/special_days.yaml; an exact date wins over a yearly one."""
    import yaml
    every = yaml.safe_load((ROOT / "assets" / "special_days.yaml").read_text(encoding="utf-8"))["days"]
    iso = day.isoformat()
    today = [e for e in every if e["date"] == iso] or [e for e in every if e["date"] == iso[5:]]
    return [(f"{iso}:{p['time']}", e["name"], p, bool(e.get("moon"))) for e in today for p in e["posts"]]


def special_topic(key):
    """Topic for one special post (also used when he asks to change it), or None if it is no longer planned."""
    from datetime import date
    found = next((x for x in special_posts(date.fromisoformat(key[:10])) if x[0] == key), None)
    if not found:
        return None
    _, name, item, _ = found
    facts = "".join(f"\n- {f}" for f in item.get("facts", []))
    return {"key": "special_day", "tag": name.upper()[:40], "news": False, "special": f"{name}, {key[:10]}",
            "brief": f"SPECIAL DAY POST for {name} ({key[:10]}). {item['brief']}"
                     + (f" Facts to use (what happened | source):{facts}" if facts else "")}


def special_time(state, iso, want):
    """The planned time, or the nearest later free one: a draft he already has is never moved or replaced."""
    taken = {x["scheduled_time"] for x in drafts_with(state, "approved", "posted")
             if x.get("scheduled_date") == iso and x.get("scheduled_time")}
    taken |= {x["reserved_slot"][1] for x in drafts_with(state, "pending") if (x.get("reserved_slot") or [""])[0] == iso}
    return next((t for t in (want, "11:00", "16:00", "18:00", "20:00", "21:00") if t >= want and t not in taken), None)


def ensure_special_days(cfg, state):
    """Drafts the posts for important days a few days ahead. A rejected one comes back as a new version (3 at most)."""
    from datetime import timedelta
    if state.get("paused"):
        return
    now = now_local(cfg)
    if now.hour < 9:  # never a new draft in the middle of the night
        return
    fails = state.setdefault("special_fails", {})
    for n in range(cfg.get("special_days_ahead", 3) + 1):
        day = now.date() + timedelta(days=n)
        for key, name, item, moon in special_posts(day):
            mine = [d for d in state["drafts"] if d.get("special") == key]
            if any(d["status"] in ("pending", "approved", "posted") for d in mine) or len(mine) >= 3 or fails.get(key, 0) >= 3:
                continue
            t = special_time(state, day.isoformat(), item["time"])
            if not t or (n == 0 and t <= (now + timedelta(minutes=60)).strftime("%H:%M")):
                continue
            note = f"🎉 Special post: {name}\n" + ("🌙 Chaand ke hisaab se date ek din badal sakti hai, approve karne se pehle dekh lena.\n" if moon else "") + "\n"
            topic = special_topic(key)
            if mine:
                topic["brief"] += " He rejected the version before this one. Write a clearly different one: new opening, new angle."
            try:
                new_draft(cfg, state, topic=topic, slot=(day.isoformat(), t), lane="special_day", note=note,
                          visual=None if mine else item.get("visual"), special=key,
                          ready=None if mine else item.get("ready"))
            except writer.ClaudeUnavailable:
                raise
            except Exception:
                traceback.print_exc()
                fails[key] = fails.get(key, 0) + 1
                save_state(state)


def day_plan(cfg, day):
    """[(time, kind, name)] of every post a date should have; kind is special, series or lane (name = the lane's key).
    A normal day has 3 (on Sunday the fun post replaces leadership). Each special post comes on top, so a special day
    has 4 or 5, and a usual post whose time is needed moves to a free one."""
    st = cfg.get("series_time", "13:00")
    plan = [(item["time"], "special", name) for _, name, item, _ in special_posts(day)] + [(st, "series", "")]
    lanes = [l for l in cfg.get("daily_lanes") or [] if day.weekday() in l.get("days", range(7)) and str(l.get("from", "")) <= day.isoformat()]
    sheet = [l for l in lanes if l["key"] == "cheat_sheet"]  # twice a week, in the place of another post
    test = cfg.get("two_posts_a_day") or {}
    if test and str(test["from"]) <= day.isoformat() <= str(test["to"]):  # his test week: the learning post and one more, in turn
        turn = test["second"][(day.toordinal() - day.fromisoformat(str(test["from"])).toordinal()) % len(test["second"])]
        lanes = sheet or [l for l in cfg.get("daily_lanes") or [] if l["key"] == turn]
    if any(l["key"] in ("sunday_fun", "cheat_sheet") for l in lanes):
        lanes = [l for l in lanes if l["key"] != "it_leadership"]
    for l in lanes:
        taken = {t for t, _, _ in plan} | {x["time"] for x in lanes if x is not l}
        t = next((t for t in (l["time"], "11:00", "16:00", "20:00", "09:00", "21:00") if t not in taken), None)
        if t:
            plan.append((t, "lane", l["key"]))
    return sorted(plan)


def keep_approved_version(d):
    """A copy of what he approved, so that a new look never leaves its day empty (see settle_new_looks)."""
    keep = {k: d.get(k) for k in ("text", "visual", "image_style", "scheduled_date", "scheduled_time")}
    for k in ("image", "media"):
        f = ROOT / d[k] if d.get(k) else None
        keep[k] = None
        if f and f.exists():
            copy = f.with_name("approved-" + f.name)
            copy.write_bytes(f.read_bytes())
            keep[k] = str(copy.relative_to(ROOT))
    return keep


def settle_new_looks(cfg, state):
    """An approved post got a new look. He approves it: the old version is dropped. Its time comes and he has not
    answered: the version he had approved goes out as planned (the card says so). He rejects it: nothing goes out without a
    new approval, and he gets a different draft like after every Reject."""
    now = now_local(cfg)
    key = (now.date().isoformat(), now.strftime("%H:%M"))
    for d in [x for x in state["drafts"] if x.get("approved_version")]:
        old = d["approved_version"]
        if d["status"] in ("approved", "posted", "rejected"):
            for k in ("image", "media"):
                if old.get(k):
                    (ROOT / old[k]).unlink(missing_ok=True)
        elif d["id"] != BUSY["id"] and (old["scheduled_date"], old["scheduled_time"]) <= key:
            for k in ("image", "media"):
                if d.get(k) and d[k] != old.get(k):
                    (ROOT / d[k]).unlink(missing_ok=True)
            d.update(old, status="approved")
            for k in ("reserved_slot", "being_replaced", "reject_reason"):
                d.pop(k, None)
            telegram.send_text(f"↩️ #{d['id']} {post_label(d)}: naya design approve nahi hua tha, isliye"
                               f" aapka pehle wala approved version hi jayega ({nice_date(d['scheduled_date'])} {d['scheduled_time']}).")
        else:
            continue
        d.pop("approved_version")
        save_state(state)


def renew_posted(cfg, state, old, slot, visual=None, text=None):
    """A published post whose picture he doesn't like: new picture, as a normal draft he approves. LinkedIn refuses a text that is still
    online, so `text` has a new first and last line; he sees it on the card. The old post stays on
    LinkedIn until the new one is really there (finish_renewals)."""
    d = {"id": state["next_id"], "renews": old["id"], "status": "pending", "created": now_local(cfg).isoformat(timespec="minutes"),
         "scheduled_date": None, "feedback": [], "reserved_slot": list(slot), "image_style": "leader",
         **{k: old[k] for k in ("topic", "tag", "subject", "headline", "subline", "text", "points", "sources") if k in old},
         "visual": visual or {"type": "bespoke", "kind": "image", "family": "image"}}
    d["text"] = text or old["text"]
    render(cfg, d, state=state)
    state["next_id"] += 1
    state["drafts"].append(d)
    save_state(state)
    send_draft(d, note=f"♻️ Ye post pehle se LinkedIn pe hai (#{old['id']}). Design bilkul naya, text me sirf pehli aur aakhri line badli hai. Approve karoge to {nice_date(slot[0])} "
                       f"{slot[1]} ko naya post jayega, aur uske baad purana delete hoga (uske likes aur views bhi chale jayenge). "
                       "Reject karoge to purana wahin rahega aur doosra design aayega.\n\n", force=True)
    return d


def send_renewals(cfg, state):
    """Drafts reach him from 5 PM on the day before they post, never all at once."""
    from datetime import timedelta
    now = now_local(cfg)
    until = (now.date() + timedelta(days=1 if now.hour >= 17 else 0)).isoformat()
    for it in [x for x in state.get("renew_plan", []) if x["slot"][0] <= until]:
        old, late = find_draft(state, it["id"]), it["slot"] <= [now.date().isoformat(), now.strftime("%H:%M")]
        if late:  # its time passed before the draft was made
            it["slot"] = [(now.date() + timedelta(days=1)).isoformat(), it["slot"][1]]
        if old and old["status"] == "posted" and old.get("posted_urn") and not any(x.get("renews") == old["id"] for x in state["drafts"]):
            renew_posted(cfg, state, old, it["slot"], it.get("visual"), it.get("text"))
        state["renew_plan"].remove(it)
        save_state(state)


def finish_renewals(cfg, state):
    """The new version is on LinkedIn: now, and only now, the old post is deleted."""
    for d in [x for x in state["drafts"] if x.get("renews") and x["status"] == "posted" and x.get("posted_urn")]:
        old = find_draft(state, d["renews"])
        if d.get("delete_after", "") > now_local(cfg).isoformat():
            continue
        if old and old.get("posted_urn") and old["posted_urn"] != d["posted_urn"]:
            try:
                linkedin.delete_post(old["posted_urn"])
            except Exception as e:
                traceback.print_exc()
                d["delete_tries"] = d.get("delete_tries", 0) + 1
                d["delete_after"] = (now_local(cfg) + __import__("datetime").timedelta(minutes=10)).isoformat()
                save_state(state)
                if d["delete_tries"] < 3:
                    continue
                telegram.send_text(f"⚠️ Naya post lag gaya, par purana (#{old['id']}) delete nahi hua: {str(e)[:150]}\nAap khud delete kar do: "
                                   f"https://www.linkedin.com/feed/update/{old['posted_urn']}/")
            else:
                telegram.send_text(f"🗑️ #{old['id']} {old['subject']}: naya post lag gaya, purana delete kar diya.")
            for k in ("image", "media"):
                if old.get(k):
                    (ROOT / old[k]).unlink(missing_ok=True)
            old["old_urns"] = old.get("old_urns", []) + [old["posted_urn"]]
            old.update({k: d.get(k) for k in ("text", "visual", "image", "media", "posted_urn")})
        d["status"] = "renewed"  # the old draft carries on as this post, so the series and the plan stay right
        for k in ("image", "media"):
            d.pop(k, None)
        save_state(state)


def make_replacements(cfg, state):
    """Reject = a different draft for that day. Written after the tap was answered, and never lost in a restart."""
    for d in [x for x in state["drafts"] if x.get("being_replaced") and x.get("renews")]:  # same text, another picture
        old, slot = find_draft(state, d["renews"]), d["reserved_slot"]
        if len([x for x in state["drafts"] if x.get("renews") == d["renews"]]) < 4 and old and old["status"] == "posted":
            if slot <= [now_local(cfg).date().isoformat(), now_local(cfg).strftime("%H:%M")]:
                slot = [(now_local(cfg).date() + __import__("datetime").timedelta(days=1)).isoformat(), slot[1]]
            kind = "image" if (d.get("visual") or {}).get("kind") == "moving" else "moving"
            d["replaced_by"] = renew_posted(cfg, state, old, slot, {"type": "bespoke", "kind": kind, "family": kind}, d["text"])["id"]
        d.pop("being_replaced", None)
        save_state(state)
    for d in [x for x in state["drafts"] if x.get("being_replaced")]:
        newer = lambda: next((x for x in reversed(state["drafts"]) if x["id"] > d["id"] and x["status"] in ("pending", "approved")
                              and ((d.get("special") and x.get("special") == d["special"]) or
                                   (d.get("series") and x.get("series") and spos(x) == spos(d)))), None)
        nd = newer()
        if not nd and d.get("special"):  # ensure_special_days writes these, 3 versions at most
            if len([x for x in state["drafts"] if x.get("special") == d["special"]]) < 3:
                continue
        elif not nd:
            d["replace_tries"] = d.get("replace_tries", 0) + 1
            try:
                if d.get("series"):
                    nd = series_draft(cfg, state, pos=spos(d), slot=d.get("reserved_slot"))
                else:
                    sheet = {**next(t for t in cfg["topics"] if t["key"] == d["topic"]), "sheet": d["sheet"]} if d.get("sheet") else None
                    nd = new_draft(cfg, state, "" if sheet else d.get("topic") if d.get("reject_reason") or d.get("lane") else "", topic=sheet,
                                   slot=d.get("reserved_slot"), lane=d.get("lane"), visual="fresh:moving" if sheet else None)
            except writer.ClaudeUnavailable as e:  # the reject stands; tell him once why no new draft came
                d["replace_tries"] -= 1
                if not d.get("told_no_ai"):
                    d["told_no_ai"] = True
                    save_state(state)
                    telegram.send_text(AI_DOWN_TEXT[e.kind])
                raise
            except Exception:
                traceback.print_exc()
                if d["replace_tries"] < 3:
                    save_state(state)
                    raise  # step() tries again in 10 minutes
                telegram.send_text(f"⚠️ #{d['id']} ki jagah naya draft nahi ban paya. 'next draft' likho to dobara banaunga.")
        if nd:
            d["replaced_by"] = nd["id"]
            if state.get("today_draft") == d["id"]:
                state["today_draft"] = nd["id"]
        d.pop("being_replaced", None)
        save_state(state)


def ensure_daily_lanes(cfg, state):
    """The usual posts of a day next to the learning series, at the times day_plan gives: one per lane in cfg['daily_lanes']
    (IT leadership, IT news). Each lane gets one draft per day with its slot reserved; nothing posts unapproved."""
    from datetime import timedelta
    lanes = cfg.get("daily_lanes") or []
    if not lanes or state.get("paused"):
        return
    now = now_local(cfg)
    days = [now.date()] + ([now.date() + timedelta(days=1)] if now.hour >= 17 else [])
    for day in days:
        iso = day.isoformat()
        times = {name: t for t, kind, name in day_plan(cfg, day) if kind == "lane"}
        for lane in lanes:
            if lane["key"] not in times:  # not today, e.g. Sunday Fun only on Sunday (6)
                continue
            if lane.get("draft_from") and (day > now.date() or not past_time(cfg, lane["draft_from"])):
                continue  # news is written on the day itself, so it is still fresh when it posts
            have = [x for x in state["drafts"] if x.get("lane") == lane["key"] and x["status"] in ("pending", "approved", "posted")
                    and (x.get("scheduled_date") == iso or (x.get("reserved_slot") or [""])[0] == iso)]
            if have or state.setdefault("lane_done", {}).get(f"{iso}:{lane['key']}"):
                continue
            if writer.ai_blocked():
                return
            t = lane_slot(cfg, state, day, times[lane["key"]])
            state["lane_done"][f"{iso}:{lane['key']}"] = True  # once per day, even if he rejects it
            if t:
                make_lane_draft(cfg, state, lane, iso, t)
        state["lane_done"] = {k: v for k, v in state.get("lane_done", {}).items() if k[:10] >= (now.date() - timedelta(days=3)).isoformat()}
        save_state(state)


def sheet_data(cfg, state, tool, change_request=None, previous=None):
    """Text and commands of a cheat sheet. The first one of a tool can be finished by hand (assets/sheets); after a Reject he gets another."""
    mine = [x for x in state["drafts"] if x.get("sheet") == tool]
    ready = ROOT / "assets" / "sheets" / (re.sub(r"[^a-z0-9]+", "-", tool.lower()).strip("-") + ".json")
    if ready.exists() and not mine and not change_request:
        return json.loads(ready.read_text(encoding="utf-8"))
    if not change_request and mine and mine[-1]["status"] == "rejected":
        change_request, previous = mine[-1].get("reject_reason") or "he does not like it: another idea, another order, another text", mine[-1]["text"]
    before = [x["text"] + "\n" + json.dumps(x.get("sheet_pages") or "", ensure_ascii=False) for x in mine if x["status"] in ("posted", "approved")]
    return writer.checked_sheet(tool, now_local(cfg).date().isoformat(), before[-3:], change_request, previous)


def new_draft(cfg, state, topic_hint="", topic=None, slot=None, lane=None, note="", visual=None, special=None, ready=None):
    every = cfg.get("series_every", 0)
    state["draft_counter"] = state.get("draft_counter", 0) + 1
    if not topic_hint and every and state["draft_counter"] % every == 0:
        try:
            d = series_draft(cfg, state)
            if d:
                return d
        except Exception:
            traceback.print_exc()
    topic = topic or pick_topic(cfg, state)
    if topic_hint:
        named = [t for t in cfg["topics"] if t["key"] == topic_hint.strip().lower()]
        topic = dict(named[0]) if named else {**topic, "brief": f"{topic_hint} (user's request)"}
    recent, approved = build_context(state)
    openings = [d["text"].splitlines()[0][:140] for d in state["drafts"][-15:] if d.get("text")]
    approved = []  # old approved posts all had one shape; don't copy it
    fmt = next_format(state)
    vis = visual or next_visual(state)
    bp = fresh_content(state, "post", lock={"closing": "vote"} if vis == "poll" else None)
    if topic.get("sheet"):
        data = sheet_data(cfg, state, topic["sheet"])
    elif ready:  # finished text and image from the repo, already checked
        data = json.loads((ROOT / ready).read_text(encoding="utf-8"))
    else:
        data = writer.write_post(topic, recent, approved, now_local(cfg).date().isoformat(),
                                 recent_openings=openings, fmt=fmt, own_idea=topic_hint, visual=vis)
        recent_texts = [x["text"] for x in state["drafts"][-12:] if x.get("text")]
        try:  # tough editor: is this genuinely fresh compared with his recent posts? if not, rewrite once
            review = writer.editor_check(data["text"], recent_texts)
            if review["score"] < 8:
                data = writer.write_post(topic, recent, approved, now_local(cfg).date().isoformat(),
                                         change_request="Editor feedback (make it genuinely fresh): " + review["fix"],
                                         previous=data["text"], fmt=fmt, recent_openings=openings, own_idea=topic_hint,
                                         visual=vis)
        except Exception:
            traceback.print_exc()
        try:  # only strong posts reach him: a weak one is written again once and the better version is kept
            verdict = writer.winning_check(data["text"])
            if verdict["score"] < 8:
                again = writer.write_post(topic, recent, approved, now_local(cfg).date().isoformat(),
                                          change_request="A tough editor says what keeps this from winning; fix exactly this: "
                                          + verdict["fix"], previous=data["text"], fmt=fmt, recent_openings=openings,
                                          own_idea=topic_hint, visual=vis)
                if writer.winning_check(again["text"])["score"] >= verdict["score"]:
                    data = again
        except Exception:  # the check is a bonus: never lose a finished draft because of it
            traceback.print_exc()
        if too_similar(data, state):  # one retry with a stronger nudge
            fmt = next_format(state)
            data = writer.write_post(topic, recent + [data["subject"]], approved, now_local(cfg).date().isoformat(),
                                     recent_openings=openings + [data["text"].splitlines()[0][:140]], fmt=fmt, visual=vis)
        data = not_told_before(state, data, lambda wish: writer.write_post(
            topic, recent, approved, now_local(cfg).date().isoformat(), recent_openings=openings, own_idea=topic_hint, visual=vis,
            fmt=fmt, change_request=wish, previous=data["text"]))
    if not ready and not topic.get("sheet"):
        data["text"] = writer.choose_hashtags(data["text"], recent_tags(state))
    d = {"id": state["next_id"], "topic": topic["key"], "tag": topic["tag"], "status": "pending",
         "created": now_local(cfg).isoformat(timespec="minutes"), "scheduled_date": None, "feedback": [], **data,
         "format": fmt["name"], "image_style": fmt["image"],
         "blueprint": {k: v[0] for k, v in bp.items()} if bp else None}
    if bp:
        content.record(bp)
    if lane:
        d["lane"] = lane
    if special:
        d["special"] = special
    if slot:
        d["reserved_slot"] = list(slot)
    if isinstance(d.get("visual"), dict) and d["image_style"] == "none":
        d["image_style"] = "leader"
    state["next_id"] += 1
    render(cfg, d, state=state)
    state["drafts"].append(d)
    save_state(state)
    if slot:
        note = note + f"🗓️ {lane.replace('_', ' ').title() if lane else 'Post'} · approve karo to {nice_date(slot[0])} {slot[1]} ko jayega.\n\n"
    send_draft(d, note=note)
    return d


def change_series_draft(cfg, state, d, instructions):
    """'Change' on a series episode = rewrite the SAME episode (same day, same topic) with better content."""
    eps = series_episodes(cfg)
    pos = d["series"].get("pos", d["series"]["ep"] - 1)
    name, ep, total, topic, prev, nxt = eps[pos]
    d.setdefault("old_texts", []).append(d["text"])
    data = write_episode(cfg, state, pos, change_request=instructions or "make it better", current_text=d["text"],
                         day=d.get("scheduled_date") or (d.get("reserved_slot") or [None])[0])
    d.update(data)
    d["feedback"].append(instructions)
    if d["status"] == "approved" and d.get("scheduled_date"):
        d["reserved_slot"] = [d["scheduled_date"], d["scheduled_time"]]
    d["status"], d["scheduled_date"] = "pending", None
    render(cfg, d, state=state)
    save_state(state)
    slot = d.get("reserved_slot")
    send_draft(d, note=f"✏️ {name}, Day {ep} dobara likha (topic same: {topic.split(':')[0]})."
               + (f" Approve karo to {nice_date(slot[0])} {slot[1]} ko jayega." if slot else "") + "\n\n")
    writer.update_learnings(f"He asked to improve a learning-series episode ({name} Day {ep}): {instructions}")


def change_draft(cfg, state, d, instructions, new_format=False, quiet=False):
    fresh_content(state, new=False)  # same draft, same story: only the worn-phrase ban applies
    if d.get("series"):
        return change_series_draft(cfg, state, d, instructions)
    topic = (special_topic(d["special"]) if d.get("special") else None) or \
        next((t for t in cfg["topics"] if t["key"] == d["topic"]), cfg["topics"][0])
    recent, approved = build_context(state)
    fmt = next_format(state) if new_format else None
    vis = next_visual(state, "series" if d.get("series") else "post", exclude_id=d["id"],
                      pos=spos(d) if d.get("series") else None) if (new_format or state.get("force_visual") or d.get("visual")) else None
    if vis and fmt and fmt.get("image") == "none":
        fmt = None  # the new designs need an image
    openings = [x["text"].splitlines()[0][:140] for x in state["drafts"][-15:] if x.get("text") and x is not d]
    if d.get("sheet"):  # still a sheet on the same tool
        fmt, vis, new_format = None, "fresh:moving", False
        data = sheet_data(cfg, state, d["sheet"], instructions, d["text"] + "\n" + json.dumps(d.get("sheet_pages") or "", ensure_ascii=False))
    else:
        data = writer.write_post(topic, recent, [], now_local(cfg).date().isoformat(),
                                 change_request=instructions, previous=d["text"], fmt=fmt,
                                 recent_openings=openings if new_format else None, visual=vis)
    if not d.get("sheet") and writer.similarity(data["text"], d["text"]) > 0.6:  # came back nearly the same: force a real rewrite
        data = writer.write_post(topic, recent, [], now_local(cfg).date().isoformat(),
                                 change_request=instructions + " -- He says it keeps coming back the same. Write it "
                                 "fresh: new hook, new structure, new example, no reused sentences.",
                                 previous=d["text"], fmt=None, visual=vis)
    if new_format:
        try:
            recent_texts = [x["text"] for x in state["drafts"][-12:] if x.get("text") and x is not d]
            review = writer.editor_check(data["text"], recent_texts)
            if review["score"] < 8:
                data = writer.write_post(topic, recent, [], now_local(cfg).date().isoformat(),
                                         change_request="Editor feedback (make it genuinely fresh): " + review["fix"],
                                         previous=data["text"], fmt=fmt, recent_openings=openings, visual=vis)
        except Exception:
            traceback.print_exc()
    if vis and not isinstance(data.get("visual"), dict):
        d.pop("visual", None)  # never keep the old design when a new one was asked for
    d.update(data)
    if fmt:
        d["format"], d["image_style"] = fmt["name"], fmt["image"]
        d.pop("photo_seed", None)
    if vis and isinstance(data.get("visual"), dict):
        d["image_style"] = "leader" if d.get("image_style") == "none" else d.get("image_style", "leader")
    d["feedback"].append(instructions)
    if d["status"] == "approved" and d.get("scheduled_date"):
        d["reserved_slot"] = [d["scheduled_date"], d["scheduled_time"]]  # same day/time once he re-approves
    d["status"] = "pending"
    d["scheduled_date"] = None
    if d.get("reserved_slot") and d["reserved_slot"][0] == now_local(cfg).date().isoformat():
        state["today_draft"] = d["id"]
    render(cfg, d, state=state)
    save_state(state)
    if not quiet:
        send_draft(d, note="✏️ Updated as you asked.\n\n")
    writer.update_learnings(f"He asked to change a draft about '{d['subject']}': {instructions}")


def change_image(cfg, state, d, instructions):
    """New image design + headline; the post wording stays exactly the same."""
    cur = d.get("style", image.STYLES[0])
    d["style"] = image.STYLES[(image.STYLES.index(cur) + 1) % len(image.STYLES)] if cur in image.STYLES else image.STYLES[0]
    photos.feedback(state, d.get("photo"), "rejected")  # he didn't like this photo
    cur_style = d.get("image_style", "leader")
    d["image_style"] = IMAGE_STYLES[(IMAGE_STYLES.index(cur_style) + 1) % len(IMAGE_STYLES)] \
        if cur_style in IMAGE_STYLES else "quote"
    writer.update_learnings(f"He asked for a different photo/image on the post '{d['subject']}'. Old scene: "
                            f"{d.get('scene', '')}. His wish: {instructions or 'none'}")
    if cfg.get("photo_mode", "creator") == "ai":
        d.update(writer.new_image_text(d["text"], d["headline"], instructions))
    try:
        render(cfg, d, extra=instructions, state=state, new_photo=True)
    except Exception:
        traceback.print_exc()
        telegram.send_text(f"⚠️ #{d['id']} ka naya design abhi nahi ban paya, purana hi hai. Thodi der me 'Change photo' phir se dabao.")
        return
    save_state(state)
    if len(photos.headshots(cfg, state)) < 2:
        telegram.send_text("ℹ️ Aapki sirf 1 photo itni clear hai ki post me sharp dikhe, isliye design/colour badla hai. "
                           "2-3 aur clear close-up photos bhejo (chehra paas se, achhi light, plain background) — "
                           "phir 'change photo' pe photo bhi badlegi.")
    status = (f"approved for {nice_date(d['scheduled_date'])} {slot_of(cfg, d)[1]}" if d["status"] == "approved"
              else "waiting for approval")
    telegram.send_photo(ROOT / d["image"], f"🖼️ New image for #{d['id']} · {d['subject']} (post wording unchanged, {status})")


def queue_text(state):
    cfg = load_config()
    pend = drafts_with(state, "pending")
    sched = sorted(drafts_with(state, "approved"), key=lambda d: slot_of(cfg, d))
    lines = ["📋 Waiting for approval:"]
    lines += [f"  #{d['id']} {d['subject']}" for d in pend] or ["  (none)"]
    lines.append("📅 Scheduled:")
    lines += [f"  {nice_date(d['scheduled_date'])} {slot_of(cfg, d)[1]}: #{d['id']} {d['subject']}" for d in sched] or ["  (none)"]
    return "\n".join(lines)


def today_covered(cfg, state):
    today = now_local(cfg).date().isoformat()
    return any(d.get("scheduled_date") == today for d in drafts_with(state, "approved", "posted"))


def current_draft(cfg, state):
    """Today's post: the one approved for today, or the one he is being asked to approve for today."""
    today = now_local(cfg).date().isoformat()
    for d in drafts_with(state, "approved"):
        if d.get("scheduled_date") == today:
            return d
    cur = find_draft(state, state.get("today_draft") or -1)
    if cur and cur["status"] == "pending":
        return cur
    pend = drafts_with(state, "pending")
    reserved = [d for d in pend if (d.get("reserved_slot") or [""])[0] == today]
    return (reserved or pend or [None])[0]


def assign_slot(cfg, state, d):
    """Re-approved after a change -> keep its old slot. Nothing posted today yet -> today (a post every day)."""
    now = now_local(cfg)
    rs = d.pop("reserved_slot", None)
    taken = {slot_of(cfg, x) for x in drafts_with(state, "approved", "posted") if x.get("scheduled_date") and x is not d}
    if rs and tuple(rs) > (now.date().isoformat(), now.strftime("%H:%M")) and tuple(rs) not in taken:
        d["scheduled_date"], d["scheduled_time"] = rs
        return
    slot = next_free_slot(cfg, state)
    if not today_covered(cfg, state) and slot[0] != now.date().isoformat() and now.hour < 22:
        slot = (now.date().isoformat(), (now + __import__("datetime").timedelta(minutes=3)).strftime("%H:%M"))
    d["scheduled_date"], d["scheduled_time"] = slot


def reschedule_all(cfg, state):
    """Re-pack every approved (not yet posted) post into the earliest free slots, in the same order."""
    todo = sorted(drafts_with(state, "approved"), key=lambda d: slot_of(cfg, d) if d.get("scheduled_date") else ("9999", ""))
    for d in todo:
        d["scheduled_date"] = d["scheduled_time"] = None
    for d in todo:
        assign_slot(cfg, state, d)


BUSY = {"id": None}  # the draft that is being changed right now: must not be approved or posted halfway through


def handle_button(cfg, state, cb):
    act, _, sid = cb.get("data", "").partition(":")
    telegram.answer_button(cb["id"], {"approve": "✅ Approve mil gaya", "reject": "🗑️ Reject mil gaya", "post_now": "🚀 Post kar raha hoon",
                                      "edit": "✏️ Kya badalna hai, likh do", "image": "🖼️ Nayi photo bana raha hoon"}.get(act, "👍"))
    d = find_draft(state, int(sid)) if sid.isdigit() else None
    mid = (cb.get("message") or {}).get("message_id")
    if d and mid and mid not in (d.get("tg_cards") or []):
        d["tg_cards"] = [mid] + (d.get("tg_cards") or [])
        d.setdefault("tg_buttons", mid)
    if act == "status":
        return
    if d and d["id"] == BUSY["id"]:
        telegram.send_text(f"⏳ #{sid} abhi badal raha hoon. Naya card aate hi usi pe tap karo.")
        return
    if act == "edit":
        state["awaiting_edit"] = int(sid)
        save_state(state)
        telegram.send_text(f"✏️ Draft #{sid} me kya change karna hai? Bas likh do (e.g. 'thoda short karo, AWS example daalo').")
        return
    do_actions(cfg, state, [{"action": act, "ids": [int(sid)], "instructions": "", "count": 0, "days": 0,
                             "start_offset": 0}], "")


def last_posted_id(state):
    posted = drafts_with(state, "posted")
    return posted[-1]["id"] if posted else None


def save_stats(cfg, state, d, st):
    d["stats"] = {k: v for k, v in st.items() if v is not None and v >= 0}
    d["stats_at"] = now_local(cfg).isoformat(timespec="minutes")
    save_state(state)
    s = d["stats"]
    telegram.send_text(f"📊 Saved for #{d['id']} {d['subject']}: " + ", ".join(f"{k} {v}" for k, v in s.items()) +
                       "\nIsse seekh kar aage ke posts aur better banaunga.")
    writer.update_learnings(f"Performance of the post '{d['subject']}' (topic {d['topic']}, hook: "
                            f"'{d['text'].splitlines()[0][:120]}'): {s}. Compare with others and keep what works.")


PUBLIC_STATS = ROOT / "data" / "public_stats.json"


def post_numbers(d):
    """A post's numbers: what he or LinkedIn gave us, else its public likes and comments (views unknown)."""
    if d.get("stats"):
        return d["stats"]
    try:
        return json.loads(PUBLIC_STATS.read_text(encoding="utf-8"))["posts"].get(str(d["id"]))
    except (OSError, ValueError, KeyError):
        return None


def performance_summary(state):
    rows = []
    for d in drafts_with(state, "posted"):
        st = post_numbers(d)
        if st:
            rows.append((st.get("impressions", 0), st.get("reactions", 0), st.get("comments", 0), d))
    if not rows:
        return "(no data yet)"
    rows.sort(key=lambda r: (r[0], r[1] + 3 * r[2]), reverse=True)
    return "\n".join(f"- {d['topic']}: \"{d['text'].splitlines()[0][:110]}\" -> {i or 'unknown'} views, {r} reactions, {c} comments"
                     for i, r, c, d in rows[:8])


def collect_stats(cfg, state):
    """Read numbers of recent posts straight from LinkedIn (if the app has analytics permission)."""
    from datetime import datetime, timedelta
    now = now_local(cfg)
    blocked = state.get("stats_api_blocked_at")
    if blocked and now - datetime.fromisoformat(blocked) < timedelta(days=7):
        return
    last = state.get("stats_checked_at")
    if last and now - datetime.fromisoformat(last) < timedelta(hours=6):
        return
    state["stats_checked_at"] = now.isoformat(timespec="minutes")
    for d in drafts_with(state, "posted"):
        if not d.get("posted_urn") or not d.get("posted_at"):
            continue
        age = now - datetime.fromisoformat(d["posted_at"])
        if age < timedelta(hours=12) or age > timedelta(days=21):
            continue
        try:
            st = linkedin.post_stats(d["posted_urn"])
        except PermissionError:
            state["stats_api_blocked_at"] = now.isoformat(timespec="minutes")
            print("LinkedIn analytics API not allowed for this app; using Telegram screenshots instead.")
            break
        except Exception:
            traceback.print_exc()
            continue
        if st:
            d["stats"] = st
            d["stats_at"] = now.isoformat(timespec="minutes")
            d["stats_source"] = "linkedin"
    save_state(state)


def stats_rows(state):
    rows = []
    for d in drafts_with(state, "posted"):
        if post_numbers(d):
            rows.append(f"#{d['id']} topic={d['topic']} format={d.get('format', '?')} image={d.get('image_style', '?')} "
                        f"posted={d.get('posted_at', '?')} words={len(d['text'].split())} stats={post_numbers(d)}\n"
                        f"hook: {d['text'].splitlines()[0][:150]}\n"
                        f"hashtags: {' '.join(w for w in d['text'].split() if w.startswith('#'))}")
    return rows


def update_strategy(cfg, state):
    """When new numbers arrive, work out what's landing and steer the next drafts towards it."""
    rows = stats_rows(state)
    sig = len(rows), sum(len(str(post_numbers(d))) for d in drafts_with(state, "posted"))
    if len(rows) < 3 or state.get("strategy_sig") == list(sig):
        return
    try:
        st = writer.review_strategy(rows, [t["key"] for t in cfg["topics"]], [f["name"] for f in writer.FORMATS])
    except Exception:
        traceback.print_exc()
        return
    state["strategy"], state["strategy_sig"] = st, list(sig)
    save_state(state)
    telegram.send_text("📈 Aapke posts ke numbers dekhe. Kya chal raha hai:\n" + st["summary"] +
                       "\n\nAb se zyada: " + "; ".join(st["do_more"]) + "\nKam: " + "; ".join(st["do_less"]))


def performance_text(state):
    st = state.get("strategy")
    base = performance_summary(state)
    if st:
        base += ("\n\nSTRATEGY from real numbers (follow it):\nDo more: " + "; ".join(st["do_more"]) +
                 "\nDo less: " + "; ".join(st["do_less"]))
    return base


def linkedin_analysis(cfg, state):
    """On request: analysis of his recent LinkedIn posts made by the agent (saved to GitHub too)."""
    posted = [d for d in drafts_with(state, "posted") if d.get("posted_at")][-12:]
    if not posted:
        telegram.send_text("Abhi koi post publish nahi hua hai.")
        return
    telegram.send_text(f"🔍 Aapke last {len(posted)} LinkedIn posts ka analysis kar raha hoon...")
    rows = [f"#{d['id']} {d['posted_at']} topic={d['topic']} format={d.get('format', '?')} "
            f"image={d.get('image_style', '?')} stats={d.get('stats') or 'n/a'}\n{d['text'][:700]}" for d in posted]
    try:
        md = writer.linkedin_report(rows)
    except Exception as e:
        traceback.print_exc()
        telegram.send_text(f"⚠️ Analysis nahi ho paya: {e}")
        return
    today = now_local(cfg).date().isoformat()
    out = ROOT / "data" / "analysis" / f"linkedin-{today}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"# LinkedIn posts analysis {today}\n\n{md}\n")
    writer.update_learnings(f"Overall analysis of his LinkedIn posts: {md[:800]}")
    for i in range(0, len(md), 3800):
        telegram.send_text(("📊 Aapke LinkedIn posts ka analysis\n\n" if i == 0 else "") + md[i:i + 3800])
    telegram.send_text(f"(GitHub: data/analysis/{out.name})")


def nexttoppers_analysis(cfg, state, force=False):
    """Weekly (Mondays) or on request: public analysis of Next Toppers' YouTube/Instagram/Facebook."""
    now = now_local(cfg)
    today = now.date().isoformat()
    if not force and (now.weekday() != 0 or now.hour < 11 or state.get("nt_analysis_date") == today):
        return
    state["nt_analysis_date"] = today
    save_state(state)
    if force:
        telegram.send_text("🔎 Next Toppers ke YouTube, Instagram, Facebook ka analysis kar raha hoon (2-4 min)...")
    try:
        report, insights = writer.nexttoppers_report(today)
    except writer.ClaudeUnavailable:
        state.pop("nt_analysis_date", None)  # try again once Claude is back
        save_state(state)
        if force:
            raise
        return
    except Exception as e:
        traceback.print_exc()
        telegram.send_text(f"⚠️ Next Toppers analysis nahi ho paya: {e}")
        return
    out = ROOT / "data" / "analysis" / f"nexttoppers-{today}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"# Next Toppers analysis {today}\n\n{report}\n")
    state["nt_insights"] = insights
    save_state(state)
    for i in range(0, len(report), 3800):
        telegram.send_text(("📊 Next Toppers analysis\n\n" if i == 0 else "") + report[i:i + 3800])
    telegram.send_text(f"(GitHub: data/analysis/{out.name}. Next Toppers posts ab isi se seekh kar banenge.)")


def daily_learning(cfg, state):
    """Once a day: learn his style and wishes from what he wrote and decided."""
    today = now_local(cfg).date().isoformat()
    if state.get("learned_date") == today or not state.get("his_messages"):
        return
    state["learned_date"] = today
    dec = [f"{d['status']}: {d['subject']} ({d.get('format', '?')}, {d['topic']})" for d in state["drafts"][-25:]
           if d["status"] in ("approved", "posted", "rejected") and not d.get("withdrawn")]
    try:
        writer.update_learnings("Daily review. His recent Telegram messages (learn what he wants and how he talks; "
                                "his tone and wishes): " + " | ".join(state["his_messages"][-30:]) +
                                ". His recent decisions: " + "; ".join(dec))
    except Exception:
        traceback.print_exc()
    save_state(state)


def cleanup_old(cfg, state, days=7):
    """Keep the repo small: analysis files and images of posts older than 7 days are deleted."""
    from datetime import datetime, timedelta
    now = now_local(cfg)
    for d in drafts_with(state, "posted"):
        if not d.get("posted_at") or now - datetime.fromisoformat(d["posted_at"]) < timedelta(days=days):
            continue
        f = ROOT / "data" / "analysis" / f"post-{d['id']:03d}.md"
        if f.exists():
            f.unlink()
        for k in ("image", "media"):
            if d.get(k) and (ROOT / d[k]).exists():
                (ROOT / d[k]).unlink()
    from datetime import date as _date
    for f in list((ROOT / "data" / "analysis").glob("nexttoppers-*.md")) + \
            list((ROOT / "data" / "analysis").glob("linkedin-*.md")):
        try:
            if (now.date() - _date.fromisoformat(f.stem.split("-", 1)[1])).days >= days:
                f.unlink()
        except ValueError:
            pass
    for d in drafts_with(state, "rejected"):
        for k in ("image", "media"):
            if d.get(k) and (ROOT / d[k]).exists():
                (ROOT / d[k]).unlink()


def analyze_posts(cfg, state):
    """Analysis of every post (24h after posting, and again when its numbers arrive): saved in the GitHub repo
    under data/analysis/ and sent to him on Telegram."""
    from datetime import datetime, timedelta
    now = now_local(cfg)
    for d in drafts_with(state, "posted"):
        if not d.get("posted_at"):
            continue
        age = now - datetime.fromisoformat(d["posted_at"])
        stage = "stats" if d.get("stats") else ("first" if age > timedelta(hours=24) else None)
        if not stage or stage in d.get("analysis_done", []):
            continue
        if stage == "first" and age > timedelta(days=3):  # old posts from before this feature: skip
            d.setdefault("analysis_done", []).append("first")
            continue
        others = [f"{x['subject']}: {x.get('stats')}" for x in drafts_with(state, "posted") if x is not d][-8:]
        meta = (f"#{d['id']}, topic {d['topic']}, format {d.get('format', '?')}, image {d.get('image_style', '?')}, "
                f"posted {d['posted_at']}")
        try:
            md = writer.analyze_post(d["text"], meta, d.get("stats"), others)
        except Exception:
            traceback.print_exc()
            return
        link = f"https://www.linkedin.com/feed/update/{d['posted_urn']}/" if d.get("posted_urn") else ""
        out = ROOT / "data" / "analysis" / f"post-{d['id']:03d}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        prev = out.read_text() + "\n\n---\n\n" if out.exists() else ""
        out.write_text(prev + f"# #{d['id']} {d['subject']} ({'with numbers' if stage == 'stats' else 'day 1'})\n\n"
                       f"{link}\n\nAnalysed {now.isoformat(timespec='minutes')}. Stats: {d.get('stats') or 'n/a'}\n\n{md}\n")
        d.setdefault("analysis_done", []).append(stage)
        save_state(state)
        writer.update_learnings(f"Analysis of post '{d['subject']}': {md[:600]}")
        telegram.send_text(f"🔍 Post analysis #{d['id']} {d['subject']}\n\n{md[:3500]}\n\n"
                           f"(GitHub: data/analysis/{out.name})")
        return  # one per loop


def ask_for_stats(cfg, state):
    """Two days after a post goes live, ask him for its numbers (LinkedIn doesn't share them with this app)."""
    from datetime import datetime
    now = now_local(cfg)
    for d in drafts_with(state, "posted"):
        if d.get("stats") or d.get("stats_asked") or not d.get("posted_at") or \
                (d.get("posted_urn") and not state.get("stats_api_blocked_at")):
            continue
        if (now - datetime.fromisoformat(d["posted_at"])).total_seconds() > 48 * 3600:
            d["stats_asked"] = True
            save_state(state)
            telegram.send_text(f"📊 #{d['id']} \"{d['subject']}\" ko 2 din ho gaye. Agar 10 second ho to bas numbers likh do "
                               f"(screenshot zaroori nahi): 'stats {d['id']} 2500 views 40 likes 6 comments'. "
                               f"Ye optional hai; analysis main waise bhi deta rahunga.")


def simple_command(text, last):
    """Exact 'approve', 'approve 34', 'list' without Claude. Anything less clear returns [] (never guess an approval)."""
    import re as _re
    base = {"ids": [], "instructions": "", "count": 0, "days": 0, "start_offset": 0}
    t = text.strip().lower().rstrip(".!")
    if t in ("list", "pending"):
        return [{**base, "action": "list"}]
    m = _re.fullmatch(r"approved?\s*#?\s*(\d+)?", t)
    i = int(m.group(1)) if m and m.group(1) else (last if m else None)
    return [{**base, "action": "approve", "ids": [i]}] if i else []


AI_DOWN_TEXT = {
    "account": ("⚠️ Claude abhi mera token accept nahi kar raha (plan khatam, payment baaki, ya token purana). Isliye naye "
                "drafts aur text changes ruke hain.\n\n✅ Jo drafts ready hain unka Approve button chalega aur approved "
                "posts time pe jayenge.\n\n👉 Theek karne ke liye: claude.ai/settings/billing pe plan check karo, ya naya "
                "token banakar GitHub secret CLAUDE_CODE_OAUTH_TOKEN me daalo."),
    "limit": ("⏳ Claude ki usage limit abhi khatam ho gayi hai. Limit wapas aate hi main apne aap drafts banaunga. "
              "✅ Approve button aur approved posts chalte rahenge."),
}


def report_ai_status(cfg, state):
    """Tell him once a day that Claude is unavailable, and once when it works again."""
    kind = writer.ai_blocked()
    today = now_local(cfg).date().isoformat()
    if kind and state.get("ai_down_alert") != f"{today}:{kind}":
        state["ai_down_alert"] = f"{today}:{kind}"
        save_state(state)
        telegram.send_text(AI_DOWN_TEXT[kind])
    elif not kind and state.get("ai_down_alert") and writer.ai_works():
        state.pop("ai_down_alert")
        save_state(state)
        telegram.send_text("✅ Claude wapas chal raha hai. Naye drafts ab phir se aayenge.")


def handle_message(cfg, state, msg):
    caption = (msg.get("caption") or "").lower()
    if (msg.get("photo") or msg.get("document")) and any(w in caption for w in ("stat", "analytic", "views", "impression", "like")):
        import re as _re
        m = _re.search(r"\d+", caption)
        d = find_draft(state, int(m.group(0))) if m else find_draft(state, last_posted_id(state))
        shot = ROOT / "data" / "stats-shot.jpg"
        if d and telegram.download_photo(msg, shot):
            telegram.send_text("👀 Screenshot padh raha hoon...")
            save_stats(cfg, state, d, writer.read_stats(caption, str(shot)))
            shot.unlink(missing_ok=True)
        return
    saved = photos.add_photo(state, lambda path: telegram.download_photo(msg, path))
    if saved:
        save_state(state)
        telegram.send_text(f"✅ Photo saved ({len(photos.all_photos(cfg))} photos). Har naye post me inme se alag photo "
                           f"lekar professional photo banaunga.")
        return
    text = (msg.get("text") or msg.get("caption") or "").strip()
    if not text:
        telegram.send_text("🙏 Abhi main sirf text, photo aur buttons samajhta hoon. Jo chahiye wo likh kar bhejo.")
        return
    if text.lower() in ("/start", "/help", "help"):
        telegram.send_text(HELP)
        return
    telegram.log("sagar", text)
    if state.get("told_wait"):
        state.pop("told_wait")
    else:
        telegram.send_text("👍 Samajh raha hoon...")
    state["his_messages"] = (state.get("his_messages") or [])[-49:] + [text[:500]]
    if state.get("awaiting_edit"):
        i = state.pop("awaiting_edit")
        save_state(state)
        do_actions(cfg, state, [{"action": "change", "ids": [i], "instructions": text, "count": 0, "days": 0,
                                 "start_offset": 0}], text)
        return
    pend = drafts_with(state, "pending")
    sched = drafts_with(state, "approved")
    cur = current_draft(cfg, state)
    last = cur["id"] if cur else max((d["id"] for d in pend + sched), default=None)
    try:
        actions = writer.parse_command(text, pend, sched, last, plan_text(cfg, state))
    except writer.ClaudeUnavailable:
        actions = simple_command(text, last)  # approving must work even without Claude
        if not actions:
            raise
    d_, t_ = extract_when(cfg, text)
    for a in actions:  # safety net: if he clearly wrote a date/time, don't lose it
        if a["action"] == "approve" and (d_ or t_) and not (a.get("date") or "").strip():
            a["date"] = d_ or now_local(cfg).date().isoformat()
            a["time"] = a.get("time") or t_ or ""
        elif a["action"] == "approve" and t_ and not a.get("time"):
            a["time"] = t_
        elif a["action"] == "list" and not a.get("date"):
            a["date"] = d_
    if not actions:
        telegram.send_text("🤔 Ye main samajh nahi paya. Thoda alag tarike se likho, jaise 'kal ke post dikhao', 'approve 78' ya "
                           "'78 chhota karo'. Saare commands ke liye 'help' likho.")
        return
    u = actions[0].get("_understood") if actions else ""
    if u and not any(a["action"] in ("chat", "help", "list") for a in actions):
        telegram.send_text(f"🧠 Samjha: {u}")
    do_actions(cfg, state, actions, text)


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                       "dec"], 1)}


def extract_when(cfg, text):
    """Pull a date and time out of messy Hinglish ('15 dec mrng 8am', 'kal subah 8 baje', 'aaj shaam 6')."""
    import re as _re
    from datetime import date, timedelta
    t = text.lower()
    today = now_local(cfg).date()
    day = None
    cands = []
    for m in _re.finditer(r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s*(jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\b", t):
        cands.append((int(m.group(1)), MONTHS[m.group(2)[:3]]))
    for m in _re.finditer(r"\b(jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\b\s*(\d{1,2})\b", t):
        cands.append((int(m.group(2)), MONTHS[m.group(1)[:3]]))
    for dd, mon in cands:
        try:
            c = date(today.year, mon, dd)
        except ValueError:
            continue
        if c < today - timedelta(days=60):
            c = date(today.year + 1, mon, dd)
        if c >= today:
            day = c
            break
    if day:
        pass
    elif _re.search(r"\b(kal|tomorrow|tmrw|tomorow|tommorow)\b", t):
        day = today + timedelta(days=1)
    elif _re.search(r"\b(aaj|today|abhi)\b", t):
        day = today
    hh = None
    m = _re.search(r"\b(\d{1,2})(?::|\.)?(\d{2})?\s*(am|pm|baje|bje|o'?clock)\b", t) or \
        _re.search(r"\b(\d{1,2}):(\d{2})\b()", t)
    if m:
        h, mi, suf = int(m.group(1)), int(m.group(2) or 0), m.group(3) or ""
        if suf == "pm" and h < 12:
            h += 12
        if suf == "am" and h == 12:
            h = 0
        if suf in ("baje", "bje", "") and h < 12:
            if _re.search(r"(shaam|sham|evening|raat|night|dopahar|afternoon)", t) or \
                    (h <= 7 and not _re.search(r"(subah|subha|morning|mrng|savere)", t)):
                h += 12
        if 0 <= h < 24 and 0 <= mi < 60:
            hh = f"{h:02d}:{mi:02d}"
    return (day.isoformat() if day else ""), (hh or "")


def closed_note(state, i):
    """Why a tap on draft i does nothing any more, and which draft to use instead. "" while it is still open."""
    d = find_draft(state, i)
    if not d:
        return f"#{i} nahi mila. 'list' bhejo to pending drafts dikhaunga."
    if d["status"] in ("posted", "renewed"):
        return f"✅ #{i} pehle hi LinkedIn pe post ho chuka hai."
    if d["status"] in ("pending", "approved"):
        return ""
    if d.get("withdrawn"):
        again = [x for x in state["drafts"] if x.get("series") and x["id"] > i and spos(x) == spos(d)
                 and x["status"] in ("pending", "approved", "posted")]
        return (f"↩️ #{i} (Day {d['series']['ep']}) maine wapas le liya tha, aapne reject nahi kiya. "
                + (f"Uska naya draft #{again[-1]['id']} hai, usi ko dekho." if again else
                   "Uska naya draft uski date se ek din pehle aayega."))
    new = find_draft(state, newest_id(state, i))
    if new is d and d.get("being_replaced"):
        return f"⏳ #{i} aapne reject kiya tha. Uska naya version abhi ban raha hai, 2-3 min me aayega."
    if not new or new is d or new["status"] == "rejected":
        return f"#{i} reject ho chuka hai. 'list' bhejo to pending drafts dikhaunga."
    now = {"pending": f"approval ka wait kar raha hai ('approve {new['id']}')", "approved": "approved hai", "posted": "post ho chuka hai"}
    return f"#{i} purana version hai. Uski jagah naya #{new['id']} hai, jo {now[new['status']]}."


def newest_id(state, i):
    d = find_draft(state, i)
    while d and d.get("replaced_by"):
        i = d["replaced_by"]
        d = find_draft(state, i)
    return i


@contextlib.contextmanager
def taps_served(cfg, state, busy=None):
    """Handle Approve / Post now taps while Claude writes something new. `busy`: the draft that is
    being changed, which must not be approved halfway through."""
    before = writer.WHILE_WAITING["fn"], BUSY["id"]
    writer.WHILE_WAITING["fn"], BUSY["id"] = (lambda: quick_taps(cfg, state)), busy
    try:
        yield
    finally:
        writer.WHILE_WAITING["fn"], BUSY["id"] = before


def do_actions(cfg, state, actions, text):
    for a in actions:
        act, ids, ins = a["action"], a["ids"], a["instructions"]
        if act == "approve":
            done = []
            for i in ids:
                d = find_draft(state, i)
                if d and d["status"] == "approved" and a.get("date"):
                    d["status"] = "pending"  # already approved, he wants a different date/time: move it
                if d and d["status"] == "pending":
                    d["status"] = "approved"
                    now_ = now_local(cfg)
                    if a.get("date") and (a["date"], a.get("time") or "23:59") < (now_.date().isoformat(), now_.strftime("%H:%M")):
                        a["date"] = ""  # a past date/time would post immediately: ignore it
                    if a.get("date"):  # "approve 3, 18 Dec ko post karo"
                        taken = {slot_of(cfg, x) for x in drafts_with(state, "approved", "posted") if x is not d
                                 and x.get("scheduled_date")}
                        for t in [a.get("time") or cfg["post_time"], cfg["post_time"], "10:00", "12:00", "18:00", "21:00"]:
                            if t and (a["date"], t) not in taken:
                                d["scheduled_date"], d["scheduled_time"] = a["date"], t
                                d["own_date"] = True  # he chose this date himself: never move it up
                                d.pop("reserved_slot", None)
                                break
                        else:
                            assign_slot(cfg, state, d)
                    else:
                        assign_slot(cfg, state, d)
                    sr = d.get("series")
                    label = f"{sr['name'].split(' from')[0]} Day {sr['ep']}" if sr else d["subject"]
                    done.append(f"#{d['id']} {label} → {nice_date(d['scheduled_date'])} {d['scheduled_time']}")
                    photos.feedback(state, d.get("photo"), "approved")
                    learn(state, f"He approved this post (good example of what he likes): {d['subject']}")
            if done and state.get("paused"):
                state["paused"] = False  # he paused "till I approve"; approving starts posting again
                done.append("▶️ Posting resumed.")
            notes = []
            for i in ids:  # explain clearly why something couldn't be approved
                d = find_draft(state, i)
                if not d or any(f"#{i} " in x for x in done):
                    continue
                if d["status"] == "approved":
                    notes.append(f"✅ #{i} pehle se scheduled hai: {nice_date(d['scheduled_date'])} {d['scheduled_time']}")
                else:
                    notes.append(closed_note(state, i))
                    nd = next((x for x in drafts_with(state, "pending") if x["id"] == newest_id(state, i)), None)
                    if nd and nd is not d:
                        send_draft(nd, note=f"👇 Ye #{i} ka naya version hai. ✅ Approve dabao.\n\n")
            msg = ("✅ Scheduled:\n" + "\n".join(done) if done else "") + ("\n\n" if done and notes else "") + "\n".join(notes)
            telegram.send_text(msg or "Koi pending draft nahi mila. 'list' bhejo.")
        elif act == "series":
            import re as _re
            eps = series_episodes(cfg)
            pos = series_next_pos(state)
            m = _re.search(r"\bday\s*(\d{1,2})\b", (text or "").lower())
            if m:  # "day 5 post do" -> that day of the current series
                cur = eps[min(pos, len(eps) - 1)][0]
                pos = next((i for i, e in enumerate(eps) if e[0] == cur and e[1] == int(m.group(1))), pos)
            if pos >= len(eps):
                telegram.send_text("🎓 Series complete!")
                continue
            ready = [d for d in state["drafts"] if d.get("series") and spos(d) == pos and d["status"] in ("pending", "approved")]
            if ready:
                d = ready[-1]
                status = (f"✅ Already approved for {nice_date(d['scheduled_date'])} {d['scheduled_time']}"
                          if d["status"] == "approved" else "Approve dabao to post hoga")
                send_draft(d, note=f"🎓 {eps[pos][0]}, Day {eps[pos][1]}. {status}\n\n")
            else:
                telegram.send_text(f"🎓 {eps[pos][0]}, Day {eps[pos][1]} likh raha hoon...")
                state["series_pos"] = max(state.get("series_pos", 0), pos + 1)
                series_draft(cfg, state, pos=pos)
        elif act == "style_example":
            f = ROOT / "data" / "my_posts.md"
            old = f.read_text() if f.exists() else "# His own past posts (style reference)\n"
            parts = old.split("\n\n=====\n\n")
            parts = parts[:1] + parts[1:][-9:] + [ins or text]
            f.write_text("\n\n=====\n\n".join(parts))
            writer.update_learnings("He shared one of his own old posts as a style reference: " + (ins or text)[:1200])
            telegram.send_text("📚 Aapka purana post save kar liya. Aapki style seekh kar aage likhunga. Aur bhejo to aur achha.")
        elif act == "my_analysis":
            linkedin_analysis(cfg, state)
        elif act == "nt_analysis":
            nexttoppers_analysis(cfg, state, force=True)
        elif act == "clear_analysis":
            import shutil
            shutil.rmtree(ROOT / "data" / "analysis", ignore_errors=True)
            telegram.send_text("🗑️ Saari post analysis GitHub se delete kar di. (Naye posts ki analysis aati rahegi, "
                               "aur 7 din se purani apne aap delete hoti hai.)")
        elif act == "pause":
            state["paused"] = True
            telegram.send_text("⏸️ Posting paused. Kuch bhi LinkedIn pe nahi jayega jab tak aap approve/'resume' nahi bolte.")
        elif act == "resume":
            state["paused"] = False
            telegram.send_text("▶️ Posting resumed. Approved posts apne time pe jayenge.")
        elif act == "post_now":
            for i in ids:
                d = find_draft(state, i)
                if closed_note(state, i):  # e.g. a second tap: never post it twice
                    telegram.send_text(closed_note(state, i))
                if d and d["status"] in ("pending", "approved"):
                    first = live_episodes(state)[0] if d.get("series") else d
                    if first is not d:  # posting a later day would drop the days before it
                        telegram.send_text(f"🎓 Pehle Day {first['series']['ep']} jayega (#{first['id']}), phir Day "
                                           f"{d['series']['ep']}. #{first['id']} pe 'Post now' dabao.")
                        continue
                    was_pending = d["status"] == "pending"
                    d["status"] = "approved"
                    now = now_local(cfg)
                    d["scheduled_date"], d["scheduled_time"] = now.date().isoformat(), now.strftime("%H:%M")
                    save_state(state)
                    telegram.send_text(f"🚀 #{i} abhi LinkedIn pe daal raha hoon...")
                    publish_due(cfg, state, only=d)
                    if was_pending:  # after posting, so that learning never delays the post
                        photos.feedback(state, d.get("photo"), "approved")
                        learn(state, f"He approved and posted immediately (strong example of what he likes): {d['subject']}")
        elif act == "stats":
            for i in ids or [last_posted_id(state)]:
                d = find_draft(state, i)
                if d and d["status"] == "posted":
                    save_stats(cfg, state, d, writer.read_stats(ins or text))
        elif act == "change":
            for i in ids:
                d = find_draft(state, i)
                if d and d["status"] in ("pending", "approved"):
                    telegram.send_text(f"✏️ Draft #{i} change kar raha hoon...")
                    with taps_served(cfg, state, busy=i):
                        change_draft(cfg, state, d, ins or text)
                else:
                    telegram.send_text(closed_note(state, i))
        elif act == "image":
            for i in ids:
                d = find_draft(state, i)
                if d and d["status"] in ("pending", "approved"):
                    with taps_served(cfg, state, busy=i):
                        change_image(cfg, state, d, ins)
                else:
                    telegram.send_text(closed_note(state, i))
        elif act == "reject":
            rejected = []
            for i in ids:
                d = find_draft(state, i)
                if closed_note(state, i):  # a second tap must not make a second new draft
                    telegram.send_text(closed_note(state, i))
                    continue
                if d["status"] == "approved" and d.get("scheduled_date"):  # the new version takes over its date
                    d["reserved_slot"] = [d["scheduled_date"], d.get("scheduled_time") or cfg["post_time"]]
                d["status"], d["scheduled_date"], d["being_replaced"] = "rejected", None, True
                d["reject_reason"] = ins
                photos.feedback(state, d.get("photo"), "rejected")
                learn(state, f"He rejected a post about '{d['subject']}'. Reason (if any): {ins or 'none given'}")
                save_state(state)
                rejected.append(i)
            if not rejected:
                continue
            telegram.send_text(f"🗑️ Rejected: {', '.join('#' + str(i) for i in rejected)}. Naya draft bana raha hoon...")
        elif act == "unschedule":
            for i in ids:
                d = find_draft(state, i)
                if d and d["status"] == "approved":
                    d["status"], d["scheduled_date"], d["scheduled_time"] = "pending", None, None
            telegram.send_text(queue_text(state))
        elif act == "new":
            n = max(1, min(a.get("count") or 1, 10))
            telegram.send_text(f"🧠 {n} naya draft bana raha hoon... (har ek ~1-2 min)")
            for _ in range(n):
                new_draft(cfg, state, ins)
        elif act == "schedule":
            count, days = max(1, min(a.get("count") or 1, 10)), max(1, min(a.get("days") or 1, 30))
            plan = plan_days(cfg, state, count, days, max(0, a.get("start_offset") or 0))
            reschedule_all(cfg, state)
            save_state(state)
            lines = [f"📅 Plan set: {count} post/day for {days} day(s)"]
            lines += [f"  {nice_date(day)}: {', '.join(t)}" for day, t in plan.items()]
            need = sum(len(t) for t in plan.values())
            have = len([d for d in drafts_with(state, "approved") if d["scheduled_date"] in plan])
            lines.append(f"\n✅ {have} approved posts fit in these slots.")
            missing = need - have - len(drafts_with(state, "pending"))
            if need > have:
                lines.append(f"👉 {need - have} more needed. Pending drafts approve karo"
                             + (f"; {missing} naye drafts bana raha hoon..." if missing > 0 else "."))
            telegram.send_text("\n".join(lines) + "\n\n" + queue_text(state))
            for _ in range(max(0, min(missing, 6))):
                new_draft(cfg, state)
        elif act == "list":
            day = a.get("date") or ""
            telegram.send_text(plan_text(cfg, state, day if len(day) == 10 and day >= "2026" else ""))
        elif act == "help":
            telegram.send_text(HELP)
        else:
            telegram.send_text(ins or HELP)
        save_state(state)


def quick_taps(cfg, state):
    """While a draft is being written: handle Approve / Post now taps and send posts that are due. Anything else
    (and whatever came after it) waits for process_telegram, so messages are still handled in order."""
    for upd in telegram.get_updates(state["telegram_offset"]):
        cb = upd.get("callback_query")
        if not cb or cb.get("data", "").partition(":")[0] not in ("approve", "post_now", "reject", "edit", "status"):
            msg = upd.get("message") or {}
            if msg.get("text") and str(msg["chat"]["id"]) == telegram.CHAT["id"] and state.get("told_wait") != upd["update_id"]:
                state["told_wait"] = upd["update_id"]
                telegram.send_text("👍 Message mil gaya. Abhi ek draft likh raha hoon, uske baad 2-3 minute me jawab deta hoon.")
            break
        handle_tap(cfg, state, upd)
    settle_new_looks(cfg, state)
    approval_notices(cfg, state)
    keep_series_in_order(cfg, state)
    publish_due(cfg, state)


def handle_tap(cfg, state, upd):
    state["telegram_offset"] = upd["update_id"] + 1
    save_state(state)
    cb = upd["callback_query"]
    if not telegram.CHAT["id"] or str(cb["from"]["id"]) != telegram.CHAT["id"]:
        return
    telegram.log("sagar", f"[tapped button] {cb.get('data')}")
    try:
        handle_button(cfg, state, cb)
    except writer.ClaudeUnavailable as e:
        telegram.send_text(AI_DOWN_TEXT[e.kind])
    except Exception as e:
        traceback.print_exc()
        telegram.send_text(f"⚠️ Error: {e}")
    refresh_cards(state)


def process_telegram(cfg, state):
    for upd in telegram.get_updates(state["telegram_offset"]):
        if upd["update_id"] < state["telegram_offset"]:
            continue  # already handled by quick_taps while an earlier one in this list was being worked on
        if upd.get("callback_query"):
            handle_tap(cfg, state, upd)
            continue
        state["telegram_offset"] = upd["update_id"] + 1
        save_state(state)
        msg = upd.get("message") or upd.get("edited_message")
        if not msg or msg["chat"].get("type") != "private":
            print("Ignored update:", [k for k in upd if k != "update_id"])
            continue
        if not telegram.CHAT["id"]:
            # First person to message the bot becomes its owner (that's you). Locked after that.
            telegram.CHAT["id"] = str(msg["chat"]["id"])
            state["telegram_chat_id"] = telegram.CHAT["id"]
            save_state(state)
            telegram.send_text("👋 Namaste! Main aapka LinkedIn agent hoon. Ab se sirf aapke messages sunuunga.\n"
                               "Apni professional photo bhejo, phir 3 drafts aa jayenge.\n\n" + HELP)
            continue
        if str(msg["chat"]["id"]) != telegram.CHAT["id"]:
            continue  # ignore anyone else who finds the bot
        try:
            handle_message(cfg, state, msg)
        except writer.ClaudeUnavailable as e:
            telegram.send_text(AI_DOWN_TEXT[e.kind])
        except Exception as e:  # keep going; tell the user
            traceback.print_exc()
            telegram.send_text(f"⚠️ Error: {e}")


def rewrite_requested(cfg, state):
    """Rewrite drafts listed in data/rewrite_request.json with a fresh angle and send them for approval again."""
    import json
    req = ROOT / "data" / "requests-v2.json"  # new name: older running versions never read (and eat) it
    if not req.exists():
        req = ROOT / "data" / "rewrite_request.json"
    if not req.exists():
        return
    items = json.loads(req.read_text())
    req.unlink()
    if isinstance(items, dict):
        if items.get("pause"):
            state["paused"] = True
            telegram.send_text("⏸️ Posting paused. Approve kiye bina kuch LinkedIn pe nahi jayega.")
        if items.get("nt_analysis"):
            nexttoppers_analysis(cfg, state, force=True)
        if "hold" in items:  # True: new drafts are made but not sent until checked (then 'resend_after')
            state["hold_sends"] = HOLD["on"] = bool(items["hold"])
        for i in items.get("delete_posted", []):  # he chose to remove a published post from LinkedIn
            d = find_draft(state, i)
            if d and d["status"] == "posted" and d.get("posted_urn"):
                try:
                    linkedin.delete_post(d["posted_urn"])
                    d["status"], d["deleted_urn"] = "deleted", d.pop("posted_urn")
                    save_state(state)
                    telegram.send_text(f"🗑️ #{d['id']} {d['subject']} LinkedIn se delete kar diya (aapke kehne par).")
                except Exception as e:
                    traceback.print_exc()
                    telegram.send_text(f"⚠️ #{i} delete nahi ho paya: {str(e)[:200]}")
        if items.get("renew_posted"):  # new pictures for published posts; each replaces the old one only after his approval
            state["renew_plan"] = state.get("renew_plan", []) + items["renew_posted"]
            save_state(state)
        for i in items.get("cancel", []):  # he cancelled it: never posts
            d = find_draft(state, i)
            if d and d["status"] in ("pending", "approved"):
                d["status"], d["scheduled_date"] = "rejected", None
                d.pop("reserved_slot", None)
                save_state(state)
        for it in items.get("lane_draft", []):  # make one lane's draft for a day right now
            lane = next((l for l in cfg.get("daily_lanes", []) if l["key"] == it["lane"]), None)
            if lane:
                make_lane_draft(cfg, state, lane, it["date"], it.get("time") or lane["time"], it.get("note", ""))
        for it in items.get("reserve", []):  # pending draft -> the slot it goes to once approved
            d = find_draft(state, it["id"])
            if d and d["status"] == "pending":
                d["reserved_slot"] = [it["date"], it["time"]]
                save_state(state)
        for it in items.get("approve_by_owner", []):  # only when he chose it himself (decision card / his message)
            do_actions(cfg, state, [{"action": "approve", "ids": [it["id"]], "instructions": "",
                                     "date": it.get("date", ""), "time": it.get("time", "")}], "")
        for _ in range(items.get("series", 0)):
            try:
                series_draft(cfg, state)
            except Exception:
                traceback.print_exc()
        for it in items.get("set_slot", []):
            d = find_draft(state, it["id"])
            if d and d["status"] == "approved":
                d["scheduled_date"], d["scheduled_time"] = it["date"], it["time"]
                telegram.send_text(f"📅 #{d['id']} {d['subject']} → {nice_date(it['date'])} {it['time']}")
        for i in items.get("polish", []):  # upgrade an existing draft's writing, same content and slot
            d = find_draft(state, i)
            if not d or d["status"] not in ("pending", "approved"):
                continue
            try:
                before = d["text"]
                after = writer.ensure_hashtags(writer.respectful(writer.polish(before)), d.get("topic", ""))
                (ROOT / "data" / "analysis").mkdir(parents=True, exist_ok=True)
                (ROOT / "data" / "analysis" / f"before-after-{d['id']:03d}.md").write_text(
                    f"# #{d['id']} before / after\n\n## Before\n\n{before}\n\n## After\n\n{after}\n")
                if d["status"] == "approved" and d.get("scheduled_date"):
                    d["reserved_slot"] = [d["scheduled_date"], d["scheduled_time"]]
                    d["scheduled_date"] = None
                d["text"], d["status"] = after, "pending"
                save_state(state)
                slot = d.get("reserved_slot")
                send_draft(d, note="✨ Upgraded writing (same topic, more human & premium). "
                           + (f"Approve karo to {nice_date(slot[0])} {slot[1]} ko hi jayega.\n\n" if slot else "\n\n"))
            except Exception:
                traceback.print_exc()
        for old_id, new_id in items.get("replaced", []):
            d = find_draft(state, old_id)
            if d:
                d["replaced_by"] = new_id
        for it in items.get("resend", []):
            d = find_draft(state, it["id"])
            if d and d["status"] == "pending":
                send_draft(d, note=it.get("note", ""))
        if items.get("withdraw_series_from") is not None:  # episode position; approved days before it stay
            withdraw_series(cfg, state, items["withdraw_series_from"])
        if items.get("answer"):  # a question he asked that the bot answered badly: answer it again, properly
            ok = [a for a in writer.parse_command(items["answer"], drafts_with(state, "pending"), drafts_with(state, "approved"),
                                                  None, plan_text(cfg, state)) if a["action"] in ("list", "chat")]
            if ok:
                telegram.send_text(f"💬 Aapne poocha tha: {items['answer']}")
                do_actions(cfg, state, ok[:1], items["answer"])
        for i in items.get("drop", []):  # duplicate drafts: remove quietly (no replacement)
            d = find_draft(state, i)
            if d and d["status"] == "pending":
                d["status"] = "rejected"
                save_state(state)
        for it in items.get("set_text", []):  # he picked a ready-made version: use it as is
            d = find_draft(state, it["id"]) if "id" in it else None
            if it.get("special"):  # the newest version for that day and slot, unless it is already on LinkedIn
                mine = [x for x in state["drafts"] if x.get("special") == it["special"]]
                d = mine[-1] if mine and not any(x["status"] == "posted" for x in mine) else None
                if d:
                    if d.get("scheduled_date"):
                        d["reserved_slot"] = [d["scheduled_date"], d.get("scheduled_time") or it["special"][11:]]
                    d.setdefault("reserved_slot", [it["special"][:10], it["special"][11:]])
                    d["status"], d["scheduled_date"] = "pending", None
            if d and d["status"] == "pending":
                d.setdefault("old_texts", []).append(d["text"])
                d["text"] = writer.ensure_hashtags(it["text"], d.get("topic", ""))
                for k in ("subject", "headline", "subline", "points", "visual", "sources"):
                    if k in it:
                        d[k] = it[k]
                if it.get("visual"):
                    d["image_style"] = "leader"
                d.pop("photo_seed", None)
                render(cfg, d, state=state)
                save_state(state)
                if it.get("quiet"):
                    continue
                if it.get("note"):
                    send_draft(d, note=it["note"], force=True)
                    continue
                slot = d.get("reserved_slot")
                send_draft(d, note="✅ Aapka chuna hua version. " + (f"Approve dabao, {nice_date(slot[0])} {slot[1]} ko "
                                                                      "jayega.\n\n" if slot else "\n\n"))
        for it in items.get("new_look", []):  # new picture and hashtags, or with "text" a better version; he approves it again
            d = find_draft(state, it["id"])
            if not d or d["status"] not in ("pending", "approved"):
                continue
            before = {k: d.get(k) for k in ("text", "visual", "image", "media", "image_style", "subject", "headline", "sources", "viral_tip")}
            # no_fallback: the approved version has a wrong fact, so it must not go out by itself
            keep = keep_approved_version(d) if d["status"] == "approved" and d.get("scheduled_date") and not it.get("no_fallback") else None
            try:
                for k in ("text", "subject", "headline", "sources", "viral_tip"):
                    d[k] = it.get(k) or d.get(k)
                if it.get("text"):  # what was said about the old version no longer holds
                    for k in ("lesson", "lesson_note", "repeat_note", "design_note"):
                        d.pop(k, None)
                if it.get("hashtags"):
                    lines = d["text"].rstrip().split("\n")
                    if all(w.startswith("#") for w in lines[-1].split()):
                        lines = lines[:-1]
                    d["text"] = "\n".join(lines).rstrip() + "\n\n" + it["hashtags"]
                if it.get("visual"):
                    d["visual"], d["image_style"] = it["visual"], "leader"
                    if it["visual"].get("type") == "look" or any(it["visual"].get(k) for k in ("html", "file", "film")):  # a failed drawing must never replace his approved picture
                        visuals.render_visual(ROOT / "data" / "images" / "check.jpg", it["visual"], cfg["name"], NO_TITLE, None)
                        for f in ("check.jpg", "check.gif", "check.mp4"):
                            (ROOT / "data" / "images" / f).unlink(missing_ok=True)
                render(cfg, d, state=state)
            except Exception:
                traceback.print_exc()
                d.update(before)
                if keep:
                    d["image"], d["media"] = keep["image"], keep["media"]
                continue
            if not it.get("visual") and not it.get("hashtags"):  # same picture, only his job title is gone: stays approved
                for k in ("image", "media"):
                    if keep and keep[k]:
                        (ROOT / keep[k]).unlink(missing_ok=True)
                save_state(state)
                continue
            if d["status"] == "approved":
                if d.get("scheduled_date"):
                    d["reserved_slot"] = [d["scheduled_date"], d.get("scheduled_time") or cfg["post_time"]]
                d["status"], d["scheduled_date"] = "pending", None
            if keep:
                d["approved_version"] = keep
            save_state(state)
            send_draft(d, note=it.get("note", ""), force=True)
        for i in items.get("unschedule", []):  # back to pending, slot kept, nothing posts until he approves
            d = find_draft(state, i)
            if d and d["status"] == "approved":
                if d.get("scheduled_date"):
                    d["reserved_slot"] = [d["scheduled_date"], d.get("scheduled_time") or cfg["post_time"]]
                d["status"], d["scheduled_date"] = "pending", None
                save_state(state)
        for it in items.get("resend_after", []):  # after set_text above, so he sees the final version
            d = find_draft(state, it["id"])
            if d and d["status"] == "pending":
                send_draft(d, note=it.get("note", ""), force=True)
        for it in items.get("change", []):
            d = find_draft(state, it["id"])
            if d and d["status"] in ("pending", "approved"):
                try:
                    if it.get("visual"):
                        state["force_visual"] = it["visual"]
                    change_draft(cfg, state, d, it["instructions"], quiet=bool(it.get("quiet")))
                    if it.get("send_note"):  # send the finished version (after the change, not before)
                        send_draft(d, note=it["send_note"], force=True)
                except Exception:
                    traceback.print_exc()
        items = items.get("rewrite", [])
    save_state(state)
    if len(items) > 1:
        telegram.send_text(f"✍️ {len(items)} drafts naye formats aur naye image designs ke saath dobara likh raha hoon (aapka apna experience, "
                           "koi lecture/lesson nahi, no marketing). Har draft approval ke liye aayega; approve kiye bina kuch post nahi hoga.")
    for it in items:
        d = find_draft(state, it["id"])
        if d and d["status"] in ("approved", "pending"):
            try:
                change_draft(cfg, state, d, it["instructions"], new_format=True)
            except Exception as e:
                traceback.print_exc()
                telegram.send_text(f"⚠️ Rewrite #{it['id']} failed: {e}")


def replace_posted(cfg, state):
    """Delete + repost published posts listed in state['repost_queue'] with the new image (only when he asked)."""
    req = ROOT / "data" / "repost_request.json"
    if req.exists():  # request file written outside the bot (e.g. from the setup chat)
        import json
        state["repost_queue"] = (state.get("repost_queue") or []) + json.loads(req.read_text())
        req.unlink()
        save_state(state)
    queue = state.get("repost_queue") or []
    while queue:
        i = queue[0]
        d = find_draft(state, i)
        if d and d["status"] == "posted" and d.get("posted_urn"):
            try:
                d.pop("photo_seed", None)
                render(cfg, d, state=state)
                d["text"] = writer.with_company_tag(d["text"])
                linkedin.delete_post(d["posted_urn"])
                urn = linkedin.create_post(d["text"], post_file(d), f"{cfg['name']} - {d['subject']}",
                                           doc_title=(d.get("visual") or {}).get("title") or d.get("headline"))
                d["old_urns"] = d.get("old_urns", []) + [d["posted_urn"]]
                d["posted_urn"], d["posted_at"] = urn, now_local(cfg).isoformat(timespec="minutes")
                telegram.send_text(f"♻️ Reposted #{i} {d['subject']} with the new image:\n"
                                   f"https://www.linkedin.com/feed/update/{urn}/")
            except Exception as e:
                traceback.print_exc()
                telegram.send_text(f"⚠️ Repost #{i} failed: {e}")
        queue.pop(0)
        state["repost_queue"] = queue
        save_state(state)


def post_file(d):
    """What goes on LinkedIn: the carousel PDF / animated GIF when there is one, else the still image."""
    for k in ("media", "image"):
        if d.get(k) and (ROOT / d[k]).exists():
            return ROOT / d[k]
    return None


def publish_due(cfg, state, only=None):
    if state.get("paused") and not only:  # he paused posting; only an explicit "post now" goes out
        return
    now = now_local(cfg)
    key = (now.date().isoformat(), now.strftime("%H:%M"))
    due = [only] if only else sorted(
        (d for d in drafts_with(state, "approved") if d.get("scheduled_date") and slot_of(cfg, d) <= key
         and d["id"] != BUSY["id"]),
        key=lambda d: slot_of(cfg, d))
    for d in due[:1]:  # one post per run; the next one goes a few seconds later
        try:
            d["text"] = writer.with_company_tag(d["text"])  # also on posts approved before this rule
            v = d.get("visual") or {}
            poll = v if v.get("type") == "poll" and v.get("question") and len(v.get("options") or []) >= 2 else None
            try:
                urn = linkedin.create_post(d["text"], post_file(d), f"{cfg['name']} - {d['subject']}",
                                           doc_title=v.get("title") or d.get("headline"), poll=poll)
            except RuntimeError as e:
                if not poll or isinstance(e, linkedin.Duplicate):
                    raise
                print("Poll post refused, posting with the poll card image instead:", e)
                urn = linkedin.create_post(d["text"], post_file(d), f"{cfg['name']} - {d['subject']}")
            d["status"], d["posted_urn"] = "posted", urn
            d["posted_at"] = now.isoformat(timespec="minutes")
            if d.get("series"):
                retire_episode_copies(state, d)
            save_state(state)
            git_save()  # at once: a run that dies later must not forget this and post it again
            link = f"https://www.linkedin.com/feed/update/{urn}/" if urn else ""
            telegram.send_text(f"🚀 Posted on LinkedIn: #{d['id']} {d['subject']}\n{link}")
        except linkedin.Duplicate:  # trying again can't help; an old version of this post stays online untouched
            traceback.print_exc()
            d["status"], d["scheduled_date"] = "pending", None
            save_state(state)
            telegram.send_text(f"⚠️ #{d['id']} LinkedIn ne nahi liya: ye text pehle se aapki profile pe hai. Kuch delete nahi hua. "
                               f"'change {d['id']} pehli line badlo' likho, phir Approve karo.")
        except linkedin.MaybePosted:
            traceback.print_exc()
            d["status"], d["scheduled_date"] = "pending", None
            save_state(state)
            telegram.send_text(f"⚠️ #{d['id']} post karte waqt internet toot gaya, isliye pakka nahi ki post hua ya nahi. LinkedIn "
                               f"profile dekho: agar post wahan nahi hai to 'Post now' dabao. Main khud dobara nahi "
                               f"daalunga, taaki do baar na jaye.")
        except Exception as e:
            traceback.print_exc()
            d["scheduled_time"] = (now + __import__("datetime").timedelta(minutes=30)).strftime("%H:%M")  # retry later
            save_state(state)
            telegram.send_text(f"⚠️ LinkedIn post #{d['id']} failed: {e}\nToken expire ho gaya ho to naya token secret me daalo. "
                               f"30 min baad dobara try karunga.")


REMIND_HOURS = [19]  # the evening before; approval_notices covers the day itself


def approval_notices(cfg, state):
    """For every post: one notice an hour before its time if it isn't approved yet, and one if it did not go out."""
    from datetime import datetime, timedelta
    if state.get("paused"):
        return
    now = now_local(cfg)
    for d in drafts_with(state, "pending"):
        slot = d.get("reserved_slot")
        if not slot or not slot[0] or d["id"] == BUSY["id"]:
            continue
        key = f"{slot[0]}T{slot[1]}"
        at = datetime.fromisoformat(key).replace(tzinfo=now.tzinfo)
        name = post_label(d)
        if at <= now < at + timedelta(hours=12):
            if d.get("skip_told") == key or d.get("created", "")[:16] >= key:
                continue
            d["skip_told"] = key
            save_state(state)
            later = "agle din isi time" if d.get("series") else "agle khaali time pe"
            send_draft(d, note=f"⏭️ Ye post {slot[1]} baje nahi gaya, kyunki approve nahi hua tha: {name}\n"
                               f"✅ Approve = {later} jayega. 🚀 Post now = abhi jayega.\n\n")
        elif at - timedelta(hours=1) <= now < at and d.get("warned") != key:
            d["warned"] = key
            save_state(state)
            if d.get("created", "")[:16] < (at - timedelta(hours=2)).isoformat()[:16]:  # else its card has only just arrived
                items = coming_plan(cfg, state).get(slot[0]) or []
                send_draft(d, note=f"⏰ Aaj {day_line(slot[0], items)}\n{slot[1]} baje jana hai aur abhi approve nahi hua: {name}\n"
                                   + ("Naya design approve nahi kiya to pehle wala approved version jayega.\n\n"
                                      if d.get("approved_version") else "Approve nahi kiya to ye post nahi jayega.\n\n"))


def remind(cfg, state):
    """Every evening: tomorrow's posts that he hasn't approved yet."""
    now = now_local(cfg)
    today = now.date().isoformat()
    if state.get("paused"):
        return
    due = [h for h in REMIND_HOURS if now.hour >= h]
    if not due:
        return
    sent = state.setdefault("reminders", {}).get(today, [])
    if due[-1] in sent:
        return
    state["reminders"] = {today: sent + [due[-1]]}
    # every daily slot (leadership, series, news) whose draft is still waiting gets re-sent until he approves it
    tomorrow = (now.date() + __import__("datetime").timedelta(days=1)).isoformat()
    waiting = [x for x in drafts_with(state, "pending") if (x.get("reserved_slot") or [""])[0] and
               (x.get("reserved_slot") or [""])[0] <= tomorrow]
    fresh = (now - __import__("datetime").timedelta(hours=2)).isoformat()[:16]
    items = coming_plan(cfg, state).get(tomorrow) or []
    if waiting:
        telegram.send_text(f"⏰ Kal {day_line(tomorrow, items)}")
        save_state(state)
        # the learning series first: he wants to be asked the day before each episode
        for x in sorted(waiting, key=lambda x: (not x.get("series"), tuple(x["reserved_slot"])))[:5]:
            if x.get("created", "")[:16] > fresh:
                continue  # its card has only just arrived
            sr = x.get("series")
            when = "kal" if x["reserved_slot"][0] == tomorrow else "aaj"
            what = f"🎓 Learning series Day {sr['ep']} {when} {x['reserved_slot'][1]} baje jana hai, abhi approve nahi hua" if sr \
                else "ye draft abhi approve nahi hua"
            if x.get("approved_version"):
                what = "naya design approve karna baaki hai, warna pehle wala approved version jayega"
            send_draft(x, note=f"⏰ Reminder: {what} "
                               f"({nice_date(x['reserved_slot'][0])} {x['reserved_slot'][1]} slot). "
                               "✅ Approve = post hoga, ✏️ Change = isi ko better, ❌ Reject = naya draft.\n\n")
        return
    if today_covered(cfg, state):
        save_state(state)
        return
    d = current_draft(cfg, state)
    if not d or (d["status"] == "pending" and (d.get("reserved_slot") or [today])[0] > today):  # that one has its own later day
        save_state(state)
        return  # new drafts get made by the run loop; next reminder will show one
    state["today_draft"] = d["id"]
    save_state(state)
    n = len(state["reminders"][today])
    head = ("⏰ Aaj ka LinkedIn post abhi approve nahi hua. Ye aaj ke liye ready hai 👇\n"
            "✅ Approve = aaj post hoga. ✏️ Edit text = isi draft ko better bana dunga (agle din ka nahi).\n\n")
    if n > 1:
        head = f"⏰ Reminder {n}: aaj ka post abhi bhi approval ka wait kar raha hai 👇\n\n"
    send_draft(d, note=head)


def run():
    missing = [k for k in ("TELEGRAM_BOT_TOKEN",) if not os.environ.get(k)]
    if not (os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY")):
        missing.append("CLAUDE_CODE_OAUTH_TOKEN")
    if missing:
        print("Setup not finished, skipping run. Missing secrets:", ", ".join(missing))
        return
    cfg = load_config()
    writer.init(cfg)
    state = load_state()
    HOLD["on"] = bool(state.get("hold_sends"))
    telegram.CHAT["id"] = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or str(state.get("telegram_chat_id") or "")
    if telegram.CHAT["id"] and not state.get("leader_cards_v2"):
        # one-time: replace the wrong AI photos with your real photo on a professional background
        state["leader_cards_v2"] = True
        save_state(state)
        telegram.send_text("🔧 Naya premium post design aa gaya (sharp, clean, aapki clear photo ke saath). "
                           "Sab pending drafts nayi image ke saath bhej raha hoon...")
        for d in drafts_with(state, "pending", "approved"):
            d.pop("photo_seed", None)
            render(cfg, d, state=state)
            save_state(state)
            send_draft(d, note="🖼️ New post image (your real photo, wording same)\n\n"
                       + (f"✅ Already approved for {nice_date(d['scheduled_date'])} {slot_of(cfg, d)[1]}\n\n" if d["status"] == "approved" else ""))
    if not state.get("hashtags_v2"):  # he asked for more, global hashtags: top up open drafts (wording unchanged)
        state["hashtags_v2"] = True
        for d in drafts_with(state, "pending", "approved"):
            d["text"] = writer.ensure_hashtags(d["text"], d.get("topic", ""))
        save_state(state)
        telegram.send_text("#️⃣ Sab pending/approved drafts me ab 8+ hashtags hain (global + niche). Wording same hai.")
    step(collect_stats, cfg, state)
    step(update_strategy, cfg, state, needs_ai=True)
    cfg["_performance"] = performance_text(state)
    cfg["_nt_insights"] = state.get("nt_insights", "")
    writer.init(cfg)
    step(replace_posted, cfg, state)
    step(rewrite_requested, cfg, state)
    step(process_telegram, cfg, state)
    if not telegram.CHAT["id"]:
        print("Waiting for you to send 'hi' to the Telegram bot.")
        return
    step(settle_new_looks, cfg, state)  # first: a post with an approved version is neither skipped nor moved
    step(approval_notices, cfg, state)
    step(keep_series_in_order, cfg, state)
    step(publish_due, cfg, state)
    step(finish_renewals, cfg, state)
    step(send_renewals, cfg, state)
    step(remind, cfg, state)
    step(ask_for_stats, cfg, state)
    step(refresh_cards_step, cfg, state)
    step(clean_old_cards, cfg, state)
    step(daily_summary, cfg, state)
    for fn in (make_replacements, learn_waiting, analyze_posts, nexttoppers_analysis, ensure_special_days, ensure_trends, ensure_next_series, draft_series_ahead,
               ensure_daily_lanes, daily_learning):
        step(fn, cfg, state, needs_ai=True)
    step(cleanup_old, cfg, state)
    step(fill_buffer, cfg, state, needs_ai=True)
    step(report_ai_status, cfg, state)
    save_state(state)


def fill_buffer(cfg, state):
    while len(drafts_with(state, "pending")) < cfg.get("draft_buffer", 0):
        new_draft(cfg, state)


RETRY_AT = {}


def step(fn, cfg, state, needs_ai=False):
    """Run one part of the loop so that its failure can't stop the others (above all: publishing approved posts)."""
    import time
    if needs_ai and (writer.ai_blocked() or time.time() < RETRY_AT.get(fn.__name__, 0)):
        return
    # Only while the agent writes on its own: a draft he asked to change must not be approved halfway through
    writer.WHILE_WAITING["fn"] = (lambda: quick_taps(cfg, state)) if needs_ai else None
    try:
        fn(cfg, state)
    except writer.ClaudeUnavailable as e:
        print(f"{fn.__name__}: {e}")
    except Exception:
        traceback.print_exc()
        if needs_ai:  # don't spend his Claude usage on the same error every few seconds
            RETRY_AT[fn.__name__] = time.time() + 600
    finally:
        writer.WHILE_WAITING["fn"] = None


def git_save(msg="agent: update state [skip ci]"):
    """Commit + push state right away (used while listening), so nothing is lost between runs."""
    import subprocess
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    sh = lambda *c: subprocess.run(c, cwd=ROOT, capture_output=True, text=True)
    sh("git", "add", "-A", "data", "assets")
    if sh("git", "diff", "--cached", "--quiet").returncode == 0:
        return
    sh("git", "commit", "-m", msg)
    for _ in range(3):
        if sh("git", "push").returncode == 0:
            return
        sh("git", "pull", "--rebase", "-X", "ours")


def listen(minutes):
    """Stay online for `minutes`, answering Telegram within seconds (so 'post chahiye' works fast)."""
    import time
    end = time.time() + minutes * 60
    while True:
        try:
            run()
        except Exception:
            traceback.print_exc()
        git_save()
        if time.time() >= end:
            return
        try:  # answers a tap the moment it arrives instead of up to 10 seconds later
            state = load_state()
            busy = (state.get("card_sweep") or {"left": 1})["left"] > 0
            telegram.get_updates(state["telegram_offset"], wait=1 if busy else 10)
        except Exception:
            time.sleep(10)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "listen":
        listen(float(sys.argv[2]))
    elif len(sys.argv) > 1 and sys.argv[1] == "draft":
        cfg = load_config(); writer.init(cfg); st = load_state(); new_draft(cfg, st)
    else:
        run()
