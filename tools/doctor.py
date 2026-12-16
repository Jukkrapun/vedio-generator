"""Morning check after the 06:00 auto-post run (user, 2026-12-16).

For every publish job of today's automatic run that failed (and was not retried yet):
1. safe fixes without AI:
   - Facebook "AI_LABEL_FAILED": the Reel IS scheduled -> run fb_suite.py --label again (never re-upload)
   - the post is already logged in episode.json, or the log shows "Done:" -> nothing to retry (no double post)
2. everything else -> Claude reads the logs/screenshots/code and says why it failed and whether it looks temporary
   (network, timeout, page slow to load, login popup) or a real bug (selector changed, data missing in files)
3. temporary + the slot is still far enough away -> re-queue the job once (args.retry_of, source "doctor")
4. one Telegram report: cause + what was done per slot. Code fixes are left for the owner (with Claude Code).

Run: python tools/doctor.py [--date YYYY-MM-DD] [--no-claude] [--dry-run]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPS = ROOT / ".ops"
JOBS = OPS / "jobs"
LOGS = OPS / "logs"
OUT = OPS / "doctor"
THAI = dt.timezone(dt.timedelta(hours=7))
PY = str(ROOT / ".venv" / "Scripts" / "python.exe") if (ROOT / ".venv" / "Scripts" / "python.exe").exists() else sys.executable
NAMES = {"publish_tt": "TikTok", "publish_yt": "YouTube", "publish_fb": "Facebook"}
PLATFORM = {"publish_tt": "tiktok", "publish_yt": "youtube", "publish_fb": "facebook"}
SHOTS = {"publish_tt": "publish_tt", "publish_yt": "publish_yt", "publish_fb": "fb_suite"}
LEAD_MIN = {"publish_tt": 40, "publish_yt": 40, "publish_fb": 25, "long": 60}  # same as web/lib/autopost.ts

PROMPT = """You are the on-call checker of an auto-posting system (Playwright drives YouTube Studio, TikTok Studio,
Meta Business Suite; Facebook upload uses the Graph API). Some publish jobs of this morning's run FAILED.
For each one, find out WHY. Read the log tail below, and if useful the screenshot (Read tool on the png), the
code (tools/publish_yt.py, tools/publish_tt.py, tools/publish_fb.py, tools/fb_suite.py, tools/human.py) and the
episode files. Do NOT change any file except the output below.
Past incidents with their fixes are at the end of this file (docs/incidents/): if a failure matches one, say so and
reuse its cause/fix.

"temporary" = likely to pass if simply run again (network/timeout, page slow, upload stuck, a popup/toast that
covered a button once, Chrome crash). "bug" = will fail again until code or data is fixed (selector/text changed,
missing file/playlist/caption, wrong data in episode.json/publish.md, login expired = needs the owner).

Write ONLY this JSON (UTF-8) with the Write tool to {out}:
{{"items": [{{"job": "<job id>", "kind": "temporary|bug|login", "cause": "<1-2 Thai sentences, plain words>",
             "fix": "<Thai: what the owner/Claude Code should change, or empty if temporary>",
             "known": "<docs/incidents/<file>.md if it matches a past incident, else empty>"}}]}}

Failed jobs:
{items}
"""


def read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def log_tail(job_id: str, n: int = 40) -> str:
    path = LOGS / f"{job_id}.log"
    return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]) if path.exists() else "(no log)"


def is_logged(job: dict) -> bool:
    """episode.json already has a post for this platform + slot -> it went out (or is scheduled)."""
    a = job["args"]
    platform = "youtube_long" if a.get("long") else PLATFORM[job["type"]]
    date, _, time = str(a.get("when", "")).partition(" ")
    ep = ROOT / "content" / Path(*a["episode"].split("/")[:-1]) / "episodes" / a["episode"].split("/")[-1] / "episode.json"
    return any(p.get("platform") == platform and p.get("date") == date and (not p.get("time") or p.get("time") == time)
               for p in read(ep).get("posts", []))


def newest_shot(job: dict) -> str:
    folder = LOGS / SHOTS[job["type"]]
    started = str(job.get("started_at") or "")
    shots = sorted(folder.glob("*-error.png")) if folder.is_dir() else []
    stamp = started[:19].replace("-", "").replace(":", "").replace("T", "-")  # UTC; good enough to pick candidates
    picked = [s for s in shots if s.name >= stamp[:8]]
    return picked[-1].relative_to(ROOT).as_posix() if picked else ""


def queue_retry(job: dict, dry: bool) -> str:
    stamp = dt.datetime.now(THAI).strftime("%Y%m%d-%H%M%S")
    job_id = f"{stamp}-{uuid.uuid4().hex[:4]}"
    args = {**job["args"], "source": "doctor", "retry_of": job["id"]}
    if not dry:
        (JOBS / f"{job_id}.json").write_text(json.dumps(
            {"id": job_id, "type": job["type"], "args": args, "episodeId": job.get("episodeId"), "status": "queued",
             "created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "started_at": None, "finished_at": None,
             "exit_code": None}, ensure_ascii=False, indent=2), encoding="utf-8")
    return job_id


def far_enough(job: dict) -> bool:
    a = job["args"]
    slot = dt.datetime.strptime(a["when"], "%Y-%m-%d %H:%M").replace(tzinfo=THAI)
    lead = LEAD_MIN["long" if a.get("long") else job["type"]]
    return slot - dt.datetime.now(THAI) >= dt.timedelta(minutes=lead + 10)


def ask_claude(items: list[dict], date: str) -> dict[str, dict]:
    exe = shutil.which("claude")
    if not exe or not items:
        return {}
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{date}-claude.json"
    out.unlink(missing_ok=True)
    text = "\n\n".join(f"## job {i['id']} · {i['name']} {i['when']} · {i['episode']}\nscreenshot: {i['shot'] or 'none'}\n"
                       f"```\n{i['log']}\n```" for i in items)
    prompt_file = OUT / f"{date}-prompt.md"
    incidents = "".join(f"\n\n## {f.name}\n{f.read_text(encoding='utf-8')}" for f in sorted((ROOT / "docs" / "incidents").glob("2*.md")))
    prompt_file.write_text(PROMPT.format(out=out.relative_to(ROOT).as_posix(), items=text)
                           + "\n\n# PAST INCIDENTS" + incidents, encoding="utf-8")
    subprocess.run([exe, "-p", f"Read {prompt_file.relative_to(ROOT).as_posix()} and do exactly what it says.",
                    "--session-id", str(uuid.uuid4()), "--permission-mode", "acceptEdits",
                    "--allowedTools", "Read", "Glob", "Grep", "Write", "--disallowedTools", "WebFetch", "WebSearch"],
                   cwd=ROOT, check=False, timeout=1200)
    return {i["job"]: i for i in read(out).get("items", [])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", default=dt.datetime.now(THAI).date().isoformat())
    parser.add_argument("--no-claude", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="report only: no retry, no label, no Telegram")
    args = parser.parse_args()

    jobs = [j for f in JOBS.glob("*.json") if (j := read(f)) and j.get("type") in NAMES
            and j.get("args", {}).get("source") in ("autopost", "doctor")
            and str(j["args"].get("when", "")).startswith(args.date)]
    retried = {j["args"].get("retry_of") for j in jobs if j["args"].get("retry_of")}
    failed = [j for j in jobs if j.get("status") == "failed" and j["id"] not in retried
              and j["args"].get("source") == "autopost"]  # a failed retry is not retried again
    if not failed:
        print(f"doctor {args.date}: nothing failed")
        return 0

    report, ask = [], []
    for job in sorted(failed, key=lambda j: j["args"]["when"]):
        a = job["args"]
        name = "YouTube คลิปยาว" if a.get("long") else NAMES[job["type"]]
        row = {"id": job["id"], "job": job, "name": name, "when": a["when"], "episode": a["episode"],
               "log": log_tail(job["id"]), "shot": newest_shot(job)}
        if job["type"] == "publish_fb" and "AI_LABEL_FAILED" in row["log"]:
            row["cause"] = "คลิปตั้งเวลาแล้ว แต่ติดป้าย AI ไม่สำเร็จ"
            if args.dry_run:
                row["action"] = "(dry-run) จะติดป้าย AI ใหม่"
            else:
                ep = ROOT / "content" / Path(*a["episode"].split("/")[:-1]) / "episodes" / a["episode"].split("/")[-1]
                res = subprocess.run([PY, "tools/fb_suite.py", "--label", a["when"], "--episode", str(ep)],
                                     cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
                out = res.stdout + res.stderr
                ok = res.returncode == 0 and ("verified ON" in out or "already on" in out)
                row["action"] = "✅ ติดป้าย AI ใหม่สำเร็จ" if ok else "❌ ติดป้าย AI ใหม่ไม่สำเร็จ - เข้าไปติดเองใน Business Suite"
                row["fixed"] = ok
        elif is_logged(job) or re.search(r"^Done: ", row["log"], re.M):
            row["cause"] = "โพสต์ตั้งเวลาไปแล้ว (มีบันทึก/ลิงก์) แต่งานจบด้วย error หลังจากนั้น"
            row["action"] = "ไม่ลองใหม่ (กันโพสต์ซ้ำ) - เช็กในหน้า งาน"
        else:
            ask.append(row)
        report.append(row)

    verdicts = {} if args.no_claude else ask_claude(ask, args.date)
    for row in ask:
        v = verdicts.get(row["id"], {})
        row["cause"] = v.get("cause") or "วิเคราะห์ไม่ได้ (ดู log)"
        row["fix"] = v.get("fix", "")
        row["known"] = v.get("known", "")
        kind = v.get("kind", "bug" if verdicts else "temporary")
        if kind == "temporary" and far_enough(row["job"]):
            new_id = queue_retry(row["job"], args.dry_run)
            row["action"] = f"🔁 ลองใหม่อัตโนมัติแล้ว (งาน {new_id})"
        elif kind == "temporary":
            row["action"] = "ใกล้เวลาเกินไป ไม่ได้ลองใหม่ - ตั้งเวลาเองหรือย้ายช่อง"
        elif kind == "login":
            row["action"] = "ต้อง login ใหม่ (คุณทำเอง)"
        else:
            row["action"] = "ต้องแก้โค้ด/ข้อมูล - ส่งรายงานนี้ให้ Claude Code"

    lines = [f"🩺 ตรวจรอบ 06:00 · {args.date}", f"ช่องที่ล้ม {len(report)} ช่อง", ""]
    for r in report:
        lines += [f"• {r['name']} {r['when'][11:]} · {r['episode'].split('/')[-1][:40]}",
                  f"  สาเหตุ: {r['cause']}", f"  ทำแล้ว: {r['action']}"] + ([f"  แก้: {r['fix']}"] if r.get("fix") else []) \
            + ([f"  เคยเจอแล้ว: {r['known']}"] if r.get("known") else []) + [""]
    if any(r["action"].startswith("ต้องแก้") for r in report):
        lines.append("แก้เสร็จแล้วให้บันทึกลง docs/incidents/ (ใช้ _template.md)")
    text = "\n".join(lines).strip()
    print(text)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{args.date}.json").write_text(json.dumps(
        [{k: v for k, v in r.items() if k not in ("job", "log")} for r in report], ensure_ascii=False, indent=2), encoding="utf-8")
    if not args.dry_run:
        sys.path.insert(0, str(ROOT / "tools"))
        from notify import notify
        notify(text[:3900])
    return 0


if __name__ == "__main__":
    sys.exit(main())
