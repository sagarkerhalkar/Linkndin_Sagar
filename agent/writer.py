"""Uses Claude to write posts, parse Telegram replies and learn from feedback."""
import json
import os
import re
import subprocess

from .common import LEARNINGS_FILE

STYLE_GUIDE = """You write LinkedIn posts for {name} ({title}).
About him: {about_me}

MOST IMPORTANT (his direct feedback): every post must be HIS OWN THINKING, with real weight.
- Write it as a personal point of view from an IT Manager who actually runs infrastructure: what he saw,
  what broke, what he decided, what he believes and why. One real argument, explained with reasoning and a
  concrete technical detail (a config, a cost number, an outage, a trade-off), so a CTO reads to the end.
- It must give people something to think about and reply to: take a position someone could disagree with,
  and close with a specific question about THEIR experience (not a generic "What do you think?").
- NO marketing tone: no hype, no "Repost if useful", no "Follow me", no "Save this", no selling, no slogans,
  no motivational filler. It should read like a thoughtful note from a peer, not an ad.
- Don't repeat the shape of earlier posts: different opening, structure and argument each time.

Write the way respected big-company CEOs and senior tech leaders post on LinkedIn
(think Satya Nadella, Jensen Huang, Andy Jassy, Sundar Pichai, top CTOs):
- A strong first line (hook) that makes people stop scrolling. No clickbait, no emojis spam.
- Short paragraphs, 1-2 lines each, lots of white space.
- One clear insight or point of view, not a news summary. Say why it matters for engineers,
  teams and businesses. Add a concrete example, number or real company case when possible.
- Confident, warm, humble. First person. Sounds like a real experienced leader, not AI.
- 150-250 words. Use "→" or short numbered points at most once per post.
- End with a thoughtful question to invite comments, then 3-5 relevant hashtags.

Make it go viral (add your own ideas, don't just summarise):
- The first 2 lines decide everything (LinkedIn cuts after ~210 characters): open with a bold, specific,
  slightly contrarian or surprising statement, a striking number, or a short personal moment.
- Pick the angle people are debating right now, and take a clear position.
- Give real value: a lesson learned the hard way, a before/after, a trade-off explained, or a mini case study.
- Use pattern breaks: one-line paragraphs, a short list, a punchy one-sentence conclusion.
- AUDIENCE: a GLOBAL audience of business owners, founders, CEOs, CTOs, CIOs and other CXOs, plus HR leaders
  and recruiters. Write at boardroom level: business impact, risk, cost, speed, talent, strategy and leadership
  decisions, not tool tutorials. Use global examples (US, Europe, India, Asia), not only Indian ones.
  A CEO should finish reading and think "this person understands technology AND business".
- Premium, not ordinary: one sharp original insight, a memorable line people will quote, and a practical
  "what leaders should do this quarter" takeaway.
- End with a question that is easy and fun to answer, so comments come quickly.
- 4-6 hashtags for maximum reach with leaders: 1-2 broad high-reach tags (#Leadership #AI #DigitalTransformation
  #Innovation #FutureOfWork), 1-2 executive tags (#CTO #CIO #CEO #TechLeadership #HR #TalentStrategy when relevant),
  and 1-2 topic tags (#DevOps #CloudComputing #AWS #Azure #GCP #Kubernetes #EdTech). No links in the post body
  (LinkedIn hides them; put them in the first comment).
- 100% ORIGINAL: never copy sentences from articles or other people's posts. Use sources only for facts, write
  everything in your own words, and attribute facts ("according to AWS", "Gartner reports").
- RESPECT: always write names respectfully. The Next Toppers founders/educators are "Digraj Sir",
  "Shobhit Sir" and "Prashant Sir" (never just the first name). Refer to any other named person respectfully
  with their full name and role (e.g. "Satya Nadella, CEO of Microsoft"); never mock or criticise a person.
- Never invent facts, quotes, statistics or news. For news topics, only use facts you found
  with web search in the last ~14 days and keep the source URLs.
- Avoid clichés: "In today's fast-paced world", "game-changer", "delve", "unlock", "I'm thrilled".

What {name} has taught you from earlier feedback (follow this closely):
{learnings}

How his recent posts performed on LinkedIn (write more like the high performers):
{performance}
"""

POST_SCHEMA_HINT = """Return ONLY a JSON object inside <post_json></post_json> tags with keys:
"subject": 2-5 word subject; its FIRST word must be unique and meaningful (used for approval commands),
"headline": image headline, max 8 words, punchy,
"subline": image sub-line, max 14 words,
"points": list of exactly 3 very short key takeaways for the image (max 6 words each),
"viral_tip": one or two short lines for Sagar (Hinglish ok): best time/way to boost this post, e.g. who to tag
  or what to reply in the first comment,
"scene": one sentence describing a professional photo scene of Sagar that fits this post (setting, attire, pose,
  mood), e.g. "standing in a modern glass-walled office with city skyline behind, navy suit, arms crossed, smiling".
  Vary it from post to post (office, conference stage, data centre, team meeting, podium, studio portrait, etc.),
"text": the full LinkedIn post (with hashtags at the end),
"sources": list of source URLs used (empty list if none)."""


def _learnings():
    return LEARNINGS_FILE.read_text(encoding="utf-8") if LEARNINGS_FILE.exists() else ""


def _call(system, messages, tools=None, max_tokens=16000, effort="high", output_format=None):
    """Ask Claude. Uses your Claude subscription (CLAUDE_CODE_OAUTH_TOKEN) through Claude Code,
    or a paid API key (ANTHROPIC_API_KEY) if that is what you set."""
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return _call_subscription(system, messages[-1]["content"], tools, output_format)
    return _call_api(system, messages, tools, max_tokens, effort, output_format)


def _call_subscription(system, prompt, tools, output_format):
    allowed = "WebSearch,WebFetch" if tools else ""
    if output_format:
        prompt += "\n\nReply with only a JSON object matching this schema, nothing else:\n" + json.dumps(output_format["schema"])
    cmd = ["claude", "-p", "--output-format", "json", "--system-prompt", system,
           "--tools", allowed, "--max-turns", "15"]
    if allowed:
        cmd += ["--allowedTools", allowed]
    if CFG.get("claude_code_model"):
        cmd += ["--model", CFG["claude_code_model"]]
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # make sure the subscription is used
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600, env=env)
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"Claude Code failed: {(r.stderr or r.stdout)[-500:]}")
    if out.get("is_error"):
        raise RuntimeError(f"Claude Code error: {str(out.get('result'))[-500:]}")
    text = out.get("result", "")
    if output_format:
        m = re.search(r"\{.*\}", text, re.S)
        text = m.group(0) if m else text
    return text


def _call_api(system, messages, tools, max_tokens, effort, output_format):
    import anthropic
    client = anthropic.Anthropic()
    kwargs = dict(
        model=CFG["model"],
        max_tokens=max_tokens,
        system=system,
        messages=messages,
        thinking={"type": "adaptive"},
        output_config={"effort": effort, **({"format": output_format} if output_format else {})},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if tools:
        kwargs["tools"] = tools
    resp = client.beta.messages.create(**kwargs)
    for _ in range(5):  # resume server-side tool loops
        if resp.stop_reason != "pause_turn":
            break
        messages = messages + [{"role": "assistant", "content": resp.content}]
        kwargs["messages"] = messages
        resp = client.beta.messages.create(**kwargs)
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request")
    return "".join(b.text for b in resp.content if b.type == "text")


CFG = {}


def init(cfg):
    CFG.clear()
    CFG.update(cfg)


def _system():
    return STYLE_GUIDE.format(name=CFG["name"], title=CFG["title"], about_me=CFG.get("about_me", ""),
                              learnings=_learnings(), performance=CFG.get("_performance", "(no data yet)"))


def respectful(text):
    """Always 'Digraj Sir', 'Shobhit Sir', 'Prashant Sir' (any spelling of the first name, with or without surname)."""
    names = {"Digraj": r"Digraj(?:\s+Singh)?(?:\s+Rajput)?", "Shobhit": r"Sho?bhit(?:\s+Nirwan)?",
             "Prashant": r"Prashant(?:\s+Kirad)?"}
    for first, pat in names.items():
        text = re.sub(rf"\b(?P<n>{pat})\b(?:\s+Sir\b)?", lambda m: m.group("n") + " Sir", text)
    return text


STATS_SCHEMA = {"type": "object", "properties": {
    "impressions": {"type": "integer"}, "reactions": {"type": "integer"}, "comments": {"type": "integer"},
    "reposts": {"type": "integer"}}, "required": ["impressions", "reactions", "comments", "reposts"],
    "additionalProperties": False}


def read_stats(text="", image_path=None):
    """Numbers from his message or a screenshot of LinkedIn post analytics (-1 if not shown)."""
    prompt = ("Extract LinkedIn post stats (impressions/views, reactions/likes, comments, reposts) from "
              + (f"the screenshot file {image_path} (use the Read tool)" if image_path else "this message")
              + f". Message: {text!r}. Use -1 for anything not shown. Reply with only JSON.")
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") and image_path:
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        r = subprocess.run(["claude", "-p", "--output-format", "json", "--tools", "Read", "--allowedTools", "Read",
                            "--max-turns", "4"], input=prompt + "\nSchema: " + json.dumps(STATS_SCHEMA),
                           capture_output=True, text=True, timeout=300, env=env)
        out = json.loads(r.stdout).get("result", "")
    else:
        out = _call("You extract numbers precisely.", [{"role": "user", "content": prompt}], max_tokens=1000,
                    effort="low", output_format={"type": "json_schema", "schema": STATS_SCHEMA})
    return json.loads(re.search(r"\{.*\}", out, re.S).group(0))


FORMATS = [
    "a short real story (an outage, a migration, a hardware failure) told in 5-6 lines, then the lesson",
    "a striking number or statistic as the first line, then what it means",
    "myth vs reality: 3 common myths and the truth",
    "a practical step-by-step checklist (5 steps) a team can apply this week",
    "a clear comparison (A vs B: when to choose which), with a simple decision rule",
    "a contrarian opinion that challenges common advice, backed by evidence",
    "a 'what I would tell a new CTO/CIO' advice list",
    "a mini case study of a well-known company (what they did, result, takeaway)",
    "a prediction for the next 12-24 months with 3 reasons",
    "a question-led post: open with a sharp question, answer it in 3 points",
]


def write_post(topic, recent_subjects, approved_examples, today, change_request=None, previous=None,
               recent_openings=None, fmt=None):
    parts = [f"Today is {today}. Write one LinkedIn post.",
             f"Topic area: {topic['brief']}"]
    if fmt:
        parts.append(f"Post format for this one (must follow): {fmt}.")
    if recent_openings:
        parts.append("VARIETY IS CRITICAL. He complained that posts feel the same. Here are the first lines of his "
                     "recent posts. Your post must use a completely different subject, angle, opening style, sentence "
                     "pattern and structure. Do NOT start with 'I work in', 'The most ... is', 'Most teams', "
                     "'Your company', or any pattern below:\n- " + "\n- ".join(recent_openings))
    parts.append("Mix leader-level business impact with real hands-on technical depth (specific technologies, "
                 "versions, specs, commands or architecture details) so engineers AND executives learn something.")
    if topic["key"] == "nexttoppers":
        parts.append(f"Context: {CFG.get('nexttoppers_note', '')}")
    if topic.get("news"):
        parts.append("Use web search first to find a real, recent story (last 14 days) and build the post around it.")
    if recent_subjects:
        parts.append("Do not repeat these recent subjects: " + "; ".join(recent_subjects))
    if approved_examples:
        parts.append("Posts he approved before (match this quality and voice, don't copy):\n\n" +
                     "\n\n---\n\n".join(approved_examples))
    if previous and change_request:
        parts.append("He asked to change this draft:\n\n" + previous +
                     f"\n\nHis change request (may be Hinglish): {change_request}\nRewrite it accordingly.")
    parts.append(POST_SCHEMA_HINT)
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": 6}]
    text = _call(_system(), [{"role": "user", "content": "\n\n".join(parts)}], tools=tools)
    m = re.search(r"<post_json>(.*?)</post_json>", text, re.S)
    data = json.loads(m.group(1) if m else text[text.find("{"): text.rfind("}") + 1])
    for k in ("subject", "headline", "subline", "text"):
        if not data.get(k):
            raise ValueError(f"Claude's draft is missing {k}")
    for k in ("text", "headline", "subline"):
        data[k] = respectful(data[k])
    data["points"] = [respectful(p) for p in data.get("points", [])]
    data.setdefault("sources", [])
    data.setdefault("points", [])
    data.setdefault("viral_tip", "")
    return data


COMMAND_SCHEMA = {
    "type": "object",
    "properties": {
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["approve", "post_now", "stats", "change", "image", "reject", "unschedule", "new", "schedule", "list", "help", "chat"]},
                    "ids": {"type": "array", "items": {"type": "integer"}},
                    "instructions": {"type": "string"},
                    "count": {"type": "integer"},
                    "days": {"type": "integer"},
                    "start_offset": {"type": "integer"},
                },
                "required": ["action", "ids", "instructions", "count", "days", "start_offset"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["actions"],
    "additionalProperties": False,
}


def parse_command(message, pending, scheduled, last_id=None):
    """Turn a free-text (English/Hindi/Hinglish) Telegram message into actions."""
    lines = ["Drafts waiting for approval (in this order):"]
    lines += [f"#{d['id']} subject: {d['subject']}" for d in pending] or ["(none)"]
    lines += ["Approved & scheduled:"]
    lines += [f"#{d['id']} subject: {d['subject']} on {d['scheduled_date']}" for d in scheduled] or ["(none)"]
    prompt = "\n".join(lines) + f"""

The user sent this Telegram message (English, Hindi or Hinglish):
\"\"\"{message}\"\"\"

Convert it to actions on the drafts above.
- approve: publish these drafts (they will be scheduled one per day). "approve all"/"sab approve" = all pending.
- post_now: publish these drafts on LinkedIn RIGHT NOW ("post now", "abhi post karo", "turant daalo 2").
  This also counts as his approval.
- change: rewrite the post WORDING of these drafts; put exactly what he wants changed in instructions.
- image: he wants only the image/photo/picture/design changed and the post wording kept exactly the same
  (e.g. "image change karo 2", "photo badlo", "change pic of 1"); instructions = any wish for the image.
- reject: discard these drafts. unschedule: move an approved draft back to waiting.
- new: he wants a post now ("i want post", "post chahiye", "post do", "ek post banao", "new"); create a fresh
  draft; instructions = any topic he asked for (empty if none); count = how many drafts he wants
  ("2 draft do" -> 2, "10 post chahiye" -> 10, default 1).
- schedule: he wants a different number of posts per day, e.g. "aaj 5 post bhejo" -> count=5, days=1,
  start_offset=0; "next 3 din roz 3 post" -> count=3, days=3, start_offset=0 (1 if he says from tomorrow / kal se).
  For other actions set count=0 (except new), days=0, start_offset=0.
- image: also when he says the photo is wrong / not him ("ye main nahi hu", "not me", "photo galat hai").
- stats: he reports how a published post performed (likes, comments, impressions/views, reposts),
  e.g. "stats 3: 2500 views 40 likes 6 comments"; ids = that post; instructions = the message.
- list: show the queue. help: show commands. chat: anything else (instructions = short friendly reply in his language).
Drafts may be referred to by number ("1", "#1", "pehla", "dusra" = order in the waiting list) or by
the first word of the subject. Map them to the draft ids shown.
If he says change/image/approve without saying which draft, use the latest draft #{last_id}."""
    text = _call("You map chat messages to commands. Be precise; never guess ids that weren't referred to.",
                 [{"role": "user", "content": prompt}], max_tokens=2000, effort="low",
                 output_format={"type": "json_schema", "schema": COMMAND_SCHEMA})
    return json.loads(text)["actions"]


def update_learnings(event):
    """Learning mode: fold one piece of feedback into the learnings file."""
    current = _learnings()
    prompt = f"""Here is the current list of Sagar's posting preferences:

{current}

New signal: {event}

Rewrite the list in Markdown: keep the title line, max 25 short bullet points, merge duplicates,
put the most important first, keep only durable preferences (style, tone, length, topics, things to avoid).
Return only the Markdown."""
    new = _call("You maintain a concise style memory for a LinkedIn writer.",
                [{"role": "user", "content": prompt}], max_tokens=3000, effort="low")
    if new.strip().startswith("#"):
        LEARNINGS_FILE.write_text(new.strip() + "\n", encoding="utf-8")


IMAGE_SCHEMA = {
    "type": "object",
    "properties": {"headline": {"type": "string"}, "subline": {"type": "string"}, "scene": {"type": "string"}},
    "required": ["headline", "subline", "scene"],
    "additionalProperties": False,
}


def new_image_text(post_text, old_headline, instructions=""):
    """Fresh headline + sub-line for the image only. The post wording is not touched."""
    prompt = f"""LinkedIn post:\n\n{post_text}\n\nThe current image headline is: "{old_headline}".
Write a NEW, different image headline (max 8 words, punchy, CEO-style) and sub-line (max 14 words)
for this same post, and a NEW professional photo scene of the author for it (one sentence: setting, attire,
pose, mood), different from typical office shots used before. Wishes from the author (may be Hinglish, may be empty): {instructions}"""
    text = _call("You write short, striking headlines for professional LinkedIn post images.",
                 [{"role": "user", "content": prompt}], max_tokens=2000, effort="low",
                 output_format={"type": "json_schema", "schema": IMAGE_SCHEMA})
    return json.loads(text)


RATE_SCHEMA = {"type": "object", "properties": {"score": {"type": "integer"}, "reason": {"type": "string"}},
               "required": ["score", "reason"], "additionalProperties": False}


def rate_photo(path):
    """1-10: how good this photo of Sagar is for a professional LinkedIn post (face clear, attire, light)."""
    prompt = (f"Look at the image file {path} (use the Read tool). It is a photo of Sagar that will be cut out and "
              "placed on a professional LinkedIn post graphic. Score 1-10 how suitable it is: clear, well-lit, "
              "large sharp face (it will be used as a close-up profile photo), eyes visible (no sunglasses), formal or smart-casual attire, not a wedding "
              "costume, natural confident pose, one person. Return JSON {score, reason}.")
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        prompt += "\nReply with only the JSON object."
        r = subprocess.run(["claude", "-p", "--output-format", "json", "--tools", "Read", "--allowedTools", "Read",
                            "--max-turns", "4"], input=prompt, capture_output=True, text=True, timeout=300,
                           env=env, cwd=str(LEARNINGS_FILE.parent.parent))
        text = json.loads(r.stdout).get("result", "")
    else:
        import base64
        import anthropic
        data = base64.b64encode(open(path, "rb").read()).decode()
        resp = anthropic.Anthropic().messages.create(
            model=CFG["model"], max_tokens=1000, output_config={"format": {"type": "json_schema", "schema": RATE_SCHEMA}},
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
                {"type": "text", "text": prompt.replace(f"Look at the image file {path} (use the Read tool). It", "This")}]}])
        text = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\{.*\}", text, re.S)
    out = json.loads(m.group(0))
    return max(1, min(10, int(out["score"]))), out.get("reason", "")


POINTS_SCHEMA = {"type": "object", "properties": {"points": {"type": "array", "items": {"type": "string"}}},
                 "required": ["points"], "additionalProperties": False}


def make_points(post_text):
    """3 very short takeaways (max 6 words each) for the post image."""
    text = _call("You write very short, punchy takeaways for LinkedIn post images.",
                 [{"role": "user", "content": f"Post:\n\n{post_text}\n\nGive exactly 3 key takeaways, max 6 words each."}],
                 max_tokens=1000, effort="low", output_format={"type": "json_schema", "schema": POINTS_SCHEMA})
    return json.loads(text)["points"][:3]
