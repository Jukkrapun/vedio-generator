"""Upload an episode to TikTok through TikTok Studio with human-paced Playwright (phase 3, POC).

Stopgap until a TikTok Content Posting API audit passes; browser automation is against TikTok's terms.
Persistent Chrome profile in .ops/browser/tiktok (log in once with --login; no password is stored).

    python tools/publish_tt.py --login        # one-time: log in by hand
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from media import ROOT

PROFILE = ROOT / ".ops" / "browser" / "tiktok"
SHOTS = ROOT / ".ops" / "logs" / "publish_tt"
UPLOAD = "https://www.tiktok.com/tiktokstudio/upload?lang=en"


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--login", action="store_true")
    args = parser.parse_args()
    if args.login:
        return login()
    parser.print_help()


if __name__ == "__main__":
    sys.exit(main())
