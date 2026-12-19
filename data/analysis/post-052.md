# #52 Kubernetes 1.38 simple (day 1)

https://www.linkedin.com/feed/update/urn:li:ugcPost:7539668292429357056/

Analysed 2026-12-19T18:00+05:30. Stats: n/a

**Hinglish summary:** Timely aur useful post hai, but hook generic hai aur swap wali warning adhoori hai.

## Score
- **Hook: 5/10.** "K8s 1.38 is out, 69 changes" reads like a changelog. The real hook (resize without restart) is buried.
- **Value: 7/10.** The YAML snippet and plain explanation are helpful. The swap line says "read it" but not what changed.
- **Originality: 5/10.** Most people post release roundups this week. Your angle of "the one I'd check first" helps a little.
- **Reach potential: 6/10.** The topic is timely and has a clear closing question, but the opening won't stop the scroll.

## What worked
- You picked one feature instead of listing all 69.
- The YAML is short and readable.
- The closing question invites real practitioner debate.

## What to improve
- Open with the pain: *"Resizing a Pod used to mean restarting it. Not anymore."*
- Explain the swap change in one line, or drop it.
- Add requests, not just limits. Seniors will notice they are missing.
- The `kubectl get nodes` block adds little. Use the space for a resize command instead.
- No analytics exist for this post or your others, so no comparison is possible.

## Hashtags
Ten is too many. #Technology, #TechNews and #CloudComputing are broad and add noise. Use 4–5 instead: **#Kubernetes #DevOps #SRE #PlatformEngineering #CloudNative**.

## Next post idea
**"I resized a running Pod's CPU. Restart count: 0."** Run a live demo on a 1.38 cluster: apply pod-level limits, patch them through the resize subresource, then show before and after `kubectl get pod` output with RESTARTS at 0. End with one gotcha you hit. Check the exact syntax against the 1.38 docs first.
