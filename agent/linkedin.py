"""Posts text + image to your LinkedIn profile with the official API (scope: w_member_social)."""
import os
import time
from pathlib import Path

import requests

from .common import env

BASE = "https://api.linkedin.com/rest"


def _headers(json_body=True):
    h = {
        "Authorization": f"Bearer {env('LINKEDIN_ACCESS_TOKEN')}",
        "LinkedIn-Version": os.environ.get("LINKEDIN_VERSION", "202608"),
        "X-Restli-Protocol-Version": "2.0.0",
    }
    if json_body:
        h["Content-Type"] = "application/json"
    return h


def person_urn():
    urn = os.environ.get("LINKEDIN_PERSON_URN", "").strip()
    if urn:
        return urn
    r = requests.get("https://api.linkedin.com/v2/userinfo",
                     headers={"Authorization": f"Bearer {env('LINKEDIN_ACCESS_TOKEN')}"}, timeout=30)
    r.raise_for_status()
    return f"urn:li:person:{r.json()['sub']}"


def upload_image(owner, path):
    r = requests.post(f"{BASE}/images?action=initializeUpload", headers=_headers(),
                      json={"initializeUploadRequest": {"owner": owner}}, timeout=30)
    r.raise_for_status()
    value = r.json()["value"]
    with open(path, "rb") as f:
        up = requests.put(value["uploadUrl"], data=f.read(),
                          headers={"Authorization": f"Bearer {env('LINKEDIN_ACCESS_TOKEN')}"}, timeout=120)
    up.raise_for_status()
    return value["image"]


def upload_document(owner, path):
    """PDF carousel (LinkedIn shows each page as a swipeable slide)."""
    r = requests.post(f"{BASE}/documents?action=initializeUpload", headers=_headers(),
                      json={"initializeUploadRequest": {"owner": owner}}, timeout=30)
    r.raise_for_status()
    value = r.json()["value"]
    with open(path, "rb") as f:
        up = requests.put(value["uploadUrl"], data=f.read(),
                          headers={"Authorization": f"Bearer {env('LINKEDIN_ACCESS_TOKEN')}"}, timeout=180)
    up.raise_for_status()
    return value["document"]


def upload_video(owner, path, wait=240):
    """MP4 through the Videos API: parts of 4 MB, then LinkedIn needs a moment to prepare it."""
    from urllib.parse import quote
    data = open(path, "rb").read()
    r = requests.post(f"{BASE}/videos?action=initializeUpload", headers=_headers(), timeout=30,
                      json={"initializeUploadRequest": {"owner": owner, "fileSizeBytes": len(data), "uploadCaptions": False, "uploadThumbnail": False}})
    r.raise_for_status()
    value, parts = r.json()["value"], []
    for part in value["uploadInstructions"]:
        up = requests.put(part["uploadUrl"], data=data[part["firstByte"]:part["lastByte"] + 1],
                          headers={"Content-Type": "application/octet-stream"}, timeout=180)
        up.raise_for_status()
        parts.append(up.headers["etag"].strip('"'))
    r = requests.post(f"{BASE}/videos?action=finalizeUpload", headers=_headers(), timeout=60,
                      json={"finalizeUploadRequest": {"video": value["video"], "uploadToken": value.get("uploadToken", ""), "uploadedPartIds": parts}})
    r.raise_for_status()
    end = time.time() + wait
    while time.time() < end:
        r = requests.get(f"{BASE}/videos/{quote(value['video'], safe='')}", headers=_headers(json_body=False), timeout=30)
        status = r.json().get("status") if r.status_code < 400 else None
        if status == "AVAILABLE":
            return value["video"]
        if status == "PROCESSING_FAILED":
            raise RuntimeError("LinkedIn could not process the video: " + str(r.json().get("processingFailureReason"))[:200])
        time.sleep(5)
    raise RuntimeError("LinkedIn did not finish the video in time")


def _commentary(text):
    """Escape LinkedIn 'little text' markup characters, but keep #hashtags clickable."""
    out = []
    for i, ch in enumerate(text):
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if ch == "#" and (nxt.isalnum() or nxt == "_"):
            out.append(ch)
        elif ch in "\\|{}@[]()<>#*_~":
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


class MaybePosted(Exception):
    """The connection broke while publishing, so the post may or may not be live. Never retry this by itself."""


class Duplicate(RuntimeError):
    """LinkedIn refuses a text it already has from him. Sending the same text again can't help."""


def create_post(text, image_path, alt_text, doc_title=None, poll=None):
    """image_path may be a .jpg/.png, an animated .gif (Images API), an .mp4 (Videos API) or a .pdf carousel (Documents API)."""
    author = person_urn()
    if poll:  # native poll: no media allowed with it
        image_path = None
    is_doc = bool(image_path) and str(image_path).lower().endswith(".pdf")
    is_video = bool(image_path) and str(image_path).lower().endswith(".mp4")
    if is_video:
        try:
            image_urn = upload_video(author, image_path)
        except Exception as e:  # nothing is posted yet: the still with the whole lesson goes out instead, on time
            print("Video upload failed, posting the still picture:", type(e).__name__, str(getattr(getattr(e, "response", None), "text", "") or e)[:300])
            is_video, image_path = False, Path(image_path).with_suffix(".jpg")
            if not image_path.exists():
                raise
            image_urn = upload_image(author, image_path)
    elif is_doc:
        image_urn = upload_document(author, image_path)
    else:
        image_urn = upload_image(author, image_path) if image_path else None
    body = {
        "author": author,
        "commentary": _commentary(text),
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    if image_urn and (is_doc or is_video):
        body["content"] = {"media": {"title": (doc_title or alt_text)[:400], "id": image_urn}}
    elif image_urn:
        body["content"] = {"media": {"altText": alt_text[:4000], "id": image_urn}}
    if poll:
        opts = [o if isinstance(o, str) else o.get("text", "") for o in poll.get("options", [])]
        body["content"] = {"poll": {"question": poll["question"][:140],
                                    "options": [{"text": o[:30]} for o in opts if o][:4],
                                    "settings": {"duration": "THREE_DAYS"}}}
    try:
        r = requests.post(f"{BASE}/posts", headers=_headers(), json=body, timeout=60)
    except (requests.ConnectionError, requests.Timeout) as e:
        raise MaybePosted(str(e)) from e
    if r.status_code >= 400:
        if "duplicate" in r.text.lower():
            raise Duplicate(r.text[:300])
        raise RuntimeError(f"LinkedIn error {r.status_code}: {r.text[:500]}")
    return r.headers.get("x-restli-id", "")


def delete_post(urn):
    """Delete one of your posts (used only when you ask to replace a published post)."""
    from urllib.parse import quote
    r = requests.delete(f"{BASE}/posts/{quote(urn, safe='')}", headers=_headers(json_body=False), timeout=30)
    if r.status_code not in (200, 204, 404):
        raise RuntimeError(f"LinkedIn delete error {r.status_code}: {r.text[:300]}")


def post_stats(urn):
    """Try to read a post's numbers from LinkedIn (needs the r_member_postAnalytics permission).
    Returns a dict, or raises PermissionError if this app isn't allowed to read analytics."""
    from urllib.parse import quote
    kind = "share" if ":share:" in urn else "ugc"
    entity = f"({kind}:{quote(urn, safe='')})"
    out = {}
    for qt, key in (("IMPRESSION", "impressions"), ("REACTION", "reactions"), ("COMMENT", "comments"),
                    ("RESHARE", "reposts"), ("MEMBERS_REACHED", "reached")):
        r = requests.get(f"{BASE}/memberCreatorPostAnalytics?q=entity&entity={entity}&queryType={qt}"
                         f"&aggregation=TOTAL", headers=_headers(json_body=False), timeout=30)
        if r.status_code in (401, 403):
            raise PermissionError(r.text[:200])
        if r.status_code >= 400:
            continue
        els = r.json().get("elements") or []
        if els:
            out[key] = int(els[0].get("count", 0))
    return out
