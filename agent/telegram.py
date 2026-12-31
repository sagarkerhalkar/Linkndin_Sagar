"""Minimal Telegram Bot API client (no extra library needed)."""
import time

import requests

from .common import env

API = "https://api.telegram.org/bot{token}/{method}"


def _request(verb, url, **kw):
    """requests.get / post that rides out short network breaks and Telegram's "slow down" answers."""
    for wait in (2, 5, 10, None):
        try:
            for f in (kw.get("files") or {}).values():
                f.seek(0)  # send the whole file again, not just the rest
            r = getattr(requests, verb)(url, **kw)
        except (requests.ConnectionError, requests.Timeout):
            if wait is None:
                raise
        else:
            if wait is None or not (r.status_code == 429 or r.status_code >= 500):
                return r
            if r.status_code == 429:
                wait = min(int(r.headers.get("Retry-After") or wait), 60)
        time.sleep(wait)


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


def get_updates(offset, wait=0):
    """With `wait`, returns the moment something arrives, at the latest after that many seconds."""
    r = _request("get", _url("getUpdates"), params={"offset": offset, "timeout": wait}, timeout=30 + wait)
    r.raise_for_status()
    return r.json()["result"]


def _sent_id(r):
    r.raise_for_status()
    return r.json()["result"]["message_id"]


def try_call(method, **data):
    """One attempt, never raises: (ok, result or Telegram's reason, seconds to wait when it says "slow down")."""
    try:
        j = requests.post(_url(method), data={"chat_id": chat_id(), **data}, timeout=20).json()
    except (requests.RequestException, ValueError) as e:
        return False, type(e).__name__, 0  # the full text would contain the token
    return bool(j.get("ok")), j.get("result") if j.get("ok") else j.get("description", ""), \
        (j.get("parameters") or {}).get("retry_after", 0)


def keyboard(rows):
    import json
    return json.dumps({"inline_keyboard": [[{"text": l, "callback_data": c} for l, c in row] for row in rows]})


def set_buttons(message_id, rows):
    return try_call("editMessageReplyMarkup", message_id=message_id, reply_markup=keyboard(rows))


def delete(message_id):
    return try_call("deleteMessage", message_id=message_id)[0]


def send_text(text):
    log("bot", text)
    for i in range(0, len(text), 4000):  # Telegram limit is 4096 chars
        r = _request("post", _url("sendMessage"), data={"chat_id": chat_id(), "text": text[i:i + 4000],
                                                     "disable_web_page_preview": "true"}, timeout=30)
        mid = _sent_id(r)
    return mid


def send_photo(path, caption=""):
    log("bot", f"[photo {path}] {caption}")
    with open(path, "rb") as f:
        r = _request("post", _url("sendPhoto"), data={"chat_id": chat_id(), "caption": caption[:1000]},
                          files={"photo": f}, timeout=60)
    return _sent_id(r)


def send_file(path, caption=""):
    log("bot", f"[file {path}] {caption}")
    """Carousel PDF as a document, GIF as an animation, so he sees exactly what will be posted."""
    method, field = ("sendAnimation", "animation") if str(path).lower().endswith(".gif") else ("sendDocument", "document")
    more = {}
    if str(path).lower().endswith(".mp4"):
        method, field, more = "sendVideo", "video", {"supports_streaming": "true", "width": 1080, "height": 1350}
    with open(path, "rb") as f:
        r = _request("post", _url(method), data={"chat_id": chat_id(), "caption": caption[:1000], **more},
                          files={field: f}, timeout=120)
    return _sent_id(r)


def send_buttons(text, rows):
    log("bot", text)
    """rows = [[(label, callback_data), ...], ...] shown as tap buttons under the message."""
    parts = [text[i:i + 4000] for i in range(0, len(text), 4000)] or [""]
    for p in parts[:-1]:
        send_text(p)
    r = _request("post", _url("sendMessage"), data={"chat_id": chat_id(), "text": parts[-1],
                                                 "disable_web_page_preview": "true",
                                                 "reply_markup": keyboard(rows)}, timeout=30)
    return _sent_id(r)


def answer_button(callback_id, text=""):
    _request("post", _url("answerCallbackQuery"), data={"callback_query_id": callback_id, "text": text[:190]}, timeout=30)


def download_photo(message, out_path):
    """Save the largest version of a photo the user sent."""
    if message.get("photo"):
        file_id = message["photo"][-1]["file_id"]
    elif message.get("document", {}).get("mime_type", "").startswith("image/"):
        file_id = message["document"]["file_id"]
    else:
        return False
    info = _request("get", _url("getFile"), params={"file_id": file_id}, timeout=30).json()["result"]
    data = _request("get", f"https://api.telegram.org/file/bot{env('TELEGRAM_BOT_TOKEN')}/{info['file_path']}", timeout=60)
    data.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(data.content)
    return True
