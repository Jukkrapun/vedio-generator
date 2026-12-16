# 2026-12-16 Facebook AI label not found for posts due the same day

| | |
|---|---|
| Date | 2026-12-16 06:15 / 06:34 |
| Area | fb_suite (publish_fb) |
| Severity | medium (Reels were scheduled; label added by hand at 06:51) |
| Status | fixed |
| Commit | 0f871e9 |

## Symptom
Summary ❌ Facebook 20:00 + 22:00. Log: `post not in the calendar yet - waiting 60s` (repeated) then
`AI_LABEL_FAILED: no scheduled post at 2026-12-16 22:00 with caption '...'`. The calendar screenshot DOES show the tile.

## Cause
For a post due today the popup says "วันนี้ เวลา 22:00 น." instead of "16 ธ.ค. เวลา 22:00", so `date_texts()` never
matched. All earlier tests were scheduled for other days.

## Fix
`date_texts()` also accepts วันนี้/พรุ่งนี้ (Today/Tomorrow). Labels turned on with
`fb_suite.py --label "2026-12-16 20:00" --episode <ep>` (verified ON).

## How to recognise it again
`AI_LABEL_FAILED: no scheduled post at` while the calendar screenshot shows a tile at that time → compare the popup text
with `date_texts()`. Morning doctor reruns the label automatically.

## Prevention
Doctor (tools/doctor.py) retries the label; if Facebook changes the popup wording again, dump the dialog text
(`.build/fbdbg.py`-style: click the tile, print `[role=dialog]` inner_text).
