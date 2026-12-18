"""Ops dashboard job runner: executes queued jobs from .ops/jobs/ one at a time.

Usage:
    python ops/worker.py            # loop forever (Docker service / host)
    python ops/worker.py --once     # run queued jobs then exit

Jobs are JSON files written by the web app (web/lib/repo.ts):
    {"id", "type", "args", "status": "queued|running|done|failed", "cancel_requested"?, ...}
stdout/stderr of each job go to .ops/logs/<id>.log. Works the same in Docker and on the host
(on the host it can also run Codex image generation and MuseTalk, which need the local logins).
"""
import datetime as dt
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPS = ROOT / ".ops"
JOBS, LOGS, POSTERS = OPS / "jobs", OPS / "logs", OPS / "posters"
PY = sys.executable
POLL_SEC = 2


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def write(path: Path, data: dict) -> None:
    """Atomic write. On Windows os.replace fails with "Access is denied" while another process (the web
    container via the bind mount, antivirus, an editor) has the target open - retry briefly instead of crashing."""
    tmp = path.with_suffix(f".{os.getpid()}-{threading.get_ident()}.tmp")  # lanes write from several threads
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (attempt + 1))
    tmp.unlink(missing_ok=True)
    raise PermissionError(f"could not replace {path} (file kept open by another process)")


def update(path: Path, **fields) -> dict:
    job = read(path) or {}
    job.update(fields)
    write(path, job)
    return job


def series_path(series: str) -> str:
    """Web series key -> folder under content/ and output/: "poc.sound" -> "poc/sound" (nested series)."""
    return series.replace(".", "/")


def episode_path(episode_id: str) -> str:
    series, slug = episode_id.split("/")
    return f"content/{series_path(series)}/episodes/{slug}"


def missing_images(episode_id: str, episode: dict) -> list[str]:
    """Segment images the render needs that are not on disk (video mode: only segments cut to an image)."""
    if episode.get("mode") == "post":  # quote posts: render job picks render_post.py / produce.py itself
        return []
    ep_dir = ROOT / episode_path(episode_id)
    need = {s["image"] for s in episode.get("segments", []) if s.get("image") and not s.get("skip")
            and (episode.get("mode", "image") != "video" or s.get("visual") == "image")}
    return sorted(f for f in need if not (ep_dir / f).is_file())


def command(job: dict) -> list[str]:
    t, a = job["type"], job.get("args", {})
    if t == "new_episode":
        return [PY, "tools/new_episode.py", series_path(a["series"]), a["slug"], "--mode", a.get("mode", "image")]
    if t == "produce":
        return [PY, "tools/produce.py", episode_path(a["episode"])]
    if t == "verify_posts":
        return [PY, "tools/verify_posts.py"]
    if t == "qa":
        return [PY, "tools/qa_clip.py", episode_path(a["episode"])]
    if t == "precheck":
        return [PY, "tools/precheck.py", episode_path(a["episode"]), "--stage", a.get("stage", "script")]
    if t == "doctor":
        return [PY, "tools/doctor.py", "--date", a.get("date", dt.datetime.now(THAI).date().isoformat())]
    if t == "scout":
        return [PY, "tools/scout.py", "--mode", "weekly" if a.get("mode") == "weekly" else "daily"]
    if t == "competitor":  # web "ศึกษาคลิป": a link the owner sent, the weekly auto run, or a pattern summary
        if a.get("mode") in ("auto", "summary"):
            return [PY, "tools/competitor.py", a["mode"]]
        cmd = [PY, "tools/competitor.py", "analyze", a["url"]]
        return cmd + (["--note", a["note"]] if a.get("note") else []) + (["--series", a["series"]] if a.get("series") else [])
    if t == "catalog":
        return [PY, "tools/catalog.py", series_path(a["series"])]
    if t in ("publish_fb", "publish_yt", "publish_tt"):
        cmd = [PY, f"tools/{t}.py", episode_path(a["episode"]), "--at", a["when"]]
        if a.get("long"):  # YouTube long-form story (night-stories): story mp4, chapters, thumbnail
            cmd += ["--long"]
        elif a.get("version"):
            cmd += ["--video", str(history_file(a["episode"], a["version"]))]
        return cmd + (["--dry-run"] if a.get("dry_run") else ["--draft"] if a.get("draft") else [])
    if t == "poster":
        series, slug = a["episode"].split("/")
        if a.get("version"):
            video, name = history_file(a["episode"], a["version"]), a["version"]
        else:
            mode = (read(ROOT / episode_path(a["episode"]) / "episode.json") or {}).get("mode", "image")
            video, name = ROOT / "output" / series_path(series) / f"{slug}-{mode}.mp4", f"current-{mode}"
        out = POSTERS / series / slug / f"{name}.jpg"
        out.parent.mkdir(parents=True, exist_ok=True)
        return ["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(video),
                "-frames:v", "1", "-vf", "scale=270:-2", str(out)]
    # ---- production pipeline (docs/ops-dashboard/PIPELINE.md) ----
    if t in ("images", "regen_image"):
        return [PY, "tools/images.py", episode_path(a["episode"])]
    if t in ("voice", "regen_voice"):
        return [PY, "tools/tts.py", episode_path(a["episode"])]
    if t == "render":
        # long-form story mode builds its voice per language inside render_story.py
        episode = read(ROOT / episode_path(a["episode"]) / "episode.json") or {}
        if episode.get("mode") != "post" and missing_images(a["episode"], episode):
            # images missing (e.g. Codex quota ran out mid-way, 2026-12-18): a bare render can only fail, so make the
            # missing images (+ voice) first - produce.py renders at the end; every step is cached
            return [PY, "tools/produce.py", episode_path(a["episode"])]
        if episode.get("mode") == "post":
            # season background = no Codex image; an own background goes through produce.py (images.py first)
            if episode.get("background", "season") == "season":
                return [PY, "tools/render_post.py", episode_path(a["episode"])]
            return [PY, "tools/produce.py", episode_path(a["episode"])]
        if episode.get("mode") != "story":
            return [PY, "tools/render_reel.py", episode_path(a["episode"])]
        langs = [l for l in episode.get("render_languages") or [] if l in episode.get("languages", {})]
        lang_arg = ["--lang", langs[0]] if len(langs) == 1 else []  # 0 or all languages -> render_story renders every language
        return [PY, "tools/render_story.py", episode_path(a["episode"]), *lang_arg]
    if t == "voice_samples":  # characters page: one ElevenLabs line per emotion in character.json "samples"
        return [PY, "tools/voice_samples.py", a["character"]]
    if t in ("claude", "revise"):
        if t == "claude":
            # "web": the order needs research (song-inspired quote posts look up trending songs)
            return claude_command(a["prompt"], session=job_session(job), web=bool(a.get("web")))
        return claude_command(revise_prompt(a["episode"], a["note"]), guard=False,
                              session=job_session(job), resume=episode_session(a["episode"]))
    raise ValueError(f"unknown job type {t!r}")


# ---- Claude (script writing) ----------------------------------------------------
SCRIPT_GUARD = """

---
(ops dashboard) Write SCRIPTS ONLY. For each clip: create the episode with tools/new_episode.py, then fill
episode.json, script.md and publish.md following CLAUDE.md and the series' series.md (read catalog.md and
ideas.md first, avoid repeating topics). """ + "{TH}" + """ Do NOT generate images, run TTS, render, or post
anything - the user reviews every stage in the web dashboard. Reply in Thai with the episode folder names you created."""
# image prompts stay English for Codex; the user reviews them in Thai (decided 2026-11-24)
THAI_PROMPTS = ("Every segment with an English \"image_prompt\" also gets \"image_prompt_th\": a faithful Thai "
                "translation of that prompt (same content, natural Thai) for the user to read in the dashboard.")
# Project skills (.claude/skills/) for the web's Claude jobs - CLAUDE.md "Writing & editing skills".
# Their SKILL.md texts go into the system prompt (--append-system-prompt-file): identical in every job, so the
# prompt cache covers them, and Claude never has to call the Skill tool.
SKILL_NAMES = ("story-hook-framework", "vertical-edit-techniques", "art-director")
SKILLS_FILE = OPS / "skills-prompt.md"
SKILLS = ("The project skills story-hook-framework (story/script), vertical-edit-techniques (segments/cards/pacing) "
          "and art-director (the look and every image_prompt: pick the look from the content, avoid repeating recent "
          "episodes, follow shared/brand/style-bible.md, reuse characters from shared/characters/ via the "
          "\"characters\"/\"narrator\"/\"style_anchor\" keys) are already in your system prompt - follow them, "
          "no need to load them again. The series' series.md and the channel tone win over the skills. "
          "Also read the series' qa-lessons.md (content/<series>/qa-lessons.md, if it exists): problems the automatic "
          "QA found in earlier clips of this series - do not repeat them. Every image_prompt must keep faces, "
          "reactions and key props inside the 9:16 safe zone (central 70% width, above the lower 30% subtitle area) "
          "and keep faces lit. When a segment shows the same place/props/clothes as an earlier segment, add "
          "\"same_as\": [\"<that segment id>\"] to it (its image is attached as a continuity reference) and describe the "
          "recurring props identically in every prompt.")


def skills_prompt() -> Path:
    """Write the skills' SKILL.md texts to one file (only when they changed, so the cached prefix stays stable)."""
    parts = ["# Project skills (preloaded by the ops worker)\n"]
    for name in SKILL_NAMES:
        text = (ROOT / ".claude" / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        parts.append(f'\n\n<skill name="{name}">\n{text.strip()}\n</skill>')
    text = "".join(parts) + "\n"
    if not SKILLS_FILE.exists() or SKILLS_FILE.read_text(encoding="utf-8") != text:
        SKILLS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SKILLS_FILE.write_text(text, encoding="utf-8")
    return SKILLS_FILE


# ---- Claude sessions: one per order, reused by later script revisions of its episodes ----
def job_session(job: dict) -> str:
    """Stable session id for a job (so after_claude can record it without parsing output)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "tonteesong-job:" + job["id"]))


# ---- Claude account (web lets the owner switch; .ops/claude-account.json = {"dir": <CLAUDE_CONFIG_DIR>}) ----
ACCOUNT_FILE = OPS / "claude-account.json"
ACCOUNTS: list[dict] = []  # [{"dir", "email", "plan"}], refreshed in the background, shown in the web


def account_dirs() -> list[str]:
    """"" = the CLI default login (CLAUDE_CONFIG_DIR unset; pointing it at ~/.claude finds no login)."""
    dirs = [""] + ([os.environ["CLAUDE_CONFIG_DIR"]] if os.environ.get("CLAUDE_CONFIG_DIR") else [])
    appdata = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    dirs += [str(d) for d in sorted((appdata / "orca" / "claude-profiles").glob("*/home"))]  # Orca: one profile per login
    return list(dict.fromkeys(dirs))


def env_for(config_dir: str, **extra) -> dict:
    env = {**os.environ, **extra}
    env.pop("CLAUDE_CONFIG_DIR", None)
    if config_dir:
        env["CLAUDE_CONFIG_DIR"] = config_dir
    return env


def refresh_accounts() -> None:
    exe = shutil.which("claude")
    if not exe:
        return
    found, emails = [], set()
    for d in account_dirs():
        try:
            out = subprocess.run([exe, "auth", "status"], capture_output=True, text=True, encoding="utf-8", timeout=30,
                                 env=env_for(d), stdin=subprocess.DEVNULL)
            info = json.loads(out.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            continue
        email = info.get("email")
        if info.get("loggedIn") and email and email not in emails:
            emails.add(email)
            found.append({"dir": d, "email": email, "plan": info.get("subscriptionType", "")})
    ACCOUNTS[:] = found


def account_loop() -> None:
    while True:
        try:
            refresh_accounts()
        except Exception as error:  # never let it die
            print(f"account scan failed: {error!r}", flush=True)
        time.sleep(600)


def claude_account() -> str:
    """CLAUDE_CONFIG_DIR for the claude CLI: the account picked in the web ("" = default login), else the worker's own."""
    picked = read(ACCOUNT_FILE) or {}
    if "dir" in picked and (picked["dir"] == "" or Path(picked["dir"]).is_dir()):
        return picked["dir"]
    return os.environ.get("CLAUDE_CONFIG_DIR", "")


def claude_env(**extra) -> dict:
    return env_for(claude_account(), **extra)


def session_exists(sid: str) -> bool:
    base = Path(claude_account() or Path.home() / ".claude") / "projects"
    return any(base.glob(f"*/{sid}.jsonl"))


def episode_session(episode_id: str) -> str | None:
    """Session that wrote/last revised this episode, if Claude can still resume it."""
    sid = ((read(ROOT / episode_path(episode_id) / "episode.json") or {}).get("review") or {}).get("session")
    return sid if sid and session_exists(sid) else None


def record_session(episode_id: str, sid: str) -> None:
    path = ROOT / episode_path(episode_id) / "episode.json"
    episode = read(path)
    if episode is None or (episode.get("review") or {}).get("session") == sid:
        return
    episode["review"] = {**(episode.get("review") or {}), "session": sid}
    write(path, episode)


SCRIPT_GUARD = SCRIPT_GUARD.replace("{TH}", THAI_PROMPTS + " " + SKILLS)


def revise_prompt(episode_id: str, note: str) -> str:
    return (f"Revise the script of episode {episode_path(episode_id)} (episode.json segments text/cards/"
            f"image_prompt, script.md and publish.md) as follows:\n{note}\n\nKeep the series rules. "
            f"{THAI_PROMPTS} {SKILLS} Keep image_prompt and image_prompt_th in sync whenever either changes. "
            "Only edit files in that episode folder. Do NOT generate images, run TTS, render or post. "
            "Reply in Thai with a short summary of what changed.")


def claude_command(prompt: str, guard: bool = True, session: str | None = None, resume: str | None = None,
                   web: bool = False) -> list[str]:
    """resume = continue that session (keeps its context + recorded system prompt); else start `session` (or a new one)."""
    exe = shutil.which("claude")
    if not exe:
        raise ValueError("claude CLI not found - run the worker on the host (ops/start-worker.ps1)")
    tools = ["Read", "Write", "Edit", "Glob", "Grep"] + (["WebSearch", "WebFetch"] if web else [])
    for py in (".venv/Scripts/python.exe", ".venv\\Scripts\\python.exe", "python"):
        for script in ("tools/new_episode.py", "tools/catalog.py"):
            tools += [f"Bash({py} {script}:*)", f"PowerShell({py} {script}:*)"]
    where = ["--resume", resume] if resume else ["--session-id", session or str(uuid.uuid4())]
    return [exe, "-p", prompt + (SCRIPT_GUARD if guard else ""), *where,
            "--append-system-prompt-file", str(skills_prompt()),
            "--permission-mode", "acceptEdits", "--allowedTools", *tools,
            *([] if web else ["--disallowedTools", "WebFetch", "WebSearch"])]


def translate_prompt(thai: str, style: str) -> str:
    """Thai image description -> English image-generation prompt (one short claude -p call, no tools)."""
    ask = ("Translate this Thai image description into a concise English image-generation prompt. Keep every "
           "concrete detail (subject, setting, light, camera angle, mood). Do not add style words already covered by "
           f"this shared style: {style!r}. Output ONLY the English prompt, one line, no quotes.\n\nThai: {thai}")
    exe = shutil.which("claude")
    if not exe:
        raise ValueError("claude CLI not found - run the worker on the host")
    out = subprocess.run([exe, "-p", ask, "--disallowedTools", "Bash", "Write", "Edit", "WebFetch", "WebSearch"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300, env=claude_env())
    english = out.stdout.strip().strip('"').splitlines()[-1].strip() if out.stdout.strip() else ""
    if out.returncode or not english:
        raise ValueError(f"translation failed: {out.stderr[-300:]}")
    return english


def episode_dirs() -> set[str]:
    found = set()
    for pattern in ("*/episodes/*", "*/*/episodes/*"):  # top-level and nested series
        for p in (ROOT / "content").glob(pattern):
            if (p / "episode.json").exists():
                series = p.parent.parent.relative_to(ROOT / "content").as_posix().replace("/", ".")
                found.add(f"{series}/{p.name}")
    return found


def render_note_prompt(episode_id: str, note: str) -> str:
    return (f"Before re-rendering episode {episode_path(episode_id)}, adjust its episode.json as the user asks:\n{note}\n\n"
            "Change render settings (subtitles, cards, parallax/motion, music, pause_sec, skip on segments, voice_settings, "
            "per-segment image/visual) per CLAUDE.md and the series' series.md, using the vertical-edit-techniques skill "
            "(and art-director if the look/images change). Only change spoken text if the user asks for it "
            "(new text = new TTS credits). Only edit files in that episode folder. Do NOT render, generate images, run TTS or "
            "post - the worker renders right after you. Reply in Thai with a short summary of what changed.")


def prepare(job: dict, log) -> None:
    """File changes a job needs before its command runs."""
    t, a = job["type"], job.get("args", {})
    if t == "render" and str(a.get("note", "")).strip():
        # user's instructions for this re-render: Claude edits episode.json first, then the normal render runs
        log.write("--- Claude: adjusting episode.json for this render ---\n")
        log.flush()
        resume = episode_session(a["episode"])
        if resume:
            log.write(f"(continuing Claude session {resume})\n")
        done = subprocess.run(claude_command(render_note_prompt(a["episode"], a["note"]), guard=False,
                                             session=job_session(job), resume=resume), cwd=ROOT,
                              stdout=log, stderr=subprocess.STDOUT, timeout=1800, env=claude_env())
        if done.returncode:
            raise ValueError(f"Claude could not apply the render note (exit {done.returncode})")
        record_session(a["episode"], resume or job_session(job))
        log.write("\n--- render ---\n")
        log.flush()
    if t == "regen_image":
        ep_dir = ROOT / episode_path(a["episode"])
        episode = read(ep_dir / "episode.json") or {}
        seg = next(s for s in episode["segments"] if s.get("id") == a["segment"])
        if a.get("fix_th"):  # early check "แก้ตามนี้": keep the current Thai prompt, add the fix
            a = {**a, "prompt_th": f"{seg.get('image_prompt_th') or seg.get('image_prompt', '')}\nแก้: {a['fix_th']}"}
        if a.get("prompt_th") and a["prompt_th"].strip() != seg.get("image_prompt_th", "").strip():
            seg["image_prompt_th"] = a["prompt_th"].strip()
            seg["image_prompt"] = translate_prompt(a["prompt_th"], episode.get("image_style", ""))
            log.write(f"Thai prompt translated -> {seg['image_prompt']}\n")
            write(ep_dir / "episode.json", episode)
        elif a.get("prompt"):
            seg["image_prompt"] = a["prompt"]
            write(ep_dir / "episode.json", episode)
        image = ep_dir / seg["image"]
        if image.exists():
            old = image.parent / "_old" / f"{image.stem}-{time.strftime('%Y%m%d-%H%M%S')}{image.suffix}"
            old.parent.mkdir(exist_ok=True)
            # other segments may share this file - copy, then remove the original so images.py makes a new one
            shutil.copy2(image, old)
            image.unlink()
            log.write(f"old image kept as {old.relative_to(ep_dir)}\n")
    if t == "regen_voice":
        ep_dir = ROOT / episode_path(a["episode"])
        episode = read(ep_dir / "episode.json") or {}
        for i, seg in enumerate(episode["segments"]):
            if seg.get("id") != a["segment"]:
                continue
            if a.get("text"):
                seg["text"] = a["text"]
                write(ep_dir / "episode.json", episode)
            for f in (ep_dir / "audio").glob(f"{i:02d}-{seg['id']}.*"):
                f.unlink()
            log.write(f"cleared cached audio for segment {seg['id']}\n")


def after_claude(job: dict, before: set[str]) -> None:
    """Tag episodes the Claude job created with their order and the first review stage."""
    order_id = job["args"].get("order", "")
    if not order_id:  # the web writes the job before the order file: find the order that points at this job
        order_id = next((p.stem for p in (OPS / "orders").glob("*.json") if (read(p) or {}).get("job_id") == job["id"]), "")
    series = (read(OPS / "orders" / f"{order_id}.json") or {}).get("series", "")
    # other sessions may create episodes at the same time: keep only this order's series (when it has one)
    new = sorted(ep for ep in episode_dirs() - before if not series or ep.split("/")[0] == series)
    for ep in new:
        path = ROOT / episode_path(ep) / "episode.json"
        episode = read(path) or {}
        episode["review"] = {"stage": "script", "order": order_id, "session": job_session(job)}
        write(path, episode)
    order_file = OPS / "orders" / f"{order_id}.json"
    if new and order_file.exists():
        order = read(order_file) or {}
        order["episodes"] = sorted(set(order.get("episodes", [])) | set(new))
        write(order_file, order)
    for ep in new:
        queue_job("precheck", {"episode": ep, "stage": "script"})
    if new:
        autoprod_after_claude(order_id, new)


# ---- render history ---------------------------------------------------------
# Every render of output/<series>/<slug>-<mode>.mp4 is copied to
# output/<series>/history/<slug>/<YYYYMMDD-HHMMSS>-<mode>.mp4 (+ .json with mode, time, duration,
# spoken lines) so older takes survive re-renders and one can be picked for posting.
VERSION_RE = re.compile(r"^\d{8}-\d{6}-(image|video|story)(-[a-z0-9-]+)?$")
# <slug>-<mode>.mp4, an experiment <slug>-<mode>-<variant>.mp4 (e.g. -video-infinitetalk-L.mp4),
# or a long-form story per language <slug>-story-<lang>.mp4 (variant = th / en)
OUTPUT_RE = re.compile(r"^(\d{3}-\d{4}-\d{2}-\d{2}-[a-z0-9-]+?)-(image|video|story)(?:-([A-Za-z0-9-]+))?\.mp4$")
THAI = dt.timezone(dt.timedelta(hours=7))
SETTLE_SEC = 15  # skip files still being written


def history_file(episode_id: str, version: str) -> Path:
    if not VERSION_RE.match(version):
        raise ValueError(f"bad version {version!r}")
    series, slug = episode_id.split("/")
    return ROOT / "output" / series_path(series) / "history" / slug / f"{version}.mp4"


def duration(path: Path) -> float | None:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return round(float(out), 1)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def archive_renders() -> int:
    """Copy new/changed renders into history. Returns how many were archived."""
    count = 0
    videos = [*(ROOT / "output").glob("*/*.mp4"), *(ROOT / "output").glob("*/*/*.mp4")]  # + nested series
    for video in videos:
        match = OUTPUT_RE.match(video.name)
        series_dir = video.parent.relative_to(ROOT / "output").as_posix()
        series = series_dir.replace("/", ".")
        if "history" in series_dir.split("/") or not match or not (ROOT / "content" / series_dir / "episodes" / match[1] / "episode.json").exists():
            continue
        slug, mode = match[1], match[2]
        variant = re.sub(r"[^a-z0-9-]", "", (match[3] or "").lower()).strip("-")
        stat = video.stat()
        if time.time() - stat.st_mtime < SETTLE_SEC:
            continue
        folder = video.parent / "history" / slug
        metas = [read(p) or {} for p in folder.glob("*.json")]
        if any(m.get("source", video.name) == video.name and m.get("source_mtime") == int(stat.st_mtime)
               and m.get("size") == stat.st_size for m in metas):
            continue
        version = dt.datetime.fromtimestamp(stat.st_mtime, THAI).strftime("%Y%m%d-%H%M%S") + f"-{mode}" + (f"-{variant}" if variant else "")
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{version}.mp4"
        shutil.copy2(video, target)
        episode = read(ROOT / "content" / series_dir / "episodes" / slug / "episode.json") or {}
        # story mode keeps text per language ({"th": ..., "en": ...}); the take's variant is the language
        lines = [s["text"].get(variant) or next(iter(s["text"].values()), "") if isinstance(s.get("text"), dict) else s.get("text", "")
                 for s in episode.get("segments", []) if not s.get("skip")]
        write(folder / f"{version}.json", {
            "id": version, "mode": mode, "variant": variant, "source": video.name, "rendered_at": dt.datetime.fromtimestamp(stat.st_mtime, THAI).isoformat(),
            "archived_at": now(), "size": stat.st_size, "source_mtime": int(stat.st_mtime),
            "duration": duration(target), "lines": lines,
        })
        print(f"archived {series}/{slug} {version}", flush=True)
        count += 1
    return count


def after(job: dict, code: int) -> None:
    """Record which render a FB/YouTube post used (publish_fb.py / publish_yt.py log the post itself)."""
    a = job.get("args", {})
    platform = {"publish_fb": "facebook", "publish_yt": "youtube", "publish_tt": "tiktok"}.get(job["type"])
    if platform == "youtube" and a.get("long"):
        platform = "youtube_long"
    if not platform or code != 0 or a.get("dry_run") or a.get("draft") or not a.get("version"):
        return
    path = ROOT / episode_path(a["episode"]) / "episode.json"
    episode = read(path) or {}
    posts = episode.get("posts", [])
    for post in reversed(posts):
        if post.get("platform") == platform:
            post["version"] = a["version"]
            break
    write(path, episode)


PUBLISH_SHOTS = {"publish_yt": "publish_yt", "publish_tt": "publish_tt", "publish_fb": "fb_suite"}
PUBLISH_NAMES = {"publish_yt": "YouTube", "publish_tt": "TikTok", "publish_fb": "Facebook"}


def notify_failure(job: dict, code: int, started: float) -> None:
    """Telegram the owner when a real publish job fails (user, 2026-12-12), with the newest error screenshot."""
    if job["type"] not in PUBLISH_NAMES or code == 0 or job.get("args", {}).get("dry_run"):
        return
    a = job["args"]
    lines = [l for l in (LOGS / f"{job['id']}.log").read_text(encoding="utf-8", errors="replace").splitlines()
             if l.strip() and not l.startswith(" ")]
    shot_dir = LOGS / PUBLISH_SHOTS[job["type"]]
    shots = [f for f in shot_dir.glob("*.png") if f.stat().st_mtime >= started] if shot_dir.is_dir() else []
    name = "YouTube คลิปยาว" if a.get("long") else PUBLISH_NAMES[job["type"]]
    head = f"❌ ตั้งเวลา {name} ไม่สำเร็จ" + (" (draft test)" if a.get("draft") else "")
    text = "\n".join([head, str(a.get("episode")), f"ช่อง {a.get('when')}", "", "\n".join(lines[-6:])[:700], "",
                       "เปิดหน้า งาน ในเว็บเพื่อดู log · ช่องนี้ยังไม่ได้ตั้งเวลา (FB: ป้าย AI อาจยังไม่ติด)"])
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from notify import notify
        notify(text, max(shots, key=lambda f: f.stat().st_mtime) if shots else None)
    except Exception as error:
        print(f"notify error: {error!r}", flush=True)


AUTOPOST_FILE = OPS / "autopost.json"
SUMMARY_FILE = OPS / "autopost-summary.json"
SUMMARY_LOCK = threading.Lock()
LAST_SUMMARY_CHECK = [0.0]
VERIFY_EVERY_SEC = 30 * 60
LAST_VERIFY_QUEUE = [0.0]


SCOUT_STATE = OPS / "scout" / "schedule.json"
SCOUT_AT = "03:00"  # after the night's last post slot, before the 06:00 auto-post run


DOCTOR_FILE = OPS / "doctor" / "schedule.json"
DOCTOR_AT = "07:00"


def queue_doctor() -> None:
    """Morning check (user, 2026-12-16): from 07:00, once today's 06:00 summary went out, queue tools/doctor.py
    if any of the run's publish jobs failed (diagnose with Claude, retry temporary failures once, Telegram report)."""
    local = dt.datetime.now(THAI)
    today = local.date().isoformat()
    if local.strftime("%H:%M") < DOCTOR_AT or (read(DOCTOR_FILE) or {}).get("date") == today:
        return
    if (read(SUMMARY_FILE) or {}).get("date") != today:
        return
    failed = any((j := read(f)) and j.get("type") in PUBLISH_NAMES and j.get("status") == "failed"
                 and j.get("args", {}).get("source") == "autopost" and str(j["args"].get("when", "")).startswith(today)
                 for f in JOBS.glob("*.json"))
    DOCTOR_FILE.parent.mkdir(parents=True, exist_ok=True)
    write(DOCTOR_FILE, {"date": today, "queued": failed})
    if failed:
        queue_job("doctor", {"date": today})


def queue_job(job_type: str, args: dict) -> None:
    stamp = dt.datetime.now(THAI).strftime("%Y%m%d-%H%M%S")
    job_id = f"{stamp}-{uuid.uuid4().hex[:4]}"
    write(JOBS / f"{job_id}.json", {"id": job_id, "type": job_type, "args": args, "status": "queued",
                                    "created_at": now(), "started_at": None, "finished_at": None, "exit_code": None})


def queue_scout() -> None:
    """Content Scout once a day at 03:00 Thai time; Mondays run the weekly (deep) mode instead (user, 2026-12-12)."""
    local = dt.datetime.now(THAI)
    today = local.date().isoformat()
    if local.strftime("%H:%M") < SCOUT_AT or (read(SCOUT_STATE) or {}).get("date") == today:
        return
    SCOUT_STATE.parent.mkdir(parents=True, exist_ok=True)
    write(SCOUT_STATE, {"date": today})
    queue_job("scout", {"mode": "weekly" if local.weekday() == 0 else "daily"})


COMPETITOR_AUTO = OPS / "competitors" / "auto.json"
COMPETITOR_STATE = OPS / "competitors" / "auto-state.json"


def queue_competitor() -> None:
    """Competitor study auto run (user, 2026-12-18): every day from `at` when `every_day` (overnight hits; user),
    else once a week on `weekday` (0 = Monday). Defaults mirror tools/competitor.py AUTO_DEFAULT."""
    cfg = {"enabled": True, "every_day": True, "weekday": 6, "at": "02:00", **(read(COMPETITOR_AUTO) or {})}
    local = dt.datetime.now(THAI)
    today = local.date().isoformat()
    state = read(COMPETITOR_STATE) or {}
    if not cfg["enabled"] or (not cfg["every_day"] and local.weekday() != int(cfg["weekday"])) or local.strftime("%H:%M") < cfg["at"] \
            or state.get("date") == today:
        return
    COMPETITOR_STATE.parent.mkdir(parents=True, exist_ok=True)
    write(COMPETITOR_STATE, {**state, "date": today})
    queue_job("competitor", {"mode": "auto"})


# ---- auto production (phase A, user 2026-12-12) ----------------------------------------------------------------
# Keep >= target_days of TikTok slots (the fastest platform) in clips that are rendered + approved and not on TikTok
# yet. Once a day from `at`, order the missing clips (max per_day): one Claude script job per clip, topic from the
# Content Scout backlog, series by weight. When the script is written, produce.py makes images/voice/render and the
# episode waits at review stage "render" for the owner (Telegram ping); approving it puts it in the posting queue.
AUTOPROD_FILE = OPS / "autoprod.json"
AUTOPROD_DEFAULT = {"enabled": True, "at": "01:00", "target_days": 3, "per_day": 3,
                    "weights": {"my-friend": 0.4, "living-life": 0.2, "work-talk": 0.2, "love-quotes": 0.2},
                    # long-form (user, 2026-12-13): keep target_days of 21:00 YouTube long slots, 1 script a night;
                    # the owner approves the SCRIPT first (long renders cost ~5k voice chars + ~10 images)
                    "long": {"enabled": True, "target_days": 3, "per_day": 1, "series": "night-stories",
                             "line": "ไอ้เพื่อนรัก: เอาตัวรอดตอนตีสอง"}}
IDEAS_FILE = OPS / "scout" / "ideas.json"
LONG_STAGES = ("script", "images", "voice", "render")


def long_counts(series: str) -> tuple[int, int]:
    """long-form (story mode) episodes: ready (approved, rendered TH, not on YouTube long yet), in progress."""
    ready = in_progress = 0
    for path in sorted((ROOT / "content" / series / "episodes").glob("*/episode.json")):
        data = read(path) or {}
        if data.get("mode") != "story":
            continue
        stage = (data.get("review") or {}).get("stage", "done")
        posted = any(p.get("platform") == "youtube_long" for p in data.get("posts", []))
        rendered = (ROOT / "output" / series / f"{path.parent.name}-story-th.mp4").exists()
        if stage in LONG_STAGES:
            in_progress += 1
        elif stage == "done" and rendered and not posted:
            ready += 1
    return ready, in_progress


def long_prompt(cfg: dict, idea: dict | None) -> str:
    series, line = cfg["series"], cfg["line"]
    topic = (f"หัวข้อ (จาก Content Scout ที่เจ้าของอนุมัติ): {idea['title']} — {idea.get('angle', '')}\n"
             f"hook ที่เสนอ: {' / '.join(idea.get('hooks', []))}\nเหตุผล: {idea.get('why', '')}\n"
             "ปรับมุมได้ถ้าทำให้ดีขึ้น แต่คงแก่นของไอเดีย") if idea else \
        "หัวข้อ: คิดเองจาก ideas.md (บรรทัดที่ยังไม่ ✅) หรือเรื่องใหม่ที่คนนอนดึกเจอจริง ไม่ซ้ำกับ catalog.md ของ night-stories และ my-friend"
    return (f"ทำ 1 ตอนต่อไปของสายคลิปยาว \"{line}\" ในซีรีส์ {series} (สั่งอัตโนมัติ เพื่อให้คิวคลิปยาวพอ 3 วัน) "
            f"โหมด story ภาษาไทยอย่างเดียว ยาว 6-8 นาที อ่าน content/{series}/series.md (ส่วน Main line from 022 = กฎของสายนี้) "
            f"+ content/my-friend/series.md + shared/characters/bank และ kong + catalog.md ของทั้งสองซีรีส์ + ตอนล่าสุดของสายนี้ 2 ตอน "
            "(ดูเลขตอน #N ในชื่อ, ลุค, playlist) ก่อน\n"
            f"{topic}\n\n"
            "ทุก segment ที่เป็นบทพูดต้องมี speaker bank|kong ส่วนบรรยายไม่มี speaker; characters [\"bank\",\"kong\"] + "
            "image_refs [\"content/my-friend/style-anchor.png\"] + style_anchor false ภาพ 16:9 ประมาณ 10 ภาพ ลุค/สถานที่/แสงไม่ซ้ำ 4 ตอนล่าสุด; "
            "โครง: ฮุกขำใน 10 วิ → มุกไต่ระดับ 3-4 จังหวะ (chapter ทุกจังหวะ) → พลิกตอนท้าย → ประโยคอบอุ่นสั้นๆ ระหว่างสองคน; "
            "ชื่อตอน \"ไอ้เพื่อนรัก #<เลขถัดไป>: ...\"; ห้ามใส่ youtube_playlist (ตอนแรกตั้งไว้แล้ว ระบบหา playlist เอง)\n\n"
            f"เขียนเฉพาะสคริปต์: episode.json + script.md + publish.md (ใช้ tools/new_episode.py {series} <slug> --mode story) "
            "languages มีแค่ th, segment text เป็น {\"th\": ...} ใส่ image + image_prompt + image_prompt_th ทุกภาพ "
            "ห้ามสร้างภาพ/เสียง/เรนเดอร์ ใช้ skill story-hook-framework + art-director + packaging; เขียนส่วน Look ใน script.md; "
            "publish.md ใช้หัวข้อ \"## YouTube: Thai (`<slug>-story-th.mp4`)\" มี Title, Description (มีบรรทัด <paste <slug>-story-th.chapters.txt>), "
            f"- Playlist: ตอนตีสอง · {line}, - Thumbnail: 16:9, image <ไฟล์ภาพ> + \"<ข้อความปก 3-6 คำ>\", Altered content: Yes; "
            "ถ้าหัวข้อมาจากบรรทัดใน ideas.md ห้ามลบ ให้ Edit เติม ' ✅ ใช้แล้ว (night-stories ตอน <NNN>)' ต่อท้ายบรรทัดนั้น")


def autoprod_long(cfg: dict, today: str) -> dict:
    """Order the next long-form script when fewer than target_days of 21:00 long slots are covered."""
    lcfg = {**AUTOPROD_DEFAULT["long"], **(cfg.get("long") or {})}
    if not lcfg.get("enabled"):
        return {}
    slots = len((read(OPS / "schedule.json") or {}).get("slots", {}).get("youtube_long", [])) or 1
    ready, in_progress = long_counts(lcfg["series"])
    need = max(0, min(lcfg["per_day"], lcfg["target_days"] * slots - ready - in_progress))
    ordered = []
    for _ in range(need):
        order_id = f"{dt.datetime.now(THAI).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        idea = take_idea(lcfg["series"], order_id)
        prompt = long_prompt(lcfg, idea)
        title = f"อัตโนมัติ · คลิปยาว · {idea['title'] if idea else 'เลือกหัวข้อเอง'}"[:120]
        write(OPS / "orders" / f"{order_id}.json", {"id": order_id, "template": "auto", "title": title, "series": lcfg["series"],
                                                     "prompt": prompt, "created_at": now(), "job_id": order_id,
                                                     "episodes": [], "auto": True, "long": True})
        write(JOBS / f"{order_id}.json", {"id": order_id, "type": "claude", "args": {"prompt": prompt, "order": order_id},
                                          "episodeId": None, "status": "queued", "created_at": now(),
                                          "started_at": None, "finished_at": None, "exit_code": None})
        ordered.append(title)
        time.sleep(1.1)
    print(f"autoprod long: ready {ready}, in progress {in_progress}, ordered {len(ordered)}", flush=True)
    return {"ready": ready, "in_progress": in_progress, "ordered": ordered}


def short_clips() -> list[tuple[str, dict]]:
    """(episode id, episode.json) of every short-form clip outside poc."""
    out = []
    for path in sorted((ROOT / "content").glob("*/episodes/*/episode.json")):
        series = path.parts[-4]
        if series.startswith("poc") or series == "night-stories":
            continue
        data = read(path) or {}
        if data.get("mode", "image") in ("story", "post"):
            continue
        out.append((f"{series}/{path.parent.name}", data))
    return out


def clip_counts() -> tuple[int, dict[str, int], int]:
    """ready (approved, rendered, not on TikTok), per-series ready+in-progress, in progress."""
    ready, in_progress, per_series = 0, 0, {}
    for ep, data in short_clips():
        series, slug = ep.split("/")
        stage = (data.get("review") or {}).get("stage", "done")
        on_tiktok = any(p.get("platform") == "tiktok" for p in data.get("posts", []))
        rendered = (ROOT / "output" / series / f"{slug}-{data.get('mode', 'image')}.mp4").exists()
        if stage in ("script", "images", "voice", "render"):
            in_progress += 1
        elif stage == "done" and rendered and not on_tiktok:
            ready += 1
        else:
            continue
        per_series[series] = per_series.get(series, 0) + 1
    return ready, per_series, in_progress


def pick_series(weights: dict, counts: dict) -> str:
    active = {s: w for s, w in weights.items() if w > 0}  # 0% in the web card = never produce that series
    total = sum(counts.get(s, 0) for s in active) or 1
    return max(active, key=lambda s: active[s] - counts.get(s, 0) / total)


def take_idea(series: str, order_id: str) -> dict | None:
    """Best approved Scout idea of the series, else the best unreviewed one scoring >= 7.5; marks it used."""
    store = read(IDEAS_FILE) or {}
    # a clip ordered now goes live ~target_days later: skip ideas tied to a date that is passed by then
    earliest = (dt.datetime.now(THAI).date() + dt.timedelta(days=AUTOPROD_DEFAULT["target_days"])).isoformat()
    ideas = [i for i in store.get("ideas", []) if i.get("series") == series
             and not (i.get("expires") and str(i["expires"]) < earliest)]
    pick = max((i for i in ideas if i.get("status") == "approved"), key=lambda i: i.get("score", 0), default=None) \
        or max((i for i in ideas if i.get("status") == "new" and i.get("score", 0) >= 7.5), key=lambda i: i.get("score", 0), default=None)
    if pick:
        pick.update(status="used", order=order_id, used_at=now())
        write(IDEAS_FILE, store)
    return pick


def autoprod_prompt(series: str, idea: dict | None) -> str:
    topic = (f"หัวข้อ (จาก Content Scout): {idea['title']} — {idea.get('angle', '')}\n"
             f"hook ที่เสนอ: {' / '.join(idea.get('hooks', []))}\nเหตุผล: {idea.get('why', '')}\n"
             "ปรับมุมได้ถ้าทำให้ดีขึ้น แต่คงแก่นของไอเดีย") if idea else \
        "หัวข้อ: เลือกเองจาก ideas.md ของซีรีส์ (หรือคิดใหม่) ที่ยังไม่ซ้ำกับ catalog.md"
    return (f"ทำ 1 ตอนใหม่ให้ช่อง {series} (สั่งอัตโนมัติ เพื่อให้คิวคลิปพอ 3 วัน) อ่าน series.md + catalog.md + ideas.md ก่อน "
            f"ทำตามรูปแบบ ความยาว เสียง ตัวละคร และกฎของซีรีส์ทุกข้อ\n{topic}\n\n"
            "เขียนเฉพาะสคริปต์: episode.json + script.md + publish.md (ใช้ tools/new_episode.py สร้างโฟลเดอร์) "
            "ใส่ image_prompt_th ทุก segment ห้ามสร้างภาพ/เสียง/เรนเดอร์ ใช้ skill art-director + story-hook-framework + "
            "vertical-edit-techniques + packaging; เขียนส่วน Look ใน script.md และลุคต้องไม่ซ้ำกับ 4 ตอนล่าสุดของซีรีส์; "
            "publish.md ต้องครบทุกแพลตฟอร์ม (YouTube title/description/playlist ชื่อเดียวกับ series.md, TikTok caption, Facebook caption); "
            "ถ้าหัวข้อตรงกับบรรทัดใน ideas.md ห้ามลบบรรทัด ให้ใช้ Edit เติม ' ✅ ใช้แล้ว (ตอน <NNN>)' ต่อท้ายบรรทัดนั้นแทน")


def autoprod_tick() -> None:
    cfg = {**AUTOPROD_DEFAULT, **(read(AUTOPROD_FILE) or {})}
    local = dt.datetime.now(THAI)
    today = local.date().isoformat()
    if not cfg.get("enabled") or local.strftime("%H:%M") < cfg["at"] or cfg.get("last_date") == today:
        return
    slots = len((read(OPS / "schedule.json") or {}).get("slots", {}).get("tiktok", [])) or 3
    ready, per_series, in_progress = clip_counts()
    need = max(0, min(cfg["per_day"], cfg["target_days"] * slots - ready - in_progress))
    ordered = []
    for _ in range(need):
        series = pick_series(cfg["weights"], per_series)
        stamp = dt.datetime.now(THAI).strftime("%Y%m%d-%H%M%S")
        order_id = f"{stamp}-{uuid.uuid4().hex[:4]}"
        idea = take_idea(series, order_id)
        prompt = autoprod_prompt(series, idea)
        title = f"อัตโนมัติ · {series} · {idea['title'] if idea else 'เลือกหัวข้อเอง'}"[:120]
        write(OPS / "orders" / f"{order_id}.json", {"id": order_id, "template": "auto", "title": title, "series": series,
                                                     "prompt": prompt, "created_at": now(), "job_id": order_id,
                                                     "episodes": [], "auto": True})
        write(JOBS / f"{order_id}.json", {"id": order_id, "type": "claude", "args": {"prompt": prompt, "order": order_id},
                                          "episodeId": None, "status": "queued", "created_at": now(),
                                          "started_at": None, "finished_at": None, "exit_code": None})
        per_series[series] = per_series.get(series, 0) + 1
        ordered.append(title)
        time.sleep(1.1)  # distinct ids
    try:
        long_last = autoprod_long(cfg, today)
    except Exception as error:
        print(f"autoprod long error: {error!r}", flush=True)
        long_last = {"error": repr(error)}
    write(AUTOPROD_FILE, {**cfg, "last_date": today, "last": {"at": now(), "ready": ready, "in_progress": in_progress,
                                                              "ordered": ordered, "long": long_last}})
    print(f"autoprod: ready {ready}, in progress {in_progress}, ordered {len(ordered)}", flush=True)


def autoprod_after_claude(order_id: str, new: list[str]) -> None:
    """Auto orders skip the script/images/voice approvals: run produce.py, then wait at stage render."""
    order = read(OPS / "orders" / f"{order_id}.json") or {}
    if not order.get("auto"):
        return
    if order.get("long"):  # long-form: the owner reads the script first, then "ทำทุกขั้นที่เหลือ" on the review page
        for ep in new:
            path = ROOT / episode_path(ep) / "episode.json"
            episode = read(path) or {}
            episode["review"] = {**episode.get("review", {}), "stage": "script", "auto": True}
            write(path, episode)
            try:
                sys.path.insert(0, str(ROOT / "tools"))
                from notify import notify
                notify("\n".join(["📝 บทคลิปยาวตอนใหม่รอตรวจ (สั่งอัตโนมัติ)", str(episode.get("title", ep)), ep,
                                  "อ่านบท แล้วกด \"ทำทุกขั้นที่เหลือ\" เพื่อผลิต (ภาพ + เสียง + เรนเดอร์)",
                                  f"ตรวจ: /review/{ep}"]))
            except Exception as error:
                print(f"autoprod notify error: {error!r}", flush=True)
        return
    for ep in new:
        path = ROOT / episode_path(ep) / "episode.json"
        episode = read(path) or {}
        episode["review"] = {**episode.get("review", {}), "stage": "render", "auto": True}
        write(path, episode)
        queue_job("produce", {"episode": ep})


def queue_precheck(job: dict, code: int) -> None:
    """Early checks (tools/precheck.py, user 2026-12-16): after a script is written/revised -> length etc.;
    after images -> brightness/crop/continuity with Claude. Advice on the review page, before voice/render."""
    if code != 0:
        return
    stage = {"revise": "script", "images": "images", "regen_image": "images"}.get(job["type"])
    ep = job.get("args", {}).get("episode")
    # more work already queued for this episode (e.g. "fix all" = several regen_image + render + qa): skip, the
    # final QA covers it and a Claude image check here would only delay the render
    if ep and any((read(p) or {}).get("args", {}).get("episode") == ep for p in queued()):
        return
    if stage and ep:  # new scripts ("claude" jobs) are queued in after_claude
        queue_job("precheck", {"episode": ep, "stage": stage})


def autoprod_notify(job: dict, code: int) -> None:
    """Auto episodes: produce done -> QA job (tools/qa_clip.py); QA done -> Telegram with the score (phase B)."""
    if job["type"] not in ("produce", "render", "qa"):
        return
    ep = job.get("args", {}).get("episode", "")
    episode = (read(ROOT / episode_path(ep) / "episode.json") or {}) if ep else {}
    if not (episode.get("review") or {}).get("auto"):
        return
    if job["type"] in ("produce", "render") and code == 0:
        queue_job("qa", {"episode": ep})
        return
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from notify import notify
        if job["type"] in ("produce", "render"):
            notify("\n".join(["❌ ผลิตคลิปอัตโนมัติไม่สำเร็จ", str(episode.get("title", ep)), ep, "ดู log ในหน้า งาน"]))
            return
        qa = read(ROOT / episode_path(ep) / "qa.json") or {}
        icon = {"ok": "✅", "warn": "⚠️", "bad": "❌"}
        issues = [f"{icon.get(r['status'], '')} {r.get('segment') or r['area']}: {r['rule']}" for r in qa.get("rows", [])
                  if r.get("status") in ("bad", "warn")][:6]
        head = f"QA {qa.get('score', '?')}/10 · ❌ {qa.get('bad', 0)} · ⚠️ {qa.get('warn', 0)}" if qa else "QA ไม่สำเร็จ (ดู log)"
        notify("\n".join(["🎬 คลิปใหม่รอตรวจ (ผลิตอัตโนมัติ)", str(episode.get("title", ep)), ep, head,
                          str(qa.get("summary", "")), *issues, "", f"ตรวจ + อนุมัติ: /review/{ep}"]))
    except Exception as error:
        print(f"autoprod notify error: {error!r}", flush=True)


def queue_verify() -> None:
    """Every 30 min: queue tools/verify_posts.py, but only when some logged post is waiting to be checked."""
    if any((j := read(f)) and j.get("type") == "verify_posts" and j.get("status") in ("queued", "running")
           for f in JOBS.glob("*.json")):
        return
    sys.path.insert(0, str(ROOT / "tools"))
    from verify_posts import THAI_TZ, pending_posts
    if not any(True for _ in pending_posts(dt.datetime.now(THAI_TZ))):
        return
    queue_job("verify_posts", {})


def autopost_summary() -> None:
    """Once the publish jobs queued by today's automatic run (web/lib/autopost.ts, args.source == "autopost") have
    all finished, Telegram one summary: result per slot, slots skipped and empty slots (user, 2026-12-12)."""
    with SUMMARY_LOCK:
        settings = read(AUTOPOST_FILE) or {}
        last = settings.get("last") or {}
        date = settings.get("last_auto_date")
        if not date or last.get("date") != date or not last.get("auto"):
            return
        if (read(SUMMARY_FILE) or {}).get("date") == date:
            return
        jobs = [j for f in JOBS.glob("*.json") if (j := read(f)) and j.get("type") in PUBLISH_NAMES
                and j.get("args", {}).get("source") == "autopost" and str(j["args"].get("when", "")).startswith(date)]
        if any(j.get("status") in ("queued", "running") for j in jobs):
            return
        order = {"publish_tt": 0, "publish_yt": 1, "publish_fb": 2}
        lines = [f"🌙 สรุปโพสต์อัตโนมัติ {date}"]
        ok = sum(j.get("status") == "done" for j in jobs)
        lines.append(f"ตั้งเวลาสำเร็จ {ok}/{len(jobs)} ช่อง")
        for j in sorted(jobs, key=lambda j: (str(j["args"].get("when")), order.get(j["type"], 9))):
            mark = "✅" if j.get("status") == "done" else "❌"
            lines.append(f"{mark} {'YouTube คลิปยาว' if j['args'].get('long') else PUBLISH_NAMES[j['type']]} {str(j['args']['when'])[11:]} · {j['args'].get('episode', '').split('/')[-1][:40]}")
        names = {"tiktok": "TikTok", "youtube": "YouTube", "facebook": "Facebook", "youtube_long": "YouTube คลิปยาว"}
        for item in last.get("skipped", []):
            lines.append(f"⏭ {names.get(item['platform'], item['platform'])} {item['time']} · ข้าม: {item.get('reason', '')}")
        if last.get("empty"):
            lines.append("⚠️ คลิปในคิวไม่พอ: " + ", ".join(f"{names.get(i['platform'], i['platform'])} {i['time']}" for i in last["empty"]))
        if ok < len(jobs):
            lines.append("ช่องที่ ❌ ยังไม่ได้ตั้งเวลา ดูรายละเอียดในหน้า งาน")
        try:
            sys.path.insert(0, str(ROOT / "tools"))
            from notify import notify
            if notify("\n".join(lines)):
                write(SUMMARY_FILE, {"date": date, "sent_at": now()})
        except Exception as error:
            print(f"summary notify error: {error!r}", flush=True)


def run(path: Path) -> None:
    job = read(path) or {}
    if job.get("status") != "running":  # --once mode picks jobs without the lane lock
        job = update(path, status="running", started_at=now(), worker=ME)
    log_path = LOGS / f"{job['id']}.log"
    env = claude_env(PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    with log_path.open("a", encoding="utf-8") as log:
        try:
            cmd = command(job)
        except (KeyError, ValueError) as error:
            log.write(f"bad job: {error}\n")
            update(path, status="failed", exit_code=2, finished_at=now())
            return
        shown = " ".join(cmd[1:] if cmd[0] == PY else cmd)
        log.write("$ " + (shown[:300] + " ..." if len(shown) > 300 else shown) + "\n")
        try:
            prepare(job, log)
            if job["type"] == "render":  # a render note may have changed the segments/images: decide again
                cmd = command(job)
        except (OSError, KeyError, StopIteration, ValueError) as error:
            log.write(f"prepare failed: {error!r}\n")
            update(path, status="failed", exit_code=2, finished_at=now())
            return
        if job["type"] == "render" and (gone := missing_images(job["args"]["episode"], read(ROOT / episode_path(job["args"]["episode"]) / "episode.json") or {})):
            log.write(f"images missing ({', '.join(gone)}) - running produce.py: missing images + voice, then render\n")
            log.write("$ " + " ".join(cmd[1:]) + "\n")
        before = episode_dirs() if job["type"] == "claude" else set()
        started = time.time()
        log.flush()
        proc =subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=env)
        while proc.poll() is None:
            time.sleep(1)
            if (read(path) or {}).get("cancel_requested"):
                log.write("\n[cancelled by user]\n")
                log.flush()
                proc.terminate()
                try:
                    proc.wait(15)
                except subprocess.TimeoutExpired:
                    proc.kill()
        code = proc.wait()
        log.write(f"\n[exit {code}]\n")
    after(job, code)
    notify_failure(job, code, started)
    autoprod_notify(job, code)
    queue_precheck(job, code)
    if job["type"] == "revise" and code == 0:
        # a resumed session keeps its id; a fresh one (old episode, or session gone) becomes the episode's session
        record_session(job["args"]["episode"], episode_session(job["args"]["episode"]) or job_session(job))
    if job["type"] == "claude":
        after_claude(job, before)  # also on failure: keep whatever episodes were written
    update(path, status="done" if code == 0 else "failed", exit_code=code, finished_at=now())


def queued() -> list[Path]:
    return sorted(p for p in JOBS.glob("*.json") if (read(p) or {}).get("status") == "queued")


# ---- lanes: one job at a time PER LANE, lanes run in parallel (user, 2026-11-27) ----
# Codex images, Claude writing and CPU work (render/voice) use different resources, so a long image batch
# no longer blocks a script or a render. Jobs of the same episode still run strictly in queue order.
LANES = {
    "codex": {"images", "regen_image"},
    "claude": {"claude", "revise", "competitor"},
    "cpu": {"render", "produce", "voice", "regen_voice", "poster", "voice_samples", "qa", "precheck"},
}  # anything else (publish_fb, catalog, new_episode, ...) -> "misc"
PICK_LOCK = threading.Lock()
LANE_BUSY: dict[str, str] = {}  # lane -> running job id


def lane_of(job: dict) -> str:
    return next((lane for lane, types in LANES.items() if job.get("type") in types), "misc")


def next_job(lane: str) -> Path | None:
    """Oldest queued job of this lane whose episode has no earlier queued or running job in any lane.
    Marks it running while holding the lock so two lanes never interleave one episode."""
    with PICK_LOCK:
        jobs = [(p, read(p) or {}) for p in sorted(JOBS.glob("*.json"))]
        blocked: set[str] = set()  # episodes with an earlier unfinished job
        for p, job in jobs:
            status, episode = job.get("status"), (job.get("args") or {}).get("episode")
            if status == "running":
                if episode:
                    blocked.add(episode)
                continue
            if status != "queued":
                continue
            if lane_of(job) == lane and episode not in blocked:
                update(p, status="running", started_at=now(), worker=ME)
                return p
            if episode:
                blocked.add(episode)
    return None


def lane_loop(lane: str) -> None:
    while True:
        try:
            if WORKER_ACTIVE.is_set() and not RELOADING.is_set() and (p := next_job(lane)):
                LANE_BUSY[lane] = p.stem
                print(f"[{lane}] run {p.stem}", flush=True)
                try:
                    run(p)
                finally:
                    LANE_BUSY.pop(lane, None)
                autopost_summary()
                continue
            if lane == "misc" and time.time() - LAST_SUMMARY_CHECK[0] > 60:  # runs that queued no job at all
                LAST_SUMMARY_CHECK[0] = time.time()
                autopost_summary()
            if lane == "misc" and time.time() - LAST_VERIFY_QUEUE[0] > VERIFY_EVERY_SEC:
                LAST_VERIFY_QUEUE[0] = time.time()
                queue_verify()
            if lane == "misc":
                queue_scout()
                queue_competitor()
                queue_doctor()
                autoprod_tick()
        except Exception as error:  # never let a lane die; the job is marked failed
            print(f"[{lane}] lane error: {error!r}", flush=True)
            if (p := Path(JOBS / f"{LANE_BUSY.get(lane, '')}.json")).is_file():
                update(p, status="failed", exit_code=-1, finished_at=now())
        time.sleep(POLL_SEC)


def pid_alive(pid: int) -> bool:
    if os.name == "nt":  # os.kill(pid, 0) would TERMINATE the process on Windows
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
        k32.CloseHandle(handle)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def owner_alive(job: dict) -> bool:
    """The worker that started the job is still running on this machine (e.g. it went standby mid-job)."""
    host, _, pid = str(job.get("worker") or "").rpartition(":")
    return host == socket.gethostname() and pid.isdigit() and int(pid) != os.getpid() and pid_alive(int(pid))


def recover() -> None:
    """Jobs left 'running' by a crashed/restarted worker can't be resumed: mark them failed.
    A job whose worker is still alive is left alone - it finishes and writes its own status (2026-12-18: the
    active worker marked a running competitor job failed while the standby worker that ran it kept going)."""
    for p in JOBS.glob("*.json"):
        job = read(p) or {}
        if job.get("status") == "running" and not owner_alive(job):
            update(p, status="failed", exit_code=-1, finished_at=now())
            with (LOGS / f"{p.stem}.log").open("a", encoding="utf-8") as log:
                log.write("\n[worker restarted - job aborted]\n")


# ---- single active worker -------------------------------------------------------
# Docker and host workers may both be up; only the one holding .ops/worker.json (fresh heartbeat) runs jobs.
WORKER_FILE = OPS / "worker.json"
ME = f"{socket.gethostname()}:{os.getpid()}"
STALE_SEC = 30


# ---- Codex session cleanup -------------------------------------------------------
# Every images.py run leaves a Codex session (history entry + its generated PNGs, already copied into the
# episode). Remove the ones older than a week so the Codex history stays readable. Only sessions whose
# prompt came from tools/images.py are touched - the user's own Codex sessions are left alone.
CODEX_HOME = Path.home() / ".codex"
CODEX_KEEP_DAYS = 3  # images are copied into the episode, Codex keeps only duplicates (user, 2026-11-26)
IMAGES_PY_MARKERS = ("[images.py job ", "Use your image generation tool to create")


def cleanup_codex_sessions() -> int:
    sessions = CODEX_HOME / "sessions"
    if not sessions.exists():
        return 0
    cutoff = time.time() - CODEX_KEEP_DAYS * 86400
    removed = 0
    for rollout in sessions.rglob("rollout-*.jsonl"):
        if rollout.stat().st_mtime > cutoff:
            continue
        try:
            head = rollout.read_text(encoding="utf-8", errors="ignore")  # prompt can sit after MBs of embedded images
        except OSError:
            continue
        if not any(m in head for m in IMAGES_PY_MARKERS):
            continue
        sid = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jsonl$", rollout.name)
        if sid:
            shutil.rmtree(CODEX_HOME / "generated_images" / sid.group(1), ignore_errors=True)
        rollout.unlink(missing_ok=True)
        removed += 1
    for folder in sorted(sessions.rglob("*"), key=lambda d: len(d.parts), reverse=True):  # empty YYYY/MM/DD dirs
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    if removed:
        print(f"codex cleanup: removed {removed} image sessions older than {CODEX_KEEP_DAYS} days", flush=True)
    return removed


def heartbeat() -> bool:
    """Claim/refresh the active-worker slot. False while another live worker holds it."""
    other = read(WORKER_FILE) or {}
    if other.get("id") not in (None, ME) and time.time() - other.get("ts", 0) < STALE_SEC:
        return False
    try:
        write(WORKER_FILE, {"id": ME, "ts": time.time(), "kind": "docker" if Path("/.dockerenv").exists() else "host",
                            "claude": bool(shutil.which("claude")), "codex": bool(shutil.which("codex")),
                            "accounts": ACCOUNTS, "account": claude_account()})
    except OSError as error:  # a missed heartbeat is harmless (next one in a few seconds); never kill a job over it
        print(f"heartbeat skipped: {error}", flush=True)
    return True


# ---- chat (web "แชท" menu) -------------------------------------------------------
# .ops/chats/<id>/chat.json (web), NNN-user.json (web), NNN-reply.json (worker), NNN-cancel (web).
# Runs in its own thread so a chat never waits behind a render. One chat message at a time.
CHATS = OPS / "chats"
CHAT_BUSY = threading.Event()
CHAT_RULES = """You are the assistant of the ops dashboard of the Thai video channel "ตอนตีสอง", chatting with the
channel owner from the web/phone. Reply in Thai, short and clear (they read on a phone); code/filenames in English.
Typical asks: (1) a bug or new feature in the web dashboard (web/, Next.js) or ops/worker.py - fix it, then rebuild
with `docker compose up -d --build web` and say what changed; (2) content ideas - research with WebSearch/WebFetch,
read content/<series>/catalog.md + ideas.md + series.md so ideas don't repeat, propose concrete episodes;
(3) use the project skills (Skill tool) whenever writing/reviewing scripts, images, packaging, analytics, policy.
Rules: follow CLAUDE.md. Never post to any platform, never print .env secrets, never run paid jobs (vast.ai, lip-sync),
never git commit/push (the owner commits), never delete content or output files. Ask before big or risky changes."""


def chat_tools() -> list[str]:
    tools = ["Read", "Write", "Edit", "Glob", "Grep", "WebSearch", "WebFetch", "Skill", "TodoWrite"]
    for cmd in ("git status", "git diff", "git log", "git show", "docker compose up -d --build web",
                "docker compose ps", "docker compose logs", "ls", "npm --prefix web run build", "npx tsc"):
        tools += [f"Bash({cmd}:*)", f"PowerShell({cmd}:*)"]
    for py in (".venv/Scripts/python.exe", ".venv\\Scripts\\python.exe", "python"):
        for script in ("tools/new_episode.py", "tools/catalog.py"):
            tools += [f"Bash({py} {script}:*)", f"PowerShell({py} {script}:*)"]
    return tools


def chat_pending() -> tuple[Path, Path] | None:
    for d in sorted(CHATS.glob("*/"), key=lambda p: p.stat().st_mtime):
        for user in sorted(d.glob("*-user.json")):
            reply = d / user.name.replace("-user.json", "-reply.json")
            if not reply.exists():
                return user, reply
    return None


def chat_tool_line(block: dict) -> str:
    name, inp = block.get("name", ""), block.get("input") or {}
    detail = inp.get("query") or inp.get("url") or inp.get("file_path") or inp.get("pattern") or inp.get("command") \
        or inp.get("skill") or inp.get("path") or ""
    return f"{name} {str(detail)[:160]}".strip()


def chat_run(user: Path, reply: Path) -> None:
    chat_dir = user.parent
    sid = str(uuid.uuid5(uuid.NAMESPACE_URL, "tonteesong-chat:" + chat_dir.name))
    text = (read(user) or {}).get("text", "")
    state = {"status": "running", "parts": [], "started_at": now()}
    write(reply, state)
    exe = shutil.which("claude")
    if not exe:
        write(reply, {**state, "status": "failed", "parts": [{"kind": "text", "text": "worker นี้ไม่มี claude CLI - เปิด worker บนเครื่อง (ops/start-worker.ps1)"}]})
        return
    where = ["--resume", sid] if session_exists(sid) else ["--session-id", sid]
    where += ["--append-system-prompt", CHAT_RULES]
    cmd = [exe, "-p", text, *where, "--output-format", "stream-json", "--verbose",
           "--permission-mode", "acceptEdits", "--allowedTools", *chat_tools(),
           "--disallowedTools", "Bash(git push:*)", "Bash(git commit:*)", "Bash(rm:*)"]
    env = claude_env(PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                            stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    cancel = chat_dir / user.name.replace("-user.json", "-cancel")
    stopper = threading.Thread(target=chat_watch_cancel, args=(proc, cancel), daemon=True)
    stopper.start()
    raw: list[str] = []
    for line in proc.stdout:
        try:
            event = json.loads(line)
        except ValueError:
            raw.append(line)
            continue
        if event.get("type") == "assistant":
            for block in (event.get("message") or {}).get("content", []):
                if block.get("type") == "text" and block.get("text", "").strip():
                    state["parts"].append({"kind": "text", "text": block["text"]})
                elif block.get("type") == "tool_use":
                    state["parts"].append({"kind": "tool", "text": chat_tool_line(block)})
            write(reply, state)
        elif event.get("type") == "result":
            state["cost_usd"] = event.get("total_cost_usd")
    code = proc.wait()
    if cancel.exists():
        state["parts"].append({"kind": "tool", "text": "[ยกเลิกแล้ว]"})
    elif code != 0 and not any(p["kind"] == "text" for p in state["parts"]):
        state["parts"].append({"kind": "text", "text": "เกิดข้อผิดพลาด:\n" + "".join(raw)[-1500:]})
    write(reply, {**state, "status": "done" if code == 0 else "failed", "finished_at": now()})


CHAT_KEEP_DAYS = 30  # web chats unused this long are deleted with their Claude session (user, 2026-11-26)


def cleanup_chats() -> int:
    cutoff, removed = time.time() - CHAT_KEEP_DAYS * 86400, 0
    for d in CHATS.glob("*/"):
        files = list(d.iterdir())
        last = max((f.stat().st_mtime for f in files), default=d.stat().st_mtime)
        if last >= cutoff or any(f.name.endswith("-user.json") and not (d / f.name.replace("-user", "-reply")).exists() for f in files):
            continue
        sid = str(uuid.uuid5(uuid.NAMESPACE_URL, "tonteesong-chat:" + d.name))
        for account in account_dirs():
            for t in Path(account or Path.home() / ".claude").glob(f"projects/*/{sid}.jsonl"):
                t.unlink(missing_ok=True)
        shutil.rmtree(d, ignore_errors=True)
        removed += 1
    if removed:
        print(f"chat cleanup: removed {removed} chats unused for {CHAT_KEEP_DAYS} days", flush=True)
    return removed


def chat_watch_cancel(proc: subprocess.Popen, cancel: Path) -> None:
    while proc.poll() is None:
        if cancel.exists():
            proc.terminate()
            return
        time.sleep(1)


def chat_loop() -> None:
    CHATS.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            if WORKER_ACTIVE.is_set() and (item := chat_pending()):
                CHAT_BUSY.set()
                try:
                    chat_run(*item)
                finally:
                    CHAT_BUSY.clear()
                continue
        except Exception as error:  # never let the chat thread die
            print(f"chat failed: {error!r}", flush=True)
        time.sleep(POLL_SEC)


WORKER_ACTIVE = threading.Event()
RELOADING = threading.Event()  # code changed: lanes take no new jobs, main exits once they are idle


RELOAD_EXIT = 3  # start-worker.ps1 relaunches the worker on this exit code
LOCK_FILE = OPS / "worker-host.lock"
_lock_handle = None  # kept open for the whole process; the OS drops the lock when the process ends


def single_instance() -> bool:
    """One worker per machine. The heartbeat alone let a Task Scheduler worker and a hand-started window run side
    by side (2026-12-18): they swapped the active slot after sleep/reload and one aborted the other's job."""
    global _lock_handle
    _lock_handle = LOCK_FILE.open("a+")
    try:
        if os.name == "nt":
            import msvcrt
            _lock_handle.seek(0)
            msvcrt.locking(_lock_handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(_lock_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def main() -> None:
    for d in (JOBS, LOGS, POSTERS, OPS / "orders"):
        d.mkdir(parents=True, exist_ok=True)
    if not single_instance():
        # exit 0 = start-worker.ps1 stops its relaunch loop, so the extra launcher ends instead of retrying
        print(f"another worker already runs on this machine - {ME} exits (keep only one start-worker)", flush=True)
        sys.exit(0)
    once = "--once" in sys.argv
    print(f"worker {ME} ready (root={ROOT})", flush=True)
    last_scan, active = 0.0, False
    last_cleanup = 0.0
    code_mtime = Path(__file__).stat().st_mtime
    threading.Thread(target=chat_loop, daemon=True).start()
    threading.Thread(target=account_loop, daemon=True).start()
    if not once:
        for lane in [*LANES, "misc"]:
            threading.Thread(target=lane_loop, args=(lane,), daemon=True, name=f"lane-{lane}").start()
    while True:
        # code updated (e.g. a new job feature): exit between jobs; start-worker.ps1 relaunches with the new code
        if Path(__file__).stat().st_mtime != code_mtime and not once:
            # only reload into code that compiles: a half-saved edit once crashed the worker (2026-12-12)
            try:
                compile(Path(__file__).read_text(encoding="utf-8"), str(__file__), "exec")
                RELOADING.set()
            except SyntaxError as error:
                print(f"worker.py changed but does not compile ({error.msg}, line {error.lineno}) - keeping the old code", flush=True)
                code_mtime = Path(__file__).stat().st_mtime  # retry when the file changes again
        if RELOADING.is_set() and not CHAT_BUSY.is_set() and not LANE_BUSY:
            print("worker.py changed - restarting with the new code", flush=True)
            WORKER_FILE.unlink(missing_ok=True)  # let the relaunched worker take over at once
            sys.exit(RELOAD_EXIT)
        if not heartbeat():
            if active:
                print("another worker took over - standing by", flush=True)
            active = False
            WORKER_ACTIVE.clear()
            time.sleep(5)
            continue
        if not active:
            print("active worker", flush=True)
            recover()
            active = True
            WORKER_ACTIVE.set()
        if time.time() - last_scan > 10:
            try:
                archive_renders()
            except OSError as error:
                print(f"archive failed: {error}", flush=True)
            last_scan = time.time()
        if time.time() - last_cleanup > 3600:
            try:
                cleanup_codex_sessions()
                cleanup_chats()
            except OSError as error:
                print(f"codex cleanup failed: {error}", flush=True)
            last_cleanup = time.time()
        if once:  # sequential, for debugging
            jobs = queued()
            for p in jobs:
                if (read(p) or {}).get("status") == "queued":
                    run(p)
            if not jobs:
                return
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()
