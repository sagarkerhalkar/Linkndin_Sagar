# #60 Uniqsort adjacent duplicates trap (day 1)

https://www.linkedin.com/feed/update/urn:li:share:7540679967714639872/

Analysed 2026-12-22T13:00+05:30. Stats: n/a

**Hinglish summary:** Solid teaching post, hook mein real-world pain hai, but ending same baat repeat karti hai aur hashtags bahut broad hain.

## Score
- **Hook: 7/10.** "One IP looks like a crowd" is a vivid, real bug. The opening `cat | uniq -c` line is a little cryptic for scrollers.
- **Value: 8/10.** The demo shows the bug, the fix, and a production one-liner with each step explained.
- **Originality: 6/10.** `sort | uniq -c` is classic. The receptionist analogy and the 404-log angle lift it.
- **Reach potential: 5/10.** It is a niche series post with code-heavy text. It will get saves but limited reach outside DevOps.

## What worked
- Showing the wrong output next to the right output makes the lesson stick.
- The ✅ breakdown of the awk pipeline is beginner-friendly.
- The Day 8 teaser keeps series readers coming back.

## What to improve
- The "crowd of small visitors" line appears twice. Cut the last paragraph or end with a question instead, like "What's your go-to log one-liner?"
- `cat file | uniq -c` is a "useless use of cat" that pros will notice. Use `uniq -c access.log`.
- Mention `sort -u` vs `uniq`, or `sort | uniq -d` for duplicates only. Both are quick wins for comments.

## Hashtags
Nine is too many. #CloudComputing, #TechCareers and #SoftwareEngineering are off-target. Use 4–5 instead: **#Linux #Bash #DevOps #SRE #Nginx**.

## Next post idea
**Day 8:** Extend this same 404 pipeline.
- `... | tee top404.txt` saves the result while still printing it.
- `2>/dev/null` hides permission errors.
- `| awk '{print $2}' | xargs -I{} whois {}` looks up each IP.

Using one running example across the days turns the series into a mini log-triage toolkit people will bookmark.
