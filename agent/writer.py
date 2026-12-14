"""Uses Claude to write posts, parse Telegram replies and learn from feedback."""
import json
import os
import re
import subprocess
from pathlib import Path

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
- HE SHARES, HE DOESN'T TEACH: he is sharing his own experience, knowledge and new things that are coming and
  how he uses them. Never write "lesson", "lessons", "teach", "what leaders must learn", "here's what CXOs should
  do", "takeaway for leaders" or any lecturing tone. Humble peer voice: "what I saw", "what I'm trying",
  "where I've landed", "I might be wrong, but".
- Names: posts don't always need to name people. For Next Toppers posts keep it simple; mention Digraj Sir,
  Shobhit Sir or Prashant Sir only when it really fits the story, and always respectfully.

Write the way respected big-company CEOs and senior tech leaders post on LinkedIn
(think Satya Nadella, Jensen Huang, Andy Jassy, Sundar Pichai, top CTOs):
- A strong first line (hook) that makes people stop scrolling. No clickbait, no emojis spam.
- Short paragraphs, 1-2 lines each, lots of white space.
- One clear insight or point of view, not a news summary. Say why it matters for engineers,
  teams and businesses. Add a concrete example, number or real company case when possible.
- Confident, warm, humble. First person. Sounds like a real experienced leader, not AI.
- 150-250 words. Use "→" or short numbered points at most once per post.
- Finish with the ending style given below, then the hashtag block.

Make it go viral (add your own ideas, don't just summarise):
- The first 2 lines decide everything (LinkedIn cuts after ~210 characters): open with a bold, specific,
  slightly contrarian or surprising statement, a striking number, or a short personal moment.
- Pick the angle people are debating right now, and take a clear position.
- Give real value: something he found out the hard way, a before/after, a trade-off explained, or a mini case study.
- Use pattern breaks: one-line paragraphs, a short list, a punchy one-sentence conclusion.
- AUDIENCE: a GLOBAL audience of business owners, founders, CEOs, CTOs, CIOs and other CXOs, plus HR leaders
  and recruiters. Write at boardroom level: business impact, risk, cost, speed, talent, strategy and leadership
  decisions, not tool tutorials. Use global examples (US, Europe, India, Asia), not only Indian ones.
  A CEO should finish reading and think "this person understands technology AND business".
- Premium, not ordinary: one sharp original insight and a memorable line people will quote.
- HASHTAGS: 8-12 hashtags on the last line for GLOBAL reach: 3-4 very high-volume global tags (#Technology
  #Innovation #Leadership #AI #ArtificialIntelligence #DigitalTransformation #FutureOfWork #Business #Tech),
  2-3 executive/career tags (#CTO #CIO #CEO #TechLeadership #ITLeadership #CXO #Management #HR), and 3-5 specific
  topic tags that people in that niche follow worldwide (#DevOps #CloudComputing #AWS #Azure #GCP #Kubernetes
  #Networking #CyberSecurity #DataCenter #ITInfrastructure #SRE #Linux #EdTech #GenerativeAI ...). No links in the
  post body (LinkedIn hides them; put them in the first comment).
- HOOK MAGIC: the first line must be impossible to scroll past and different every time: a surprising fact from
  the news, a bold honest admission, a tension between two things, a vivid number. Never the same hook type twice
  in a row, and never open with a clock time or a late-night support-message scene.
- NO INVENTED MOMENTS: don't make up specific personal incidents (exact times, quotes from colleagues, parents or
  teachers, specific outages at Next Toppers) unless they come from his own idea or learnings. Use real news,
  real public facts, his known role, and his honest opinion instead.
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
"statement": the single most quotable line of the post, max 22 words (used as a big-quote image),
"big_number": one real number from the post with its unit, max 8 characters (e.g. "40%", "$3.2M", "11 ms"), or "",
"big_number_label": what that number is, max 10 words, or "",
"points": list of exactly 3 very short key points for the image (max 6 words each),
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


# Formats seen on posts of top global tech leaders and creators. Each has its own length and image design.
FORMATS = [
    {"name": "short take", "image": "quote",
     "how": "a short, punchy take of 40-80 words: one sharp opinion in 3-5 short lines, no list, no headings"},
    {"name": "personal story", "image": "photo",
     "how": "a real first-person moment from his work (an outage night, a vendor call, a migration weekend) told "
            "like a story in 120-200 words: what happened, what he felt, what he now does differently"},
    {"name": "new thing + how I'd use it", "image": "terminal",
     "how": "something new that just came out (tool, release, hardware, cloud service). What it is in 2 lines, then "
            "how he would actually use it in his setup, and one honest doubt he still has"},
    {"name": "one number", "image": "stat",
     "how": "built around ONE real number (cost, latency, uptime, price change) as the first line, then 3-5 short "
            "lines on what that number made him think or change"},
    {"name": "behind the scenes", "image": "terminal",
     "how": "show part of his real setup: the stack, a config choice, a monitoring rule or a network layout, and "
            "why he chose it over the alternative. Specific and technical"},
    {"name": "open question", "image": "quote",
     "how": "open with a genuine question he is still thinking about, share where he currently stands and why, "
            "and ask readers how they handle it. 80-150 words"},
    {"name": "this vs that", "image": "leader",
     "how": "an honest comparison from his own use (e.g. on-prem vs cloud for a workload, two tools he tried), "
            "with where each one won for him"},
    {"name": "observations", "image": "leader",
     "how": "4-5 short observations from the last few weeks of his work, one line each, then one line on what "
            "connects them"},
    {"name": "changed my mind", "image": "photo",
     "how": "something he believed a year ago and no longer believes, what changed his mind, and where he is now"},
    {"name": "text only", "image": "none",
     "how": "a text-only post, no image: a candid 100-180 word reflection about something that happened this week "
            "in tech, in plain conversational sentences (no list, no bold claims), ending without a question"},
    {"name": "prediction", "image": "stat",
     "how": "one specific prediction for the next 12-24 months in his area, with his reasons and what he is "
            "already doing about it"},
]


GLOBAL_TAGS = ["#Technology", "#Innovation", "#Leadership", "#AI", "#DigitalTransformation", "#FutureOfWork",
               "#TechLeadership", "#CTO", "#CIO", "#ITLeadership"]
TOPIC_TAGS = {
    "it_hardware": ["#ITInfrastructure", "#DataCenter", "#Hardware"], "networking": ["#Networking", "#CyberSecurity", "#ITInfrastructure"],
    "cloud": ["#CloudComputing", "#AWS", "#Azure"], "cloud_infra": ["#CloudComputing", "#CloudInfrastructure", "#FinOps"],
    "devops_tools": ["#DevOps", "#Kubernetes", "#PlatformEngineering"], "devops_practice": ["#DevOps", "#SRE", "#CICD"],
    "onprem_infra": ["#ITInfrastructure", "#DataCenter", "#HybridCloud"], "ai_infra": ["#GenerativeAI", "#MLOps", "#GPU"],
    "security_infra": ["#CyberSecurity", "#InfoSec", "#ZeroTrust"], "software_dev": ["#SoftwareEngineering", "#Programming", "#Developers"],
    "devops_news": ["#DevOps", "#TechNews", "#CloudComputing"], "nexttoppers": ["#EdTech", "#Education", "#NextToppers"],
}


def ensure_hashtags(text, topic_key, minimum=8):
    """Make sure the post has at least 8 hashtags (global + niche) for reach."""
    have = re.findall(r"#\w+", text)
    low = {h.lower() for h in have}
    extra = [t for t in TOPIC_TAGS.get(topic_key, []) + GLOBAL_TAGS if t.lower() not in low]
    need = max(0, minimum - len(have))
    if not need:
        return text
    add = " ".join(extra[:need])
    return text.rstrip() + ("\n\n" if not have else " ") + add


ENDINGS = [
    "End with a specific question about the reader's own setup or experience.",
    "End with a plain statement of where he stands now. No question.",
    "End by inviting people who disagree to say why, in one short line.",
    "End with what he will try next and that he'll share how it goes. No question.",
]


def write_post(topic, recent_subjects, approved_examples, today, change_request=None, previous=None,
               recent_openings=None, fmt=None, own_idea=""):
    import random
    parts = [f"Today is {today}. Write one LinkedIn post.",
             f"Topic area: {topic['brief']}"]
    if own_idea:
        parts.append(f"This post is built on HIS OWN idea/thought (keep his view at the centre, expand it with real "
                     f"detail, don't replace it): {own_idea}")
    elif not previous:
        parts.append("FRESHNESS: use web search first and build the post on something genuinely NEW from the last "
                     "7 days in this area (a release, an outage, a price change, a vulnerability, research, a launch). "
                     "Name it, put the source URL in sources, and give his own take on it. If nothing real is found, "
                     "use a specific moment from his own work instead. Never write generic evergreen advice.")
    parts.append(random.choice(ENDINGS) + f" Use {random.choice([8, 9, 10, 11, 12])} hashtags (global + niche mix).")
    if fmt:
        fmt_text = fmt["how"] if isinstance(fmt, dict) else fmt
        parts.append(f"Post format for this one (must follow, including its length): {fmt_text}.")
    if recent_openings:
        parts.append("VARIETY IS CRITICAL. He complained that posts feel the same. Here are the first lines of his "
                     "recent posts. Your post must use a completely different subject, angle, opening style, sentence "
                     "pattern and structure. Do NOT start with 'I work in', 'The most ... is', 'Most teams', "
                     "'Your company', or any pattern below:\n- " + "\n- ".join(recent_openings))
    parts.append("Mix leader-level business impact with real hands-on technical depth (specific technologies, "
                 "versions, specs, commands or architecture details) so engineers AND executives learn something.")
    if topic["key"] == "nexttoppers":
        parts.append(f"Context: {CFG.get('nexttoppers_note', '')}")
        if CFG.get("_nt_insights"):
            parts.append("Latest analysis of what's working on Next Toppers' YouTube/Instagram/Facebook (use it):\n"
                         + CFG["_nt_insights"])
    if topic.get("news"):
        parts.append("Use web search first to find a real, recent story (last 14 days) and build the post around it.")
    mp = Path(__file__).resolve().parent.parent / "data" / "my_posts.md"
    if mp.exists():
        own = mp.read_text().split("\n\n=====\n\n")[1:][-3:]
        if own:
            parts.append("Posts HE wrote himself (match his voice, vocabulary and rhythm; don't copy content):\n\n"
                         + "\n\n---\n\n".join(o[:1200] for o in own))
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
    data["text"] = ensure_hashtags(data["text"], topic.get("key", ""))
    data["points"] = [respectful(p) for p in data.get("points", [])]
    data.setdefault("sources", [])
    data.setdefault("points", [])
    data.setdefault("viral_tip", "")
    return data


EDITOR_SCHEMA = {
    "type": "object",
    "properties": {"score": {"type": "integer"}, "fix": {"type": "string"}},
    "required": ["score", "fix"], "additionalProperties": False,
}


def editor_check(text, recent_texts):
    """A tough LinkedIn editor: does this draft feel fresh, or like the same template as his recent posts?"""
    prompt = ("Recent posts by the same author:\n\n" + "\n\n=====\n\n".join(t[:900] for t in recent_texts) +
              "\n\nNEW DRAFT:\n\n" + text +
              "\n\nScore the NEW DRAFT 1-10 for freshness. Score low if it repeats the recent posts' template: same "
              "kind of hook (one-line provocative statement then short lines), same rhythm, same 'I used to... now I' "
              "arc, same ending, opening with a clock time or a late-night support message, invented-sounding personal incidents, generic evergreen advice, a lecturing/teaching tone, or marketing tone. Score high only "
              "if it reads like a different person on a different day: new shape, new rhythm, concrete news or a "
              "real moment, a personal view. In 'fix' give 2-3 concrete instructions to make it fresh.")
    text_out = _call("You are a sharp, honest LinkedIn ghost-writing editor for senior tech people.",
                     [{"role": "user", "content": prompt}], max_tokens=3000, effort="medium",
                     output_format={"type": "json_schema", "schema": EDITOR_SCHEMA})
    m = text_out[text_out.find("{"): text_out.rfind("}") + 1]
    r = json.loads(m)
    return {"score": int(r.get("score", 10)), "fix": r.get("fix", "")}


def write_series_post(series_name, ep, total, topic, prev_topic, next_topic, today):
    """One episode of his learning series. Here teaching IS the point (he asked for it)."""
    parts = [
        f"Today is {today}. Write episode {ep} of {total} of his LinkedIn learning series \"{series_name}\".",
        f"This episode: {topic}.",
        (f"Previous episode was: {prev_topic}. Link back in one short line." if prev_topic else
         "This is episode 1: say in one line what the series is and who it is for."),
        (f"Next episode will be: {next_topic}. Tease it in the last lines." if next_topic else
         "This is the last episode: wrap up the series."),
        "SERIES RULES (these override the 'no teaching' rule for this post only): this post DOES teach, for a "
        "global audience of beginners, students, career-switchers and working engineers. Clear, friendly, "
        "practical. Start with a strong hook that says why this matters in real jobs. Explain the concept in plain "
        "words with a real-world analogy, then show real commands or a short code/YAML snippet (plain text, max 8 "
        "lines, no markdown code fences), then 2-3 common mistakes or pro tips from his own work as an IT Manager. "
        "Add a tiny practice task ('Try this today: ...'). 180-300 words. Start the post with the series label "
        f"line exactly like: \"{series_name} | Day {ep}\". Ask people to follow the series and comment 'done' when "
        "they finish the practice task. 8-12 hashtags with global reach (#DevOps #Linux #LearnDevOps #Kubernetes "
        "#Docker #CloudComputing #100DaysOfCode #TechCareers #SoftwareEngineering ... as relevant).",
        "For the image: headline = the episode title (max 7 words); points = exactly 3 short real commands or "
        "keywords from the episode (max 32 characters each, e.g. 'chmod +x backup.sh', 'docker run -d nginx'); "
        "subline = one sentence on what you will learn.",
        POST_SCHEMA_HINT,
    ]
    text = _call(_system(), [{"role": "user", "content": "\n\n".join(parts)}])
    m = re.search(r"<post_json>(.*?)</post_json>", text, re.S)
    data = json.loads(m.group(1) if m else text[text.find("{"): text.rfind("}") + 1])
    for k in ("subject", "headline", "text"):
        if not data.get(k):
            raise ValueError(f"Claude's series draft is missing {k}")
    data["text"] = ensure_hashtags(respectful(data["text"]), "devops_tools", minimum=8)
    for k in ("sources", "points"):
        data.setdefault(k, [])
    data.setdefault("subline", "")
    data.setdefault("viral_tip", "")
    return data


STRATEGY_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "do_more": {"type": "array", "items": {"type": "string"}},
        "do_less": {"type": "array", "items": {"type": "string"}},
        "best_topics": {"type": "array", "items": {"type": "string"}},
        "best_formats": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "do_more", "do_less", "best_topics", "best_formats"],
    "additionalProperties": False,
}


def review_strategy(rows, topic_keys, format_names):
    """Look at how his posts actually performed and decide what to do more / less of."""
    prompt = ("Here are his published LinkedIn posts with their numbers (views = impressions):\n\n" +
              "\n\n".join(rows) +
              "\n\nAct as a LinkedIn growth strategist. Compare the posts: which topics, formats, image styles, "
              "hooks, lengths, posting times and hashtag sets got the most views, reactions and especially "
              "comments? Be concrete and honest; with little data, say what to test next. "
              f"best_topics must be chosen from: {topic_keys}. best_formats from: {format_names}. "
              "summary: 2-3 short sentences in simple Hinglish for him. do_more / do_less: 2-4 concrete rules each "
              "for the writer.")
    out = _call("You analyse LinkedIn post performance precisely and give practical rules.",
                [{"role": "user", "content": prompt}], max_tokens=4000, effort="medium",
                output_format={"type": "json_schema", "schema": STRATEGY_SCHEMA})
    return json.loads(out[out.find("{"): out.rfind("}") + 1])


def analyze_post(post, meta, stats, others):
    """Honest analysis of one published post, in simple Hinglish + English, as Markdown."""
    prompt = (f"Published LinkedIn post by {CFG.get('name')} ({meta}):\n\n{post}\n\n"
              f"Its numbers: {stats or 'not available yet (LinkedIn does not share analytics with this app)'}\n\n"
              "His other recent posts and their numbers (if any):\n" + ("\n".join(others) or "(none)") +
              "\n\nWrite a short post analysis in Markdown with these sections: "
              "'## Score' (hook, value, originality, reach potential, each out of 10, one line each), "
              "'## What worked', '## What to improve', '## Hashtags' (are they right for global reach? better ones), "
              "'## Next post idea' (one concrete follow-up post that builds on this one). "
              "If numbers exist, explain them vs his other posts. Be specific and honest, max 250 words. "
              "Write in simple English with a 1-line Hinglish summary at the top.")
    return _call("You are a sharp LinkedIn growth analyst for senior tech professionals.",
                 [{"role": "user", "content": prompt}], max_tokens=4000, effort="medium")


def linkedin_report(rows):
    prompt = ("His recent LinkedIn posts (newest last), with numbers when available:\n\n" + "\n\n=====\n\n".join(rows) +
              "\n\nWrite an honest Markdown analysis: start with a 2-line Hinglish summary, then '## Best posts' "
              "(and why), '## Weak posts' (and why), '## Patterns' (topics, formats, hooks, length, hashtags, timing), "
              "'## Variety check' (are posts too similar?), '## Next 7 days plan' (7 concrete post ideas with format). "
              "If numbers are missing, judge on content quality and say so. Max 450 words.")
    return _call("You are a sharp LinkedIn growth analyst for senior tech professionals.",
                 [{"role": "user", "content": prompt}], max_tokens=5000, effort="medium")


def nexttoppers_report(today):
    """Public-data analysis of Next Toppers' YouTube, Instagram and Facebook. Returns (markdown, short insights)."""
    prompt = (f"Today is {today}. Research Next Toppers (Indian ed-tech for school students; educators Digraj Sir, "
              "Shobhit Sir, Prashant Sir) using ONLY public information: web search and fetching public pages "
              "(their YouTube channel(s) and recent video titles/view counts, public Instagram and Facebook pages, "
              "news articles). Do not log in anywhere. Then write a Markdown report:\n"
              "'## Snapshot' (channels found with links, subscriber/follower counts if publicly shown),\n"
              "'## What is performing' (recent videos/posts with the most views or engagement, with numbers when visible),\n"
              "'## Hooks & titles that work' (patterns in titles/thumbnails/captions),\n"
              "'## Formats & topics' (shorts vs long, live classes, exam tips, results, motivation...),\n"
              "'## Timing & frequency' (if visible),\n"
              "'## Ideas for Sagar' (3-5 LinkedIn post ideas for Sagar, the IT Manager, built on what is working, "
              "e.g. the tech behind a viral live class, scaling for exam season; respectful, write 'Sir' after names),\n"
              "'## Ideas for Next Toppers' (3 concrete suggestions to grow reach).\n"
              "Start with a 2-line Hinglish summary. Mark anything you couldn't verify. Never invent numbers. "
              "Then, after the report, add a line '<insights>' + 3-5 one-line facts/insights the post writer should "
              "use + '</insights>'.")
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": 10}]
    text = _call("You are a careful social media analyst. Public data only; you cite sources.",
                 [{"role": "user", "content": prompt}], tools=tools)
    m = re.search(r"<insights>(.*?)</insights>", text, re.S)
    insights = m.group(1).strip() if m else ""
    report = re.sub(r"<insights>.*?</insights>", "", text, flags=re.S).strip()
    return report, insights


COMMAND_SCHEMA = {
    "type": "object",
    "properties": {
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["approve", "style_example", "my_analysis", "nt_analysis", "clear_analysis", "pause", "resume", "series", "post_now", "stats", "change", "image", "reject", "unschedule", "new", "schedule", "list", "help", "chat"]},
                    "ids": {"type": "array", "items": {"type": "integer"}},
                    "instructions": {"type": "string"},
                    "count": {"type": "integer"},
                    "days": {"type": "integer"},
                    "start_offset": {"type": "integer"},
                    "date": {"type": "string"},
                    "time": {"type": "string"},
                },
                "required": ["action", "ids", "instructions", "count", "days", "start_offset", "date", "time"],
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
    import datetime as _dt
    from zoneinfo import ZoneInfo
    _t = _dt.datetime.now(ZoneInfo(CFG.get("timezone", "Asia/Kolkata"))).date()
    lines.insert(0, f"Today is {_t.isoformat()} ({_t.strftime('%A')}).")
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
- series: he wants the next episode(s) of his learning series (Linux shell scripting / DevOps from zero:
  "series post do", "learning post", "devops seekhne wala post", "next episode"). count = how many.
- approve with a date/time: "approve 3, 18 dec ko post karo", "kal post karna", "approve 2 friday 6 pm" -> approve
  with date = YYYY-MM-DD (resolve using today's date above) and time = HH:MM 24h ("morning 8am"/"subah 8 baje" ->
  "08:00", "shaam 6" -> "18:00", "raat 9" -> "21:00") or "" if no time said. Also use approve+date/time when he
  wants to MOVE an already approved post to another date/time ("#38 15 dec morning 8 am ko jayegi").
  Otherwise date="" time="".
- style_example: he pastes one of HIS OWN old LinkedIn posts ("my old post: ...", "ye mera purana post hai");
  instructions = the full post text exactly.
- my_analysis: he wants an analysis of HIS OWN LinkedIn posts ("linkedin analysis", "meri post ka analysis",
  "mere posts kaise chal rahe", "linkdin anlysis").
- nt_analysis: he wants the analysis of Next Toppers' YouTube/Instagram/Facebook ("next toppers analysis do",
  "NT ka analysis", "next toppers ka kya chal raha hai").
- clear_analysis: delete the saved post analytics/analysis ("analytics delete karo", "analysis hatao").
- pause: stop all posting ("posting band karo", "stop posting"). resume: start posting again ("resume", "posting chalu karo").
- reject: discard these drafts. unschedule: move an approved draft back to waiting.
- TOPIC SHORTCUTS (spelling may be loose): "next toppers post"/"nt post"/"nexttopers" -> new with
  instructions exactly "nexttoppers". "shell scripting"/"shel script"/"linux"/"series"/"devops learning" -> series.
  A named tech topic ("docker pe post", "kubernetes post", "networking post") -> new with instructions = that topic.
  Just "next toppers" alone -> new with "nexttoppers". Only if he says analysis/analisis -> nt_analysis.
- new: he wants a post now; if he gives his own idea/thought/topic ("idea: ...", "is pe post likho ..."), put
  it in instructions ("i want post", "post chahiye", "post do", "ek post banao", "new"); create a fresh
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
If he says change/image/approve without saying which draft, use TODAY'S post #{last_id} (the one he is being
asked to approve for today). "change" means rewrite that same draft; never pick another day's draft."""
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
