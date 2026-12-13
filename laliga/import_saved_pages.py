"""Import WhoScored match pages that a person saved by hand from their own browser.

When WhoScored blocks the scraper, the event stream can still come in: open each match's
"Match Centre" page in a normal browser, save it (Ctrl+S, "Webpage, HTML only" or
"Webpage, Single File"), put the files in one folder, then:

    py laliga/import_saved_pages.py --season 2026-27 --list            # which matches still need it
    py laliga/import_saved_pages.py --season 2026-27 --dir "%USERPROFILE%\\Downloads\\ws_laliga"

Each file's matchCentreData is matched to the schedule by both club names AND the kick-off
date / score (scrape_whoscored.find_fixture), then saved exactly like scrape_whoscored.py saves
a scraped page (save_match), so the builders can't tell the difference. Nothing is fetched from
WhoScored. A match that already has WhoScored data is left alone unless --force.
Then rebuild: set LALIGA_SKIP_DASHBOARD_REFRESH=1, py laliga_dashboard/build_site.py (build_split last).
"""
from __future__ import annotations

import argparse
import json
import quopri
import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from laliga.scrape_whoscored import (extract_mcd, load_schedule, save_match, MATCH_DIR,  # noqa: E402
                                     _exact_match, _teams_match)


# find_fixture with the date/score guard, copied from the Champions League repo (XUCL), because
# laliga.scrape_whoscored has none: a saved page is paired with a schedule fixture only when both
# clubs AND the kick-off date (and the final score, when known) agree.
def _ws_date(mcd):
    """Kick-off date (YYYY-MM-DD) from WhoScored's matchCentreData, or None."""
    for k in ("startTime", "startDate", "timeStamp"):
        v = mcd.get(k)
        if isinstance(v, str):
            m = re.search(r"(\d{4})-(\d{2})-(\d{2})", v) or re.search(r"(\d{2})/(\d{2})/(\d{4})", v)
            if m:
                g = m.groups()
                return f"{g[0]}-{g[1]}-{g[2]}" if len(g[0]) == 4 else f"{g[2]}-{g[1]}-{g[0]}"
    return None


def _fixture_ok(mcd, f, max_days=3):
    """Guard against pairing a WhoScored game with the same two clubs' fixture from ANOTHER
    season (the fixtures page only lists the live season, so a 2026-27 Liverpool v Atletico was
    once saved over 2025-26's). The kick-off dates must agree within a few days, and when the
    schedule already has a final score, WhoScored's must equal it."""
    from datetime import date
    wd, fd = _ws_date(mcd), (f.get("date") or f.get("kickoff_utc") or "")[:10]
    if wd and fd:
        try:
            if abs((date.fromisoformat(wd) - date.fromisoformat(fd)).days) > max_days:
                return False
        except ValueError:
            pass
    if f.get("home_score") is not None and f.get("away_score") is not None:
        want = (int(f["home_score"]), int(f["away_score"]))
        hsc = (mcd.get("home") or {}).get("scores") or {}
        asc = (mcd.get("away") or {}).get("scores") or {}
        # the schedule's score is the 120' one after extra time; WhoScored keeps 90' in "fulltime"
        # ("running" is the final total on some pages; skip anything that isn't a number)
        got = []
        for k in ("fulltime", "extratime", "running"):
            try:
                got.append((int(hsc.get(k)), int(asc.get(k))))
            except (TypeError, ValueError):
                pass
        # top-level strings: "score" (final), "ftScore", "etScore" as "5 : 0"
        for k in ("score", "ftScore", "etScore"):
            m = re.match(r"\s*(\d+)\s*:\s*(\d+)", str(mcd.get(k) or ""))
            if m:
                got.append((int(m.group(1)), int(m.group(2))))
        # after extra time the providers disagree on which score is "the" score; the date
        # check above already pins the game, so don't reject an aet match on score alone
        if got and want not in got and not f.get("aet"):
            return False
    return True


def find_fixture(mcd, schedule):
    """The schedule fixture this WhoScored game is: same teams (exact keys first, so "Real Madrid"
    never grabs an Atletico fixture, then contains-matching) AND the same date/score."""
    wh = (mcd.get("home") or {}).get("name", "")
    wa = (mcd.get("away") or {}).get("name", "")
    for test in (_exact_match, _teams_match):
        for f in schedule:
            if test(wh, wa, f["home"], f["away"]) and _fixture_ok(mcd, f):
                return f
    return None



def _scrape_state(season: str, fotmob_id) -> str:
    """'none' | 'partial' | 'full', as backfill._scrape_state (copied: importing backfill pulls in the renderer)."""
    p = MATCH_DIR / season / f"{fotmob_id}.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return "none"
    if not d.get("events"):
        return "none"
    return "full" if "whoscored" in (d.get("_sources") or []) else "partial"

PAGE_EXT = {".html", ".htm", ".mhtml", ".mht", ".txt"}


def read_page(path: Path) -> str:
    """The page's text. A "Single File" save (.mhtml) is quoted-printable: decode it first."""
    raw = path.read_bytes()
    text = raw.decode("utf-8", "replace")
    if path.suffix.lower() in (".mhtml", ".mht") or "Content-Transfer-Encoding: quoted-printable" in text[:5000]:
        text = quopri.decodestring(raw).decode("utf-8", "replace")
    return text


def fotmob_extras(path: Path) -> dict:
    """The non-empty FotMob-only keys (`_fotmob_player_ids` for player photos, `_fotmob_shots` for
    keeper xGOT, ...) of a saved match file, or {} when there is none. save_match writes a fresh file
    from the WhoScored page alone, so these would be lost when a FotMob-only match gets its page."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {k: v for k, v in d.items() if k.startswith("_fotmob") and v}


def carry_fotmob_extras(path: Path, extras: dict) -> None:
    """Put `extras` back into the freshly saved file, without overwriting anything it already has."""
    if not extras:
        return
    d = json.loads(path.read_text(encoding="utf-8"))
    for k, v in extras.items():
        if not d.get(k):
            d[k] = v
    path.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def ws_id(text: str) -> str | None:
    m = re.search(r"/[Mm]atches/(\d+)/(?:[Ll]ive|[Ss]how|[Mm]atch[Rr]eport)", text)
    return m.group(1) if m else None


def todo(season: str) -> list[dict]:
    """Played matches saved without WhoScored data (FotMob shots only, or nothing)."""
    out = []
    for m in load_schedule(season):
        if m.get("finished") and _scrape_state(season, m["fotmob_id"]) != "full":
            out.append(m)
    return sorted(out, key=lambda m: (m.get("matchday") or 0, m.get("kickoff_utc") or m.get("date") or ""))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", required=True)
    ap.add_argument("--dir", help="Folder with the saved pages.")
    ap.add_argument("--list", action="store_true", help="List the matches that still need WhoScored data.")
    ap.add_argument("--force", action="store_true", help="Also replace matches that already have WhoScored data.")
    ap.add_argument("--dry-run", action="store_true", help="Match the files to fixtures, save nothing.")
    a = ap.parse_args()

    if a.list or not a.dir:
        need = todo(a.season)
        print(f"{len(need)} played match(es) in {a.season} without WhoScored data:")
        for m in need:
            when = (m.get("kickoff_utc") or m.get("date") or "")[:10]
            print(f"  MD{m.get('matchday') or '?':<2} {when}  {m['home']} v {m['away']}"
                  f"  ({m.get('home_score')}-{m.get('away_score')}, fotmob {m['fotmob_id']})")
        return 0

    folder = Path(a.dir).expanduser()
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in PAGE_EXT)
    if not files:
        print(f"No saved pages (.html/.htm/.mhtml) in {folder}")
        return 1
    schedule = load_schedule(a.season)
    saved = skipped = bad = 0
    seen: dict[int, str] = {}
    for p in files:
        text = read_page(p)
        mcd = extract_mcd(text)
        if not mcd or not mcd.get("events"):
            print(f"  [x] {p.name}: no match data on this page (save the Match Centre page, after it has loaded)")
            bad += 1
            continue
        f = find_fixture(mcd, schedule)
        h = (mcd.get("home") or {}).get("name", "?")
        w = (mcd.get("away") or {}).get("name", "?")
        if not f:
            print(f"  [x] {p.name}: {h} v {w} is not a {a.season} fixture (date or score differ)")
            bad += 1
            continue
        fid = f["fotmob_id"]
        if fid in seen:
            print(f"  [=] {p.name}: same match as {seen[fid]}, skipped")
            skipped += 1
            continue
        seen[fid] = p.name
        state = _scrape_state(a.season, fid)
        if state == "full" and not a.force:
            print(f"  [=] {p.name}: {f['home']} v {f['away']} already has WhoScored data, skipped")
            skipped += 1
            continue
        if a.dry_run:
            print(f"  [ok] {p.name}: {f['home']} v {f['away']} (MD{f.get('matchday')}, {len(mcd['events'])} events) would be saved")
            saved += 1
            continue
        kept = fotmob_extras(MATCH_DIR / a.season / f"{fid}.json")
        out = save_match(mcd, f, a.season)
        carry_fotmob_extras(out, kept)
        print(f"  [ok] {p.name}: {f['home']} v {f['away']} (MD{f.get('matchday')}, {len(mcd['events'])} events)"
              f" -> {out.relative_to(_REPO)}")
        saved += 1

    left = todo(a.season)
    print(f"\n{saved} saved, {skipped} skipped, {bad} not usable. Still without WhoScored data: {len(left)}.")
    for m in left:
        print(f"  MD{m.get('matchday') or '?':<2} {m['home']} v {m['away']}")
    if saved and not a.dry_run:
        print("\nNext: set LALIGA_SKIP_DASHBOARD_REFRESH=1 && py laliga/render_missing.py --season "
              f"{a.season} && py laliga_dashboard/build_site.py")
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.exit(main())
