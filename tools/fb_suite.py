"""Meta Business Suite helper (Playwright, human-paced): turn on the "AI info" label of a Reel after
publish_fb.py has uploaded/scheduled it - the Graph API can't set that label.

    python tools/fb_suite.py --login              # one-time: log in to Facebook by hand (profile .ops/browser/facebook)

Stopgap like publish_yt.py: browser automation of Meta's UI is against their terms; use only until an API exists.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from media import ROOT

PROFILE = ROOT / ".ops" / "browser" / "facebook"
SHOTS = ROOT / ".ops" / "logs" / "fb_suite"
SUITE = "https://business.facebook.com/latest/content_calendar"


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
        page.goto("https://business.facebook.com/latest/")
        input("Log in to Facebook (the account that manages the page) in the Chrome window, open Meta Business Suite "
              "for the page, then press Enter here... ")
        url = page.url
        print(f"Screenshot: {shot(page, 'login')}")
        ctx.close()
    print("Saved." if "business.facebook.com" in url and "login" not in url else f"Not in Business Suite yet ({url}); run --login again.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--login", action="store_true")
    args = parser.parse_args()
    if args.login:
        return login()
    parser.print_help()


if __name__ == "__main__":
    sys.exit(main())
