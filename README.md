# XLALIGA: La Liga match analytics

Multi-source analytics for Spanish **La Liga**: a standings + results dashboard, an xG
efficiency lab, a per-match "Match Centre" (shot/pass/dribble maps, all-goals reconstruction),
a player leaderboard, and a Poisson **season projection** (title / European / relegation odds).
Ported from the WorldCup2026 analytics system to a round-robin league.

**In it:** four complete seasons, 2022/23 to 2025/26, 380 matches each, and 2026/27 in progress: 172 of 380 played
(25 December 2026). Every played match has its shots, passes and xG: 1,692 in all.

**The site is [RSoccer](https://rshiri.github.io/RSoccer/laliga/)**, one site for seven competitions, which imports what this repository
builds. The first version of the site, with La Liga alone, is still in `laliga_dashboard/index.html`; new pages and design changes go to RSoccer.

New to the code? [`CLAUDE.md`](CLAUDE.md) is the full guide: how things work, commands and gotchas.

## How it works
Two data layers:
1. **Schedule spine (token-free):** `laliga/build_schedule.py` sweeps FotMob's public feed
   for La Liga (league 87) → `laliga/schedules/SCHEDULE_<season>.json` with every fixture's
   real score + matchday. This drives the **standings, results, fixtures and projection** —
   no browser needed.
2. **Rich per-match layer:** `laliga/run_match.py` / `laliga/backfill.py` deep-scrape
   individual games (FotMob + WhoScored + Understat) into `laliga/matches/<season>/<id>.json`,
   adding xG, shot/pass/dribble maps and player stats. The dashboard degrades gracefully —
   a match shows its result/table contribution immediately, its rich views once deep-scraped.

## Quick start
```bash
pip install -r requirements.txt
py laliga/build_schedule.py --season 2026-27     # real results (token-free)
py laliga/download_crests.py                      # club badges
py laliga_dashboard/build_data.py                 # build the dashboard data
py -m http.server 8778                            # open http://localhost:8778/laliga_dashboard/index.html
```
Rich per-match data — the workhorse is the WhoScored crawler (needs Chrome; ~1h/season, resumable):
```bash
py laliga/scrape_whoscored.py --season 2026-27     # scrape every match's events
py laliga_dashboard/build_match_details.py && py laliga_dashboard/build_players.py \
  && py laliga_dashboard/build_database.py && py laliga_dashboard/build_data.py
git add -A && git commit -m "refresh data" && git push
```

## Data sources
**FotMob** (league 87 — fixtures/results/xG), **WhoScored** (event stream: shots/passes/
dribbles/coords), **Understat** (xG + shot-level xG + PPDA + player xG/xA). See
[`DATA_SOURCES.md`](DATA_SOURCES.md) — includes a full field-by-field table of every stat we
scrape, what's already live on the dashboard vs. fetched-but-unused, and what's genuinely not
available from any current source. Full operating guide: [`laliga/README.md`](laliga/README.md).

## Tests
```bash
pip install numpy pandas pytest
python -m pytest -q tests
```
69 tests of the assist and shot rules, the xG model, the builders and the data that ships. They run on GitHub on every push to
`main` and every pull request.

## Layout
`laliga/` pipeline · `laliga_dashboard/` static site + builders · `laliga_png/` published PNGs ·
`team_logos/laliga/` crests.
