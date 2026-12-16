# 2026-12-13 Claude jobs failed: 5-hour usage limit

| | |
|---|---|
| Date | 2026-12-13 01:19 / 03:00 |
| Area | worker claude lane (revise, scout) |
| Severity | low (re-queued after the reset) |
| Status | workaround |
| Commit | - |

## Symptom
revise (022) and the 03:00 scout failed; claude output mentions the usage limit and a reset time.

## Cause
Large batch of Claude work (7 long scripts) used up the 5-hour window.

## Fix
Re-queued the revise and scout jobs after the reset (03:10).

## How to recognise it again
`limit` + `resets` in the claude job log.

## Prevention
Spread big script orders; morning doctor only covers publish jobs, so re-queue Claude jobs by hand.
