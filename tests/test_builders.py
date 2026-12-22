"""Builder fixes of 2026-12-22: extra-time scores, minutes after a red card, one season row per
player and club, the position a player started in most, FotMob-first possession, cancelled fixtures.

Run: py -3.12 -m pytest -q tests/test_builders.py
"""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "laliga_dashboard"), os.path.join(ROOT, "laliga")]

from laliga import shot_rules as R, scraper  # noqa: E402
import build_match_details as BMD  # noqa: E402
import build_players as BP  # noqa: E402
import build_schedule as BS  # noqa: E402
import xg_model  # noqa: E402

HOME, AWAY = 1, 2


def ev(kind, team, *quals, minute=10, period=1, pid=None, own=False):
    e = {"type": {"displayName": kind}, "teamId": team, "playerId": pid, "minute": minute, "second": 0,
         "period": {"value": period, "displayName": {1: "FirstHalf", 2: "SecondHalf", 3: "FirstPeriodOfExtraTime",
                                                      4: "SecondPeriodOfExtraTime", 5: "PenaltyShootout"}[period]},
         "x": 50.0, "y": 50.0, "outcomeType": {"displayName": "Successful"},
         "qualifiers": [{"type": {"displayName": q}} for q in quals]}
    if own:
        e["qualifiers"].append({"type": {"displayName": "OwnGoal"}})
    return e


# --- extra time ------------------------------------------------------------------------------

def test_extra_time_score_counts_goals_own_goals_not_the_shootout():
    events = [ev("Goal", HOME, minute=20), ev("Goal", AWAY, minute=70, period=2),
              ev("Goal", AWAY, minute=100, period=3, own=True),      # own goal by the away side: home's
              ev("Goal", AWAY, minute=118, period=4),
              ev("Goal", HOME, minute=121, period=5), ev("Goal", HOME, minute=121, period=5)]
    d = {"home": {"teamId": HOME, "score": 1}, "away": {"teamId": AWAY, "score": 1}, "events": events}
    assert R.has_extra_time(events)
    assert R.final_score(d) == (2, 2)


def test_ninety_minute_match_keeps_its_stored_score():
    d = {"home": {"teamId": HOME, "score": 3}, "away": {"teamId": AWAY, "score": 0},
         "events": [ev("Goal", HOME, minute=5)]}
    assert R.final_score(d) == (3, 0)


def test_fotmob_only_shots_carry_extra_time_and_shootout_periods():
    shots = [{"id": 1, "teamId": HOME, "x": 95, "y": 34, "min": 95, "eventType": "Goal", "period": "FirstExtraHalf"},
             {"id": 2, "teamId": AWAY, "x": 95, "y": 34, "min": 112, "eventType": "Miss", "period": "SecondExtraHalf"},
             {"id": 3, "teamId": AWAY, "x": 94, "y": 34, "min": 120, "eventType": "Goal", "period": "PenaltyShootout"}]
    evs = scraper._parse_fotmob_shots({"content": {"shotmap": {"shots": shots}}}, HOME, AWAY)
    assert [e["period"]["value"] for e in evs] == [3, 4, 5]
    assert R.goals_from_events(evs, HOME, AWAY) == (1, 0)


# --- minutes -----------------------------------------------------------------------------------

def _lineup_match():
    events = [ev("Card", HOME, "Red", minute=60, pid=10),
              ev("SubstitutionOn", HOME, minute=46, pid=11), ev("SubstitutionOff", HOME, minute=46, pid=12),
              ev("SubstitutionOn", HOME, minute=50, pid=13), ev("SubstitutionOff", HOME, minute=80, pid=13),
              ev("SubstitutionOn", HOME, minute=80, pid=14),
              ev("Card", HOME, "SecondYellow", minute=88, pid=14),
              ev("Pass", AWAY, minute=95, pid=20, period=2)]
    players = [{"playerId": 10, "name": "Red Card", "isFirstEleven": True, "position": "DC"},
               {"playerId": 11, "name": "On At Half", "position": "Sub"},
               {"playerId": 12, "name": "Off At Half", "isFirstEleven": True, "position": "MC"},
               {"playerId": 13, "name": "On And Off", "position": "Sub"},
               {"playerId": 14, "name": "Late Red", "position": "Sub"}]
    return {"home": {"teamId": HOME, "players": players}, "away": {"teamId": AWAY, "players": []}, "events": events}


def test_minutes_stop_at_a_red_card_and_at_coming_off():
    ex = BMD._match_extras(_lineup_match())
    assert ex["end_min"] == 95
    assert BMD.player_minutes(10, True, ex) == 60      # sent off on 60'
    assert BMD.player_minutes(11, False, ex) == 49     # 46' to the end
    assert BMD.player_minutes(12, True, ex) == 46
    assert BMD.player_minutes(13, False, ex) == 30     # on 50', off 80'
    assert BMD.player_minutes(14, False, ex) == 8      # on 80', second yellow 88'
    lu = BMD._lineup(_lineup_match()["home"], ex)
    mins = {p["name"]: p["mins"] for p in lu["starters"] + lu["subs"]}
    assert mins == {"Red Card": 60, "On At Half": 49, "Off At Half": 46, "On And Off": 30, "Late Red": 8}


# --- season rows -------------------------------------------------------------------------------

def _player(pid, name, pos, start):
    p = {"playerId": pid, "name": name, "position": pos, "stats": {"ratings": {"0": 7.0}}}
    if start:
        p["isFirstEleven"] = True
    return p


def _file(tmp_path, mid, home, away, home_players, events):
    d = {"home": {"teamId": home[0], "name": home[1], "score": 1, "players": home_players},
         "away": {"teamId": away[0], "name": away[1], "score": 0,
                  "players": [_player(99, "Keeper Beta", "GK", True)]},
         "events": events + [ev("Pass", away[0], minute=90, period=2, pid=99)]}
    (tmp_path / f"{mid}.json").write_text(json.dumps(d), encoding="utf-8")


def test_one_row_per_club_and_the_position_started_most(tmp_path):
    alpha, beta, gamma = (1, "Alpha Test FC"), (2, "Beta Test FC"), (3, "Gamma Test FC")
    # match 1: player 10 starts at DC for Alpha (90'); player 11 comes on
    _file(tmp_path, 1, alpha, beta, [_player(10, "Mover", "DC", True), _player(11, "Bench", "Sub", False)],
          [ev("SubstitutionOn", 1, minute=60, pid=11)])
    # match 2: player 10 starts at FW for Alpha, off after 30' -> one start each, DC has more minutes
    _file(tmp_path, 2, alpha, beta, [_player(10, "Mover", "FW", True)],
          [ev("SubstitutionOff", 1, minute=30, pid=10)])
    # match 3: player 10 has moved to Gamma and scores there
    _file(tmp_path, 3, gamma, beta, [_player(10, "Mover", "MC", True)], [ev("Goal", 3, minute=10, pid=10)])
    rows = {(r["pid"], r["team"]): r for r in BP.aggregate(str(tmp_path))}
    a, g, b = rows[(10, "Alpha Test FC")], rows[(10, "Gamma Test FC")], rows[(11, "Alpha Test FC")]
    assert (a["pos"], a["mp"], a["starts"], a["mins"], a["g"]) == ("DC", 2, 2, 120, 0)
    assert (g["pos"], g["mp"], g["mins"], g["g"]) == ("MC", 1, 90, 1)
    assert (b["pos"], b["starts"], b["mins"]) == ("Sub", 0, 30)


# --- stats merge -------------------------------------------------------------------------------

def test_possession_and_duels_come_from_fotmob_and_pass_accuracy_from_the_merged_counts():
    merged = scraper._merge_sources({
        "fotmob": {"possession": {"home": 58, "away": 42}, "duels_won": {"home": 47, "away": 53},
                   "passes_total": {"home": 500, "away": 380}, "passes_accurate": {"home": 430, "away": 300},
                   "passes_accuracy": {"home": 86, "away": 79}},
        "whoscored": {"possession": {"home": 55, "away": 45}, "duels_won": {"home": 50, "away": 50},
                      "passes_total": {"home": 520, "away": 370}, "passes_accurate": {"home": 425, "away": 310},
                      "passes_accuracy": {"home": 82, "away": 84}}})
    assert merged["possession"] == {"home": 58, "away": 42}
    assert merged["duels_won"] == {"home": 47, "away": 53}
    assert merged["passes_total"] == {"home": 520, "away": 380}
    assert merged["passes_accurate"] == {"home": 430, "away": 310}
    assert merged["passes_accuracy"] == {"home": round(100 * 430 / 520), "away": round(100 * 310 / 380)}


def test_shotmap_stats_are_not_filed_under_whoscored():
    assert scraper.FOTMOB_SHOTMAP_SOURCE != "whoscored"
    merged = scraper._merge_sources({"fotmob": {"possession": {"home": 61, "away": 39}},
                                     scraper.FOTMOB_SHOTMAP_SOURCE: {"possession": {"home": 50, "away": 50}}})
    assert merged["possession"] == {"home": 61, "away": 39}


# --- schedule ----------------------------------------------------------------------------------

def test_a_cancelled_or_abandoned_fixture_is_stored_as_C_without_a_score():
    base = {"id": 9, "home": {"name": "A", "id": 1, "score": 1}, "away": {"name": "B", "id": 2, "score": 1}}
    for st in ({"cancelled": True, "utcTime": "2026-12-01T15:00:00Z"},
               {"finished": True, "scoreStr": "1 - 1", "reason": {"long": "Abandoned"}, "utcTime": "2026-12-01T15:00:00Z"}):
        rec = BS._match_from_json(dict(base, status=st))
        assert (rec["status"], rec["finished"], rec.get("cancelled"), rec["home_score"]) == ("C", False, True, None)
    rec = BS._match_from_json(dict(base, status={"finished": True, "scoreStr": "2 - 0", "utcTime": "2026-12-01T15:00:00Z"}))
    assert (rec["status"], rec["home_score"], "cancelled" in rec) == ("F", 2, False)


def test_detail_date_is_the_fixture_date():
    import glob
    path = sorted(glob.glob(os.path.join(BMD.SCHEDULE_DIR, "SCHEDULE_*.json")))[-1]
    m = next(m for m in json.load(open(path, encoding="utf-8"))["matches"] if m.get("date"))
    assert BMD.schedule_date(m["fotmob_id"]) == m["date"][:10]


# --- names, weekly run -------------------------------------------------------------------------

def test_ascii_name_transliterates_letters_nfkd_drops():
    assert xg_model.ascii_name("Pierre-Emile Højbjerg") == "Pierre-Emile Hojbjerg"
    assert xg_model.ascii_name("Martin Ødegaard") == "Martin Odegaard"


def test_weekly_update_never_stages_everything():
    src = open(os.path.join(ROOT, "laliga", "weekly_update.py"), encoding="utf-8").read()
    assert '_git("add", "-A")' not in src
    assert src.index("log_platform(summary") < src.index("_stage()\n        rc, msg = _git(\"commit\"")


# --- table order (rank_rows, kept identical in XLALIGA and XSERIEA) ---------------------------

def _rank(rows, games):
    import build_data
    rows = [dict(team=t, Pts=p, GD=gd, GF=gf) for t, p, gd, gf in rows]
    games = [{"home": h, "hs": hs, "as": a_, "away": a, "played": True} for h, hs, a_, a in games]
    return [r["team"] for r in build_data.rank_rows(rows, games)]


def test_two_level_on_points_go_by_their_own_games():
    rows = [("A", 50, 20, 60), ("B", 50, 5, 50), ("C", 49, 30, 70)]
    assert _rank(rows, [("A", 0, 1, "B"), ("B", 2, 2, "A")]) == ["B", "A", "C"]


def test_three_level_then_two_still_level_use_the_games_between_those_two():
    # A, B, C level on 40 points. Their small table: all on 5 points, C +2, A and B -1 each. Between
    # A and B alone, A took 4 points of 6: A above B, although B has the better goal difference.
    rows = [("A", 40, 2, 30), ("B", 40, 10, 35), ("C", 40, 0, 30)]
    games = [("A", 2, 0, "B"), ("B", 1, 1, "A"), ("C", 3, 0, "A"), ("A", 0, 0, "C"),
             ("B", 1, 0, "C"), ("C", 0, 0, "B")]
    assert _rank(rows, games) == ["C", "A", "B"]


def test_not_all_games_played_falls_back_to_goal_difference():
    rows = [("A", 50, 20, 60), ("B", 50, 5, 50)]
    assert _rank(rows, [("A", 0, 1, "B")]) == ["A", "B"]
