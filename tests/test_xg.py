"""xG wiring: the site must show OUR model's xG whenever we have shot events.

Run: py -m pytest -q tests
"""
import os
import sys

import pytest

DASH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "laliga_dashboard")
sys.path.insert(0, DASH)

import build_data  # noqa: E402
import xg_model  # noqa: E402


def _ev(i, kind, team, x, y, quals=()):
    return {"id": i, "eventId": i, "type": {"displayName": kind},
            "outcomeType": {"displayName": "Successful"}, "teamId": team, "x": x, "y": y,
            "minute": 10, "second": 0, "period": {"displayName": "FirstHalf"},
            "qualifiers": [{"type": {"displayName": q}} for q in quals], "isShot": True}


def _match(events):
    return {"home": {"teamId": 1, "score": 1}, "away": {"teamId": 2, "score": 0}, "events": events}


def test_penalty_and_long_shot_are_sensible():
    h, a = xg_model.team_xg_from_events(_match([
        _ev(1, "Goal", 1, 88.5, 50, ("Penalty", "RightFoot")),
        _ev(2, "MissedShots", 2, 70, 50, ("RightFoot", "OpenPlay")),
    ]))
    assert 0.6 <= h <= 0.9, h      # a penalty is worth roughly 0.75
    assert 0.0 < a < 0.1, a        # a shot from 30 m is worth very little


def test_no_shots_gives_none():
    assert xg_model.team_xg_from_events(_match([])) == (None, None)


def test_shootout_kicks_are_not_shots():
    pen = _ev(1, "Goal", 1, 88.5, 50, ("Penalty", "RightFoot"))
    pen["period"] = {"displayName": "PenaltyShootout"}
    assert xg_model.team_xg_from_events(_match([pen])) == (None, None)


SCHEDULE = {"matches": [{"fotmob_id": 999, "home": "Home FC", "away": "Away FC", "home_id": 1, "away_id": 2,
                         "home_score": 1, "away_score": 0, "date": "2026-12-01", "matchday": 1}]}


def _build(monkeypatch, rich, model_xg=(1.11, 0.44)):
    monkeypatch.setattr(build_data, "_load_rich", lambda season, fid: rich)
    monkeypatch.setattr(build_data, "team_xg_from_events", lambda r: model_xg)
    monkeypatch.setattr(build_data, "_find_png", lambda *a, **k: None, raising=False)
    out = build_data.build_matches("2026-27", SCHEDULE)
    matches = out[0] if isinstance(out, tuple) else out
    return matches[0]


def _rich(with_events):
    return {"match_stats": {"xg": {"home": 2.5, "away": 0.3}},   # FotMob's number
            "_sources": ["fotmob", "whoscored"],
            "home": {"teamId": 1, "score": 1}, "away": {"teamId": 2, "score": 0},
            "events": [_ev(1, "Goal", 1, 88.5, 50)] if with_events else []}


def test_our_model_wins_over_fotmob_when_events_exist(monkeypatch):
    m = _build(monkeypatch, _rich(True))
    assert (m["xg_home"], m["xg_away"]) == (1.11, 0.44)
    assert m["xg_estimated"] is True


def test_fotmob_xg_is_only_a_fallback(monkeypatch):
    m = _build(monkeypatch, _rich(False))
    assert (m["xg_home"], m["xg_away"]) == (2.5, 0.3)
    assert m["xg_estimated"] is False


def test_ascii_name_keeps_nordic_and_slavic_letters():
    """NFKD alone drops letters like ø/æ/ł ("Martin degaard"); they are transliterated."""
    assert xg_model.ascii_name("Martin Ødegaard") == "Martin Odegaard"
    assert xg_model.ascii_name("Maurits Kjærgaard") == "Maurits Kjaergaard"
    assert xg_model.ascii_name("Łukasz Fabiański") == "Lukasz Fabianski"
    assert xg_model.ascii_name("Kylian Mbappé") == "Kylian Mbappe"
