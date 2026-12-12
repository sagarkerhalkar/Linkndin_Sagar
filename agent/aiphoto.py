"""Turns your one casual photo into a new professional, CEO-style photo for each post (Google Gemini image)."""
import base64
import os
from pathlib import Path

import requests

PROMPT = """Using the person in the attached photo, create a brand-new photorealistic professional photograph
of the SAME person for a LinkedIn post. Keep his face, facial features, skin tone, hair and age exactly the same
so friends instantly recognise him; do not beautify or change his identity.

Style: like official photos of big-company CEOs and senior tech leaders: confident, warm, approachable,
well-groomed, premium business attire, sharp focus, natural soft lighting, shallow depth of field,
high-end corporate photography, magazine quality.

Scene for this post: {scene}

Rules: no text, letters, logos, watermarks or captions anywhere in the image. One person only. Natural hands.
{extra}"""


def enabled():
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


def make_ai_photo(photo_path, scene, out_path, model="gemini-3.1-flash-image", extra=""):
    data = base64.b64encode(Path(photo_path).read_bytes()).decode()
    mime = "image/png" if str(photo_path).lower().endswith(".png") else "image/jpeg"
    body = {
        "contents": [{"parts": [
            {"text": PROMPT.format(scene=scene, extra=f"Extra wish from him: {extra}" if extra else "")},
            {"inline_data": {"mime_type": mime, "data": data}},
        ]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"],
                             "responseFormat": {"image": {"aspectRatio": "4:5", "imageSize": "1K"}}},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip(), "Content-Type": "application/json"}
    r = requests.post(url, json=body, headers=headers, timeout=180)
    if r.status_code == 400 and "responseFormat" in r.text:  # older API shape: retry with imageConfig
        body["generationConfig"] = {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": "4:5"}}
        r = requests.post(url, json=body, headers=headers, timeout=180)
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini image error {r.status_code}: {r.text[:300]}")
    for cand in r.json().get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and not part.get("thought"):
                Path(out_path).parent.mkdir(parents=True, exist_ok=True)
                Path(out_path).write_bytes(base64.b64decode(inline["data"]))
                return out_path
    raise RuntimeError("Gemini returned no image (it may have declined the request)")
