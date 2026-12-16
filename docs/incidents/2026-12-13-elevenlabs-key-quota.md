# 2026-12-13 ElevenLabs API key credit cap reached

| | |
|---|---|
| Date | 2026-12-13 ~02:00 |
| Area | tts (produce) |
| Severity | medium (long episodes 024–028 stopped at voice; no post missed) |
| Status | fixed by owner (key limit raised) |
| Commit | - |

## Symptom
produce jobs failed: `RuntimeError: ElevenLabs 401: ... "code":"quota_exceeded" ... exceeds your API key (...) quota of 50000`.

## Cause
The API KEY has its own credit limit (50,000) separate from the account's monthly quota.

## Fix
Owner raised/removed the key's limit (ElevenLabs → Developers → API Keys → edit). Re-ran produce; cached
voice clips were reused.

## How to recognise it again
`quota_exceeded` + `API key` in the message (account quota errors say subscription/plan instead).

## Prevention
Long episodes use ~4–5k chars each; check the key limit before batch-ordering long episodes.
