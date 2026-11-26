---
title: คืนนี้นอนเร็วแน่นอน #3: ช้อปตอนง่วง / Early Night, Definitely #3: Sleepy Shopping
status: rendered        # draft | ready | rendered | published
duration_target: 375 # seconds (~3.2k TH chars + 64 x 1.0s pauses = about 6.2 min; series line allows 6–8)
publish_date:
---

## Logline (TH / EN)

TH: ต้นกล้าปิดทุกช่องโหว่แล้ว ยกเว้นแอปช้อปปิ้งที่มีโปรเที่ยงคืน "แค่ลุกไปปิดเสียงแจ้งเตือน" กลายเป็นอ่านรีวิวหมอน
สี่สิบนาที ตะกร้าเต็มไปด้วยของที่ดูจำเป็นตอนง่วง จนสั่งหมอนข้างเพนกวินยาวสองเมตร แล้วหลับบนพรมตอนเที่ยงคืนห้าสิบสอง
เช้าวันเสาร์ พัสดุมาถึงพร้อมวิดีโอคอลจากแม่
EN: Every loophole closed, except the midnight sale. "Just turning off notifications" becomes forty minutes of pillow
reviews and a two-metre penguin body pillow ordered half asleep. It arrives on Saturday morning, during a video call
with his mother.

Series plan: `content/night-stories/tonkla.md` · Character: `tonkla` + `style_anchor`.
Callbacks: phone across the room (#2), washed bowl (#2), penguins (#1), the rider neighbour from #2 delivers the box,
mismatched socks (character sheet).

## Story-hook-framework review

| Rule | Status | Where | Notes |
|---|---|---|---|
| 1.5s hook | ✅ | s01 | Fixed opening. |
| Open loop (3s) | ✅ | s04 | "ยกเว้นช่องเดียว… แอปช้อปปิ้งที่มีโปรตอนเที่ยงคืน": the viewer knows what's coming and wants to see how bad it gets. |
| Pattern interrupt | ⚠️ by design | 20 images, ~19 s each | Series rule; isolated one-line beats ("ต้นกล้าไม่ได้ปิดเสียงแจ้งเตือน", "พี่หนามไม่ได้ขอเพื่อน", "สาม… สอง… หนึ่ง…"). |
| Climax (soft Kishōtenketsu) | ✅ | Ten s52–s56 (~81–87%) | Ki = loopholes closed, Shō = the sale and sleepy cart, unexpected early sleep, the parcel; **Ten** = mother: "จะได้มีอะไรให้กอดตอนนอน", so he realises he wasn't looking for a pillow but company in a quiet room; Ketsu = asleep at 23:58 hugging the penguin. Twist lands late but the morning act keeps it light. |

## Vertical-edit review (16:9 long-form)

| Rule | Status | Notes |
|---|---|---|
| Hook image | ✅ | 01 thumbs-up with the washed bowl (callback), bright lamp; no fade-in. |
| Shot by emotion | ✅ | Close-ups: 10 thumbprint (the fatal tap), 17 socks (gag), 19 asleep on the penguin. Wides: 03, 13 box at the door, 20 room. |
| Pause before key line | ✅ | Clock punchlines (s39, s58) and "ต้นกล้าไม่ได้ปิดเสียงแจ้งเตือน" stand alone. |
| Reaction | ✅ | 06 Pi Nam unimpressed → 16 Pi Nam pleased (payoff); 15 Tonkla red-faced after mom's question. |
| Sound | ⚠️ | No SFX library; a soft "ding" at s38 (order complete) would help. |
| Ending | ✅ | Fixed close with a shopping-specific line ("เก็บไว้ในตะกร้าก่อน"). |

## Art-director

- Series direction kept (webtoon, cream/terracotta/teal, dusty-blue night) + `style_anchor`.
- **Variety vs #1–#2:** a full daytime act (Saturday morning, bright palette), product "bubbles", a big prop (2 m penguin),
  the floor instead of the bed.
- **Framing fix from #2 QA:** `image_rules` now asks for empty space above his head so the cowlick is never cut, and the
  episode uses a gentler parallax (`zoom 0.06`, `margin 0.06`, `pan 0.02`, same as cat-2am).
- QA after generation: cowlick inside frame; phone screens show shapes only (no text/numbers); mother never shown
  (blurred screen only); rider from behind; no pets; penguin pillow consistent across 09/14/15/18–20.

## Notes on the English rewrite

Natural rewrite. "มิดไนท์เซล" = "Midnight Sale". Height "ร้อยเจ็ดสิบ" = "one-seventy" (cm).
