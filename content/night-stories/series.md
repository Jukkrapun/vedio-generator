# Series: night-stories (เรื่องเล่าตอนตีสอง / 2 A.M. Stories)

Long-form YouTube stories for the channel **ตอนตีสอง**. Quiet fictional stories that ใบเตย narrates,
for people who can't sleep. **Mode `story` only.** Every episode = one Thai video and one English video
made from the same images. Plan: `docs/long-form/PLAN.md`.

## Format spec

| Item | Value |
|------|-------|
| Aspect ratio | 16:9 horizontal, 1920x1080 |
| Target duration | 8–15 min (POC 3 min), no hard limit |
| Images | 1 per ~20–40 s, several segments may share one `image` |
| Languages | `th` + `en` in one episode.json (`text: {"th", "en"}`) |
| Output | `output/night-stories/<ep>-story-th.mp4` / `-story-en.mp4` (+ `.chapters.txt`) |

## Voice

- **TH (user's pick 2026-11-23):** ElevenLabs **Mind** `gbZNaSxK771GgOTJIKRB`, `eleven_v4`, default settings
  (voice test: `content/poc/sound/episodes/004`). Fallback edge `th-TH-PremwadeeNeural` -10%.
- **EN (user's pick 2026-11-23):** ElevenLabs **Arabella** `Z3R5wn05IrDiVCyEkUrK` (Mysterious and Emotive, US), `eleven_v3`,
  default settings (voice test: `content/poc/sound/episodes/009`). Fallback edge `en-US-AvaNeural` -8%.
- A 10 min episode is about 5k chars (TH) / 7k chars (EN).

## Writing

- Fictional, everyday, late-night: convenience stores, last trains, rain, unsent letters, old flats.
  No real people, no horror gore, no medical/money advice.
- Slow pace and short sentences. One segment = 1–3 sentences (~10–20 s). `"\n"` forces a subtitle break.
- English is a natural **rewrite**, not a word-for-word translation. Names/places may be localized.
- **Bedtime story format (user's decision 2026-11-24, from 004 night-train on):** the story should
  lull people to sleep, not keep them guessing. Episodes 001–002 used the older "small mystery" style.
  - **Audience (user, 2026-11-26): people who stay up late, watching at 21:00.** Topics start from their own
    nights (can't stop scrolling, "I'll sleep early tonight", work chats, living alone). Generic cozy/folk settings
    (grandma's house, bakeries, lighthouses) were rejected. The user wants **stress relief through light comedy**.
  - **Main line from 006: "คืนนี้นอนเร็วแน่นอน"**, a recurring light comedy with ต้นกล้า `tonkla`
    (plan + fixed open/close: `tonkla.md`). Clean-line webtoon look, `"characters": ["tonkla"]`.
    **Length 6–8 min** for this comedy line (user, 2026-11-26): comic timing beats padding; #1 = 6.8 min.
  - **Main line from 012 (user, 2026-12-03): Thai folk tales (นิทานพื้นบ้านไทย)**, starting with ศรีธนญชัย.
    Public-domain tales retold in our own words (never copy a book/cartoon/TV version or its character designs);
    soften cruelty for bedtime; no ghost tales. Look: soft Thai-mural-inspired storybook gouache
    (`style_anchor: false` until `style-anchor-folk.png` exists). Backlog in `ideas.md`.
    Framing (user, 2026-12-04: "ภาพติดขอบเกินไป"): `"parallax": {"margin": 0.04, "zoom": 0.05, "pan": 0.015}`
    (default margin 0.18 cropped too much) + image_style asks for empty space around characters.
    **Thai only from 016 (user, 2026-12-04):** `languages` has only `th`, segments `text: {"th"}`; English later.
  - **Main line from 022 (user, 2026-12-13): "ไอ้เพื่อนรัก: เอาตัวรอดตอนตีสอง"** — long-form spin-off of the
    my-friend shorts (the channel's best performer; folk tales got 0–7 views per episode, the relatable tonkla
    episodes 30–90). **Entertainment format, NOT the bedtime rules above** (no lullaby ending, comedy beats allowed,
    a light twist is fine). Best friends แบงค์ `bank` (deadpan) and ก้อง `kong` (hype) survive everyday Thai adult
    life at 2 a.m. (money running out, wedding envelopes, the boss's late LINE, nosy relatives, a pyramid-scheme
    friend) plus occasional **comedy ghost** episodes (never scary for real, no gore/jump-scare images; the
    "ghost" has an ordinary explanation or is gentler than the boys). Ends with one short warm line between them.
    - 6–8 min, **Thai only**, mode `story`, 16:9. Each segment sets `"speaker": "bank"|"kong"` (their voices from
      `character.json`); narration segments without speaker use the TH voice (Mind) as narrator ใบเตย.
    - Look = the my-friend caricature digital painting (big heads), wide 16:9: `"characters": ["bank", "kong"]`,
      `"image_refs": ["content/my-friend/style-anchor.png"]`, `"style_anchor": false`; vary location/light per
      episode (art-director anti-repetition).
    - Several mini-gags per episode: setup → 3–4 escalating beats → reversal → warm closer. Chapters per beat.
    - No real people/brands, no real financial/legal/medical advice (it is comedy, not a guide), no politics.
    - Playlist **`ตอนตีสอง · ไอ้เพื่อนรัก เอาตัวรอดตอนตีสอง`**: the first episode sets `"youtube_playlist"` to it
      in episode.json (publish_yt.py --long creates it); later ones inherit it automatically.
  - Lots of sense detail: sounds, smells, warm light, blankets. A repeated sound motif works well (e.g. "กึก… กัก…").
  - No shocks, no strong twist. The turn is a gentle reframe at about 70% of the story.
  - Pace slows in the second half: shorter lines, `pause_sec` about 1.0.
- Structure: calm hook (result first is fine: "คืนนั้นเป็นคืนแรกที่ฉันหลับสนิท") → journey/place with
  small gentle people → soft reframe → morning/arrival → a closing part spoken to the listener that ends
  in a lullaby ("…หลับฝันดีนะ"). **No comment question at the end of the video.** The invitation to
  comment goes in the description.
- Story-hook-framework for this series: hook and open loop still apply. The 3–5 s visual change does
  NOT apply (1 image per 20–40 s, alternate framing instead). The climax is a soft Kishōtenketsu reframe,
  never a cliffhanger.
- `chapter` on the first segment of each part (the first is always at 0:00).

## Visuals

- Shared `image_style` (in `_template/episode.json`): cinematic night film still, wide 16:9.
- People from behind / far / out of focus; no readable text or logos.

## Publishing

- Playlists: TH `ตอนตีสอง · เรื่องเล่าก่อนนอน`, EN `2 A.M. Stories`. Same channel for now.
- Set video language + title/description language per video. Tick "Altered content".
- Paste `.chapters.txt` into the description.

## Production

`python tools/new_episode.py night-stories <slug> --mode story` → fill episode.json + script.md +
publish.md → `python tools/produce.py <episode>` (images → voice per language → render both).
`python tools/render_story.py <episode> --lang en` renders one language only.
