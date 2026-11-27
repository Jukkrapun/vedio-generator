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

Style (user's pick, POC output/poc/fonts/v2-06-Mali-Medium.png): Mali font, no outline, soft
blurred shadow, size auto-fitted so the widest line fills ~80% of the width.
Text is drawn with libass (ffmpeg "ass" filter) because Pillow here has no raqm, which
misplaces Thai vowels/tone marks. Output: output/<series>/<episode>-post.png (1080x1920).
"""
import datetime
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

from media import HEIGHT, ROOT, WIDTH, output_path, run
from render_reel import COVER, font_family

POST_FONT = "shared/fonts/Mali-Medium.ttf"  # user's pick 2026-11-26 (POC output/poc/fonts/v2-06)
CENTER_Y = {"upper": 640, "center": 840, "lower": 1240}  # quote block centre per position
TARGET_W = 860   # widest quote line fills ~80% of the 1080 frame
MAX_SIZE = 150
B = "\\"
BG_DIR = ROOT / "shared" / "brand" / "post-bg"
# text colour, soft shadow/glow colour, signature colour (ASS &HAABBGGRR)
THEMES = {
    "light": ("&H00F5F8FA", "&H60000000", "&H50FFFFFF"),  # white text on dark images
    "dark": ("&H00523C3A", "&H40FFFFFF", "&H50523C3A"),   # deep navy-plum text on soft pastel images
}


def post_path(episode_dir: Path) -> Path:
    return output_path(episode_dir, "post").with_suffix(".png")


def ass_doc(styles: str, events: list[str]) -> str:
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{styles}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "".join(f"Dialogue: {e}\n" for e in events)


def style(name: str, font: str, size: int, colour: str) -> str:
    # text only: no outline, no box (soft shadow is a separate blurred layer)
    return f"Style: {name},{font},{size},{colour},&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,40,40,0,222"


def measure(text: str, font_name: str, work: Path) -> tuple[int, int]:
    """Rendered (width, height) of the quote at size 100, measured with libass itself
    (font metrics differ a lot between Thai fonts, so a fixed size never fits)."""
    ass = ass_doc(style("Q", font_name, 100, "&H00FFFFFF"),
                  [f"0,0:00:00.00,0:00:01.00,Q,,0,0,0,,{{{B}pos(540,960)}}{text}"])
    (work / "measure.ass").write_text(ass, encoding="utf-8")
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=black:s={WIDTH}x{HEIGHT}", "-frames:v", "1",
         "-vf", "ass=measure.ass:fontsdir=fonts", "measure.png"], cwd=work)
    box = Image.open(work / "measure.png").convert("L").point(lambda v: 255 if v > 40 else 0).getbbox()
    return (box[2] - box[0], box[3] - box[1]) if box else (TARGET_W, 200)


def season_background() -> tuple[Path, str]:
    """Channel background for today's Thai season (shared/brand/post-bg/backgrounds.json)."""
    config = json.loads((BG_DIR / "backgrounds.json").read_text(encoding="utf-8"))
    month = datetime.date.today().month
    for name, bg in config.items():
        if name.startswith("_") or month not in bg["months"]:
            continue
        image = BG_DIR / bg["image"]
        if not image.exists():
            raise FileNotFoundError(f"No {name} background yet: {image} (or set \"background\" per post)")
        return image, bg.get("text", "light")
    raise ValueError(f"No season in backgrounds.json covers month {month}")


def build_ass(quote: list[str], signature: str | None, position: str, font_name: str, work: Path,
              theme: str = "light") -> str:
    text = (B + "N").join(quote)
    w, h = measure(text, font_name, work)
    scale = min(TARGET_W / w, MAX_SIZE / 100)
    size, height = int(100 * scale), int(h * scale)
    y = CENTER_Y[position]
    text_c, glow_c, sig_c = THEMES[theme]
    styles = "\n".join([style("Q", font_name, size, text_c),
                         style("G", font_name, size, glow_c),
                         style("S", font_name, max(34, size // 3), sig_c)])
    events = [f"0,0:00:00.00,0:00:01.00,G,,0,0,0,,{{{B}blur14{B}pos(543,{y + 5})}}{text}",
              f"1,0:00:00.00,0:00:01.00,Q,,0,0,0,,{{{B}pos(540,{y})}}{text}"]
    if signature:
        events.append(f"1,0:00:00.00,0:00:01.00,S,,0,0,0,,{{{B}pos(540,{y + height // 2 + 80})}}{signature}")
    return ass_doc(styles, events)


def render_post(episode_dir: Path) -> Path:
    episode = json.loads((episode_dir / "episode.json").read_text(encoding="utf-8"))
    quote = episode.get("quote") or []
    if isinstance(quote, str):
        quote = quote.split("\n")
    if not quote:
        raise ValueError('mode "post" needs "quote" (list of lines) in episode.json')
    background = episode.get("background", "season")
    if background == "season":  # channel background of the current Thai season
        image, theme = season_background()
    else:  # this post's own image (e.g. "images/01-post.png" made by images.py)
        image, theme = episode_dir / background, "light"
        if not image.exists():
            raise FileNotFoundError(f"Missing background image (run tools/images.py): {image}")
    theme = episode.get("text_theme", theme)

    work = episode_dir / ".build"
    shutil.rmtree(work, ignore_errors=True)
    (work / "fonts").mkdir(parents=True)
    font_file = ROOT / episode.get("font", POST_FONT)
    shutil.copy(font_file, work / "fonts")
    shutil.copy(image, work / "bg.png")
    ass = build_ass(quote, episode.get("signature", "ตอนตีสอง"),
                    episode.get("quote_position", "center"), font_family(font_file), work, theme)
    (work / "post.ass").write_text(ass, encoding="utf-8")

    out = post_path(episode_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    # dim the image so the outline-free text always reads; run in work dir for plain relative paths
    run(["ffmpeg", "-y", "-loop", "1", "-i", "bg.png", "-frames:v", "1",
         "-vf", f"{COVER},eq=brightness={-0.10 if theme == 'light' else 0},ass=post.ass:fontsdir=fonts",
         "-update", "1", str(out)], cwd=work)
    print(f"Rendered {out}")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    render_post(Path(sys.argv[1]).resolve())
