"""Upload an episode to TikTok through TikTok Studio with human-paced Playwright (phase 3).

Stopgap until a TikTok Content Posting API audit passes; browser automation is against TikTok's terms.
Persistent Chrome profile in .ops/browser/tiktok (log in once with --login; no password is stored).

    python tools/publish_tt.py --login                                          # one-time: log in by hand
    python tools/publish_tt.py <episode> --at "2026-12-14 19:00" --dry-run      # print only, no browser
    python tools/publish_tt.py <episode> --at "2026-12-14 19:00" --rehearse     # fill everything, wait for Enter, no post
    python tools/publish_tt.py <episode> --at "2026-12-14 19:00" --draft        # fill everything, press "Save draft"
    python tools/publish_tt.py <episode> --at "2026-12-14 19:00"                # real scheduled post

Caption = first ``` block under "## TikTok" in publish.md. Cover = frame where the hook subtitle is complete
(same as Facebook). "AI-generated content" is always switched on. Logged in episode.json -> posts (platform tiktok).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

import human
from catalog import build_catalog
from media import ROOT, output_path
from publish_fb import cover_frame

THAI_TZ = dt.timezone(dt.timedelta(hours=7))
PROFILE = ROOT / ".ops" / "browser" / "tiktok"
SHOTS = ROOT / ".ops" / "logs" / "publish_tt"
UPLOAD = "https://www.tiktok.com/tiktokstudio/upload?lang=en"
SECTION_RE = re.compile(r"## TikTok(.*?)(?:\n## |\Z)", re.S)
BLOCK_RE = re.compile(r"```\n(.*?)\n```", re.S)
MIN_LEAD = dt.timedelta(minutes=20)   # TikTok needs >= 15 min
MAX_LEAD = dt.timedelta(days=10)      # and at most 10 days ahead


def open_browser(pw):
    PROFILE.mkdir(parents=True, exist_ok=True)
    ctx = pw.chromium.launch_persistent_context(
        str(PROFILE), channel="chrome", headless=False, locale="en-US", timezone_id="Asia/Bangkok",
        viewport={"width": 1366, "height": 860}, args=["--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_timeout(30_000)
    return ctx, page


def shot(page: Page, name: str) -> Path:
    SHOTS.mkdir(parents=True, exist_ok=True)
    path = SHOTS / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{name}.png"
    page.screenshot(path=str(path), full_page=True)
    return path


def login() -> None:
    with sync_playwright() as pw:
        ctx, page = open_browser(pw)
        page.goto("https://www.tiktok.com/login?lang=en")
        input("Log in to the channel's TikTok account in the Chrome window, open TikTok Studio "
              "(tiktok.com/tiktokstudio), then press Enter here... ")
        url = page.url
        print(f"Screenshot: {shot(page, 'login')}")
        ctx.close()
    print("Saved." if "tiktokstudio" in url else f"Not in TikTok Studio yet ({url}); run --login again.")


def read_caption(episode_dir: Path) -> str:
    text = (episode_dir / "publish.md").read_text(encoding="utf-8")
    section = SECTION_RE.search(text)
    block = BLOCK_RE.search(section.group(1)) if section else None
    if not block or "<" in block.group(1):
        sys.exit(f"No filled-in TikTok caption in {episode_dir / 'publish.md'}")
    return block.group(1).strip()


def parse_time(value: str) -> dt.datetime:
    when = dt.datetime.strptime(value, "%Y-%m-%d %H:%M").replace(tzinfo=THAI_TZ)
    if when.minute % 5:
        sys.exit("TikTok schedules in 5-minute steps")
    if not MIN_LEAD <= when - dt.datetime.now(THAI_TZ) <= MAX_LEAD:
        sys.exit("--at must be between 20 minutes and 10 days from now (Thai time)")
    return when


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def dismiss_popups(page: Page) -> None:
    for name in ("Got it", "OK"):
        btn = page.get_by_role("button", name=name, exact=True)
        if btn.count() and btn.first.is_visible():
            human.click(page, btn.first)


def set_caption(page: Page, caption: str) -> None:
    box = page.locator(".public-DraftEditor-content[contenteditable=true]").first
    human.fill(page, box, caption)  # clears the file name TikTok pre-fills
    # a trailing space closes the hashtag suggestion list; otherwise the next click picks a suggestion
    # (seen: "#เรื่องชีวิต" became "#เรื่องชีวิตไม่ง่ายของ...")
    page.keyboard.type(" ")
    human.pause(1.0, 2.0)
    dismiss_popups(page)
    check_caption(page, caption)


def check_caption(page: Page, caption: str) -> None:
    box = page.locator(".public-DraftEditor-content[contenteditable=true]").first
    if norm(box.inner_text()) != norm(caption):
        raise RuntimeError(f"caption mismatch\n  want: {norm(caption)[:120]}\n  got:  {norm(box.inner_text())[:120]}")


def set_cover(page: Page, image: Path) -> None:
    human.click(page, page.get_by_text("Edit cover", exact=True).first)
    human.read_page(2.0, 4.0)
    human.click(page, page.get_by_text("Upload cover", exact=True).first)  # tab
    human.pause(1.0, 2.0)
    upload = page.locator("input[type=file][accept*=image]")
    if upload.count():
        upload.first.set_input_files(str(image))
    else:
        human.pick_file(page, page.get_by_text("Upload cover", exact=True).last, image)
    human.read_page(3.0, 5.0)
    human.click(page, page.get_by_role("button", name="Save", exact=True).last)
    human.read_page(2.0, 4.0)


def pick_day(page: Page, when: dt.datetime) -> None:
    title = page.locator(".DatePicker__titleMonth").first.inner_text().strip()
    if title != when.strftime("%B"):
        raise RuntimeError(f"date picker shows {title}, need {when:%B} (month switch not supported yet)")
    days = page.locator("button.DatePicker__day")
    labels = [days.nth(i).inner_text().strip() for i in range(days.count())]
    start = labels.index("1")                                   # first day of the shown month
    end = labels.index("1", start + 1) if "1" in labels[start + 1:] else len(labels)
    index = start + labels[start:end].index(str(when.day))
    human.click(page, days.nth(index))


def set_schedule(page: Page, when: dt.datetime) -> None:
    human.click(page, page.locator("label").filter(has_text=re.compile(r"^\s*Schedule\s*$")).first)
    human.read_page(1.0, 2.0)
    dismiss_popups(page)
    human.click(page, page.get_by_text(re.compile(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}$")).first)
    human.pause(0.8, 1.5)
    pick_day(page, when)
    human.pause(0.8, 1.5)
    human.click(page, page.get_by_text(re.compile(r"^\d{2}:\d{2}$")).first)
    human.pause(0.8, 1.5)
    # hour and minute are two scroll columns (different parents); pick inside the right column
    columns = page.evaluate("""() => { const parents = [];
        for (const b of document.querySelectorAll('button.TimePicker__item')) {
          if (!b.getClientRects().length) continue;
          if (!parents.includes(b.parentElement)) parents.push(b.parentElement); }
        parents.forEach((p, i) => p.setAttribute('data-tt-col', i)); return parents.length; }""")
    if columns < 2:
        raise RuntimeError("time picker columns not found")
    for col, value in ((0, f"{when:%H}"), (1, f"{when:%M}")):
        option = page.locator(f"[data-tt-col='{col}'] > button.TimePicker__item").filter(
            has_text=re.compile(rf"^\s*{value}\s*$")).first
        option.scroll_into_view_if_needed()
        human.click(page, option)
        human.pause(0.5, 1.0)
    page.keyboard.press("Escape")
    human.pause(0.6, 1.2)
    want_date, want_time = f"{when:%b} {when.day}, {when.year}", f"{when:%H:%M}"
    if not page.get_by_text(want_date, exact=True).count() or not page.get_by_text(want_time, exact=True).count():
        raise RuntimeError(f"schedule fields don't show {want_date} {want_time}")


def set_ai_label(page: Page) -> None:
    show_more = page.get_by_text("Show more", exact=True)
    if show_more.count():
        human.click(page, show_more.first)
        human.read_page(1.0, 2.0)
    row = page.locator("div").filter(has=page.get_by_text("AI-generated content", exact=True)).filter(
        has=page.locator("input[role=switch]")).last
    switch = row.locator("input[role=switch]").first
    if not switch.is_checked():
        human.click(page, switch.locator("xpath=.."))
        human.pause(1.0, 2.0)
        for name in ("Turn on", "Confirm"):  # possible confirmation dialog
            btn = page.get_by_role("button", name=name, exact=True)
            if btn.count() and btn.first.is_visible():
                human.click(page, btn.first)
    if not switch.is_checked():
        raise RuntimeError("AI-generated content switch did not turn on")


def wait_ready(page: Page, timeout_s: int = 900) -> None:
    """Wait until the upload finished (Post button enabled)."""
    post = page.locator("button[data-e2e=post_video_button]")
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if post.count() and post.first.is_enabled() and post.first.get_attribute("aria-disabled") != "true":
            return
        time.sleep(3)
    raise RuntimeError("upload did not finish in time")


def upload(video: Path, caption: str, cover: Path | None, when: dt.datetime, mode: str) -> str | None:
    with sync_playwright() as pw:
        ctx, page = open_browser(pw)
        try:
            page.goto(UPLOAD)
            human.read_page(4.0, 7.0)
            if "login" in page.url:
                sys.exit("Not logged in - run: python tools/publish_tt.py --login")
            human.pick_file(page, page.locator("button[data-e2e=select_video_button]"), video)
            page.locator(".public-DraftEditor-content").first.wait_for(timeout=120_000)
            human.read_page(3.0, 5.0)
            dismiss_popups(page)
            set_caption(page, caption)
            if cover:
                set_cover(page, cover)
            set_schedule(page, when)
            set_ai_label(page)
            wait_ready(page)
            check_caption(page, caption)  # again: later clicks must not have changed it
            print(f"Screenshot: {shot(page, 'ready')}")
            if mode == "rehearse":
                input("Rehearsal - nothing posted. Look at the Chrome window, then press Enter to close... ")
                return None
            if mode == "draft":
                human.click(page, page.locator("button[data-e2e=save_draft_button]"), before=(0.8, 1.6))
                human.read_page(4.0, 7.0)
                print(f"DRAFT saved in TikTok Studio -> Posts -> Drafts (schedule {when:%Y-%m-%d %H:%M} filled). "
                      f"Check it, then delete it. {shot(page, 'draft')}")
                return None
            human.click(page, page.locator("button[data-e2e=post_video_button]"), before=(0.8, 1.6))
            for name in ("Schedule", "Post now", "Confirm"):  # possible confirmation dialog
                human.pause(1.5, 2.5)
                btn = page.get_by_role("dialog").get_by_role("button", name=name, exact=True)
                if btn.count() and btn.first.is_visible():
                    human.click(page, btn.first)
            page.wait_for_url(re.compile(r"tiktokstudio/(content|manage)"), timeout=120_000)
            human.read_page(3.0, 5.0)
            print(f"Screenshot: {shot(page, 'done')}")
            return page.url
        except Exception:
            print(f"FAILED - screenshot: {shot(page, 'error')}", file=sys.stderr)
            raise
        finally:
            ctx.close()


def log_post(episode_dir: Path, when: dt.datetime) -> None:
    path = episode_dir / "episode.json"
    episode = json.loads(path.read_text(encoding="utf-8"))
    post = {"platform": "tiktok", "date": when.strftime("%Y-%m-%d"), "time": when.strftime("%H:%M"),
            "url": "", "source": "publish_tt", "views": 0, "likes": 0, "saves": 0}
    episode["posts"] = [*episode.get("posts", []), post]
    path.write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int | None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("episode_dir", type=Path, nargs="?")
    parser.add_argument("--login", action="store_true")
    parser.add_argument("--at", help='schedule, Thai time "YYYY-MM-DD HH:MM" (5-min steps, 20 min - 10 days ahead)')
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--rehearse", action="store_true")
    parser.add_argument("--draft", action="store_true", help="fill everything and press Save draft (test); not logged")
    parser.add_argument("--no-cover", action="store_true")
    parser.add_argument("--mode", choices=["image", "video"])
    parser.add_argument("--video", type=Path, help="exact mp4 to post (overrides --mode)")
    args = parser.parse_args()
    if args.login:
        return login()
    if not args.episode_dir or not args.at:
        parser.error("need <episode> and --at")

    episode_dir = args.episode_dir.resolve()
    series = episode_dir.parent.parent.name
    video = args.video.resolve() if args.video else output_path(episode_dir, args.mode)
    if not video.is_file():
        sys.exit(f"Rendered video not found: {video}")
    episode = json.loads((episode_dir / "episode.json").read_text(encoding="utf-8"))
    if any(p.get("platform") == "tiktok" for p in episode.get("posts", [])):
        sys.exit("This episode already has a TikTok post in episode.json - refusing to post twice")
    caption = read_caption(episode_dir)
    when = parse_time(args.at)
    print(f"Episode: {episode_dir.name}\nVideo:   {video.name} ({video.stat().st_size / 1e6:.1f} MB)\n"
          f"When:    {when:%Y-%m-%d %H:%M} Thai time\nCaption:\n{caption}\n")
    if args.dry_run:
        print("Dry run - browser not opened.")
        return None

    cover = None if args.no_cover else cover_frame(episode_dir, video)
    mode = "rehearse" if args.rehearse else "draft" if args.draft else "post"
    url = upload(video, caption, cover, when, mode)
    if mode != "post":
        return None
    log_post(episode_dir, when)
    build_catalog(series)
    print(f"Done: scheduled on TikTok for {when:%Y-%m-%d %H:%M} ({url})")
    return None


if __name__ == "__main__":
    sys.exit(main())
