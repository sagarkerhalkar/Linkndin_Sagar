# #43 Inode interview questions (day 1)

https://www.linkedin.com/feed/update/urn:li:share:7538430172069335040/

Analysed 2026-12-16T08:00+05:30. Stats: n/a

**Hinglish summary:** Content solid hai aur interview-ready bhi, bas pehli line "Day 2/10" hook ko waste kar rahi hai.

## Score
- **Hook: 6/10.** The real hook ("mv doesn't touch a single byte") sits below the series label, which is the line people actually see in the feed.
- **Value: 9/10.** Three accurate, testable answers with commands (`ls -i`, `lsof +L1`, `: >`, `umask 027`).
- **Originality: 7/10.** The df-vs-du ghost-space story is a real production pain, but the mv and umask questions are common interview fare.
- **Reach potential: 6/10.** The value is high, but the series format and tag overload limit discovery outside your current network.

## What worked
- You proved claims instead of just stating them. Showing the inode number staying the same is great teaching.
- The nginx log example is a real incident. Seniors will nod along and save the post.
- The Day 3 teaser builds a reason to come back.
- No analytics are available, so nothing can be compared against your other posts yet.

## What to improve
- Lead with the surprise and move "Day 2/10" lower: *"Renaming a 20 GB file takes 0 seconds. Moving it to /srv can take minutes. Here's why."*
- Add one line on `nginx -s reopen` vs reload. Experts will spot the gap.
- End with a question, for example "What's your weirdest disk-full story?", to drive comments.

## Hashtags
Ten is too many, and tags like #CloudComputing and #TechCareers are broad and noisy. Use 3–5 instead: **#Linux #DevOps #SRE #Bash #InterviewPrep**

## Next post idea
**Day 3: "Your first real script: a disk-space detective."** Start from the shebang line and `set -euo pipefail`. Then `chmod +x` a script that runs df, du, and `lsof +L1` and flags any deleted-but-open files. This ties Day 2's theory to a tool people can copy, and gives you a natural carousel or code screenshot.
