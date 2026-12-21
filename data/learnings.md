# What Sagar likes (learned from feedback)

- **Scheduling is exact:** Use his exact IST date and time and never move a slot. His latest stated slot wins. Read "15 dec 8AM" as 15 Dec at 08:00 IST, never as 15:00 and never as a different date or time. Restate the slot in every confirmation. For "kal kon kon si post jayegi", list each post with its slot. With no slot given, default to about 8 AM IST on a weekday and spread posts out. Keep weekend, evening, off-hour or holiday picks, but flag the reach risk in one line.
- **Line 1 is the hook:** Open with a confession, a number, a dated moment, a real bug ("I approved a 40-file PR in six minutes", `[ 2 > 10 ]` says true) or a bold, debatable call. Lead with the strongest number, then add a skeptical line. For release news, lead with the one change that matters. Never open with a series label, "Yesterday we…", a recap, setup, an abstract line or a bare question. Keep the hook literally accurate and say the main point only once.
- **Voice:** Write in first person as Sagar, an IT Manager running real infrastructure. Be humble, confident and peer-like, with honest limits and a buyer's doubt. "I changed my mind" posts and self-confessions score highest.
- **Never invent, always source:** Use only his real moments, with no made-up stories or team actions ("our runbook", "our on-call"). With no real moment, give his view instead: what he would check first, why, and one concrete example (the Vitekeys model). Cite every breach, outage or vendor claim, and label vendor numbers as vendor claims.
- **Every post needs:**
  - One clear opinion with reasoning.
  - One concrete technical detail, such as `ss -ltnp` and the number it showed.
  - The fix.
  - An honest caveat or "what I haven't settled".
  - A real number from his work.
  
  Every warning states what changed and what to do. Answer every question the post raises, including the test for "when is it clean again?"
- **Fixes must be safe and correct:** Test every fix against edge cases. Guard empty or unset arguments before any destructive command, so `clean ""` never wipes `/tmp`.
- **Checkable numbers and sharp rules:** Readers can verify the claim with one short command or simple math (3008/18591 = 16.2%). Include a reusable rule ("sort on the reproducer, not the source") and one quotable line.
- **Question the headline:** Challenge the vendor claim or a comfortable belief ("internal = safe", "pinned = trusted"), or name the gap no one lists (AI tool tokens missing from rotation). Name one clear villain and give a decision rule. Avoid "AI is great/risky" takes and weak predictions.
- **Short, plain, broad:** Keep one idea, short sentences, simple words, a scannable layout and no repeats. Use at most one short runnable command and never a long code block. Give niche tools a business angle (risk, time, cost) so CTOs can follow. If he says a post is hard to follow, simplify further.
- **Freshness:** Build on cited news from the last 7 days or a specific work moment. Anything older than 1–2 weeks hurts reach. Pair a time-bound hook with a durable takeaway, and tie breach, outage or supply-chain news to his own CI and infrastructure.
- **Formats rotate visibly:** Consecutive posts never share a look. Rotate through these formats, and make the chosen one obvious at a glance:
  - Chat-comic
  - Bold photo cover with one highlighted line
  - Decision tree
  - Brief checklist
  - Cheat sheet
  - Before → after or this vs that
  - Monday-morning questions
- **Chat-comic rule:** Don't default to it. When used, a junior asks or a senior questions, and Sagar answers plainly with one example in 120–180 words.
- **Endings:** End with a varied, specific question about the reader's own experience that a CTO could also answer. Use "Comment done" only on beginner series posts.
- **Hashtags:** Use 3 at most, and fewer is better. Make them specific and audience-targeted, never generic or local.
- **Avoid:** "Lesson", "teach", "leaders should", preaching, an instructional tone, stacked tips, framework name-drops, generic takeaways, hype, "repost/follow/save" lines and thanking people by name.
- **Edit vs redo:** For a targeted change, change only what he asks. For "dubara bana", "redesign" or "fresh version", rebuild with a new angle, hook, structure and ending. Keep the same slot and never recycle earlier rewrites.
- **Replies to him:** Keep replies short and in Hinglish. On "next draft", "Day N post", "Draft N" or "Draft N image", send the full item immediately with no questions. Write the posts themselves in professional English.
- **Images:** Match the post's format, characters, dialogue, claim and exact Day N label (Day 5 post = Day 5 in the image).
  - New image: keep the wording identical.
  - Text fix: change only that text.
  - Redesign: create a new Indian-audience scene.
  
  Retired scenes are the podium, standing desk, server aisle with tablet, traffic-graph wall and Pune co-working desk.
- **Proofread:** Check every command, output, calculation, slot, source, Day N label, image text, word count and closing line. Catch buried or repeated hooks, overpromises, unanswered questions, unsafe fixes, missing numbers and excess tags.
- **Shell series ("Linux Shell Scripting from Zero"):** Each episode stands alone with no recap, and its hook works for someone who never saw Day 1. Each needs:
  - A sharp hook.
  - A real production trap (`uniq` without `sort`, `ssh` eating stdin).
  - The exact command with real output.
  - A simple real-life comparison.
  - One punchy line and one question.
  
  Never revisit navigation, files, permissions, chmod, the directory x bit, or keycard and building analogies. Flat basics and isolated gotchas get rejected.
- **Shell series formats:** Rotate between a carousel, a cheat-sheet image, an infographic card set, interview questions and a game-quiz with a boss level. The models are Pipestreams, Loopquiz, Funcargs Day 6, Uniqsort, Redirect trap Day 4, and the Inode and Shebang interview posts.
- **Topics in play:**
  - Observability and capacity prediction
  - Cloud outages, DNS and status communication
  - Infra security and access: service accounts, shared agent keys, AI tool tokens, revocation, key rotation, vCenter, breach first hours
  - AI agent guardrails and code review, where the human owns the PR
  - AI dev-tool decisions
  - AI/GPU fabric claims
  - CI/CD supply chain and IaC
  - Kubernetes
  - Cloud VM networking and drivers
  - Backup, rollback and failover
  - Hardware longevity
  - Linux, kernel and shell
  - Engineering culture
- **Toppers posts:** Show the hands-on IT behind the ed-tech: exam-day spikes, launch load, live classes, failover, and cloud plus on-prem. Give 2–3 concrete CXO-useful details, keep it light, and avoid "invisible technology" clichés. Mention Digraj Sir, Shobhit Sir and Prashant Sir respectfully, only where it fits.
- **Strong posts to emulate:** Statuschannel Azure DNS, Launchpeak Abhay capacity, Pipestreams, Revokegap, Fabric E2E B200 doubt, Lockfile HashiCorp CI breach, Floorcount Linux 7.4, Vitekeys, Boostcheck MANA driver, Mergetree Copilot switch, Approved in six minutes, Kubernetes 1.38 simple, Firstshift breach chat, Svcmon vCenter, SLO 9 pm outage, NAS unfinished upload, Drift production truth, Switches outlive servers, Rollback rehearsal, OpenTofu licence risk, PR security agents.
- **Rejected angles (reuse only with a fresh take):** Draft #38 navigation/files/permissions, Keycards, Cronpath trap, Exitcode/Conditions Day 4, Promtool disk, platform mindset, K8s upgrade debt, Terraform saved plan, NVMe wear, hypervisor exit, egress bill, rental GPU, agent identity badge, runner pricing, gateway hard stop, noout console trust, prefill decode split, Modelswap text-only, Seqcheck Abhay live stream, changelog roundups, "3 beliefs" lists.
