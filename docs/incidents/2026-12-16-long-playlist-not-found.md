# 2026-12-16 Long-form upload: playlist not found (ไอ้เพื่อนรัก #2)

| | |
|---|---|
| Date | 2026-12-16 06:00 |
| Area | publish_yt --long |
| Severity | medium (21:00 slot re-queued by hand) |
| Status | fixed |
| Commit | 0f871e9 |

## Symptom
night-stories/023 job: `can't find the playlist: set "youtube_playlist" in episode.json` [exit 1].

## Cause
`long_playlist()` found the previous episode by slug prefix (works for sri-thanonchai-NN-...), but the
"ไอ้เพื่อนรัก" line has unrelated slugs; only 022 sets `youtube_playlist`.

## Fix
Episodes titled "<line> #N: ..." inherit `youtube_playlist` from the newest earlier episode with the same title
prefix. Re-queued → https://youtu.be/4YKkBFiqIPM.

## How to recognise it again
`can't find the playlist` → check the title prefix / set `youtube_playlist` in episode.json.

## Prevention
Checked 023 and 028 resolve the playlist. New lines: first episode must set `youtube_playlist`, titles "<line> #N:".
