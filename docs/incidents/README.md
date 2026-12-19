# Incident log

One file per problem: `YYYY-MM-DD-<slug>.md` from `_template.md`. Write it **after the fix is confirmed** (symptom,
cause, fix, the exact error text to recognise it, prevention). The morning doctor (`tools/doctor.py`) gives this
folder to Claude so a known problem is matched to its past fix.

| Date | Incident | Area | Status |
|---|---|---|---|
| 2026-12-18 | [Two host workers - live jobs marked failed](2026-12-18-duplicate-workers.md) | worker | fixed |
| 2026-12-18 | [Renders failed - images missing (Codex quota)](2026-12-18-render-missing-images.md) | produce / render | fixed |
| 2026-12-18 | [TikTok views stuck at 0 / frozen](2026-12-18-tiktok-stats-only-newest.md) | scout tiktok stats | fixed |
| 2026-12-16 | [FB AI label not found for same-day posts](2026-12-16-fb-ai-label-same-day.md) | fb_suite | fixed |
| 2026-12-16 | [Long-form playlist not found](2026-12-16-long-playlist-not-found.md) | publish_yt --long | fixed |
| 2026-12-13 | [YouTube "#shorts" autocompleted](2026-12-13-yt-hashtag-autocomplete.md) | publish_yt | fixed |
| 2026-12-13 | [ElevenLabs API key cap](2026-12-13-elevenlabs-key-quota.md) | tts | fixed (owner) |
| 2026-12-13 | [Claude 5-hour limit](2026-12-13-claude-5h-limit.md) | worker claude | workaround |
