"""The assister is the Goal event's relatedPlayerId, everywhere (laliga/assist_rules.py, 2026-12-24).

Run: py -3.12 -m pytest -q tests/test_assist_rules.py
The last test reads every raw match of the current season (git-ignored) and is skipped without them.
"""
import collections
import glob
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "laliga_dashboard"), os.path.join(ROOT, "laliga")]

from laliga import assist_rules as A  # noqa: E402
import build_match_details as BMD  # noqa: E402

try:
    from laliga import renderer  # noqa: E402
except ModuleNotFoundError as e:       # GitHub's test run has no matplotlib: the match image is checked locally
    if (e.name or "").split(".")[0] != "matplotlib":
        raise
    renderer = None

HOME, AWAY = 1, 2
KIMMICH, DIAZ, PAVLOVIC, KANE, OLISE, BROWN, GRUDA, MAKSIMOVIC = range(11, 19)
NAMES = {KIMMICH: "Joshua Kimmich", DIAZ: "Luis Diaz", PAVLOVIC: "Aleksandar Pavlovic", KANE: "Harry Kane",
         OLISE: "Michael Olise", BROWN: "Nathaniel Brown", GRUDA: "Brajan Gruda", MAKSIMOVIC: "Andrija Maksimovic"}


def ev(kind, eid, team, pid, minute, *quals, period=1, **kw):
    return {"type": {"displayName": kind}, "eventId": eid, "teamId": team, "playerId": pid, "minute": minute,
            "second": 0, "period": {"value": period, "displayName": "PenaltyShootout" if period == 5 else "FirstHalf"},
            "x": 88.0, "y": 50.0, "endX": 90.0, "endY": 50.0, "outcomeType": {"displayName": "Successful"},
            "qualifiers": [{"type": {"displayName": q}} for q in quals], **kw}


def match(events, season="2026-27"):
    def side(team, pids):
        return {"teamId": team, "name": str(team), "players": [
            {"playerId": p, "name": NAMES[p], "isFirstEleven": True, "position": "MC", "stats": {}} for p in pids]}
    return {"meta": {"season": season}, "events": events, "home": side(HOME, (KIMMICH, DIAZ, PAVLOVIC, KANE, OLISE, BROWN)),
            "away": side(AWAY, (GRUDA, MAKSIMOVIC)), "playerIdNameDictionary": {str(k): v for k, v in NAMES.items()}}


def goal(eid, scorer, assister, minute, *pass_quals, team=HOME):
    """The pass and the goal, as WhoScored writes them."""
    return [ev("Pass", eid, team, assister, minute, "KeyPass", *pass_quals),
            ev("Goal", eid + 1, team, scorer, minute, "Assisted", relatedPlayerId=assister, relatedEventId=eid)]


def bayern_leipzig(season="2026-27"):
    """Bayern 6-1 RB Leipzig, 2026-10-17 (5881189): the qualifier is missing on three of the seven assists."""
    iga = "IntentionalGoalAssist"
    return match(goal(147, DIAZ, KIMMICH, 11, iga) + goal(308, PAVLOVIC, DIAZ, 25, iga) + goal(394, OLISE, KANE, 33)
                 + goal(562, DIAZ, KANE, 46) + goal(596, KANE, BROWN, 52, iga) + goal(775, DIAZ, OLISE, 68)
                 + goal(779, MAKSIMOVIC, GRUDA, 90, iga, team=AWAY), season)


def flagged(detail):
    return sorted((p["min"], p["player"]) for p in detail["passes"] if p["assist"])


def test_bayern_leipzig_everywhere():
    m = bayern_leipzig()
    want = {KIMMICH: 1, DIAZ: 1, KANE: 2, BROWN: 1, OLISE: 1, GRUDA: 1}
    assert A.assists(m) == want
    assert BMD._match_extras(m)["assists"] == want       # line-ups, player totals, CSV and SQLite
    if renderer:
        assert renderer._lineup_extras(m)[1] == want     # the match image
    d = BMD.extract(m)
    assert flagged(d) == sorted((g["min"], g["assist"]) for g in d["goals"])
    a = {p["name"]: p["a"] for s in d["lineups"].values() for v in s.values() if isinstance(v, list) for p in v}
    assert (a["Harry Kane"], a["Michael Olise"]) == (2, 1)


def test_past_seasons_keep_the_old_count():
    m = bayern_leipzig("2025-26")
    assert A.assists(m) == {KIMMICH: 1, DIAZ: 1, BROWN: 1, GRUDA: 1}
    assert len(flagged(BMD.extract(m))) == 4


def test_no_assist_on_own_goal_unassisted_goal_or_shootout():
    m = match([ev("Goal", 1, HOME, KANE, 5, "RegularPlay"),
               ev("Goal", 2, AWAY, GRUDA, 9, "OwnGoal", isOwnGoal=True, relatedPlayerId=MAKSIMOVIC, relatedEventId=7),
               ev("Goal", 3, HOME, DIAZ, 121, "Penalty", period=5, relatedPlayerId=OLISE, relatedEventId=8)])
    assert A.assists(m) == {} and A.assist_passes(m) == set()
    assert [g["assist"] for g in BMD.extract(m)["goals"]] == [None, None]


def test_a_rebound_counts_but_flags_no_pass():
    m = match([ev("MissedShots", 5, HOME, KANE, 30, "KeyPass"), ev("Pass", 5, AWAY, GRUDA, 30),
               ev("Goal", 6, HOME, DIAZ, 30, "Assisted", relatedPlayerId=KANE, relatedEventId=5)])
    assert A.assists(m) == {KANE: 1}
    assert A.assist_passes(m) == set()                    # event 5 of the other team is not the assist


def test_a_named_assister_wins_over_a_guessed_link():
    m = match([ev("Pass", 1, HOME, KANE, 10, "KeyPass"), ev("Pass", 2, HOME, OLISE, 10, "KeyPass"),
               ev("Goal", 3, HOME, DIAZ, 11, relatedPlayerId=KANE, relatedEventId=1, _assist_player_id=OLISE, _assist_event_id=2),
               ev("Goal", 4, HOME, DIAZ, 20, relatedPlayerId=KANE, relatedEventId=1, _assist_player_id=None, _assist_event_id=None)])
    assert A.assists(m) == {OLISE: 1}
    d = BMD.extract(m)
    assert [g["assist"] for g in d["goals"]] == ["Michael Olise", None]
    assert flagged(d) == [(10, "Michael Olise")]


def test_every_match_player_assists_equal_the_assisted_goals():
    files = glob.glob(os.path.join(ROOT, "laliga", "matches", A.RULE_FROM, "*.json"))
    if not files:
        pytest.skip("no raw matches here")
    for f in files:
        with open(f, encoding="utf-8") as fh:
            m = json.load(fh)
        ex = BMD._match_extras(m)
        goals = collections.Counter(A.assister(e) for e in m.get("events") or [])
        goals.pop(None, None)
        assert ex["assists"] == goals, f
        if renderer:
            assert renderer._lineup_extras(m)[1] == goals, f
        played = {p["playerId"] for s in ("home", "away") for p in m[s]["players"]
                  if p.get("isFirstEleven") or p["playerId"] in ex["on_min"]}
        assert set(goals) <= played, f                    # so no assist is lost in the player totals
