"""Minimal Telegram Bot API client (no extra library needed)."""
import requests

from .common import env

API = "https://api.telegram.org/bot{token}/{method}"


def _url(method):
    return API.format(token=env("TELEGRAM_BOT_TOKEN"), method=method)


CHAT = {"id": ""}  # filled from TELEGRAM_CHAT_ID secret, or from the first person who messages the bot


def chat_id():
    if not CHAT["id"]:
        raise RuntimeError("Telegram chat not known yet: send 'hi' to your bot")
    return CHAT["id"]


def log(who, text):
    """Keep the last 120 Telegram lines (his messages, button taps, bot replies) in data/chatlog.json so the
    setup chat can read exactly what was said."""
    import json
    from datetime import datetime, timedelta, timezone
    from .common import ROOT
    p = ROOT / "data" / "chatlog.json"
    try:
        items = json.loads(p.read_text()) if p.exists() else []
    except Exception:
        items = []
    t = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %H:%M")
    items = (items + [{"t": t, "who": who, "text": str(text)[:1500]}])[-120:]
    p.write_text(json.dumps(items, ensure_ascii=False, indent=0))


def get_updates(offset):
    r = requests.get(_url("getUpdates"), params={"offset": offset, "timeout": 0}, timeout=30)
    r.raise_for_status()
    return r.json()["result"]


def send_text(text):
    log("bot", text)
    for i in range(0, len(text), 4000):  # Telegram limit is 4096 chars
        r = requests.post(_url("sendMessage"), data={"chat_id": chat_id(), "text": text[i:i + 4000],
                                                     "disable_web_page_preview": "true"}, timeout=30)
        r.raise_for_status()


def send_photo(path, caption=""):
    log("bot", f"[photo {path}] {caption}")
    with open(path, "rb") as f:
        r = requests.post(_url("sendPhoto"), data={"chat_id": chat_id(), "caption": caption[:1000]},
                          files={"photo": f}, timeout=60)
    r.raise_for_status()


def send_file(path, caption=""):
    log("bot", f"[file {path}] {caption}")
    """Carousel PDF as a document, GIF as an animation, so he sees exactly what will be posted."""
    method, field = ("sendAnimation", "animation") if str(path).lower().endswith(".gif") else ("sendDocument", "document")
    with open(path, "rb") as f:
        r = requests.post(_url(method), data={"chat_id": chat_id(), "caption": caption[:1000]},
                          files={field: f}, timeout=120)
    r.raise_for_status()


def send_buttons(text, rows):
    log("bot", text)
    """rows = [[(label, callback_data), ...], ...] shown as tap buttons under the message."""
    import json
    kb = {"inline_keyboard": [[{"text": l, "callback_data": c} for l, c in row] for row in rows]}
    parts = [text[i:i + 4000] for i in range(0, len(text), 4000)] or [""]
    for p in parts[:-1]:
        send_text(p)
    r = requests.post(_url("sendMessage"), data={"chat_id": chat_id(), "text": parts[-1],
                                                 "disable_web_page_preview": "true",
                                                 "reply_markup": json.dumps(kb)}, timeout=30)
    r.raise_for_status()


def answer_button(callback_id, text=""):
    requests.post(_url("answerCallbackQuery"), data={"callback_query_id": callback_id, "text": text[:190]}, timeout=30)


def download_photo(message, out_path):
    """Save the largest version of a photo the user sent."""
    if message.get("photo"):
        file_id = message["photo"][-1]["file_id"]
    elif message.get("document", {}).get("mime_type", "").startswith("image/"):
        file_id = message["document"]["file_id"]
    else:
        return False
    info = requests.get(_url("getFile"), params={"file_id": file_id}, timeout=30).json()["result"]
    data = requests.get(f"https://api.telegram.org/file/bot{env('TELEGRAM_BOT_TOKEN')}/{info['file_path']}", timeout=60)
    data.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(data.content)
    return True
