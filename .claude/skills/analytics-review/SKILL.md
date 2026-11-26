---
name: analytics-review
description: Reviews post results from episode.json "posts" across series. Ranks clips by completion rate, rewatches and shares/saves (not likes or views), compares posting slots, and recommends which clips to remake (part 2 / same hook), which slots to drop, and which topics to drop. Use when the user reports results, asks how clips or slots perform, plans remakes, or at the end of the 2-week slot test (~2026-12-06).
---

# Analytics Review

## Evidence base (verified 2026-11-26, deep research)
- TikTok: watch time, rewatches and shares outweigh likes/follows. A high like count alone does not push a clip (Buffer).
- Shorts: viewed-vs-swiped + satisfaction. A short clip finished > a long clip abandoned (Metricool).
- Frequency correlates with views per post on TikTok (Buffer: +17% at 2-5/wk, +29% at 6-10, +34% at 11+). Shorts per-post results are best at 2-4/wk, but more volume still adds total views. **Correlational only — judge from our own data.**

## Data
- Source: every `content/*/episodes/*/episode.json` → `posts[]` (platform, date, time, url, views, likes, saves, optional shares, comments, completion/avg_watch, version). Skip `poc*` series.
- Missing metrics → list them as "needs input" and ask the user to read them from the platform's analytics. Never invent numbers. A 0 value under 48 h old = too early, not a flop.

## Metrics (in this order)
1. **Completion rate** (or avg watch % of length). Under ~30% = the format/hook isn't working (channel rule).
2. **Shares + saves per 1k views.**
3. Rewatch signal (avg watch > 100%, or TikTok "watched full video").
4. Views only for context. Likes last.

## Analyses
- **Clip ranking** per platform: table | episode | slot | views | completion | (shares+saves)/1k | verdict.
- **Slots:** group by platform × time (TikTok 12/19/22, Shorts 12/20, FB 20/22, YT long 21). Compare medians, not single hits. Flag slots with n<4 as "not enough data".
- **Topics/series/hooks:** group by series and tags (from catalog.md) to find winning angles.
- **Versions:** if `version` differs (image/video/tiktok hook), compare the takes.

## Recommendations (always end with these)
- **Remake:** top clips → part 2 / same hook new topic / `--tiktok` hook variant (topic posts once per platform).
- **Drop:** slots or topics consistently in the bottom group (only after the 2-week test ~2026-12-06, and only with n≥4).
- **Next slot plan:** which ready clip goes in which slot (22:00 = strongest).
- Reply to the user in Thai; numbers in tables.
