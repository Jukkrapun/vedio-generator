# 2026-12-18 Renders failed - images missing after Codex quota ran out

| | |
|---|---|
| Date | 2026-12-18 18:50 - 2026-12-19 00:33 (Thai time) |
| Area | produce / images / render / web |
| Severity | medium (4 auto clips stuck, re-run by hand) |
| Status | fixed |
| Commit | 1716dff |

## Symptom
- The auto `produce` jobs of my-friend 010–013 all failed (`88ab`, `b952`, `3f32`, `6629`).
- At 00:32 the render button was pressed 8 times on those 4 episodes, plus 1 QA job. Every job failed within seconds:
  ```
  FileNotFoundError: Missing image: ...\my-friend\episodes\011-2026-12-18-priciest-pick-pays-gas\images\01-hook-pump-dare.png (run tools/images.py or produce.py)
  no render: ...\output\my-friend\011-2026-12-18-priciest-pick-pays-gas-image.mp4   (qa)
  ```
- Only 1 image existed across the 4 episodes.

## Cause
- The Codex (ChatGPT) image quota ran out in the middle of the batch:
  ```
  ERROR: You've hit your usage limit. ... try again at 7:57 PM.
  RuntimeError: Codex produced 0 of 1 images — run again to fill the rest
  ```
- The episodes still went to the render stage. The `render` job only runs `render_reel.py`, which needs every image, so it could never succeed.
- Nothing stopped repeated clicks either, so each press queued another job that was certain to fail.

## Fix
- `ops/worker.py` `missing_images()` + `command()`:
  - A `render` job on an image- or video-mode episode with missing images now runs `tools/produce.py` instead: missing images, then voice, then render (every step cached).
  - The job log says `images missing (<files>) - running produce.py ...`.
  - The check runs again after a render note is applied by Claude.
- `web/lib/repo.ts` `createJob`: a `render`/`produce` job is refused while another one for the same episode is queued or running. The message is `ตอนนี้มีงานเรนเดอร์/ทำคลิปอยู่ในคิวแล้ว (<job>) — รอให้เสร็จก่อน`.
- By hand:
  - Re-queued `produce` for 010–013 at 00:34. 010–012 finished.
  - 013 hit the Codex limit again (`try again at 5:35 AM`). The owner pressed render at 08:06, the new path ran produce, and it rendered at 08:28.

## How to recognise it again
- `Missing image: ... (run tools/images.py or produce.py)` in a render log
- `You've hit your usage limit` / `Codex produced 0 of` in a produce/images log

## Prevention
- After Codex quota errors, just press render (or "ทำทุกขั้นที่เหลือ") once the quota resets. It fills only the missing images.
- Open: the auto production can still order more clips than one Codex window allows (~10 images per my-friend clip). If this repeats, cap auto orders by the Codex budget or spread the image jobs across the day.
