"""YouTube long-form thumbnail from the publish.md line (user, 2026-12-13):

    - Thumbnail: 16:9, image 06-giant-tree + "ใหญ่กว่าวัง แต่ถือได้ในมือ"

-> <episode>/.build/yt-thumb.jpg, 1280x720: the image center-cropped to 16:9, the text big at the lower left
(Kanit SemiBold, white, dark outline + soft shadow, libass so Thai shapes correctly).

    python tools/yt_thumbnail.py content/night-stories/episodes/<episode>
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from media import ROOT, run

FONT = ROOT / "shared" / "fonts" / "Kanit-SemiBold.ttf"
LINE_RE = re.compile(r"^- Thumbnail:.*?image\s+([\w.-]+)\s*\+\s*\"([^\"]+)\"", re.M)


def spec(episode_dir: Path) -> tuple[Path, str]:
    text = (episode_dir / "publish.md").read_text(encoding="utf-8")
    m = LINE_RE.search(text)
    if not m:
        raise SystemExit('publish.md has no line like: - Thumbnail: 16:9, image <name> + "<text>"')
    name = m.group(1)
    images = [p for p in (episode_dir / "images").glob(name + "*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
    if not images:
        raise SystemExit(f"thumbnail image {name} not found in {episode_dir / 'images'}")
    return images[0], m.group(2)


def make(episode_dir: Path) -> Path:
    image, caption = spec(episode_dir)
    build = episode_dir / ".build"
    build.mkdir(exist_ok=True)
    words = caption.split()
    lines = caption if len(caption) <= 14 or len(words) < 2 else " ".join(words[: len(words) // 2]) + r"\N" + " ".join(words[len(words) // 2:])
    ass = build / "yt-thumb.ass"
    ass.write_text(
        "[Script Info]\nPlayResX: 1280\nPlayResY: 720\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV\n"
        "Style: T,Kanit SemiBold,104,&H00FFFFFF,&H00201008,&H96000000,0,1,7,4,1,60,60,56\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Text\n"
        f"Dialogue: 0,0:00:00.00,0:00:05.00,T,{lines}\n", encoding="utf-8")
    fonts = build / "fonts"  # relative fontsdir: a drive letter's colon breaks the filter syntax
    fonts.mkdir(exist_ok=True)
    (fonts / FONT.name).write_bytes(FONT.read_bytes())
    out = build / "yt-thumb.jpg"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(image),
         "-vf", f"crop='min(iw,ih*16/9)':'min(ih,iw*9/16)',scale=1280:720,"
                f"subtitles={ass.name}:fontsdir=fonts",
         "-frames:v", "1", "-q:v", "2", str(out)], cwd=build)
    return out


if __name__ == "__main__":
    print(make(Path(sys.argv[1]).resolve()))
