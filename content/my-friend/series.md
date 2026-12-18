# Series: my-friend (เพื่อนกวนตอนตีสอง)

Part of the channel **ตอนตีสอง**: two best friends, แบงค์ and ก้อง, trolling each other at 2 a.m.
on a casual trip / night market / hotel balcony. Comedy duo dialogue for Reels / TikTok / Shorts.
Created 2026-12-07.

## Format spec

| Item | Value |
|------|-------|
| Aspect ratio | 9:16 vertical, 1080x1920 |
| Max duration | 90 s (hard limit) |
| Target duration | 20–35 s (6–10 short lines) |
| Language | Thai |
| Mode | `image` + parallax, subtitles lower third |

## Characters & voices

| Speaker key | Character | Role in the joke | Voice |
|---|---|---|---|
| `kong` | ก้อง — afro, lanky, hype | starts the dumb idea / wild theory, big reactions | ElevenLabs Mr. Thanakarn `aTRclOLKHVr9IdEjKoBd`, v4 |
| `bank` | แบงค์ — round face, deadpan smug | shoots it down with flat logic, one-line comebacks | ElevenLabs Bankky `RwilAvCC3o05RLuACpAn`, v4 |

- Bibles: `shared/characters/bank/`, `shared/characters/kong/` (locked looks, expressions, refs).
- Every segment has `"speaker": "bank" | "kong"` → `tools/tts.py` uses that character's voice
  from `character.json` (added 2026-12-07). No `narrator`.
- Images: episode `"characters": ["bank", "kong"]` attaches both identity sheets;
  `"style_anchor": true` attaches `content/my-friend/style-anchor.png` (duo at the night market).
  Each image prompt says WHO is in frame and their expression from the expression sheets.

## Tone

- Both troll each other; it's banter between best friends, never cruel. Clean language
  (เรา / นาย, no กู/มึง, no swearing) so it's safe on every platform.
- Everyday adult-life topics (money at month end, overthinking, travel plans, dating apps,
  work, sleep) — never real people, brands, politics or religion.
- The channel's late-night honesty stays in ONE line: the ending may turn briefly sincere, then
  a last troll beat. Comedy first.

## First 2 seconds (data 2026-12-18 — binding)

Viewers leave at 0:01–0:02 (TikTok full-watch 1–8%). What held them: 7-Eleven 68% stayed on Shorts,
countdown-300 23% full-watch on TikTok — both a **bet/rule with a loser who pays**, said in line 1.
- **Main format = the bet** ("ใคร…สุด คนนั้นจ่าย/เลี้ยง/ต้อง…"). Line 1 = the whole rule, ≤ 10 words.
- `title` = the rule too: it is burned big on frame 0 (`render_reel.py` hook title; `"hook_text"` overrides).
- Image 1: close-up, big face, clear action + the object of the bet in frame, bright — never dark or wide.
- Image 2 by ~1.5 s (reaction close-up of แบงค์).
- Weak opens to avoid: a list ("เป้าหมาย 20 ข้อ" → 1.7%), a theory without stakes (fast-reply 35%).

## Clip structure (Kishōtenketsu-style twist, see `story-hook-framework`)

1. **Hook (0–2 s)** — ก้อง drops an absurd claim/question ("เดี๋ยว ๆ ฟังก่อน…").
2. **Push-back** — แบงค์ flat logic, one line.
3. **Escalation** — ก้อง doubles down with a worse theory (2–4 quick lines).
4. **Twist** — the theory accidentally lands / แบงค์ gets caught doing the same thing.
5. **Button** — one deadpan line or a tiny honest 2 a.m. beat + last troll.

Lines are short (≤ 12 words), one speaker per segment, ≤ 1 audio tag per line.
Pauses: `pause_sec` 0.3 — banter is fast; put the pause before the punchline.

## Visuals (image mode)

- Shared `image_style` (in `_template/episode.json`): painterly digital caricature, soft brush,
  warm string lights + soft neon bokeh at night, casual-trip settings.
- New image when the speaker or the reaction changes (≤ 4 s per image). Alternate:
  two-shot · close-up of the speaker · reaction close-up of the listener (reaction shots sell jokes).
- Locations rotate per episode (night market, hotel balcony, beach at night, 7-Eleven,
  bus seat, tent) to avoid YouTube "repetitive content".
- No text in images; Thai text only as subtitles.

## Topic tracking & production

Read `catalog.md` and `ideas.md` first. `python tools/new_episode.py my-friend <slug>` → fill
`episode.json` + `script.md` + `publish.md` → `python tools/produce.py <episode>`.
Playlist: `ตอนตีสอง · ไอ้เพื่อนรัก`. Good for daytime test slots (TikTok 12:00 / 19:00, YT 12:00).
