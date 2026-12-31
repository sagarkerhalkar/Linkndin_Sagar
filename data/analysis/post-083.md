# #83 Mutedchat build alerts (day 1)

https://www.linkedin.com/feed/update/urn:li:share:7543941477333200896/

Analysed 2026-12-31T13:00+05:30. Stats: n/a

*Hinglish summary: Hook solid hai, advice useful hai, bas body mein "culprit" ka problem pehle clearly batana tha.*

## Score
- **Hook: 7/10.** "if: always()" plus "trains your team to ignore" creates real tension. Repeating "one line" right away in the body wastes the second line.
- **Value: 8/10.** It gives a clear rule, the exact syntax, and a smart release-ping exception.
- **Originality: 7/10.** Alert fatigue is a familiar topic. Framing it as a single YAML line makes it feel fresh.
- **Reach potential: 6/10.** The audience is mostly GitHub Actions users, and the closing question invites only low-effort replies.

## What worked
- The concrete code (`if: failure()`) makes the fix copy-paste ready.
- "Green messages have turned into wallpaper" is a quotable line.
- The final insight, that an ignored alert creates false confidence, is the strongest idea in the post.

## What to improve
- "The culprit" of what? The symptom never appears, for example "Your team has muted the #builds channel." Add one line before naming the cause.
- Lead with the "worse than no alert" idea. It is your best line, and it is buried at the end.
- Make the question sharper: "What's the one alert your team secretly ignores?"
- No numbers are available for this post or his recent ones, so there is nothing to compare yet.

## Hashtags
- #DevOps and #CICD are good.
- #GitHubActions and #AlertFatigue are niche and small.
- Swap one of them for #SRE, #PlatformEngineering, or #SoftwareEngineering to reach a wider global audience.

## Next post idea
**Day 5: "Failure alerts on every PR? Still noise."** Show `if: failure() && github.ref == 'refs/heads/main'` so the channel fires only when the main branch breaks. Then show how to tag the commit author in the message. Close with: "Who should get paged, the team or the person who pushed?"
