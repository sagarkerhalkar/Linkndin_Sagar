# LinkedIn posting agent (Sagar)

Every day this agent writes a professional, CEO-style LinkedIn post with a branded image that
includes your photo, sends it to you on **Telegram for approval**, and posts it on LinkedIn at
**3 PM IST**. Nothing goes to LinkedIn unless you approve it.

It runs on **GitHub Actions** and stays online all day (each run listens for about 5 hours, then starts the next), so your laptop does not need to be on and the bot answers within seconds.
You can approve from your phone anytime; approved posts queue up, one per day.

## How it works

1. Keeps 3 drafts waiting for you on Telegram (image + full text + sources).
2. You reply in English or Hinglish:

| You send | What happens |
|---|---|
| Buttons under each draft | ✅ Approve · 🚀 Post now · 🖼️ Change photo · ✏️ Edit text · 🗑️ Reject |
| `approve 1` | Draft #1 posts at the next free 3 PM slot |
| `post now 1` / `abhi post karo 1` | Posts draft #1 on LinkedIn immediately |
| `5 draft do` | Makes 5 new drafts (up to 10) |
| `aaj 5 post bhejo` / `next 3 din roz 3 post` | More posts per day, spread 10 AM to 9 PM |
| `approve 1 3` / `approve all` | Several approved, scheduled on following days |
| `approve devops` | Approve by the first word of the subject |
| `change 2 thoda short karo, AWS ka example daalo` | Rewrites draft #2 and sends it again |
| `image 2` / `photo badlo 2` | New image design and headline for #2; the post wording stays exactly the same |
| `reject 3` | Drops draft #3 |
| `post chahiye` / `i want post` / `new kubernetes pe post` | Makes a new draft within a few minutes |
| `list` | Shows waiting and scheduled posts |
| *(send a photo)* | Becomes your photo on all images |

3. At 3 PM IST the approved post for today goes live and you get the link on Telegram.
4. At 12 PM IST you get a reminder if nothing is approved for today.

**Post image:** a creator-style graphic: the post's headline and 3 key points next to your real photo (cut out of the original, face never changed). Claude rates every photo you send once and mostly uses your best ones.

**Your photos:** send as many photos as you like to the bot; all are kept. Each post uses one of them (rotating, never the same one twice in a row), cut out and placed on a professional studio background with light and colour fixed. Your face is never changed or generated. Photos you approve come up more often; photos you reject or change come up less. `image 2` / `photo badlo 2` / `ye main nahi hu` gives draft #2 a different photo and look, with the same wording.

**Viral mode:** every post is written with a strong hook, a clear point of view, saveable value and an easy question for comments, and each draft comes with a short tip on how to boost it.

**Learning mode:** every approve, change and reject updates `data/learnings.md` (your style
memory), and your last approved posts are used as examples. The more feedback you give, the
better the drafts get.

**Topics** (rotating, edit in `config.yaml`): AI & IT news, Cloud (AWS / Azure / GCP),
DevOps tools, DevOps culture, IT infrastructure & software development, DevOps news &
innovation, Next Toppers (Digraj, Shobhit, Prashant). News posts use live web search and list
their sources so you can check them before approving.

## One-time setup (only 3 keys, no coding)

### Key 1: Claude token (uses your Claude Pro/Max subscription, no extra cost)
On a Windows laptop (one time, ~5 minutes):
1. Press the **Windows key**, type `PowerShell`, press **Enter**.
2. Paste this and press **Enter** (installs Claude Code):
   `irm https://claude.ai/install.ps1 | iex`
3. Close PowerShell, open it again, paste `claude setup-token` and press **Enter**.
4. A browser opens → log in with your Claude account → click **Authorize**.
5. PowerShell shows a long token starting with `sk-ant-oat` → select it and copy (right-click copies).
The token is valid for 1 year. On Mac use Terminal and `curl -fsSL https://claude.ai/install.sh | bash` in step 2.

### Key 2: Telegram bot token
1. In Telegram, search **@BotFather** → open it → send `/newbot`.
2. Give any name, then a username ending in `bot` (e.g. `sagar_linkedin_bot`).
3. BotFather sends a long token → copy it.

### Key 3: LinkedIn access token
1. Open https://www.linkedin.com/developers/apps → **Create app** (needs a LinkedIn Page; you can use Next Toppers' page or create one).
2. Open the app → **Products** → request **Share on LinkedIn** and **Sign In with LinkedIn using OpenID Connect**.
3. Open https://www.linkedin.com/developers/tools/oauth/token-generator → pick your app → tick **openid**, **profile**, **w_member_social** → **Request access token** → log in → copy the token.
The token lasts about 60 days. The bot tells you on Telegram when it needs a new one; repeat step 3.

### Put the 3 keys in GitHub
Repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, three times:

| Name | Value |
|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Key 1 |
| `TELEGRAM_BOT_TOKEN` | Key 2 |
| `LINKEDIN_ACCESS_TOKEN` | Key 3 |

### Start
1. Repo → **Actions** → **LinkedIn agent** → **Run workflow**.
2. In Telegram, open your bot and send `hi`. (The first person to message the bot becomes its only owner.)
3. Send your professional photo to the bot. Drafts start arriving within ~15 minutes.

## Notes
- **Keep this repo public:** public repos get unlimited free GitHub Actions minutes; the always-online bot would use up a private repo's free minutes in a few days.
- **Public vs private repo:** this repo stores your drafts, photo and schedule in `data/` and `assets/`.
  If you make the repo private, GitHub's free plan gives 2,000 Action minutes/month, so change the cron in
  `.github/workflows/agent.yml` to `*/30 * * * *` to stay inside the free limit.
- Tagging people (e.g. @Digraj) needs their LinkedIn IDs, which the API can't look up. The post mentions them
  by name; you can add tags by editing the post on LinkedIn after it goes live.
- Everything is free except your existing Claude subscription: GitHub Actions (public repo), Telegram and the LinkedIn API cost nothing. A paid `ANTHROPIC_API_KEY` also works instead of the subscription token, if you ever prefer it.
- Your LinkedIn profile ID and Telegram chat are detected automatically (optional secrets `LINKEDIN_PERSON_URN`, `TELEGRAM_CHAT_ID` override them).
- Run locally: `pip install -r requirements.txt`, set the same environment variables, then `python -m agent.main`.
