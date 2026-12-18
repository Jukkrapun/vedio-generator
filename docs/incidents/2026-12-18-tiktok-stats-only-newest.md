# 2026-12-18 TikTok views stuck at 0 / frozen

| | |
|---|---|
| Date | 2026-12-18 (found during a stats check) |
| Area | scout (scout_sources.tiktok) / verify_posts.tiktok_rows |
| Severity | medium (wrong data for slot/series decisions, no post affected) |
| Status | fixed |
| Commit | d9c8053 |

## Symptom
TikTok median views across 74 posts = 0. Posts before 2026-12-10 had `views: 0` and no `stats_at`; later posts
kept the value from their first 1-2 days (e.g. my-friend 004 showed 7, real 572).

## Cause
`tiktok_rows()` read only the rows TikTok Studio -> Content renders on load (~10 newest). The list is
virtualised and lazy-loaded, so older posts were never matched and their stats were never written or refreshed.

## Fix
`tiktok_rows(max_rows)` scrolls the list in 700 px steps and keeps every row seen on the way (rows leave the DOM
when scrolled past); `scout_sources.tiktok` asks for `STATS_DAYS * 4` rows. One-off backfill with a 40-day window
wrote real stats into 71 of 74 posts.

## How to recognise it again
TikTok posts older than ~4 days with `views` unchanged since their first `stats_at`, or `"matched N"` far below the
number of TikTok posts in the window.

## Prevention
Compare the number of matched TikTok rows with the posts in the window; if far lower, check the Studio list
layout (TikTok may change it).
