# Series: living-life (ใบเตยเล่าชีวิต)

Part of the channel **ตอนตีสอง**: adult-life thoughts at 2 a.m. — loneliness, friends drifting
apart, comparing yourself, living alone, overthinking. Short clips for Reels / TikTok / Shorts.

## Format spec

| Item | Value |
|------|-------|
| Aspect ratio | 9:16 vertical |
| Resolution | 1080x1920 |
| Max duration | 90 seconds (hard limit) |
| Target duration | ~20 seconds (4 segments) |
| Language | Thai |

## Voice & host

- ElevenLabs **Hammy** (`MYZYcGOqrkYQcwDunXl7`), `eleven_v3`, fallback edge-tts `th-TH-PremwadeeNeural`.
- Host ใบเตย speaks as a friend sharing, not a coach. At most one v3 tag per segment.

## Tone

- Name the feeling, reframe gently, give ONE small doable takeaway, close warm.
- Never: medical/mental-health diagnosis, money advice, mocking real people.

## First 2 seconds (data 2026-12-18 — binding)

Shorts stayed-to-watch is 23–36%, TikTok full-watch 0–8%: most leave at 0:01–0:02.
Lower priority since 2026-12-18 (10% of auto production).
- Line 1 = a concrete, specific moment ("เงียบจนได้ยินเสียงตู้เย็น"), not a general feeling. ≤ 10 words.
- `title` = that line; it is burned big on frame 0 (`"hook_text"` overrides).
- Image 1: a person close up, lit — no wide empty fields as the opener. Change the image by ~1.5 s.

## Clip structure

1. **Hook** (0–2s) 2. **Insight** 3. **Takeaway** 4. **Closing** (warm line)

## Visuals (image mode)

- Shared `image_style`: late-night cinematic film photography, dim warm lamp and soft window light, deep blue shadows with warm amber highlights, gentle grain, shallow depth of field, quiet and lonely but comforting mood.
- Night bedrooms, small apartments, windows, rain, empty streets. People from behind / out of focus; no readable text, no logos.

## Topic tracking & production

Read `catalog.md` and `ideas.md` first. `python tools/new_episode.py living-life <slug>` → fill
`episode.json` + `script.md` + `publish.md` → `python tools/produce.py <episode>`. Playlist: `ตอนตีสอง · เรื่องชีวิต`.
