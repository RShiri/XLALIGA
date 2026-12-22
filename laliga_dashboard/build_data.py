#!/usr/bin/env python3
"""Build data.js for the La Liga dashboard — one payload per season, from the FotMob
schedule (spine: fixtures/results/standings) plus any rich per-match scrapes.

Unlike the WC2026 builder (whose primary source was the rich scraped match JSONs), a
league is driven by its **schedule**: ``laliga/schedules/SCHEDULE_<season>.json`` already
carries every fixture with real scores + matchday (built token-free from FotMob by
``laliga/build_schedule.py``). Rich per-match data (xG, shots, events) is *layered on*
when present in ``laliga/matches/<season>/<fotmob_id>.json`` — the same files the browser
scrapers (``laliga/run_match.py`` / ``laliga/backfill.py``) produce. Matches with no rich
file still appear with their score/standings contribution; the xG lab simply fills in as
matches get deep-scraped.

Output: one self-contained ``data.js`` →
    window.LL_DATA = { "2025-26": {...}, "2026-27": {...} };
so the static site works by just opening index.html (no build step at view time).
"""
from __future__ import annotations

import os
import sys
import json
import glob
import shutil
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from laliga.shot_rules import team_counts  # noqa: E402
from xg_model import team_xg_from_events, team_ppda_from_events  # shared shot-extraction + xG (matches the PNGs)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHED_DIR = os.path.join(ROOT, "laliga", "schedules")
TEAM_STATS_DIR = os.path.join(ROOT, "laliga", "team_stats")  # FotMob season team stats (fetch_team_stats.py)
MATCH_DIR = os.environ.get("LALIGA_MATCH_DIR") or os.path.join(ROOT, "laliga", "matches")  # rich scrapes: <season>/<id>.json
PNG_DIRS = [os.path.join(ROOT, "laliga_png"), os.path.join(ROOT, "laliga", "output")]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.js")

FOTMOB_CREST = "https://images.fotmob.com/image_resources/logo/teamlogo/{id}.png"
CREST_DIR = os.path.join(ROOT, "team_logos", "laliga")


def _crest(team, team_id):
    """Prefer a locally downloaded crest (self-contained site); fall back to the CDN."""
    local = os.path.join(CREST_DIR, f"{team}.png")
    if os.path.exists(local):
        return f"../team_logos/laliga/{team}.png"
    return FOTMOB_CREST.format(id=team_id) if team_id else ""

# Canonical stat keys we surface (same set the WC dashboard used), mapped to how the
# scraper stores them in a rich match JSON's ``match_stats`` (nested {home,away} or flat).
_STAT_KEYS = {
    "xg": "xg", "shots": "shots", "sot": "shots_on_target",
    "possession": "possession", "passes": "passes_total",
    "pass_acc": "passes_accuracy", "big_chances": "big_chances_created",
    "big_missed": "big_chances_missed", "saves": "saves", "fouls": "fouls",
    "duels_won": "duels_won", "corners": "corners",
}


def _pair(ms, canonical):
    v = ms.get(canonical)
    if isinstance(v, dict):
        return [v.get("home"), v.get("away")]
    return [ms.get(canonical + "_home"), ms.get(canonical + "_away")]


def _stat_line(ms):
    line = {dst: _pair(ms, canon) for dst, canon in _STAT_KEYS.items()}
    if line["pass_acc"] == [None, None]:
        line["pass_acc"] = _pair(ms, "pass_accuracy")
    return line


def _find_png(season, fotmob_id):
    """Link to the PUBLISHED copy (laliga_png/, tracked) — a PNG that only exists in the
    git-ignored laliga/output/ works on localhost but 404s on GitHub Pages, so copy it into
    laliga_png/ here and always emit that path."""
    published, output = (os.path.join(d, f"{fotmob_id}.png") for d in PNG_DIRS)
    if not os.path.exists(published) and os.path.exists(output):
        try:
            os.makedirs(os.path.dirname(published), exist_ok=True)
            shutil.copy2(output, published)
        except OSError:
            return os.path.relpath(output, os.path.dirname(OUT)).replace("\\", "/")
    if os.path.exists(published):
        return os.path.relpath(published, os.path.dirname(OUT)).replace("\\", "/")
    return None


UNDERSTAT_CACHE_DIR = os.path.join(ROOT, "laliga", "understat_cache")
_understat_index_cache: dict[str, dict] = {}


def _team_key(name):
    """Same accent-fold + suffix-strip as laliga.understat._key, inlined so build_data.py
    doesn't have to import a module that pulls in Selenium at import time."""
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    for junk in ("cf ", "cd ", "rcd ", "ud ", "sd ", "deportivo ", " balompie", " club", "real ", "fc "):
        s = s.replace(junk, " ")
    return re.sub(r"[^a-z0-9]", "", s)


def _understat_index(season):
    """{(home_key, away_key): {h,a} xG} for a season, from laliga/understat_cache/<year>.json
    — a one-shot getLeagueData dump per season (py -m laliga.understat has no season-bulk CLI;
    the cache files are written by a one-off fetch script, see PROGRESS.md). Missing file =
    Understat comparison simply isn't available for that season yet (not an error)."""
    if season in _understat_index_cache:
        return _understat_index_cache[season]
    start_year = season.split("-")[0]
    path = os.path.join(UNDERSTAT_CACHE_DIR, f"{start_year}.json")
    idx = {}
    if os.path.exists(path):
        try:
            for m in json.load(open(path, encoding="utf-8")):
                if not m.get("isResult"):
                    continue
                hk, ak = _team_key(m["h"]["title"]), _team_key(m["a"]["title"])
                idx[(hk, ak)] = (float(m["xG"]["h"]), float(m["xG"]["a"]))
        except Exception:
            idx = {}
    _understat_index_cache[season] = idx
    return idx


def _understat_xg(season, home, away):
    idx = _understat_index(season)
    hk, ak = _team_key(home), _team_key(away)
    exact = idx.get((hk, ak))
    if exact:
        return exact
    # Fall back to substring overlap for naming variants an exact key misses — e.g.
    # Understat's "Deportivo La Coruna" (-> "lacoruna") vs the schedule's "Deportivo A
    # Coruna" (-> "acoruna"): different strings, but one contains the other.
    def ov(x, y):
        return bool(x) and bool(y) and (x in y or y in x)
    for (uh, ua), xg in idx.items():
        if ov(hk, uh) and ov(ak, ua):
            return xg
    return (None, None)


# Box entries come from the derived matches_detail/<id>.js (build_match_details.py runs first),
# which keeps every pass and take-on with start/end coords, normalised so each side attacks x=100.
DETAIL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "matches_detail")


def _in_box(x, y):
    """Opponent's penalty area in WhoScored 0-100 coords (attacking toward x=100)."""
    return x is not None and y is not None and x >= 83 and 21.1 <= y <= 78.9


def _box_entries(fotmob_id):
    """[home, away] box entries for one match, or None without a detail file. An entry is a
    completed open-play pass or a successful take-on that starts outside the opponent's box and
    ends inside it. Corners (taken from the flag, x>=99 at a touchline) are left out: they're set
    pieces, not a way of working the ball into the area."""
    path = os.path.join(DETAIL_DIR, f"{fotmob_id}.js")
    if not os.path.exists(path):
        return None
    try:
        raw = open(path, encoding="utf-8").read()
        d = json.loads(raw[raw.index("{"):raw.rstrip().rstrip(";").rindex("}") + 1])
    except Exception:
        return None
    out = {"home": 0, "away": 0}
    for p in d.get("passes") or []:
        if not p.get("ok") or p.get("team") not in out:
            continue
        if p.get("x", 0) >= 99 and (p.get("y", 50) <= 5 or p.get("y", 50) >= 95):
            continue                                   # corner kick
        if not _in_box(p.get("x"), p.get("y")) and _in_box(p.get("ex"), p.get("ey")):
            out[p["team"]] += 1
    for t in d.get("dribbles") or []:
        if t.get("ok") and t.get("team") in out and not _in_box(t.get("x"), t.get("y")) \
                and _in_box(t.get("ex"), t.get("ey")):
            out[t["team"]] += 1
    if not (d.get("passes") or d.get("dribbles")):
        return None
    return [out["home"], out["away"]]


def _goal_timeline(fotmob_id, hs, as_):
    """{"len": match length in minutes, "g": [[minute, 0=home|1=away], ...]} for one match, or None.

    Read from matches_detail/<id>.js (goals already credited to the side that benefits, so own
    goals count for the right team). app.js turns it into minutes leading / level / trailing and
    points won from losing positions. Kept only when the goals add up to the final score, so a
    half-scraped match can't skew the game-state table. WhoScored minutes run on through stoppage
    time (45+2 = 47), so the clock is approximate around half-time, which is fine for totals."""
    if hs is None or as_ is None:
        return None
    path = os.path.join(DETAIL_DIR, f"{fotmob_id}.js")
    if not os.path.exists(path):
        return None
    try:
        raw = open(path, encoding="utf-8").read()
        d = json.loads(raw[raw.index("{"):raw.rstrip().rstrip(";").rindex("}") + 1])
    except Exception:
        return None
    goals = [g for g in (d.get("goals") or []) if g.get("team") in ("home", "away")]
    if (sum(g["team"] == "home" for g in goals), sum(g["team"] == "away" for g in goals)) != (hs, as_):
        return None
    length = max(90, int(d.get("maxMin") or 90))
    out, last = [], 0
    for g in goals:                                   # list order is match order
        t = min(length, max(last, int(g.get("min") or 0)))
        out.append([t, 0 if g["team"] == "home" else 1])
        last = t
    return {"len": length, "g": out}


def _load_rich(season, fotmob_id):
    """Return the rich scraped match JSON for a fixture, or None."""
    for cand in (os.path.join(MATCH_DIR, season, f"{fotmob_id}.json"),
                 os.path.join(MATCH_DIR, f"{fotmob_id}.json")):
        if os.path.exists(cand):
            try:
                return json.load(open(cand, encoding="utf-8"))
            except Exception:
                return None
    return None


def build_matches(season, schedule):
    """Merge schedule fixtures with any rich scrape → the dashboard match list + crest map."""
    matches, crests = [], {}
    for f in schedule["matches"]:
        fid = f["fotmob_id"]
        home, away = f["home"], f["away"]
        if home not in crests:
            crests[home] = _crest(home, f.get("home_id"))
        if away not in crests:
            crests[away] = _crest(away, f.get("away_id"))

        hs, as_ = f.get("home_score"), f.get("away_score")
        stats = {k: [None, None] for k in _STAT_KEYS}
        xg_home = xg_away = None
        xg_estimated = False
        has_events = False
        sources = []

        xg_home_fotmob = xg_away_fotmob = None
        ppda_home = ppda_away = None

        rich = _load_rich(season, fid)
        if rich:
            ms = rich.get("match_stats") or {}
            stats = _stat_line(ms)
            # The stored counts of matches scraped before 2026-12-21 include blocked shots (and
            # outfield blocks as saves): count both again from the events. FotMob-only matches
            # carry FotMob's own numbers, which are right.
            if "whoscored" in (rich.get("_sources") or ["whoscored"]) and rich.get("events"):
                tc = team_counts(rich["events"], rich.get("home", {}).get("teamId"), rich.get("away", {}).get("teamId"))
                # Total shots: they also counted an own goal as a shot of the side that conceded it. As in
                # the scraper, FotMob's number is kept when it is the larger one.
                fm_sh = (rich.get("stats_by_source") or {}).get("fotmob", {}).get("shots") or {}
                stats["shots"] = [max(tc["shots"][s], fm_sh.get(s) or 0) for s in ("home", "away")]
                stats["sot"] = [tc["shots_on_target"]["home"], tc["shots_on_target"]["away"]]
                stats["saves"] = [tc["saves"]["home"], tc["saves"]["away"]]
            sources = rich.get("_sources", [])
            has_events = bool(rich.get("events"))
            # FotMob's own xG, kept aside BEFORE stats["xg"] below gets overwritten by our
            # model — so the Data tab can show all three sources side by side instead of
            # only ever seeing whichever one build_matches() picked as canonical.
            fm_xg = (rich.get("stats_by_source") or {}).get("fotmob", {}).get("xg") or {}
            xg_home_fotmob, xg_away_fotmob = fm_xg.get("home"), fm_xg.get("away")
            # The scraped WhoScored fulltime score is authoritative: FotMob's historical
            # feed occasionally reports a real result as 0-0 (seen in 2023-24 & 2024-25),
            # and a stale schedule spine can leave played matches scoreless. Prefer the rich
            # score whenever we have one; fall back to the schedule score only when a fixture
            # hasn't been deep-scraped yet.
            rich_hs = rich.get("home", {}).get("score")
            rich_as = rich.get("away", {}).get("score")
            if rich_hs is not None:
                hs = rich_hs
            if rich_as is not None:
                as_ = rich_as
            # Our own shot-based model is what every other xG on the site is built from —
            # the Match Centre scoreboard, the shot maps and the browser PNG export all sum
            # the SAME shot events build_match_details.py derives from this same raw match.
            # Prefer it here too whenever those events exist, so a match never shows two
            # different xG totals depending on which tab it's viewed from. FotMob's own
            # match_stats.xg (present even without a matchDetails token, unlike its shot-by-
            # shot data) is only used as a fallback, for a match that hasn't been deep-scraped
            # and has no shot events of ours to compute from.
            if rich.get("events"):
                ch, ca = team_xg_from_events(rich)
                if ch is not None:
                    xg_home, xg_away, xg_estimated = ch, ca, True
                    stats["xg"] = [xg_home, xg_away]
                ppda_home, ppda_away = team_ppda_from_events(rich)
            if xg_home is None or xg_away is None:
                xg_home, xg_away = stats["xg"][0], stats["xg"][1]

        # Postponed, abandoned or cancelled (schedule status "C"): never counts in the table,
        # even when a rich file holds the events of an abandoned game.
        cancelled = f.get("status") == "C" or bool(f.get("cancelled"))
        if cancelled:
            hs = as_ = None
        played = hs is not None and as_ is not None
        has_stats = stats["xg"][0] is not None or stats["shots"][0] is not None
        xg_home_understat = xg_away_understat = None
        if played:
            xg_home_understat, xg_away_understat = _understat_xg(season, home, away)
        matches.append({
            "id": str(fid),
            "fotmob_id": fid,
            "date": f.get("date") or "",
            "matchday": f.get("matchday"),
            "venue": (rich or {}).get("meta", {}).get("venue", "") if rich else "",
            "home": home, "away": away,
            "home_id": f.get("home_id"), "away_id": f.get("away_id"),
            "hs": hs, "as": as_,
            "played": played,
            "upcoming": not played,
            **({"cancelled": True} if cancelled else {}),
            "kickoff": f.get("kickoff_utc") or "",
            "has_stats": bool(has_stats),
            "has_events": has_events,
            "xg_home": xg_home, "xg_away": xg_away,
            "xg_estimated": xg_estimated,
            "xg_home_fotmob": xg_home_fotmob, "xg_away_fotmob": xg_away_fotmob,
            "xg_home_understat": xg_home_understat, "xg_away_understat": xg_away_understat,
            "png": _find_png(season, fid),
            "stats": stats,
            "sources": sources,
            "ppda_home": ppda_home, "ppda_away": ppda_away,
            "box": _box_entries(fid) if (played and has_events) else None,
            "gt": _goal_timeline(fid, hs, as_) if played else None,
        })
    return matches, crests


def rank_rows(rows, matches):
    """The table's order by the league's rules: points, then the games between the clubs that are level
    (points, then goal difference) once all of those are played, again among any of them still level
    when three or more were level, then goal difference, goals for, name.
    The site applies the same rule in site/util.js RS_U.rank() (projection, position race)."""
    overall = lambda r: (-r["GD"], -r["GF"], r["team"])

    def own_games(level):
        """The level clubs in the order of the games between them. When that small table still leaves
        some of them level (three or more were level), those apply it again among themselves alone
        (two clubs: their own two games) before goal difference decides."""
        n = len(level)
        if n < 2:
            return level
        own = {r["team"]: [0, 0] for r in level}            # points, goal difference
        games = [m for m in matches if m["played"] and m["home"] in own and m["away"] in own]
        if len(games) < n * (n - 1):
            return level                                    # not all played yet: goal difference
        for m in games:
            d = m["hs"] - m["as"]
            h, a = own[m["home"]], own[m["away"]]
            h[0] += 3 if d > 0 else 1 if d == 0 else 0
            a[0] += 3 if d < 0 else 1 if d == 0 else 0
            h[1] += d
            a[1] -= d
        key = lambda r: (-own[r["team"]][0], -own[r["team"]][1])
        level = sorted(level, key=lambda r: key(r) + overall(r))
        res, i = [], 0
        while i < n:
            j = i + 1
            while j < n and key(level[j]) == key(level[i]):
                j += 1
            res += own_games(level[i:j]) if 1 < j - i < n else level[i:j]
            i = j
        return res

    rows = sorted(rows, key=lambda r: (-r["Pts"],) + overall(r))
    out, i = [], 0
    while i < len(rows):
        j = i + 1
        while j < len(rows) and rows[j]["Pts"] == rows[i]["Pts"]:
            j += 1
        out += own_games(rows[i:j])
        i = j
    return out


def compute_standings(matches):
    """Single 20-team league table from finished results, ranked by the league's rules (rank_rows)."""
    T = {}
    for m in matches:
        if not m["played"]:
            continue
        h, a, hs, as_ = m["home"], m["away"], m["hs"], m["as"]
        for t in (h, a):
            T.setdefault(t, dict(team=t, P=0, W=0, D=0, L=0, GF=0, GA=0, GD=0, Pts=0, form=[],
                                 ppda_sum=0.0, ppda_n=0))
        H, A = T[h], T[a]
        if m.get("ppda_home") is not None:
            H["ppda_sum"] += m["ppda_home"]; H["ppda_n"] += 1
        if m.get("ppda_away") is not None:
            A["ppda_sum"] += m["ppda_away"]; A["ppda_n"] += 1
        H["P"] += 1; A["P"] += 1
        H["GF"] += hs; H["GA"] += as_; A["GF"] += as_; A["GA"] += hs
        if hs > as_:
            H["W"] += 1; H["Pts"] += 3; A["L"] += 1; H["form"].append(["W", m]); A["form"].append(["L", m])
        elif hs < as_:
            A["W"] += 1; A["Pts"] += 3; H["L"] += 1; A["form"].append(["W", m]); H["form"].append(["L", m])
        else:
            H["D"] += 1; A["D"] += 1; H["Pts"] += 1; A["Pts"] += 1
            H["form"].append(["D", m]); A["form"].append(["D", m])
    # Make sure every team that has a fixture appears, even with 0 played.
    for m in matches:
        for t in (m["home"], m["away"]):
            T.setdefault(t, dict(team=t, P=0, W=0, D=0, L=0, GF=0, GA=0, GD=0, Pts=0, form=[],
                                 ppda_sum=0.0, ppda_n=0))
    rows = list(T.values())
    for r in rows:
        r["GD"] = r["GF"] - r["GA"]
        # last-5 form (most recent first), by kickoff order
        r["form"] = [fm[0] for fm in sorted(r["form"], key=lambda x: x[1].get("kickoff") or x[1]["date"])][-5:]
        # PPDA: season average of the per-match values (a rate stat, not a sum).
        r["ppda"] = round(r["ppda_sum"] / r["ppda_n"], 2) if r["ppda_n"] else None
        del r["ppda_sum"], r["ppda_n"]
    rows = rank_rows(rows, matches)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def build_xg_records(matches):
    recs = []
    for m in matches:
        if not m["played"] or m["xg_home"] is None or m["xg_away"] is None:
            continue
        recs.append(dict(team=m["home"], opp=m["away"], gf=m["hs"], ga=m["as"],
                         xgf=round(m["xg_home"], 2), xga=round(m["xg_away"], 2), home=True, date=m["date"]))
        recs.append(dict(team=m["away"], opp=m["home"], gf=m["as"], ga=m["hs"],
                         xgf=round(m["xg_away"], 2), xga=round(m["xg_home"], 2), home=False, date=m["date"]))
    return recs


def build_distance(season, schedule):
    """Avg km covered per match, per club, from laliga/team_stats/DISTANCE_<season>.json (FotMob's
    "Total distance per match" team stat — tracking data, so no event scrape can derive it).
    Rows are keyed back to the schedule's team names by FotMob team id, so a club FotMob
    spells differently in its stats feed still lines up with the standings. None if absent."""
    path = os.path.join(TEAM_STATS_DIR, f"DISTANCE_{season}.json")
    if not os.path.exists(path):
        return None
    raw = json.load(open(path, encoding="utf-8"))
    by_id = {}
    for f in schedule.get("matches", []):
        by_id[str(f.get("home_id"))] = f["home"]
        by_id[str(f.get("away_id"))] = f["away"]
    rows = [{"team": by_id.get(str(r.get("team_id")), r["team"]), "km": r["km"], "mp": r.get("matches")}
            for r in raw.get("teams", []) if r.get("km") is not None]
    rows.sort(key=lambda r: -r["km"])
    return {"stat": raw.get("stat"), "fetched": (raw.get("fetched_utc") or "")[:10], "teams": rows}


def build_season(season):
    path = os.path.join(SCHED_DIR, f"SCHEDULE_{season}.json")
    if not os.path.exists(path):
        return None
    schedule = json.load(open(path, encoding="utf-8"))
    if not schedule.get("matches"):
        # Empty (e.g. 26/27 before fixtures release) — render a "not started" shell.
        return {"season": season, "status": "not_started", "counts": {},
                "standings": [], "matches": [], "xgRecords": [], "crests": {}, "teams": []}

    matches, crests = build_matches(season, schedule)
    standings = compute_standings(matches)
    xg_records = build_xg_records(matches)
    played = [m for m in matches if m["played"]]
    with_xg = [m for m in played if m["xg_home"] is not None]
    mds = [m["matchday"] for m in matches if m["matchday"]]
    cur_md = max((m["matchday"] for m in played if m["matchday"]), default=0)
    return {
        "season": season,
        "status": "in_progress" if played and len(played) < len(matches) else
                  ("finished" if played else "not_started"),
        "counts": {
            "total": len(matches), "played": len(played), "with_xg": len(with_xg),
            "teams": len(standings), "matchdays": max(mds) if mds else 0,
            "current_matchday": cur_md,
        },
        "standings": standings,
        "matches": matches,
        "xgRecords": xg_records,
        "crests": crests,
        "teams": sorted(r["team"] for r in standings),
        "distance": build_distance(season, schedule),
    }


def _default_season(seasons):
    """Newest season with at least one played match; else the newest we have."""
    played = [s for s in sorted(seasons) if (seasons[s].get("counts") or {}).get("played")]
    return (played or sorted(seasons))[-1]


def main():
    seasons = {}
    for season in ("2022-23", "2023-24", "2024-25", "2025-26", "2026-27"):
        s = build_season(season)
        if s is not None:
            seasons[season] = s
    if not seasons:
        raise SystemExit("No schedules found in " + SCHED_DIR + " — run laliga/build_schedule.py first.")

    payload = {
        "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        # Land on the newest season that has a played match — a new season takes over
        # the moment it kicks off, instead of the site sitting on last year forever.
        "defaultSeason": _default_season(seasons),
        "seasons": seasons,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("// AUTO-GENERATED by build_data.py — do not edit by hand.\n")
        fh.write("window.LL_DATA = ")
        json.dump(payload, fh, ensure_ascii=False, indent=1)
        fh.write(";\n")
    print(f"Wrote {OUT}")
    for season, s in seasons.items():
        c = s.get("counts", {})
        print(f"  {season}: {c.get('played',0)}/{c.get('total',0)} played, "
              f"{c.get('with_xg',0)} with xG, {c.get('teams',0)} teams, status={s['status']}")


if __name__ == "__main__":
    main()
