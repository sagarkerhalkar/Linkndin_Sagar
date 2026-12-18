# #47 Redirect trap conditions Day4 (day 1)

https://www.linkedin.com/feed/update/urn:li:share:7539200236464783361/

Analysed 2026-12-18T11:00+05:30. Stats: n/a

*Hinglish summary: Hook ekdum solid hai aur tips kaam ke hain, par aakhri grep wali line toot gayi aur hashtags zyada hain.*

## Score
- **Hook: 8/10.** "`[ 2 > 10 ]` says true and creates a file named 10" is surprising, specific, and easy to test yourself.
- **Value: 8/10.** All three myths are real production bugs, and the outputs (`1`, `2 0`, the zero-byte file) are accurate.
- **Originality: 7/10.** The topics are common, but the pg_dump example makes them feel real.
- **Reach potential: 5/10.** "Day 4/10" in a niche series reaches fewer non-followers.

## What worked
- Each myth follows the same pattern: belief, why it fails, then the fix. This makes the post easy to scan.
- The pg_dump case shows the risk in real life, not just in theory.
- The PIPESTATUS vs `pipefail` fix gives two options.

## What to improve
- **The last line is broken:** "So if grep -q can't tell…" reads like an editing mistake. Fix it to say: "`if grep -q` treats 'no match' (1) and 'error' (2) the same, as false."
- **The `-s` check is incomplete.** A dump that fails halfway leaves a non-empty file. Check the exit code first with `pg_dump ... || exit 1`, then use `-s`.
- **No numbers are available** for this post or the others, so I can't compare performance. Track impressions by hand from LinkedIn.

## Hashtags
Nine is too many. #CloudComputing, #TechCareers and #SoftwareEngineering are off-topic. Use: **#Linux #Bash #ShellScripting #DevOps #SRE**

## Next post idea
**Day 5: "Bash loops that silently lie":**
- `for f in $(ls)` breaks on filenames with spaces.
- `while read` without `-r` mangles backslashes.
- `cmd | while read` loses variables because the loop runs in a subshell.

This ties back to today's pipeline lesson.
