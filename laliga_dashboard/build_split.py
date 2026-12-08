#!/usr/bin/env python3
"""Split the generated dashboard data into ONE cacheable bundle per season.

    py laliga_dashboard/build_split.py

Reads the monolithic builder outputs (data.js, players.js, shots.js) and writes:

    data/index.js         window.LL_INDEX  = {generated, v, defaultSeason, seasons:{key:{status,label,...}},
                                              teamColors:{team:[primary, secondary]}}
    data/<season>.js      window.LL_DATA.seasons[<season>] / LL_PLAYERS[<season>] / LL_SHOTS[<season>]

The site loads data/index.js statically and then fetches only the season being viewed
(app.js `loadSeason`), so the first paint downloads ~1.7 MB instead of the full 8+ MB
of every season, and a completed season's bundle never changes again (long cache).
`v` is a content hash of the bundles, used as the ?v= cache-buster for the per-season
files and the per-match detail files. Run this after build_data / build_players /
build_shots (build_site.py does).

Also rewrites index.html/match.html's <link>/<script> tags for the front-end code itself
(styles.css, app.js, control.js, match.css, match.js, match_export.js,
portfolio-theme.css, portfolio-content.js) to `file?v=<hash>`.
Those tags are static (no document.write cache-buster — that was itself a bug we fixed:
it forced a fresh download on every single visit), so without a real per-deploy version a
browser can keep serving a stale cached copy for its full Cache-Control lifetime after a
push that fixed something on screen. Re-running this is idempotent: it replaces any
existing ?v=... rather than appending another one.
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(HERE, "data")
sys.path.insert(0, ROOT)


def _read_js(path):
    """Return the JSON object assigned in a `window.X = {...}` builder file."""
    if not os.path.exists(path):
        return {}
    txt = open(path, encoding="utf-8").read()
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", txt, re.S)
    return json.loads(m.group(1)) if m else {}


def _team_colors():
    try:
        from laliga.team_colors import LALIGA_TEAM_COLORS
    except Exception:
        return {}
    return {t: [c.get("primary", ""), c.get("secondary", "")] for t, c in LALIGA_TEAM_COLORS.items()}


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


# Front-end code (not data) that index.html / match.html load with a plain, un-cache-busted
# <link>/<script src>. Versioned together as one hash — they're edited together in practice,
# and a single shared query string keeps this simple.
ASSET_FILES = ["styles.css", "app.js", "control.js", "match.css", "match.js", "match_export.js",
               "team.css", "team.js", "compare.css", "compare.js", "player_compare.js", "portfolio-theme.css", "portfolio-content.js"]
HTML_FILES = ["index.html", "match.html", "team.html", "compare.html", "player_compare.html"]


def _asset_version():
    h = hashlib.sha1()
    for name in ASSET_FILES:
        p = os.path.join(HERE, name)
        if os.path.exists(p):
            with open(p, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()[:10]


def _version_html(names, version):
    """Rewrite <link>/<script> tags for each filename in `names` (a plain filename or a
    'dir/name' path, matched exactly) to `...?v=<version>`, replacing any existing ?v=..."""
    alt = "|".join(re.escape(n) for n in names)
    tag = re.compile(r'((?:href|src)=")(' + alt + r')(?:\?v=[0-9a-f]+)?(")')
    for html_name in HTML_FILES:
        p = os.path.join(HERE, html_name)
        if not os.path.exists(p):
            continue
        txt = open(p, encoding="utf-8").read()
        new_txt = tag.sub(lambda m: m.group(1) + m.group(2) + "?v=" + version + m.group(3), txt)
        if new_txt != txt:
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(new_txt)


# Slim every-season player table for the player profile's "season by season" and "finishing v xG"
# sections (player_compare.js): only the stat columns, with each player's position code already resolved
# from team_pages `ppos`, so those sections don't need all five full season bundles (~8 MB).
PA_FIELDS = ["pid", "name", "team", "pos", "mins", "mp", "g", "a", "xg", "xa", "npg", "npxg", "pen", "rating",
             "shots", "sot", "keyPasses", "xt_added_p90", "passes", "pass_pct", "prog_passes", "dribbles",
             "prog_carries", "touches", "dispossessed", "tackles", "interceptions", "clearances", "aerials", "fouls",
             "saves", "gk_goals_prevented", "gk_goals_conceded", "gk_xgot_faced", "gk_shots_faced"]


def _players_all(seasons, players):
    out = {"fields": PA_FIELDS, "seasons": {}}
    for key in sorted(seasons):
        tp = _read_js_assign(os.path.join(HERE, "team_pages", key + ".js"))
        teams = (tp or {}).get("teams") or {}
        rows = []
        P = players.get(key, [])
        for p in (P if isinstance(P, list) else list(P.values())):
            if not p.get("mins") or not p.get("team"):
                continue
            r = [p.get(f) for f in PA_FIELDS]
            code = ((teams.get(p["team"]) or {}).get("ppos") or {}).get(p["name"])
            if code:
                r[PA_FIELDS.index("pos")] = code
            rows.append(r)
        out["seasons"][key] = {"crests": seasons[key].get("crests", {}), "rows": rows}
    path = os.path.join(OUT_DIR, "players_all.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("// AUTO-GENERATED by build_split.py; do not edit by hand.\n")
        fh.write("window.LL_PSEASONS=" + _dump(out) + ";\n")
    print(f"  data/players_all.js  {os.path.getsize(path) / 1024:.0f} KB")


def _read_js_assign(path):
    """JSON object of a `window.X[...]=` file whose payload is the last `= {...};`."""
    if not os.path.exists(path):
        return None
    txt = open(path, encoding="utf-8").read()
    i = txt.rfind("]=")
    try:
        return json.loads(txt[i + 2:].strip().rstrip(";"))
    except Exception:
        return None


def main():
    asset_v = _asset_version()
    _version_html(ASSET_FILES, asset_v)

    data = _read_js(os.path.join(HERE, "data.js"))
    players = _read_js(os.path.join(HERE, "players.js"))
    shots = _read_js(os.path.join(HERE, "shots.js"))
    seasons = data.get("seasons", {})
    if not seasons:
        print(f"build_split: data.js has no seasons (asset version {asset_v} still written); nothing else to do")
        return
    os.makedirs(OUT_DIR, exist_ok=True)

    digest = hashlib.sha1()
    written = []
    for key in sorted(seasons):
        bundle = (
            "// AUTO-GENERATED by build_split.py — one season per file; do not edit by hand.\n"
            "window.LL_DATA=window.LL_DATA||{seasons:{}};"
            "window.LL_PLAYERS=window.LL_PLAYERS||{};"
            "window.LL_SHOTS=window.LL_SHOTS||{};\n"
            "window.LL_DATA.seasons[" + _dump(key) + "]=" + _dump(seasons[key]) + ";\n"
            "window.LL_PLAYERS[" + _dump(key) + "]=" + _dump(players.get(key, [])) + ";\n"
            "window.LL_SHOTS[" + _dump(key) + "]=" + _dump(shots.get(key, [])) + ";\n"
        )
        path = os.path.join(OUT_DIR, key + ".js")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(bundle)
        digest.update(bundle.encode("utf-8"))
        written.append((key, os.path.getsize(path)))
        # team_pages/<season>.js (build_team_pages.py) is fetched with the same ?v=, so a change
        # there must move the version too.
        tp = os.path.join(HERE, "team_pages", key + ".js")
        for extra in (tp, os.path.join(HERE, "player_pages", key + ".js")):
            if os.path.exists(extra):
                with open(extra, "rb") as fh:
                    digest.update(fh.read())

    index = {
        "generated": data.get("generated", ""),
        "v": digest.hexdigest()[:10],
        "defaultSeason": data.get("defaultSeason") or sorted(seasons)[-1],
        "seasons": {
            k: {
                "status": s.get("status", ""),
                "counts": s.get("counts", {}),
            } for k, s in seasons.items()
        },
        "teamColors": _team_colors(),
    }
    with open(os.path.join(OUT_DIR, "index.js"), "w", encoding="utf-8") as fh:
        fh.write("// AUTO-GENERATED by build_split.py — season list + cache version; do not edit by hand.\n")
        fh.write("window.LL_INDEX=" + _dump(index) + ";\n")
    # data/index.js is what TELLS the page which version of everything else to load
    # (LL_INDEX.v), so it has to be cache-busted too, or a browser can keep serving last
    # week's index.js — with last week's v — for its full Cache-Control lifetime, silently
    # pointing every subsequent data fetch at the wrong version indefinitely. Reuse the
    # season-bundle hash itself as the query param: it's already embedded in this file's
    # own content, so whenever it changes this file's bytes necessarily changed too.
    _version_html(["data/index.js"], index["v"])

    _players_all(seasons, players)

    # Drop bundles for seasons that no longer exist.
    keep = {k + ".js" for k in seasons} | {"index.js", "players_all.js"}
    for f in os.listdir(OUT_DIR):
        if f.endswith(".js") and f not in keep:
            os.remove(os.path.join(OUT_DIR, f))

    for key, size in written:
        print(f"  data/{key}.js  {size / 1024:.0f} KB")
    print(f"build_split: {len(written)} season bundles, v={index['v']}, asset v={asset_v}")


if __name__ == "__main__":
    main()
