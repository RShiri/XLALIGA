"""
FIFA World Cup 2026 – Match Data Scraper

Two-source pipeline:
  1. FotMob   (cloudscraper, no browser) – polls for finished WC matches,
               extracts stats, shots, lineups, xG, venue metadata.
  2. WhoScored (Selenium)               – full event stream (passes, shots,
               dribbles, etc.) in the exact format the renderer expects.

Output: laliga/matches/YYYY_MM_DD_TeamA_vs_TeamB.json

Usage:
  # Watch continuously (checks every 5 min for newly finished matches):
  python -m laliga.scraper

  # Fetch one specific FotMob match ID immediately:
  python -m laliga.scraper --fotmob-id 4321567

  # Skip WhoScored (FotMob data only – limited pass networks):
  python -m laliga.scraper --fotmob-only
"""

from __future__ import annotations

import os
import sys
import json
import time
import logging
import argparse
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT))

from laliga.shot_rules import team_counts, has_extra_time, goals_from_events  # noqa: E402

try:
    from dotenv import load_dotenv
    load_dotenv(_REPO_ROOT / ".env", override=False)
except ImportError:
    pass

log = logging.getLogger("laliga.scraper")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [SCRAPER] %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)

MATCHES_DIR  = Path(__file__).parent / "matches"
MATCHES_DIR.mkdir(exist_ok=True)

POLL_INTERVAL = int(os.environ.get("LALIGA_SCRAPE_POLL_SECONDS", 300))  # 5 min

# FotMob La Liga league id (name "LaLiga" in the XML feed; NOT "LaLiga2" id 901075).
LALIGA_FOTMOB_ID = int(os.environ.get("LALIGA_FOTMOB_LEAGUE_ID", 87))
LALIGA_FOTMOB_NAMES = {"laliga", "laliga ea sports", "la liga"}

# WhoScored La Liga fixtures page. Earlier in 2026-09 the season-less tournament URL
# (Region 206 = Spain, Tournament 4 = LaLiga) stopped reliably landing on the 2026-27
# fixtures list, so the season-specific URL was pinned FIRST as the fix. That has since
# flipped: on 2026-09-13 the season-specific URL (.../Seasons/11213/Spain-LaLiga) hung
# for a full 120s Selenium read-timeout before falling through, while the season-less
# URL resolved instantly and correctly found the SAME match cited as the original
# counter-example (Real Madrid vs Rayo Vallecano, WhoScored id 1994162, MD5) at week 0.
# Costing ~2 minutes per search on a bad first candidate is expensive across a 21-match
# batch, so the season-less URL is first again; the season-specific one stays second as
# a fallback in case the redirect breaks again (both are always tried, in this order).
# Season id 11213 is 2026-27 -- bump it here (or override via LALIGA_WHOSCORED_URLS)
# once 2027-28 starts. For an archived season set LALIGA_WHOSCORED_URLS (pipe-separated)
# to the season-specific .../Seasons/<sid>/Stages/<stid>/Fixtures/... page.
# LALIGA_WHOSCORED_URL still works for a single page.
_WS_DEFAULT_URLS = (
    "https://www.whoscored.com/Regions/206/Tournaments/4/Spain-LaLiga"
    "|https://www.whoscored.com/Regions/206/Tournaments/4/Seasons/11213/Spain-LaLiga"
)
LALIGA_WS_BASES = [
    u.strip() for u in os.environ.get(
        "LALIGA_WHOSCORED_URLS",
        os.environ.get("LALIGA_WHOSCORED_URL", _WS_DEFAULT_URLS),
    ).split("|") if u.strip()
]
LALIGA_WS_BASE = LALIGA_WS_BASES[0]  # backward-compat alias

_fetched_ids: set[int] = set()  # avoid re-fetching in the same run

# La Liga clubs keep stable names across FotMob/WhoScored/Understat, so no
# placeholder-name remapping is needed (unlike the WC play-off slots). Kept as an
# empty hook in case a feed ever uses an odd alias.
FOTMOB_NAME_OVERRIDES: dict[str, str] = {}

# FotMob shotmap coordinates are pitch metres, not WhoScored's 0-100 grid.
FOTMOB_PITCH_X = 105.0
FOTMOB_PITCH_Y = 68.0
FOTMOB_COORDS_VERSION = "ws100"  # stamped on saved matches; see repair_fotmob_shots.py


def fotmob_xy_to_ws(x, y) -> tuple[float, float]:
    """FotMob shotmap x/y (metres, shooting team attacking toward x=105) -> WhoScored's
    0-100 grid (attacking toward x=100). FotMob already gives every shot from its own
    team's attacking perspective, exactly like WhoScored events and xg_core's fixed
    x_sb=120 target, so neither side is flipped."""
    return (float(x if x is not None else 52.5) * 100.0 / FOTMOB_PITCH_X,
            float(y if y is not None else 34.0) * 100.0 / FOTMOB_PITCH_Y)


# FotMob shotmap labels -> the WhoScored qualifier names xg_core reads
# (xg_core_v3/features.py extract_qualifiers).
FOTMOB_SHOT_TYPE_QUAL = {"leftfoot": "LeftFoot", "rightfoot": "RightFoot", "header": "Head"}
FOTMOB_SITUATION_QUAL = {"penalty": "Penalty", "freekick": "DirectFreekick",
                         "fastbreak": "FastBreak", "setpiece": "SetPiece",
                         "throwinsetpiece": "SetPiece", "fromcorner": "FromCorner"}


def fotmob_shot_qualifiers(s: dict) -> list[dict]:
    """WhoScored-style qualifiers for one FotMob shotmap shot: big chance, situation
    (penalty / free kick / corner / set piece / fast break) and body part. The old
    mapping only kept penalties and turned every non-right-foot shot, headers
    included, into "LeftFoot"."""
    names = []
    if s.get("isBigChance"):
        names.append("BigChance")
    sit = FOTMOB_SITUATION_QUAL.get(re.sub(r"[^a-z]", "", str(s.get("situation") or "").lower()))
    if sit:
        names.append(sit)
    body = FOTMOB_SHOT_TYPE_QUAL.get(re.sub(r"[^a-z]", "", str(s.get("shotType") or "").lower()))
    if body:
        names.append(body)
    return [{"type": {"displayName": n}} for n in names]

# ══════════════════════════════════════════════════════════════════════════
# SCHEDULE HELPERS – team name resolution without FotMob
# ══════════════════════════════════════════════════════════════════════════

_SCHEDULE_DIR   = Path(__file__).parent / "schedules"
_schedule_cache: list[dict] | None = None


def _load_schedule() -> list[dict]:
    """All fixtures across every season schedule (schedules/SCHEDULE_*.json)."""
    global _schedule_cache
    if _schedule_cache is None:
        out: list[dict] = []
        for f in sorted(_SCHEDULE_DIR.glob("SCHEDULE_*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                out.extend(data.get("matches", []))
            except Exception as exc:
                log.warning("Could not load schedule %s: %s", f.name, exc)
        _schedule_cache = out
    return _schedule_cache


def schedule_team_names(fotmob_id: int) -> tuple[str, str, str]:
    """Return (home, away, YYYY-MM-DD) from the season schedules for a FotMob id."""
    for m in _load_schedule():
        if m.get("fotmob_id") == fotmob_id:
            return m.get("home", ""), m.get("away", ""), (m.get("date") or "")[:10]
    return "", "", ""


def schedule_lookup_by_teams(home: str, away: str) -> tuple[int | None, str]:
    """Return (fotmob_id, YYYY-MM-DD) by fuzzy-matching team names in the schedule."""
    h_low, a_low = home.strip().lower(), away.strip().lower()
    for m in _load_schedule():
        sched_h = m.get("home", "").lower()
        sched_a = m.get("away", "").lower()
        if (h_low in sched_h or sched_h in h_low) and \
           (a_low in sched_a or sched_a in a_low):
            return m["fotmob_id"], (m.get("date") or "")[:10]
    return None, ""


# ══════════════════════════════════════════════════════════════════════════
# FOTMOB – no browser required
# ══════════════════════════════════════════════════════════════════════════

def _fotmob_scraper():
    try:
        import cloudscraper
        return cloudscraper.create_scraper()
    except ImportError:
        import requests
        s = requests.Session()
        s.headers.update({"User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )})
        return s


_BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def _http_get(url: str, headers: dict | None = None, timeout: int = 25):
    """GET a URL with a real-browser TLS fingerprint.

    FotMob (and many football data hosts) sit behind a Varnish/WAF edge that
    fingerprints the TLS/JA3 handshake and 403/404s the stock ``requests``/
    ``cloudscraper`` clients. ``curl_cffi`` impersonates Chrome's TLS so the
    request looks like a genuine browser -- this is what makes the FotMob JSON
    API reachable without a signed token. If curl_cffi isn't installed we fall
    back to the cloudscraper session (works once the request URL is correct).
    Returns a response object exposing ``.status_code``/``.text``/``.json()``.
    """
    hdr = {"User-Agent": _BROWSER_UA, "Accept": "application/json, text/plain, */*"}
    if headers:
        hdr.update(headers)
    try:
        from curl_cffi import requests as _creq
        return _creq.get(url, headers=hdr, timeout=timeout, impersonate="chrome")
    except ImportError:
        return _fotmob_scraper().get(url, headers=hdr, timeout=timeout)


def fotmob_fetch_wc_matches(dates: "list[str] | None" = None) -> list[dict]:
    """
    Return WC 2026 matches from FotMob's XML feed (api.fotmob.com/matches?date=YYYYMMDD).
    FotMob's JSON leagues endpoint is defunct; this XML feed still works.

    ``dates`` (YYYYMMDD strings) overrides the default scan window. When omitted it
    scans yesterday + today (the live-watch use). Passing explicit dates lets the
    real-id lookup search the *actual* match date even when the catch-up sweep runs
    days later — otherwise a match outside the 2-day window is invisible and its id
    can never be recovered.
    """
    import xml.etree.ElementTree as ET
    from datetime import datetime, timezone, timedelta

    scraper = _fotmob_scraper()
    now_utc = datetime.now(timezone.utc)
    if dates:
        # de-dup while preserving order
        dates_to_check = list(dict.fromkeys(dates))
    else:
        dates_to_check = [
            (now_utc - timedelta(days=1)).strftime("%Y%m%d"),
            now_utc.strftime("%Y%m%d"),
        ]

    matches: list[dict] = []
    seen_ids: set = set()

    # FotMob moved the day feed to the site API under /api/data/ (Aug 2026). The old
    # api.fotmob.com/matches?date= endpoint still answers, but it now returns ONLY matches
    # in play and ignores ?date — useless for "what finished today". Try the new one first,
    # keep the old as a fallback in case the migration reverses.
    for date_str in dates_to_check:
        url = f"https://www.fotmob.com/api/data/matches?date={date_str}"
        log.info("FotMob: fetching matches for %s …", date_str)
        payload = None
        try:
            resp = scraper.get(url, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            log.warning("FotMob day feed failed (%s): %s", date_str, exc)
        if isinstance(payload, dict):
            for league in payload.get("leagues") or []:
                lid = str(league.get("primaryId") or league.get("id") or "")
                lname = str(league.get("name", "")).strip()
                if lid != str(LALIGA_FOTMOB_ID) and lname.lower() not in LALIGA_FOTMOB_NAMES:
                    continue
                for m in league.get("matches") or []:
                    mid = str(m.get("id") or "")
                    if not mid or mid in seen_ids:
                        continue
                    seen_ids.add(mid)
                    st = m.get("status") or {}
                    utc_time = None
                    try:
                        utc_time = datetime.fromisoformat(
                            str(st.get("utcTime", "")).replace("Z", "+00:00"))
                    except Exception:
                        pass
                    score = str(st.get("scoreStr") or "")
                    h_score, _, a_score = (p.strip() for p in score.partition("-")) if "-" in score \
                        else ("0", "", "0")
                    is_finished = bool(st.get("finished")) or (
                        utc_time is not None
                        and (now_utc - utc_time).total_seconds() > 115 * 60)
                    matches.append({
                        "id":     int(mid),
                        "home":   {"name": (m.get("home") or {}).get("name", ""),
                                   "id": (m.get("home") or {}).get("id")},
                        "away":   {"name": (m.get("away") or {}).get("name", ""),
                                   "id": (m.get("away") or {}).get("id")},
                        "status": {"scoreStr": f"{h_score} - {a_score}",
                                   "finished": is_finished,
                                   "utcTime": utc_time.isoformat() if utc_time else ""},
                        "_league": lname,
                    })

    # Only reach for the retired endpoint if the current one gave us nothing at all.
    for date_str in ([] if matches else dates_to_check):
        url = f"https://api.fotmob.com/matches?date={date_str}"
        log.info("FotMob (legacy XML fallback): fetching %s …", date_str)
        try:
            resp = scraper.get(url, timeout=20)
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
        except Exception as exc:
            log.error("FotMob XML fetch failed (%s): %s", date_str, exc)
            continue

        for league in root.iter("league"):
            league_name = league.get("name", "")
            # Filter to La Liga: the top flight is name "LaLiga" id 87 in this feed
            # (the second tier is "LaLiga2" id 901075, which we must exclude).
            if str(league.get("id", "")) != str(LALIGA_FOTMOB_ID) \
               and league_name.strip().lower() not in LALIGA_FOTMOB_NAMES:
                continue
            for match in league.iter("match"):
                mid = match.get("id")
                if not mid or mid in seen_ids:
                    continue
                seen_ids.add(mid)
                status_code = match.get("Status", "N")
                h_score = match.get("hScore", "0")
                a_score = match.get("aScore", "0")
                time_str = match.get("time", "")
                # Parse match UTC time from FotMob XML format "DD.MM.YYYY HH:MM"
                utc_time = None
                try:
                    utc_time = datetime.strptime(time_str, "%d.%m.%Y %H:%M").replace(
                        tzinfo=timezone.utc
                    )
                except Exception:
                    pass
                # Consider finished if: status is 'FT'/'AET'/'PEN', OR
                # score differs from 0-0, OR kick-off was >115 min ago
                is_finished = (
                    status_code in ("FT", "AET", "PEN", "FT_PEN")
                    or (h_score != "0" or a_score != "0")
                    or (utc_time is not None and (now_utc - utc_time).total_seconds() > 115 * 60)
                )
                matches.append({
                    "id":       int(mid),
                    "home":     {"name": match.get("hTeam", ""), "id": match.get("hId")},
                    "away":     {"name": match.get("aTeam", ""), "id": match.get("aId")},
                    "status":   {
                        "scoreStr": f"{h_score} - {a_score}",
                        "finished": is_finished,
                        "utcTime":  utc_time.isoformat() if utc_time else "",
                    },
                    "_league":  league_name,
                })

    log.info("FotMob: found %d LALIGA match(es) across checked dates", len(matches))
    return matches


def _fotmob_unavailable_stub() -> dict:
    return {"_fotmob_unavailable": True, "general": {}, "header": {}, "content": {}}


def _fotmob_xmas_token(path: str) -> str:
    """Resolve FotMob's required ``x-mas`` request header, or '' if not configured.

    FotMob gates ``www.fotmob.com/api/*`` behind a signed ``x-mas`` header whose secret
    they rotate, so it can't be hard-coded reliably. We support, in order:
      1. FOTMOB_XMAS_TOKEN env — a literal x-mas value (copy it from your browser's
         DevTools → Network → any matchDetails request → Request Headers).
      2. FOTMOB_TOKEN_URL env — a helper endpoint that returns the token (raw text or
         JSON with an ``x-mas``/``token`` field), given the api ``path`` as ?url=.
    Returns '' when neither is set, in which case we still try the request bare
    (cloudscraper clears Cloudflare and FotMob's edge sometimes serves it tokenless)."""
    tok = os.environ.get("FOTMOB_XMAS_TOKEN", "").strip()
    if tok:
        return tok
    token_url = os.environ.get("FOTMOB_TOKEN_URL", "").strip()
    if token_url:
        try:
            import urllib.parse
            sep = "&" if "?" in token_url else "?"
            resp = _fotmob_scraper().get(
                f"{token_url}{sep}url={urllib.parse.quote(path, safe='')}", timeout=15)
            if resp.ok:
                body = resp.text.strip()
                try:
                    j = resp.json()
                    return str(j.get("x-mas") or j.get("token") or body)
                except Exception:
                    return body
        except Exception as exc:
            log.warning("FotMob token helper failed: %s", exc)
    return ""


def fotmob_fetch_match_details(match_id: int) -> dict:
    """Fetch FotMob's JSON matchDetails for ``match_id``.

    Returns the parsed JSON (keys ``general``/``header``/``content``) on success, or a
    stub with ``_fotmob_unavailable=True`` on any failure so build_match_json() falls
    back to WhoScored only — i.e. a FotMob outage degrades, it never aborts the match.
    """
    # FotMob moved matchDetails behind /api/data/ -- the old /api/matchDetails path
    # now 404s for everyone (that silent 404 is why FotMob stats/xG vanished from the
    # pipeline). Hit the live path first, keep the legacy one as a fallback in case
    # FotMob flips it back. _http_get uses a browser TLS fingerprint (curl_cffi) so
    # the Varnish edge serves the JSON without any signed x-mas token.
    paths = [
        f"/api/data/matchDetails?matchId={match_id}",
        f"/api/matchDetails?matchId={match_id}",
    ]

    last = None
    for path in paths:
        url = f"https://www.fotmob.com{path}"
        headers = {"Referer": f"https://www.fotmob.com/match/{match_id}"}
        token = _fotmob_xmas_token(path)  # only if explicitly configured (no longer required)
        if token:
            headers["x-mas"] = token
        try:
            resp = _http_get(url, headers=headers, timeout=25)
            last = resp.status_code
            if resp.status_code == 200:
                try:
                    data = resp.json()
                except Exception:
                    data = None
                if data and (data.get("header") or data.get("content") or data.get("general")):
                    log.info("FotMob matchDetails: fetched id=%s (%s)", match_id, path)
                    data.setdefault("general", {})
                    data.setdefault("header", {})
                    data.setdefault("content", {})
                    return data
                log.warning("FotMob matchDetails id=%s (%s): 200 but empty/unexpected body.",
                            match_id, path)
            else:
                log.warning("FotMob matchDetails id=%s (%s): HTTP %s.",
                            match_id, path, resp.status_code)
        except Exception as exc:
            log.warning("FotMob matchDetails id=%s (%s) failed: %s", match_id, path, exc)

    # The API answers 401 without a signed x-mas header (since 30 Nov 2026); the public
    # match page embeds the same general/header/content payload (see fotmob_pages.py).
    try:
        from fotmob_pages import page_props
        data = page_props(f"https://www.fotmob.com/match/{match_id}")
    except Exception as exc:
        data = None
        log.warning("FotMob match page id=%s failed: %s", match_id, exc)
    if data and (data.get("header") or data.get("content") or data.get("general")):
        log.info("FotMob matchDetails: read id=%s from the public match page", match_id)
        for key in ("general", "header", "content"):
            data.setdefault(key, {})
        return data

    log.warning(
        "FotMob matchDetails unavailable for id=%s (last HTTP %s). Building from "
        "WhoScored only. (If this persists FotMob may have changed the API path again.)",
        match_id, last,
    )
    return _fotmob_unavailable_stub()


# ══════════════════════════════════════════════════════════════════════════
# SOFASCORE – no browser, no signed token (fallback stats source)
# ══════════════════════════════════════════════════════════════════════════

# SofaScore stat name (lowercased) → FotMob match-stats title, so the SofaScore
# payload can be shaped like FotMob's and reuse _parse_fotmob_stats() verbatim.
_SS_STAT_TITLES = {
    "expected goals":   "Expected goals (xG)",
    "ball possession":  "Ball possession",
    "total shots":      "Total shots",
    "shots on target":  "Shots on target",
    "big chances":      "Big chances",
    "goalkeeper saves": "Saves",
    "saves":            "Saves",
    "fouls":            "Fouls",
    "passes":           "Passes",
    "accurate passes":  "Accurate passes",
}
# SofaScore single-letter positions → FotMob-ish codes _parse_fotmob_lineup understands.
_SS_POS = {"G": "GK", "D": "CB", "M": "CM", "F": "ST"}


def _ss_num(item, side):
    """Numeric value of a SofaScore statisticsItem for 'home'/'away'."""
    v = item.get(side + "Value")
    if isinstance(v, (int, float)):
        return v
    raw = str(item.get(side, "")).strip()
    m = re.match(r"-?\d+(?:\.\d+)?", raw.replace("%", ""))
    return float(m.group()) if m else None


def sofascore_fetch_match_details(home: str, away: str, around_date: str | None) -> dict:
    """Best-effort FotMob-shaped matchDetails built from SofaScore's open JSON API.

    SofaScore needs no signed token (just a browser UA), so it's the most reliable
    second source when FotMob's x-mas gate blocks us. Returns a dict shaped like
    FotMob's (so _parse_fotmob_stats/_lineup consume it unchanged) tagged
    ``_source_name='sofascore'``, or the unavailable stub on any failure. Provides
    stats + lineups + score/venue; shot events stay with WhoScored (whose event
    stream is richer and whose pitch orientation the renderer already handles)."""
    from datetime import date, timedelta
    try:
        from laliga.knockout_resolve import _team_key  # alias-aware name compare
    except Exception:
        def _team_key(n): return re.sub(r"[^a-z]", "", (n or "").lower())

    scraper = _fotmob_scraper()
    hdr = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
           "Accept": "application/json"}

    def _get(url):
        r = scraper.get(url, headers=hdr, timeout=20)
        return r.json() if r.ok else None

    # 1. find the event id by scanning the scheduled-events feed around the date
    want = {_team_key(home), _team_key(away)}
    days = []
    if around_date:
        try:
            d0 = date.fromisoformat(around_date[:10])
            days = [(d0 + timedelta(days=o)).isoformat() for o in (0, -1, 1)]
        except Exception:
            days = []
    if not days:
        days = [datetime.now(timezone.utc).date().isoformat()]

    event = None
    try:
        for day in days:
            data = _get(f"https://api.sofascore.com/api/v1/sport/football/scheduled-events/{day}")
            for ev in (data or {}).get("events", []):
                h = ev.get("homeTeam", {}).get("name", "")
                a = ev.get("awayTeam", {}).get("name", "")
                if {_team_key(h), _team_key(a)} == want:
                    event = ev
                    break
            if event:
                break
    except Exception as exc:
        log.warning("SofaScore schedule lookup failed: %s", exc)

    if not event:
        log.info("SofaScore: no event found for %s vs %s near %s", home, away, around_date)
        return _fotmob_unavailable_stub()

    eid = event.get("id")
    swap = _team_key(event.get("homeTeam", {}).get("name", "")) != _team_key(home)  # SS home != our home
    log.info("SofaScore: matched event id=%s for %s vs %s", eid, home, away)

    # 2. statistics → FotMob-titled stats list
    stat_items = []
    try:
        sdata = _get(f"https://api.sofascore.com/api/v1/event/{eid}/statistics") or {}
        groups = next((p.get("groups", []) for p in sdata.get("statistics", [])
                       if p.get("period") == "ALL"), [])
        for g in groups:
            for it in g.get("statisticsItems", []):
                title = _SS_STAT_TITLES.get(str(it.get("name", "")).strip().lower())
                if not title:
                    continue
                hv, av = _ss_num(it, "home"), _ss_num(it, "away")
                if hv is None or av is None:
                    continue
                if swap:
                    hv, av = av, hv
                stat_items.append({"title": title, "stats": [hv, av]})
    except Exception as exc:
        log.warning("SofaScore statistics parse failed: %s", exc)

    # 3. lineups → FotMob-shaped players
    def _ss_players(side_obj):
        out = []
        for p in (side_obj or {}).get("players", []):
            pl = p.get("player", {})
            out.append({
                "id":          pl.get("id"),
                "name":        pl.get("name", ""),
                "shirt":       p.get("jerseyNumber") or pl.get("jerseyNumber") or 0,
                "position":    _SS_POS.get((p.get("position") or pl.get("position") or "")[:1], "CM"),
                "positionRow": 99 if p.get("substitute") else 0,
            })
        return out

    home_lineup = away_lineup = []
    try:
        ld = _get(f"https://api.sofascore.com/api/v1/event/{eid}/lineups") or {}
        ss_home, ss_away = ld.get("home"), ld.get("away")
        if swap:
            ss_home, ss_away = ss_away, ss_home
        home_lineup, away_lineup = _ss_players(ss_home), _ss_players(ss_away)
    except Exception as exc:
        log.warning("SofaScore lineups parse failed: %s", exc)

    # 4. score / teams / venue
    hs = event.get("homeScore", {}).get("current", 0)
    as_ = event.get("awayScore", {}).get("current", 0)
    if swap:
        hs, as_ = as_, hs
    ts = event.get("startTimestamp")
    utc = datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else ""
    venue = {}
    try:
        det = _get(f"https://api.sofascore.com/api/v1/event/{eid}") or {}
        ven = det.get("event", {}).get("venue", {}) or {}
        venue = {"venue": ven.get("stadium", {}).get("name", ""),
                 "venueCity": ven.get("city", {}).get("name", ""),
                 "venueCountry": ven.get("country", {}).get("name", "")}
    except Exception:
        pass

    stage = (event.get("roundInfo", {}).get("name")
             or event.get("tournament", {}).get("name", "Group Stage"))

    if not stat_items and not home_lineup and not away_lineup:
        log.warning("SofaScore: event %s found but no stats/lineups extracted.", eid)
        return _fotmob_unavailable_stub()

    log.info("SofaScore: built details (%d stats, %d+%d players)",
             len(stat_items), len(home_lineup), len(away_lineup))
    return {
        "_source_name": "sofascore",
        "general": {"matchId": eid, "parentLeagueName": stage, **venue},
        "header":  {"teams": [{"name": home, "id": None}, {"name": away, "id": None}],
                    "status": {"scoreStr": f"{hs} - {as_}", "utcTime": utc, "finished": True}},
        "content": {"stats":  {"Periods": {"All": {"stats": stat_items}}},
                    "lineup": {"home": {"players": home_lineup},
                               "away": {"players": away_lineup}},
                    "shotmap": {"shots": []}},
    }


def _ev_is_shootout(e: dict) -> bool:
    """True for penalty-shootout events (WhoScored period 5 / "PenaltyShootout").

    Mirrors laliga_dashboard/xg_model.is_shootout (scraper can't import the dashboard
    module). Shootout kicks decide a drawn knockout tie but are not match shots/goals —
    keep them out of stats, xG, shot maps and the goals timeline; report them as a
    separate penalty score. Extra-time events (periods 3/4) are real and stay."""
    p = e.get("period", {})
    if isinstance(p, dict):
        return p.get("value") == 5 or "Shoot" in (p.get("displayName") or "")
    return "Shoot" in str(p or "")


def _shootout_score(events: list, home_tid, away_tid) -> tuple:
    """(home_pens, away_pens) scored in the penalty shootout, or (None, None) if none."""
    pens = [e for e in events if _ev_is_shootout(e)]
    if not pens:
        return None, None
    def scored(tid):
        return sum(1 for e in pens
                   if e.get("teamId") == tid
                   and e.get("type", {}).get("displayName") == "Goal")
    return scored(home_tid), scored(away_tid)


def _compute_ws_stats(events: list, home_tid, away_tid) -> dict:
    """Compute match stats from the WhoScored event stream.

    Used as the stats source when FotMob's matchDetails API is unavailable.
    xG is intentionally absent — WhoScored events carry no expected-goals data.
    """
    DUEL     = {"Aerial", "Tackle", "TakeOn"}

    # Drop penalty-shootout kicks (period 5): they decide the tie but are not match
    # shots — counting them balloons "shots"/"on target"/"big chances" (and xG).
    events = [e for e in events if not _ev_is_shootout(e)]

    def _t(e): return e.get("type", {}).get("displayName", "")
    def _o(e): return e.get("outcomeType", {}).get("displayName", "")

    def per_team(fn):
        return {"home": fn(home_tid), "away": fn(away_tid)}

    # An own goal is not a shot, blocked shots are not on target, and a Save event can be an outfield block: see shot_rules.py.
    counts = team_counts(events, home_tid, away_tid)
    shots, sot, saves = counts["shots"], counts["shots_on_target"], counts["saves"]
    # A Foul event is logged twice — Successful for the team that won it,
    # Unsuccessful for the team that committed it. "Fouls" = fouls committed.
    fouls = per_team(lambda tid: sum(1 for e in events
                                     if _t(e) == "Foul" and _o(e) == "Unsuccessful"
                                     and e.get("teamId") == tid))
    bc    = per_team(lambda tid: sum(1 for e in events if e.get("teamId") == tid
                                     and any(q.get("type", {}).get("displayName") == "BigChance"
                                             for q in e.get("qualifiers", []))))

    # Duels won = won aerials/tackles/take-ons. Every duel has one winner, so the
    # percentage is each team's share of all won duels.
    dw = per_team(lambda tid: sum(1 for e in events if _t(e) in DUEL
                                  and _o(e) == "Successful" and e.get("teamId") == tid))
    dw_total = dw["home"] + dw["away"]
    duels_won = {
        "home": int(round(100 * dw["home"] / dw_total)) if dw_total else 0,
        "away": int(round(100 * dw["away"] / dw_total)) if dw_total else 0,
    }

    # Passes (total / accurate / accuracy%).
    pt = per_team(lambda tid: sum(1 for e in events if _t(e) == "Pass" and e.get("teamId") == tid))
    pa = per_team(lambda tid: sum(1 for e in events if _t(e) == "Pass"
                                  and _o(e) == "Successful" and e.get("teamId") == tid))
    passes_accuracy = {
        "home": int(round(100 * pa["home"] / pt["home"])) if pt["home"] else 0,
        "away": int(round(100 * pa["away"] / pt["away"])) if pt["away"] else 0,
    }

    # Possession proxy: share of total passes (touch-time data is not available).
    pt_total = pt["home"] + pt["away"]
    possession = {
        "home": int(round(100 * pt["home"] / pt_total)) if pt_total else 50,
        "away": int(round(100 * pt["away"] / pt_total)) if pt_total else 50,
    }

    return {
        "shots":               shots,
        "shots_on_target":     sot,
        "saves":               saves,
        "fouls":               fouls,
        "big_chances_created": bc,
        "duels_won":           duels_won,
        "possession":          possession,
        "passes_total":        pt,
        "passes_accurate":     pa,
        "passes_accuracy":     passes_accuracy,
    }


# FotMob stat row "key" → our canonical stat name. FotMob's "key" is stable across
# title/locale changes (the old title-based map broke when FotMob restructured stats
# into groups). Values are normalised to the same units WhoScored produces so the two
# sources can be averaged (see _compute_ws_stats / _average_sources).
_FM_STAT_KEYS = {
    "BallPossesion":           "possession",            # %
    "expected_goals":          "xg",                    # float
    "total_shots":             "shots",                 # count
    "ShotsOnTarget":           "shots_on_target",       # count
    "big_chance":              "big_chances_created",   # count
    "big_chance_missed_title": "big_chances_missed",    # count
    "keeper_saves":            "saves",                 # count
    "fouls":                   "fouls",                 # count
    "passes":                  "passes_total",          # count
    "corners":                 "corners",               # count (extra)
    "interceptions":           "interceptions",         # count (extra)
    "shot_blocks":             "blocks",                # count (extra)
    "clearances":              "clearances",            # count (extra)
    "Offsides":                "offsides",              # count (extra)
}

# Fallback map keyed by the human title, for payloads that lack the stable "key"
# field (FotMob's older flat layout, and the SofaScore-shaped fallback that reuses
# this parser). Keeps the parser working if FotMob changes its structure again.
_FM_TITLE_KEYS = {
    "Expected goals (xG)": "xg",
    "Ball possession":     "possession",
    "Total shots":         "shots",
    "Shots on target":     "shots_on_target",
    "Big chances":         "big_chances_created",
    "Big chances missed":  "big_chances_missed",
    "Saves":               "saves",
    "Fouls":               "fouls",
    "Passes":              "passes_total",
    "Accurate passes":     "passes_accurate",
    "Corners":             "corners",
}


def _fm_num(v):
    """Leading number out of a FotMob stat cell ('1.04', 46, '450 (90%)' → 1.04/46/450)."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return v
    m = re.match(r"-?\d+(?:\.\d+)?", str(v).strip())
    if not m:
        return None
    x = m.group()
    return float(x) if "." in x else int(x)


def _fm_pct(v):
    """Percentage inside a FotMob cell like '450 (90%)' → 90."""
    m = re.search(r"\((\d+(?:\.\d+)?)\s*%\)", str(v))
    return _fm_num(m.group(1)) if m else None


def _parse_fotmob_stats(fm_data: dict) -> dict:
    """Extract a canonical {stat: {home, away}} dict from FotMob matchDetails.

    Handles FotMob's current *grouped* layout (Periods.All.stats = list of groups,
    each with an inner ``stats`` list of rows) and the older flat layout. Returns
    values in the same units WhoScored uses so the two sources can be averaged.
    """
    stats: dict = {}
    try:
        all_stats = (
            fm_data.get("content", {})
            .get("stats", {})
            .get("Periods", {})
            .get("All", {})
            .get("stats", [])
        )
        # Flatten: each element is either a group ({title,key,stats:[rows]}) or, in the
        # legacy layout, a row itself. A group's inner items carry their own "stats".
        rows = []
        for el in all_stats:
            inner = el.get("stats") if isinstance(el, dict) else None
            if isinstance(inner, list) and inner and isinstance(inner[0], dict) and "stats" in inner[0]:
                rows.extend(inner)        # grouped layout
            elif isinstance(el, dict):
                rows.append(el)           # flat layout

        for row in rows:
            vals = row.get("stats")
            if not isinstance(vals, list) or len(vals) < 2:
                continue
            h_raw, a_raw = vals[0], vals[1]
            if h_raw is None and a_raw is None:
                continue

            # Accurate passes carry both a count and a % — split into two canonical stats.
            if row.get("key") == "accurate_passes":
                stats["passes_accurate"] = {"home": _fm_num(h_raw), "away": _fm_num(a_raw)}
                hp, ap = _fm_pct(h_raw), _fm_pct(a_raw)
                if hp is not None or ap is not None:
                    stats["passes_accuracy"] = {"home": hp, "away": ap}
                continue
            # Duels won: FotMob gives a raw COUNT; WhoScored gives a % share. Convert to
            # a share so the two are averaged on the same scale (and match the site).
            if row.get("key") == "duel_won":
                hn, an = _fm_num(h_raw), _fm_num(a_raw)
                tot = (hn or 0) + (an or 0)
                if tot:
                    stats["duels_won"] = {"home": int(round(100 * (hn or 0) / tot)),
                                          "away": int(round(100 * (an or 0) / tot))}
                continue

            canon = (_FM_STAT_KEYS.get(row.get("key", ""))
                     or _FM_TITLE_KEYS.get(row.get("title", "")))
            if not canon or canon in stats:
                continue  # first non-empty row for a key wins (groups repeat keys)
            stats[canon] = {"home": _fm_num(h_raw), "away": _fm_num(a_raw)}
    except Exception as exc:
        log.warning("FotMob stats parse error: %s", exc)

    # Derive passes_accuracy from totals if FotMob didn't give the % directly.
    pt, pa = stats.get("passes_total", {}), stats.get("passes_accurate", {})
    if pt and pa and "passes_accuracy" not in stats:
        for side in ("home", "away"):
            if pt.get(side) and pa.get(side):
                stats.setdefault("passes_accuracy", {})[side] = int(round(pa[side] / pt[side] * 100))

    return stats


# FotMob shotmap fields copied onto each fallback shot event (as "_fotmob").
_FOTMOB_SHOT_KEEP = ("expectedGoals", "expectedGoalsOnTarget", "isOnTarget", "isBlocked",
                     "isOwnGoal", "isFromInsideBox", "isSavedOffLine", "shotType",
                     "situation", "eventType", "goalCrossedY", "goalCrossedZ",
                     "blockedX", "blockedY", "keeperId", "playerName", "minAdded", "period")


def _fotmob_shot_type(s: dict) -> str:
    """WhoScored event type for one FotMob shot. Blocked shots become BlockedShot (the
    old map sent them to MissedShots, so the Match Centre never showed a block) and
    FotMob's "Post" becomes ShotOnPost."""
    et = str(s.get("eventType") or "")
    if et == "Goal":
        return "Goal"
    if s.get("isBlocked"):          # cleared off the goal line: on target, as FotMob counts it
        return "SavedShot" if s.get("isSavedOffLine") else "BlockedShot"
    if et in ("Post", "ShotOnPost"):
        return "ShotOnPost"
    if et in ("AttemptSaved", "SavedShot") or s.get("isOnTarget"):
        return "SavedShot"
    return "MissedShots"


def _parse_fotmob_shots(fm_data: dict, home_id: int, away_id: int) -> list[dict]:
    """
    Convert FotMob shotmap shots into WhoScored-compatible event dicts.
    These are appended to the events list so the renderer can use them.
    """
    shots_raw = (
        fm_data.get("content", {})
        .get("shotmap", {})
        .get("shots", [])
    ) or []

    events = []
    for s in shots_raw:
        tid = s.get("teamId")
        # No flip for the away side, plus a metres -> 0-100 rescale (fotmob_xy_to_ws).
        # The old `if tid == away_id: x = 100-x; y = 100-y` re-mirrored already
        # attacking-perspective away shots back toward their own goal, so in a
        # FotMob-only match every away shot scored ~0.002 xG, and the missing rescale
        # left home shots ~15 m off-centre. Seen on all 9 FotMob-only 2026-27 matches,
        # e.g. Arsenal 2-1 Leeds (5795465): model 0.72 / 0.02 vs FotMob 2.33 / 0.62.
        # XLALIGA dropped the same flip on 2026-09-13.
        x, y = fotmob_xy_to_ws(s.get("x"), s.get("y"))

        ev_type = _fotmob_shot_type(s)
        is_goal = ev_type == "Goal"

        quals = fotmob_shot_qualifiers(s)
        if s.get("isOwnGoal"):
            quals.append({"type": {"displayName": "OwnGoal"}})
        if s.get("goalCrossedY") is not None:
            # Where it crossed the goal line, across the pitch: FotMob metres (0-68) ->
            # WhoScored's 0-100 GoalMouthY (posts at ~45.2 / 54.8). Feeds the Match
            # Centre's "where in the goal" map. GoalMouthZ is left out: FotMob's height
            # unit isn't confirmed against WhoScored's.
            quals.append({"type": {"displayName": "GoalMouthY"},
                          "value": str(round(float(s["goalCrossedY"]) * 100.0 / FOTMOB_PITCH_Y, 1))})

        # WhoScored's "minute" already includes stoppage time (90+3 -> 93); match that.
        minute = (s.get("min", 0) or 0) + (s.get("minAdded") or 0)
        period = str(s.get("period") or "")
        half2 = period.startswith("Second") or (not period and (s.get("min", 0) or 0) > 45)
        # WhoScored's period numbers: extra time is 3 / 4 and a penalty shoot-out 5, so a
        # FotMob-only knockout match keeps its extra-time goals and leaves the shoot-out out.
        _pl = period.lower()
        period_value = (5 if "shoot" in _pl or "penalt" in _pl else
                        (3 if "first" in _pl else 4) if "extra" in _pl else 2 if half2 else 1)
        events.append({
            "id":           float(s.get("id", 0)),
            "eventId":      s.get("id", 0),
            "minute":       minute,
            "second":       0,
            "teamId":       tid,
            "x":            x,
            "y":            y,
            "expandedMinute": minute,
            "period":       {"displayName": period or ("SecondHalf" if half2 else "FirstHalf"),
                             "value": period_value},
            "type":         {"displayName": ev_type, "value": 16 if is_goal else 13},
            "outcomeType":  {"displayName": "Successful" if is_goal else "Unsuccessful",
                             "value": 1 if is_goal else 0},
            "qualifiers":   quals,
            "satisfiedEventsTypes": [],
            "isTouch":      True,
            "isOwnGoal":    bool(s.get("isOwnGoal")),
            "playerId":     s.get("playerId"),
            "_source":      "fotmob",
            # FotMob's own per-shot numbers and flags, kept verbatim so nothing the
            # fallback fetched is thrown away (comparison, xGOT, later re-derivation).
            "_fotmob":      {k: s.get(k) for k in _FOTMOB_SHOT_KEEP if s.get(k) is not None},
        })

    return events


def _fotmob_shot_xg_list(fm_data: dict, home_id, away_id) -> list[dict]:
    """FotMob's own per-shot xG (and xGOT), for cross-provider comparison.

    Distinct from _parse_fotmob_shots(): that function reshapes FotMob's shotmap into
    WhoScored-style events for the FotMob-only fallback event stream and drops the
    per-shot expectedGoals value. This one is called unconditionally (even when
    WhoScored is the primary event source, which is the common case) so FotMob's own
    number survives for a match's shots instead of being fetched and thrown away —
    matched to the real (WhoScored) shot later by team+player+minute, since FotMob's
    shot ids don't correspond to WhoScored's. Side is resolved to "home"/"away" here
    (not left as FotMob's numeric teamId) so the matcher never needs FotMob's id scheme."""
    shots_raw = (fm_data.get("content", {}).get("shotmap", {}).get("shots", [])) or []
    out = []
    for s in shots_raw:
        tid = s.get("teamId")
        side = "home" if tid == home_id else "away" if tid == away_id else None
        if side is None:
            continue
        xg = s.get("expectedGoals")
        if xg is None:
            continue
        out.append({
            "team": side,
            "player": s.get("playerName") or s.get("fullName") or "",
            "min": s.get("min", 0),
            "xg": round(float(xg), 4),
            "xgot": (round(float(s["expectedGoalsOnTarget"]), 4)
                     if s.get("expectedGoalsOnTarget") not in (None, 0) else None),
        })
    return out


def _fotmob_player_ids(fm_data: dict) -> list[dict]:
    """FotMob's numeric player id per starting/sub player, for headshot lookups
    (images.fotmob.com/image_resources/playerimages/<id>.png).

    Called unconditionally (even when WhoScored is the primary lineup source, the
    common case) so this id survives instead of being fetched and thrown away — see
    _parse_fotmob_lineup, which only runs on the FotMob-only fallback path and would
    otherwise be the sole place this id is read. Matched to our own (WhoScored-keyed)
    player records later, by team + normalized surname, since FotMob and WhoScored use
    unrelated player id schemes. Side ("home"/"away") comes straight from FotMob's own
    homeTeam/awayTeam keys, same as _parse_fotmob_lineup — no team-id matching needed."""
    lineup = fm_data.get("content", {}).get("lineup", {})
    if not isinstance(lineup, dict):
        return []
    out = []
    for side, key in (("home", "homeTeam"), ("away", "awayTeam")):
        team = lineup.get(key)
        if not isinstance(team, dict):
            continue
        for group in (team.get("starters") or [], team.get("subs") or []):
            for p in group:
                if not isinstance(p, dict):
                    continue
                fmid = p.get("id")
                name = p.get("name") or p.get("fullName") or ""
                if fmid is None or not name:
                    continue
                out.append({"team": side, "player": name, "fotmob_id": fmid})
    return out


def _parse_fotmob_lineup(fm_data: dict, side: str) -> list[dict]:
    """Extract player list from FotMob lineup (home or away).

    FotMob's current shape is content.lineup.homeTeam/awayTeam with separate
    ``starters`` and ``subs`` lists (each player carries ``shirtNumber``). This is a
    fallback only — WhoScored supplies the rich lineups (positions, ratings), so we
    just need names/shirts here for FotMob-only matches.
    """
    lineup = fm_data.get("content", {}).get("lineup", {})
    if not isinstance(lineup, dict):
        return []
    team = lineup.get("homeTeam" if side == "home" else "awayTeam")
    if not isinstance(team, dict):
        # legacy shape content.lineup.home.players
        team = lineup.get(side, {})
        legacy = team.get("players", []) if isinstance(team, dict) else []
        starters, subs = legacy, []
    else:
        starters = team.get("starters", []) or []
        subs = team.get("subs", []) or []

    players = []
    for is_starter, group in ((True, starters), (False, subs)):
        for p in group:
            if not isinstance(p, dict):
                continue
            players.append({
                "playerId":     p.get("id"),
                "name":         p.get("name") or p.get("fullName", ""),
                "shirtNo":      p.get("shirtNumber", p.get("shirt", 0)),
                "position":     "MC",  # WhoScored overrides; FotMob gives only positionId
                "isFirstEleven": is_starter,
                "stats":        {},
            })
    return players


def _parse_fotmob_venue(fm_data: dict) -> dict:
    """Extract venue/city/stage from FotMob matchDetails.

    Venue/attendance now live under content.matchFacts.infoBox.Stadium; the stage
    name is the parent league / round. All best-effort with graceful fallbacks."""
    general = fm_data.get("general", {})
    info = (fm_data.get("content", {}).get("matchFacts", {}) or {}).get("infoBox", {}) or {}
    stadium = info.get("Stadium", {}) if isinstance(info.get("Stadium"), dict) else {}
    stage = (general.get("parentLeagueName")
             or general.get("leagueName")
             or "Group Stage")
    return {
        "venue":   stadium.get("name") or general.get("venue", ""),
        "city":    stadium.get("city") or general.get("venueCity", ""),
        "country": stadium.get("country") or general.get("venueCountry", "Spain"),
        "stage":   stage,
    }


# ══════════════════════════════════════════════════════════════════════════
# WHOSCORED – Selenium (full event stream)
# ══════════════════════════════════════════════════════════════════════════

# undetected-chromedriver dies on every Chrome version bump (its bundled driver only
# matches one major). Retrying it per browser launch costs ~5s and a "patching driver"
# dance each time — three times per match in a batch. Remember the first failure and go
# straight to plain Selenium for the rest of the process.
_UC_BROKEN = False
_UNDERSTAT_EMPTY_RUNS = 0


def _uc_is_broken() -> bool:
    return _UC_BROKEN


def _mark_uc_broken(exc: Exception) -> None:
    global _UC_BROKEN
    if not _UC_BROKEN:
        _UC_BROKEN = True
        log.info("undetected-chromedriver unavailable (%s); using plain selenium "
                 "for the rest of this run", str(exc).splitlines()[0][:120])


# WhoScored/Cloudflare (or an overloaded local Chrome under memory pressure -- see
# PROGRESS.md 2026-09-02) periodically kills the Selenium<->chromedriver connection
# mid-request, or just stalls it past the 120s Selenium read timeout. Confirmed
# 2026-09-13 (fotmob-id 5868057, LALIGA_VISIBLE=1): the search function got PAST the
# initial page load and into the week-paging loop, then died with exactly this
# signature. Also confirmed 2026-09-14 (Malaga vs Deportivo A Coruna): base 1 hit
# ConnectionResetError twice, then base 2's driver.get() just hung and timed out
# instead -- same underlying network flakiness, different urllib3 error class.
# Recognise both so callers can retry instead of treating it the same as "page
# genuinely has no data".
def _looks_like_conn_reset(exc: Exception) -> bool:
    if isinstance(exc, ConnectionResetError):
        return True
    text = str(exc)
    return any(marker in text for marker in
               ("10054", "10061", "Connection aborted", "forcibly closed",
                "ConnectionResetError", "RemoteDisconnected", "Read timed out",
                "Max retries exceeded"))


def _new_plain_ws_driver(isolate_profile: bool = True, window_size: str = "1920,1080"):
    """Plain-Selenium fallback driver, matching scrape_whoscored.py's proven
    _plain_driver(): isolated --user-data-dir + masked navigator.webdriver. Used as the
    uc-broken fallback AND to recreate a driver after a connection-reset mid-scrape."""
    import tempfile
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    options = Options()
    if os.environ.get("LALIGA_VISIBLE") != "1":
        options.add_argument("--headless=new")
    args = ["--no-sandbox", "--disable-dev-shm-usage", f"--window-size={window_size}",
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36"]
    if isolate_profile:
        args.append("--user-data-dir=" + tempfile.mkdtemp(prefix="laliga_chrome_"))
    for a in args:
        options.add_argument(a)
    driver = webdriver.Chrome(options=options)
    if isolate_profile:
        driver.execute_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
    return driver


def _new_ws_driver(window_size: str = "1920,1080"):
    """Try undetected-chromedriver first, fall back to the isolated plain-Selenium
    driver above. Shared by whoscored_fetch_match and whoscored_search_match_id so a
    connection-reset mid-scrape can recreate the SAME kind of driver it started with."""
    try:
        if _uc_is_broken():
            raise RuntimeError("undetected-chromedriver already known broken this run")
        import undetected_chromedriver as uc
        options = uc.ChromeOptions()
        if os.environ.get("LALIGA_VISIBLE") != "1":
            options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument(f"--window-size={window_size}")
        return uc.Chrome(version_main=_chrome_major(), options=options)
    except Exception as _uc_exc:
        # undetected-chromedriver breaks on Chrome version bumps (ImportError OR
        # SessionNotCreatedException); plain Selenium + Selenium Manager is the robust
        # fallback and clears WhoScored's Cloudflare fine in practice. Give it the same
        # isolated-profile + masked-webdriver setup scrape_whoscored.py already proved
        # out -- whoscored_fetch_match used to skip both (only --window-size), a
        # plausible reason its connection got reset when the search function's matching
        # setup didn't fail the same way (see PROGRESS.md 2026-09-13).
        _mark_uc_broken(_uc_exc)
        return _new_plain_ws_driver(isolate_profile=True, window_size=window_size)


def whoscored_fetch_match(ws_url: str, timeout: int = 30) -> dict | None:
    """
    Open a WhoScored match URL with Selenium, extract matchCentreData JSON.
    Returns the parsed dict or None on failure. Retries up to 3 times, recreating the
    browser session, on a connection-reset -- a fixed single attempt used to surface
    WinError 10054 as a hard failure even though a fresh session usually recovers.
    """
    driver = None
    last_exc: Exception | None = None
    try:
        for attempt in range(1, 4):
            try:
                if driver is None:
                    driver = _new_ws_driver()
                log.info("WhoScored: loading %s … (attempt %d/3)", ws_url, attempt)
                driver.get(ws_url)
                time.sleep(timeout)

                html   = driver.page_source
                marker = "matchCentreData:"
                idx    = html.find(marker)
                if idx == -1:
                    _note_block(html)
                    log.warning("WhoScored: matchCentreData not found in page source "
                                "(attempt %d/3).", attempt)
                    if attempt < 3:
                        time.sleep(5)
                        continue
                    return None

                snippet = html[idx + len(marker):].strip()

                # Extract JSON by matching braces
                if "matchCentreEventTypeJson" in snippet:
                    json_str = snippet.split("matchCentreEventTypeJson")[0].strip().rstrip(",")
                else:
                    # Fallback: count braces
                    depth, end = 0, 0
                    for i, ch in enumerate(snippet):
                        if ch == "{":
                            depth += 1
                        elif ch == "}":
                            depth -= 1
                            if depth == 0:
                                end = i + 1
                                break
                    json_str = snippet[:end]

                data = json.loads(json_str)
                log.info("WhoScored: parsed %d events.", len(data.get("events", [])))
                return data

            except Exception as exc:
                last_exc = exc
                reset = _looks_like_conn_reset(exc)
                log.warning("WhoScored fetch attempt %d/3 failed (%s): %s", attempt,
                            "connection reset -- recreating session" if reset else "error", exc)
                try:
                    driver.quit()
                except Exception:
                    pass
                driver = None
                if not reset or attempt == 3:
                    # Not a reset (JSON/parse error etc.) -- retrying a fresh session
                    # won't fix a page that genuinely has no/garbled data, but still
                    # give it the remaining attempts since a bad read can also be a
                    # one-off SPA-hydration hiccup.
                    if attempt == 3:
                        break
                time.sleep(4)
        if last_exc:
            log.error("WhoScored scrape error after retries: %s", last_exc)
        return None
    finally:
        try:
            if driver:
                driver.quit()
        except Exception:
            pass


# WhoScored uses different names for some teams; map to the slug fragment they use.
_WS_NAME_ALIASES: dict[str, str] = {
    "south korea":            "republic-of-korea",
    "korea republic":         "republic-of-korea",
    "cape verde":             "cabo-verde",
    "ivory coast":            "ivory-coast",
    "cote d'ivoire":          "ivory-coast",
    "côte d'ivoire":          "ivory-coast",
    "dr congo":               "dr-congo",
    "democratic republic of congo": "dr-congo",
    "bosnia and herzegovina": "bosnia-and-herzegovina",
    "new zealand":            "new-zealand",
    "saudi arabia":           "saudi-arabia",
    "united states":          "usa",
    "turkiye":                "turkiye",
    "turkey":                 "turkiye",
}


def _ws_slug_key(name: str) -> str:
    """Normalise a team name to the slug fragment WhoScored would use."""
    lower = name.lower().strip()
    if lower in _WS_NAME_ALIASES:
        return _WS_NAME_ALIASES[lower]
    return re.sub(r"[^a-z0-9]+", "-", lower).strip("-")


def _ws_team_key(name: str) -> str:
    """La Liga club-name key for matching a schedule team name against a WhoScored
    href/label, ported verbatim from scrape_whoscored.py's proven _key() (that module
    imports FROM this one, so this can't import back -- kept identical by hand instead).
    Plain re.sub(r"[^a-z0-9]", "", name.lower()) is NOT enough: it just DELETES an
    accented char instead of transliterating it (e.g. "Deportivo A Coruña" ->
    "deportivoacorua", dropping the second n) and keeps club-suffix noise ("Deportivo ",
    "RCD ", "CF "...) that WhoScored's own href/label often omits -- both cause a
    substring match that should succeed to silently fail. Confirmed 2026-09-13:
    Deportivo A Coruña vs Elche reported "not found" after scanning all 82 weeks (both
    stage pages) for exactly this reason. Critically do NOT strip "real": collapsing
    "Real Madrid" -> "madrid" substring-matches "atletico**madrid**" and scrambles the
    two Madrid clubs (see CLAUDE.md).
    """
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower().strip()
    if s == "deportivo":
        # WhoScored's bare "Deportivo" (no suffix) is the traditional short name for
        # Deportivo de La Coruna specifically -- no other current La Liga club goes by
        # "Deportivo" alone.
        return "acoruna"
    for j in ("deportivo ", "rcd ", "cd ", "cf ", "ud ", "sd ", "club", " balompie", " fc"):
        s = s.replace(j, " ")
    return re.sub(r"[^a-z0-9]", "", s)


def _ws_ordered(text: str, h_keys, a_keys) -> bool:
    """True when the home club's name comes before the away club's. WhoScored slugs are
    <competition>-<season>-<home>-<away>, and both clubs also meet the other way round that
    season: checking only that both names are there could return the reverse fixture."""
    for h in h_keys:
        i = text.find(h) if h else -1
        if i >= 0 and any(a and text.rfind(a) >= i + len(h) for a in a_keys):
            return True
    return False


# Set when WhoScored answered with a Cloudflare page; backfill.py reads it to stop asking.
WS_STATUS = {"blocked": False}
_CF_MARKS = ("Just a moment", "cf-browser-verification", "Attention Required",
             "Enable JavaScript and cookies")


def _note_block(html: str) -> bool:
    hit = any(m in (html or "") for m in _CF_MARKS)
    if hit:
        WS_STATUS["blocked"] = True
    return hit


def _ws_cache_lookup(home_name: str, away_name: str) -> int | None:
    """Check whoscored_ids.json for a pre-known match ID."""
    cache_path = Path(__file__).parent / "whoscored_ids.json"
    if not cache_path.exists():
        return None
    try:
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
        h_key = _ws_slug_key(home_name)
        a_key = _ws_slug_key(away_name)
        for ws_id, entry in cache.items():
            slug = entry.get("slug", "")
            if _ws_ordered(slug, [h_key], [a_key]):
                log.info("WhoScored: cache hit — ID %s for %s vs %s", ws_id, home_name, away_name)
                return int(ws_id)
    except Exception as exc:
        log.warning("WhoScored: cache lookup error: %s", exc)
    return None


def _build_whoscored_url(home_name: str, away_name: str, ws_match_id: int | None) -> str | None:
    """Construct a WhoScored match URL. Uses cached slug when the ID is known."""
    if ws_match_id is None:
        return None
    # Prefer the cached slug so aliased names (Cape Verde → cabo-verde) work correctly
    cache_path = Path(__file__).parent / "whoscored_ids.json"
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            entry = cache.get(str(ws_match_id))
            if entry and entry.get("slug"):
                slug = entry["slug"]
                return f"https://www.whoscored.com/matches/{ws_match_id}/live/international-fifa-world-cup-2026-{slug}"
        except Exception:
            pass
    # Fallback: derive slug from team names
    h = _ws_slug_key(home_name)
    a = _ws_slug_key(away_name)
    return f"https://www.whoscored.com/matches/{ws_match_id}/live/international-fifa-world-cup-2026-{h}-{a}"


def whoscored_search_match_id(home_name: str, away_name: str) -> int | None:
    """Return WhoScored match ID: cache first, then live competition page search."""
    cached = _ws_cache_lookup(home_name, away_name)
    if cached:
        return cached

    driver = _new_ws_driver(window_size="1600,1000")

    log.info("WhoScored: searching for %s vs %s …", home_name, away_name)
    try:
        from selenium.webdriver.common.by import By
        # _ws_team_key (defined above) accent-folds AND strips club-suffix noise the way
        # scrape_whoscored.py's proven _key() does -- plain re.sub(r"[^a-z0-9]", "", ...)
        # on the raw name used to just DELETE an accented char instead of transliterating
        # it, and kept "Deportivo "/"RCD "/etc. noise WhoScored's own href/label usually
        # doesn't carry. See _ws_team_key's docstring for the confirmed failure.
        h_key = _ws_team_key(home_name)
        a_key = _ws_team_key(away_name)
        # WhoScored's tournament page is now a WEEKLY calendar (like scrape_whoscored.py's
        # bulk crawler already assumes), not the season-long fixture list this function's
        # single-page scan used to see. Without paging back, this only ever sees whatever
        # week the page opens to (the current/upcoming one), so any earlier match "not
        # found" here even when it genuinely exists on WhoScored -- confirmed missing
        # Real Madrid vs Rayo Vallecano (MD5) and 18 other 2026-27 matches this way despite
        # each one being reachable a few '#dayChangeBtn-prev' clicks back. Page back the
        # same way harvest_ids() does, up to a season's worth of weeks, before giving up.
        weeks_scanned = 0
        for base in LALIGA_WS_BASES:
            # The scan can die mid-week with a Selenium<->chromedriver connection reset
            # (WinError 10054/10061 -- confirmed 2026-09-13 on fotmob-id 5868057, ~21s
            # into this exact loop). That used to abort the WHOLE search and fall back to
            # FotMob-only even though the match was reachable. Retry the stage from week 0
            # with a fresh driver (up to 2 attempts) before giving up on it.
            for stage_attempt in range(1, 3):
                try:
                    driver.get(base)
                except Exception as exc:
                    log.warning("WhoScored: failed to load %s (%s)", base, exc)
                    if _looks_like_conn_reset(exc):
                        # A reset here means the chromedriver SESSION itself is usually
                        # dead, not just this one navigation -- confirmed 2026-09-13
                        # (fotmob-id 5868048): the reset on base 1 was immediately
                        # followed by WinError 10061 "actively refused" retries on the
                        # SAME driver, then base 2 failed too for the same reason,
                        # reporting "scanned 0 week(s)" even though neither base was
                        # genuinely exhausted. Recreate AND actually retry the SAME base
                        # (continue, not break) -- confirmed 2026-09-14 (Atlético Madrid
                        # vs Villarreal) that a `break` here still lost the match: BOTH
                        # bases got reset on their very first driver.get(), one attempt
                        # each, with the stage_attempt budget never spent retrying a get()
                        # failure (only the week-scan loop below used to consume it).
                        try:
                            driver.quit()
                        except Exception:
                            pass
                        driver = _new_ws_driver(window_size="1600,1000")
                        if stage_attempt < 2:
                            continue  # retry THIS base's driver.get() with the fresh driver
                    break  # not a reset, or already retried this base once -- try the next base
                time.sleep(14)
                stage = re.search(r"/Stages/(\d+)/", base)
                log.info("WhoScored: scanning stage %s … (attempt %d/2)",
                         stage.group(1) if stage else base, stage_attempt)
                try:
                    for week in range(41):  # ~38 La Liga matchdays + a little slack
                        weeks_scanned += 1
                        # The page can still be mid-load (SPA hydration / a Cloudflare check)
                        # right after driver.get() or a calendar click -- harvest_ids() in
                        # scrape_whoscored.py already retries on an empty read for exactly
                        # this reason; this function never did. Retry a few times before
                        # concluding THIS week's fixture list is genuinely empty (must
                        # re-read every week, not just week 0 -- a stale list from an
                        # earlier week would never match).
                        match_links = []
                        for attempt in range(6):
                            match_links = driver.find_elements("css selector", "a[href*='/matches/']")
                            if match_links:
                                break
                            time.sleep(3)
                        for el in match_links:
                            href = el.get_attribute("href") or ""
                            combined = re.sub(r"[^a-z0-9]", "", href.lower())
                            if _ws_ordered(combined, [h_key], [a_key]):
                                m = re.search(r"/matches/(\d+)/", href)
                                if m:
                                    mid = int(m.group(1))
                                    log.info("WhoScored: found match ID %d (%d week(s) back)", mid, week)
                                    return mid
                        clicked = False
                        prev_seen = 0
                        for sel in ["#dayChangeBtn-prev", "button.Calendar-module_dayChangeBtn__sEvC8",
                                    "[id='dayChangeBtn-prev']", "a.previous"]:
                            try:
                                found = driver.find_elements(By.CSS_SELECTOR, sel)
                                prev_seen += len(found)
                                for btn in found:
                                    if btn.is_displayed():
                                        driver.execute_script("arguments[0].click();", btn)
                                        clicked = True
                                        break
                                if clicked:
                                    break
                            except Exception:
                                continue
                        if not clicked:
                            # Diagnose WHY, so a repeat failure gives a concrete next lead
                            # instead of another guess: is this a Cloudflare/consent wall (no
                            # real page loaded at all) or a genuine "reached the start of the
                            # season" (real page, no prev button left)?
                            if week == 0:
                                src = driver.page_source or ""
                                blocked = _note_block(src)
                                log.warning("WhoScored: no calendar control on %s (week 0, %d match "
                                           "link(s) seen, %d prev-button element(s) matched, "
                                           "%d byte(s) of HTML%s)", base, len(match_links), prev_seen,
                                           len(src), ", looks Cloudflare-blocked" if blocked else "")
                            break  # no calendar on this page (or reached its start) — try next base
                        time.sleep(5)
                    break  # scanned this base's calendar to the end with no reset — next base
                except Exception as exc:
                    if _looks_like_conn_reset(exc) and stage_attempt < 2:
                        log.warning("WhoScored: connection reset scanning %s at week %d "
                                   "(%s) -- recreating the browser session and retrying "
                                   "this stage from week 0 (attempt %d/2)",
                                   base, weeks_scanned, exc, stage_attempt + 1)
                        try:
                            driver.quit()
                        except Exception:
                            pass
                        driver = _new_ws_driver(window_size="1600,1000")
                        continue  # retry this base from week 0 with the fresh driver
                    raise  # not a reset, or already retried once -- surface as a search error
        log.warning("WhoScored: match ID not found for %s vs %s (scanned %d week(s) across "
                    "%d stage page(s))", home_name, away_name, weeks_scanned, len(LALIGA_WS_BASES))
        return None
    except Exception as exc:
        log.error("WhoScored search error: %s", exc)
        return None
    finally:
        try:
            driver.quit()
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════════
# MULTI-SOURCE MERGE — average overlapping stats across providers
# ══════════════════════════════════════════════════════════════════════════

# Stats kept with decimals (xG); everything else is rounded to a whole number.
_FLOAT_STATS = {"xg"}

# Complementary percentages (home + away ~= 100): NOT event counts, so the "keep the
# larger" rule must not be applied per side (maxing both sides would push the sum past
# 100). Keep one source's coherent pair instead -- the one summing closest to 100.
_PAIR_STATS = {"possession", "duels_won"}
# FotMob measures these two directly (possession by time on the ball, duels from its own
# feed), while the WhoScored line derives them from pass counts / events: FotMob's pair wins.
_PREFER_FOTMOB = {"possession", "duels_won"}
# Source name of the stat line counted from FotMob's shotmap in a match saved from FotMob alone
# (never "whoscored": no WhoScored data went into it).
FOTMOB_SHOTMAP_SOURCE = "fotmob_shotmap"


def _merge_sources(by_source: "dict[str, dict]") -> dict:
    """Combine each canonical stat across the sources that provide it by keeping the
    LARGER value (not the average).

    Rationale: when two providers disagree on a count it's almost always because the
    lesser one missed an event (a shot/pass/foul it didn't log), so the bigger number
    is the more complete one. ``by_source`` maps source name -> {stat:{home,away}}
    (already normalised to the same keys + units). Event-count stats take the per-side
    maximum; a stat only one source has (xG is FotMob-only, etc.) is used as-is.
    Complementary percentages (possession, duels) are kept as a coherent single-source
    pair so they still sum to ~100. The result is the nested {stat:{home,away}}
    ``match_stats`` the renderer and dashboard read."""
    keys: set = set()
    for s in by_source.values():
        keys.update(s.keys())

    merged: dict = {}
    for k in sorted(keys):
        pairs = [d[k] for d in by_source.values() if isinstance(d.get(k), dict)]
        if not pairs:
            continue
        if k in _PREFER_FOTMOB:
            fm = [d[k] for n, d in by_source.items()
                  if n.startswith("fotmob") and n != FOTMOB_SHOTMAP_SOURCE and isinstance(d.get(k), dict)
                  and d[k].get("home") is not None and d[k].get("away") is not None]
            if fm:
                merged[k] = {"home": fm[0]["home"], "away": fm[0]["away"]}
                continue
        if k in _PAIR_STATS:
            def _imbalance(p):
                h, a = p.get("home"), p.get("away")
                return abs(100 - ((h or 0) + (a or 0))) if h is not None and a is not None else 999
            best = min(pairs, key=_imbalance)
            for side in ("home", "away"):
                if best.get(side) is not None:
                    merged.setdefault(k, {})[side] = best[side]
        else:
            for side in ("home", "away"):
                vals = [p[side] for p in pairs if p.get(side) is not None]
                if not vals:
                    continue
                v = max(vals)
                merged.setdefault(k, {})[side] = round(v, 2) if k in _FLOAT_STATS else int(round(v))
    # Pass accuracy from the merged counts, so the three numbers agree (the larger accuracy of
    # two sources need not belong to the larger pass counts).
    pt, pa = merged.get("passes_total") or {}, merged.get("passes_accurate") or {}
    for side in ("home", "away"):
        if pt.get(side) and pa.get(side) is not None:
            merged.setdefault("passes_accuracy", {})[side] = int(round(100 * pa[side] / pt[side]))
    return merged


# ══════════════════════════════════════════════════════════════════════════
# BUILD LALIGA MATCH JSON
# ══════════════════════════════════════════════════════════════════════════

def _schedule_row(match_id) -> dict:
    """This match in our own schedule: the fallback when a source's score or date can't be read."""
    return next((m for m in _load_schedule() if str(m.get("fotmob_id")) == str(match_id)), {})


def build_match_json(fm_data: dict, ws_data: dict | None,
                     xml_match: dict | None = None) -> dict:
    """
    Merge FotMob details + optional WhoScored event stream into the
    laliga match schema expected by renderer.py.

    When FotMob JSON details are unavailable (fm_data has _fotmob_unavailable=True),
    names/scores are taken from xml_match (the dict parsed from the XML feed)
    and ws_data is the mandatory event source.
    """
    fotmob_unavailable = fm_data.get("_fotmob_unavailable", False)

    # ── Team names & IDs ─────────────────────────────────────────────────────
    if fotmob_unavailable and xml_match:
        home_name = FOTMOB_NAME_OVERRIDES.get(xml_match.get("home", {}).get("name", "Home"), xml_match.get("home", {}).get("name", "Home"))
        away_name = FOTMOB_NAME_OVERRIDES.get(xml_match.get("away", {}).get("name", "Away"), xml_match.get("away", {}).get("name", "Away"))
        home_id   = xml_match.get("home", {}).get("id")
        away_id   = xml_match.get("away", {}).get("id")
        score_str = xml_match.get("status", {}).get("scoreStr") or ""
        utc_time  = xml_match.get("status", {}).get("utcTime", "")
        general   = {"matchId": xml_match.get("id", 0)}
    else:
        general   = fm_data.get("general", {})
        header    = fm_data.get("header", {})
        teams     = header.get("teams", [{}, {}])
        home_info = teams[0] if len(teams) > 0 else {}
        away_info = teams[1] if len(teams) > 1 else {}
        home_id   = home_info.get("id")
        away_id   = away_info.get("id")
        home_name = FOTMOB_NAME_OVERRIDES.get(home_info.get("name", "Home"), home_info.get("name", "Home"))
        away_name = FOTMOB_NAME_OVERRIDES.get(away_info.get("name", "Away"), away_info.get("name", "Away"))
        score_str = header.get("status", {}).get("scoreStr") or ""
        utc_time  = header.get("status", {}).get("utcTime", "")

    try:
        parts      = re.split(r"\s*-\s*", score_str)
        home_score = int(parts[0].strip())
        away_score = int(parts[1].strip())
    except Exception:
        # Never invent a 0-0: use our schedule's score, or WhoScored's goals below; with neither
        # the scrape fails and is tried again on the next run.
        row = _schedule_row(general.get("matchId"))
        home_score, away_score = row.get("home_score"), row.get("away_score")
        if (home_score is None or away_score is None) and not (ws_data and ws_data.get("events")):
            raise ValueError(f"no readable score for {home_name} v {away_name} ({score_str!r})")

    try:
        dt = datetime.fromisoformat(utc_time.replace("Z", "+00:00"))
        date_str = dt.strftime("%Y-%m-%d")
    except Exception:
        row = _schedule_row(general.get("matchId"))
        date_str = str(row.get("kickoff_utc") or row.get("date") or (ws_data or {}).get("startDate") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):   # today's date would file it on the wrong day
            raise ValueError(f"no readable date for {home_name} v {away_name} ({utc_time!r})")

    venue_info = _parse_fotmob_venue(fm_data) if not fotmob_unavailable else {
        "venue": "", "city": "", "country": "Spain", "stage": "Group Stage"
    }

    # ── Events & players ─────────────────────────────────────────────────────
    if ws_data and ws_data.get("events"):
        ws_home      = ws_data.get("home", {})
        ws_away      = ws_data.get("away", {})
        events       = ws_data["events"]
        home_tid     = ws_home.get("teamId", home_id)
        away_tid     = ws_away.get("teamId", away_id)
        home_players = ws_home.get("players", [])
        away_players = ws_away.get("players", [])
        # WhoScored has the real fulltime scores — use them
        ws_home_score = ws_home.get("scores", {}).get("fulltime")
        ws_away_score = ws_away.get("scores", {}).get("fulltime")
        if ws_home_score is not None:
            home_score = int(ws_home_score)
        if ws_away_score is not None:
            away_score = int(ws_away_score)
        # On a freshly-finished match WhoScored sometimes returns no fulltime
        # score, which would leave the FotMob stub's 0-0 in the header even
        # though the goals are in the event stream. Derive the score from the
        # goals instead — own goals are tagged with the scoring player's team,
        # so credit them to the opponent (matches the true result).
        if ws_home_score is None or ws_away_score is None:
            _gh = _ga = 0
            for _e in events:
                if _e.get("type", {}).get("displayName") != "Goal":
                    continue
                if "Shoot" in _e.get("period", {}).get("displayName", ""):
                    continue
                _quals = {q.get("type", {}).get("displayName", "")
                          for q in _e.get("qualifiers", [])}
                _tid = _e.get("teamId")
                if "OwnGoal" in _quals:
                    _tid = away_tid if _tid == home_tid else home_tid
                if _tid == home_tid:
                    _gh += 1
                elif _tid == away_tid:
                    _ga += 1
            if ws_home_score is None:
                home_score = _gh
            if ws_away_score is None:
                away_score = _ga
            log.info("WhoScored fulltime missing — derived score %d-%d from goal events",
                     home_score, away_score)
        # WhoScored's fulltime is the 90-minute score: after extra time the result is the
        # goals in the events (own goals for the other side, shoot-out kicks left out).
        if has_extra_time(events):
            home_score, away_score = goals_from_events(events, home_tid, away_tid)
            log.info("Extra time: score %d-%d from the goal events", home_score, away_score)
        # Patch names into WhoScored data if FotMob was unavailable
        if fotmob_unavailable:
            ws_home["name"] = home_name
            ws_away["name"] = away_name
        ws_home["scores"] = {"fulltime": home_score}
        ws_away["scores"] = {"fulltime": away_score}
        log.info("Using WhoScored events (%d)", len(events))
    elif not fotmob_unavailable:
        events       = _parse_fotmob_shots(fm_data, home_id, away_id)
        home_tid     = home_id
        away_tid     = away_id
        home_players = _parse_fotmob_lineup(fm_data, "home")
        away_players = _parse_fotmob_lineup(fm_data, "away")
        log.info("Using FotMob shot events only (%d)", len(events))
    else:
        log.error("No event data available (FotMob unavailable + no WhoScored data).")
        events       = []
        home_tid     = home_id
        away_tid     = away_id
        home_players = []
        away_players = []

    # Penalty shootout (drawn knockout tie): record the shootout result separately;
    # it is NOT folded into the match score or any shot stat.
    pk_home, pk_away = _shootout_score(events, home_tid, away_tid)
    if pk_home is not None:
        log.info("Penalty shootout: %s %d-%d %s", home_name, pk_home, pk_away, away_name)

    # ── Per-source stats → averaged match_stats ───────────────────────────────
    # Normalise every provider to the SAME canonical {stat:{home,away}} schema + units,
    # store each verbatim in stats_by_source (so all raw data is queryable), then average
    # overlapping stats. _compute_ws_stats already derives possession/passes/duels from
    # the WhoScored event stream, so no ad-hoc flat-key pass maths is needed any more.
    def _bc_missed(side_id):
        return sum(
            1 for e in events
            if e.get("teamId") == side_id
            and not _ev_is_shootout(e)
            and any(q.get("type", {}).get("displayName") == "BigChance"
                    for q in e.get("qualifiers", []))
            and e.get("type", {}).get("displayName") != "Goal"
        )

    stats_by_source: dict = {}
    fm_stats = _parse_fotmob_stats(fm_data) if not fotmob_unavailable else {}
    if fm_stats:
        stats_by_source[fm_data.get("_source_name", "fotmob")] = fm_stats
    if events:
        ws_stats = _compute_ws_stats(events, home_tid, away_tid)
        ws_stats["big_chances_missed"] = {"home": _bc_missed(home_tid),
                                          "away": _bc_missed(away_tid)}
        stats_by_source["whoscored" if (ws_data and ws_data.get("events")) else FOTMOB_SHOTMAP_SOURCE] = ws_stats

    match_stats = _merge_sources(stats_by_source)

    # Keep big_chances_missed even if FotMob was the only stats source.
    if "big_chances_missed" not in match_stats and events:
        match_stats["big_chances_missed"] = {"home": _bc_missed(home_tid),
                                             "away": _bc_missed(away_tid)}

    pid_name = {}
    for p in home_players + away_players:
        pid = p.get("playerId")
        if pid:
            pid_name[str(pid)] = p.get("name", "")

    return {
        "matchId":  general.get("matchId", 0),
        "meta": {
            "stage":      venue_info.get("stage", "Group Stage"),
            "group":      general.get("parentLeagueName", None),
            "venue":      venue_info.get("venue", ""),
            "city":       venue_info.get("city", ""),
            "country":    venue_info.get("country", "Spain"),
            "date":       date_str,
            "attendance": general.get("attendance"),
        },
        "home": {
            "teamId":  home_tid,
            "name":    home_name,
            "score":   home_score,
            "penalty_score": pk_home,
            "players": home_players,
            "stats":   {},
            "field":   "home",
        },
        "away": {
            "teamId":  away_tid,
            "name":    away_name,
            "score":   away_score,
            "penalty_score": pk_away,
            "players": away_players,
            "stats":   {},
            "field":   "away",
        },
        "events":      events,
        "match_stats": match_stats,
        # Verbatim per-source stat lines (FotMob, WhoScored, …) behind the averaged
        # match_stats above — so every provider's raw numbers are stored and queryable.
        "stats_by_source": stats_by_source,
        "playerIdNameDictionary": pid_name,
        "_scraped_at": datetime.now(timezone.utc).isoformat(),
        "_sources":    ([fm_data.get("_source_name", "fotmob")] if not fotmob_unavailable else [])
                       + (["whoscored"] if ws_data else []),
        # FotMob's own per-shot xG, kept even when WhoScored is the primary event
        # source — see _fotmob_shot_xg_list(). Matched to the real shot list by
        # build_match_details.py (team+player+minute; no shared shot id exists).
        "_fotmob_shots": (_fotmob_shot_xg_list(fm_data, home_id, away_id)
                          if not fotmob_unavailable else []),
        # Marks FotMob-sourced shot events as already on the WhoScored 0-100 grid, so
        # laliga/repair_fotmob_shots.py never converts this file a second time.
        "_fotmob_coords": FOTMOB_COORDS_VERSION,
        # FotMob's numeric player id, kept for headshot lookups — see
        # _fotmob_player_ids() and build_players.py's photo matching.
        "_fotmob_player_ids": (_fotmob_player_ids(fm_data)
                                if not fotmob_unavailable else []),
    }


# ══════════════════════════════════════════════════════════════════════════
# SAVE & TRIGGER
# ══════════════════════════════════════════════════════════════════════════

def _existing_file_for_id(fotmob_id) -> Path | None:
    """Find an already-saved match file carrying this same FotMob id.

    Knockout fixtures ship as slot-coded stubs (e.g. 2026_06_28_2A_vs_2B.json)
    so the dashboard bracket has something to link to before the teams are known.
    Once the tie is played FotMob returns the REAL team names, and naming the
    scraped file after them ("…_South_Africa_vs_Canada.json") would (a) leave the
    stub behind as a duplicate calendar row and (b) give the result an id the
    bracket can't recognise (the bracket keys off the "2A_vs_2B" slot code in the
    id). So we overwrite the stub in place — same filename, real content."""
    if not fotmob_id:
        return None
    want = str(fotmob_id)
    for f in sorted(MATCHES_DIR.glob("*.json")):
        if "_cache" in f.name:
            continue  # skip scraper WhoScored cache files
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        got = d.get("matchId") or d.get("match_id") or d.get("id")
        if got is not None and str(got) == want:
            return f
    return None


def _output_path(fotmob_id: int, season: str) -> Path:
    """Rich per-match JSON path: matches/<season>/<fotmob_id>.json. A league fixture has
    a stable FotMob id, so we name by id (no slot-code stubs like the WC knockouts)."""
    d = MATCHES_DIR / season
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{fotmob_id}.json"


def fetch_and_save(fotmob_id: int, season: str = "2025-26", fotmob_only: bool = False,
                   xml_match: dict | None = None,
                   out_path: "str | Path | None" = None) -> Path | None:
    """Full pipeline for one match: fetch (FotMob + WhoScored + Understat) → merge → save.

    Saves to matches/<season>/<fotmob_id>.json unless ``out_path`` forces a destination."""
    if fotmob_id in _fetched_ids:
        log.info("Match %d already fetched this session, skipping.", fotmob_id)
        return None

    fm_data = fotmob_fetch_match_details(fotmob_id)  # now returns stub if API is down

    # Resolve team names: prefer FotMob JSON, fall back to XML match data.
    # Apply FOTMOB_NAME_OVERRIDES here too so placeholder slot names (e.g.
    # "European Play-Off C") become the real qualifier before the WhoScored
    # slug search runs — otherwise the search can never match the real fixture.
    if fm_data.get("_fotmob_unavailable") and xml_match:
        home_name = xml_match.get("home", {}).get("name", "Home")
        away_name = xml_match.get("away", {}).get("name", "Away")
    else:
        teams     = fm_data.get("header", {}).get("teams", [{}, {}])
        home_name = teams[0].get("name", "Home") if teams else "Home"
        away_name = teams[1].get("name", "Away") if len(teams) > 1 else "Away"
    home_name = FOTMOB_NAME_OVERRIDES.get(home_name, home_name)
    away_name = FOTMOB_NAME_OVERRIDES.get(away_name, away_name)

    # Understat — La Liga's xG + shot-level source (replaces SofaScore). Attempt it for
    # every match to get xG / shots / rosters; disable with UNDERSTAT_FALLBACK=0. It's a
    # Selenium fetch, so it runs inside the same run-lock the WhoScored scrape holds.
    us_data = None
    global _UNDERSTAT_EMPTY_RUNS
    if os.environ.get("UNDERSTAT_FALLBACK", "1") != "0" and _UNDERSTAT_EMPTY_RUNS < 2:
        around = ""
        if xml_match:
            around = (xml_match.get("status", {}).get("utcTime", "") or "")[:10]
        try:
            from laliga.understat import understat_fetch_match_details
            us_data = understat_fetch_match_details(home_name, away_name, around or None, season)
        except Exception as exc:
            log.warning("Understat fetch failed for %s vs %s: %s", home_name, away_name, exc)
        if not us_data:
            _UNDERSTAT_EMPTY_RUNS += 1
            if _UNDERSTAT_EMPTY_RUNS == 2:
                log.info("Understat returned nothing twice — skipping it for the rest of this "
                         "run (it has been broken since the site moved to AJAX loading). "
                         "Set UNDERSTAT_FALLBACK=1 in a fresh run to try again.")
        else:
            _UNDERSTAT_EMPTY_RUNS = 0

    ws_data = None
    if not fotmob_only:
        ws_mid = whoscored_search_match_id(home_name, away_name)
        if ws_mid:
            ws_url  = _build_whoscored_url(home_name, away_name, ws_mid)
            ws_data = whoscored_fetch_match(ws_url)

    match_json = build_match_json(fm_data, ws_data, xml_match=xml_match)

    # Attach Understat: store its shot-level + roster block for the dashboard, record it as
    # a contributing source, and fill any xG/shot stats FotMob+WhoScored left empty. (Kept
    # additive so it can't corrupt the WhoScored-canonical event geometry / goals.)
    if us_data:
        match_json.setdefault("_sources", [])
        if "understat" not in match_json["_sources"]:
            match_json["_sources"].append("understat")
        match_json["_understat"] = us_data.get("_understat")
        ums = us_data.get("match_stats") or {}
        ms = match_json.setdefault("match_stats", {})
        for k, v in ums.items():
            if v is not None and ms.get(k) in (None, "", 0):
                ms[k] = v
        match_json.setdefault("stats_by_source", {})["understat"] = ums

    # Stamp season + matchday into meta so the renderer/builders can label the game.
    _meta = match_json.setdefault("meta", {})
    _meta["season"] = season
    _meta["competition"] = "LaLiga"
    _md = next((m.get("matchday") for m in _load_schedule() if m.get("fotmob_id") == fotmob_id), None)
    if _md is not None:
        _meta["matchday"] = _md

    out_path   = Path(out_path) if out_path else _output_path(fotmob_id, season)

    # Preserve the knockout-round label from the slot stub. build_match_json defaults
    # the stage to "Group Stage" when FotMob is unavailable (WhoScored carries no stage),
    # which mislabels every KO tie. The slot stub the result overwrites knows the round.
    if out_path and Path(out_path).exists():
        try:
            _prev = json.loads(Path(out_path).read_text(encoding="utf-8"))
            _prev_stage = _prev.get("stage") or _prev.get("meta", {}).get("stage")
            if _prev_stage and _prev_stage != "Group Stage" and match_json.get("meta"):
                match_json["meta"]["stage"] = _prev_stage
        except Exception:
            pass

    # Never clobber a real saved match with an empty stub. A failed scrape (FotMob
    # down + WhoScored id not found) builds a stub with no events/lineups; writing
    # it over good data would destroy a published match AND leave the working tree
    # dirty so `git pull` aborts. If the new result is empty but the target already
    # holds a real scrape, keep the existing file and report failure instead.
    def _has_data(mj: dict) -> bool:
        return bool(mj.get("events")
                    or (mj.get("home") or {}).get("players")
                    or (mj.get("away") or {}).get("players"))

    if not _has_data(match_json) and out_path.exists():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
        if _has_data(existing):
            log.warning("Scrape produced no data for id=%s — keeping existing real file "
                        "%s (refusing to overwrite it with an empty stub).",
                        fotmob_id, out_path.name)
            return None

    tmp = Path(str(out_path) + ".part")      # a shutdown mid-write must not leave half a match file
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(match_json, fh, indent=2)
    os.replace(tmp, out_path)

    _fetched_ids.add(fotmob_id)
    log.info("Saved → %s", out_path)
    return out_path


# ══════════════════════════════════════════════════════════════════════════
# CONTINUOUS WATCHER
# ══════════════════════════════════════════════════════════════════════════

def watch_loop(fotmob_only: bool = False) -> None:
    """Poll FotMob every POLL_INTERVAL seconds for newly finished WC matches."""
    log.info("Watcher started. Polling every %ds for LALIGA matches …", POLL_INTERVAL)
    while True:
        try:
            matches = fotmob_fetch_wc_matches()
            for m in matches:
                status = m.get("status", {})
                # Only process matches that have finished
                if not status.get("finished", False):
                    continue
                mid = m.get("id")
                if mid and mid not in _fetched_ids:
                    # Check output file doesn't already exist
                    teams     = [m.get("home", {}), m.get("away", {})]
                    home_name = FOTMOB_NAME_OVERRIDES.get(teams[0].get("name", ""), teams[0].get("name", ""))
                    away_name = FOTMOB_NAME_OVERRIDES.get(teams[1].get("name", ""), teams[1].get("name", ""))
                    utc_time  = status.get("utcTime", "")
                    try:
                        date_str = datetime.fromisoformat(
                            utc_time.replace("Z", "+00:00")
                        ).strftime("%Y_%m_%d")
                    except Exception:
                        date_str = "*"
                    pattern = f"{date_str}_{home_name.replace(' ','_')}_vs_{away_name.replace(' ','_')}.json"
                    existing = list(MATCHES_DIR.glob(pattern))
                    if existing:
                        _fetched_ids.add(mid)
                        continue
                    log.info("New finished match: %s vs %s (id=%d)", home_name, away_name, mid)
                    fetch_and_save(mid, fotmob_only=fotmob_only, xml_match=m)

        except Exception as exc:
            log.error("Watch loop error: %s", exc)

        time.sleep(POLL_INTERVAL)


# ══════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(description="LALIGA Match Scraper")
    parser.add_argument("--fotmob-id", type=int,
                        help="Fetch a specific FotMob match ID and exit.")
    parser.add_argument("--fotmob-only", action="store_true",
                        help="Skip WhoScored (FotMob data only, no pass networks).")
    args = parser.parse_args()

    if args.fotmob_id:
        # Try to find the xml_match stub from today/yesterday's feed
        xml_stub = None
        try:
            all_matches = fotmob_fetch_wc_matches()
            xml_stub = next((m for m in all_matches if m.get("id") == args.fotmob_id), None)
        except Exception:
            pass
        path = fetch_and_save(args.fotmob_id, fotmob_only=args.fotmob_only, xml_match=xml_stub)
        sys.exit(0 if path else 1)
    else:
        watch_loop(fotmob_only=args.fotmob_only)


def _chrome_major():
    """Major version of the installed Chrome (e.g. 158), so undetected-chromedriver fetches the
    matching driver instead of the newest one (Dec 2026: driver 159 vs Chrome 158 failed)."""
    try:
        import winreg
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(root, r"Software\Google\Chrome\BLBeacon") as k:
                    return int(str(winreg.QueryValueEx(k, "version")[0]).split(".")[0])
            except OSError:
                continue
    except ImportError:
        pass
    return None


if __name__ == "__main__":
    main()
