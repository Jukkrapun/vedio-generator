"""Content Scout - step 2: turn the collected raw material into scored ideas (user, 2026-12-12).

    python tools/scout.py --mode daily     # 3-5 fresh ideas (no web search), silent
    python tools/scout.py --mode weekly    # deep: 10-15 ideas + web research + 0-2 new-series proposals + Telegram summary
    python tools/scout.py --skip-collect   # reuse today's .ops/scout/raw/<date>.json

1. runs tools/scout_sources.py (raw material + post stats), unless --skip-collect
2. `claude -p` reads the raw file, every series.md / catalog.md / ideas.md, the owner's past 👍/👎 and the
   packaging + policy-check + analytics-review skills, then writes .ops/scout/out/<stamp>.json
3. merges new ideas into .ops/scout/ideas.json (status "new"; the web page "ไอเดีย" approves / rejects them)
The ops worker queues it as job "scout" (daily 03:00, weekly on Mondays instead of the daily run).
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
SCOUT = ROOT / ".ops" / "scout"
IDEAS = SCOUT / "ideas.json"
THAI_TZ = dt.timezone(dt.timedelta(hours=7))

PROMPT = """You are the Content Scout of the Thai faceless channel "ตอนตีสอง" (thoughts at 2 a.m. when you can't sleep;
quiet, late-night, honest tone; host ใบเตย; short vertical clips + some long stories).

Task ({mode} run, {today}): propose NEW episode ideas for our series, based on what Thai people are talking
about now and on what works on our own channel.

Everything you need is at the end of THIS file (series rules, every episode already made with its hook, ideas
backlogs, today's raw material). Do not skip it. Series: {series_list}.
- Owner feedback on earlier ideas (learn the taste): {feedback}
- Ideas already in the scout backlog (do not repeat): {existing}
- Never repeat a topic, situation or hook of an episode listed under "Already made"; a remake must have a clearly
  new situation. Packaging must be honest (the hook promises only what the clip delivers). Avoid "inauthentic /
  repetitive" content: vary situations and settings, not just wording.

Rules:
- Ideas must fit a series and the channel tone. Trends are signals, not topics to copy: turn them into a
  relatable late-night feeling/situation (e.g. a shopping sale -> "cart full at 2 a.m., wallet empty").
- Our own winners count most (views + likes/saves per post, comments asking for more): propose part-2 /
  same-hook remakes of clear winners as kind "remake".
- Never: real people or celebrity drama, politics, tragedies/accidents, medical/financial advice, copied song
  lyrics or other creators' scripts, brands as the subject. Pantip stories = inspiration only, never retell a
  specific person's post.
- night-stories = LONG-FORM YouTube (6-8 min, 16:9): propose ideas ONLY for its current line "ไอ้เพื่อนรัก:
  เอาตัวรอดตอนตีสอง" (แบงค์ + ก้อง survive adult life at 2 a.m., or a comedy ghost; setup -> 3-4 escalating
  beats -> twist -> warm closer). Include 1-2 of them in every run (more in weekly runs). Not folk tales, not bedtime.
- {count} ideas{web_note}. Thai for title/angle/hooks/why.
{proposals_note}
Write ONLY this JSON (UTF-8) to {out_path} with the Write tool, nothing else:
{{"summary": "<2-3 Thai sentences: what is hot now + what works on our channel>",
  "ideas": [{{"series": "<series folder>", "kind": "new|remake", "title": "<short Thai topic>",
             "angle": "<1-2 sentences: the situation/feeling and the twist at the end>",
             "hooks": ["<hook line 1>", "<hook line 2>"], "why": "<why now / evidence>",
             "sources": [{{"label": "<e.g. Pantip, Google Trends, our post 009 (1,032 views)>", "url": "<url or empty>"}}],
             "scores": {{"fit": 0-10, "trend": 0-10, "fresh": 0-10}}, "expires": "<YYYY-MM-DD if tied to a date, else null>"}}],
  "series_proposals": [{{"name": "<Thai name>", "slug": "<kebab-case>", "concept": "...", "why": "...",
                        "sample_episode": "<one sample hook + 3-line outline>"}}]}}
"""


def norm(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", s.lower())


def load_ideas() -> dict:
    if IDEAS.exists():
        return json.loads(IDEAS.read_text(encoding="utf-8"))
    return {"ideas": [], "series_proposals": [], "runs": []}


def series_list() -> list[str]:
    return sorted(p.parent.name for p in (ROOT / "content").glob("*/series.md")
                  if not p.parent.name.startswith("poc"))


def build_prompt(mode: str, raw_path: Path, out_path: Path, store: dict, today: str) -> str:
    decided = [i for i in store["ideas"] if i.get("status") in ("approved", "rejected", "used")][-40:]
    feedback = "; ".join(f"{'👍' if i['status'] != 'rejected' else '👎'} {i['series']}: {i['title']}"
                         + (f" ({i['note']})" if i.get("note") else "") for i in decided) or "none yet"
    existing = "; ".join(i["title"] for i in store["ideas"][-80:]) or "none"
    weekly = mode == "weekly"
    return PROMPT.format(
        mode=mode, today=today, raw_path=raw_path.relative_to(ROOT).as_posix(), series_list=", ".join(series_list()),
        feedback=feedback, existing=existing, count="10-15" if weekly else "3-5",
        web_note=" - you may use WebSearch/WebFetch for deeper research (Pantip threads, trend articles)" if weekly
        else " - no web search in daily runs, use the raw material",
        proposals_note="- Also 0-2 series_proposals: genuinely new formats/series worth testing (empty list if none)."
        if weekly else "- series_proposals: always an empty list in daily runs.",
        out_path=out_path.relative_to(ROOT).as_posix())


def context(raw_path: Path) -> str:
    """Series rules, every episode made so far (first lines = hook) and backlogs, plus the raw material."""
    parts = []
    for series in series_list():
        base = ROOT / "content" / series
        made = []
        for ep in sorted((base / "episodes").glob("*/episode.json")):
            try:
                data = json.loads(ep.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            segs = data.get("segments") or []
            first = segs[0] if segs else {}
            hook = " / ".join(first.get("cards") or []) or re.sub(r"\[[^\]]+\]\s*", "", str(first.get("text", "")))
            made.append(f"- {ep.parent.name}: {data.get('title', '')} | hook: {hook[:120]}")
        ideas = (base / "ideas.md").read_text(encoding="utf-8") if (base / "ideas.md").exists() else ""
        parts.append(f"\n## Series {series}\n### series.md\n{(base / 'series.md').read_text(encoding='utf-8')}"
                     f"\n### Already made ({len(made)})\n" + "\n".join(made) + f"\n### ideas.md\n{ideas}")
    raw = raw_path.read_text(encoding="utf-8")
    return "\n\n# CONTEXT" + "".join(parts) + f"\n\n# RAW MATERIAL ({raw_path.name})\n{raw[:60_000]}"


def run_claude(prompt: str, web: bool) -> None:
    exe = shutil.which("claude")
    if not exe:
        sys.exit("claude CLI not found - run on the host")
    tools = ["Read", "Glob", "Grep", "Write"] + (["WebSearch", "WebFetch"] if web else [])
    cmd = [exe, "-p", prompt, "--session-id", str(uuid.uuid4()), "--permission-mode", "acceptEdits",
           "--allowedTools", *tools, *([] if web else ["--disallowedTools", "WebFetch", "WebSearch"])]
    subprocess.run(cmd, cwd=ROOT, check=True, timeout=1800)


def merge(store: dict, out: dict, mode: str, stamp: str) -> list[dict]:
    known = {norm(i["title"]) for i in store["ideas"]}
    added = []
    for idea in out.get("ideas", []):
        if not idea.get("title") or norm(idea["title"]) in known or idea.get("series") not in series_list():
            continue
        s = idea.get("scores", {})
        idea.update(id=uuid.uuid4().hex[:8], status="new", created=stamp, mode=mode,
                    score=round((s.get("fit", 0) * 0.5 + s.get("trend", 0) * 0.2 + s.get("fresh", 0) * 0.3), 1))
        store["ideas"].append(idea)
        known.add(norm(idea["title"]))
        added.append(idea)
    for prop in out.get("series_proposals", []):
        prop.update(id=uuid.uuid4().hex[:8], status="new", created=stamp)
        store["series_proposals"].append(prop)
    store["runs"] = (store.get("runs", []) + [{"at": stamp, "mode": mode, "added": len(added),
                                               "summary": out.get("summary", "")}])[-60:]
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["daily", "weekly"], default="daily")
    parser.add_argument("--skip-collect", action="store_true")
    args = parser.parse_args()
    now = dt.datetime.now(THAI_TZ)
    today, stamp = now.date().isoformat(), now.isoformat(timespec="minutes")
    if not args.skip_collect:
        subprocess.run([sys.executable, str(ROOT / "tools" / "scout_sources.py")], cwd=ROOT, check=False)
    raw_path = SCOUT / "raw" / f"{today}.json"
    if not raw_path.exists():
        sys.exit(f"no raw material for {today} - run tools/scout_sources.py")
    out_path = SCOUT / "out" / f"{now:%Y%m%d-%H%M}-{args.mode}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    store = load_ideas()
    # the full prompt goes into a file: Windows caps a command line at ~32k chars
    prompt_path = out_path.with_suffix(".prompt.md")
    prompt_path.write_text(build_prompt(args.mode, raw_path, out_path, store, today) + context(raw_path), encoding="utf-8")
    run_claude(f"Read {prompt_path.relative_to(ROOT).as_posix()} and do exactly what it says.", web=args.mode == "weekly")
    if not out_path.exists():
        sys.exit("Claude did not write the ideas file")
    out = json.loads(out_path.read_text(encoding="utf-8"))
    added = merge(store, out, args.mode, stamp)
    IDEAS.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(added)} new ideas ({args.mode}); {len(out.get('series_proposals', []))} series proposals")
    for idea in sorted(added, key=lambda i: -i["score"]):
        print(f"  {idea['score']:>4}  {idea['series']:<12} {idea['title']}")
    if args.mode == "weekly" and added:
        sys.path.insert(0, str(ROOT / "tools"))
        from notify import notify
        top = sorted(added, key=lambda i: -i["score"])[:5]
        props = out.get("series_proposals", [])
        notify("💡 Scout ประจำสัปดาห์\n" + out.get("summary", "") + f"\n\nไอเดียใหม่ {len(added)} ข้อ · เด่น:\n"
               + "\n".join(f"• [{i['series']}] {i['title']} ({i['score']})" for i in top)
               + (f"\n\nเสนอซีรีส์ใหม่: " + ", ".join(p["name"] for p in props) if props else "")
               + "\n\nกด 👍/👎 ได้ในหน้า ไอเดีย บนเว็บ")


if __name__ == "__main__":
    main()
