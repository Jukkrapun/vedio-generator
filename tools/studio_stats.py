"""Retention stats from YouTube Studio + TikTok Studio into episode.json -> posts (user, 2026-12-18).

    python tools/studio_stats.py [--days 14] [--dry-run]

The APIs we have give views/likes only. What tells us if a clip works is retention, so this reads each
post's analytics page (off-screen Chrome, logged-in profiles of publish_yt.py / publish_tt.py):
    YouTube Shorts: "stayed" = % Stayed to watch (vs swiped away)
    TikTok:         "avg_watch" (s), "full_watch" (%), "shares", "saves"
Posts 1-<days> days old are refreshed (sets "retention_at"). Also run by scout_sources.py (source "studio").
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from media import ROOT  # noqa: E402

THAI = dt.timezone(dt.timedelta(hours=7))


def todo(days: int):
    today = dt.datetime.now(THAI).date()
    for path in sorted(ROOT.glob("content/*/episodes/*/episode.json")):
        if path.parts[-4].startswith("poc"):
            continue
        episode = json.loads(path.read_text(encoding="utf-8"))
        for i, post in enumerate(episode.get("posts") or []):
            try:
                age = (today - dt.date.fromisoformat(post["date"])).days
            except (KeyError, ValueError):
                continue
            if not 1 <= age <= days:
                continue
            url = post.get("url") or ""
            if post["platform"] == "youtube" and (m := re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{6,})", url)):
                yield "yt", path, i, m.group(1)
            elif post["platform"] == "tiktok" and (m := re.search(r"/video/(\d+)", url)):
                yield "tt", path, i, m.group(1)


def settle(page, min_len: int = 400) -> str:
    """Wait until the page text stops changing (Studio pages fill in over several seconds)."""
    prev, same = "", 0
    for _ in range(25):
        page.wait_for_timeout(1000)
        text = page.evaluate("document.body.innerText")
        same = same + 1 if text == prev and len(text) > min_len else 0
        prev = text
        if same >= 3:
            break
    return prev


def num(s: str) -> int:
    s = s.replace(",", "")
    mult = 1000 if s.endswith("K") else 1_000_000 if s.endswith("M") else 1
    return int(float(s.rstrip("KM")) * mult)


def parse_yt(text: str) -> dict:
    m = re.search(r"([\d.]+)%\s*\n\s*Stayed to watch", text)
    return {"stayed": float(m.group(1))} if m else {}


def parse_tt(text: str) -> dict:
    out = {}
    if m := re.search(r"Average watch time\s*\n\s*([\d.]+)s", text):
        out["avg_watch"] = float(m.group(1))
    if m := re.search(r"Watched full video\s*\n\s*([\d.]+)%", text):
        out["full_watch"] = float(m.group(1))
    # header row after "Posted on": views, likes, comments, shares, saves
    if m := re.search(r"Posted on [\d/]+\s*\n" + r"\s*([\d.,]+[KM]?)\s*\n" * 5, text):
        out["shares"], out["saves"] = num(m.group(4)), num(m.group(5))
    return out


def collect(days: int = 14) -> list[tuple[Path, int, dict]]:
    from playwright.sync_api import sync_playwright
    import human
    jobs = list(todo(days))
    updates = []
    with sync_playwright() as pw:
        for kind in ("yt", "tt"):
            mine = [j for j in jobs if j[0] == kind]
            if not mine:
                continue
            if kind == "yt":
                from publish_yt import PROFILE
            else:
                from publish_tt import PROFILE
            ctx, page = human.launch(pw, PROFILE)
            try:
                for _, path, i, vid in mine:
                    url = (f"https://studio.youtube.com/video/{vid}/analytics/tab-overview/period-default"
                           if kind == "yt" else f"https://www.tiktok.com/tiktokstudio/analytics/{vid}?lang=en")
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=60_000)
                        stats = (parse_yt if kind == "yt" else parse_tt)(settle(page))
                    except Exception as exc:
                        print(f"FAILED  {kind} {vid}: {exc.__class__.__name__}: {str(exc)[:120]}")
                        continue
                    print(f"{kind} {path.parts[-2][:40]:40} {stats}")
                    if stats:
                        updates.append((path, i, stats))
                    human.pause(1.0, 2.5)
            finally:
                ctx.close()
    return updates


def write(updates: list) -> int:
    stamp = dt.datetime.now(THAI).isoformat(timespec="minutes")
    by_path: dict[Path, dict] = {}
    for path, i, stats in updates:
        episode = by_path.get(path) or json.loads(path.read_text(encoding="utf-8"))
        episode["posts"][i].update(stats, retention_at=stamp)
        by_path[path] = episode
    for path, episode in by_path.items():
        path.write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(updates)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    updates = collect(args.days)
    if not args.dry_run:
        print(f"retention written for {write(updates)} posts")


if __name__ == "__main__":
    main()
