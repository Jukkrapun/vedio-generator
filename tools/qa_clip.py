"""Automatic QA of a rendered short (phase B, user 2026-12-12): scores it for the owner before the final approval.

    python tools/qa_clip.py content/<series>/episodes/<episode> [--no-claude]

1. Measured checks (no AI): duration vs series.md, image brightness (too dark), black frames + loudness of the
   render (ffmpeg), spoken words vs script (local Whisper), publish.md complete + playlist name = series.md.
2. Claude review (`claude -p`, Read only + Write of one file): script (hook / open loop / twist / tone / repeats),
   every image + frames of the render (art-director QA), packaging + policy - a ✅/⚠️/❌ table with concrete fixes.
Writes <episode>/qa.json (shown on the review page, summarised in the Telegram ping). Never approves anything.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from media import ROOT, output_path, run

THAI_TZ = dt.timezone(dt.timedelta(hours=7))
OK, WARN, BAD = "ok", "warn", "bad"


def check(rows: list, area: str, rule: str, status: str, detail: str, segment: str = "", fix: str = "") -> None:
    rows.append({"area": area, "rule": rule, "status": status, "detail": detail, "segment": segment, "fix": fix})


def is_story(episode: dict) -> bool:
    return episode.get("mode") == "story"


def seg_text(seg: dict) -> str:
    text = seg.get("text", "")
    return str(text.get("th", "") if isinstance(text, dict) else text)  # story: {"th": ...}


def spoken_text(episode: dict) -> str:
    return " ".join(re.sub(r"\[[^\]]*\]", "", seg_text(s)) for s in episode.get("segments", []) if not s.get("skip"))


def timeline_file(ep_dir: Path, episode: dict) -> Path:
    return ep_dir / "audio" / ("th/timeline.json" if is_story(episode) else "timeline.json")


def norm(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", s)


def measured(ep_dir: Path, episode: dict, video: Path) -> list:
    rows: list = []
    series_md = (ep_dir.parent.parent / "series.md").read_text(encoding="utf-8")
    # duration
    dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)]).strip())
    hard = re.search(r"Max duration\s*\|\s*(\d+)", series_md)
    target = re.search(r"Target duration\s*\|[^|\d]*(\d+)\s*(?:[–-]\s*(\d+))?", series_md)
    if is_story(episode):  # long-form (night-stories): 6-15 min, series.md gives minutes
        status = OK if 300 <= dur <= 1080 else WARN
        check(rows, "render", "ความยาว", status, f"{dur / 60:.1f} นาที (เป้า 6-15 นาที)")
    elif hard and dur > int(hard.group(1)):
        check(rows, "render", "ความยาว", BAD, f"{dur:.1f}s เกิน {hard.group(1)}s", fix="ตัด segment หรือย่อบท")
    elif target:
        lo, hi = int(target.group(1)), int(target.group(2) or target.group(1))
        status = OK if lo * 0.7 <= dur <= hi * 1.3 else WARN
        check(rows, "render", "ความยาว", status, f"{dur:.1f}s (เป้า {lo}-{hi}s)")
    # image brightness
    from PIL import Image, ImageStat
    for seg in episode.get("segments", []):
        img = seg.get("image")
        if not img or seg.get("skip") or not (ep_dir / img).exists():
            continue
        lum = ImageStat.Stat(Image.open(ep_dir / img).convert("L").resize((256, 455))).mean[0]
        if lum < 38:
            check(rows, "images", "ความสว่างภาพ", BAD if lum < 28 else WARN, f"{img} มืด (ค่าเฉลี่ย {lum:.0f}/255)",
                  seg.get("id", ""), "regen ให้สว่างขึ้น: เพิ่มแหล่งแสงที่ตัวละคร/ใบหน้า (rim light, จอมือถือ, โคมไฟ)")
    if not any(r["rule"] == "ความสว่างภาพ" for r in rows):
        check(rows, "images", "ความสว่างภาพ", OK, "ไม่มีภาพมืดเกินไป")
    # black frames + loudness
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", "blackdetect=d=0.4:pix_th=0.06",
                          "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)
    check(rows, "render", "เฟรมดำ", WARN if blacks else OK,
          ", ".join(f"{float(a):.1f}-{float(b):.1f}s" for a, b in blacks) or "ไม่มี", fix="เช็กภาพ/transition ช่วงนั้น" if blacks else "")
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    if lufs:
        val = float(lufs[-1])
        # render_reel.py normalises to -14 LUFS since 2026-12-12; older renders sit at -21..-24
        good = -16 <= val <= -12
        check(rows, "render", "ความดังเสียง", OK if good else WARN, f"{val:.1f} LUFS (เป้า -14)",
              fix="" if good else "เรนเดอร์ใหม่ (render_reel.py ปรับเป็น -14 LUFS ให้เอง)" if val < -16 else "เสียงดังเกิน เช็กเพลง/เสียงพากย์")
    # spoken words vs script
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from faster_whisper import WhisperModel
        from transcribe import load_audio
        model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
        audio, expected = load_audio(str(video)), spoken_text(episode)
        if is_story(episode):  # whisper on CPU takes >15 min for 7 min: check the first 2 min only
            tl = timeline_file(ep_dir, episode)
            done = {t["id"] for t in json.loads(tl.read_text(encoding="utf-8")).get("segments", []) if t.get("end", 1e9) <= 120}
            audio = audio[: 16000 * 120]
            expected = " ".join(re.sub(r"\[[^\]]*\]", "", seg_text(s)) for s in episode.get("segments", [])
                                if s.get("id") in done and not s.get("skip"))
        segs, _ = model.transcribe(audio, language="th", vad_filter=True, beam_size=5)
        heard = " ".join(s.text.strip() for s in segs)
        ratio = difflib.SequenceMatcher(None, norm(expected), norm(heard), autojunk=False).ratio()
        check(rows, "voice", "เสียงตรงบท", OK if ratio >= 0.75 else WARN if ratio >= 0.6 else BAD,
              f"ตรง {ratio:.0%} · ได้ยิน: {heard[:160]}", fix="" if ratio >= 0.75 else "ฟังช่วงที่เพี้ยน / อัดเสียง segment นั้นใหม่")
    except Exception as exc:
        check(rows, "voice", "เสียงตรงบท", WARN, f"ตรวจไม่ได้ ({exc.__class__.__name__})")
    # publish.md
    pub = (ep_dir / "publish.md").read_text(encoding="utf-8") if (ep_dir / "publish.md").exists() else ""
    blocks = (("YouTube", "## YouTube: Thai"),) if is_story(episode) else (("YouTube", "## YouTube"), ("TikTok", "## TikTok"), ("Facebook", "## Facebook"))
    for name, head in blocks:
        sec = re.search(re.escape(head) + r"(.*?)(?:\n## |\Z)", pub, re.S)
        block = re.search(r"```\n(.*?)\n```", sec.group(1), re.S) if sec else None
        status = OK if block and not re.search(r"<(?!paste )", block.group(1)) else BAD
        check(rows, "publish", f"publish.md · {name}", status, "ครบ" if status == OK else "ยังไม่ได้กรอก", fix="" if status == OK else "เขียนแคปชันให้ครบ")
    want = re.search(r"Playlist:\s*`([^`]+)`", series_md)
    have = re.search(r"^- Playlist:\s*(.+)$", pub, re.M)
    if is_story(episode):  # night-stories playlist lines are notes; publish_yt.py --long resolves the real one
        want = None
    if want:
        same = bool(have) and have.group(1).strip() == want.group(1).strip()
        check(rows, "publish", "playlist", OK if same else BAD, have.group(1).strip() if have else "ไม่มี",
              fix="" if same else f"ใช้ {want.group(1)}")
    return rows


CLAUDE_PROMPT = """You are the QA reviewer of the Thai channel "ตอนตีสอง" (quiet, late-night, honest tone). Review the
short clip below BEFORE the owner approves it. Be strict but fair; judge what a viewer on a phone will feel.

The script, publish text, series rules and the 4 skills are at the end of THIS file - use them.
You MUST open (Read tool) every one of these files and look at it, one by one:
- segment images: {images}
- one frame from the middle of each segment of the FINAL render (file name = segment id, in time order): {frames}
Name the segment in every finding.
Measured checks already done (do not redo, use them): {measured}

Write ONLY this JSON to {out} with the Write tool:
{{"score": <0-10 overall, how ready to post>,
  "summary": "<2 Thai sentences: biggest strength + biggest problem>",
  "rows": [{{"area": "script|images|render|publish|policy", "rule": "<Thai, short>", "status": "ok|warn|bad",
            "segment": "<segment id or empty>", "detail": "<Thai, what you saw>", "fix": "<Thai, concrete fix or empty>"}}],
  "regen": [{{"segment": "<id>", "reason": "<Thai>", "prompt_hint": "<English addition for the image prompt>"}}]}}
Cover at least: hook in 1.5s, open loop by 3s, twist/punchline, tone fits the series, repeats a recent episode?,
character consistency, anatomy/hands/faces, text or garbage in images, subtitle readability/safe zones, honest
title/caption, AI label reminders, anything risky for YouTube "repetitive content".
"""


def claude_review(ep_dir: Path, episode: dict, video: Path, rows: list) -> dict:
    exe = shutil.which("claude")
    if not exe:
        return {"error": "claude CLI not found"}
    build = ep_dir / ".build"
    build.mkdir(exist_ok=True)
    # one frame per segment (middle of its time window in audio/timeline.json): no guessing inside a tiled strip
    for old in build.glob("qa-frame-*.jpg"):
        old.unlink()
    tl = timeline_file(ep_dir, episode)
    timeline = json.loads(tl.read_text(encoding="utf-8")) if tl.exists() else {}
    frame_files = []
    image_of = {s.get("id"): s.get("image") for s in episode.get("segments", [])}
    seen_images = set()
    for n, seg in enumerate(timeline.get("segments", [])):
        if "start" not in seg or "end" not in seg:
            continue
        if is_story(episode):  # long-form: one frame per image (60+ segments share ~10 images)
            img = image_of.get(seg.get("id"))
            if img in seen_images:
                continue
            seen_images.add(img)
        f = build / f"qa-frame-{n:02d}-{seg.get('id', n)}.jpg"
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{(seg['start'] + seg['end']) / 2:.2f}", "-i", str(video),
             "-frames:v", "1", "-vf", "scale=540:-1", str(f)])
        frame_files.append(f)
    out = build / "qa-claude.json"
    out.unlink(missing_ok=True)
    rel = lambda p: p.relative_to(ROOT).as_posix()
    images = sorted({rel(ep_dir / s["image"]) for s in episode.get("segments", []) if s.get("image") and (ep_dir / s["image"]).exists()})
    template = CLAUDE_PROMPT
    if is_story(episode):
        template = template.replace("short clip below", "LONG-FORM 16:9 YouTube video below (6-8 min, Thai, story mode)")             .replace("one frame from the middle of each segment", "one frame for each image as it first appears")             .replace("subtitle readability/safe zones", "subtitle readability, chapters per beat, thumbnail line in publish.md, warm closer")
    prompt = template.format(ep=rel(ep_dir), series=rel(ep_dir.parent.parent), images=", ".join(images),
                                  frames=", ".join(rel(f) for f in frame_files),
                                  measured=json.dumps([{k: r[k] for k in ("rule", "status", "detail")} for r in rows], ensure_ascii=False),
                                  out=rel(out))
    read = lambda p: p.read_text(encoding="utf-8") if p.exists() else "(missing)"
    skills = ROOT / ".claude" / "skills"
    docs = [("episode.json", ep_dir / "episode.json"), ("script.md", ep_dir / "script.md"),
            ("publish.md", ep_dir / "publish.md"), ("series.md", ep_dir.parent.parent / "series.md")]
    docs += [(f"skill {n}", skills / n / "SKILL.md")
             for n in ("story-hook-framework", "packaging" if is_story(episode) else "vertical-edit-techniques", "art-director", "policy-check")]
    sep = chr(10) * 2
    prompt += "".join(f"{sep}# {title}{sep}{read(path)}" for title, path in docs)
    prompt_file = build / "qa-prompt.md"
    prompt_file.write_text(prompt, encoding="utf-8")
    subprocess.run([exe, "-p", f"Read {rel(prompt_file)} and do exactly what it says.", "--session-id", str(uuid.uuid4()),
                    "--permission-mode", "acceptEdits", "--allowedTools", "Read", "Glob", "Grep", "Write",
                    "--disallowedTools", "WebFetch", "WebSearch"], cwd=ROOT, check=False, timeout=1500)
    if not out.exists():
        return {"error": "Claude did not write its review"}
    return json.loads(out.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("episode_dir", type=Path)
    parser.add_argument("--no-claude", action="store_true")
    args = parser.parse_args()
    ep_dir = args.episode_dir.resolve()
    episode = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    video = output_path(ep_dir, "story-th") if is_story(episode) else output_path(ep_dir)
    if not video.exists():
        sys.exit(f"no render: {video}")
    rows = measured(ep_dir, episode, video)
    ai = {} if args.no_claude else claude_review(ep_dir, episode, video, rows)
    all_rows = rows + [dict(r, source="claude") for r in ai.get("rows", [])]
    bad = sum(r["status"] == BAD for r in all_rows)
    warn = sum(r["status"] == WARN for r in all_rows)
    result = {"at": dt.datetime.now(THAI_TZ).isoformat(timespec="minutes"), "video": video.name,
              "score": ai.get("score"), "summary": ai.get("summary", ""), "bad": bad, "warn": warn,
              "verdict": "bad" if bad else "warn" if warn else "ok", "rows": all_rows, "regen": ai.get("regen", []),
              **({"error": ai["error"]} if ai.get("error") else {})}
    (ep_dir / "qa.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    try:  # recurring problems -> content/<series>/qa-lessons.md, read before the next script/images
        from qa_lessons import build
        build(ep_dir.parent.parent)
    except Exception as exc:
        print(f"qa_lessons failed: {exc!r}")
    icon = {"ok": "✅", "warn": "⚠️", "bad": "❌"}
    print(f"QA {ep_dir.name}: score {result['score']} · ❌ {bad} · ⚠️ {warn}")
    for r in all_rows:
        if r["status"] != OK:
            print(f"  {icon[r['status']]} [{r['area']}] {r['rule']} {r.get('segment', '')}: {r['detail'][:120]}")


if __name__ == "__main__":
    main()
