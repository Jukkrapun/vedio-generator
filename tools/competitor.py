"""Competitor study: why do other channels' Shorts get so many views? (user, 2026-12-18)

    python tools/competitor.py find --series my-friend [--q "extra keyword"] [--days 30] [--top 15]
    python tools/competitor.py analyze <url|video id> [...] [--no-control] [--series my-friend]
    python tools/competitor.py run --series my-friend [--top 5]      # find + analyze the top outliers
    python tools/competitor.py summary [--last 20]                   # patterns across all reports

find     YouTube Data API (YOUTUBE_API_KEY): Thai Shorts (<= 3 min) of the last N days for the series' keywords,
         ranked by OUTLIER score = views / median views of the channel's recent Shorts (a viral clip, not just
         a big channel), also views per subscriber. -> .ops/competitors/find-<date>-<series>.json
analyze  yt-dlp downloads the clip (YouTube or TikTok, max 720p; deleted afterwards unless --keep-video),
         frames every 0.25 s for the first 3 s then 1/s (max ~60), faster-whisper transcript, stats + top
         comments; for YouTube also a CONTROL clip = a quiet Short of the same channel. Claude (claude -p, reads
         every frame + the story-hook / vertical-edit / packaging skills) writes report.md (Thai) + report.json.
         -> .ops/competitors/videos/<id>/
summary  Claude reads every report.json -> .ops/competitors/patterns-<date>.md (+ .json with ideas per series).

We study patterns only: never copy scripts, images or audio of other channels.
"""
from __future__ import annotations

import argparse
import html
import datetime as dt
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from media import ROOT, probe_duration, run  # noqa: E402  (also puts ffmpeg on PATH)

OUT = ROOT / ".ops" / "competitors"
VIDEOS = OUT / "videos"
THAI_TZ = dt.timezone(dt.timedelta(hours=7))
API = "https://www.googleapis.com/youtube/v3/"
MAX_SHORT_SEC = 180
KEYWORDS = {  # edit freely; --q adds more
    "my-friend": ["เพื่อนกวน", "แกล้งเพื่อน", "เพื่อนสนิท ตลก", "ใครแพ้ คนนั้นจ่าย", "มุกเพื่อน"],
    "love-quotes": ["คำคมความรัก", "อกหัก", "แอบรัก", "คนที่ใช่"],
    "living-life": ["ชีวิตวัยทำงาน", "อยู่คนเดียว", "ความเหงา", "คิดมาก", "วัยผู้ใหญ่"],
    "work-talk": ["มนุษย์เงินเดือน", "ลาออก", "หัวหน้า", "เบิร์นเอาท์"],
}
SKILLS = ("story-hook-framework", "vertical-edit-techniques", "packaging")


# ---- YouTube Data API ---------------------------------------------------------------------------------------
def api(endpoint: str, **params) -> dict:
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        sys.exit("YOUTUBE_API_KEY not set in .env")
    url = API + endpoint + "?" + urllib.parse.urlencode({**params, "key": key})
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        sys.exit(f"YouTube API {endpoint}: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}")


def iso_seconds(d: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    days, h, mi, s = (int(x or 0) for x in m.groups())
    return days * 86400 + h * 3600 + mi * 60 + s


def videos(ids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(ids), 50):
        data = api("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))
        for it in data.get("items", []):
            st = it.get("statistics", {})
            out.append({"id": it["id"], "url": f"https://www.youtube.com/shorts/{it['id']}",
                        "title": it["snippet"]["title"], "channel": it["snippet"]["channelTitle"],
                        "channel_id": it["snippet"]["channelId"], "published": it["snippet"]["publishedAt"],
                        "seconds": iso_seconds(it["contentDetails"].get("duration", "")),
                        "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                        "comments": int(st.get("commentCount", 0))})
    return out


def channels(ids: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(ids), 50):
        data = api("channels", part="statistics,contentDetails", id=",".join(ids[i:i + 50]))
        for it in data.get("items", []):
            out[it["id"]] = {"subs": int(it["statistics"].get("subscriberCount", 0) or 0),
                             "uploads": it["contentDetails"]["relatedPlaylists"]["uploads"]}
    return out


def channel_shorts(uploads: str, min_age_days: int = 3) -> list[dict]:
    """The channel's latest <=50 uploads that are Shorts and at least a few days old (views settled a bit)."""
    data = api("playlistItems", part="contentDetails", playlistId=uploads, maxResults=50)
    ids = [it["contentDetails"]["videoId"] for it in data.get("items", [])]
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=min_age_days)
    return [v for v in videos(ids) if 0 < v["seconds"] <= MAX_SHORT_SEC
            and dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00")) < cutoff]


def find(series: str | None, extra: list[str], days: int, top: int) -> list[dict]:
    queries = (KEYWORDS.get(series, []) if series else []) + extra
    if not queries:
        sys.exit("no keywords: pass --series or --q")
    after = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids: list[str] = []
    for q in queries:  # 100 quota units per search (10,000/day free)
        data = api("search", part="id", q=f"{q} #shorts", type="video", videoDuration="short", order="viewCount",
                   regionCode="TH", relevanceLanguage="th", publishedAfter=after, maxResults=25)
        ids += [it["id"]["videoId"] for it in data.get("items", []) if it["id"]["videoId"] not in ids]
    found = [v for v in videos(ids) if 0 < v["seconds"] <= MAX_SHORT_SEC]
    found.sort(key=lambda v: -v["views"])
    found = found[:max(top * 2, 20)]  # outlier math only for the most viewed (1-2 units per channel)
    chans = channels(sorted({v["channel_id"] for v in found}))
    medians: dict[str, float] = {}
    for cid, ch in chans.items():
        views = [v["views"] for v in channel_shorts(ch["uploads"])]
        medians[cid] = statistics.median(views) if views else 0
    for v in found:
        ch = chans.get(v["channel_id"], {})
        v["subs"] = ch.get("subs", 0)
        v["channel_median"] = medians.get(v["channel_id"], 0)
        v["outlier"] = round(v["views"] / max(v["channel_median"], 1), 1)
        v["views_per_sub"] = round(v["views"] / v["subs"], 2) if v["subs"] else None
        v["engagement"] = round((v["likes"] + v["comments"]) / max(v["views"], 1) * 100, 2)
        age_h = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00"))).total_seconds() / 3600
        v["per_hour"] = round(v["views"] / max(age_h, 6))  # velocity: an overnight hit beats an old slow climber
    found.sort(key=lambda v: (-min(v["outlier"], 50), -v["views"]))
    found = found[:top]
    stamp = dt.datetime.now(THAI_TZ).strftime("%Y-%m-%d")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"find-{stamp}-{series or 'custom'}.json"
    path.write_text(json.dumps({"queries": queries, "days": days, "videos": found}, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    print(f"{'outlier':>8} {'views':>10} {'median':>8} {'subs':>9}  title / channel")
    for v in found:
        print(f"{v['outlier']:>7}x {v['views']:>10,} {int(v['channel_median']):>8,} {v['subs']:>9,}  "
              f"{v['title'][:60]} / {v['channel']}  {v['url']}")
    print(f"-> {path.relative_to(ROOT).as_posix()}")
    return found


# ---- download + break down ----------------------------------------------------------------------------------
def video_id(url: str) -> str:
    """Folder name under videos/ - web/lib/study.ts has the same rules (keep in sync)."""
    if m := re.search(r"pantip\.com/topic/(\d+)", url):
        return f"pantip-{m.group(1)}"
    m = re.search(r"(?:shorts/|v=|youtu\.be/|/video/|/reel/|/reels/)([\w-]{6,})", url)
    if m:
        return m.group(1)
    if re.fullmatch(r"[\w-]{11}", url):
        return url
    return re.sub(r"\W+", "-", url)[-40:]


def is_pantip(url: str) -> bool:
    return "pantip.com/topic/" in url


def is_youtube(url: str) -> bool:
    return "youtube.com" in url or "youtu.be" in url or bool(re.fullmatch(r"[\w-]{11}", url))


def fetch(url: str, headers: dict | None = None) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36",
                                               "Accept-Language": "th,en;q=0.8", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def text_of(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>", "\n", fragment)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def prepare_pantip(url: str, args) -> Path:
    """Pantip thread = a topic source, not a format: title, story and the most-liked comments."""
    folder = VIDEOS / video_id(url)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "meta.json").exists() and not args.force:
        return folder
    tid = re.search(r"pantip\.com/topic/(\d+)", url).group(1)
    page = fetch(f"https://pantip.com/topic/{tid}")
    title = re.search(r'<meta property="og:title" content="([^"]+)', page)
    story = re.search(r'class="display-post-story"[^>]*>(.*?)</div>', page, re.S)
    comments = []
    try:
        data = json.loads(fetch(f"https://pantip.com/forum/topic/render_comments?tid={tid}&param=&type=3",
                                {"X-Requested-With": "XMLHttpRequest", "Referer": url}))
        rows = sorted(data.get("comments", []), key=lambda c: -int(c.get("point") or 0))
        comments = [{"points": int(c.get("point") or 0), "text": text_of(c.get("message", ""))[:600]} for c in rows[:20]]
    except (urllib.error.URLError, json.JSONDecodeError, ValueError) as e:
        print(f"  pantip comments: {e}")
    meta = {"id": folder.name, "url": url, "kind": "pantip", "title": html.unescape(title.group(1)) if title else "",
            "story": text_of(story.group(1))[:6000] if story else "", "top_comments": comments,
            "prepared_at": dt.datetime.now(THAI_TZ).isoformat(timespec="minutes")}
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder


def download(url: str, folder: Path) -> tuple[Path, dict]:
    import yt_dlp
    opts = {"format": "bv*[height<=720]+ba/b[height<=720]/b", "merge_output_format": "mp4",
            "outtmpl": str(folder / "video.%(ext)s"), "quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as e:
        if "CERTIFICATE" not in str(e).upper():
            raise
        with yt_dlp.YoutubeDL({**opts, "nocheckcertificate": True}) as ydl:  # TLS inspection on this PC
            info = ydl.extract_info(url, download=True)
    files = sorted(folder.glob("video.*"), key=lambda p: p.stat().st_size, reverse=True)
    if not files:
        raise RuntimeError(f"yt-dlp saved nothing for {url}")
    keep = ("title", "description", "uploader", "channel", "channel_follower_count", "view_count", "like_count",
            "comment_count", "repost_count", "duration", "upload_date", "tags", "webpage_url")
    return files[0], {k: info.get(k) for k in keep if info.get(k) is not None}


def frames(video: Path, folder: Path) -> list[str]:
    fdir = folder / "frames"
    shutil.rmtree(fdir, ignore_errors=True)
    fdir.mkdir()
    dur = probe_duration(video)
    # first 3 s every 0.25 s (the hook), then 1/s, at most ~50 after the hook
    run(["ffmpeg", "-y", "-loglevel", "error", "-t", "3", "-i", str(video), "-vf", "fps=4,scale=360:-2",
         str(fdir / "a%03d.jpg")])
    rate = min(1.0, 50 / max(dur - 3, 1))
    if dur > 3.5:
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "3", "-i", str(video), "-vf", f"fps={rate:.4f},scale=360:-2",
             str(fdir / "b%03d.jpg")])
    names = []
    for f in sorted(fdir.glob("a*.jpg")):
        t = (int(f.stem[1:]) - 1) * 0.25
        names.append(f.rename(fdir / f"t{t:06.2f}.jpg").name)
    for f in sorted(fdir.glob("b*.jpg")):
        t = 3 + (int(f.stem[1:]) - 1) / rate
        names.append(f.rename(fdir / f"t{t:06.2f}.jpg").name)
    return sorted(names)


_whisper = None


def transcript(video: Path, model: str) -> list[dict]:
    global _whisper
    from faster_whisper import WhisperModel
    from transcribe import load_audio
    if _whisper is None:
        _whisper = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = _whisper.transcribe(load_audio(str(video)), language="th", vad_filter=True, beam_size=5)
    return [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segs]


def top_comments(vid: str) -> list[str]:
    try:
        data = api("commentThreads", part="snippet", videoId=vid, order="relevance", maxResults=20)
    except SystemExit:  # comments off
        return []
    return [it["snippet"]["topLevelComment"]["snippet"]["textOriginal"][:300] for it in data.get("items", [])]


def prepare(url: str, args, role: str) -> Path:
    vid = video_id(url)
    folder = VIDEOS / vid
    folder.mkdir(parents=True, exist_ok=True)
    meta_path = folder / "meta.json"
    if meta_path.exists() and (folder / "transcript.json").exists() and (folder / "frames").exists() and not args.force:
        print(f"  {vid}: already prepared")
        return folder
    print(f"  {vid}: download ({role}) ...")
    video, meta = download(url, folder)
    meta.update(id=vid, url=url, role=role, prepared_at=dt.datetime.now(THAI_TZ).isoformat(timespec="minutes"))
    if is_youtube(url) and os.environ.get("YOUTUBE_API_KEY"):
        api_rows = videos([vid])
        if api_rows:
            meta["api"] = api_rows[0]
            ch = channels([api_rows[0]["channel_id"]]).get(api_rows[0]["channel_id"], {})
            meta["api"]["subs"] = ch.get("subs")
        meta["top_comments"] = top_comments(vid)
    print(f"  {vid}: frames + transcript ...")
    meta["frames"] = frames(video, folder)
    (folder / "transcript.json").write_text(json.dumps(transcript(video, args.model), ensure_ascii=False, indent=2),
                                            encoding="utf-8")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if not args.keep_video:
        video.unlink(missing_ok=True)
    return folder


def pick_control(url: str) -> str | None:
    """A quiet Short of the same channel (lowest views of its recent Shorts) to compare against."""
    if not is_youtube(url) or not os.environ.get("YOUTUBE_API_KEY"):
        return None
    vid = video_id(url)
    rows = videos([vid])
    if not rows:
        return None
    ch = channels([rows[0]["channel_id"]]).get(rows[0]["channel_id"])
    if not ch:
        return None
    others = [v for v in channel_shorts(ch["uploads"], min_age_days=5) if v["id"] != vid]
    if len(others) < 3:
        return None
    others.sort(key=lambda v: v["views"])
    return others[len(others) // 5]["url"]  # 20th percentile: quiet but not a broken upload


# ---- Claude -------------------------------------------------------------------------------------------------
def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def run_claude(prompt: str, prompt_file: Path) -> None:
    exe = shutil.which("claude")
    if not exe:
        sys.exit("claude CLI not found - run on the host")
    prompt_file.write_text(prompt, encoding="utf-8")
    env = dict(os.environ)
    acct = ROOT / ".ops" / "claude-account.json"  # same login the worker uses
    if acct.exists():
        d = json.loads(acct.read_text(encoding="utf-8")).get("dir")
        if d:
            env["CLAUDE_CONFIG_DIR"] = d
    subprocess.run([exe, "-p", f"Read {rel(prompt_file)} and do exactly what it says.", "--session-id", str(uuid.uuid4()),
                    "--permission-mode", "acceptEdits", "--allowedTools", "Read", "Glob", "Grep", "Write",
                    "--disallowedTools", "WebFetch", "WebSearch"], cwd=ROOT, env=env, check=False, timeout=2400)


def block(folder: Path, label: str) -> str:
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    tr = json.loads((folder / "transcript.json").read_text(encoding="utf-8"))
    frame_list = ", ".join(f"{rel(folder / 'frames')}/{n}" for n in meta.pop("frames", []))
    lines = "\n".join(f"[{s['start']:.2f}-{s['end']:.2f}] {s['text']}" for s in tr) or "(no speech)"
    return (f"\n\n## {label}: {meta.get('title', '')}\n\n### Stats + metadata\n```json\n"
            f"{json.dumps(meta, ensure_ascii=False, indent=2)}\n```\n\n### Transcript (Whisper, may mishear)\n{lines}\n\n"
            f"### Frames (file name = second in the clip; t000.00-t002.75 = every 0.25 s)\n{frame_list}\n")


IDEA_SCHEMA = """{"series": "<one of our series>", "kind": "new", "title": "<Thai working title>",
   "angle": "<1-2 sentences: situation + twist, OUR version>", "hooks": ["<hook line 1>", "<hook line 2>"],
   "why": "<which pattern of this clip it uses>", "scores": {"fit": 0-10, "trend": 0-10, "fresh": 0-10}, "expires": null}"""

OWNER_NOTE = "\n\n# The owner sent this link himself. His note (why he liked it / what to look at):\n{note}\n"

ANALYZE_PROMPT = """You are a short-form video analyst for the Thai faceless channel "ตอนตีสอง" (quiet, late-night, honest;
AI images + voice; series: love-quotes, living-life, my-friend comedy duo, work-talk). Explain WHY the TARGET
Short below got so many views (or why the owner liked it), precisely enough that we can apply the lessons.

Steps:
1. Read EVERY frame file of the TARGET (Read tool, one by one, in time order). Look closely at the first 3 s.
2. If there is a CONTROL clip (a quiet Short of the same channel), Read its first-3-s frames and every 2nd later
   frame too. The differences between TARGET and CONTROL are the strongest evidence - lead with them.
3. Use the skills below (hook in 1.5 s, open loop by 3 s, change every 3-5 s, payoff/twist, loop ending,
   9:16 framing, subtitles, packaging) as your checklist. Use the top comments as evidence of what viewers felt.
4. Separate what is about the CONTENT (transferable) from luck/channel size/trend timing (not transferable).
5. We only learn patterns: never suggest copying their script, jokes, characters, images or audio.
6. Our channel is AI images + voice (no filming): translate every lesson into what we can do in that format.

Write two files:
- {md}: a Thai report for the owner (markdown): one-line verdict; timeline table of the first 3 s (time /
  what is on screen / text / spoken); structure beat by beat; editing pace (cuts or visual changes per 10 s,
  subtitle style, sound); why it works (ranked, each with evidence: a frame, a line or a comment); TARGET vs
  CONTROL; what to take for our channel (per series, concrete: hook text, first shot, structure) and what NOT to copy.
- {js}: JSON, English keys, Thai values:
{{"id": "...", "kind": "video", "title": "<their title>", "verdict": "...",
  "format": "<short label e.g. 'POV skit', 'text-on-screen story', 'duo bet'>",
  "hook": {{"first_frame": "...", "on_screen_text": "...", "first_line": "...", "seconds_to_open_loop": 0.0, "why": "..."}},
  "structure": ["beat 1", "..."], "cuts_per_10s": 0.0, "length_s": 0, "loop_ending": true,
  "why_it_works": [{{"reason": "...", "evidence": "...", "transferable": true}}],
  "vs_control": ["..."], "for_us": [{{"series": "my-friend", "idea": "...", "how": "..."}}], "do_not_copy": ["..."],
  "ideas": [1-3 ORIGINAL episode ideas for our series that use the pattern, each {idea}]}}
"""

PANTIP_PROMPT = """You are the content researcher of the Thai faceless channel "ตอนตีสอง" (quiet, late-night, honest;
series: love-quotes, living-life, my-friend comedy duo of two best friends, work-talk). Below is a Pantip thread.
Pantip is a TOPIC source, not a video format: find the real feeling, situation or argument that made people reply,
the lines commenters agreed with most (points), and turn it into ORIGINAL episode ideas for our series. Never copy
a poster's personal story as-is or name them; keep only the universal situation.

Write two files:
- {md}: Thai markdown for the owner: one-line verdict (why this thread got attention); the core situation/feeling;
  the 3-5 most agreed comments and what they reveal; which series fits and why; the ideas below with hook lines.
- {js}: JSON, English keys, Thai values:
{{"id": "...", "kind": "pantip", "title": "<thread title>", "verdict": "...", "format": "Pantip: <topic label>",
  "core": "...", "audience_lines": ["<what people agreed with>"],
  "for_us": [{{"series": "...", "idea": "...", "how": "..."}}], "do_not_copy": ["..."],
  "ideas": [1-4 ORIGINAL episode ideas, each {idea}]}}

# Thread
```json
{thread}
```
"""

SUMMARY_PROMPT = """You are the content strategist of the Thai faceless channel "ตอนตีสอง". Below are analyses of other
channels' viral Thai Shorts and Pantip threads (report.json files). Read each listed file plus every
content/<series>/series.md (their "First 2 seconds" sections) and content/<series>/qa-lessons.md if present.

Find PATTERNS that repeat across clips (with counts, e.g. "7/10 open with ..."), not single-clip trivia. Then say
what we should change, per series, ranked by expected impact, and which ideas to test first (2-week tests: what
to measure). Patterns only, never copying anyone's content. Thai for the owner, English keys.

Write:
- {md}: Thai markdown: top patterns (count + example ids), hook patterns, structure/pacing, packaging, what is
  luck/trend (ignore), recommended changes per series (quote the series.md line to change + the new wording),
  first 3 tests.
- {js}: {{"patterns": [{{"pattern": "...", "count": "7/10", "examples": ["id"]}}],
  "changes": [{{"series": "...", "change": "...", "series_md_line": "...", "new_wording": "..."}}],
  "ideas": [0-5 ideas that combine several patterns, each {idea}], "tests": ["..."]}}

Reports:
{reports}
"""


def skills_text() -> str:
    parts = []
    for name in SKILLS:
        p = ROOT / ".claude" / "skills" / name / "SKILL.md"
        if p.exists():
            parts.append(f"\n\n# skill {name}\n\n{p.read_text(encoding='utf-8')}")
    return "".join(parts)


def add_ideas(ideas: list[dict], label: str, url: str) -> int:
    """Put Claude's ideas into the Content Scout backlog (.ops/scout/ideas.json) -> web page "ไอเดีย" (👍/👎)."""
    from scout import IDEAS, load_ideas, norm, series_list
    store = load_ideas()
    known = {norm(i["title"]) for i in store["ideas"]}
    stamp = dt.datetime.now(THAI_TZ).isoformat(timespec="minutes")
    added = 0
    for idea in ideas or []:
        if not isinstance(idea, dict) or not idea.get("title") or norm(idea["title"]) in known \
                or idea.get("series") not in series_list():
            continue
        s = idea.get("scores") or {}
        idea.setdefault("kind", "new")
        idea.setdefault("hooks", [])
        idea.setdefault("expires", None)
        idea["sources"] = [{"label": label, "url": url}] + list(idea.get("sources") or [])
        idea.update(id=uuid.uuid4().hex[:8], status="new", created=stamp, mode="study",
                    score=round(s.get("fit", 0) * 0.5 + s.get("trend", 0) * 0.2 + s.get("fresh", 0) * 0.3, 1))
        store["ideas"].append(idea)
        known.add(norm(idea["title"]))
        added += 1
    if added:
        IDEAS.parent.mkdir(parents=True, exist_ok=True)
        IDEAS.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    return added


def finish(folder: Path, js: Path, md: Path, label: str, url: str, note: str) -> Path | None:
    if not js.exists():
        print(f"  !! Claude wrote no report for {folder.name}")
        return None
    report = json.loads(js.read_text(encoding="utf-8"))
    report.update(url=url, note=note or report.get("note", ""), analyzed_at=dt.datetime.now(THAI_TZ).isoformat(timespec="minutes"))
    report["ideas_added"] = add_ideas(report.get("ideas", []), label, url)
    js.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> {rel(md)} · {report['ideas_added']} idea(s) -> ไอเดีย")
    return folder


def analyze(url: str, args, source: str = "") -> Path | None:
    print(f"analyze {url}")
    note = getattr(args, "note", "") or ""
    if is_pantip(url):
        folder = prepare_pantip(url, args)
        md, js = folder / "report.md", folder / "report.json"
        js.unlink(missing_ok=True)
        thread = (folder / "meta.json").read_text(encoding="utf-8")
        prompt = PANTIP_PROMPT.format(md=rel(md), js=rel(js), idea=IDEA_SCHEMA, thread=thread)
        if note:
            prompt += OWNER_NOTE.format(note=note)
        print(f"  {folder.name}: Claude ...")
        run_claude(prompt, folder / "prompt.md")
        return finish(folder, js, md, source or "Pantip ที่คุณส่ง", url, note)
    folder = prepare(url, args, "target")
    control = None if args.no_control else pick_control(url)
    cfolder = prepare(control, args, "control") if control else None
    md, js = folder / "report.md", folder / "report.json"
    js.unlink(missing_ok=True)
    prompt = ANALYZE_PROMPT.format(md=rel(md), js=rel(js), idea=IDEA_SCHEMA) + block(folder, "TARGET")
    if cfolder:
        prompt += block(cfolder, "CONTROL (quiet clip of the same channel)")
    if note:
        prompt += OWNER_NOTE.format(note=note)
    if args.series:
        sm = ROOT / "content" / args.series / "series.md"
        if sm.exists():
            prompt += f"\n\n# Our series it was found for: {args.series}\n\n{sm.read_text(encoding='utf-8')}"
    prompt += skills_text()
    print(f"  {folder.name}: Claude ...")
    run_claude(prompt, folder / "prompt.md")
    return finish(folder, js, md, source or "คลิปที่คุณส่ง", url, note)


def summary(reports: list[Path] | None = None, last: int = 20) -> Path | None:
    reports = reports or sorted(VIDEOS.glob("*/report.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:last]
    if not reports:
        sys.exit("no reports yet - run analyze first")
    stamp = dt.datetime.now(THAI_TZ).strftime("%Y-%m-%d")
    md, js = OUT / f"patterns-{stamp}.md", OUT / f"patterns-{stamp}.json"
    prompt = SUMMARY_PROMPT.format(md=rel(md), js=rel(js), idea=IDEA_SCHEMA, reports="\n".join(f"- {rel(p)}" for p in reports))
    run_claude(prompt, OUT / f"patterns-{stamp}.prompt.md")
    if not md.exists():
        print("!! Claude wrote no summary")
        return None
    if js.exists():
        data = json.loads(js.read_text(encoding="utf-8"))
        n = add_ideas(data.get("ideas", []), f"สรุปรูปแบบคลิปไวรัล {stamp}", "")
        print(f"   {n} idea(s) -> ไอเดีย")
    print(f"-> {rel(md)}")
    return md


# ---- auto mode (worker job "competitor" {mode: auto}, scheduled by ops/worker.py queue_competitor) ------------
AUTO_FILE = OUT / "auto.json"
AUTO_DEFAULT = {"enabled": True, "every_day": True, "weekday": 6, "at": "02:00", "days": 7, "min_outlier": 3.0,
                "max_per_run": 3, "series": {"my-friend": 3, "love-quotes": 1, "living-life": 1, "work-talk": 0}}
# YouTube Data API quota (10,000 units/day): one series ~ 5 searches x 100 + ~60 for videos/channels = ~560,
# so a daily scan of 3 series is ~1,700 units. The real cost is Claude: max_per_run caps the analyses per run.


def auto_config() -> dict:
    cfg = json.loads(AUTO_FILE.read_text(encoding="utf-8")) if AUTO_FILE.exists() else {}
    return {**AUTO_DEFAULT, **cfg, "series": {**AUTO_DEFAULT["series"], **(cfg.get("series") or {})}}


def auto(args) -> None:
    """Scan every series' keywords (daily or weekly), analyze the strongest NEW outliers (fastest views per hour
    first, at most `series[x]` per series and `max_per_run` in total), then the weekly pattern summary on `weekday`."""
    cfg = auto_config()
    now = dt.datetime.now(THAI_TZ)
    done_ids = {p.parent.name for p in VIDEOS.glob("*/report.json")}
    log = {"at": now.isoformat(timespec="minutes"), "analyzed": [], "errors": [], "scanned": 0}
    candidates = []
    for series, n in cfg["series"].items():
        if n <= 0 or series not in KEYWORDS:
            continue
        try:
            found = find(series, [], int(cfg["days"]), 15)
        except SystemExit as e:
            log["errors"].append(f"{series}: {e}")
            continue
        log["scanned"] += len(found)
        hits = [v for v in found if v["id"] not in done_ids and v["outlier"] >= cfg["min_outlier"]]
        hits.sort(key=lambda v: -v["per_hour"])
        candidates += [(series, v) for v in hits[:n]]
    candidates.sort(key=lambda sv: -sv[1]["per_hour"])
    for series, v in candidates[:int(cfg["max_per_run"])]:
        args.series = series
        done_ids.add(v["id"])
        try:
            label = f"คลิปไวรัล ({v['outlier']}x ของช่อง {v['channel']}, {v['per_hour']:,} วิว/ชม.)"
            if analyze(v["url"], args, source=label):
                log["analyzed"].append({"series": series, "id": v["id"], "title": v["title"], "outlier": v["outlier"], "per_hour": v["per_hour"]})
        except Exception as e:  # one broken download must not stop the run
            log["errors"].append(f"{v['id']}: {e.__class__.__name__}: {str(e)[:200]}")
    # pattern summary once a week (needs several reports to see a pattern)
    if not cfg["every_day"] or now.weekday() == int(cfg["weekday"]):
        week_ago = (now - dt.timedelta(days=7)).isoformat()
        recent = [p for p in VIDEOS.glob("*/report.json")
                  if json.loads(p.read_text(encoding="utf-8")).get("analyzed_at", "") >= week_ago]
        if len(recent) >= 2 and (md := summary(recent)):
            log["summary"] = rel(md)
    state = OUT / "auto-state.json"
    old = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    state.write_text(json.dumps({**old, "last": log}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"auto: scanned {log['scanned']}, analyzed {len(log['analyzed'])}, errors {len(log['errors'])}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["find", "analyze", "run", "summary", "auto"])
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--series", choices=sorted(KEYWORDS))
    ap.add_argument("--note", default="", help="analyze: the owner's note (why he liked the clip)")
    ap.add_argument("--q", action="append", default=[], help="extra search keyword (repeatable)")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--top", type=int, default=None)
    ap.add_argument("--min-outlier", type=float, default=3.0, help="run: only analyze clips >= this outlier score")
    ap.add_argument("--no-control", action="store_true")
    ap.add_argument("--keep-video", action="store_true")
    ap.add_argument("--force", action="store_true", help="re-download/re-transcribe even if prepared")
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--last", type=int, default=20)
    args = ap.parse_args()

    if args.command == "find":
        find(args.series, args.q, args.days, args.top or 15)
    elif args.command == "analyze":
        if not args.urls:
            sys.exit("analyze needs at least one URL or video id")
        ok = [analyze(url if "/" in url else f"https://www.youtube.com/shorts/{url}", args) for url in args.urls]
        if not all(ok):
            sys.exit(1)
    elif args.command == "run":
        found = find(args.series, args.q, args.days, 15)
        picks = [v for v in found if v["outlier"] >= args.min_outlier][:args.top or 5] or found[:args.top or 5]
        done = [f / "report.json" for v in picks if (f := analyze(v["url"], args))]
        if len(done) >= 2:
            summary(done)
    elif args.command == "auto":
        auto(args)
    else:
        summary(last=args.last)


if __name__ == "__main__":
    main()
