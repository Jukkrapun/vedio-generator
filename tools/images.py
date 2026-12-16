"""Generate missing segment images with Codex (image mode / B-roll).

Usage:
    python tools/images.py content/<series>/episodes/<episode>

For every segment with "image_prompt" whose "image" file does not exist yet, asks Codex for one
vertical image (all missing images in a single Codex run) and copies the results into place.
Optional episode-level "image_style" is appended to every prompt so the clip looks consistent.
Optional "image_rules" replaces the default photorealistic rules (e.g. for a cartoon series) and
"image_refs" (paths from the repo root, e.g. a character sheet) are attached to the Codex run so a
recurring character keeps the same look. A segment's "same_as": ["<segment id>"] attaches those segments'
images so a place/prop stays consistent across shots. Every vertical image also gets COMPOSITION (9:16 safe zone,
lit faces).
Existing images are never regenerated — delete a file to redo it.
"""
import json
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

from media import ROOT
from characters import image_context

CODEX_GENERATED = Path.home() / ".codex" / "generated_images"
CODEX_TIMEOUT_SEC = 1200  # per batch
BATCH = 1  # images per Codex run: 1 = exact file mapping (batches of 8 kept returning extra takes, 2026-11-26)
BASE_RULES = ("photorealistic, vertical portrait 1024x1536, no text, no letters, no logos, no watermarks, "
              "no recognizable real people or celebrities")
# Added to every vertical image, also to a series' own "image_rules" (user, 2026-12-16): QA kept finding faces and
# reactions cut by the 9:16 crop, subtitles over faces and near-black night shots.
COMPOSITION = ("COMPOSITION: the clip is cropped to 9:16 and the lower 30% is covered by subtitles - keep every face, "
               "head, hand gesture and key prop fully inside the central 70% of the width and between 10% and 65% of "
               "the height, nothing important at the edges or the bottom; even at night the faces and the key subject "
               "are clearly lit (lamp, phone screen, window light), never a near-black frame")


STORY_RULES = ("photorealistic, horizontal landscape 1536x1024 (16:9 framing), no text, no letters, no logos, "
               "no watermarks, no recognizable real people or celebrities, calm darker lower third for subtitles")


def missing_images(episode: dict, episode_dir: Path) -> list[dict]:
    return [s for s in episode["segments"]
            if s.get("image_prompt") and s.get("image") and not (episode_dir / s["image"]).exists()]


def codex_prompt(segments: list[dict], style: str, rules: str = BASE_RULES, refs: bool = False,
                 roles: list[str] | None = None) -> str:
    if roles:
        listed = "; ".join(f"attached image {i} = {r}" for i, r in enumerate(roles, start=1))
        ref = (f" Attached references: {listed}. Whenever a character appears, keep exactly the same design, "
               "colours, markings and proportions as its reference sheet.")
    else:
        ref = (" The attached image(s) are the character reference sheet: whenever that character appears, keep "
               "exactly the same design, colours, markings and proportions." if refs else "")
    items = "\n".join(f"Image {i}: {s['image_prompt']}" for i, s in enumerate(segments, start=1))
    return (f"Use your image generation tool to create {len(segments)} separate images, in this exact order. "
            f"Every image: {rules}. Shared style for all: {style or 'soft warm cinematic film look'}.{ref}\n"
            f"{items}\nGenerate them one by one and report the saved file paths in order.")


def generate_images(episode_dir: Path) -> list[Path]:
    episode = json.loads((episode_dir / "episode.json").read_text(encoding="utf-8"))
    todo = missing_images(episode, episode_dir)
    # Story mode: several segments may share one image -> ask for each file once
    seen: set[str] = set()
    todo = [s for s in todo if not (s["image"] in seen or seen.add(s["image"]))]
    rules = episode.get("image_rules") or (STORY_RULES if episode.get("mode") == "story" else BASE_RULES)
    if episode.get("mode") != "story":
        rules = f"{rules}. {COMPOSITION}"
    refs = [str(ROOT / r) for r in episode.get("image_refs", [])]
    roles = ["character reference sheet"] * len(refs)
    extra_style, extra_refs = image_context(episode, episode_dir)
    for path, role in extra_refs:
        if path not in refs:
            refs.append(path)
            roles.append(role)
    if extra_style:
        episode["image_style"] = f"{episode.get('image_style', '')} {extra_style}".strip()
    episode["_ref_roles"] = roles if extra_refs else None
    missing_refs = [r for r in refs if not Path(r).exists()]
    if missing_refs:
        raise FileNotFoundError(f"image_refs not found: {missing_refs}")
    if not todo:
        print("Images: all present")
        return []
    codex = shutil.which("codex")
    if not codex:
        raise RuntimeError("codex CLI not found on PATH")
    print(f"Images: generating {len(todo)} with Codex (one Codex run per image, a few minutes each) ...")
    written = []
    # One Codex run per batch: a long story (20+ images) overran the timeout in a single run
    # (2026-11-24), and per-batch copying keeps finished images if a later batch fails.
    for k in range(0, len(todo), BATCH):
        written += codex_batch(codex, todo[k:k + BATCH], episode, episode_dir, rules, refs)
    return written


def png_size(path: Path) -> tuple[int, int]:
    """(width, height) from the PNG header (Codex always writes PNG)."""
    with path.open("rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"not a PNG: {path}")
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def codex_session_id(output: str, marker: str, started: float) -> str:
    """Session id of this Codex run: from its printed header, else the rollout file that contains our marker."""
    m = re.search(r"session id:\s*([0-9a-f-]{20,})", output)
    if m:
        return m.group(1)
    sessions = Path.home() / ".codex" / "sessions"
    for f in sorted(sessions.rglob("rollout-*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        if f.stat().st_mtime < started:
            break
        if marker in f.read_text(encoding="utf-8", errors="ignore"):
            return re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jsonl$", f.name).group(1)
    raise RuntimeError("Codex session not found; refusing to guess which images are ours")


def codex_batch(codex: str, todo: list[dict], episode: dict, episode_dir: Path, rules: str, refs: list[str]) -> list[Path]:
    # "same_as": ["02"] on a segment = it shows the same place/props/clothes as segment 02: attach that image
    # (QA kept finding props and rooms that changed between shots, 2026-12-16)
    by_id = {s.get("id"): s for s in episode["segments"]}
    same = [str(episode_dir / by_id[i]["image"]) for s in todo for i in s.get("same_as", [])
            if i in by_id and by_id[i].get("image") and (episode_dir / by_id[i]["image"]).exists()]
    same = [p for p in dict.fromkeys(same) if p not in refs]
    same_note = (f"\nThe last {len(same)} attached image(s) are earlier shots of this same scene: keep the same place, "
                 "props (shape, colour, labels), clothes and lighting, but use a NEW camera angle/framing."
                 if same else "")
    started = time.time()
    marker = f"[images.py job {uuid.uuid4().hex}]"  # lets us find this run's session if the id isn't printed
    # Prompt goes through stdin ("-"): on Windows codex is a .cmd shim and cmd.exe cuts
    # command-line arguments at the first newline.
    result = subprocess.run(
        # --image takes several values: it must come AFTER "-" or it swallows the prompt argument.
        [codex, "exec", "--skip-git-repo-check", "-"] + (["--image", *refs, *same] if refs or same else []),
        input=codex_prompt(todo, episode.get("image_style", ""), rules, bool(refs), episode.get("_ref_roles"))
              + same_note + f"\n{marker} (ignore this tag)",
        capture_output=True, text=True, encoding="utf-8", timeout=CODEX_TIMEOUT_SEC,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Codex failed: {result.stderr[-1500:]}")
    # Only take images from THIS Codex session: other Codex runs (other sessions/projects) write to the
    # same folder at the same time and once got mixed into an episode (2026-11-26).
    session_dir = CODEX_GENERATED / codex_session_id(result.stdout + "\n" + result.stderr, marker, started)
    new_files = sorted((p for p in session_dir.rglob("*.png") if p.stat().st_mtime > started),
                       key=lambda p: p.stat().st_mtime)
    if len(new_files) < len(todo):
        raise RuntimeError(f"Codex produced {len(new_files)} of {len(todo)} images — run again to fill the rest")
    if len(todo) == 1 and len(new_files) > 1:
        # One prompt per run: extra files are Codex's own retries of the same shot -> keep the newest.
        print(f"  Codex made {len(new_files)} takes of one shot; using the newest", flush=True)
        new_files = new_files[-1:]
    if len(new_files) > len(todo):
        # Codex sometimes makes an extra/retry image; mapping by order would then shift every file after it
        # (happened 2026-11-26). Copy nothing; a human picks from the session folder.
        raise RuntimeError(f"Codex produced {len(new_files)} images for {len(todo)} prompts; order is unreliable. "
                           f"Pick them by hand from {session_dir}")
    # Guard against images from another job: they must have the orientation this episode asks for
    # (shorts = portrait, story / "horizontal" rules = landscape). Wrong ones are rejected, nothing is copied.
    landscape = bool(re.search(r"horizontal|landscape|16:9", rules, re.I))
    wrong = [p.name for p in new_files[:len(todo)] if (png_size(p)[0] > png_size(p)[1]) != landscape]
    if wrong:
        raise RuntimeError(f"Codex images with the wrong orientation (expected {'landscape' if landscape else 'portrait'}): "
                           f"{wrong} — not copied; run again")
    written = []
    for seg, src in zip(todo, new_files):
        dst = episode_dir / seg["image"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)
        written.append(dst)
        print(f"  {dst.relative_to(ROOT)}", flush=True)
    return written


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    generate_images(Path(sys.argv[1]).resolve())
