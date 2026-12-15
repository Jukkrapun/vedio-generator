"""Upload an episode to YouTube Shorts through YouTube Studio with human-paced Playwright.

Stopgap until the YouTube Data API audit passes. Uses a persistent Chrome profile in
.ops/browser/youtube (log in once with --login; no password is stored by this script).

    python tools/publish_yt.py --login                                   # one-time: log in by hand
    python tools/publish_yt.py <episode> --at "2026-12-13 20:00" --dry-run    # print only
    python tools/publish_yt.py <episode> --at "2026-12-13 20:00" --rehearse   # fill everything, don't publish
    python tools/publish_yt.py <episode> --at "2026-12-13 20:00" --draft      # same, unattended: leaves a private DRAFT
    python tools/publish_yt.py <episode> --at "2026-12-13 20:00"              # real scheduled upload
    python tools/publish_yt.py <episode> --now | --private

Title/description/playlist come from the "## YouTube Shorts" section of publish.md. The
"altered or synthetic content" answer is always set to Yes. YouTube Studio must be in English
(Settings -> Language) because date/time fields are typed in English format.
The post is logged in episode.json -> "posts" (platform "youtube") and the catalog is refreshed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, TimeoutError as PWTimeout, sync_playwright

import human
from catalog import build_catalog
from media import ROOT, output_path

THAI_TZ = dt.timezone(dt.timedelta(hours=7))
PROFILE = ROOT / ".ops" / "browser" / "youtube"
SHOTS = ROOT / ".ops" / "logs" / "publish_yt"
STUDIO = "https://studio.youtube.com"
SECTION_RE = re.compile(r"## YouTube Shorts(.*?)(?:\n## |\Z)", re.S)
BLOCK_RE = re.compile(r"```\n(.*?)\n```", re.S)
PLAYLIST_RE = re.compile(r"^- Playlist:\s*(.+)$", re.M)
UPLOAD_TIMEOUT_MS = 15 * 60 * 1000


LONG_SECTION_RE = re.compile(r"## YouTube: Thai[^\n]*\n(.*?)(?:\n## |\Z)", re.S)
PASTE_RE = re.compile(r"^<paste [^>]*chapters\.txt>$", re.M)


def read_publish(episode_dir: Path, chapters: Path | None = None) -> tuple[str, str, str | None]:
    """Shorts: the "## YouTube Shorts" section. Long-form (chapters given): "## YouTube: Thai (...)", with the
    "<paste ...chapters.txt>" line replaced by the rendered chapters."""
    text = (episode_dir / "publish.md").read_text(encoding="utf-8")
    section = (LONG_SECTION_RE if chapters else SECTION_RE).search(text)
    blocks = BLOCK_RE.findall(section.group(1)) if section else []
    if chapters and len(blocks) >= 2:
        if not chapters.is_file():
            sys.exit(f"chapters file not found: {chapters}")
        blocks[1] = PASTE_RE.sub(chapters.read_text(encoding="utf-8").strip(), blocks[1])
    if len(blocks) < 2 or any("<" in b for b in blocks[:2]):
        sys.exit(f"No filled-in YouTube title/description in {episode_dir / 'publish.md'}")
    title, description = blocks[0].strip(), blocks[1].strip()
    if len(title) > 100:
        sys.exit(f"YouTube title is {len(title)} chars (max 100)")
    playlist = PLAYLIST_RE.search(section.group(1))
    return title, description, playlist.group(1).strip() if playlist else None


def long_playlist(episode_dir: Path, episode: dict) -> str:
    """Long-form playlist = episode.json "youtube_playlist", else the playlist holding the previous episode of the
    same story set (slug before the part number, e.g. "sri-thanonchai"), found with the YouTube Data API.
    publish.md lines like 'ตอนตีสอง · เรื่องเล่าก่อนนอน + "นิทานพื้นบ้านไทย"' are notes, not real names (2026-12-13)."""
    if episode.get("youtube_playlist"):
        return episode["youtube_playlist"]
    # a numbered line ("ไอ้เพื่อนรัก #2: ...") inherits from the newest earlier episode of the same line that sets it
    # (2026-12-16: 023 failed - slugs of this line share no prefix)
    line = re.match(r"^(.+?)\s*#\d+", str(episode.get("title", "")))
    if line:
        for ep in sorted(episode_dir.parent.glob("*/episode.json"), reverse=True):
            if ep.parent.name >= episode_dir.name:
                continue
            data = json.loads(ep.read_text(encoding="utf-8"))
            if data.get("youtube_playlist") and str(data.get("title", "")).startswith(line.group(1)):
                return data["youtube_playlist"]
    import os
    import urllib.request
    try:
        import truststore
        truststore.inject_into_ssl()
    except ImportError:
        pass
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    key = os.environ.get("YOUTUBE_API_KEY")
    slug = episode_dir.name.split("-", 4)[-1]                 # e.g. sri-thanonchai-09-seed-bigger-than-palace
    prefix = re.split(r"-\d{2}-", slug, maxsplit=1)[0]
    previous = []
    for ep in sorted(episode_dir.parent.glob("*/episode.json")):
        if ep.parent.name >= episode_dir.name or prefix not in ep.parent.name:
            continue
        for post in json.loads(ep.read_text(encoding="utf-8")).get("posts", []):
            m = re.search(r"(?:youtu\.be/|v=|shorts/)([\w-]{6,})", post.get("url", ""))
            if post.get("platform") == "youtube_long" and m:
                previous.append(m.group(1))
    if not key or not previous:
        sys.exit("can't find the playlist: set \"youtube_playlist\" in episode.json"
                 + ("" if key else " (or YOUTUBE_API_KEY in .env)"))
    get = lambda url: json.loads(urllib.request.urlopen(url + f"&key={key}", timeout=30).read())
    video = previous[-1]
    channel = get(f"https://www.googleapis.com/youtube/v3/videos?part=snippet&id={video}")["items"][0]["snippet"]["channelId"]
    for pl in get(f"https://www.googleapis.com/youtube/v3/playlists?part=snippet&channelId={channel}&maxResults=50")["items"]:
        items = get(f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&playlistId={pl['id']}&maxResults=50")
        if any(i["contentDetails"]["videoId"] == video for i in items.get("items", [])):
            return pl["snippet"]["title"]
    sys.exit(f"previous episode's video {video} is in no playlist: set \"youtube_playlist\" in episode.json")


def set_thumbnail(page: Page, image: Path) -> None:
    """Details -> Thumbnail -> Upload file (custom thumbnails need a verified channel)."""
    button = page.locator("ytcp-thumbnail-uploader, ytcp-thumbnails-compact-editor-uploader, #still-picker") \
        .get_by_text(re.compile(r"^\s*Upload (file|thumbnail)\s*$", re.I))
    if button.count():
        human.pick_file(page, button.first, image)
    else:
        upload_input = page.locator("input[type=file][accept*='image']")
        if not upload_input.count():
            raise RuntimeError("thumbnail upload button not found")
        upload_input.first.set_input_files(str(image))
    human.read_page(3.0, 5.0)


def parse_time(value: str) -> dt.datetime:
    when = dt.datetime.strptime(value, "%Y-%m-%d %H:%M").replace(tzinfo=THAI_TZ)
    if when.minute % 15:
        sys.exit("YouTube schedules in 15-minute steps - use :00, :15, :30 or :45")
    if when - dt.datetime.now(THAI_TZ) < dt.timedelta(minutes=30):
        sys.exit("--at must be at least 30 minutes from now (Thai time)")
    return when


def open_browser(pw, visible: bool = False):
    return human.launch(pw, PROFILE, visible)


def shot(page: Page, name: str) -> Path:
    SHOTS.mkdir(parents=True, exist_ok=True)
    path = SHOTS / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{name}.png"
    page.screenshot(path=str(path), full_page=True)
    return path


def login() -> None:
    with sync_playwright() as pw:
        ctx, page = open_browser(pw, visible=True)
        page.goto(STUDIO)
        input("Log in to the channel's Google account in the Chrome window, open YouTube Studio, "
              "then press Enter here... ")
        ok = "studio.youtube.com/channel" in page.url
        ctx.close()
    print("Logged in - profile saved." if ok else f"Not on Studio yet ({page.url}); run --login again.")


def find_playlist(page: Page, name: str):
    """Search the playlist dialog and return the list item whose label is exactly `name` (or None)."""
    dialog = page.locator("ytcp-playlist-dialog")
    human.fill(page, dialog.locator("input#search-input"), name)
    human.read_page(1.0, 2.0)
    items = dialog.locator("#items [role=listitem]")
    for i in range(items.count()):
        if items.nth(i).inner_text().strip() == name:
            return items.nth(i)
    return None


def tick(page: Page, item) -> None:
    box = item.locator("[role=checkbox]").first
    if box.get_attribute("aria-checked") != "true":
        human.click(page, item.locator("label").first)
    if box.get_attribute("aria-checked") != "true":
        raise RuntimeError("playlist checkbox did not tick")


def create_playlist(page: Page, name: str) -> None:
    """New playlist -> title = name, visibility stays Public (YouTube's default) -> Create."""
    dialog = page.locator("ytcp-playlist-dialog")
    # 2026-12-15: "New playlist" is disabled while the search box (filled by find_playlist) has text
    dialog.locator("input#search-input").fill("")
    new_btn = dialog.get_by_role("button", name=re.compile(r"^New playlist$"))
    for _ in range(20):
        if new_btn.is_enabled():
            break
        page.wait_for_timeout(500)
    human.click(page, new_btn)
    menu_item = page.get_by_role("menuitem", name=re.compile(r"^New playlist$"))
    if menu_item.count():
        human.click(page, menu_item)
    create = page.locator("ytcp-playlist-creation-dialog")
    # 2026-12-15 Studio dropped #title-textarea; the title box is found by its label ("Add title")
    title = create.get_by_role("textbox", name=re.compile(r"^Add title")).first
    title.wait_for()
    human.read_page(1.0, 2.0)
    human.fill(page, title, name)
    check_text(title, name, "new playlist title")
    if "Public" not in create.locator("#visibility-selector").inner_text():
        raise RuntimeError("new playlist visibility is not Public")
    human.click(page, create.get_by_role("button", name=re.compile(r"^Create$")))
    title.wait_for(state="hidden", timeout=30_000)
    human.read_page(1.5, 3.0)


def set_playlist(page: Page, name: str) -> None:
    """Tick exactly this playlist; create it (Public) when a new series has none yet. Raises if it can't."""
    if re.search(r"[+()\"]", name):
        raise RuntimeError(f"playlist line looks like several names / a note, fix publish.md: {name!r}")
    human.click(page, page.locator("ytcp-video-metadata-playlists ytcp-dropdown-trigger"))
    human.read_page(1.0, 2.0)
    item = find_playlist(page, name)
    if item is None:
        create_playlist(page, name)
        print(f"PLAYLIST_CREATED: {name}")
        item = find_playlist(page, name)
        if item is None:
            raise RuntimeError(f"created playlist '{name}' but can't find it in the list")
    tick(page, item)
    human.click(page, page.locator("ytcp-playlist-dialog").get_by_role("button", name=re.compile(r"^Done$")))
    human.read_page(1.0, 2.0)
    shown = page.locator("ytcp-video-metadata-playlists").first.inner_text()
    if name not in shown:
        raise RuntimeError(f"playlist field shows {shown.strip()!r}, expected {name!r}")


def check_text(box, expected: str, name: str) -> None:
    """Stop before anything is published if a field doesn't hold exactly what was meant to be typed."""
    norm = lambda s: re.sub(r"\s+", " ", s).strip()
    actual = box.first.inner_text()
    if norm(actual) != norm(expected):
        raise RuntimeError(f"{name} field mismatch - typed text went elsewhere?\n  want: {norm(expected)[:120]}\n  got:  {norm(actual)[:120]}")


def close_hashtag_popup(page: Page) -> None:
    page.keyboard.type(" ")  # no Escape: it can close the whole upload dialog
    human.pause(0.6, 1.2)


def set_details(page: Page, title: str, description: str, playlist: str | None, thumbnail: Path | None = None) -> None:
    page.locator("#title-textarea #textbox").wait_for()
    human.read_page()
    title_box = page.locator("#title-textarea #textbox")
    desc_box = page.locator("#description-textarea #textbox")
    # a field ending in "#tag" opens the hashtag popup; moving on can pick a suggestion
    # (2026-12-13: "#shorts" became "#shortsyoutube"), so end the tag with a space first
    human.fill(page, title_box, title)
    close_hashtag_popup(page)
    human.fill(page, desc_box, description)
    close_hashtag_popup(page)
    check_text(title_box, title, "title")
    check_text(desc_box, description, "description")
    if thumbnail:
        set_thumbnail(page, thumbnail)
    if playlist:
        set_playlist(page, playlist)  # raises -> job fails before anything is scheduled
    human.click(page, page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']"))
    human.click(page, page.locator("#toggle-button").filter(has_text=re.compile("Show more", re.I)))
    human.read_page(1.0, 2.5)
    human.click(page, page.locator("tp-yt-paper-radio-button[name='VIDEO_HAS_ALTERED_CONTENT_YES']"))


def next_step(page: Page, times: int) -> None:
    for _ in range(times):
        human.click(page, page.locator("#next-button"))
        human.read_page(1.5, 3.0)


def set_visibility(page: Page, when: dt.datetime | None, private: bool) -> None:
    if private:
        human.click(page, page.locator("tp-yt-paper-radio-button[name='PRIVATE']"))
        return
    if when is None:
        human.click(page, page.locator("tp-yt-paper-radio-button[name='PUBLIC']"))
        return
    human.click(page, page.locator("#second-container-expand-button"))
    human.read_page(1.0, 2.0)
    trigger = page.locator("#datepicker-trigger")
    gb = trigger.inner_text().strip()[:1].isdigit()  # en-GB "13 Dec 2026" vs en-US "Dec 13, 2026"
    human.click(page, trigger)
    human.fill(page, page.locator("ytcp-date-picker tp-yt-paper-input input").first,
               f"{when.day} {when:%b %Y}" if gb else f"{when:%b} {when.day}, {when.year}")
    page.keyboard.press("Enter")
    human.pause(0.6, 1.2)
    time_input = page.locator("#time-of-day-container input").first
    if re.search(r"AM|PM", time_input.input_value(), re.I):
        value = f"{when.hour % 12 or 12}:{when:%M} {'AM' if when.hour < 12 else 'PM'}"
    else:
        value = f"{when:%H:%M}"
    human.fill(page, time_input, value)
    page.keyboard.press("Enter")
    human.pause(0.8, 1.5)


def wait_upload(page: Page) -> None:
    """Wait until Studio says the file is uploaded (checks may continue in the background)."""
    progress = page.locator("ytcp-video-upload-progress .progress-label, ytcp-video-upload-progress")
    deadline = time.time() + UPLOAD_TIMEOUT_MS / 1000
    while time.time() < deadline:
        label = (progress.first.inner_text() or "").strip()
        if re.search(r"Upload complete|Checks complete|Processing|Checking", label, re.I) \
                and "Uploading" not in label:
            return
        time.sleep(3)
    raise PWTimeout("upload did not finish in time")


def upload(video: Path, title: str, description: str, playlist: str | None,
           when: dt.datetime | None, private: bool, rehearse: bool, draft: bool = False,
           thumbnail: Path | None = None) -> str | None:
    with sync_playwright() as pw:
        ctx, page = open_browser(pw, visible=rehearse)
        try:
            page.goto(STUDIO)
            human.read_page()
            if "accounts.google.com" in page.url or "studio.youtube.com/channel" not in page.url:
                sys.exit("Not logged in - run: python tools/publish_yt.py --login")
            if not (page.evaluate("document.documentElement.lang") or "").startswith("en"):
                sys.exit("YouTube Studio is not in English - switch Settings -> Language to English (US)")
            human.click(page, page.get_by_role("button", name="Create", exact=True))
            human.click(page, page.get_by_role("menuitem", name=re.compile("Upload videos")))
            human.read_page(1.5, 3.0)
            human.pick_file(page, page.locator("#select-files-button"), video)
            set_details(page, title, description, playlist, thumbnail)
            next_step(page, 3)  # Video elements -> Checks -> Visibility
            set_visibility(page, when, private)
            wait_upload(page)
            link = page.locator("a[href*='youtube.com/shorts/'], a[href*='youtu.be/']").last.get_attribute("href")
            print(f"Screenshot: {shot(page, 'ready')}")
            if draft:
                print(f"DRAFT: {link} - everything filled (schedule {when:%Y-%m-%d %H:%M} set), final button NOT pressed. "
                      "Studio keeps it as a private draft; check it, then delete it in Content.")
                return None
            if rehearse:
                print("Rehearsal - stopped before the final button. Studio keeps a DRAFT; delete it in Content.")
                input("Look at the Chrome window, then press Enter to close... ")
                return None
            human.click(page, page.locator("#done-button"), before=(0.8, 1.6))
            human.read_page(3.0, 6.0)
            print(f"Screenshot: {shot(page, 'done')}")
            return link
        except Exception:
            print(f"FAILED - screenshot: {shot(page, 'error')}", file=sys.stderr)
            raise
        finally:
            ctx.close()


def log_post(episode_dir: Path, url: str, when: dt.datetime, platform: str = "youtube", lang: str | None = None) -> None:
    path = episode_dir / "episode.json"
    episode = json.loads(path.read_text(encoding="utf-8"))
    post = {"platform": platform, "date": when.strftime("%Y-%m-%d"), "time": when.strftime("%H:%M"),
            "url": url, "source": "publish_yt", **({"lang": lang} if lang else {}), "views": 0, "likes": 0, "saves": 0}
    episode["posts"] = [*episode.get("posts", []), post]
    path.write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("episode_dir", type=Path, nargs="?")
    parser.add_argument("--login", action="store_true", help="open Chrome to log in once")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--at", help='schedule, Thai time "YYYY-MM-DD HH:MM" (15-min steps)')
    group.add_argument("--now", action="store_true", help="publish public immediately")
    group.add_argument("--private", action="store_true", help="upload as private (testing)")
    parser.add_argument("--dry-run", action="store_true", help="print what would be posted, no browser")
    parser.add_argument("--rehearse", action="store_true", help="fill everything but don't press the final button")
    parser.add_argument("--draft", action="store_true", help="like --rehearse but unattended (worker test): leaves a private draft")
    parser.add_argument("--mode", choices=["image", "video"])
    parser.add_argument("--video", type=Path, help="exact mp4 to post (overrides --mode)")
    parser.add_argument("--long", action="store_true", help="long-form story (night-stories): -story-<lang>.mp4, "
                                                            "chapters, thumbnail, story-set playlist; logged as youtube_long")
    parser.add_argument("--lang", default="th", help="long-form language (default th)")
    args = parser.parse_args()

    if args.login:
        return login()
    if not args.episode_dir or not (args.at or args.now or args.private):
        parser.error("need <episode> and one of --at / --now / --private")

    episode_dir = args.episode_dir.resolve()
    series = episode_dir.parent.parent.name
    platform = "youtube_long" if args.long else "youtube"
    out_dir = ROOT / "output" / series
    if args.long:
        video = args.video.resolve() if args.video else out_dir / f"{episode_dir.name}-story-{args.lang}.mp4"
    else:
        video = args.video.resolve() if args.video else output_path(episode_dir, args.mode)
    if not video.is_file():
        sys.exit(f"Rendered video not found: {video}")
    episode = json.loads((episode_dir / "episode.json").read_text(encoding="utf-8"))
    if any(p.get("platform") == platform and (not args.long or p.get("lang", "th") == args.lang) for p in episode.get("posts", [])):
        sys.exit(f"This episode already has a {platform} post in episode.json - refusing to post twice")
    chapters = out_dir / f"{episode_dir.name}-story-{args.lang}.chapters.txt" if args.long else None
    title, description, playlist = read_publish(episode_dir, chapters)
    thumbnail = None
    if args.long:
        playlist = long_playlist(episode_dir, episode)
        from yt_thumbnail import make as make_thumbnail
        thumbnail = make_thumbnail(episode_dir)
    when = parse_time(args.at) if args.at else None
    label = "private" if args.private else "now (public)" if when is None else f"{when:%Y-%m-%d %H:%M} Thai time"

    print(f"Episode:  {episode_dir.name}\nVideo:    {video.name} ({video.stat().st_size / 1e6:.1f} MB)\n"
          f"When:     {label}\nPlaylist: {playlist}\nTitle:    {title}\nDescription:\n{description}\n")
    if args.dry_run:
        print("Dry run - browser not opened.")
        return

    if args.draft and not when:
        parser.error("--draft needs --at (it tests the schedule)")
    url = upload(video, title, description, playlist, when, args.private, args.rehearse, args.draft, thumbnail)
    if url is None:
        return
    if args.private:
        print(f"Private test upload: {url} (not logged in episode.json)")
        return
    log_post(episode_dir, url, when or dt.datetime.now(THAI_TZ), platform, args.lang if args.long else None)
    build_catalog(series)
    print(f"Done: {url} ({label})")


if __name__ == "__main__":
    main()
