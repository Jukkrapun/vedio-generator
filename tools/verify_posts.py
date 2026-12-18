"""Check that scheduled posts really went live (user, 2026-12-12) and fill in missing links.

Run by the ops worker every 30 minutes as job "verify_posts" (misc lane, so it never shares a Chrome profile with a
publish job). For every post logged by publish_yt/publish_fb/publish_tt whose slot time passed >= 20 minutes ago
(and at most 3 days ago) and that isn't verified yet:
    YouTube  - oEmbed on the Shorts link (200 = public)
    Facebook - Graph API: published flag (+ permalink)
    TikTok   - TikTok Studio content list (off-screen Chrome): row with the same caption + time -> video link
Found -> post gets "verified": "live" (+ "url"). Still not found 6 hours after the slot -> "verified": "missing" and
a Telegram alert. Logs one line per post.

    python tools/verify_posts.py [--dry-run]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

from media import ROOT

THAI_TZ = dt.timezone(dt.timedelta(hours=7))
SOURCES = {"publish_yt": "youtube", "publish_fb": "facebook", "publish_tt": "tiktok"}
GRACE = dt.timedelta(minutes=20)
GIVE_UP = dt.timedelta(hours=6)
MAX_AGE = dt.timedelta(days=3)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def pending_posts(now: dt.datetime):
    for path in sorted((ROOT / "content").glob("*/episodes/*/episode.json")):
        if path.parts[-4].startswith("poc"):
            continue
        episode = json.loads(path.read_text(encoding="utf-8"))
        for i, post in enumerate(episode.get("posts", [])):
            if post.get("platform") == "facebook" and post.get("video_id"):
                post.setdefault("source", "publish_fb")  # older publish_fb posts were logged without "source"
            if post.get("source") not in SOURCES or post.get("verified") in ("live", "missing"):
                continue
            when = dt.datetime.strptime(f"{post['date']} {post['time']}", "%Y-%m-%d %H:%M").replace(tzinfo=THAI_TZ)
            if when + GRACE <= now <= when + MAX_AGE:
                yield path, i, post, when


def youtube_live(post: dict) -> bool:
    match = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{6,})", post.get("url", ""))
    if not match:
        return False
    url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={match.group(1)}")
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            return resp.status == 200
    except urllib.error.HTTPError:
        return False  # 401 private / 404 gone


def facebook_live(post: dict) -> bool:
    video_id = post.get("video_id")
    token = os.environ.get("FB_PAGE_TOKEN")
    if not video_id or not token:
        return False
    url = f"https://graph.facebook.com/v21.0/{video_id}?fields=published,permalink_url&access_token={token}"
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError:
        return False
    if data.get("published") and data.get("permalink_url"):
        link = data["permalink_url"]
        post["url"] = link if link.startswith("http") else "https://www.facebook.com" + link
    return bool(data.get("published"))


def tiktok_rows(max_rows: int = 0) -> list[tuple[str, str]]:
    """(video link, row text) for the newest posts in TikTok Studio -> Content.
    max_rows > 0 scrolls the list (it lazy-loads ~10 rows at a time) until that many rows or the end."""
    from playwright.sync_api import sync_playwright
    import human
    from publish_tt import PROFILE
    with sync_playwright() as pw:
        ctx, page = human.launch(pw, PROFILE)
        try:
            page.goto("https://www.tiktok.com/tiktokstudio/content?lang=en")
            page.locator("a[href*='/video/']").first.wait_for(timeout=60_000)
            human.read_page(2.0, 4.0)
            grab = lambda: page.evaluate(r"""() => [...document.querySelectorAll('a[href*="/video/"]')].map(a => {
                let row = a; for (let i = 0; i < 8 && row.parentElement; i++) row = row.parentElement;
                return [a.href, (row.innerText || '').replace(/\s+/g, ' ')]; })""")
            rows: dict[str, str] = {}
            for link, text in grab():
                rows.setdefault(link, text)
            still = 0
            # the list is virtualised (rows leave the DOM when scrolled past): scroll in small steps and keep
            # every row seen on the way
            while max_rows and len(rows) < max_rows and still < 5:
                page.evaluate("""() => { for (const el of document.querySelectorAll('*'))
                        if (el.scrollHeight > el.clientHeight + 50 && /(auto|scroll)/.test(getComputedStyle(el).overflowY))
                            el.scrollTop += 700; }""")
                page.mouse.wheel(0, 700)
                human.read_page(1.0, 2.0)
                before = len(rows)
                for link, text in grab():
                    rows.setdefault(link, text)
                still = still + 1 if len(rows) == before else 0
            return list(rows.items())
        finally:
            ctx.close()


def tiktok_match(post: dict, when: dt.datetime, caption: str, rows: list[tuple[str, str]]) -> bool:
    hour12 = when.hour % 12 or 12
    stamp = f"{when:%b} {when.day}, {hour12}:{when:%M} {'AM' if when.hour < 12 else 'PM'}"
    start = norm(caption)[:25]
    for link, text in rows:
        if stamp in text and start in norm(text):
            post["url"] = link.split("?")[0]
            return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="check and print, write nothing, send nothing")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    now = dt.datetime.now(THAI_TZ)
    todo = list(pending_posts(now))
    if not todo:
        print("nothing to verify")
        return
    rows = None
    changed: dict[Path, dict] = {}
    missing = []
    for path, i, post, when in todo:
        platform = SOURCES[post["source"]]
        episode = changed.get(path) or json.loads(path.read_text(encoding="utf-8"))
        post = episode["posts"][i]
        post.setdefault("source", "publish_fb" if platform == "facebook" else post.get("source"))
        if platform == "youtube":
            live = youtube_live(post)
        elif platform == "facebook":
            live = facebook_live(post)
        else:
            if rows is None:
                try:
                    rows = tiktok_rows()
                except Exception as exc:
                    print(f"tiktok: could not read TikTok Studio ({exc.__class__.__name__}) - retry next run")
                    rows = []
            from publish_tt import read_caption
            live = tiktok_match(post, when, read_caption(path.parent), rows) if rows else False
            if not rows:
                print(f"{path.parent.name} tiktok {post['time']}: skipped (no TikTok data)")
                continue
        label = f"{path.parent.parent.parent.name}/{path.parent.name} {platform} {post['date']} {post['time']}"
        post["checked_at"] = now.isoformat(timespec="minutes")
        if live:
            post["verified"] = "live"
            print(f"LIVE    {label} {post.get('url', '')}")
        elif now > when + GIVE_UP:
            post["verified"] = "missing"
            missing.append(label)
            print(f"MISSING {label}")
        else:
            print(f"waiting {label} (not live yet)")
        changed[path] = episode
    if args.dry_run:
        print("dry run - nothing written")
        return
    for path, episode in changed.items():
        path.write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if changed:
        from catalog import build_catalog
        for series in {p.parents[2].name for p in changed}:
            build_catalog(series)
    if missing:
        from notify import notify
        notify("⚠️ โพสต์ที่ตั้งเวลาไว้ไม่ขึ้น (เลยเวลามา 6 ชม.):\n" + "\n".join(missing) + "\nเช็กในแอปของแพลตฟอร์มนั้น แล้วลงใหม่ถ้าจำเป็น")


if __name__ == "__main__":
    main()
