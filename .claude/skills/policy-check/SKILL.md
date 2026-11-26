---
name: policy-check
description: Pre-publish policy check for a faceless AI channel. Checks AI-generated content labels on every platform, YouTube "inauthentic content" (mass-produced/repetitive) monetization risk vs. recent episodes, and honest packaging. Use before posting or scheduling any episode, when writing publish.md, or when episodes in a series start to look/sound alike.
---

# Policy Check

## Evidence base (verified 2026-11-26, deep research)
- July 2025: YouTube renamed "repetitious content" to **"inauthentic content"** (called a clarification). Mass-produced or repetitive content, e.g. near-identical narrated slideshows or minimally changed template variations, is **not monetizable** under YPP.
- Using AI is allowed. **Realistic altered/synthetic content must be disclosed.**
- Not verified yet: TikTok/Meta label details → follow each platform's upload toggle (repo rule: always tick it).

## Checks
### 1. AI label (blocker)
- YouTube: "Altered or synthetic content" = Yes.
- TikTok: "AI-generated content" toggle on.
- Facebook: `publish_fb.py` can't set it → remind the user to add "AI info" in Meta Business Suite.
- `publish.md` mentions the label for every platform.

### 2. Inauthentic / repetitive risk (compare to the last 5 episodes of the series + channel)
Score each axis: same / similar / different.
- Narrative: hook type, structure, twist, topic angle
- Script: reused sentences or template lines (check `catalog.md` spoken lines)
- Visuals: setting, palette, shot sizes, character pose (see `art-director` anti-repetition)
- Voice/sound: voice, pacing, music bed
- Format: same length, same cards, same end
❌ if 4+ axes are "same", ⚠️ if 3. Give concrete fixes (new angle, different look, new structure). Topic posted once per platform (repo rule).

### 3. Honest packaging
- Title/cover/hook is paid off in the video (see `packaging`).
- No claims of a real person/event that isn't real; no real-person likeness.

### 4. Platform basics
- Shorts ≤ 3 min vertical; reels ≤ 90 s (repo limit); long-form 16:9.
- Music/sfx licensed (shared/music, shared/sfx sources).

## Output
A ✅/⚠️/❌ table per check with the fix, then: **PASS / FIX FIRST**. Any ❌ in the AI label check = FIX FIRST. Reply in Thai.
