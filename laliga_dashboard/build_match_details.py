#!/usr/bin/env python3
"""Build per-match detail files for the interactive match dashboard.

For every match that has WhoScored events, extract the full shot list (with the
same xG model as the PNG renderer), every pass with its end coordinates, the goal
timeline and the line-ups. Each match is written to matches_detail/<id>.js as

    window.MATCH_DETAIL = {...}

so match.html can load one game via a plain <script> tag (works on file:// too).

Usage:
    py laliga_dashboard/build_match_details.py            # build all
    (the renderer hook calls build_one(match_data) for the game it just rendered)
"""
import json
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from laliga import assist_rules  # noqa: E402
from laliga.shot_rules import is_blocked, is_keeper_save, is_on_target, final_score  # noqa: E402
from xg_model import (SHOT_TYPES, shot_xg, match_xg_by_event, match_xgot_by_event,
                      player_full_name, ascii_name, is_shootout, player_xa_from_events)

# raw scrapes are git-ignored and absent in this clone; LALIGA_MATCH_DIR lets a
# rebuild point at the dev copy (Desktop\XWORLDCUPTWIT\laliga\matches)
MATCH_DIR = os.environ.get("LALIGA_MATCH_DIR") or os.path.join(ROOT, "laliga", "matches")
OUT_DIR = os.path.join(HERE, "matches_detail")

NAME_MAP = {
    "European Play-Off A": "Bosnia and Herzegovina",
    "European Play-Off B": "Sweden",
    "European Play-Off C": "Turkiye",
    "European Play-Off D": "Czechia",
    "FIFA Play-Off Tournament 2": "Iraq",
}


import re as _re
# La Liga saves matches by FotMob id (e.g. 4837113.json); the WC pipeline used
# date_Home_vs_Away.json. Accept either, excluding the scraper's match_<id>_cache.json.
_MATCH_NAME_RE = _re.compile(r"^(\d+|\d{4}_\d{2}_\d{2}_.+_vs_.+)$")


def is_match_file(path):
    """True for real match JSONs (YYYY_MM_DD_Home_vs_Away.json), excluding the
    scraper's WhoScored cache files (match_<id>_cache.json) that share the folder."""
    return bool(_MATCH_NAME_RE.match(os.path.basename(path)[:-5]))


def norm(name):
    return NAME_MAP.get(name, name)


# Team names must match the schedule spine (laliga/schedules/SCHEDULE_<season>.json):
# WhoScored spells some clubs with accents ("Atlético Madrid") where the schedule doesn't,
# or vice versa, and a raw file's spelling depends on which scraper saved it. Mixed
# spellings split a club in two in the Team Lab / Player Lab, so every builder takes the
# schedule's name for the match (by FotMob id), else an accent-folded match to a schedule name.
SCHEDULE_DIR = os.path.join(ROOT, "laliga", "schedules")
_SCHED = None  # (fotmob_id -> (home, away), folded name -> schedule name)


def _fold(name):
    import unicodedata
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return _re.sub(r"[^a-z0-9]", "", s)   # keeps "real": never collapse the two Madrid clubs


def _schedule_names():
    global _SCHED
    if _SCHED is None:
        by_id, by_fold = {}, {}
        for path in sorted(glob.glob(os.path.join(SCHEDULE_DIR, "SCHEDULE_*.json"))):  # newest last wins
            try:
                with open(path, encoding="utf-8") as fh:
                    matches = json.load(fh).get("matches", [])
            except (OSError, ValueError, AttributeError):
                continue
            for m in matches:
                h, a = m.get("home"), m.get("away")
                if m.get("fotmob_id") is not None and h and a:
                    by_id[str(m["fotmob_id"])] = (h, a)
                for n in (h, a):
                    if n:
                        by_fold[_fold(n)] = n
        _SCHED = (by_id, by_fold)
    return _SCHED


_SCHED_DATES = None


def schedule_date(match_id):
    """The fixture's date in our schedule (by FotMob id), or None. A raw file's meta date can be
    the round's nominal date instead of the day the match was played."""
    global _SCHED_DATES
    if _SCHED_DATES is None:
        _SCHED_DATES = {}
        for path in sorted(glob.glob(os.path.join(SCHEDULE_DIR, "SCHEDULE_*.json"))):
            try:
                with open(path, encoding="utf-8") as fh:
                    matches = json.load(fh).get("matches", [])
            except (OSError, ValueError, AttributeError):
                continue
            for m in matches:
                if m.get("fotmob_id") is not None and m.get("date"):
                    _SCHED_DATES[str(m["fotmob_id"])] = str(m["date"])[:10]
    return _SCHED_DATES.get(str(match_id)) if match_id is not None else None


def team_name(match_id, side, raw_name):
    """Canonical (schedule) name for one side of a match. ``side`` is "home"/"away"."""
    by_id, by_fold = _schedule_names()
    pair = by_id.get(str(match_id)) if match_id is not None else None
    if pair and _fold(pair[0 if side == "home" else 1]) == _fold(raw_name):
        return pair[0 if side == "home" else 1]
    name = norm(raw_name)
    return by_fold.get(_fold(name), name)


def _team_color(name):
    try:
        from laliga.team_colors import get_team_colors
        c = get_team_colors(name, fallback_home=True)
        return c.get("primary", "#4ea1ff")
    except Exception:
        return "#4ea1ff"


def _match_extras(match_data):
    """Per-playerId goals, assists, cards and sub on/off minutes from events."""
    goals, yellow, red, on_min, off_min, sent_min = {}, {}, {}, {}, {}, {}
    end_min = 90
    for e in match_data.get("events", []):
        if is_shootout(e):
            continue  # shootout kicks aren't goals and must not extend the timeline
        m = e.get("minute") or 0
        if m > end_min:
            end_min = m
        pid = e.get("playerId")
        if pid is None:
            continue
        t = e.get("type", {}).get("displayName", "")
        quals = {q.get("type", {}).get("displayName", "") for q in e.get("qualifiers", [])}
        if t == "Goal" and not (e.get("isOwnGoal") or "OwnGoal" in quals):
            goals[pid] = goals.get(pid, 0) + 1
        if t == "Card":
            if "Red" in quals or "SecondYellow" in quals:
                red[pid] = red.get(pid, 0) + 1
                sent_min.setdefault(pid, m)   # sent off: no more minutes from here
                if "SecondYellow" in quals:
                    yellow[pid] = yellow.get(pid, 0) + 1
            elif "Yellow" in quals:
                yellow[pid] = yellow.get(pid, 0) + 1
        if t == "SubstitutionOn":
            on_min[pid] = m
        elif t == "SubstitutionOff":
            off_min[pid] = m
    return dict(goals=goals, assists=assist_rules.assists(match_data), yellow=yellow, red=red,
                on_min=on_min, off_min=off_min, sent_min=sent_min, end_min=end_min)


def player_minutes(pid, started, ex):
    """Minutes on the pitch: from kick-off (a starter) or coming on (a substitute) until the
    player was substituted off, sent off (red or second yellow card) or the match ended.
    A substitute who was later taken off gets (off - on); 0 for a player who never came on."""
    on = 0 if started else ex["on_min"].get(pid)
    if on is None:
        return 0
    end = ex["end_min"]
    for m in (ex["off_min"].get(pid), (ex.get("sent_min") or {}).get(pid)):
        if m is not None and m < end:
            end = m
    return max(0, end - on)


def _player_rating(p):
    rd = (p.get("stats") or {}).get("ratings") or {}
    if not rd:
        return None
    try:
        return round(float(list(rd.values())[-1]), 1)
    except (TypeError, ValueError):
        return None


def _fotmob_photo_lookup(match_data):
    """(side, normalized surname) -> FotMob player id, for headshot URLs
    (images.fotmob.com/image_resources/playerimages/<id>.png).

    Same matching approach as build_players.py's version of this (kept separate: this
    one only needs a single match's worth of ids, not season aggregation). A surname
    that appears more than once on the same side in this match is dropped rather than
    guessed at: a wrong photo is worse than a missing one."""
    counts, ids = {}, {}
    for entry in match_data.get("_fotmob_player_ids") or []:
        fmid = entry.get("fotmob_id")
        if fmid is None:
            continue
        key = (entry.get("team"), _norm_player(entry.get("player")))
        counts[key] = counts.get(key, 0) + 1
        ids[key] = fmid
    return {k: v for k, v in ids.items() if counts[k] == 1}


def _lineup(side, ex, xg_map=None, xa_map=None, side_label=None, photo_lookup=None):
    xg_map = xg_map or {}
    xa_map = xa_map or {}
    photo_lookup = photo_lookup or {}
    starters, subs = [], []
    for p in side.get("players", []):
        pid = p.get("playerId")
        starter = bool(p.get("isFirstEleven"))
        on_m = ex["on_min"].get(pid)
        off_m = ex["off_min"].get(pid)
        mins = player_minutes(pid, starter, ex)   # minutes played
        fmid = photo_lookup.get((side_label, _norm_player(p.get("name", ""))))
        entry = {
            "num": p.get("shirtNo"),
            "name": ascii_name(p.get("name", "")),
            "photo": (f"https://images.fotmob.com/image_resources/playerimages/{fmid}.png"
                      if fmid else None),
            "pos": p.get("position", ""),
            "motm": bool(p.get("isManOfTheMatch")),
            "rating": _player_rating(p),
            "g": ex["goals"].get(pid, 0),
            "a": ex["assists"].get(pid, 0),
            "xg": round(xg_map.get(pid, 0.0), 2),
            "xa": round(xa_map.get(pid, 0.0), 2),
            "yc": ex["yellow"].get(pid, 0),
            "rc": ex["red"].get(pid, 0),
            "on": on_m,
            "off": off_m,
            "mins": max(0, mins),
        }
        (starters if starter else subs).append(entry)
    # only keep subs that actually came on
    subs = [s for s in subs if s["on"] is not None]
    subs.sort(key=lambda s: s["on"])
    return {"starters": starters, "subs": subs}


_SHOOTOUT_OUTCOME = {
    "Goal": "goal",
    "SavedShot": "saved",
    "MissedShots": "missed",
    "ShotOnPost": "post",
}


def _shootout(match_data, side_of):
    """Per-kick penalty-shootout list (empty for games without a shootout).

    Each kick carries the goal-mouth landing spot (GoalMouthY/Z qualifiers) so the
    dashboard can plot where every penalty was placed inside the goal frame and which
    were scored / saved / missed. The opposing keeper is linked to saved kicks via the
    WhoScored OppositeRelatedEvent qualifier on the Save/PenaltyFaced event."""
    events = match_data.get("events", [])
    sh_events = [e for e in events if is_shootout(e)]
    if not sh_events:
        return []
    # eventId of the shooter -> keeper who faced (and saved) it
    keeper_by_shot = {}
    for e in sh_events:
        t = e.get("type", {}).get("displayName", "")
        if t not in ("Save", "PenaltyFaced") or e.get("playerId") is None:
            continue
        for q in e.get("qualifiers", []):
            if q.get("type", {}).get("displayName") == "OppositeRelatedEvent":
                keeper_by_shot[str(q.get("value"))] = player_full_name(match_data, e.get("playerId"))
    pens, order = [], 0
    for e in sh_events:
        t = e.get("type", {}).get("displayName", "")
        if t not in _SHOOTOUT_OUTCOME:
            continue
        side = side_of.get(e.get("teamId"))
        if side is None:
            continue
        gy = gz = None
        for q in e.get("qualifiers", []):
            dn = q.get("type", {}).get("displayName")
            try:
                if dn == "GoalMouthY":
                    gy = round(float(q.get("value")), 1)
                elif dn == "GoalMouthZ":
                    gz = round(float(q.get("value")), 1)
            except (TypeError, ValueError):
                pass
        order += 1
        pens.append({
            "team": side,
            "order": order,
            "player": player_full_name(match_data, e.get("playerId")),
            "outcome": _SHOOTOUT_OUTCOME[t],
            "gy": gy,
            "gz": gz,
            "keeper": keeper_by_shot.get(str(e.get("eventId"))),
        })
    return pens


def find_png(match_id):
    """Relative path (from the dashboard folder) to the rendered infographic, or None.

    Always emits the published LaLiga path (where the deploy copies the PNG),
    even when the file currently only exists in the git-ignored laliga/output. A
    fresh auto-deploy regenerates data.js *before* the PNG reaches LaLiga,
    so returning the output/ path here would 404 the Infographic link on the live
    site. The PNG is checked in both places only to decide whether the match has a
    render at all."""
    published = os.path.join("laliga_png", match_id + ".png")
    for rel in (published, os.path.join("laliga", "output", match_id + ".png")):
        if os.path.exists(os.path.join(ROOT, rel)):
            return "../" + published.replace("\\", "/")
    return None


def _norm_player(name):
    """Loose match key for a player name across providers (accents/case/whitespace
    differ — e.g. WhoScored's 'Kylian Mbappe' vs FotMob's 'K. Mbappe' vs Understat's
    'Kylian Mbappe'). Keeps only the last token (surname), which is what actually
    varies least across the three providers' naming conventions."""
    a = ascii_name(name or "").lower().strip()
    parts = [p for p in a.replace(".", " ").split() if p]
    return parts[-1] if parts else a


def _cross_provider_xg_buckets(match_data):
    """(team, normalized_surname, minute) -> [xg, xg, ...] for FotMob and Understat,
    plus FotMob's per-shot xGOT (expected goals on target) in the same key space.

    No shared shot id exists across providers, so shots are matched by team + player
    surname + minute — best-effort, not guaranteed 1:1 (two shots by the same player
    in the same minute will match in scrape order). Callers pop() from each bucket so
    a source shot is never assigned to more than one real shot. fm_buckets and
    fm_xgot_buckets are built from the same _fotmob_shots list in the same order, so
    popping both for the same real shot always pulls from the same source entry."""
    fm_buckets, us_buckets, fm_xgot_buckets = {}, {}, {}
    for s in match_data.get("_fotmob_shots") or []:
        key = (s.get("team"), _norm_player(s.get("player")), s.get("min", 0))
        fm_buckets.setdefault(key, []).append(s.get("xg"))
        fm_xgot_buckets.setdefault(key, []).append(s.get("xgot"))
    us = (match_data.get("_understat") or {}).get("shots") or {}
    for side_key, side in (("h", "home"), ("a", "away")):
        for s in us.get(side_key) or []:
            try:
                minute = int(float(s.get("minute", 0)))
                xg = float(s.get("xG"))
            except (TypeError, ValueError):
                continue
            key = (side, _norm_player(s.get("player")), minute)
            us_buckets.setdefault(key, []).append(round(xg, 4))
    return fm_buckets, us_buckets, fm_xgot_buckets


def _pop_xg(buckets, team, player, minute):
    """Best-effort lookup: exact minute first, then +-1' (added time / rounding
    differences between providers are common on the same real shot)."""
    key = (team, _norm_player(player), minute)
    vals = buckets.get(key)
    if not vals:
        for m in (minute - 1, minute + 1):
            vals = buckets.get((team, _norm_player(player), m))
            if vals:
                break
    return vals.pop(0) if vals else None


def extract(match_data):
    """Build the detail dict for one match (assumes it has events)."""
    home, away = match_data.get("home", {}), match_data.get("away", {})
    hid, aid = home.get("teamId"), away.get("teamId")
    side_of = {hid: "home", aid: "away"}
    ex = _match_extras(match_data)
    assist_passes = assist_rules.assist_passes(match_data)
    # per-player shot xG + expected assists (xA) for the line-up cards.
    # Score the match's shots once (v3 needs whole-match context), look up per shot.
    xa_map = player_xa_from_events(match_data)
    xg_by_event = match_xg_by_event(match_data)
    xgot_by_event = match_xgot_by_event(match_data)
    xg_map = {}
    for _ev in match_data.get("events", []):
        _t = _ev.get("type", {})
        if not isinstance(_t, dict) or _t.get("displayName") not in SHOT_TYPES:
            continue
        if is_shootout(_ev) or _ev.get("playerId") is None:
            continue
        _xg, _ = shot_xg(_ev, xg_by_event)
        xg_map[_ev["playerId"]] = xg_map.get(_ev["playerId"], 0.0) + _xg

    # Receiver of each successful pass = the next same-team successful event's player
    # (mirrors the renderer's pass-network method). Keyed by event index.
    events = match_data.get("events", [])
    receiver = {}
    for i, ev in enumerate(events):
        t = ev.get("type", {})
        if not isinstance(t, dict) or t.get("displayName") != "Pass":
            continue
        if ev.get("outcomeType", {}).get("displayName") != "Successful":
            continue
        tid = ev.get("teamId")
        for j in range(i + 1, min(i + 6, len(events))):
            nxt = events[j]
            if nxt.get("teamId") != tid:
                break
            if nxt.get("outcomeType", {}).get("displayName") == "Successful" \
                    and nxt.get("playerId") is not None:
                receiver[i] = player_full_name(match_data, nxt.get("playerId"))
                break

    fm_xg_buckets, us_xg_buckets, fm_xgot_buckets = _cross_provider_xg_buckets(match_data)
    shots, passes, goals, dribbles, saves = [], [], [], [], []
    max_min = 0
    for _i, ev in enumerate(events):
        tid = ev.get("teamId")
        side = side_of.get(tid)
        if side is None:
            continue
        if is_shootout(ev):
            continue  # penalty shootout — exclude its kicks from shots/goals/maps/timeline
        tname = ev.get("type", {})
        tname = tname.get("displayName") if isinstance(tname, dict) else ""
        minute = ev.get("minute", 0)
        if minute and minute > max_min:
            max_min = minute

        if tname in SHOT_TYPES:
            ev_quals = {q.get("type", {}).get("displayName", "") for q in ev.get("qualifiers", [])}
            is_own_goal = bool(ev.get("isOwnGoal")) or ("OwnGoal" in ev_quals)
            if tname == "Goal" and is_own_goal:
                # Own goal: counts for the OPPONENT (the beneficiary), and is NOT a shot
                # by either side. The raw event sits at the scorer's own-goal end with the
                # conceding team's id, which previously credited the wrong team and drew a
                # cross-pitch line on the All Goals Map. Record a goal-timeline entry for the
                # opponent and skip the shot list so shot maps / xG / All Goals Map stay clean.
                goals.append({
                    "team": "away" if side == "home" else "home",
                    "min": minute,
                    "scorer": player_full_name(match_data, ev.get("playerId")),
                    "assist": None,
                    "pen": False,
                    "own": True,
                    # coords mirrored 180° into the beneficiary's frame so the All Goals
                    # Map plots the own goal at the end they were attacking (not across it)
                    "x": round(100 - ev.get("x", 0), 1),
                    "y": round(100 - ev.get("y", 0), 1),
                })
                continue
            xg, meta = shot_xg(ev, xg_by_event)
            # goal-mouth landing spot (where the shot crossed/was aimed at the goal line):
            # GoalMouthY = across the goal, GoalMouthZ = height. Powers the on-target
            # "where in the goal" map. Absent on some events → null.
            gy = gz = None
            for q in ev.get("qualifiers", []):
                dn = q.get("type", {}).get("displayName")
                try:
                    if dn == "GoalMouthY":
                        gy = round(float(q.get("value")), 1)
                    elif dn == "GoalMouthZ":
                        gz = round(float(q.get("value")), 1)
                except (TypeError, ValueError):
                    pass
            shot_player = player_full_name(match_data, ev.get("playerId"))
            shots.append({
                "team": side,
                "x": round(ev.get("x", 0), 1),
                "y": round(ev.get("y", 0), 1),
                "min": minute,
                "sec": ev.get("second", 0),
                "player": shot_player,
                "xg": xg,
                # Other providers' xG for the SAME real-world shot, for comparison —
                # never blended into "xg" above. null when that provider has no
                # matching shot for this match/player/minute (see _pop_xg).
                "xg_fotmob": _pop_xg(fm_xg_buckets, side, shot_player, minute),
                "xg_understat": _pop_xg(us_xg_buckets, side, shot_player, minute),
                # FotMob's own expected-goals-on-target for this shot — see
                # scraper.py's _fotmob_shot_xg_list(). null when FotMob didn't report
                # one (only shown for shots it considers on target) or no match found.
                "xgot_fotmob": _pop_xg(fm_xgot_buckets, side, shot_player, minute),
                # Our own placement-based xGOT model (xgot_core, trained in XG V3) --
                # full coverage of every on-target shot, unlike FotMob's partial one
                # above. null for off-target shots/penalties/shots missing goal-mouth
                # qualifiers (xGOT isn't defined for those) -- see match_xgot_by_event.
                "xgot_model": xgot_by_event.get(id(ev)),
                "goal": tname == "Goal",
                "onTarget": is_on_target(ev),
                "blocked": is_blocked(ev),      # a SavedShot with "Blocked": see laliga/shot_rules.py
                "post": tname == "ShotOnPost",
                "body": meta["body"],
                "sit": meta["situation"],
                "big": meta["big_chance"],
                "gy": gy,
                "gz": gz,
            })
            if tname == "Goal":
                goals.append({
                    "team": side,
                    "min": minute,
                    "scorer": player_full_name(match_data, ev.get("playerId")),
                    "assist": (player_full_name(match_data, assist_rules.assister(ev))
                               if assist_rules.assister(ev) else None),
                    "pen": meta["penalty"],
                    "own": False,
                })
        elif tname == "Pass":
            quals = {q.get("type", {}).get("displayName", "") for q in ev.get("qualifiers", [])}
            ok = ev.get("outcomeType", {}).get("displayName") == "Successful"
            x, y = ev.get("x", 0), ev.get("y", 0)
            ex_, ey_ = ev.get("endX", x), ev.get("endY", y)
            # progressive = meaningful forward advance toward the opponent goal
            prog = (ex_ - x) >= 15
            passes.append({
                "team": side,
                "x": round(x, 1),
                "y": round(y, 1),
                "ex": round(ex_, 1),
                "ey": round(ey_, 1),
                "min": minute,
                "sec": ev.get("second", 0),
                "player": player_full_name(match_data, ev.get("playerId")),
                "recv": receiver.get(_i),
                "ok": ok,
                "key": "KeyPass" in quals,
                "assist": id(ev) in assist_passes,
                "cross": "Cross" in quals,
                "through": "Throughball" in quals,
                "prog": prog,
            })

        elif tname == "TakeOn":   # dribble / take-on (point event, success = beat the man)
            dx, dy = ev.get("x", 0), ev.get("y", 0)
            d_entry = {
                "team": side,
                "x": round(dx, 1),
                "y": round(dy, 1),
                "min": minute,
                "sec": ev.get("second", 0),
                "player": player_full_name(match_data, ev.get("playerId")),
                "ok": ev.get("outcomeType", {}).get("displayName") == "Successful",
            }
            # The feed gives no end coordinate for a take-on, so the carry destination is the
            # SAME player's next on-ball event (any type — pass, ball-touch, recovery, …)
            # within ~7s. The dashboard uses ex/ey to draw a direction arrow.
            pid = ev.get("playerId")
            t0 = minute * 60 + (ev.get("second") or 0)
            for nxt in events[_i + 1:]:
                if (nxt.get("minute") or 0) * 60 + (nxt.get("second") or 0) - t0 > 7:
                    break
                if nxt.get("playerId") == pid and nxt.get("x") is not None:
                    nx, ny = nxt.get("x"), nxt.get("y") or 0
                    if abs(nx - dx) > 0.8 or abs(ny - dy) > 0.8:
                        d_entry["ex"], d_entry["ey"] = round(nx, 1), round(ny, 1)
                    break
            dribbles.append(d_entry)

        elif is_keeper_save(ev):  # goalkeeper save (point event) — powers the All Goals Map
            saves.append({        # rebound chain's grey keeper-save node
                "team": side,
                "x": round(ev.get("x", 0), 1),
                "y": round(ev.get("y", 0), 1),
                "min": minute,
                "sec": ev.get("second", 0),
                "player": player_full_name(match_data, ev.get("playerId")),
            })

    meta = match_data.get("meta", {})
    mid_date = meta.get("date", "")
    photo_lookup = _fotmob_photo_lookup(match_data)
    hs, as_ = final_score(match_data)   # after extra time (WhoScored's fulltime is the 90-minute score)

    return {
        "home": {"name": norm(home.get("name", "Home")), "raw": home.get("name", ""),
                 "score": hs, "pens": home.get("penalty_score"),
                 "color": _team_color(home.get("name", ""))},
        "away": {"name": norm(away.get("name", "Away")), "raw": away.get("name", ""),
                 "score": as_, "pens": away.get("penalty_score"),
                 "color": _team_color(away.get("name", ""))},
        "date": mid_date,
        "venue": meta.get("venue", ""),
        "stage": meta.get("stage", ""),
        "maxMin": max_min,
        # "fotmob": saved from FotMob alone, so the shots carry FotMob's own xG (see xg_model);
        # the Match Centre labels the total accordingly. "model": our own xG.
        "xgSource": "model" if "whoscored" in (match_data.get("_sources") or ["whoscored"]) else "fotmob",
        "shots": shots,
        "passes": passes,
        "dribbles": dribbles,
        "saves": saves,
        "goals": sorted(goals, key=lambda g: g["min"]),
        "shootout": _shootout(match_data, side_of),
        "lineups": {"home": _lineup(home, ex, xg_map, xa_map, "home", photo_lookup),
                    "away": _lineup(away, ex, xg_map, xa_map, "away", photo_lookup)},
    }


def _match_id_from_file(path):
    return os.path.basename(path)[:-5]


_MATCH_EXTRAS = None


def _match_extra(match_id):
    """FotMob-only per-match stats from team_stats/MATCH_EXTRAS_*.json, or None."""
    global _MATCH_EXTRAS
    if _MATCH_EXTRAS is None:
        _MATCH_EXTRAS = {}
        folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "laliga", "team_stats")
        for path in glob.glob(os.path.join(folder, "MATCH_EXTRAS_*.json")):
            with open(path, encoding="utf-8") as fh:
                _MATCH_EXTRAS.update(json.load(fh))
    return _MATCH_EXTRAS.get(str(match_id))


# Events WhoScored doesn't flag as touches but where the player is still involved at that spot.
_HEAT_EXTRA_TYPES = {"BallRecovery", "Aerial", "Challenge", "KeeperPickup", "Claim", "Smother",
                     "KeeperSweeper", "ShieldBallOpp"}


def _player_heat(match_data):
    """{"home": {name: [x1, y1, x2, y2, ...]}, "away": {...}} for the Match Centre heatmaps.

    Coordinates are each team's own attacking frame (0-100), rounded to keep the file small."""
    heat = {"home": {}, "away": {}}
    owner = {}
    for side in ("home", "away"):
        for p in match_data.get(side, {}).get("players", []):
            owner[str(p.get("playerId"))] = (side, ascii_name(p.get("name", "")))
    for ev in match_data.get("events", []):
        who = owner.get(str(ev.get("playerId")))
        x, y = ev.get("x"), ev.get("y")
        if not who or x is None or y is None or (x == 0 and y == 0):
            continue
        if not ev.get("isTouch") and (ev.get("type") or {}).get("displayName") not in _HEAT_EXTRA_TYPES:
            continue
        heat[who[0]].setdefault(who[1], []).extend((round(x), round(y)))
    return heat


def write_detail(match_data, match_id=None):
    """Write matches_detail/<id>.js for one match. Returns the path or None."""
    if not (match_data.get("events")):
        return None
    if match_id is None:
        meta = match_data.get("meta", {})
        date = (meta.get("date") or "2026_06_01").replace("-", "_")
        h = match_data.get("home", {}).get("name", "Home").replace(" ", "_")
        a = match_data.get("away", {}).get("name", "Away").replace(" ", "_")
        match_id = f"{date}_{h}_vs_{a}"
    os.makedirs(OUT_DIR, exist_ok=True)
    detail = extract(match_data)
    detail["id"] = match_id
    if schedule_date(match_id):
        detail["date"] = schedule_date(match_id)   # the fixture's date, not the raw file's round date
    for side in ("home", "away"):
        detail[side]["name"] = team_name(match_id, side, detail[side]["raw"])
    detail["png"] = find_png(match_id)
    detail["heat"] = _player_heat(match_data)
    extra = _match_extra(match_id)
    if extra:
        detail["extras"] = extra
    out = os.path.join(OUT_DIR, match_id + ".js")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("window.MATCH_DETAIL = ")
        json.dump(detail, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    return out


def main():
    import build_cache as bc   # skip matches whose inputs have not changed (see build_cache.py)
    os.makedirs(OUT_DIR, exist_ok=True)
    built = skipped = rebuilt = 0
    index = []
    by_id, by_fold = _schedule_names()
    names = bc.sig(sorted(by_fold.items()))
    keep = set()
    for f in sorted(glob.glob(os.path.join(MATCH_DIR, "**", "*.json"), recursive=True)):
        if not is_match_file(f):
            continue  # skip scraper cache files
        mid = _match_id_from_file(f)
        rel = os.path.relpath(f, MATCH_DIR).replace("\\", "/")
        keep.add(rel)
        key = bc.sig(bc.file_stamp(f), by_id.get(str(mid)), names, _match_extra(mid), find_png(mid),
                     schedule_date(mid))
        was = bc.get("detail", rel, key)
        if was == "-" or (was == "w" and os.path.exists(os.path.join(OUT_DIR, mid + ".js"))):
            skipped += 1
            if was == "w":
                index.append(mid)
                built += 1
            continue
        d = json.load(open(f, encoding="utf-8"))
        if not d.get("events") or d["home"].get("score") is None:
            bc.put("detail", rel, key, "-")
            continue  # only finished games with events get an interactive page
        write_detail(d, mid)
        bc.put("detail", rel, key, "w")
        rebuilt += 1
        index.append(mid)
        built += 1
    bc.drop("detail", keep)
    bc.save()
    # index of which matches have a detail page (used by the main site to link)
    with open(os.path.join(OUT_DIR, "_index.js"), "w", encoding="utf-8") as fh:
        fh.write("window.MATCH_DETAIL_INDEX = ")
        json.dump(index, fh, ensure_ascii=False)
        fh.write(";\n")
    print(f"Wrote {built} match detail files to {OUT_DIR} ({rebuilt} rebuilt, {skipped} unchanged)")


if __name__ == "__main__":
    main()
