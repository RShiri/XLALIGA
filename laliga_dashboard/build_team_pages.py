#!/usr/bin/env python3
"""Build the per-club "Team page" data: one file per season, team_pages/<season>.js.

    window.LL_TEAMPAGE[<season>] = {
      "league": {<metric>: league average, ...},
      "teams":  {<Team>: {...}}
    }

Everything is derived from what the site already ships (data.js + matches_detail/<id>.js),
so it needs no raw scrapes. Run after build_data.py (it reads data.js for each match's
season, canonical team names and xG).

Per team:
  formations    starting shapes from WhoScored position codes, most used first
  xi            probable XI: the most used shape, each slot filled by whoever started there
                most often (players placed by their position code on a vertical pitch)
  starters      most-used starters (starts, minutes, goals, assists)
  conceded      goals conceded: [x, y, min, player, situation, header?] in the SHOOTER's frame
                (x = 100 is our goal) + zone / situation / body counts
  scored        the same for goals scored
  shotsAgainst  every shot conceded [x, y, xg, goal] (heat of where chances come from)
  channels      final-third entries made and allowed by flank (our left / centre / right)
  metrics       per-game numbers ranked 1..20 across the league (strengths / weaknesses)

Coordinates are WhoScored 0-100, each team attacking towards x = 100, y = 100 on its LEFT.
"""
import collections, glob, json, os, re, statistics

from style_metrics import GX, GY, LISTS, match_style

HERE = os.path.dirname(os.path.abspath(__file__))
DETAIL_DIR = os.path.join(HERE, "matches_detail")
OUT_DIR = os.path.join(HERE, "team_pages")
DATA_JS = os.path.join(HERE, "data.js")

LINES = [("D", {"DR", "DC", "DL"}), ("DM", {"DMC"}), ("M", {"MC", "MR", "ML", "DMR", "DML"}),
         ("AM", {"AMC", "AMR", "AML"}), ("F", {"FW", "FWR", "FWL"})]


def _read(path):
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", open(path, encoding="utf-8").read(), re.S)
    return json.loads(m.group(1)) if m else None


def shape_of(codes):
    """Starting position codes -> '4-2-3-1' style shape, or None if it isn't 1 GK + 10."""
    if len(codes) != 11 or codes.count("GK") != 1:
        return None
    parts = [sum(1 for c in codes if c in group) for _, group in LINES]
    if sum(parts) != 10:
        return None
    return "-".join(str(n) for n in parts if n)


def zone_of(x, y):
    if x >= 94.2 and 36.8 <= y <= 63.2:
        return "six"
    if x >= 83 and 36.8 <= y <= 63.2:
        return "boxC"
    if x >= 83 and 21.1 <= y <= 78.9:
        return "boxW"
    return "out"


def sit_of(s):
    s = (s or "").lower()
    if s.startswith("penalty"):          # not `"pen" in s`: that also matches "open play"
        return "pen"
    if "corner" in s or "set" in s or "free" in s:
        return "set"
    if "fast" in s:
        return "fast"
    return "open"


def channel(y):
    """Flank of the ATTACKING team (y = 100 is its left)."""
    return "L" if y >= 66.7 else ("R" if y < 33.3 else "C")


def avg_pos(T, name):
    ap = T["ap"].get(name) or []
    if not ap:
        return None
    return [round(sum(a[0] for a in ap) / len(ap), 1), round(sum(a[1] for a in ap) / len(ap), 1)]


def add_roles(T, xi, starters):
    """Role from where the player actually plays, not WhoScored's line-up code.

    WhoScored tags a midfield three as MC/MC/MC even when one sits in front of the
    defence and another plays between the lines. Each central midfielder's average
    position (median touch per start, averaged over starts) is compared with the other
    CENTRAL XI players WhoScored put on the same line (DMC / MC / AMC): 2.5+ deeper than
    their mean drops a level (AM -> M -> DM), 2.5+ higher climbs one (a pair moves only
    one way, see below). Wide players are
    left alone (wingers' touches sit high by nature and would skew the mean), and so
    are keepers, defenders and forwards."""
    NAME = ["DM", "M", "AM"]
    LEVEL = {"DMC": 0, "MC": 1, "AMC": 2}
    for p in xi + starters:
        p["ap"] = avg_pos(T, p["name"])
    xs = collections.defaultdict(list)
    for p in xi:
        if p["ap"] and p["pos"] in LEVEL:
            xs[p["pos"]].append(p["ap"][0])
    for p in xi + starters:
        code, ap = p["pos"] or "", p["ap"]
        role = code
        if ap and code in LEVEL and len(xs.get(code) or []) >= 2:
            mean = sum(xs[code]) / len(xs[code])
            step = -1 if ap[0] < mean - 2.5 else 1 if ap[0] > mean + 2.5 else 0
            # a pair only splits one way: an MC/AMC pair marks the one who holds (4-4-2 MC+MC
            # is a holder and a runner, not a DM and a ten); a DMC pair marks the one who goes
            if len(xs[code]) == 2 and step == (1 if code != "DMC" else -1):
                step = 0
            lvl = LEVEL[code] + step
            role = NAME[max(0, min(2, lvl))] + "C"
        p["role"] = role


def main():
    data = _read(DATA_JS)
    if not data:
        raise SystemExit("build_team_pages: data.js missing — run build_data.py first")
    os.makedirs(OUT_DIR, exist_ok=True)
    total_files = 0
    for season, S in sorted((data.get("seasons") or {}).items()):
        teams = collections.defaultdict(lambda: {
            "mp": 0, "shapes": collections.Counter(), "lineups": [], "starts": collections.Counter(),
            "mins": collections.Counter(), "g": collections.Counter(), "a": collections.Counter(),
            "pos": collections.defaultdict(collections.Counter),
            "ap": collections.defaultdict(list),   # per start: median touch (x, y) in the club's own frame
            "conceded": [], "scored": [], "shotsAgainst": [],
            "chMade": collections.Counter(), "chAllowed": collections.Counter(),
            "crossMade": 0, "crossAllowed": 0,
            "xg": 0.0, "xga": 0.0, "shots": 0, "shotsA": 0, "gf": 0, "ga": 0,
            "setGA": 0, "headGA": 0, "lateGA": 0, "bigA": 0, "box": 0, "boxA": 0, "ppda": [],
            "fastGF": 0, "setGF": 0, "headGF": 0,
            "st": collections.Counter(), "tiltA": 0, "poss": [], "lists": {k: [0] * n for k, n in LISTS.items()},
            "gs": {k: [0.0, 0.0, 0.0] for k in ("lead", "level", "trail")},   # minutes, xG for, xG against
            "pairs": collections.Counter(), "made": collections.Counter(),
        })
        for m in S.get("matches") or []:
            if not m.get("played"):
                continue
            path = os.path.join(DETAIL_DIR, f"{m['id']}.js")
            if not os.path.exists(path):
                continue
            d = _read(path)
            if not d:
                continue
            name = {"home": m["home"], "away": m["away"]}
            other = {"home": "away", "away": "home"}
            style = match_style(season, m["id"])
            if style:
                for sd in ("home", "away"):
                    for k in LISTS:
                        tl = teams[name[sd]]["lists"][k]
                        for i, v in enumerate(style[sd].pop(k)):
                            tl[i] += v
                    teams[name[sd]]["st"].update(style[sd])
                    teams[name[sd]]["tiltA"] += style[other[sd]]["tilt"]
            # game state: minutes and xG while leading / level / trailing, from the checked goal
            # timeline (m.gt, only stored when the goals add up) and the shot minutes
            gt = m.get("gt")
            if gt and gt.get("len"):
                marks = sorted(gt.get("g") or [])

                def diff_at(minute):   # home goals minus away goals scored before this minute
                    return sum(1 if s2 == 0 else -1 for mn, s2 in marks if mn < minute)

                def state(dh, sd):
                    v = dh if sd == "home" else -dh
                    return "lead" if v > 0 else "trail" if v < 0 else "level"
                cuts = [0] + [mn for mn, _ in marks] + [gt["len"]]
                for a, b in zip(cuts, cuts[1:]):
                    if b > a:
                        dh = diff_at(a + 0.5)   # the score just after minute a holds until b
                        for sd in ("home", "away"):
                            teams[name[sd]]["gs"][state(dh, sd)][0] += b - a
                for sh in d.get("shots") or []:
                    if sh.get("team") not in ("home", "away") or sh.get("min") is None:
                        continue
                    dh = diff_at(sh["min"])
                    for sd in ("home", "away"):
                        slot = teams[name[sd]]["gs"][state(dh, sd)]
                        slot[1 if sh["team"] == sd else 2] += sh.get("xg") or 0
            poss = (m.get("stats") or {}).get("possession")
            if poss and len(poss) == 2 and all(isinstance(v, (int, float)) for v in poss):
                teams[name["home"]]["poss"].append(poss[0])
                teams[name["away"]]["poss"].append(poss[1])
            for side in ("home", "away"):
                T = teams[name[side]]
                T["mp"] += 1
                opp = other[side]
                st = ((d.get("lineups") or {}).get(side) or {})
                starters = st.get("starters") or []
                codes = [p.get("pos") for p in starters]
                shape = shape_of(codes)
                if shape:
                    T["shapes"][shape] += 1
                    T["lineups"].append((shape, [(p.get("pos"), p.get("name")) for p in starters]))
                heat = (d.get("heat") or {}).get(side) or {}
                for p in starters:
                    T["starts"][p["name"]] += 1
                    T["pos"][p["name"]][p.get("pos")] += 1
                    pts = heat.get(p["name"]) or []
                    if len(pts) >= 20:   # at least 10 touches, else the median is noise
                        T["ap"][p["name"]].append((statistics.median(pts[0::2]), statistics.median(pts[1::2])))
                for p in starters + (st.get("subs") or []):
                    T["mins"][p["name"]] += p.get("mins") or 0
                    T["g"][p["name"]] += p.get("g") or 0
                    T["a"][p["name"]] += p.get("a") or 0
                xg_us = m.get("xg_home" if side == "home" else "xg_away") or 0
                xg_them = m.get("xg_away" if side == "home" else "xg_home") or 0
                T["xg"] += xg_us
                T["xga"] += xg_them
                gf = m["hs"] if side == "home" else m["as"]
                ga = m["as"] if side == "home" else m["hs"]
                T["gf"] += gf
                T["ga"] += ga
                if m.get("box"):
                    T["box"] += m["box"][0 if side == "home" else 1]
                    T["boxA"] += m["box"][1 if side == "home" else 0]
                pp = m.get("ppda_home" if side == "home" else "ppda_away")
                if pp:
                    T["ppda"].append(pp)
                for s in d.get("shots") or []:
                    if s.get("x") is None:
                        continue
                    rec = [round(s["x"], 1), round(s["y"], 1), s.get("min"), s.get("player"),
                           sit_of(s.get("sit")), 1 if s.get("body") == "Header" else 0]
                    if s.get("team") == side:
                        T["shots"] += 1
                        if s.get("goal"):
                            T["scored"].append(rec)
                            T["setGF"] += rec[4] == "set"
                            T["fastGF"] += rec[4] == "fast"
                            T["headGF"] += rec[5]
                    elif s.get("team") == opp:
                        T["shotsA"] += 1
                        T["bigA"] += 1 if s.get("big") else 0
                        T["shotsAgainst"].append([rec[0], rec[1], round(s.get("xg") or 0, 3),
                                                  1 if s.get("goal") else 0])
                        if s.get("goal"):
                            T["conceded"].append(rec)
                            T["setGA"] += rec[4] == "set"
                            T["headGA"] += rec[5]
                            T["lateGA"] += 1 if (s.get("min") or 0) >= 76 else 0
                for p in d.get("passes") or []:
                    if not p.get("ok") or p.get("ex") is None:
                        continue
                    if p.get("team") == side and p.get("recv") and p["recv"] != p.get("player"):
                        T["pairs"][tuple(sorted((p["player"], p["recv"])))] += 1   # pass network, both directions
                        T["made"][p["player"]] += 1
                    if p["x"] < 66.7 <= p["ex"]:          # completed pass into the final third
                        ch = channel(p["ey"])
                        if p.get("team") == side:
                            T["chMade"][ch] += 1
                        elif p.get("team") == opp:
                            # their left is OUR right: store it in our own frame
                            T["chAllowed"][{"L": "R", "R": "L", "C": "C"}[ch]] += 1
                    if p.get("cross"):
                        if p.get("team") == side:
                            T["crossMade"] += 1
                        elif p.get("team") == opp:
                            T["crossAllowed"] += 1

        out_teams = {}
        metric_rows = {}
        for team, T in teams.items():
            mp = T["mp"] or 1
            shapes = T["shapes"].most_common()
            xi = []
            if shapes:
                top = shapes[0][0]
                ups = [l for s, l in T["lineups"] if s == top]
                # the most common position layout within that shape gives the slots
                layout = collections.Counter(tuple(sorted(c for c, _ in l)) for l in ups).most_common(1)[0][0]
                slot_counts = collections.defaultdict(collections.Counter)
                for l in ups:
                    for code, nm in l:
                        slot_counts[code][nm] += 1
                used = set()
                for code in sorted(layout, key=lambda c: (c != "GK", c)):
                    cands = [(n, c) for n, c in slot_counts[code].most_common() if n not in used]
                    if not cands:   # nobody started in that exact slot often: fall back to most starts
                        cands = [(n, c) for n, c in T["starts"].most_common() if n not in used]
                    nm, c = cands[0]
                    used.add(nm)
                    xi.append({"pos": code, "name": nm, "slot": slot_counts[code][nm],
                               "starts": T["starts"][nm], "mins": T["mins"][nm],
                               "g": T["g"][nm], "a": T["a"][nm]})
            starters = [{"name": n, "starts": c, "mins": T["mins"][n], "g": T["g"][n], "a": T["a"][n],
                         "pos": T["pos"][n].most_common(1)[0][0]}
                        for n, c in T["starts"].most_common(18)]
            add_roles(T, xi, starters)

            def zones(lst):
                z = collections.Counter(zone_of(r[0], r[1]) for r in lst)
                s = collections.Counter(r[4] for r in lst)
                return {"zone": dict(z), "sit": dict(s), "head": sum(r[5] for r in lst)}

            # pass network of the probable XI: nodes at average position, links = completed passes
            # between the two players (either direction) per game; weak links are dropped
            names = [p["name"] for p in xi if p.get("ap")]
            idx = {n: i for i, n in enumerate(names)}
            edges = []
            for (a, b), c in T["pairs"].items():
                if a in idx and b in idx and c / mp >= 1.5:
                    edges.append([idx[a], idx[b], round(c / mp, 1)])
            net = {"nodes": [[n, next(p["ap"] for p in xi if p["name"] == n), round(T["made"][n] / mp, 1),
                              next(p.get("role") or p["pos"] for p in xi if p["name"] == n)] for n in names],
                   "edges": sorted(edges, key=lambda e: -e[2])}
            out_teams[team] = {
                "mp": T["mp"],
                # every starter's most common starting position this season (players.js `pos` is the
                # last match's, often "Sub") -> the player comparison page groups by it
                "ppos": {nm: c.most_common(1)[0][0] for nm, c in T["pos"].items() if c},
                "winGrid": T["lists"]["grid"] if sum(T["lists"]["grid"]) else None,
                "lossGrid": T["lists"]["lgrid"] if sum(T["lists"]["lgrid"]) else None,
                # pass sonar per direction bin: [share of open-play passes %, avg length m, completion %]
                "sonar": ([[round(c / sum(T["lists"]["sonar"]) * 100, 2),
                            round(T["lists"]["sonar_len"][i] / c, 1) if c else 0,
                            round(T["lists"]["sonar_ok"][i] / c * 100) if c else 0]
                           for i, c in enumerate(T["lists"]["sonar"])] if sum(T["lists"]["sonar"]) else None),
                # game state: [minutes, xG for per 90, xG against per 90] while leading / level / trailing
                "gameState": {k: [round(v[0]), round(v[1] / v[0] * 90, 2) if v[0] >= 30 else None,
                                  round(v[2] / v[0] * 90, 2) if v[0] >= 30 else None] for k, v in T["gs"].items()},
                "net": net,
                "formations": [[s, n] for s, n in shapes],
                "xi": xi,
                "starters": starters,
                "conceded": T["conceded"], "concededSum": zones(T["conceded"]),
                "scored": T["scored"], "scoredSum": zones(T["scored"]),
                "shotsAgainst": T["shotsAgainst"],
                "channels": {"made": dict(T["chMade"]), "allowed": dict(T["chAllowed"]),
                             "crossMade": T["crossMade"], "crossAllowed": T["crossAllowed"]},
            }
            metric_rows[team] = {
                "xg": T["xg"] / mp, "xga": T["xga"] / mp, "gf": T["gf"] / mp, "ga": T["ga"] / mp,
                "finish": (T["gf"] - T["xg"]) / mp, "keep": (T["xga"] - T["ga"]) / mp,
                "shots": T["shots"] / mp, "shotsA": T["shotsA"] / mp, "bigA": T["bigA"] / mp,
                "setGA": T["setGA"] / mp, "headGA": T["headGA"] / mp, "lateGA": T["lateGA"] / mp,
                "setGF": T["setGF"] / mp, "fastGF": T["fastGF"] / mp, "headGF": T["headGF"] / mp,
                "box": T["box"] / mp, "boxA": T["boxA"] / mp,
                "ppda": (sum(T["ppda"]) / len(T["ppda"])) if T["ppda"] else None,
                "cross": T["crossMade"] / mp, "crossA": T["crossAllowed"] / mp,
            }
            st = T["st"]

            def pct(a, b):
                return a / b * 100 if b else None
            metric_rows[team].update({
                "poss": (sum(T["poss"]) / len(T["poss"])) if T["poss"] else None,
                "block": (st["def_x"] / st["def_n"]) if st["def_n"] else None,
                "highTO": st["high_to"] / mp if st["def_n"] else None,
                "long": pct(st["long"], st["passes"]),
                "gkShort": pct(st["gk_short"], st["gk"]),
                "tilt": pct(st["tilt"], st["tilt"] + T["tiltA"]),
                "aerial": pct(st["aer_won"], st["aer"]),
                "cpress": pct(st["regain"], st["losses"]),
                "fouls": st["fouls"] / mp if st["def_n"] else None,
                "pressShot": st["press_shot"] / mp if st["def_n"] else None,
                "ownLoss": st["own_loss"] / mp if st["def_n"] else None,
            })

        # rank 1 = best in the league for each metric (direction per metric)
        lower_better = {"xga", "ga", "shotsA", "bigA", "setGA", "headGA", "lateGA", "boxA", "ppda", "crossA", "fouls", "ownLoss"}
        league = {}
        keys = sorted({k for r in metric_rows.values() for k in r})
        for k in keys:
            vals = [(t, r[k]) for t, r in metric_rows.items() if r[k] is not None]
            if not vals:
                continue
            league[k] = round(sum(v for _, v in vals) / len(vals), 3)
            order = sorted(vals, key=lambda tv: tv[1], reverse=k not in lower_better)
            for i, (t, v) in enumerate(order, 1):
                out_teams[t].setdefault("metrics", {})[k] = [round(v, 3), i]
        payload = {"league": league, "n": len(out_teams), "teams": out_teams, "grid": [GX, GY]}
        path = os.path.join(OUT_DIR, f"{season}.js")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("window.LL_TEAMPAGE=window.LL_TEAMPAGE||{};window.LL_TEAMPAGE[" + json.dumps(season) + "]=")
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
            fh.write(";\n")
        total_files += 1
        print(f"  {season}: {len(out_teams)} teams -> {os.path.relpath(path, HERE)} "
              f"({os.path.getsize(path) // 1024} KB)")
    print(f"build_team_pages: wrote {total_files} season file(s)")


if __name__ == "__main__":
    main()
