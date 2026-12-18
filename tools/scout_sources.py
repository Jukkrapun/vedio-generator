"""Content Scout - step 1: collect raw material for new ideas + sync post stats (user, 2026-12-12).

    python tools/scout_sources.py [--only google,x,pantip,tiktok_cc,calendar,facebook,tiktok,youtube] [--no-stats]

Writes .ops/scout/raw/<YYYY-MM-DD>.json:
    trends   - Google Trends TH (RSS), X trending TH (trends24), TikTok Creative Center hashtags TH (off-screen Chrome)
    pantip   - newest topics of the tags that match our series
    calendar - Thai dates/seasons in the next 14 days
    audience - our own posts: stats + newest comments (Facebook Graph, TikTok Studio, YouTube Data API if
               YOUTUBE_API_KEY is set)
Stats are also written into episode.json -> posts (views / likes / comments + stats_at) unless --no-stats.
Each source fails on its own (logged in "errors"); the rest still runs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass
from dotenv import load_dotenv

from media import ROOT

THAI_TZ = dt.timezone(dt.timedelta(hours=7))
OUT = ROOT / ".ops" / "scout" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0 Safari/537.36", "Accept-Language": "th,en;q=0.8"}
PANTIP_TAGS = ["มนุษย์เงินเดือน", "ปัญหาชีวิต", "ครอบครัว", "ปัญหาความรัก", "แฟน", "อกหัก", "เพื่อนร่วมงาน",
               "ลาออก", "ความเหงา", "ชีวิตวัยทำงาน", "หอพัก", "คนโสด"]
STATS_DAYS = 14  # refresh stats of posts from the last 2 weeks


def get(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def get_json(url: str) -> dict:
    return json.loads(get(url))


# ---- trends -------------------------------------------------------------------------------------------------
def google_trends() -> list[dict]:
    body = get("https://trends.google.com/trending/rss?geo=TH")
    items = []
    for block in re.findall(r"<item>(.*?)</item>", body, re.S):
        title = re.search(r"<title>(.*?)</title>", block, re.S)
        traffic = re.search(r"<ht:approx_traffic>(.*?)</ht:approx_traffic>", block)
        news = re.findall(r"<ht:news_item_title>(.*?)</ht:news_item_title>", block)
        if title:
            items.append({"term": html.unescape(title.group(1)).strip(), "traffic": traffic.group(1) if traffic else "",
                          "news": [html.unescape(n) for n in news[:2]]})
    return items


def x_trends() -> list[str]:
    body = get("https://trends24.in/thailand/")
    first = body.split('class=trend-card__list', 2)
    block = first[1] if len(first) > 1 else body
    return [html.unescape(t) for t in re.findall(r"class=trend-link[^>]*>([^<]+)<", block)][:30]


def tiktok_cc() -> list[dict]:
    """Popular hashtags in Thailand from TikTok Creative Center (JS page -> off-screen Chrome, TikTok profile)."""
    from playwright.sync_api import sync_playwright
    import human
    from publish_tt import PROFILE
    with sync_playwright() as pw:
        ctx, page = human.launch(pw, PROFILE)
        try:
            page.goto("https://ads.tiktok.com/business/creativecenter/inspiration/popular/hashtag/pc/en?region=TH&period=7")
            page.get_by_text(re.compile(r"^#\s?\S+")).first.wait_for(timeout=60_000)
            human.read_page(2.0, 4.0)
            rows = page.evaluate(r"""() => [...document.querySelectorAll('*')]
                .filter(e => e.children.length === 0 && /^#\s?\S+/.test((e.innerText || '').trim()))
                .map(e => { let r = e; for (let i = 0; i < 5 && r.parentElement; i++) r = r.parentElement;
                            return [(e.innerText || '').trim(), (r.innerText || '').replace(/\s+/g, ' ').slice(0, 120)]; })""")
        finally:
            ctx.close()
    seen, out = set(), []
    for tag, context in rows:
        tag = tag.replace(" ", "")
        if tag not in seen:
            seen.add(tag)
            out.append({"hashtag": tag, "context": context})
    return out[:30]


# ---- pantip -------------------------------------------------------------------------------------------------
PANTIP_RX = re.compile(r'<h2><a href="(https://pantip\.com/topic/\d+)"[^>]*>(?:<i[^>]*></i>)?([^<]+)</a>')


def pantip() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for tag in PANTIP_TAGS:
        try:
            body = get("https://pantip.com/tag/" + urllib.parse.quote(tag))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                continue
            raise
        topics = [{"title": html.unescape(t).strip(), "url": u} for u, t in PANTIP_RX.findall(body)]
        if topics:
            out[tag] = topics[:25]
    return out


# ---- calendar -----------------------------------------------------------------------------------------------
FIXED = {(1, 1): "ปีใหม่", (1, 16): "วันครู", (2, 14): "วาเลนไทน์", (4, 13): "สงกรานต์", (4, 14): "สงกรานต์ (วันครอบครัว)",
         (8, 12): "วันแม่", (10, 31): "ฮาโลวีน", (11, 11): "11.11 ช้อปปิ้ง", (12, 5): "วันพ่อ", (12, 12): "12.12 ช้อปปิ้ง",
         (12, 24): "คริสต์มาสอีฟ", (12, 25): "คริสต์มาส", (12, 31): "สิ้นปี / เคานต์ดาวน์"}
SEASONS = {12: "หน้าหนาว · สิ้นปี สรุปปี ตั้งเป้าปีใหม่", 1: "หน้าหนาว · ต้นปี เป้าหมายใหม่ โบนัส", 2: "หน้าหนาว · วาเลนไทน์",
           3: "หน้าร้อน · ปิดเทอม สอบ", 4: "หน้าร้อน · สงกรานต์ กลับบ้าน", 5: "เปิดเทอม · เข้าหน้าฝน", 6: "หน้าฝน",
           7: "หน้าฝน · กลางปี", 8: "หน้าฝน · วันแม่", 9: "หน้าฝน · ปลายไตรมาส", 10: "ปลายฝน · ออกพรรษา สอบ",
           11: "ต้นหนาว · ลอยกระทง"}


def calendar(today: dt.date) -> dict:
    upcoming = []
    for i in range(15):
        d = today + dt.timedelta(days=i)
        if (d.month, d.day) in FIXED:
            upcoming.append({"date": d.isoformat(), "event": FIXED[(d.month, d.day)]})
        if d.day == 25:
            upcoming.append({"date": d.isoformat(), "event": "เงินเดือนออก (25)"})
        if (d + dt.timedelta(days=1)).day == 1:
            upcoming.append({"date": d.isoformat(), "event": "สิ้นเดือน / เงินเดือนออกบางที่"})
        if d.weekday() == 6:
            upcoming.append({"date": d.isoformat(), "event": "คืนวันอาทิตย์ (Sunday scaries)"})
    return {"today": today.isoformat(), "season": SEASONS.get(today.month, ""), "upcoming": upcoming}


# ---- our audience: stats + comments -------------------------------------------------------------------------
def recent_posts(platform: str, today: dt.date):
    for path in sorted((ROOT / "content").glob("*/episodes/*/episode.json")):
        episode = json.loads(path.read_text(encoding="utf-8"))
        for i, post in enumerate(episode.get("posts", [])):
            try:
                day = dt.date.fromisoformat(post.get("date", ""))
            except ValueError:
                continue
            if post.get("platform") == platform and today - dt.timedelta(days=STATS_DAYS) <= day <= today:
                yield path, i, post


def num(text: str) -> int:
    text = text.strip().upper().replace(",", "")
    mult = 1_000 if text.endswith("K") else 1_000_000 if text.endswith("M") else 1
    try:
        return int(float(text.rstrip("KM")) * mult)
    except ValueError:
        return 0


def facebook(today: dt.date, updates: list) -> list[dict]:
    token = os.environ.get("FB_PAGE_TOKEN")
    if not token:
        raise RuntimeError("FB_PAGE_TOKEN missing")
    out = []
    for path, i, post in recent_posts("facebook", today):
        vid = post.get("video_id")
        if not vid:
            continue
        data = get_json(f"https://graph.facebook.com/v21.0/{vid}?fields=views,likes.summary(true).limit(0),"
                        f"comments.summary(true).limit(20){{message,created_time}}&access_token={token}")
        stats = {"views": data.get("views", 0), "likes": data.get("likes", {}).get("summary", {}).get("total_count", 0),
                 "comments": data.get("comments", {}).get("summary", {}).get("total_count", 0)}
        updates.append((path, i, stats))
        out.append({"episode": f"{path.parts[-4]}/{path.parts[-2]}", "date": post["date"], **stats,
                    "comment_texts": [c.get("message", "") for c in data.get("comments", {}).get("data", []) if c.get("message")]})
    return out


def tiktok(today: dt.date, updates: list) -> list[dict]:
    """Stats from TikTok Studio -> Content (views, likes, comments per row), matched to posts by their link."""
    from verify_posts import tiktok_rows
    # scroll far enough to cover every post of the stats window (~3 posts/day), not just the first ~10 rows
    rows = tiktok_rows(max_rows=STATS_DAYS * 4)
    by_id = {}
    for link, text in rows:
        m = re.search(r"/video/(\d+)", link)
        nums = re.findall(r"(?:Everyone|Friends|Only you|Followers)\s+([\d.,]+[KM]?)\s+([\d.,]+[KM]?)\s+([\d.,]+[KM]?)", text)
        if m and nums:
            by_id[m.group(1)] = {"views": num(nums[0][0]), "likes": num(nums[0][1]), "comments": num(nums[0][2]), "row": text[:200]}
    out = []
    for path, i, post in recent_posts("tiktok", today):
        m = re.search(r"/video/(\d+)", post.get("url", ""))
        if m and m.group(1) in by_id:
            stats = {k: by_id[m.group(1)][k] for k in ("views", "likes", "comments")}
            updates.append((path, i, stats))
            out.append({"episode": f"{path.parts[-4]}/{path.parts[-2]}", "date": post["date"], **stats})
    # rows without a logged post (posted by hand) still tell what works
    known = {o.get("episode") for o in out}
    out += [{"untracked_row": v["row"], **{k: v[k] for k in ("views", "likes", "comments")}} for v in by_id.values()][:20] if not known else []
    return out


def youtube(today: dt.date, updates: list) -> dict:
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return {"skipped": "YOUTUBE_API_KEY not set"}
    posts = [(path, i, post, m.group(1)) for path, i, post in recent_posts("youtube", today)
             if (m := re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{6,})", post.get("url", "")))]
    stats_out, comments = [], []
    for start in range(0, len(posts), 50):
        chunk = posts[start:start + 50]
        data = get_json("https://www.googleapis.com/youtube/v3/videos?part=statistics&id="
                        + ",".join(p[3] for p in chunk) + f"&key={key}")
        stats = {item["id"]: item.get("statistics", {}) for item in data.get("items", [])}
        for path, i, post, vid in chunk:
            s = stats.get(vid)
            if s:
                row = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0))}
                updates.append((path, i, row))
                stats_out.append({"episode": f"{path.parts[-4]}/{path.parts[-2]}", "date": post["date"], **row})
                if row["comments"]:
                    try:
                        c = get_json(f"https://www.googleapis.com/youtube/v3/commentThreads?part=snippet&maxResults=20&videoId={vid}&key={key}")
                        comments += [{"episode": stats_out[-1]["episode"],
                                      "text": it["snippet"]["topLevelComment"]["snippet"]["textOriginal"]} for it in c.get("items", [])]
                    except urllib.error.HTTPError:
                        pass
    trending = get_json(f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics&chart=mostPopular&regionCode=TH&maxResults=25&key={key}")
    return {"stats": stats_out, "comments": comments,
            "trending_th": [{"title": it["snippet"]["title"], "channel": it["snippet"]["channelTitle"],
                             "views": int(it.get("statistics", {}).get("viewCount", 0))} for it in trending.get("items", [])]}


def studio(updates: list) -> list[dict]:
    from studio_stats import collect
    found = collect(14)
    updates += found
    return [{"episode": f"{p.parts[-4]}/{p.parts[-2]}", **stats} for p, _, stats in found]


def write_stats(updates: list) -> int:
    by_path: dict[Path, dict] = {}
    stamp = dt.datetime.now(THAI_TZ).isoformat(timespec="minutes")
    for path, i, stats in updates:
        episode = by_path.get(path) or json.loads(path.read_text(encoding="utf-8"))
        episode["posts"][i].update(stats, stats_at=stamp)
        by_path[path] = episode
    for path, episode in by_path.items():
        path.write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if by_path:
        from catalog import build_catalog
        for series in {p.parts[-4] for p in by_path}:
            build_catalog(series)
    return len(updates)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="comma list of sources")
    parser.add_argument("--no-stats", action="store_true", help="collect but don't write stats into episode.json")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    today = dt.datetime.now(THAI_TZ).date()
    wanted = set(args.only.split(",")) if args.only else None
    raw: dict = {"collected_at": dt.datetime.now(THAI_TZ).isoformat(timespec="minutes"), "errors": {}}
    updates: list = []
    jobs = {"google": lambda: raw.setdefault("trends", {}).__setitem__("google", google_trends()),
            "x": lambda: raw.setdefault("trends", {}).__setitem__("x", x_trends()),
            "tiktok_cc": lambda: raw.setdefault("trends", {}).__setitem__("tiktok_cc", tiktok_cc()),
            "pantip": lambda: raw.__setitem__("pantip", pantip()),
            "calendar": lambda: raw.__setitem__("calendar", calendar(today)),
            "facebook": lambda: raw.setdefault("audience", {}).__setitem__("facebook", facebook(today, updates)),
            "tiktok": lambda: raw.setdefault("audience", {}).__setitem__("tiktok", tiktok(today, updates)),
            "youtube": lambda: raw.setdefault("audience", {}).__setitem__("youtube", youtube(today, updates)),
            # retention from the Studio pages (user, 2026-12-18): stayed % / avg + full watch
            "studio": lambda: raw.setdefault("audience", {}).__setitem__("retention", studio(updates))}
    for name, run in jobs.items():
        if wanted and name not in wanted:
            continue
        try:
            run()
            print(f"ok      {name}")
        except Exception as exc:
            raw["errors"][name] = f"{exc.__class__.__name__}: {exc}"[:300]
            print(f"FAILED  {name}: {raw['errors'][name]}")
    if updates and not args.no_stats:
        print(f"stats written for {write_stats(updates)} posts")
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{today.isoformat()}.json"
    if out.exists() and wanted:  # partial run: merge into today's file
        old = json.loads(out.read_text(encoding="utf-8"))
        for k, v in raw.items():
            old[k] = {**old.get(k, {}), **v} if isinstance(v, dict) and isinstance(old.get(k), dict) else v
        raw = old
    out.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"raw -> {out}")


if __name__ == "__main__":
    sys.exit(main())
