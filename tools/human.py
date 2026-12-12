"""Human-paced Playwright actions: curved mouse moves, random click points, per-character typing.

Speed: HUMAN_SPEED=slow|normal (env, default normal). Used by tools/publish_yt.py.
"""
from __future__ import annotations

import os
import random
import time
import unicodedata
from pathlib import Path

from playwright.sync_api import Locator, Page

SLOW = os.environ.get("HUMAN_SPEED", "normal").lower() == "slow"
SCALE = 1.6 if SLOW else 1.0
_mouse = {"x": 400.0, "y": 300.0}  # last known pointer position (Playwright doesn't expose it)


def pause(low: float = 0.4, high: float = 1.2) -> None:
    """Sleep a random time in seconds (scaled by HUMAN_SPEED)."""
    time.sleep(random.uniform(low, high) * SCALE)


def read_page(low: float = 2.0, high: float = 5.0) -> None:
    """Pause like someone looking at a freshly loaded screen."""
    pause(low, high)


def _bezier(p0, p1, p2, p3, t):
    u = 1 - t
    return (u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1])


def move_to(page: Page, x: float, y: float) -> None:
    """Move the pointer along a curved path with easing."""
    start = (_mouse["x"], _mouse["y"])
    dist = ((x - start[0]) ** 2 + (y - start[1]) ** 2) ** 0.5
    steps = max(8, min(40, int(dist / 18)))
    bend = dist * 0.25
    c1 = (start[0] + (x - start[0]) * 0.3 + random.uniform(-bend, bend),
          start[1] + (y - start[1]) * 0.3 + random.uniform(-bend, bend))
    c2 = (start[0] + (x - start[0]) * 0.7 + random.uniform(-bend, bend),
          start[1] + (y - start[1]) * 0.7 + random.uniform(-bend, bend))
    for i in range(1, steps + 1):
        t = i / steps
        t = t * t * (3 - 2 * t)  # ease in/out
        px, py = _bezier(start, c1, c2, (x, y), t)
        page.mouse.move(px, py)
        time.sleep(random.uniform(0.006, 0.02) * SCALE)
    _mouse.update(x=x, y=y)


def scroll_into_view(page: Page, target: Locator) -> None:
    """Scroll with the wheel in small notches until the element is on screen."""
    target.wait_for(state="visible")
    for _ in range(30):
        box = target.bounding_box()
        view = page.viewport_size or {"height": 900}
        if box and 80 < box["y"] < view["height"] - 120:
            return
        direction = 1 if (box and box["y"] > view["height"] / 2) else -1
        page.mouse.wheel(0, direction * random.randint(180, 320))
        time.sleep(random.uniform(0.12, 0.35) * SCALE)
    target.scroll_into_view_if_needed()  # inner scroll containers the wheel didn't reach


def click(page: Page, target: Locator, *, before: tuple[float, float] = (0.3, 0.9)) -> None:
    """Scroll to, move to and click an element at a random point inside it."""
    target = target.first
    scroll_into_view(page, target)
    box = target.bounding_box()
    if not box:
        raise RuntimeError(f"Element has no box: {target}")
    x = box["x"] + box["width"] * random.uniform(0.3, 0.7)
    y = box["y"] + box["height"] * random.uniform(0.35, 0.65)
    move_to(page, x, y)
    pause(*before)
    page.mouse.down()
    time.sleep(random.uniform(0.05, 0.12))
    page.mouse.up()
    pause(0.3, 0.8)


def graphemes(text: str) -> list[str]:
    """Split so Thai vowels/tone marks stay with their base letter."""
    out: list[str] = []
    for ch in text:
        if out and unicodedata.category(ch).startswith("M"):
            out[-1] += ch
        else:
            out.append(ch)
    return out


def type_text(page: Page, text: str) -> None:
    """Type one grapheme at a time with uneven gaps and the odd thinking pause."""
    for g in graphemes(text):
        if g == "\n":
            page.keyboard.press("Enter")
            pause(0.4, 1.0)
            continue
        page.keyboard.insert_text(g) if len(g) > 1 else page.keyboard.type(g)
        time.sleep(random.uniform(0.06, 0.18) * SCALE)
        if g == " ":
            time.sleep(random.uniform(0.05, 0.25) * SCALE)
        if random.random() < 0.03:
            pause(0.5, 1.5)


def has_focus(target: Locator) -> bool:
    return target.first.evaluate("el => el === document.activeElement || el.contains(document.activeElement)")


def focus(page: Page, target: Locator, tries: int = 3) -> None:
    """Click until the field really has focus (a popup over it can swallow the first click)."""
    for _ in range(tries):
        click(page, target)
        if has_focus(target):
            return
        pause(0.4, 0.9)  # the click probably just closed a popup (e.g. suggested hashtags); click again
    raise RuntimeError(f"could not focus {target}")


def fill(page: Page, target: Locator, text: str, *, clear: bool = True) -> None:
    """Focus a field (verified, so text never lands in the previous field), optionally clear it, then type."""
    focus(page, target)
    if clear:
        page.keyboard.press("Control+A")
        time.sleep(random.uniform(0.15, 0.4))
        page.keyboard.press("Backspace")
        pause(0.3, 0.7)
    type_text(page, text)
    pause(0.4, 1.0)


def pick_file(page: Page, button: Locator, path: Path) -> None:
    """Click the real 'select file' button and answer the file chooser like a person would."""
    with page.expect_file_chooser() as chooser:
        click(page, button, before=(0.5, 1.2))
    pause(1.5, 4.0)  # "finding the file" in the dialog
    chooser.value.set_files(str(path))


def launch(pw, profile: Path, visible: bool = False):
    """Persistent real Chrome for a platform profile. Unless `visible` (logins) or HUMAN_VISIBLE=1, the window is
    placed off-screen: still a normal headed Chrome (headless is easier to detect), but it doesn't pop up over
    the owner's work. Mouse/keyboard go through CDP, so the real pointer is never moved."""
    profile.mkdir(parents=True, exist_ok=True)
    args = ["--disable-blink-features=AutomationControlled"]
    if not visible and os.environ.get("HUMAN_VISIBLE") != "1":
        # keep rendering/timers at full speed although the window can't be seen
        args += ["--window-position=-32000,-32000", "--disable-backgrounding-occluded-windows",
                 "--disable-renderer-backgrounding", "--disable-background-timer-throttling"]
    ctx = pw.chromium.launch_persistent_context(
        str(profile), channel="chrome", headless=False, locale="en-US", timezone_id="Asia/Bangkok",
        viewport={"width": 1366, "height": 860}, args=args)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_timeout(30_000)
    return ctx, page
