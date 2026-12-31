"""Command cheat sheets: the pages with the commands. Claude writes the content and draws a new cover for every sheet; these pages are set
by code, so 50 commands are never cut off, too small or lost. Colours come from the cover."""
import re

TOP, HIGH = 196, 912  # where the table starts on a page and how high it is
LOOKS = [("#2a1157", "#ffd400"), ("#06283d", "#5ee0c8"), ("#3b0a1e", "#ffb3c7"), ("#0b3322", "#c7f464"), ("#1b1b1f", "#ff9d5c"), ("#10204f", "#9cc9ff")]
TINTS = ["#5ee0c8", "#ffa7d1", "#9cc9ff", "#ffb86b", "#c7f464", "#d9c7ff"]


def _esc(text):
    """Text as text: a command with an address, name=value or {{...}} is no page code."""
    return "".join(f"&#{ord(c)};" if c in "<>&:={}'\"" else c for c in str(text))


def commands(data):
    return [c for g in data["groups"] for c in g["commands"]]


def problems(data):
    """What would not fit or is missing, as sentences for the writer."""
    try:
        out, n = [], len(commands(data))
        if not 30 <= n <= 60 or not 4 <= len(data["groups"]) <= 5:
            out.append(f"{n} commands in {len(data['groups'])} groups; needed are 30 to 60 in 4 or 5 groups")
        for g in data["groups"]:
            long = max(len(c["cmd"]) for c in g["commands"]) > 28
            if not 6 <= len(g["commands"]) <= (10 if long else 12):
                out.append(f"group '{g['title']}' has {len(g['commands'])} commands; 6 to 12, or at most 10 when one is longer than 28 characters")
            out += [f"too long: {c['cmd']}" for c in g["commands"] if len(c["cmd"]) > 50]
            out += [f"meaning longer than {55 if long else 32} characters: {c['meaning']}" for c in g["commands"] if len(c["meaning"]) > (55 if long else 32)]
            if len(g["title"]) > 20 or len(g["fact"]) > 170:
                out.append(f"group '{g['title']}': title at most 20 characters, fact at most 170")
        for c in data["problem"]["steps"]:
            if len(c["cmd"]) > 44 or len(c["meaning"]) > 66:
                out.append(f"problem step too long (command 44, meaning 66 characters): {c['cmd']}")
        if not 5 <= len(data["problem"]["steps"]) <= 7 or not 6 <= len(data["tricks"]["rows"]) <= 10 or len(data["quiz"]) != 5:
            out.append("needed: 5 to 7 problem steps, 6 to 10 tricks, exactly 5 quiz questions")
        out += [f"trick too long (28 and 32 characters): {c['cmd']}" for c in data["tricks"]["rows"] if len(c["cmd"]) > 28 or len(c["meaning"]) > 32]
        out += [f"quiz too long (54 characters): {x}" for q in data["quiz"] for x in (q["question"], q["answer"]) if len(x) > 54]
        if len(data["problem"]["title"]) > 24 or len(data["problem"]["rule"]) > 150 or len(data["tricks"]["fact"]) > 300 or len(data["exercise"]) > 210:
            out.append("at most: problem title 24, rule 150, fact of the tricks 300, exercise 210 characters")
        return out
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return [f"part missing or in the wrong form: {e!r}"]


def _light(colour):
    v = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v)
    return .2126 * r + .7152 * g + .0722 * b


def colours(wish, tool):
    """(dark ground, bright accent): the cover's own when they can be read, otherwise a pair of ours."""
    if isinstance(wish, (list, tuple)) and len(wish) >= 2 and all(re.fullmatch(r"#[0-9a-fA-F]{6}", str(x)) for x in wish[:2]):
        dark, bright = wish[:2]
        if 1.05 / (_light(dark) + .05) >= 9 and (_light(bright) + .05) / (_light(dark) + .05) >= 6:
            return dark, bright
    return LOOKS[sum(map(ord, tool)) % len(LOOKS)]


def _px(text, most, width, per):
    return max(20, min(most, int(width / (max(len(text), 1) * per))))


def _box(top, high, ground, ink, label, text):
    size = next((s for s in (36, 34, 32, 30, 28, 26, 24) if -(-len(label + text) * s * .54 // 930) * s * 1.3 <= high - 36), 24)
    return (f"<div class='a qbox' style='top:{top}px;height:{high}px;background:{ground};color:{ink};font-size:{size}px'><div><b>{label}</b> "
            + re.sub(r"\S+ -\S+", lambda m: f"<span style='white-space:nowrap'>{m.group(0)}</span>", _esc(text)) + "</div></div>")


def _table(rows, top, high, dark):
    step, stacked = high // len(rows), max(len(r["cmd"]) for r in rows) > 28
    out = f"<div class='a qtab' style='top:{top}px;height:{step * len(rows)}px'></div>"
    for i, r in enumerate(rows):
        red = "color:#d3002f;" if r.get("danger") else ""
        cmd, mean = _esc(r["cmd"]), _esc(r["meaning"])
        line = f"border-top:2px solid {dark}22;" if i else ""
        if stacked:
            a, b = _px(r["cmd"], 30, 950, .6), _px(r["meaning"], 28, 950, .54)
            out += (f"<div class='a qrow' style='top:{top + i * step}px;height:{step}px;{line}flex-direction:column;align-items:flex-start;justify-content:center'>"
                    f"<div class='qc' style='font-size:{a}px;{red}'>{cmd}</div><div class='qm' style='font-size:{b}px;{red}'>{mean}</div></div>")
        else:
            a, b = _px(r["cmd"], 29, 476, .6), _px(r["meaning"], 28, 480, .52)
            out += (f"<div class='a qrow' style='top:{top + i * step}px;height:{step}px;{line}'><div class='qc' style='width:484px;font-size:{a}px;{red}'>{cmd}</div>"
                    f"<div class='qm' style='font-size:{b}px;{red}'>{mean}</div></div>")
    return out


def pages(data, look, name, label):
    """-> (css, [page]) for everything after the cover."""
    dark, bright = look
    css = (f".qbg{{inset:0;background:{dark}}}.qt{{left:40px;top:30px;font:900 104px/.95 Poster;color:#fff;white-space:nowrap}}"
           ".qs{left:40px;top:136px;font:700 32px/1.2 Sans;white-space:nowrap}.qtab{left:40px;width:1000px;border-radius:18px;background:#fff}"
           ".qrow{left:40px;width:1000px;box-sizing:border-box;padding:0 24px;display:flex;align-items:center;white-space:nowrap}"
           f".qc{{font-family:Mono;font-weight:700;line-height:1.25;color:{dark}}}.qm{{font-family:Sans;font-weight:600;line-height:1.25;color:{dark}cc}}"
           ".qbox{left:40px;width:1000px;border-radius:18px;padding:0 28px;box-sizing:border-box;display:flex;align-items:center;font-family:Sans;font-weight:600;line-height:1.3}"
           ".qbox b{font-weight:800}.qf{left:40px;width:1000px;top:1306px;display:flex;font:700 26px/1 Sans;color:#fff}.qf span{flex:1;white-space:nowrap}"
           ".qnum{left:58px;width:68px;height:68px;border-radius:50%;text-align:center;font:900 46px/68px Poster}")
    total = len(data["groups"]) + 4

    def page(n, title, sub, tint, body, ground=None):
        ink = f"color:{dark};" if ground else ""
        fit = f"font-size:{_px(title, 104, 1000, .47)}px;"
        return (f"<div class='a qbg' style='{f'background:{ground}' if ground else ''}'></div><div class='a qt' style='{fit}{ink}'>{_esc(title)}</div>"
                f"<div class='a qs' style='color:{dark if ground else tint};font-size:{_px(sub, 32, 1000, .55)}px'>{_esc(sub)}</div>{body}"
                f"<div class='a qf' style='{ink}'><span>{_esc(name)}</span><span style='text-align:center'>{_esc(label)}</span>"
                f"<span style='text-align:right'>{n}/{total}</span></div>")
    out = []
    for i, g in enumerate(data["groups"]):
        tint = TINTS[i % len(TINTS)]
        out.append(page(i + 2, g["title"], g.get("sub", ""), tint, _table(g["commands"], TOP, HIGH, dark) + _box(1126, 156, tint, "#14101f", "Did you know?", g["fact"])))
    p, body = data["problem"], ""
    step = 931 // len(p["steps"])
    for i, s in enumerate(p["steps"]):
        y = TOP + i * step
        body += (f"<div class='a qtab' style='top:{y}px;height:{step - 11}px'></div><div class='a qnum' style='top:{y + (step - 11 - 68) // 2}px;background:{bright};color:{dark}'>{i + 1}</div>"
                 f"<div class='a qrow' style='left:124px;width:916px;top:{y}px;height:{step - 11}px;flex-direction:column;align-items:flex-start;justify-content:center;gap:6px'>"
                 f"<div class='qc' style='font-size:{_px(s['cmd'], 31, 860, .6)}px'>{_esc(s['cmd'])}</div>"
                 f"<div class='qm' style='font-size:{_px(s['meaning'], 28, 866, .52)}px'>{_esc(s['meaning'])}</div></div>")
    n = len(out) + 2
    out.append(page(n, p["title"], p.get("sub", ""), bright, body + _box(1140, 140, bright, dark, "The rule:", p["rule"])))
    t = data["tricks"]
    out.append(page(n + 1, f"{len(t['rows'])} tricks", "Small things that make you fast", TINTS[0], _table(t["rows"], TOP, 820, dark) + _box(1040, 242, TINTS[0], "#14101f", "Interesting:", t["fact"])))
    body = ""
    for i, q in enumerate(data["quiz"]):
        y = 200 + i * 170
        body += (f"<div class='a qtab' style='top:{y}px;height:154px'></div><div class='a qrow' style='top:{y}px;height:154px;flex-direction:column;align-items:flex-start;justify-content:center;gap:14px'>"
                 f"<div class='qm' style='font-weight:800;color:{dark};font-size:{_px(q['question'], 33, 945, .54)}px'>{i + 1}. {_esc(q['question'])}</div>"
                 f"<div class='qc' style='color:#0a6b59;font-size:{_px(q['answer'], 31, 945, .6)}px'>{_esc(q['answer'])}</div></div>")
    out.append(page(n + 2, "Test yourself", "Cover the answers with your hand.", bright, body + _box(1068, 204, dark, "#fff", "Your 15 minutes today:", data["exercise"]), bright))
    return css, out


def cover(data, look, name, label):
    """Only when no new cover could be drawn: number, groups, his photo."""
    dark, bright = look
    chips = "".join(f"<span style='background:{TINTS[i % len(TINTS)]};color:#14101f;border-radius:14px;padding:18px 24px;font:800 32px/1.1 Sans'>{_esc(g['title'])}</span>"
                    for i, g in enumerate(data["groups"]))
    return (f"<div class='a qbg'></div><div class='a' style='left:40px;top:40px;width:1000px;font:900 {_px(label, 150, 1000, .47)}px/.95 Poster;color:#fff'>{_esc(label)}</div>"
            f"<div class='a' style='left:40px;top:230px;font:900 210px/.9 Poster;color:{bright}'>{len(commands(data))}</div>"
            f"<div class='a' style='left:40px;top:450px;width:600px;font:700 46px/1.25 Sans;color:#fff'>commands by task, a real problem, tricks and a test</div>"
            f"<div class='a' style='left:680px;top:240px;width:344px;height:480px;border-radius:28px;overflow:hidden;border:8px solid {bright}'>"
            "<img src='{{photo-029}}' style='position:absolute;width:960px;left:-323px;top:-256px'></div>"
            f"<div class='a' style='left:40px;top:830px;width:1000px;display:flex;flex-wrap:wrap;gap:18px'>{chips}</div>"
            f"<div class='a qf'><span>{_esc(name)}</span><span style='text-align:right'>Swipe</span></div>")


def finish(d, drawn, name):
    """Visual of the whole sheet: the drawn cover (or the plain one) and the command pages."""
    data, tool = d["sheet_pages"], d["sheet"]
    look, label = colours((drawn or {}).get("page_colours"), tool), d.get("headline") or tool
    css, rest = pages(data, look, name, re.sub(r"\s*\(.*\)", "", tool))
    more = f"<style>{css}</style>" + "<!--page-->".join(rest)
    v = {**(drawn or {"type": "bespoke", "title": label, "html": f"<style>{css}</style>" + cover(data, look, name, label)})}
    return {**v, "kind": "swipe", "family": "swipe", "more": more}
