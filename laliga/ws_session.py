"""One polite WhoScored browser session, shared by every scrape in this process (and, through the
profile on disk, by every league's pipeline on this machine).

Why: WhoScored sits behind Cloudflare. The old code opened a brand-new headless Chrome with an empty
temporary profile twice per match (once to search the id, once to load the match), paged the fixtures
calendar week by week, and kept going after Cloudflare started answering with its challenge page. That
is hundreds of fresh-visitor page loads in bursts, and a block that lasted the rest of the day.

What this does instead:
  * ONE Chrome, reused for up to RECYCLE_EVERY match pages, then closed and reopened.
  * A persistent profile in ~/.rsoccer/ws_chrome (cookies, including Cloudflare's clearance, survive
    between matches, runs and leagues). If that profile is in use, a temporary one is used instead.
  * A real window placed off-screen by default (headless Chrome is the easiest thing to flag); set
    WS_HEADLESS=1 to go headless, WS_VISIBLE=1 to put the window on screen.
  * A random pause before every navigation (PAUSE seconds).
  * A budget: at most MAX_PER_RUN (8) match pages per process and MAX_PER_DAY (40) per day, shared by all leagues
    (~/.rsoccer/ws_budget.json). Over budget, callers get None and save the match from FotMob alone;
    the next run's --redo-partial completes it.
  * Block detection: a Cloudflare page stops ALL WhoScored traffic from this machine for COOLDOWN_DAYS
    (7) days (~/.rsoccer/ws_block.json). The first page after that is a single probe: blocked -> another
    7 days, nothing else is tried; loaded -> the strikes reset and the normal budget applies, so the
    next runs' --redo-partial catch up on every match saved from FotMob alone in the meantime.
    (Dec 2026: 6/12/24/48 h cool-downs retried every couple of days and each retry renewed the block.)

State lives in the home folder, not %LOCALAPPDATA%, so the scheduled task and an interactive shell
see the same files. The same file is copied into every pipeline (laliga/, epl/, ucl/, seriea/ ...).
"""
from __future__ import annotations

import datetime as _dt
import json
import logging
import os
import random
import tempfile
import time
import atexit
from pathlib import Path

log = logging.getLogger("ws_session")

STATE = Path(os.environ.get("RSOCCER_STATE") or (Path.home() / ".rsoccer"))
PROFILE = STATE / "ws_chrome"
BLOCK_FILE = STATE / "ws_block.json"
BUDGET_FILE = STATE / "ws_budget.json"

RECYCLE_EVERY = int(os.environ.get("WS_RECYCLE_EVERY", 10))   # match pages per Chrome
MAX_PER_RUN = int(os.environ.get("WS_MAX_PER_RUN", 8))        # match pages per process
MAX_PER_DAY = int(os.environ.get("WS_MAX_PER_DAY", 40))       # match pages per day, all leagues
PAUSE = (float(os.environ.get("WS_PAUSE_MIN", 60)), float(os.environ.get("WS_PAUSE_MAX", 120)))
COOLDOWN_DAYS = float(os.environ.get("WS_COOLDOWN_DAYS", 7))   # pause after a Cloudflare page

BLOCK_MARKERS = ("Just a moment", "cf-browser-verification", "Attention Required",
                 "Enable JavaScript and cookies", "challenges.cloudflare.com", "cf-challenge")

_driver = None
_pages_this_driver = 0
_pages_this_run = 0
_blocked_this_run = False


class Unavailable(Exception):
    """WhoScored is not to be contacted right now (blocked / cooling down / over budget)."""


# ---------------------------------------------------------------- small state files
def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(p: Path, d: dict) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=1), encoding="utf-8")


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def cooling_until() -> _dt.datetime | None:
    b = _read(BLOCK_FILE)
    if not b.get("until"):
        return None
    t = _dt.datetime.fromisoformat(b["until"])
    return t if t > _now() else None


def _note_block() -> None:
    global _blocked_this_run
    _blocked_this_run = True
    b = _read(BLOCK_FILE)
    n = int(b.get("strikes", 0)) + 1
    hours = COOLDOWN_DAYS * 24
    until = _now() + _dt.timedelta(hours=hours)
    _write(BLOCK_FILE, {"strikes": n, "since": _now().isoformat(), "until": until.isoformat()})
    log.warning("WhoScored: Cloudflare page -- no WhoScored traffic from this machine until %s "
                "(%g h, strike %d). Matches are saved from FotMob meanwhile.", until.astimezone().strftime("%a %d %b %H:%M"), hours, n)
    close()


def _note_ok() -> None:
    if _read(BLOCK_FILE).get("strikes"):
        _write(BLOCK_FILE, {})


def _budget_used_today() -> int:
    b = _read(BUDGET_FILE)
    return int(b.get("count", 0)) if b.get("date") == _dt.date.today().isoformat() else 0


def _spend() -> None:
    global _pages_this_run
    _pages_this_run += 1
    today = _dt.date.today().isoformat()
    b = _read(BUDGET_FILE)
    _write(BUDGET_FILE, {"date": today, "count": (int(b.get("count", 0)) if b.get("date") == today else 0) + 1})


def check_available(match_page: bool = True) -> None:
    """Raise Unavailable when WhoScored must not be contacted now."""
    if _blocked_this_run:
        raise Unavailable("blocked earlier in this run")
    t = cooling_until()
    if t:
        raise Unavailable(f"cooling down after a Cloudflare block until {t.astimezone():%a %H:%M}")
    if match_page and _pages_this_run >= MAX_PER_RUN:
        raise Unavailable(f"run budget reached ({MAX_PER_RUN} match pages)")
    if match_page and _budget_used_today() >= MAX_PER_DAY:
        raise Unavailable(f"daily budget reached ({MAX_PER_DAY} match pages)")


# ---------------------------------------------------------------- the browser
def _options(profile: str):
    from selenium.webdriver.chrome.options import Options
    o = Options()
    if os.environ.get("WS_HEADLESS") == "1":
        o.add_argument("--headless=new")
    elif os.environ.get("WS_VISIBLE") != "1":
        o.add_argument("--window-position=-2400,-2400")       # a real window, out of sight
    for a in ("--no-sandbox", "--disable-dev-shm-usage", "--window-size=1600,1000",
              "--disable-blink-features=AutomationControlled", f"--user-data-dir={profile}",
              "--lang=en-GB"):
        o.add_argument(a)
    o.add_experimental_option("excludeSwitches", ["enable-automation"])
    o.add_experimental_option("useAutomationExtension", False)
    return o


def driver():
    """The shared Chrome, opened on first use and reopened every RECYCLE_EVERY match pages."""
    global _driver, _pages_this_driver
    if _driver is not None and _pages_this_driver >= RECYCLE_EVERY:
        log.info("WhoScored: %d match pages on this Chrome -- opening a fresh one", _pages_this_driver)
        close()
    if _driver is None:
        from selenium import webdriver
        PROFILE.mkdir(parents=True, exist_ok=True)
        try:
            _driver = webdriver.Chrome(options=_options(str(PROFILE)))
        except Exception as exc:                 # profile in use by another Chrome: a temporary one
            log.info("WhoScored: shared profile unavailable (%s) -- temporary profile", str(exc).splitlines()[0][:80])
            _driver = webdriver.Chrome(options=_options(tempfile.mkdtemp(prefix="ws_chrome_")))
        try:
            _driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
                "source": "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"})
        except Exception:
            pass
        _pages_this_driver = 0
    return _driver


def close() -> None:
    global _driver, _pages_this_driver
    if _driver is not None:
        try:
            _driver.quit()
        except Exception:
            pass
    _driver, _pages_this_driver = None, 0


def is_blocked(html: str) -> bool:
    return any(m in (html or "") for m in BLOCK_MARKERS) and "matchCentreData" not in (html or "")


def get(url: str, match_page: bool = False, settle: float = 4.0) -> str:
    """Navigate the shared Chrome after a random pause; return the page HTML.
    Raises Unavailable when the page is a Cloudflare challenge (and starts the cool-down)."""
    global _pages_this_driver
    check_available(match_page)
    time.sleep(random.uniform(*PAUSE))
    d = driver()
    d.get(url)
    time.sleep(settle)
    html = d.page_source or ""
    if is_blocked(html):                       # a challenge can clear by itself: give it one chance
        time.sleep(12)
        html = d.page_source or ""
        if is_blocked(html):
            _note_block()
            raise Unavailable("Cloudflare challenge page")
    if match_page:
        _pages_this_driver += 1
        _spend()
    return html


def wait_for(marker: str, timeout: float = 40.0, poll: float = 2.0) -> str:
    """Poll the current page until `marker` is in it (or timeout); return the HTML."""
    d = driver()
    end = time.time() + timeout
    html = d.page_source or ""
    while marker not in html and time.time() < end:
        time.sleep(poll)
        html = d.page_source or ""
    if marker in html:
        _note_ok()
    elif is_blocked(html):
        _note_block()
        raise Unavailable("Cloudflare challenge page")
    return html


def status() -> str:
    t = cooling_until()
    return (f"WhoScored: {'cooling down until ' + t.astimezone().strftime('%a %d %b %H:%M') if t else 'available'}; "
            f"today {_budget_used_today()}/{MAX_PER_DAY} match pages; this run {_pages_this_run}/{MAX_PER_RUN}")


atexit.register(close)          # never leave a Chrome behind when the scrape ends


if __name__ == "__main__":
    print(status())
