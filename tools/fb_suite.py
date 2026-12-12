"""Meta Business Suite helper (Playwright, human-paced): turn on the "AI info" label of a Reel after
publish_fb.py has uploaded/scheduled it - the Graph API can't set that label.

    python tools/fb_suite.py --login              # one-time: log in to Facebook by hand (profile .ops/browser/facebook)
    python tools/fb_suite.py --label "2026-12-15 20:00" --episode <dir> [--check]   # AI label on that scheduled Reel

Stopgap like publish_yt.py: browser automation of Meta's UI is against their terms; use only until an API exists.
"""
from __future__ import annotations

import argparse
import re
import time
import datetime as dt
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

import human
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


# ---- AI label on a scheduled Reel ------------------------------------------------------------------------
# Route (user, 2026-12-12): facebook.com/professional_dashboard/content_calendar -> week view -> click the
# post's time tile -> "แก้ไข" -> switch "เพิ่มป้าย AI" -> "บันทึก". facebook.com ignores ?locale, so the UI is
# Thai for this account; English labels are accepted too. The profile must be switched to the Page.
CALENDAR = "https://www.facebook.com/professional_dashboard/content_calendar/"
TH_MONTHS = ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม", "สิงหาคม",
             "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"]
NEXT_WEEK = "[aria-label='ถัดไป'], [aria-label='Next']"
AI_SWITCH = re.compile(r"^(เพิ่มป้าย AI|Add AI label)")
EDIT = re.compile(r"^(แก้ไข|Edit)$")
SAVE = re.compile(r"^(บันทึก|Save)$")
TILE_WAIT_MIN = 15  # a freshly scheduled Reel can take a few minutes to show up in the calendar


def date_texts(when: dt.datetime) -> list[str]:
    hour12 = when.hour % 12 or 12
    return [f"{when.day} {TH_MONTHS[when.month - 1]} เวลา {when:%H:%M}",
            f"{when:%B} {when.day} at {hour12}:{when:%M} {'AM' if when.hour < 12 else 'PM'}"]


def open_post(page: Page, when: dt.datetime, caption_start: str):
    """Open the calendar on the post's week, click tiles with its time until the popup shows its date + caption."""
    page.goto(CALENDAR)
    human.read_page(4.0, 7.0)
    if page.get_by_text(re.compile("เปลี่ยนไปใช้เพจ|Switch to Page")).count():
        raise RuntimeError("Facebook profile is not switched to the Page - run fb_suite.py --login and switch")
    today = dt.date.today()
    week_start = today - dt.timedelta(days=(today.weekday() + 1) % 7)  # calendar weeks start on Sunday
    for _ in range((when.date() - week_start).days // 7):
        human.click(page, page.locator(NEXT_WEEK).first)
        human.read_page(2.0, 4.0)
    tiles = page.locator("[role=main] [role=button]").filter(has_text=re.compile(rf"^\s*{when:%H:%M}\s*$"))
    wanted = date_texts(when)
    for i in range(tiles.count()):
        human.click(page, tiles.nth(i))
        human.read_page(1.5, 3.0)
        dialog = page.locator("[role=dialog]").last
        text = re.sub(r"\s+", " ", dialog.inner_text())
        if any(w in text for w in wanted) and caption_start[:20] in text:
            return dialog
        page.keyboard.press("Escape")
        human.pause(0.8, 1.5)
    return None


def save_button(editor):
    """The editor's wide footer "บันทึก" - NOT the bookmark icon ("บันทึก" = save post) next to the preview."""
    buttons = editor.get_by_role("button", name=SAVE)
    for i in range(buttons.count()):
        box = buttons.nth(i).bounding_box()
        if box and box["width"] > 200:
            return buttons.nth(i)
    raise RuntimeError("editor save button not found")


def ai_label(when: dt.datetime, caption: str, check_only: bool = False) -> bool:
    """Turn on "เพิ่มป้าย AI" for the Reel scheduled at `when`. Returns True when the label is on afterwards."""
    caption_start = re.sub(r"\s+", " ", caption).strip()
    with sync_playwright() as pw:
        ctx, page = open_browser(pw)
        try:
            deadline = time.time() + TILE_WAIT_MIN * 60
            dialog = open_post(page, when, caption_start)
            while dialog is None and time.time() < deadline:
                print("post not in the calendar yet - waiting 60s")
                time.sleep(60)
                dialog = open_post(page, when, caption_start)
            if dialog is None:
                raise RuntimeError(f"no scheduled post at {when:%Y-%m-%d %H:%M} with caption '{caption_start[:30]}…'")
            human.click(page, dialog.get_by_role("button", name=EDIT).first)
            human.read_page(2.5, 4.5)
            editor = page.locator("[role=dialog]").last
            switch = editor.get_by_role("switch", name=AI_SWITCH).first
            human.scroll_into_view(page, switch)
            if switch.get_attribute("aria-checked") == "true":
                print("AI label already on")
                return True
            if check_only:
                print(f"CHECK: found the post and the AI switch (off) - not changed. {shot(page, 'check')}")
                return False
            human.click(page, switch)
            if switch.get_attribute("aria-checked") != "true":
                raise RuntimeError("AI switch did not turn on")
            human.click(page, save_button(editor), before=(0.8, 1.6))
            # wait until Facebook finishes "กำลังบันทึก" and closes the editor - leaving earlier can abort the save
            page.get_by_text(re.compile(r"^(แก้ไขคลิป Reels|Edit reel)$")).first.wait_for(state="hidden", timeout=120_000)
            human.read_page(3.0, 5.0)
            print(f"Screenshot: {shot(page, 'saved')}")
            # verify: reopen and read the switch again (no second save)
            dialog = open_post(page, when, caption_start)
            if dialog is None:
                raise RuntimeError("saved, but could not reopen the post to verify")
            human.click(page, dialog.get_by_role("button", name=EDIT).first)
            human.read_page(2.5, 4.5)
            on = page.locator("[role=dialog]").last.get_by_role("switch", name=AI_SWITCH).first.get_attribute("aria-checked") == "true"
            print("AI label verified ON" if on else "AI label NOT on after save")
            return on
        except Exception:
            print(f"FAILED - screenshot: {shot(page, 'error')}", file=sys.stderr)
            raise
        finally:
            ctx.close()  # leaves any open editor without saving


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--login", action="store_true")
    parser.add_argument("--label", metavar="'YYYY-MM-DD HH:MM'", help="turn on the AI label of the Reel scheduled then")
    parser.add_argument("--episode", type=Path, help="episode dir (its Facebook caption identifies the post)")
    parser.add_argument("--check", action="store_true", help="find the post + switch, change nothing")
    args = parser.parse_args()
    if args.login:
        return login()
    if args.label and args.episode:
        from publish_fb import read_caption
        when = dt.datetime.strptime(args.label, "%Y-%m-%d %H:%M")
        ok = ai_label(when, read_caption(args.episode.resolve()), check_only=args.check)
        return 0 if ok or args.check else 1
    parser.print_help()


if __name__ == "__main__":
    sys.exit(main())
