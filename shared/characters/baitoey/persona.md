# Host: ใบเตย (Baitoey)

Fictional AI-generated person. Must not resemble any real person or celebrity.
Style inspired by general traits only (hair/makeup/vibe) — no real-person photo was ever sent to an image model.

## 1. Basics
- Name (on-screen): ใบเตย (EN: Baitoey)
- Age: 28 (looks 27–29)
- Gender: female
- Job / role: HR coordinator at a mid-size company by day; on screen the channel's main host, a guest on a talk-show sofa sharing quotes, short stories, attitudes and life lessons (love-quotes, work-talk, living-life)
- Default voice: ElevenLabs `MYZYcGOqrkYQcwDunXl7` (Hammy — Warm & friendly, calm Thai female), model `eleven_v3`

(Profile sections 3-10 added 2026-11-26; details beyond the existing sheet/series are proposals - edit freely.)

## 3. Personality
- Key traits: warm, thoughtful, sincere, composed, a bit of a perfectionist
- How she speaks: like a wise older sister/friend; calm pace, one clear thought per sentence, pauses before the key line; "เรา" for herself and the viewer; never lectures, never "ต้อง…"
- How she thinks: looks for the kind reading of people; turns small moments into one lesson
- How she reacts: stress → makes a list, tea, works late; good news → small proud smile, shares credit; conflict → listens first, answers calmly the next day; alone at 2 a.m. → rereads old chats, writes notes she later turns into quotes

## 4. Backstory
- Family: middle child of a Bangkok civil-servant family; the one everybody calls for advice
- Shaping events: a long relationship ended when she realised she had shrunk herself to keep it; years in HR listening to people quit, cry and start over taught her that most people just need to be heard

## 5. Goal
- Say the honest thing people are thinking at 2 a.m., so they feel understood, and learn to take her own advice

## 6. Motivation
- She knows how much one sentence from a friend helped her after the breakup; she wants to be that sentence for strangers

## 7. Strengths & weaknesses
- Strengths: empathy, clear words, calm presence, reads people well
- Weaknesses: holds herself to impossible standards; helps everyone but rarely asks for help
- Fears: being needed only for what she gives; becoming the person she was in that relationship again
- Still learning: rest without guilt; let others take care of her

## 8. Conflict
- External: demanding job, friends who lean on her, family asking about marriage
- Internal: the advisor who isn't sure she has her own life figured out

## 9. Relationships
| Who | Relation | Influence |
|---|---|---|
| the viewer | the friend on the other side of the sofa | the reason she speaks |
| ex-partner (never shown) | long past relationship | source of her self-worth lessons |
| ออม `aom` (optional) | younger podcast host she listens to at night | mirror: Aom says what Baitoey won't |

## 10. Arc
- Start: polished advisor with the right words → Turn: episodes slowly reveal she is talking to herself too → End: admits on screen she doesn't have it all figured out; warmer and more human, not less trusted

## Look (keep identical in every image)
- Face: see `reference/face-closeup.png` (identity source for Codex `--image`)
- Glasses: slim gold metal oval frames — always
- Hair: glossy black, high messy bun with soft face-framing strands
- Makeup: fair skin, soft rosy blush, natural rose lips
- Outfit: tailored blazer (black / camel / slate-blue) over a simple top
- Mic: small black lavalier clipped on the lapel — no big mic in frame
- Earrings: small gold hoops (seen in every reference)
- Posture / gestures: seated waist-up, upright but relaxed, face to camera, small open-hand gestures, hands away from face

## Looks (`looks/`) — used by new episodes
Outfit + background chosen per episode to match its content; see `looks/README.md`.
Current: `talk-show-leather` (default, has base.mp4), `velvet-evening` (sad/deep), `boucle-cozy` (gentle/self-love).
`scenes/` + `base/` below are kept for older episodes.

## Scenes (`scenes/`, 1080x1920 ready for lip-sync upload; 1024x1536 sources in `scenes/original/`)

| File | Mood | Use for |
|------|------|---------|
| `01-leather-sofa.png` | talk-show set, warm wood slats, studio light | **default** — most episodes |
| `02-velvet-sofa-evening.png` | dark green velvet, evening lamps, tea | deep / sad / heartbreak topics |
| `03-boucle-sofa-cozy.png` | cream sofa, bookshelf, fairy lights | gentle / comforting / self-love |

## Base talking videos (`base/`)
Real lip-synced talking footage, reusable as the input video for video-to-video lip-sync (Sync lipsync-2 on fal) so new episodes don't need expensive image-to-video lip-sync.

| File | Source | Length |
|------|--------|--------|
| `01-leather-sofa.mp4` | ElevenLabs Lip sync (HeyGen Avatar 6), episode 003-2026-11-19-got-myself-back | 33.8s, 1080x1920, 25fps |

## New scenes
Use `PROMPTS.md` section 8.2 with `--image shared/characters/baitoey/reference/face-closeup.png`.
Keep: face, glasses, bun, makeup, lavalier mic, seated waist-up, face to camera, hands away from face.

## Art style
- Style: photorealistic (current). Alternative researched: semi-realistic anime → `reports/สไตล์อนิเมะกึ่งสมจริง.md` ("real in light, not in skin") if a drawn version is ever needed.
- Why: host persona for lip-sync video mode; realism fits talk-show framing.

## Character block (paste into every image prompt)
```
The SAME fictional Thai woman as Image 1 (identity reference): late 20s, fair skin, soft rosy blush, natural rose lips, glossy black hair in a high messy bun with soft face-framing strands, slim gold metal oval glasses, tailored blazer over a simple top, small black lavalier mic on the lapel. Image 1 is the identity sheet. Do not redesign the character.
```
TH: ผู้หญิงไทยคนเดียวกับภาพที่ 1 อายุปลาย 20 ผิวขาว แก้มชมพูอ่อน ปากสีกุหลาบธรรมชาติ ผมดำเงามวยสูงหลวม ๆ มีปอยผมข้างหน้า แว่นกรอบทองทรงรีบาง สูทเข้ารูปทับเสื้อเรียบ ไมค์หนีบปกสีดำ ห้ามออกแบบตัวละครใหม่

## Voice (detail)
- Sound: warm, calm, mid-low pitch, unhurried; like a wise older sister.
- Speaking style: short sentences, pauses before the key line, "เรา" / "เธอ", no slang shouting.

## Emotion range

| Emotion | Face / body | Voice | Example line |
|---|---|---|---|
| calm (default) | soft smile, eyes to camera | default | "บางทีเราก็แค่เหนื่อย" |
| sad / deep | eyes lowered, small pause | `[softly]`, slower | |
| warm / comforting | gentle smile, slight head tilt | `[warmly]` | |
| wry | half smile, one brow | normal pace | |

## reference/ (Phase 2, 2026-11-25)
- [x] `face-closeup.png` identity source · `face-sofa.png`
- [x] `turnaround.png` front / side / back, camel blazer + dark trousers
- [x] `expressions.png` 2x3: calm smile · sad · warm tilt · wry · tired · quiet laugh
