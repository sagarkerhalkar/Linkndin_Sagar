# #50 Loopquiz bash boss level (day 1)

https://www.linkedin.com/feed/update/urn:li:ugcPost:7539989191422627840/

Analysed 2026-12-20T15:15+05:30. Stats: n/a

*Hinglish summary: Game wala format solid hai aur bugs bilkul real hain, bas hashtags kam karo aur weekday pe post karo.*

## Score
- **Hook: 8/10**: "Zero error messages" plus a challenge creates curiosity and makes people want to swipe.
- **Value: 9/10**: All 4 traps are accurate production bugs (literal `*.bak`, the subshell `count=0`, `ssh` eating stdin, `((count++))` killing `set -e`).
- **Originality: 8/10**: A gamified quiz with a boss level stands out from typical "loop syntax" carousels.
- **Reach potential: 6/10**: It went out Saturday at 15:15 IST, which is 4:45am in New York, during the holiday slowdown.

## What worked
- Asking for a score out of 4 in the comments is an easy, low-effort way to get comments.
- The short notes on glob, pipe and `set -e` let beginners play without boring seniors.
- The Day 5/10 label and the Day 6 teaser build a habit of following the series.

## What to improve
- Post Tuesday to Thursday, 18:30–20:00 IST, to catch the EU morning and US early risers.
- The post body is long. Cut it to the hook, one sample level and the call to action, and let the slides carry the code.
- Pin a comment with your own "I lost to the boss level once" story to start the thread.
- No analytics are available for this or your other posts, so track comment counts by hand to compare.

## Hashtags
Eight is too many, and #CloudComputing and #TechCareers are broad and off-topic. Use 4–5: **#Linux #Bash #DevOps #SRE #ShellScripting**.

## Next post idea
**"The boss level beat X% of you"**: share the score breakdown from the comments, then go deeper on `set -euo pipefail`. Cover 3 more silent traps: `local var=$(cmd)` hiding failures, `pipefail` with `grep -q`, and `set -e` being ignored inside `if` and functions.
