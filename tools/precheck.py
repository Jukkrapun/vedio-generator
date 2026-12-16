"""Early checks before money/time is spent (user, 2026-12-16): catch what QA used to find only after the render.

    python tools/precheck.py content/<series>/episodes/<episode> --stage script|images [--no-claude]

script: estimated length (spoken characters x this series' measured speaking rate) vs series.md, image_prompt_th
        present, "same_as" ids valid.
images: every image exists, brightness (mean luma < 38 = dark), portrait aspect, then Claude Reads every image
        against series.md + qa-lessons.md + the 9:16 safe zone (faces/props inside the crop, continuity, light).
Writes <episode>/precheck-<stage>.json ({at, stage, rows, bad, warn}) for the review page. Advice only.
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

from media import ROOT

sys.path.insert(0, str(Path(__file__).parent))
from qa_clip import BAD, OK, WARN, THAI_TZ, check, spoken_text  # noqa: E402

DEFAULT_RATE = 11.0  # Thai characters per second when the series has no rendered episode yet


def speaking_rate(series_dir: Path) -> float:
    """Characters per second measured from this series' existing voice timelines."""
    chars = secs = 0.0
    for tl in (series_dir / "episodes").glob("*/audio/timeline.json"):
        try:
            ep = json.loads((tl.parent.parent / "episode.json").read_text(encoding="utf-8"))
            end = max(s.get("end", 0) for s in json.loads(tl.read_text(encoding="utf-8")).get("segments", []))
        except (ValueError, OSError):
            continue
        n = len(re.sub(r"\s", "", spoken_text(ep)))
        if end > 3 and n:
            chars, secs = chars + n, secs + end
    return chars / secs if secs > 30 else DEFAULT_RATE


def series_target(series_md: str) -> tuple[int, int, int | None]:
    hard = re.search(r"Max duration\s*\|\s*(\d+)", series_md)
    target = re.search(r"Target duration\s*\|[^|\d]*(\d+)\s*(?:[–-]\s*(\d+))?", series_md)
    lo = int(target.group(1)) if target else 15
    hi = int(target.group(2) or target.group(1)) if target else 60
    return lo, hi, int(hard.group(1)) if hard else None


def script_checks(ep_dir: Path, episode: dict) -> list:
    rows: list = []
    series_dir = ep_dir.parent.parent
    series_md = (series_dir / "series.md").read_text(encoding="utf-8")
    segs = [s for s in episode.get("segments", []) if not s.get("skip")]
    rate = speaking_rate(series_dir)
    chars = len(re.sub(r"\s", "", spoken_text(episode)))
    est = chars / rate + 0.4 * len(segs)  # + pauses between segments
    lo, hi, hard = series_target(series_md)
    if hard and est > hard:
        check(rows, "script", "ความยาวโดยประมาณ", BAD, f"~{est:.0f}s เกิน {hard}s ({chars} ตัวอักษร)", fix="ย่อบทหรือตัด segment")
    else:
        ok = lo * 0.8 <= est <= hi * 1.15
        check(rows, "script", "ความยาวโดยประมาณ", OK if ok else WARN,
              f"~{est:.0f}s (เป้า {lo}-{hi}s, {chars} ตัวอักษร × {rate:.1f}/วิ)",
              fix="" if ok else ("ย่อบท ~" if est > hi else "เพิ่มบท ~") + f"{abs(est - (hi if est > hi else lo)) * rate:.0f} ตัวอักษร")
    ids = {s.get("id") for s in episode.get("segments", [])}
    seen: dict[str, str] = {}
    for s in segs:
        sid = s.get("id", "")
        if s.get("image_prompt") and not s.get("image_prompt_th"):
            check(rows, "script", "prompt ภาษาไทย", WARN, "ไม่มี image_prompt_th", sid, "ให้ Claude เติมคำแปลไทย")
        bad_ids = [i for i in s.get("same_as", []) if i not in ids]
        if bad_ids:
            check(rows, "script", "same_as", BAD, f"ไม่มี segment {bad_ids}", sid, "แก้ id ใน same_as")
        if s.get("image"):
            if s["image"] in seen:
                continue
            seen[s["image"]] = sid
    if not any(r["status"] != OK for r in rows if r["rule"] != "ความยาวโดยประมาณ"):
        check(rows, "script", "โครงสร้าง episode.json", OK, f"{len(segs)} segment, ภาพ {len(seen)} รูป")
    return rows


def image_checks(ep_dir: Path, episode: dict) -> list:
    from PIL import Image, ImageStat
    rows: list = []
    done: set[str] = set()
    for s in episode.get("segments", []):
        img = s.get("image")
        if not img or s.get("skip") or img in done:
            continue
        done.add(img)
        path = ep_dir / img
        if not path.exists():
            check(rows, "images", "มีภาพครบ", BAD, f"ไม่มี {img}", s.get("id", ""), "สร้างภาพที่ขาด")
            continue
        pic = Image.open(path)
        w, h = pic.size
        if episode.get("mode") != "story" and w >= h:
            check(rows, "images", "สัดส่วนภาพ", BAD, f"{img} เป็นแนวนอน {w}x{h}", s.get("id", ""), "สร้างใหม่แนวตั้ง")
        lum = ImageStat.Stat(pic.convert("L").resize((256, 455))).mean[0]
        if lum < 38:
            check(rows, "images", "ความสว่างภาพ", BAD if lum < 28 else WARN, f"{img} มืด (ค่าเฉลี่ย {lum:.0f}/255)",
                  s.get("id", ""), "เพิ่มแสงที่หน้า/ตัวละคร (โคมไฟ จอมือถือ แสงหน้าต่าง)")
    if not rows:
        check(rows, "images", "ภาพครบ/สว่างพอ", OK, f"{len(done)} ภาพ")
    return rows


CLAUDE_PROMPT = """You check the still images of a vertical short BEFORE voice and render (early QA, advice only).
Episode folder: {ep}. Read episode.json (segments: text, cards, image, image_prompt, same_as), the series rules in
{series_md}, and the series' past QA problems in {lessons} (if it exists) - flag any repeat of those.
Read EVERY image file listed below (use the Read tool on each, do not guess):
{images}

Check each image for: 9:16 safe zone (the render crops to 9:16 and the lower 30% holds subtitles: faces, heads,
hands, reactions and key props must sit inside the central 70% width and 10-65% height), the image matches its
segment's line/beat (the joke or twist must be readable), continuity with the other shots (same place, props,
clothes, character design), light (faces readable, not near-black), no text/watermarks, series look.
Write ONLY this JSON to {out} (Thai text in rule/detail/fix):
{{"rows": [{{"area": "images", "rule": "<Thai, short>", "status": "ok|warn|bad", "segment": "<segment id or empty>",
  "detail": "<Thai: what you see>", "fix": "<Thai: concrete change for the image prompt, or empty>"}}]}}
One row per problem (bad = will hurt the clip, warn = worth fixing), plus ONE ok row summarising what is fine.
"""


def claude_images(ep_dir: Path, episode: dict) -> list:
    exe = shutil.which("claude")
    if not exe:
        return [{"area": "images", "rule": "AI ดูภาพ", "status": WARN, "detail": "claude CLI not found", "segment": "", "fix": ""}]
    rel = lambda p: p.relative_to(ROOT).as_posix()
    build = ep_dir / ".build"
    build.mkdir(exist_ok=True)
    out = build / "precheck-claude.json"
    out.unlink(missing_ok=True)
    images = sorted({rel(ep_dir / s["image"]) for s in episode.get("segments", []) if s.get("image") and (ep_dir / s["image"]).exists()})
    series_dir = ep_dir.parent.parent
    prompt = CLAUDE_PROMPT.format(ep=rel(ep_dir), series_md=rel(series_dir / "series.md"),
                                  lessons=rel(series_dir / "qa-lessons.md"), images="\n".join(images), out=rel(out))
    prompt_file = build / "precheck-prompt.md"
    prompt_file.write_text(prompt, encoding="utf-8")
    subprocess.run([exe, "-p", f"Read {rel(prompt_file)} and do exactly what it says.", "--session-id", str(uuid.uuid4()),
                    "--permission-mode", "acceptEdits", "--allowedTools", "Read", "Glob", "Grep", "Write",
                    "--disallowedTools", "WebFetch", "WebSearch"], cwd=ROOT, check=False, timeout=1200)
    if not out.exists():
        return [{"area": "images", "rule": "AI ดูภาพ", "status": WARN, "detail": "Claude ไม่ได้เขียนผล", "segment": "", "fix": ""}]
    return [dict(r, source="claude") for r in json.loads(out.read_text(encoding="utf-8")).get("rows", [])]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("episode_dir", type=Path)
    parser.add_argument("--stage", choices=("script", "images"), required=True)
    parser.add_argument("--no-claude", action="store_true")
    args = parser.parse_args()
    ep_dir = args.episode_dir.resolve()
    episode = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    if args.stage == "script":
        rows = script_checks(ep_dir, episode)
    else:
        rows = image_checks(ep_dir, episode)
        if not args.no_claude:
            rows += claude_images(ep_dir, episode)
    result = {"at": dt.datetime.now(THAI_TZ).isoformat(timespec="minutes"), "stage": args.stage, "rows": rows,
              "bad": sum(r["status"] == BAD for r in rows), "warn": sum(r["status"] == WARN for r in rows)}
    (ep_dir / f"precheck-{args.stage}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"precheck {args.stage} {ep_dir.name}: ❌ {result['bad']} · ⚠️ {result['warn']}")
    for r in rows:
        if r["status"] != OK:
            print(f"  [{r['area']}] {r['rule']} {r.get('segment', '')}: {r['detail'][:120]}")


if __name__ == "__main__":
    main()
