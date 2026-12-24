# #67 Burntpan post-mortem survey (day 1)

https://www.linkedin.com/feed/update/urn:li:share:7541344340045107201/

Analysed 2026-12-24T09:00+05:30. Stats: n/a

*Hinglish summary: Hook aur kitchen analogy solid hai, par survey ka source missing hai aur git tip thoda basic lagta hai.*

## Score
- **Hook: 8/10.** "Ranked dead last" plus "not for the reason they'd give" creates real tension.
- **Value: 6/10.** The 48-hour runbook rule and "one name on one ticket" are useful. The `git log` tip is too basic for senior readers.
- **Originality: 7/10.** The kitchen-to-SRE mapping is fresh, and admitting he doesn't know about the freeze is rare and honest.
- **Reach potential: 6/10.** The timing fits Christmas week, but low holiday traffic and missing sources limit shares.

## What worked
- The contrarian framing ("the review isn't failing, the follow-through is").
- A concrete config change (`worker_connections 1024 → 4096`) instead of vague advice.
- An open question that's easy to answer in comments.

## What to improve
- **Cite the survey.** "IT leaders ranked…" and "46%" have no source, and senior readers will doubt them. One line naming the source fixes this.
- **Swap the git tip** for something sharper, like correlating deploys with alert timestamps.
- Point 5 runs long. Trim the binder metaphor.
- No numbers are available, so there's nothing to compare with his other posts.

## Hashtags
These are too narrow for global reach. #ITOps is small. A better mix: **#SRE #DevOps #IncidentManagement #EngineeringLeadership #Postmortem**

## Next post idea
**"January's first week: did the freeze stack the fires?"** He can share real incident counts from week 1 versus a normal week (his own data or anonymised reader replies) and answer the question he left open. It's a built-in sequel, and it pays off the honesty in this post.
