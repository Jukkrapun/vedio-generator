# <Thai name> (<romanized>) — <role, e.g. host / narrator / side character>

Fictional, original character. Must not resemble any real person, celebrity or existing famous character.
Created: YYYY-MM-DD · Used in: <series>

## 1. Basics
- Name (on-screen, TH + EN):
- Age:
- Gender:
- Job / role in the story:

(2. Appearance = sections "Art style" + "Look" below — body, face, outfit, posture/gestures, recognition points.)

## 3. Personality
- Key traits (3–5):
- How they speak (pace, words they use / never use, pronouns):
- How they think:
- How they react (stress · good news · conflict · alone at 2 a.m.):

## 4. Backstory
- Family:
- Experiences / past events that shaped them:

## 5. Goal
- What they want / are trying to do:

## 6. Motivation
- Why they want it:

## 7. Strengths & weaknesses
- Strengths / skills:
- Weaknesses / limits:
- Fears:
- What they still need to learn:

## 8. Conflict
- External (obstacles, people, situations):
- Internal (the struggle inside that keeps viewers watching):

## 9. Relationships
| Who | Relation | Influence on them |
|---|---|---|

## 10. Arc
- Start → turn → where they end (what they change or learn across the series):

## Art style
- Style: <one of reports/สไตล์*.md, or photorealistic> → report: `reports/<file>.md`
- Why it fits this character/content:
- Rejected alternatives (one line each):
- Style rules (medium, line, shading, palette, what to avoid):

## Look (locked — repeat verbatim, never redesign)
- Body / proportions:
- Face:
- Hair:
- Skin / makeup:
- Default outfit:
- Posture / gestures:
- Signature details (always present):
- Never:

## Character block (paste into every image prompt)
```
<EN: identity + locked look in one paragraph>. Image 1 is the identity sheet for this character. Do not redesign the character.
```
TH (for review in the web):
```
<คำแปลไทย>
```

## Voice
- Engine / voice_id / model: `elevenlabs` / `<id>` (<voice name>) / `eleven_v4`  — tested YYYY-MM-DD ✅
- voice_settings: `{ "stability": , "similarity_boost": , "style": , "speed": }`
- Fallback: `edge` / `th-TH-PremwadeeNeural`
- Sound: <pitch, warmth, breathiness, pace>
- Speaking style: <sentence length, pauses, pronouns, catchphrases, words they never use>

## Emotion range

| Emotion | Face / body (image) | Voice (tags / settings) | Example line |
|---|---|---|---|
| calm (default) | | | |
| sad | | `[softly]` | |
| amused | | | |
| tired / annoyed | | | |
| warm / comforting | | | |

## reference/
- [ ] `sheet.png` turnaround (front / side / back)
- [ ] `expressions.png` expression sheet (emotions above)
- [ ] style anchor frame (approved scene in final style)

## character.json (machine side — keep in sync with this file)
`image_block` (= Character block EN), `refs` (files in reference/), `voice` {tts, voice, model, voice_settings, fallback}, `samples` {emotion: line}. Used by `tools/characters.py`: episodes set `"characters": [...]`, `"narrator": "<name>"`, `"style_anchor": true`. Test a voice with `tools/voice_samples.py <name>`.
