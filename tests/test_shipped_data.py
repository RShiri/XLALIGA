"""Checks on the data the live site ships (data/index.js + data/<season>.js).

These run on the committed files, so they catch a half-finished rebuild before it is pushed.
"""
import json
import os
import re

import pytest

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "laliga_dashboard", "data")


def _assign(path, prefix):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith(prefix):
                return json.loads(line[line.index("=") + 1:].rstrip().rstrip(";"))
    raise AssertionError(f"{prefix} not found in {path}")


INDEX = _assign(os.path.join(DATA, "index.js"), "window.LL_INDEX=")
SEASONS = sorted(INDEX["seasons"])


def _season(s):
    p = os.path.join(DATA, f"{s}.js")
    return (_assign(p, f'window.LL_DATA.seasons["{s}"]='),
            _assign(p, f'window.LL_PLAYERS["{s}"]='),
            _assign(p, f'window.LL_SHOTS["{s}"]='))


def test_index_lists_seasons_and_default():
    assert SEASONS
    assert INDEX["defaultSeason"] in SEASONS
    assert re.fullmatch(r"[0-9a-f]{6,}", INDEX["v"])


@pytest.mark.parametrize("season", SEASONS)
def test_counts_match_the_matches(season):
    d, _, _ = _season(season)
    m = d["matches"]
    c = INDEX["seasons"][season]["counts"]
    assert c["total"] == len(m)
    assert c["played"] == sum(1 for x in m if x["played"])


@pytest.mark.parametrize("season", SEASONS)
def test_played_matches_have_scores_and_unique_ids(season):
    d, _, _ = _season(season)
    ids = [x["id"] for x in d["matches"]]
    assert len(ids) == len(set(ids))
    for x in d["matches"]:
        if x["played"]:
            assert isinstance(x["hs"], int) and isinstance(x["as"], int), x["id"]
            assert x["hs"] >= 0 and x["as"] >= 0


@pytest.mark.parametrize("season", SEASONS)
def test_standings_add_up(season):
    d, _, _ = _season(season)
    rows = d.get("standings") or []
    if not rows or "groups" in d:
        pytest.skip("no single table")
    gf = sum(r.get("GF", 0) for r in rows)
    ga = sum(r.get("GA", 0) for r in rows)
    assert gf == ga  # every goal scored is a goal conceded
    assert sum(r["W"] for r in rows) == sum(r["L"] for r in rows)
    played = sum(1 for x in d["matches"] if x["played"])
    assert sum(r["P"] for r in rows) == 2 * played


@pytest.mark.parametrize("season", SEASONS)
def test_xg_is_in_a_sane_range(season):
    d, _, _ = _season(season)
    for x in d["matches"]:
        for v in (x.get("xg_home"), x.get("xg_away")):
            if v is not None:
                assert 0 <= v <= 8, (x["id"], v)


@pytest.mark.parametrize("season", SEASONS)
def test_shots_and_players_ship_with_events(season):
    d, players, shots = _season(season)
    if any(x.get("has_events") for x in d["matches"]):
        assert players and shots
