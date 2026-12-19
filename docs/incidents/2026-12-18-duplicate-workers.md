# 2026-12-18 Two host workers ran at once - running jobs marked failed

| | |
|---|---|
| Date | 2026-12-18 23:10 (Thai time) |
| Area | worker |
| Severity | low (jobs kept running, only their status was wrong; no double post seen) |
| Status | fixed |
| Commit | b023d8a |

## Symptom
- The auto competitor job `20261218-231009-3c2c` showed **failed (exit -1)** on the web while it was still running; it later wrote `[exit 0]` and turned `done`.
- The same happened to the owner's study link `20261219-001116-riet`.
- Job log ends with `[worker restarted - job aborted]` although the job's process kept going.
- `worker-host.log` flips back and forth:
  ```
  active worker
  another worker took over - standing by
  active worker
  ```
- Process list showed two worker trees:
  - Task Scheduler: `powershell ... start-worker.ps1 -Log` → `cmd` → `python ops\worker.py`
  - a `start-worker.ps1` window started by hand on 2026-12-16 → `python ops\worker.py`
  - Each `.venv\Scripts\python.exe` is a launcher plus the real python, so it looked like 3–4 workers.

## Cause
- Single-worker control was only the `.ops/worker.json` heartbeat (check, then write, 30 s stale). Two workers on the same PC could both stay up.
- After a reload or PC sleep, both saw the file stale or deleted. Each claimed the slot, and they kept taking turns.
- A worker that dropped to standby kept running the job it had already started.
- The worker that became active ran `recover()`, which marks **every** `running` job failed, including the other worker's live job.

## Fix
- `ops/worker.py` `single_instance()`:
  - At start, take an OS lock on `.ops/worker-host.lock` (`msvcrt.locking`, `fcntl.flock` in Docker).
  - A second worker on the same machine prints `another worker already runs on this machine - <id> exits` and exits 0.
  - `start-worker.ps1` treats exit 0 as "stopped on purpose", so the extra launcher ends instead of looping.
- Each job now records `worker: <host>:<pid>` when it starts.
- `recover()` skips running jobs whose worker pid is still alive (`owner_alive` / `pid_alive`). It uses OpenProcess on Windows, because `os.kill(pid, 0)` would terminate the process there.
- By hand: nothing. The window worker finished its job, reloaded into the new code, hit the lock and closed itself (00:58). Only the Task Scheduler worker is left.

## How to recognise it again
- `another worker took over - standing by` repeating in `.ops/logs/worker-host.log`
- `[worker restarted - job aborted]` in a job log that still shows later output or `[exit 0]`
- more than one `start-worker.ps1` parent in the process list
- after the fix, a second worker logs `another worker already runs on this machine`

## Prevention
- Start the worker only through the Task Scheduler task `tonteesong-worker`. Don't also open a `start-worker.ps1` window; if you do, it now exits by itself.
- Docker worker vs host worker is still separated by the heartbeat only. `start-worker.ps1` stops the Docker worker first.
