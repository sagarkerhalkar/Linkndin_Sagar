"""Command cheat sheets: Claude writes the commands and draws a film for every sheet, a real problem solved with them. The last page, all commands
at one look, is set by code, so none is ever cut off, too small or lost. Its colours come from the film. (31 Dec 2026: no PDF, nobody reads it.)"""
import re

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
        out = []
        if len(data["groups"]) != 5 or any(len(g["commands"]) != 6 for g in data["groups"]):
            out.append("needed: exactly 5 groups with exactly 6 commands each")
        for g in data["groups"]:
            out += [f"command longer than 40 characters: {c['cmd']}" for c in g["commands"] if len(c["cmd"]) > 40]
            out += [f"meaning longer than 40 characters: {c['meaning']}" for c in g["commands"] if len(c["meaning"]) > 40]
            if len(g["title"]) > 20 or len(g["fact"]) > 64:
                out.append(f"group '{g['title']}': title at most 20 characters, fact at most 64")
        p = data["problem"]
        if not 6 <= len(p["steps"]) <= 8 or len(p["title"]) > 26 or len(p["rule"]) > 64:
            out.append("problem: 6 to 8 steps, title at most 26 characters, rule at most 64")
        out += [f"problem step too long (command 34, meaning 70 characters): {c['cmd']}" for c in p["steps"] if len(c["cmd"]) > 34 or len(c["meaning"]) > 70]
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


def whole(data, look, name, label):
    """-> source of the last page: every command at one look, to save."""
    dark, bright = look
    groups, p = data["groups"], data["problem"]
    css = (f".qbg{{inset:0;background:{dark}}}.qt{{left:44px;font-family:Poster;font-weight:900;line-height:1;color:#fff;white-space:nowrap}}"
           f".qc{{font-family:Mono;font-weight:700;line-height:1.2;color:{dark}}}.qm{{font-family:Sans;font-weight:600;line-height:1.2;color:{dark}cc}}"
           ".qf{left:44px;width:992px;top:1306px;display:flex;justify-content:space-between;font:700 28px/1 Sans;color:#fff}")
    out = f"<div class='a qbg'></div><div class='a qf'><span>{_esc(name)}</span><span>{_esc(label)}</span></div>"
    # the whole sheet: two columns, a heading takes one line and a bit
    out += (f"<div><div class='a qt' style='top:28px;font-size:{_px('Save this sheet', 92, 700, .47)}px;color:{bright}'>Save this sheet</div>"
            f"<div class='a' style='right:44px;top:62px;font:700 30px/1.2 Sans;color:#fff'>{len(commands(data))} commands</div>")
    cells = [(g["title"], TINTS[i % len(TINTS)], g["commands"]) for i, g in enumerate(groups)]
    cells = [cells[:3], cells[3:]] if len(cells) > 3 else [cells[:2], cells[2:]]
    for side, col in enumerate(cells):
        x, y = 40 + side * 506, 132
        for title, tint, rows in col:
            out += f"<div class='a' style='left:{x}px;top:{y}px;width:494px;height:{44 + 55 * len(rows)}px;border-radius:14px;background:#fff'></div><div class='a' style='left:{x}px;top:{y}px;width:494px;height:42px;border-radius:14px 14px 0 0;background:{tint};color:#14101f;font:800 27px/42px Sans;padding-left:18px'>{_esc(title)}</div>"
            for k, c in enumerate(rows):
                red = "color:#d3002f;" if c.get("danger") else ""
                out += (f"<div class='a qc' style='left:{x + 18}px;top:{y + 46 + k * 55}px;white-space:nowrap;font-size:{_px(c['cmd'], 25, 464, .6)}px;{red}'>{_esc(c['cmd'])}</div>"
                        f"<div class='a qm' style='left:{x + 18}px;top:{y + 74 + k * 55}px;white-space:nowrap;font-size:{_px(c['meaning'], 21, 464, .53)}px;{red}'>{_esc(c['meaning'])}</div>")
            y += 44 + 55 * len(rows) + 8
        if side:  # the free place: the problem as a short list
            h = 1280 - y
            line = min(56, (h - 56) // len(p["steps"]))
            out += (f"<div class='a' style='left:{x}px;top:{y}px;width:494px;height:{h}px;border-radius:14px;background:{bright};color:{dark}'><div style='font:800 27px/42px Sans;padding-left:18px'>{_esc(p['title'])}</div>"
                    + "".join(f"<div style='font:700 {_px(c['cmd'], 25, 410, .6)}px/{line}px Mono;padding-left:18px;white-space:nowrap'>{k + 1} {_esc(c['cmd'])}</div>" for k, c in enumerate(p["steps"])) + "</div>")
    return f"<style>{css}</style>{out}</div>"


def finish(d, drawn, name):
    """Visual of a sheet: the film Claude drew, then the whole sheet; without a film the sheet alone, with his photo."""
    data, tool = d["sheet_pages"], d["sheet"]
    look = colours((drawn or {}).get("page_colours"), tool)
    page = whole(data, look, name, re.sub(r"\s*\(.*\)", "", tool))
    if drawn:
        return {**drawn, "more": page}
    face = ("<div class='a' style='right:44px;top:20px;width:100px;height:100px;border-radius:50%;overflow:hidden;background:#fff'>"
            "<img src='{{headshot}}' style='position:absolute;width:150px;left:-25px;top:0'></div>")
    page = page.replace("right:44px;top:62px", "right:160px;top:62px").replace("top:28px;font-size:92px", "top:38px;font-size:76px")
    return {"type": "bespoke", "kind": "image", "family": "image", "title": d.get("headline") or tool, "html": page + face}
