# LinkedIn posting agent (Sagar)

Every day this agent writes a professional, CEO-style LinkedIn post with a branded image that
includes your photo, sends it to you on **Telegram for approval**, and posts it on LinkedIn at
**3 PM IST**. Nothing goes to LinkedIn unless you approve it.

It runs on **GitHub Actions** (every 15 minutes), so your laptop does not need to be on.
You can approve from your phone anytime; approved posts queue up, one per day.

## How it works

1. Keeps 3 drafts waiting for you on Telegram (image + full text + sources).
2. You reply in English or Hinglish:

| You send | What happens |
|---|---|
| `approve 1` | Draft #1 posts at the next free 3 PM slot |
| `approve 1 3` / `approve all` | Several approved, scheduled on following days |
| `approve devops` | Approve by the first word of the subject |
| `change 2 thoda short karo, AWS ka example daalo` | Rewrites draft #2 and sends it again |
| `image 2` / `photo badlo 2` | New image design and headline for #2; the post wording stays exactly the same |
| `reject 3` | Drops draft #3 |
| `new` / `new kubernetes 1.35 pe post` | Makes a new draft now |
| `list` | Shows waiting and scheduled posts |
| *(send a photo)* | Becomes your photo on all images |

3. At 3 PM IST the approved post for today goes live and you get the link on Telegram.
4. At 12 PM IST you get a reminder if nothing is approved for today.

**Learning mode:** every approve, change and reject updates `data/learnings.md` (your style
memory), and your last approved posts are used as examples. The more feedback you give, the
better the drafts get.

**Topics** (rotating, edit in `config.yaml`): AI & IT news, Cloud (AWS / Azure / GCP),
DevOps tools, DevOps culture, IT infrastructure & software development, DevOps news &
innovation, Next Toppers (Digraj, Shobhit, Prashant). News posts use live web search and list
their sources so you can check them before approving.

## One-time setup (about 20 minutes)

### 1. Claude API key
Create a key at https://platform.claude.com (Settings → API keys). Each draft costs roughly
a few US cents to ~$0.30 with web search.

### 2. Telegram bot
1. In Telegram, open **@BotFather** → `/newbot` → copy the **bot token**.
2. Send `hi` to your new bot.
3. On your laptop: `pip install requests` then `python tools/telegram_chat_id.py <BOT_TOKEN>` → copy the **chat id**.
Only messages from this chat id are accepted.

### 3. LinkedIn token
1. Go to https://www.linkedin.com/developers/apps → **Create app** (it needs a LinkedIn Company Page; you can create a simple one for yourself).
2. In **Products**, add **Share on LinkedIn** and **Sign In with LinkedIn using OpenID Connect**.
3. In **Auth**, add redirect URL `http://localhost:8765/callback`. Copy Client ID and Client Secret.
4. On your laptop: `python tools/linkedin_auth.py <CLIENT_ID> <CLIENT_SECRET>` → log in → copy the token and person URN it prints.
The token lasts about **60 days**; run step 4 again and update the secret when the bot tells you posting failed.

### 4. GitHub secrets
Repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|---|---|
| `ANTHROPIC_API_KEY` | from step 1 |
| `TELEGRAM_BOT_TOKEN` | from step 2 |
| `TELEGRAM_CHAT_ID` | from step 2 |
| `LINKEDIN_ACCESS_TOKEN` | from step 3 |
| `LINKEDIN_PERSON_URN` | from step 3 |

### 5. Start
- Edit `config.yaml`: your exact job title, `about_me`, and the Next Toppers note.
- **Actions** tab → enable workflows → **LinkedIn agent** → **Run workflow**.
- Send your professional photo to the bot on Telegram.

## Notes
- **Public vs private repo:** this repo stores your drafts, photo and schedule in `data/` and `assets/`.
  If you make the repo private, GitHub's free plan gives 2,000 Action minutes/month, so change the cron in
  `.github/workflows/agent.yml` to `*/30 * * * *` to stay inside the free limit.
- Tagging people (e.g. @Digraj) needs their LinkedIn IDs, which the API can't look up. The post mentions them
  by name; you can add tags by editing the post on LinkedIn after it goes live.
- Run locally: `pip install -r requirements.txt`, set the same environment variables, then `python -m agent.main`.
