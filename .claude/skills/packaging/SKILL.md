---
name: packaging
description: Titles, thumbnails/covers and hook text for short and long videos. Writes 2-3 honest variants per video (YouTube Test & Compare for long-form, manual hook variants for Shorts/TikTok/Reels) where the packaging only promises what the video delivers. Use when writing publish.md, titles, cover text, thumbnail prompts, hook_text, or planning a hook A/B test.
---

# Packaging

The video gets clicked or swiped on its packaging, but it wins on **watch time**. Packaging that over-promises raises CTR and loses watch time, which loses the test and lowers reach.

## Evidence base (verified 2026-11-26, deep research)
- YouTube **Test & Compare** = up to 3 variants: title only, thumbnail only, or title+thumbnail. Desktop Studio, advanced features required. **Long-form only.**
- The winner is picked by **watch time share, not CTR** (YouTube Help 16391400 / 13861714).
- Square/vertical ≤ 3 min = a Short → cannot be tested in YouTube. Test short-form manually.
- Shorts: viewed-vs-swiped is an early signal, and satisfaction signals can cut reach even with good watch time → a hook the video does not pay off hurts.
- Hook window ≈ first 3 s. (More precise numbers seen online, e.g. 1.7 s, were refuted; don't cite them.)

## Rules
1. **Promise = payoff.** Every title/cover/hook must be answered inside the video. Write the payoff line next to each variant to prove it.
2. **Variants differ in angle, not wording.** e.g. A = question, B = confession, C = concrete moment/object. Three synonyms ≠ a test.
3. **Thai first, short.** Cover text ≤ 6-8 Thai words, readable at phone thumbnail size; titles front-load the emotion/keyword within the first ~40 characters.
4. **Channel tone wins:** quiet, late-night, honest (ตอนตีสอง). No shouting caps, no fake urgency, no emoji spam, no "คุณต้องดู!!".
5. **Cover ≠ frame dump.** One subject, high contrast, text kept out of platform UI zones (see `vertical-edit-techniques` safe zones).
6. **Same topic posted once per platform** (repo rule) → a hook test means a *new render*, e.g. `render_reel.py --tiktok` with a different `hook_text`, or a remake/part 2, not a re-upload.

## Output by format
**Long-form (night-stories, mode `story`)** — in `publish.md`, a section "Test & Compare":
| Variant | Title | Thumbnail concept (+ image prompt) | Angle | Payoff in video (timestamp) |
Then: "Start the test in Studio after upload. Read the result by watch time share, not CTR."

**Short-form (TikTok / Shorts / Reels)** — main title/caption/cover text, plus 2 alternative `hook_text` lines for later hook tests, each with its angle + payoff segment.

**Quote post (mode `post`, single image + music picked in the app)**: the quote itself is the hook.
- Quote: 2–4 short lines (≤ ~14 Thai chars per line reads best), one idea, readable in 1 second at feed size; it must be true to the series tone, not a generic internet quote.
- Write 2 alternative quote phrasings in `script.md` (different angles) for later tests.
- Music: 2–3 picks + one instrumental fallback, each with the part to use (usually the hook/chorus) and why it fits the quote's emotion. Pick songs that are likely in the TikTok/Meta libraries; never promise a song in the caption.
- Caption: does not repeat the quote word for word; adds one line + a question (FB/IG) or a share/save CTA (TikTok).

## QA checklist (✅/⚠️/❌ table)
- [ ] Every variant is paid off in the video (note the segment/timestamp)
- [ ] The variants use different angles
- [ ] Readable at thumbnail size, inside safe zones
- [ ] Fits the channel tone, no clickbait
- [ ] Long-form: test variants listed; short-form: alt hooks listed
- [ ] AI label reminder present for every platform (see `policy-check`)
