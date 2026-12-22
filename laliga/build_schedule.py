#!/usr/bin/env python3
"""
Build a La Liga season schedule (fixtures + results) from FotMob's token-free XML feed.

FotMob's ``api.fotmob.com/matches?date=YYYYMMDD`` endpoint returns, per day, every
league's matches with real team names, team ids, kick-off time, matchday (``stage``)
and — for finished games — the final score (``Status='F'``, ``hScore``/``aScore``).
No token, no browser required. This module sweeps every date in a season's window,
keeps only La Liga (FotMob league id 87, name "LaLiga" — NOT "LaLiga2" id 901075),
de-duplicates by match id and writes ``laliga/schedules/SCHEDULE_<season>.json``.

That JSON is the spine of the dashboard: the standings table, the results/fixtures
list and the matchday grouping are all derived from it. The rich per-match data
(xG, shot/pass/dribble maps, player stats) is layered on later by the browser
scrapers (see ``laliga/run_match.py`` / ``laliga/backfill.py``); this file needs
none of that.

Usage:
    py laliga/build_schedule.py --season 2026-27          # incremental: only what's new
    py laliga/build_schedule.py --season 2026-27 --full   # the whole season window
    py laliga/build_schedule.py --season 2025-26 --start 2025-08-01 --end 2026-06-15

By default the sweep is **incremental**: it starts a few days before the last finished match
already in ``SCHEDULE_<season>.json`` and runs to a fortnight past today, then merges into that
file. A mid-season refresh is then ~20 requests instead of 300+. Use ``--full`` when a season is
new (to pull its complete fixture list) or when you suspect the file has drifted.
"""

from __future__ import annotations

import os
import sys
import json
import time
import argparse
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# The Windows console here is a legacy codepage (cp1255); force UTF-8 so accented
# club names (Alavés, Leganés) and any glyphs print instead of crashing.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_HERE = Path(__file__).resolve().parent
SCHED_DIR = _HERE / "schedules"

# FotMob league id for La Liga (override with LALIGA_FOTMOB_LEAGUE_ID). The XML feed
# tags the top flight as name "LaLiga" id 87; the second tier is "LaLiga2" id 901075,
# which we must exclude.
FOTMOB_LEAGUE_ID = os.environ.get("LALIGA_FOTMOB_LEAGUE_ID", "87")
FOTMOB_LEAGUE_NAMES = {"laliga", "laliga ea sports", "la liga"}

# Season → (start, end) sweep window. Wide enough to catch pre-season openers and any
# rescheduled final-round games; extra empty days just cost a cheap HTTP request.
SEASON_WINDOWS: dict[str, tuple[str, str]] = {
    "2022-23": ("2022-08-01", "2023-06-30"),
    "2023-24": ("2023-08-01", "2024-06-30"),
    "2024-25": ("2024-08-01", "2025-06-30"),
    "2025-26": ("2025-08-01", "2026-06-15"),
    "2026-27": ("2026-08-01", "2027-06-15"),
}

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

# FotMob's team names drift across (esp. older) seasons — e.g. 2023-24 tags Athletic as
# both "Athletic Bilbao" and "Athletic Club", and Atlético with/without the accent. Left
# alone, one club splits into two half-rows in the standings and misses its crest/colour.
# Collapse the known variant spellings to the one canonical name team_colors.py / the
# crests use. Keyed on the *variant*; the canonical spellings are never keys, so re-running
# a clean season (24/25, 25/26) is a no-op.
TEAM_NAME_CANON: dict[str, str] = {
    "Athletic Bilbao": "Athletic Club",
    "Atlético Madrid": "Atletico Madrid",
    "Atletico de Madrid": "Atletico Madrid",
}


def _canon_team(name: str) -> str:
    return TEAM_NAME_CANON.get((name or "").strip(), (name or "").strip())


def _daterange(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def _fetch_day(day: date, retries: int = 3) -> str | None:
    url = f"https://api.fotmob.com/matches?date={day:%Y%m%d}"
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": _UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as exc:
            if attempt == retries:
                print(f"  ! {day:%Y-%m-%d} failed after {retries} tries: {exc}")
                return None
            time.sleep(1.5 * attempt)
    return None


def _parse_utc(time_str: str) -> str:
    """FotMob 'DD.MM.YYYY HH:MM' -> ISO8601 UTC, or '' if unparseable."""
    try:
        dt = datetime.strptime(time_str, "%d.%m.%Y %H:%M").replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except Exception:
        return ""


def _is_laliga(league) -> bool:
    lid = str(league.get("id", ""))
    name = league.get("name", "").strip().lower()
    if lid == str(FOTMOB_LEAGUE_ID):
        return True
    # id can drift between seasons; fall back to the exact name (excludes "LaLiga2").
    return name in FOTMOB_LEAGUE_NAMES


# ── Fixture sources ──────────────────────────────────────────────────────────────
# api.fotmob.com/matches?date= became a LIVE-ONLY feed in 2026 (root <live>/<exmatches>,
# ?date ignored). FotMob's site API answers under /api/data/ instead:
#   season view: /api/data/leagues?id=<league>&season=2026%2F2027   — the whole season, 1 request
#   day view   : /api/data/matches?date=YYYYMMDD                    — every league that day
# The season view is preferred: one request, and it carries the round (matchday) number.
FOTMOB_SEASON_URL = "https://www.fotmob.com/api/data/leagues?id={league}&season={season}"
FOTMOB_DAY_URL = "https://www.fotmob.com/api/data/matches?date={ymd}"


def _season_param(season: str) -> str:
    """'2026-27' -> '2026/2027' (FotMob's season key)."""
    start, _, end = season.partition("-")
    return f"{start}/{start[:2]}{end}" if len(end) == 2 else f"{start}/{end}"


def _fetch_json(url: str, retries: int = 3) -> "dict | None":
    headers = {"User-Agent": _UA, "Accept": "application/json, text/plain, */*"}
    token = os.environ.get("FOTMOB_XMAS_TOKEN", "").strip()
    if token:
        headers["x-mas"] = token
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as exc:
            if attempt == retries:
                print(f"  ! {url.split('?')[-1]} failed after {retries} tries: {exc}")
                break
            time.sleep(1.5 * attempt)
    # FotMob's API answers 401 without a signed x-mas header (since 30 Nov 2026); its public
    # pages still embed the same payload, so read that instead (see fotmob_pages.py).
    from fotmob_pages import fetch_via_page
    return fetch_via_page(url)


def _looks_like_match(obj) -> bool:
    return (isinstance(obj, dict) and "home" in obj and "away" in obj
            and isinstance(obj.get("home"), dict))


def _find_match_lists(node, depth: int = 0) -> "list[list]":
    """Every list of match-shaped dicts anywhere in a payload.

    FotMob keeps moving where the fixture list lives (matches.allMatches, matches.data,
    overview.leagueOverviewMatches …). Rather than hard-code one path and break on the next
    reshuffle, find the lists by their contents.
    """
    found: list[list] = []
    if depth > 6:
        return found
    if isinstance(node, list):
        if node and sum(1 for x in node[:5] if _looks_like_match(x)) >= 1:
            found.append([x for x in node if _looks_like_match(x)])
        for item in node[:50]:
            found.extend(_find_match_lists(item, depth + 1))
    elif isinstance(node, dict):
        for value in node.values():
            found.extend(_find_match_lists(value, depth + 1))
    return found


def _side(obj: dict) -> "tuple[str, object, object]":
    name = obj.get("name") or obj.get("longName") or obj.get("shortName") or ""
    return str(name), obj.get("id"), obj.get("score")


def _round_of(m: dict) -> "int | None":
    """The round (matchday) number of a FotMob match dict, wherever the field sits."""
    rnd = next((m.get(k) for k in ("round", "roundName", "matchday", "roundNumber",
                                   "week", "stage", "matchRound") if m.get(k) is not None),
               (m.get("tournament") or {}).get("round"))
    try:
        return int(str(rnd).strip()) if str(rnd).strip().isdigit() else None
    except (TypeError, ValueError):
        return None


_FINAL_REASONS = {"ft", "aet", "pen", "ap", "fulltime", "full-time", "after penalties"}


def _is_finished(st: dict, m: dict) -> bool:
    """FotMob has moved this flag before: accept status.finished, a top-level finished, or a
    full-time reason code (status.reason.short / shortKey = "FT", "AET", "Pen")."""
    if st.get("finished") or m.get("finished"):
        return True
    reason = st.get("reason") if isinstance(st.get("reason"), dict) else {}
    for key in ("short", "shortKey", "long", "longKey"):
        val = str(reason.get(key) or "").strip().lower().replace("_short", "")
        if val in _FINAL_REASONS or val.endswith("fulltime"):
            return True
    return False


def _match_from_json(m: dict) -> "dict | None":
    """One FotMob JSON match -> our schedule record, tolerant about where fields sit."""
    try:
        mid = int(m.get("id"))
    except (TypeError, ValueError):
        return None
    st = m.get("status") if isinstance(m.get("status"), dict) else {}
    home_name, home_id, home_score = _side(m.get("home") or {})
    away_name, away_id, away_score = _side(m.get("away") or {})

    matchday = _round_of(m)

    score = str(st.get("scoreStr") or m.get("scoreStr") or "")
    if "-" in score:
        left, _, right = score.partition("-")
        home_score, away_score = left.strip(), right.strip()

    finished = _is_finished(st, m)
    cancelled = _is_cancelled(st)
    status = "C" if cancelled else "F" if finished else ("L" if st.get("started") else "N")
    kickoff = _iso_from_any(st.get("utcTime") or m.get("utcTime") or m.get("time") or "")
    rec = _record(mid, matchday, kickoff, home_name, away_name,
                  home_id, away_id, status, home_score, away_score)
    return rec if rec["home"] and rec["away"] else None


def _is_our_league(league: dict) -> bool:
    lid = str(league.get("primaryId") or league.get("id") or "")
    name = str(league.get("name", "")).strip().lower()
    return lid == str(FOTMOB_LEAGUE_ID) or name in FOTMOB_LEAGUE_NAMES


def fetch_season_matches(season: str, verbose: bool = True) -> "list[dict]":
    """The whole season in one request, from FotMob's per-league season view."""
    url = FOTMOB_SEASON_URL.format(league=FOTMOB_LEAGUE_ID,
                                   season=urllib.parse.quote(_season_param(season), safe=""))
    if verbose:
        print(f"Fetching the {season} season in one request (league {FOTMOB_LEAGUE_ID}) …")
    data = _fetch_json(url)
    if not isinstance(data, dict):
        return []
    lists = _find_match_lists(data)
    if not lists:
        if verbose:
            print(f"  no fixture list found in the season payload (keys: {list(data)[:10]}). "
                  f"Falling back to the day-by-day sweep.")
        return []
    # The season payload holds several equally long fixture lists (the fixtures view plus
    # team-centric ones). Only the fixtures view carries "round"; picking any other means
    # the matchday has to be guessed from kickoff dates, which mis-numbers rescheduled
    # games. Among the longest lists, prefer whichever actually reports rounds.
    best = max(lists, key=lambda lst: (len(lst),
                                       sum(1 for m in lst if _round_of(m) is not None)))
    out = _fill_missing_rounds([r for r in (_match_from_json(m) for m in best) if r], verbose)
    if verbose:
        print(f"  {len(out)} fixture(s) parsed "
              f"({sum(1 for r in out if r['finished'])} finished).")
    return out


def dump_sample(season: str) -> None:
    """Print one raw match object from the season payload, so its real field names are visible."""
    url = FOTMOB_SEASON_URL.format(league=FOTMOB_LEAGUE_ID,
                                   season=urllib.parse.quote(_season_param(season), safe=""))
    data = _fetch_json(url)
    if not isinstance(data, dict):
        print("No season payload came back.")
        return
    print(f"top-level keys: {list(data)}")
    m = data.get("matches")
    if isinstance(m, dict):
        print(f"data['matches'] keys: {list(m)}")
    lists = _find_match_lists(data)
    print(f"{len(lists)} match-shaped list(s); lengths: {sorted((len(l) for l in lists), reverse=True)[:6]}")
    if not lists:
        return
    best = max(lists, key=len)
    print(f"\nfirst object of the longest list ({len(best)} items):")
    print(json.dumps(best[0], indent=2, ensure_ascii=False)[:2000])
    keys: dict[str, int] = {}
    for item in best[:80]:
        for k in item:
            keys[k] = keys.get(k, 0) + 1
    print(f"\nkeys seen across the first 80 items: {sorted(keys)}")


def _fill_missing_rounds(records: "list[dict]", verbose: bool = True) -> "list[dict]":
    """Infer matchday when the payload doesn't carry one.

    A 20-team league plays teams/2 matches per round, so consecutive blocks of that size
    are the rounds — but only if the fixtures are in round order. Two orderings are tried:
    the payload's own, then kickoff order (a round is normally one contiguous weekend).
    Each is validated by the defining property of a round: no team appears twice. If
    neither validates, matchday is left empty rather than published wrong.
    """
    if not records or any(r.get("matchday") for r in records):
        return records
    teams = {r["home"] for r in records} | {r["away"] for r in records}
    per_round = max(len(teams) // 2, 1)
    if per_round < 2 or len(records) % per_round:
        if verbose:
            print(f"  ! no matchday in the feed, and {len(records)} fixtures / {len(teams)} teams "
                  f"doesn't divide into rounds — leaving matchday empty.")
        return records

    def valid(order: "list[dict]") -> bool:
        for start in range(0, len(order), per_round):
            block = order[start:start + per_round]
            seen = [t for r in block for t in (r["home"], r["away"])]
            if len(set(seen)) != len(seen):
                return False
        return True

    attempts = (
        ("the fixture order", records),
        ("kickoff order", sorted(records, key=lambda r: (r.get("kickoff_utc") or "",
                                                         r.get("fotmob_id") or 0))),
    )
    for label, order in attempts:
        if not valid(order):
            continue
        for i, r in enumerate(order):
            r["matchday"] = i // per_round + 1
        if verbose:
            print(f"  matchday wasn't in the feed — inferred {len(records) // per_round} rounds "
                  f"of {per_round} from {label} (validated: no team twice in a round).")
        return records

    # Third attempt: earliest-fit packing. FotMob's season view carries no round field at
    # all (confirmed by --dump-sample: id/home/away/status/pageUrl and an empty
    # tournament.stage), so the rounds have to be reconstructed. Walk the fixtures in date
    # order and drop each into the earliest round that still has a free slot and neither
    # team in it. A simple "new round whenever a team recurs" split fragments the season
    # (a midweek or brought-forward game splits a round in two); packing puts a postponed
    # match back into the round it belongs to, because that round still has a slot free.
    ordered = sorted(records, key=lambda r: (r.get("date") or "9999-99-99",
                                             r.get("kickoff_utc") or "",
                                             r.get("fotmob_id") or 0))
    rounds: "list[dict]" = []
    for r in ordered:
        for rd in rounds:
            if len(rd["matches"]) < per_round and r["home"] not in rd["teams"] \
                    and r["away"] not in rd["teams"]:
                rd["matches"].append(r)
                rd["teams"].update((r["home"], r["away"]))
                break
        else:
            rounds.append({"matches": [r], "teams": {r["home"], r["away"]}})

    # Number them chronologically by when the round actually starts.
    rounds.sort(key=lambda rd: min((m.get("date") or "9999-99-99") for m in rd["matches"]))
    for n, rd in enumerate(rounds, 1):
        for m in rd["matches"]:
            m["matchday"] = n

    expected = len(records) // per_round
    if len(rounds) <= expected + 2:
        if verbose:
            note = "exactly as expected" if len(rounds) == expected else f"expected {expected}"
            print(f"  matchday isn't in the feed — reconstructed {len(rounds)} rounds of up to "
                  f"{per_round} by date ({note}).")
        return records
    if verbose:
        print(f"  ! reconstruction produced {len(rounds)} rounds where {expected} were expected — "
              f"too fragmented to trust.")

    for r in records:
        r["matchday"] = None
    if verbose:
        print("  ! matchday isn't in the feed and no ordering recovers it — left empty rather "
              "than wrong. Run with --dump-sample to see the raw fields.")
    return records


def fetch_day_matches(day: date, verbose: bool = False) -> "list[dict]":
    """One day, every league — used when the season view isn't available."""
    data = _fetch_json(FOTMOB_DAY_URL.format(ymd=f"{day:%Y%m%d}"), retries=2)
    if not isinstance(data, dict):
        return []
    out = []
    for league in data.get("leagues") or []:
        if not _is_our_league(league):
            continue
        for m in league.get("matches") or []:
            rec = _match_from_json(m)
            if rec:
                out.append(rec)
    return out


def _iso_from_any(raw: str) -> str:
    """FotMob time as either 'DD.MM.YYYY HH:MM' (XML) or ISO-8601 (JSON) -> ISO-8601 UTC."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    iso = _parse_utc(raw)
    if iso:
        return iso
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return ""


def _is_cancelled(st: dict) -> bool:
    """FotMob's status.cancelled (postponed, abandoned or cancelled), or a reason that says so.
    Such a match is stored with status "C": never "not played yet" by mistake, never in the table."""
    if st.get("cancelled") or st.get("abandoned"):
        return True
    reason = st.get("reason") if isinstance(st.get("reason"), dict) else {}
    text = " ".join(str(reason.get(k) or "") for k in ("short", "shortKey", "long", "longKey")).lower()
    return any(w in text for w in ("abandon", "cancel", "postpon"))


def _record(mid: int, matchday, kickoff: str, home: str, away: str,
            home_id, away_id, status: str, hs, as_) -> dict:
    finished = status in ("F", "FT", "AET", "PEN", "FT_PEN")
    return {
        "fotmob_id": mid,
        "matchday": matchday,
        "date": kickoff[:10] or None,
        "kickoff_utc": kickoff,
        "home": _canon_team(home),
        "away": _canon_team(away),
        "home_id": home_id,
        "away_id": away_id,
        "home_score": int(hs) if finished and hs not in (None, "") else None,
        "away_score": int(as_) if finished and as_ not in (None, "") else None,
        "status": status,
        "finished": finished,
        **({"cancelled": True} if status == "C" else {}),
    }


def _from_xml(body: str) -> "list[dict] | None":
    """Parse the XML feed. None means 'this body isn't XML' (vs. [] = no La Liga that day)."""
    try:
        root = ET.fromstring(body)
    except Exception:
        return None
    out = []
    for league in root.iter("league"):
        if not _is_laliga(league):
            continue
        for m in league.iter("match"):
            try:
                mid = int(m.get("id") or "")
            except ValueError:
                continue
            try:
                matchday = int(m.get("stage")) if m.get("stage") else None
            except ValueError:
                matchday = None
            out.append(_record(mid, matchday, _iso_from_any(m.get("time", "")),
                               m.get("hTeam", ""), m.get("aTeam", ""),
                               m.get("hId"), m.get("aId"),
                               m.get("Status", "N"), m.get("hScore"), m.get("aScore")))
    return out


def _from_json(body: str) -> "list[dict] | None":
    """Parse the JSON form of the same endpoint — FotMob has flipped format before, and a
    silent format change is indistinguishable from 'no matches' unless we try both."""
    try:
        data = json.loads(body)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    out = []
    for league in data.get("leagues") or []:
        lid = str(league.get("primaryId") or league.get("id") or "")
        name = str(league.get("name", "")).strip().lower()
        if lid != str(FOTMOB_LEAGUE_ID) and name not in FOTMOB_LEAGUE_NAMES:
            continue
        for m in league.get("matches") or []:
            try:
                mid = int(m.get("id"))
            except (TypeError, ValueError):
                continue
            st = m.get("status") or {}
            rnd = m.get("round", m.get("roundName"))
            try:
                matchday = int(rnd) if str(rnd).strip().isdigit() else None
            except (TypeError, ValueError):
                matchday = None
            hs = as_ = None
            score = str(st.get("scoreStr") or "")
            if "-" in score:
                left, _, right = score.partition("-")
                hs, as_ = left.strip(), right.strip()
            home, away = m.get("home") or {}, m.get("away") or {}
            status = ("C" if _is_cancelled(st) else "F" if _is_finished(st, m)
                      else ("L" if st.get("started") else "N"))
            out.append(_record(mid, matchday, _iso_from_any(st.get("utcTime", "")),
                               home.get("name") or home.get("longName") or "",
                               away.get("name") or away.get("longName") or "",
                               home.get("id"), away.get("id"), status, hs, as_))
    return out


def sweep_window(season: str, existing: "list[dict] | None", start: str | None,
                 end: str | None, full: bool, days_ahead: int) -> "tuple[date, date]":
    """Which days to actually ask FotMob about.

    A full season is 300+ requests, which is silly for "what happened since last time".
    With a schedule already on disk we sweep from a few days before its last finished
    match to a fortnight out, and merge; ``--full`` forces the whole season window.
    """
    win_start, win_end = SEASON_WINDOWS.get(season, ("", ""))
    s = datetime.strptime(start or win_start, "%Y-%m-%d").date()
    e = datetime.strptime(end or win_end, "%Y-%m-%d").date()
    if start or end or full:
        return s, e
    today = date.today()
    played = [m.get("date") for m in (existing or []) if m.get("finished") and m.get("date")]
    if played:
        s = max(s, datetime.strptime(max(played), "%Y-%m-%d").date() - timedelta(days=3))
    e = min(e, today + timedelta(days=days_ahead))
    if e < s:
        e = s
    return s, e


def _in_future(m: dict) -> bool:
    try:
        ko = datetime.fromisoformat(m.get("kickoff_utc") or "")
    except ValueError:
        return False
    if ko.tzinfo is None:
        ko = ko.replace(tzinfo=timezone.utc)
    return ko > datetime.now(timezone.utc)


def merge_matches(old: "list[dict]", new: "list[dict]") -> "list[dict]":
    """Fold a partial sweep into what's already on disk — newer record wins per match id."""
    by_id = {m["fotmob_id"]: m for m in (old or [])}
    for m in new:
        prev = by_id.get(m["fotmob_id"])
        # Never let a "not started" re-read overwrite a result we already have — unless the
        # match now kicks off in the future: then the stored "result" came from a postponed
        # game (Rayo–Athletic 5868088 sat as a phantom 0-0 from 10 Oct until its 9 Dec replay).
        if prev and prev.get("finished") and not m.get("finished") and not _in_future(m):
            continue
        by_id[m["fotmob_id"]] = m
    return sorted(by_id.values(), key=lambda r: (r["matchday"] or 99,
                                                 r["kickoff_utc"] or "", r["fotmob_id"]))


# Candidate endpoints for "every match on date D". The old token-free XML feed
# (api.fotmob.com/matches?date=) turned into a LIVE-ONLY feed in 2026 — it answers with
# root <live>/<exmatches> listing just the games in play, ignoring ?date. --probe-endpoints
# tries the known alternatives from a machine that can actually reach them.
def _candidates(day: date) -> "list[tuple[str, str]]":
    ymd = f"{day:%Y%m%d}"
    iso = f"{day:%Y-%m-%d}"
    season = f"{day.year}/{day.year + 1}" if day.month >= 7 else f"{day.year - 1}/{day.year}"
    return [
        ("fotmob xml (current, live-only)", f"https://api.fotmob.com/matches?date={ymd}"),
        ("fotmob xml + all=true", f"https://api.fotmob.com/matches?date={ymd}&all=true"),
        ("fotmob xml + timezone", f"https://api.fotmob.com/matches?date={ymd}&timezone=Europe/Madrid"),
        ("fotmob site api", f"https://www.fotmob.com/api/matches?date={ymd}"),
        ("fotmob site api /data", f"https://www.fotmob.com/api/data/matches?date={ymd}"),
        ("fotmob league fixtures", f"https://www.fotmob.com/api/leagues?id={FOTMOB_LEAGUE_ID}"
                                   f"&season={season.replace('/', '%2F')}"),
        ("fotmob league fixtures /data", f"https://www.fotmob.com/api/data/leagues?id={FOTMOB_LEAGUE_ID}"
                                         f"&season={season.replace('/', '%2F')}"),
        ("espn scoreboard (token-free)",
         f"https://site.api.espn.com/apis/site/v2/sports/soccer/esp.1/scoreboard?dates={ymd}"),
        ("espn league schedule",
         f"https://site.api.espn.com/apis/site/v2/sports/soccer/esp.1/scoreboard?dates={ymd}&limit=100"),
        ("openfootball (static, no key)",
         f"https://raw.githubusercontent.com/openfootball/football.json/master/2026-27/es.1.json"),
    ]


def _describe(body: str) -> str:
    """One line saying what a response actually is, and whether La Liga is in it."""
    head = body.lstrip()[:1]
    if head == "<":
        try:
            root = ET.fromstring(body)
        except ET.ParseError:
            return f"HTML/other, {len(body)}b — starts {body.lstrip()[:60]!r}"
        leagues = [(str(l.get("id", "")), l.get("name", ""), len(list(l.iter("match"))))
                   for l in root.iter("league")]
        hit = [l for l in leagues if "liga" in l[1].lower() or l[0] == str(FOTMOB_LEAGUE_ID)]
        return (f"XML <{root.tag}>, {len(leagues)} league(s), {sum(l[2] for l in leagues)} match(es)"
                + (f" — LA LIGA FOUND: {hit}" if hit else " — no La Liga"))
    try:
        data = json.loads(body)
    except Exception:
        return f"neither XML nor JSON, {len(body)}b — starts {body.lstrip()[:60]!r}"
    if isinstance(data, dict) and "events" in data:                 # ESPN shape
        evs = data.get("events") or []
        sample = ""
        if evs:
            comps = (evs[0].get("competitions") or [{}])[0].get("competitors") or []
            names = " vs ".join(str((c.get("team") or {}).get("displayName", "?")) for c in comps[:2])
            sample = f" — e.g. {names} ({(evs[0].get('status') or {}).get('type', {}).get('detail', '')})"
        return f"JSON (ESPN), {len(evs)} event(s){sample}"
    if isinstance(data, dict) and "leagues" in data:
        lg = data.get("leagues") or []
        hit = [x.get("name") for x in lg if "liga" in str(x.get("name", "")).lower()]
        return f"JSON, {len(lg)} league(s)" + (f" — LA LIGA FOUND: {hit}" if hit else " — no La Liga")
    if isinstance(data, dict):
        keys = list(data)[:8]
        fixtures = data.get("matches") or data.get("fixtures") or []
        return f"JSON, keys {keys}" + (f", {len(fixtures)} match(es)" if fixtures else "")
    return f"JSON {type(data).__name__}, {len(body)}b"


def probe_endpoints(day_str: str) -> None:
    """Try every candidate source for one date and report what each returns."""
    day = datetime.strptime(day_str, "%Y-%m-%d").date()
    token = os.environ.get("FOTMOB_XMAS_TOKEN", "").strip()
    print(f"Probing sources for {day} (x-mas token: {'set' if token else 'not set'})\n")
    for label, url in _candidates(day):
        headers = {"User-Agent": _UA, "Accept": "application/json, text/xml, */*"}
        if token and "fotmob" in url:
            headers["x-mas"] = token
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=25) as r:
                body = r.read().decode("utf-8", "replace")
                print(f"  [{r.status}] {label}\n        {url}\n        {_describe(body)}")
        except Exception as exc:
            print(f"  [ERR] {label}\n        {url}\n        {type(exc).__name__}: {str(exc)[:120]}")
        print()


def debug_day(day_str: str) -> None:
    """Dump one day's raw feed: what shape it is, and every league in it.

    Reached for when a sweep reports "answered fine but no league <id>" — that message
    can't tell a renamed/re-numbered league from a changed document shape, and this can.
    """
    day = datetime.strptime(day_str, "%Y-%m-%d").date()
    body = _fetch_day(day)
    if not body:
        print(f"{day}: no response at all (network, or FotMob refused).")
        return
    print(f"{day}: {len(body)} bytes")
    print(f"  starts: {body[:200]!r}\n")

    rows: list[tuple[str, str, int]] = []
    try:
        root = ET.fromstring(body)
        print(f"  parsed as XML; root <{root.tag}>")
        leagues = list(root.iter("league"))
        if not leagues:
            tags: dict[str, int] = {}
            for el in root.iter():
                tags[el.tag] = tags.get(el.tag, 0) + 1
            print("  no <league> elements! element names present:")
            for tag, n in sorted(tags.items(), key=lambda kv: -kv[1])[:15]:
                print(f"    <{tag}> x{n}")
        for lg in leagues:
            rows.append((str(lg.get("id", "")), lg.get("name", ""), len(list(lg.iter("match")))))
    except ET.ParseError:
        try:
            data = json.loads(body)
        except Exception:
            print("  parsed as NEITHER XML nor JSON — the endpoint returned something else "
                  "(an HTML block page?). The 200 characters above are the clue.")
            return
        print(f"  parsed as JSON; top-level keys: {list(data)[:10]}")
        for lg in data.get("leagues") or []:
            rows.append((str(lg.get("primaryId") or lg.get("id") or ""),
                         str(lg.get("name", "")), len(lg.get("matches") or [])))

    if not rows:
        print("  no leagues in this response — try a date when a match was definitely played.")
        return
    print(f"\n  {len(rows)} league(s) listed. Ones that look Spanish:")
    hits = [r for r in rows if any(w in r[1].lower() for w in ("liga", "spain", "espa"))]
    for lid, name, n in hits or []:
        mark = "  <-- MATCHES our filter" if (lid == str(FOTMOB_LEAGUE_ID)
                                              or name.strip().lower() in FOTMOB_LEAGUE_NAMES) else ""
        print(f"    id={lid:<10} {name!r} · {n} match(es){mark}")
    if not hits:
        print("    (none) — first 25 leagues in the response:")
        for lid, name, n in rows[:25]:
            print(f"    id={lid:<10} {name!r} · {n} match(es)")
    print(f"\n  We currently accept id={FOTMOB_LEAGUE_ID} or name in {sorted(FOTMOB_LEAGUE_NAMES)}.")
    print("  Override with the LALIGA_FOTMOB_LEAGUE_ID environment variable.")


def build_schedule(season: str, start: str | None = None, end: str | None = None,
                   verbose: bool = True, existing: "list[dict] | None" = None,
                   full: bool = False, days_ahead: int = 14) -> list[dict]:
    if season not in SEASON_WINDOWS and not (start and end):
        raise SystemExit(f"Unknown season {season!r}; pass --start/--end or use one of "
                         f"{sorted(SEASON_WINDOWS)}")
    s, e = sweep_window(season, existing, start, end, full, days_ahead)

    by_id: dict[int, dict] = {}

    # 1. The season view: one request for the whole season, with round numbers.
    if not (start or end):
        for rec in fetch_season_matches(season, verbose):
            by_id[rec["fotmob_id"]] = rec

    # 2. Only if that came back empty, fall back to sweeping the window day by day.
    fetched = unreadable = with_league = 0
    sample = ""
    if not by_id:
        days = list(_daterange(s, e))
        if verbose:
            print(f"Sweeping {len(days)} days ({s} → {e}) for La Liga "
                  f"(league {FOTMOB_LEAGUE_ID}) …")
        for i, day in enumerate(days, 1):
            if verbose and (i % 25 == 0 or i == len(days)):
                print(f"  … {i}/{len(days)} days, {len(by_id)} matches so far")
            data = _fetch_json(FOTMOB_DAY_URL.format(ymd=f"{day:%Y%m%d}"), retries=2)
            recs = None
            if isinstance(data, dict):
                fetched += 1
                recs = []
                for lg in data.get("leagues") or []:
                    if _is_our_league(lg):
                        recs.extend(r for r in (_match_from_json(m) for m in lg.get("matches") or []) if r)
            else:
                # Last resort: the legacy endpoint, in case the site API is the one that moved.
                body = _fetch_day(day)
                if not body:
                    continue
                fetched += 1
                recs = _from_xml(body)
                if recs is None:
                    recs = _from_json(body)
                if recs is None:
                    unreadable += 1
                    sample = sample or body[:200].replace("\n", " ")
                    continue
            if recs:
                with_league += 1
            for rec in recs:
                prev = by_id.get(rec["fotmob_id"])
                if prev is None or (rec["finished"] and not prev["finished"]):
                    by_id[rec["fotmob_id"]] = rec

    if verbose and not by_id:
        print("\n⚠ No La Liga matches found in that window.")
        if unreadable:
            print(f"  {unreadable}/{fetched} responses were neither XML nor JSON — FotMob's feed "
                  f"format has changed. First response started with:\n    {sample}")
        elif not fetched:
            print("  Every request failed — no network, or FotMob is blocking this machine.")
            print("  Check what the sources return: --probe-endpoints YYYY-MM-DD")
        else:
            print(f"  {fetched} days answered fine but none listed league {FOTMOB_LEAGUE_ID} "
                  f"({'/'.join(sorted(FOTMOB_LEAGUE_NAMES))}). Either the fixtures aren't published "
                  f"yet, or the league id changed (set LALIGA_FOTMOB_LEAGUE_ID).")
    elif verbose and fetched:
        print(f"  ({with_league} of {fetched} answered days had La Liga matches)")

    matches = sorted(by_id.values(), key=lambda r: (r["matchday"] or 99,
                                                    r["kickoff_utc"] or "", r["fotmob_id"]))
    return matches


def _check_team_assets(matches: "list[dict]") -> None:
    """Warn about clubs with no colour or crest — promoted sides every August.

    Cheap to check here, and much cheaper than noticing it when a PNG renders grey or a
    crest 404s on the live site.
    """
    teams = sorted({t for m in matches for t in (m["home"], m["away"]) if t})
    if not teams:
        return
    try:
        sys.path.insert(0, str(_HERE.parent))
        from laliga.team_colors import LALIGA_TEAM_COLORS, _fold
        known = {_fold(k) for k in LALIGA_TEAM_COLORS}
        no_colour = [t for t in teams if _fold(t) not in known]
    except Exception as exc:
        print(f"  (couldn't read team colours: {exc})")
        no_colour = []
    crest_dir = _HERE.parent / "team_logos" / "laliga"
    have = {p.stem for p in crest_dir.glob("*.png")} if crest_dir.is_dir() else set()
    no_crest = [t for t in teams if t not in have]
    if no_colour:
        print(f"  ⚠ no team colour for: {', '.join(no_colour)}  "
              f"(add them to laliga/team_colors.py — the PNGs fall back to grey)")
    if no_crest:
        print(f"  ⚠ no local crest for: {', '.join(no_crest)}  "
              f"(run: py laliga/download_crests.py — the site falls back to FotMob's CDN)")
    if not (no_colour or no_crest):
        print(f"  colours + crests present for all {len(teams)} clubs.")


def _summarise(matches: list[dict]) -> None:
    finished = [m for m in matches if m["finished"]]
    teams: dict[str, int] = {}
    for m in finished:
        teams[m["home"]] = teams.get(m["home"], 0) + 1
        teams[m["away"]] = teams.get(m["away"], 0) + 1
    mds = sorted({m["matchday"] for m in matches if m["matchday"]})
    print("\n── Summary ─────────────────────────────────────────")
    print(f"  total matches : {len(matches)}")
    print(f"  finished      : {len(finished)}")
    print(f"  teams         : {len(teams)}")
    print(f"  matchdays     : {len(mds)} ({min(mds) if mds else '-'}–{max(mds) if mds else '-'})")
    if teams:
        gp = sorted(teams.items(), key=lambda kv: -kv[1])
        print(f"  games played  : max {gp[0][1]} ({gp[0][0]}), min {gp[-1][1]} ({gp[-1][0]})")
        off = [t for t, n in teams.items() if n != 38]
        if off and len(finished) >= 380:
            print(f"  ⚠ teams not on 38 games: {', '.join(sorted(off))}")


# ── Results safety net ────────────────────────────────────────────────────────────────────
# Late Nov 2026 FotMob stopped reporting new La Liga results to this script (Espanyol–Getafe on
# 30 Nov and all of matchday 15 stayed "not started" for days) while every run still exited 0
# and rewrote the old file, so nothing looked wrong. Two guards now:
#   1. a match still unfinished this long after kickoff gets its score from ESPN's public
#      scoreboard instead (score only; the FotMob id, matchday and kickoff stay as they were);
#   2. anything still overdue after that is listed and the script exits OVERDUE_RC, so
#      weekly_update.py logs "schedule rc=3" in PROGRESS.md instead of a silent rc=0.
RESULT_MARGIN = timedelta(hours=3)
OVERDUE_LOOKBACK = timedelta(days=21)
OVERDUE_RC = 3
ESPN_URL = ("https://site.api.espn.com/apis/site/v2/sports/soccer/esp.1/scoreboard"
            "?dates={day}&limit=100")
_NAME_NOISE = {"cf", "fc", "ud", "cd", "rcd", "sd", "rc", "ca", "sad", "club", "de", "la", "el",
               "deportivo", "balompie"}
_NAME_ALIASES = {"deportivo": {"coruna"}}


def _name_tokens(name: str) -> set:
    import unicodedata
    plain = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    plain = "".join(ch if ch.isalnum() else " " for ch in plain)
    toks = {t for t in plain.split() if len(t) > 1 and t not in _NAME_NOISE}
    # "Athletic Bilbao" / "Athletic Club" and "Atlético" / "Atletico de Madrid" collapse anyway;
    # keep "real" (see CLAUDE.md: stripping it scrambles the two Madrid clubs).
    # ESPN calls Deportivo de La Coruña just "Deportivo" (Alavés is "Alavés" there).
    return toks or _NAME_ALIASES.get(plain.strip()) or {plain.strip()}


def _name_sim(a: str, b: str) -> float:
    ta, tb = _name_tokens(a), _name_tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def overdue_matches(matches: "list[dict]", now: "datetime | None" = None) -> "list[dict]":
    """Fixtures that kicked off more than RESULT_MARGIN ago (within OVERDUE_LOOKBACK) and
    still have no result: the feed has not caught up, or the match was postponed."""
    now = now or datetime.now(timezone.utc)
    out = []
    for m in matches:
        if m.get("finished") or m.get("postponed") or not m.get("kickoff_utc"):
            continue
        try:
            ko = datetime.fromisoformat(m["kickoff_utc"])
        except ValueError:
            continue
        if ko.tzinfo is None:
            ko = ko.replace(tzinfo=timezone.utc)
        if now - OVERDUE_LOOKBACK <= ko <= now - RESULT_MARGIN:
            out.append(m)
    return out


def fill_from_espn(matches: "list[dict]", verbose: bool = True) -> int:
    """Give overdue fixtures their final score from ESPN's token-free scoreboard. Returns how
    many were filled. Matching is by date (±1 day) plus BOTH club names, so one loose name
    can't attach a result to the wrong fixture."""
    due = overdue_matches(matches)
    if not due:
        return 0
    # One request per day: the scoreboard answers 400 to a "dates=A-B" range (checked Dec 2026).
    want = set()
    for m in due:
        d = datetime.fromisoformat(m["kickoff_utc"]).date()
        want.update({d - timedelta(days=1), d, d + timedelta(days=1)})
    events, seen = [], set()
    for day in sorted(want):
        data = _fetch_json(ESPN_URL.format(day=f"{day:%Y%m%d}"), retries=2)
        for ev in ((data.get("events") or []) if isinstance(data, dict) else []):
            if ev.get("id") not in seen:
                seen.add(ev.get("id"))
                events.append(ev)
    if verbose:
        print(f"\n{len(due)} fixture(s) past kick-off with no result from FotMob; "
              f"asking ESPN ({len(events)} event(s) in that window) …")
    filled = 0
    for m in due:
        ko = datetime.fromisoformat(m["kickoff_utc"]).date()
        best, best_score = None, 0.0
        for ev in events:
            try:
                comp = ev["competitions"][0]
                ev_day = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).date()
                sides = {c["homeAway"]: c for c in comp["competitors"]}
                hn = sides["home"]["team"].get("displayName") or sides["home"]["team"].get("name")
                an = sides["away"]["team"].get("displayName") or sides["away"]["team"].get("name")
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            if abs((ev_day - ko).days) > 1:
                continue
            sh, sa = _name_sim(m["home"], hn), _name_sim(m["away"], an)
            if sh >= 0.5 and sa >= 0.5 and sh + sa > best_score:
                best, best_score = (ev, sides), sh + sa
        if not best:
            if verbose:
                print(f"  ? {m['home']} vs {m['away']} ({m['date']}): no ESPN match found")
            continue
        ev, sides = best
        stype = ((ev.get("status") or {}).get("type") or {})
        name = str(stype.get("name") or "").upper()
        if "POSTPONED" in name or "CANCELED" in name or "CANCELLED" in name:
            m["postponed"] = True
            if verbose:
                print(f"  ~ {m['home']} vs {m['away']}: ESPN lists it as {name.title()}")
            continue
        if not (stype.get("completed") or stype.get("state") == "post"):
            if verbose:
                print(f"  … {m['home']} vs {m['away']}: not final on ESPN yet ({stype.get('detail', name)})")
            continue
        try:
            hs, as_ = int(sides["home"]["score"]), int(sides["away"]["score"])
        except (KeyError, TypeError, ValueError):
            continue
        m.update(home_score=hs, away_score=as_, status="F", finished=True, result_source="espn")
        filled += 1
        if verbose:
            print(f"  ✓ {m['home']} {hs}-{as_} {m['away']}  (ESPN)")
    return filled


def main() -> None:
    ap = argparse.ArgumentParser(description="Build a La Liga season schedule from FotMob.")
    ap.add_argument("--season", default="2025-26", help="e.g. 2025-26 or 2026-27")
    ap.add_argument("--start", help="override sweep start YYYY-MM-DD")
    ap.add_argument("--end", help="override sweep end YYYY-MM-DD")
    ap.add_argument("--full", action="store_true",
                    help="sweep the whole season window instead of just what's new "
                         "(needed once per season to pull the complete fixture list)")
    ap.add_argument("--days-ahead", type=int, default=14,
                    help="how far past today to look for newly-listed fixtures (default 14)")
    ap.add_argument("--out", help="output path (default schedules/SCHEDULE_<season>.json)")
    ap.add_argument("--no-espn", action="store_true",
                    help="don't ask ESPN for the scores of matches FotMob hasn't finished")
    ap.add_argument("--debug-day", metavar="YYYY-MM-DD",
                    help="dump what the feed returns for one date, and every league in it, "
                         "then exit (use when a sweep finds nothing)")
    ap.add_argument("--dump-sample", action="store_true",
                    help="print one raw match object from the season payload (field names)")
    ap.add_argument("--probe-endpoints", metavar="YYYY-MM-DD",
                    help="try every known fixture source for one date and report what each "
                         "returns (use when the current feed has stopped listing fixtures)")
    args = ap.parse_args()

    if args.debug_day:
        debug_day(args.debug_day)
        return
    if args.probe_endpoints:
        probe_endpoints(args.probe_endpoints)
        return
    if args.dump_sample:
        dump_sample(args.season)
        return

    SCHED_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if args.out else SCHED_DIR / f"SCHEDULE_{args.season}.json"

    # Load what we already have: it decides where the sweep starts, and a partial sweep
    # must never drop the rest of the season.
    existing: list[dict] = []
    if out.exists():
        try:
            existing = json.loads(out.read_text(encoding="utf-8")).get("matches", []) or []
        except Exception as exc:
            print(f"! Could not read {out.name} ({exc}); treating it as empty.")
    if existing:
        print(f"{out.name}: {len(existing)} match(es) already known "
              f"({sum(1 for m in existing if m.get('finished'))} finished).")

    found = build_schedule(args.season, args.start, args.end, existing=existing,
                           full=args.full, days_ahead=args.days_ahead)
    matches = merge_matches(existing, found)
    if not found:
        print("\n⚠ FotMob returned no fixtures at all this run — the file below is the old one "
              "plus whatever ESPN can fill in.")
    if not args.start and not args.end and not args.no_espn:
        fill_from_espn(matches)
    added = len(matches) - len(existing)
    newly_finished = (sum(1 for m in matches if m.get("finished"))
                      - sum(1 for m in existing if m.get("finished")))
    _summarise(matches)
    _check_team_assets(matches)

    payload = {
        "season": args.season,
        "competition": "LaLiga",
        "fotmob_league_id": FOTMOB_LEAGUE_ID,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "matches": matches,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {len(matches)} matches → {out}"
          f"  (+{added} new fixture(s), +{newly_finished} new result(s) this run)")

    late = overdue_matches(matches)
    if late:
        print(f"\n✗ {len(late)} match(es) kicked off over {int(RESULT_MARGIN.total_seconds() // 3600)}h "
              f"ago and still have no result (FotMob {'returned nothing' if not found else 'has not updated them'}, "
              f"ESPN couldn't fill them):")
        for m in late:
            print(f"    {m['fotmob_id']}  MD{m.get('matchday')}  {m.get('kickoff_utc', '')[:16]}  "
                  f"{m['home']} vs {m['away']}")
        print("  Check the feed with --probe-endpoints YYYY-MM-DD.")
        sys.exit(OVERDUE_RC)


if __name__ == "__main__":
    main()
