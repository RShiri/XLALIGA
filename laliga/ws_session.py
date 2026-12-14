"""Shared WhoScored browser session with conservative request limits.

Uses ordinary Selenium with a fresh browser profile per process. If the site presents
an access challenge, the session stops and records a cooldown; it does not attempt to
mask automation or work around the challenge.
"""
from __future__ import annotations

import atexit
import datetime as _dt
import json
import logging
import os
import time
from pathlib import Path

log = logging.getLogger("ws_session")

STATE = Path(os.environ.get("RSOCCER_STATE") or (Path.home() / ".rsoccer"))
BLOCK_FILE = STATE / "ws_block.json"
BUDGET_FILE = STATE / "ws_budget.json"

RECYCLE_EVERY = int(os.environ.get("WS_RECYCLE_EVERY", 10))
MAX_PER_RUN = int(os.environ.get("WS_MAX_PER_RUN", 10))
MAX_PER_DAY = int(os.environ.get("WS_MAX_PER_DAY", 40))
PAUSE_SECONDS = max(0.0, float(os.environ.get("WS_PAUSE_SECONDS", 2)))
COOLDOWN_HOURS = max(1.0, float(os.environ.get("WS_COOLDOWN_HOURS", 24)))

BLOCK_MARKERS = (
    "Just a moment", "cf-browser-verification", "Attention Required",
    "Enable JavaScript and cookies", "challenges.cloudflare.com", "cf-challenge",
)

_driver = None
_pages_this_driver = 0
_pages_this_run = 0
_blocked_this_run = False


class Unavailable(Exception):
    """WhoScored is currently unavailable, blocked, cooling down, or over budget."""


def _read(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path: Path, value: dict) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def cooling_until() -> _dt.datetime | None:
    block = _read(BLOCK_FILE)
    raw = block.get("until")
    if not raw:
        return None
    try:
        until = _dt.datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return None
    if until.tzinfo is None:
        until = until.replace(tzinfo=_dt.timezone.utc)
    return until if until > _now() else None


def _note_block() -> None:
    global _blocked_this_run
    _blocked_this_run = True
    previous = _read(BLOCK_FILE)
    strikes = int(previous.get("strikes", 0)) + 1
    until = _now() + _dt.timedelta(hours=COOLDOWN_HOURS)
    _write(BLOCK_FILE, {
        "strikes": strikes,
        "since": _now().isoformat(),
        "until": until.isoformat(),
    })
    log.warning(
        "WhoScored returned an access challenge; stopping requests until %s",
        until.astimezone().strftime("%a %d %b %H:%M"),
    )
    close()


def _note_ok() -> None:
    previous = _read(BLOCK_FILE)
    if previous.get("strikes"):
        _write(BLOCK_FILE, {})


def _budget_used_today() -> int:
    budget = _read(BUDGET_FILE)
    today = _dt.datetime.now().date().isoformat()
    return int(budget.get("count", 0)) if budget.get("date") == today else 0


def _spend() -> None:
    global _pages_this_run
    _pages_this_run += 1
    today = _dt.datetime.now().date().isoformat()
    budget = _read(BUDGET_FILE)
    count = int(budget.get("count", 0)) if budget.get("date") == today else 0
    _write(BUDGET_FILE, {"date": today, "count": count + 1})


def check_available(match_page: bool = True) -> None:
    """Raise Unavailable if the run/day budget or an active cooldown is reached."""
    if _blocked_this_run:
        raise Unavailable("access challenge encountered earlier in this run")
    until = cooling_until()
    if until:
        raise Unavailable(f"cooldown active until {until.astimezone():%a %H:%M}")
    if match_page and _pages_this_run >= MAX_PER_RUN:
        raise Unavailable(f"run budget reached ({MAX_PER_RUN} match pages)")
    if match_page and _budget_used_today() >= MAX_PER_DAY:
        raise Unavailable(f"daily budget reached ({MAX_PER_DAY} match pages)")


def _options():
    """Build standard Selenium options; no webdriver masking or custom profile."""
    from selenium.webdriver.chrome.options import Options

    options = Options()
    if os.environ.get("WS_HEADLESS", "1") == "1":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1600,1000")
    options.add_argument("--disable-dev-shm-usage")
    if os.name != "nt":
        options.add_argument("--no-sandbox")
    return options


def driver():
    """Return one ordinary Selenium Chrome session, reused within this process."""
    global _driver, _pages_this_driver
    if _driver is not None and _pages_this_driver >= RECYCLE_EVERY:
        close()
    if _driver is None:
        from selenium import webdriver
        _driver = webdriver.Chrome(options=_options())
        _pages_this_driver = 0
    return _driver


def close() -> None:
    global _driver, _pages_this_driver
    if _driver is not None:
        try:
            _driver.quit()
        except Exception:
            pass
    _driver = None
    _pages_this_driver = 0


def is_blocked(html: str) -> bool:
    source = html or ""
    return any(marker in source for marker in BLOCK_MARKERS) and "matchCentreData" not in source


def get(url: str, match_page: bool = False, settle: float = 4.0) -> str:
    """Load one page and stop immediately if an access challenge appears."""
    global _pages_this_driver
    check_available(match_page)
    if PAUSE_SECONDS:
        time.sleep(PAUSE_SECONDS)
    browser = driver()
    try:
        browser.get(url)
        if settle > 0:
            time.sleep(settle)
        html = browser.page_source or ""
    except Exception:
        close()
        raise
    if is_blocked(html):
        _note_block()
        raise Unavailable("WhoScored access challenge page")
    if match_page:
        _pages_this_driver += 1
        _spend()
    return html


def wait_for(marker: str, timeout: float = 40.0, poll: float = 2.0) -> str:
    """Wait for page data or stop early if an access challenge is detected."""
    # Reuse the page just navigated to by get(); driver() could recycle it at the page cap.
    browser = _driver if _driver is not None else driver()
    deadline = time.monotonic() + timeout
    try:
        html = browser.page_source or ""
        while marker not in html and time.monotonic() < deadline:
            if is_blocked(html):
                _note_block()
                raise Unavailable("WhoScored access challenge page")
            time.sleep(max(0.1, poll))
            html = browser.page_source or ""
    except Unavailable:
        raise
    except Exception:
        close()
        raise
    if marker in html:
        _note_ok()
    elif is_blocked(html):
        _note_block()
        raise Unavailable("WhoScored access challenge page")
    return html


def status() -> str:
    until = cooling_until()
    state = f"cooling down until {until.astimezone():%a %d %b %H:%M}" if until else "available"
    return (
        f"WhoScored: {state}; today {_budget_used_today()}/{MAX_PER_DAY} match pages; "
        f"this run {_pages_this_run}/{MAX_PER_RUN}"
    )


atexit.register(close)


if __name__ == "__main__":
    print(status())
