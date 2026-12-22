"""What counts as a shot on target, a blocked shot and a keeper's save, from WhoScored's events.

WhoScored has no BlockedShot event: a shot blocked by an outfield player arrives as a SavedShot with
the qualifier "Blocked" (and a Save event with "OutfielderBlock" for the player who blocked it).
A block on the goal line also carries "SavedOffline": that one was going in, so it is on target.
A keeper can also stop a shot that was going wide ("FromShotOffTarget"): not a save in the statistics.

Checked 2026-12-21 against FotMob's match statistics (1,114 team-matches of 2026-27: both counts equal
in all of them) and WhoScored's own totalSaves per player (8,536 team-matches, all equal).
An own goal arrives as a Goal event of the team that conceded it: it is not a shot by either side.
Checked the same way: total shots equal FotMob's in all 60 team-matches of 2026-27 with an own goal.
Standard library only: used by the scraper, the renderer and the dashboard builders.
"""


def _type(ev):
    t = ev.get("type")
    return t.get("displayName") if isinstance(t, dict) else None


def _quals(ev):
    return {(q.get("type") or {}).get("displayName") for q in ev.get("qualifiers") or []}


SHOT_TYPES = {"Goal", "SavedShot", "MissedShots", "ShotOnPost", "BlockedShot"}


def is_own_goal(ev):
    return _type(ev) == "Goal" and bool(ev.get("isOwnGoal") or "OwnGoal" in _quals(ev))


def is_shot(ev):
    """Any attempt at the other side's goal: on target, off target, blocked or off the post."""
    return _type(ev) in SHOT_TYPES and not is_own_goal(ev)


def is_blocked(ev):
    """Blocked by an outfield player before it reached the goal (a FotMob-only match says BlockedShot)."""
    t = _type(ev)
    if t not in ("SavedShot", "BlockedShot"):
        return False
    q = _quals(ev)
    return (t == "BlockedShot" or "Blocked" in q) and "SavedOffline" not in q


def is_on_target(ev):
    """A goal, a shot the keeper saved, or one cleared off the goal line. An own goal is not a shot."""
    t = _type(ev)
    if t == "Goal":
        return not is_own_goal(ev)
    return t == "SavedShot" and not is_blocked(ev)


def is_keeper_save(ev):
    return _type(ev) == "Save" and not _quals(ev) & {"OutfielderBlock", "FromShotOffTarget"}


def _is_shootout(ev):
    p = ev.get("period") or {}
    if isinstance(p, dict):
        return p.get("value") == 5 or "Shoot" in (p.get("displayName") or "")
    return "Shoot" in str(p)


def team_counts(events, home_tid, away_tid):
    """{"shots": {"home", "away"}, "shots_on_target": {...}, "saves": {...}}, penalty shootouts left out."""
    out = {"shots": {"home": 0, "away": 0}, "shots_on_target": {"home": 0, "away": 0}, "saves": {"home": 0, "away": 0}}
    side = {home_tid: "home", away_tid: "away"}
    for ev in events or []:
        s = side.get(ev.get("teamId"))
        if s is None or _is_shootout(ev):
            continue
        out["shots"][s] += is_shot(ev)
        out["shots_on_target"][s] += is_on_target(ev)
        out["saves"][s] += is_keeper_save(ev)
    return out


def _period(ev):
    p = ev.get("period") or {}
    return (p.get("value"), p.get("displayName") or "") if isinstance(p, dict) else (None, str(p))


def has_extra_time(events):
    """True when the events run into extra time (WhoScored periods 3 and 4)."""
    for ev in events or []:
        v, name = _period(ev)
        if v in (3, 4) or "Extra" in name:
            return True
    return False


def goals_from_events(events, home_tid, away_tid):
    """(home, away) goals counted from the Goal events: an own goal counts for the other side,
    penalty shoot-out kicks are left out."""
    h = a = 0
    for ev in events or []:
        if _type(ev) != "Goal" or _is_shootout(ev):
            continue
        tid = ev.get("teamId")
        if is_own_goal(ev):
            tid = away_tid if tid == home_tid else home_tid if tid == away_tid else None
        if tid == home_tid:
            h += 1
        elif tid == away_tid:
            a += 1
    return h, a


def final_score(match_data):
    """(home, away) score after extra time. WhoScored's scores.fulltime is the 90-minute score, so a
    match that went to extra time takes its score from the goal events; any other match keeps the
    stored score."""
    home, away = match_data.get("home") or {}, match_data.get("away") or {}
    events = match_data.get("events") or []
    if has_extra_time(events):
        return goals_from_events(events, home.get("teamId"), away.get("teamId"))
    return home.get("score"), away.get("score")
