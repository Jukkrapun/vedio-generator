# 2026-12-13 YouTube title "#shorts" autocompleted to "#shortsyoutube"

| | |
|---|---|
| Date | 2026-12-13 06:05 |
| Area | publish_yt |
| Severity | medium (12:00 Short re-queued by hand, went out on time) |
| Status | fixed |
| Commit | 53eaafd |

## Symptom
Telegram "❌ ตั้งเวลา YouTube ไม่สำเร็จ", job 20261213-060007-piwx (my-friend/003):
`RuntimeError: title field mismatch - typed text went elsewhere?` want `... #shorts`, got `... #shortsyoutube`.
Screenshot `.ops/logs/publish_yt/20261213-060518-error.png` shows the hashtag suggestion list open.

## Cause
A title/description ending in `#tag` opens Studio's hashtag popup; moving to the next field picked the first suggestion.

## Fix
`close_hashtag_popup()` in tools/publish_yt.py types a space after the title and after the description
(no Escape: it can close the whole upload dialog). Job re-queued → https://youtube.com/shorts/P3FWy1S0kHE.

## How to recognise it again
`title field mismatch` / `description field mismatch` where "got" = "want" + extra hashtag letters.

## Prevention
`check_text()` still stops before anything is scheduled. TikTok had the same issue earlier (trailing space there too).
