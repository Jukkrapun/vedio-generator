# ต้นกล้า (Tonkla) — lead of the night-stories comedy series "คืนนี้นอนเร็วแน่นอน"

Fictional, original character. Must not resemble any real person, celebrity or existing famous character.
Created: 2026-11-26 · Used in: night-stories (series plan: `content/night-stories/tonkla.md`)

## Identity
- Name (on-screen): ต้นกล้า (EN: Tonkla)
- Age: 28
- Role / job: office worker (marketing coordinator), lives alone in a small rented condo in the city
- Personality (3–5 words): well-meaning, easily distracted, optimistic, mildly dramatic, kind
- Backstory: Every evening he promises himself "tonight I'll sleep at ten, for sure", and every night something tiny and silly
  keeps him up until 2 a.m. He is not sad about it; he is the hero of his own very small adventures.
- Relationships: พี่หนาม (Pi Nam), a small round cactus in a pot on his desk, is his only roommate and silent judge.
  His mother sends voice messages at 6 a.m. Colleagues appear only as chat bubbles (no faces).

## Art style
- Style: clean-line webtoon → report: `reports/สไตล์เว็บตูนการ์ตูนเส้นสะอาด.md`
- Why it fits: comedy lives in readable facial expressions and props; flat clean colour stays sharp on phones and
  compresses well on YouTube; one image = one beat, like a webtoon panel. Also clearly different from 004 (photoreal)
  and 005 (gouache storybook).
- Rejected: chibi (too childish for a 28-year-old's work worries), 3D cartoon (risk of glossy "AI-Pixar" look),
  semi-real anime (slower expressions, less comic).
- Style rules: clean uniform dark-brown lineart, consistent line weight, flat cel shading with at most one hard-edged
  shadow tone, solid fills, generous negative space, no gradients, no painterly texture, no photorealism.
  Palette: cream `#F4EBDD`, terracotta `#D9825B`, teal `#3E7C7B`, lamp yellow `#F2C14E`, line `#3A2E2A`;
  night is shown with a muted dusty-blue window `#6F8AA8`, not a dark navy frame.

## Look (locked — repeat verbatim, never redesign)
- Body / proportions: slim, average height, slightly hunched "phone posture", normal adult proportions (about 7 heads)
- Face: soft oval face, round thin-framed glasses, small dot-like eyes behind them, expressive eyebrows, small mouth
- Hair: short messy black hair with ONE tall curly cowlick sprouting up from the crown like a seedling (signature)
- Skin: light tan
- Default outfit: oversized faded mustard-yellow hoodie, grey sweatpants, mismatched socks (one teal, one terracotta)
- Signature details: the seedling cowlick; round glasses; mismatched socks
- Never: realistic skin texture, a beard, a different hairstyle, a different hoodie colour

## Character block (paste into every image prompt)
```
Tonkla: a 28-year-old Thai office worker drawn in clean-line webtoon style, slim with a slightly hunched phone posture, soft oval face, round thin-framed glasses, small dot-like eyes, expressive eyebrows, short messy black hair with ONE tall curly cowlick sprouting up from the crown like a seedling, light tan skin, oversized faded mustard-yellow hoodie, grey sweatpants, mismatched socks (one teal, one terracotta). Image 1 is the identity sheet for this character. Do not redesign the character.
```
TH (for review in the web):
```
ต้นกล้า: พนักงานออฟฟิศชาวไทยอายุ 28 วาดสไตล์เว็บตูนเส้นสะอาด รูปร่างผอม หลังค่อมนิด ๆ แบบคนก้มดูมือถือ หน้ารูปไข่นุ่ม ๆ แว่นกลมกรอบบาง ตาเล็กเป็นจุด คิ้วแสดงอารมณ์ชัด ผมดำสั้นยุ่ง มีผมชี้ขึ้นหนึ่งปอยตรงกลางหัวม้วนเหมือนต้นกล้า ผิวสีแทนอ่อน ใส่ฮู้ดตัวโคร่งสีเหลืองมัสตาร์ดซีด ๆ กางเกงวอร์มสีเทา ถุงเท้าไม่เข้าคู่ (ข้างหนึ่งเขียวอมฟ้า อีกข้างสีส้มอิฐ) ภาพที่ 1 คือชีตตัวละคร ห้ามออกแบบใหม่
```

## Voice
Tonkla does not narrate. The series narrator is the night-stories voice (TH ElevenLabs Mind `gbZNaSxK771GgOTJIKRB`,
`eleven_v4`; EN Arabella `Z3R5wn05IrDiVCyEkUrK`, `eleven_v3`), telling his nights in a calm, deadpan third person.
His own lines are quoted by the narrator. If he ever gets his own voice, test a young male Thai voice with
`tools/voice_samples.py tonkla` first.
- Narration style about him: short sentences, deadpan, affectionate, never mocking; the joke is in the gap between
  his plan and what he actually does. Pauses before the punchline ("…ตีหนึ่งสี่สิบ").

## Emotion range

| Emotion | Face / body (image) | Narration | Example line |
|---|---|---|---|
| determined (default) | fist up, eyebrows firm, cowlick straight up | calm | "คืนนี้ นอนสี่ทุ่ม แน่นอน" |
| distracted | glasses lit by phone, mouth slightly open, cowlick tilted | flat | "แค่ดูคลิปเดียว… เดียวจริง ๆ" |
| guilty | eyes sideways at the clock, sweat drop, cowlick drooping | deadpan pause | "…ตีหนึ่งสี่สิบ" |
| dramatic | hand on forehead, collapsing onto the bed | slightly faster | "นี่คือการต่อสู้ของชีวิต" |
| sleepy / peaceful | eyes closed, glasses askew, cowlick finally lying flat | `[softly]`, slow | "แล้วต้นกล้าก็หลับไป" |

## reference/
- [x] `sheet.png` turnaround (front / side / back) — generated 2026-11-26
- [x] `expressions.png` expression sheet — generated 2026-11-26
- [ ] style anchor frame (approve one scene of episode 1, save as `content/night-stories/style-anchor-tonkla.png`)

## character.json (machine side — keep in sync with this file)
See `character.json`. No `voice` block: the narrator is the series voice, set in each episode.
