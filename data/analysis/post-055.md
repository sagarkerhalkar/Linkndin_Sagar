# #55 Funcargs Day 6 bash (day 1)

https://www.linkedin.com/feed/update/urn:li:share:7540317588288000000/

Analysed 2026-12-21T13:00+05:30. Stats: n/a

**Hinglish summary:** Solid practical post hai, quoting wala hook strong hai, bas fix #3 abhi bhi `clean ""` pe /tmp uda sakta hai.

## Score
- **Hook: 8/10.** "1 filename in, 2 files out" is concrete and creates curiosity. But it's really 2 *lines* out, not files, so it slightly overpromises.
- **Value: 8/10.** These are four real production bugs with runnable before/after code. Very skimmable.
- **Originality: 6/10.** Quoting `$@` and using `local` are classic Bash tips. The framing is fresh, but the content is familiar.
- **Reach potential: 6/10.** Series Day 6 posts reach fewer people unless each one stands alone. This one mostly does.

## What worked
- The bug comes first, then the fix: "logic fine, input breaks it" is a sharp takeaway.
- The actionable CTA ("grep for unquoted $@") gives readers something to do today.
- Showing the real output (Q3 / report.pdf) makes the bug undeniable.

## What to improve
- **Fix #3 is incomplete.** `clean ""` passes `$# -eq 0` and still runs `rm -rf "/tmp/"`. Use `${1:?usage: clean <dir>}` or `[ -n "$1" ]`. A Bash expert will spot this in the comments, so pin a correction.
- In `log()`, use `"$*"` instead of `$1`. As written, `log backup started` only logs "backup".
- Change the hook to "1 filename in, 2 names out" so it stays accurate.
- Add a question at the end ("Which of these bit you?") to drive comments.

## Hashtags
Nine is too many. #CloudComputing and #TechCareers are off-topic. Use: **#Bash #Linux #DevOps #ShellScripting #SRE**.

## Next post idea
**"The 3-line header every production Bash script needs."** Cover `set -euo pipefail`, `IFS`, and `trap cleanup EXIT`, with one before/after bug for each. Open with the `clean ""` edge case from Day 6 as a callback. This adds credibility and owns the mistake.

No analytics are available, so I can't compare this post with his others.
