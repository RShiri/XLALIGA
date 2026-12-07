"""Club style metrics from the raw WhoScored event stream (laliga/matches/<season>/<id>.json).

matches_detail/*.js keeps only shots, passes, dribbles and saves; the defensive actions, turnovers
and pass qualifiers that describe HOW a club plays live only in the raw scrape. This module reads one
raw match and returns per-team counters that build_team_pages.py sums over the season.

Coordinates: WhoScored 0-100 in the acting team's own frame (it always attacks x = 100).

  def_x / def_n    sum / count of x for ball-winning actions (tackle won, interception, recovery,
                   blocked pass) -> average height where the club wins the ball ("block height")
  high_to          ball wins at x >= 62 (inside ~40 m of the opponent's goal)
  passes / long    open-play passes and how many WhoScored tags Longball -> directness
  gk / gk_short    goal kicks and how many land in the club's own third -> builds short?
  tilt             passes played in the final third (x >= 66.7); share vs the opponent = field tilt
  aer / aer_won    aerial duels and wins
  losses / regain  open-play losses of the ball, and how many the club wins back within 5 seconds
                   (counter-press). A loss = failed pass, dispossessed, failed take-on, bad touch.
  fouls            fouls committed
  own_loss         open-play losses in the club's own third (x < 33.3): the dangerous ones
  press_shot       high ball wins (x >= 62) followed by a shot from the same club within 10 s
  lgrid            ball losses on the same grid as `grid` -> where the club gives the ball away
  sonar, sonar_len, sonar_ok
                   open-play passes in SONAR direction bins (bin 0 = straight at goal, counting
                   anticlockwise = towards the club's left), with summed length in metres and completions
  grid             ball wins binned on a GX x GY grid (own frame, x across the length) -> where the club
                   wins the ball; kept separate from the counters (a list, summed cell by cell)

Raw files are git-ignored; when one is missing the match simply contributes nothing.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MATCH_DIR = os.environ.get("LALIGA_MATCH_DIR") or os.path.join(ROOT, "laliga", "matches")

WIN = {"Tackle", "Interception", "BallRecovery", "BlockedPass"}
LOSS = {"Dispossessed"}
SET_PIECE_Q = {"CornerTaken", "FreekickTaken", "ThrowIn", "GoalKick", "IndirectFreekickTaken", "KeeperThrow"}
GX, GY = 12, 8
SONAR = 16
LISTS = {"grid": GX * GY, "lgrid": GX * GY, "sonar": SONAR, "sonar_len": SONAR, "sonar_ok": SONAR}
FIELDS = ("def_x", "def_n", "high_to", "passes", "long", "gk", "gk_short", "tilt",
          "aer", "aer_won", "losses", "regain", "fouls", "own_loss", "press_shot")


def raw_path(season, match_id):
    return os.path.join(MATCH_DIR, season, f"{match_id}.json")


def _quals(e):
    return {q.get("type", {}).get("displayName") for q in e.get("qualifiers") or []}


def _ok(e):
    return (e.get("outcomeType") or {}).get("displayName") == "Successful"


def _t(e):
    return (e.get("period") or {}).get("value", 0) * 10000 + (e.get("minute") or 0) * 60 + (e.get("second") or 0)


def match_style(season, match_id):
    """{"home": {...}, "away": {...}} counters for one match, or None without a raw file."""
    path = raw_path(season, match_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    ids = {}
    for side in ("home", "away"):
        t = d.get(side) or {}
        if isinstance(t, dict) and t.get("teamId") is not None:
            ids[t["teamId"]] = side
    if len(ids) != 2:
        return None
    out = {s: dict.fromkeys(FIELDS, 0) for s in ("home", "away")}
    for s in out:
        for k, n in LISTS.items():
            out[s][k] = [0] * n
    evs = sorted((e for e in d.get("events") or [] if e.get("teamId") in ids and e.get("x") is not None), key=_t)
    losses = []   # (time, side, x, y) of open-play losses, checked for a 5-second regain below
    high, shots = [], []   # (time, side) of high ball wins / shots -> press-to-shot

    def cell(x, y):
        return min(GY - 1, int((y or 50) / 100 * GY)) * GX + min(GX - 1, int((x or 0) / 100 * GX))
    for e in evs:
        side = ids[e["teamId"]]
        o = out[side]
        typ = (e.get("type") or {}).get("displayName")
        x = e.get("x") or 0
        q = _quals(e) if typ in ("Pass", "Aerial") else set()
        if typ in WIN and (typ != "Tackle" or _ok(e)):
            o["def_x"] += x
            o["def_n"] += 1
            y = e.get("y") or 50
            o["grid"][cell(x, y)] += 1
            if x >= 62:
                o["high_to"] += 1
                high.append((_t(e), side))
        elif typ == "Pass":
            if "GoalKick" in q:
                o["gk"] += 1
                if (e.get("endX") or 100) <= 33.3:
                    o["gk_short"] += 1
            if not (q & SET_PIECE_Q):
                o["passes"] += 1
                if "Longball" in q:
                    o["long"] += 1
                if x >= 66.7:
                    o["tilt"] += 1
                if e.get("endX") is not None and e.get("endY") is not None:
                    dx, dy = (e["endX"] - x) * 1.05, (e["endY"] - (e.get("y") or 50)) * 0.68
                    b = int(round(math.atan2(dy, dx) / (2 * math.pi / SONAR))) % SONAR
                    o["sonar"][b] += 1
                    o["sonar_len"][b] += math.hypot(dx, dy)
                    o["sonar_ok"][b] += 1 if _ok(e) else 0
                if not _ok(e):
                    losses.append((_t(e), side, x, e.get("y")))
        elif typ == "Aerial":
            o["aer"] += 1
            o["aer_won"] += 1 if _ok(e) else 0
        elif typ == "Foul" and not _ok(e):   # WhoScored logs the fouler as unsuccessful
            o["fouls"] += 1
        if typ in LOSS or (typ in ("TakeOn", "BallTouch") and not _ok(e)):
            losses.append((_t(e), side, x, e.get("y")))
        if e.get("isShot"):
            shots.append((_t(e), side))
    # counter-press: after a loss, does the same club win the ball within 5 s?
    wins = [(_t(e), ids[e["teamId"]]) for e in evs
            if (e.get("type") or {}).get("displayName") in WIN
            and ((e.get("type") or {}).get("displayName") != "Tackle" or _ok(e))]
    j = 0
    for t, side, x, y in losses:
        out[side]["losses"] += 1
        out[side]["lgrid"][cell(x, y)] += 1
        if x < 33.3:
            out[side]["own_loss"] += 1
        while j < len(wins) and wins[j][0] < t:
            j += 1
        k = j
        while k < len(wins) and wins[k][0] <= t + 5:
            if wins[k][1] == side:
                out[side]["regain"] += 1
                break
            k += 1
    for t, side in high:
        if any(side == s2 and t < t2 <= t + 10 for t2, s2 in shots):
            out[side]["press_shot"] += 1
    return out
