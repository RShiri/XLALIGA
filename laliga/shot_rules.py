"""What counts as a shot on target, a blocked shot and a keeper's save, from WhoScored's events.

WhoScored has no BlockedShot event: a shot blocked by an outfield player arrives as a SavedShot with
the qualifier "Blocked" (and a Save event with "OutfielderBlock" for the player who blocked it).
A block on the goal line also carries "SavedOffline": that one was going in, so it is on target.
A keeper can also stop a shot that was going wide ("FromShotOffTarget"): not a save in the statistics.

Checked 2026-12-21 against FotMob's match statistics (1,114 team-matches of 2026-27: both counts equal
in all of them) and WhoScored's own totalSaves per player (8,536 team-matches, all equal).
Standard library only: used by the scraper, the renderer and the dashboard builders.
"""


def _type(ev):
    t = ev.get("type")
    return t.get("displayName") if isinstance(t, dict) else None


def _quals(ev):
    return {(q.get("type") or {}).get("displayName") for q in ev.get("qualifiers") or []}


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
        return not (ev.get("isOwnGoal") or "OwnGoal" in _quals(ev))
    return t == "SavedShot" and not is_blocked(ev)


def is_keeper_save(ev):
    return _type(ev) == "Save" and not _quals(ev) & {"OutfielderBlock", "FromShotOffTarget"}


def _is_shootout(ev):
    p = ev.get("period") or {}
    if isinstance(p, dict):
        return p.get("value") == 5 or "Shoot" in (p.get("displayName") or "")
    return "Shoot" in str(p)


def team_counts(events, home_tid, away_tid):
    """{"shots_on_target": {"home", "away"}, "saves": {...}}, penalty shootouts left out."""
    out = {"shots_on_target": {"home": 0, "away": 0}, "saves": {"home": 0, "away": 0}}
    side = {home_tid: "home", away_tid: "away"}
    for ev in events or []:
        s = side.get(ev.get("teamId"))
        if s is None or _is_shootout(ev):
            continue
        out["shots_on_target"][s] += is_on_target(ev)
        out["saves"][s] += is_keeper_save(ev)
    return out
