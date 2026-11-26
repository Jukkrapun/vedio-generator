"""Render a single-image quote post (mode "post"): background image + quote text -> PNG.

Usage:
    python tools/render_post.py content/<series>/episodes/<episode>

episode.json (mode "post"):
  "quote": ["line 1", "line 2"]        quote lines (big, centred); manual line breaks, keep 2-4 lines
  "signature": "ตอนตีสอง"              small text under the quote (null = none)
  "quote_position": "upper"|"center"|"lower"   where the quote sits (default "center")
  "font": "shared/fonts/<file>.ttf"
  segments[0]: "image" + "image_prompt" (made by tools/images.py)
Music is NOT baked in: it is picked in the platform app when posting (see publish.md).

Text is drawn with libass (ffmpeg "ass" filter) because Pillow here has no raqm, which
misplaces Thai vowels/tone marks. Output: output/<series>/<episode>-post.png (1080x1920).
"""
import json
import shutil
import sys
from pathlib import Path

from media import HEIGHT, ROOT, WIDTH, output_path, run
from render_reel import COVER, DEFAULT_FONT, font_family

# alignment (ASS numpad) + vertical margin per position
POSITIONS = {"upper": (8, 360), "center": (5, 0), "lower": (2, 420)}


def post_path(episode_dir: Path) -> Path:
    return output_path(episode_dir, "post").with_suffix(".png")


def build_ass(quote: list[str], signature: str | None, position: str, font_name: str) -> str:
    align, margin_v = POSITIONS[position]
    size = 104 if max(len(line) for line in quote) <= 14 else 84
    text = r"\N".join(quote)
    if signature:
        text += r"\N{\fs40\alpha&H40&\bord2}" + r"\N" + f"— {signature} —"
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Quote,{font_name},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,1,0,0,0,100,100,0,0,1,4,3,{align},110,110,{margin_v},222

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:01.00,Quote,,0,0,0,,{text}
"""


def render_post(episode_dir: Path) -> Path:
    episode = json.loads((episode_dir / "episode.json").read_text(encoding="utf-8"))
    quote = episode.get("quote") or []
    if isinstance(quote, str):
        quote = quote.split("\n")
    if not quote:
        raise ValueError('mode "post" needs "quote" (list of lines) in episode.json')
    image = episode_dir / episode["segments"][0]["image"]
    if not image.exists():
        raise FileNotFoundError(f"Missing background image (run tools/images.py): {image}")

    work = episode_dir / ".build"
    shutil.rmtree(work, ignore_errors=True)
    (work / "fonts").mkdir(parents=True)
    font_file = ROOT / episode.get("font", DEFAULT_FONT)
    shutil.copy(font_file, work / "fonts")
    shutil.copy(image, work / "bg.png")
    ass = build_ass(quote, episode.get("signature", "ตอนตีสอง"),
                    episode.get("quote_position", "center"), font_family(font_file))
    (work / "post.ass").write_text(ass, encoding="utf-8")

    out = post_path(episode_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    # dim the image slightly so white text always reads; run in work dir for plain relative paths
    run(["ffmpeg", "-y", "-loop", "1", "-i", "bg.png", "-frames:v", "1",
         "-vf", f"{COVER},eq=brightness=-0.06,ass=post.ass:fontsdir=fonts", str(out)], cwd=work)
    print(f"Rendered {out}")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    render_post(Path(sys.argv[1]).resolve())
