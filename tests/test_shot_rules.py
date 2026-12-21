"""Shots on target, blocked shots and saves (laliga/shot_rules.py).

Run: py -m pytest -q tests/test_shot_rules.py
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "laliga_dashboard")]

from laliga import shot_rules as R, scraper  # noqa: E402
import build_match_details  # noqa: E402
import build_players  # noqa: E402
import xg_model  # noqa: E402

GOAL_MOUTH = (("GoalMouthY", "50.7"), ("GoalMouthZ", "19.0"))


def ev(i, kind, team, *quals, period=1, minute=10, pid=None):
    qs = [q if isinstance(q, tuple) else (q, None) for q in quals]
    return {"id": i, "eventId": i, "type": {"displayName": kind}, "teamId": team, "playerId": pid,
            "x": 88.0, "y": 48.0, "minute": minute, "second": i, "period": {"value": period},
            "outcomeType": {"displayName": "Successful"},
            "qualifiers": [{"type": {"displayName": k}, "value": v} for k, v in qs]}


def match():
    """Home: a goal, a saved shot, two blocked shots, one cleared off the line, one off target -> 3 on target."""
    keeper = {"playerId": 9, "name": "Away Keeper", "position": "GK", "isFirstEleven": True, "stats": {}}
    return {"home": {"teamId": 1, "name": "H", "score": 1, "players": []},
            "away": {"teamId": 2, "name": "A", "score": 0, "players": [keeper]},
            "playerIdNameDictionary": {}, "events": [
        ev(1, "Goal", 1, *GOAL_MOUTH), ev(2, "SavedShot", 1, *GOAL_MOUTH), ev(3, "Save", 2, "Hands", pid=9),
        ev(4, "SavedShot", 1, "Blocked", *GOAL_MOUTH), ev(5, "Save", 2, "OutfielderBlock"),
        ev(6, "SavedShot", 1, "Blocked", *GOAL_MOUTH), ev(7, "Save", 2, "OutfielderBlock"),
        ev(8, "SavedShot", 1, "Blocked", "SavedOffline", *GOAL_MOUTH), ev(9, "Save", 2, "OutfielderBlock"),
        ev(10, "MissedShots", 1), ev(11, "Save", 2, "Hands", "FromShotOffTarget", pid=9),
        ev(12, "Goal", 2, "OwnGoal"),                                           # not a shot by the away side
        ev(13, "SavedShot", 1, *GOAL_MOUTH, period=5), ev(14, "Save", 2, period=5)]}   # shootout


@pytest.mark.parametrize("kind,quals,blocked,on_target", [
    ("SavedShot", (), False, True), ("SavedShot", ("Blocked",), True, False),
    ("SavedShot", ("Blocked", "SavedOffline"), False, True), ("BlockedShot", (), True, False),
    ("Goal", (), False, True), ("Goal", ("OwnGoal",), False, False),
    ("MissedShots", (), False, False), ("ShotOnPost", (), False, False)])
def test_one_shot(kind, quals, blocked, on_target):
    e = ev(1, kind, 1, *quals)
    assert (R.is_blocked(e), R.is_on_target(e)) == (blocked, on_target)


def test_team_counts_and_scraper_agree():
    want = {"shots": {"home": 6, "away": 0}, "shots_on_target": {"home": 3, "away": 0}, "saves": {"home": 0, "away": 1}}
    evs = match()["events"]
    assert R.team_counts(evs, 1, 2) == want
    got = scraper._compute_ws_stats(evs, 1, 2)
    assert {k: got[k] for k in want} == want


@pytest.mark.parametrize("kind,quals,shot", [
    ("Goal", (), True), ("Goal", ("OwnGoal",), False), ("SavedShot", ("Blocked",), True),
    ("MissedShots", (), True), ("ShotOnPost", (), True), ("Save", (), False)])
def test_own_goal_is_not_a_shot(kind, quals, shot):
    assert R.is_shot(ev(1, kind, 1, *quals)) == shot


def test_match_file():
    d = build_match_details.extract(match())
    assert [(s["onTarget"], s["blocked"]) for s in d["shots"]] == [
        (True, False), (True, False), (False, True), (False, True), (True, False), (False, False)]
    assert len(d["saves"]) == 1
    assert all(s["xgot_model"] is None for s in d["shots"] if not s["onTarget"])


def test_keeper_faces_only_shots_on_target():
    m = match()
    out = build_players._keeper_shot_extras(m, {"on_min": {}, "off_min": {}}, xg_model.match_xgot_by_event(m))
    assert out[9]["shots_faced"] == 3 and out[9]["goals_conceded"] == 1


def test_fotmob_only_shots():
    base = {"teamId": 1, "x": 95.0, "y": 34.0, "min": 5, "eventType": "AttemptSaved", "shotType": "RightFoot"}
    shots = [dict(base, id=1, isOnTarget=True), dict(base, id=2, isBlocked=True),
             dict(base, id=3, isBlocked=True, isSavedOffLine=True, isOnTarget=True)]
    evs = scraper._parse_fotmob_shots({"content": {"shotmap": {"shots": shots}}}, 1, 2)
    assert [(R.is_on_target(e), R.is_blocked(e)) for e in evs] == [(True, False), (False, True), (True, False)]
