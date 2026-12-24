"""Who gets the assist: the one rule for the goal list, the line-ups, the player totals and the pass flag.

The assister of a goal is the Goal event's relatedPlayerId (not for an own goal or a shootout kick).
Until 2026-12-24 the totals counted the qualifier IntentionalGoalAssist instead, which WhoScored leaves
out of about one assist in five (a pass before a solo run, a touch, a rebound), so a player could be
named in the goal list and still show 0 assists. Checked against FotMob's season lists: same totals per
player. A rebound off a team-mate's shot counts, as it does there.

Seasons before RULE_FROM keep the old count: past seasons are frozen (the user's choice, 2026-12-24).
To correct them too, lower RULE_FROM and rebuild.

A source whose relatedPlayerId is only a guess (Sofascore's) names the assister in _assist_player_id and
his pass in _assist_event_id; those win, and relatedPlayerId stays as it is for the xG model.
Standard library only: used by the renderer and the dashboard builders.
"""

RULE_FROM = "2026-27"


def _type(ev):
    t = ev.get("type")
    return t.get("displayName") if isinstance(t, dict) else None


def _quals(ev):
    return {(q.get("type") or {}).get("displayName") for q in ev.get("qualifiers") or []}


def _is_shootout(ev):
    p = ev.get("period") or {}
    return isinstance(p, dict) and (p.get("value") == 5 or "Shoot" in (p.get("displayName") or ""))


def new_rule(match_data):
    """Is this match counted by the goal's assister? (one with no season named is a new one)"""
    return ((match_data.get("meta") or {}).get("season") or RULE_FROM) >= RULE_FROM


def assister(ev):
    """playerId of the player who made this goal, or None (not a goal, own goal, shootout, unassisted)."""
    if _type(ev) != "Goal" or ev.get("isOwnGoal") or "OwnGoal" in _quals(ev) or _is_shootout(ev):
        return None
    return ev["_assist_player_id"] if "_assist_player_id" in ev else ev.get("relatedPlayerId")


def assists(match_data):
    """playerId -> assists in the match."""
    out = {}
    new = new_rule(match_data)
    for ev in match_data.get("events") or []:
        if new:
            pid = assister(ev)
        else:
            pid = ev.get("playerId") if "IntentionalGoalAssist" in _quals(ev) and not _is_shootout(ev) else None
        if pid is not None:
            out[pid] = out.get(pid, 0) + 1
    return out


def assist_passes(match_data):
    """id(event) of every pass that made a goal. An assist can also be a touch, a tackle or a shot: no pass then."""
    events = match_data.get("events") or []
    if not new_rule(match_data):
        return {id(ev) for ev in events if _type(ev) == "Pass" and "IntentionalGoalAssist" in _quals(ev)}
    want = set()          # eventId is unique per team only
    for ev in events:
        pid = assister(ev)
        if pid is not None:
            eid = ev["_assist_event_id"] if "_assist_player_id" in ev else ev.get("relatedEventId")
            want.add((ev.get("teamId"), eid, pid))
    return {id(ev) for ev in events
            if _type(ev) == "Pass" and (ev.get("teamId"), ev.get("eventId"), ev.get("playerId")) in want}
