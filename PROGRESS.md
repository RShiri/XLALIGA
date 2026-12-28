# PROGRESS — XLALIGA

Running log of the La Liga pipeline: every scrape, every platform change, and the lessons
behind both. Newest entries first in each section.

Rows under **Scrape log** are appended **automatically** by `laliga/progress_log.py`, which is
called from `run_match.py`, `scrape_whoscored.py`, `backfill.py` and the dashboard's **Scraper**
button — every scrape lands here whether it was a scheduled task, a bulk backfill, or a click.
Write the Platform and Lessons sections by hand, from the dashboard's Scraper panel ("Log a
note"), or with:

```
py laliga/progress_log.py platform "what changed"
py laliga/progress_log.py lesson --worked "what to keep doing"
py laliga/progress_log.py lesson --failed "what not to repeat"
py laliga/progress_log.py show --limit 20
```

Sister project: **[XEPL](https://github.com/RShiri/XEPL)** keeps the same journal at its own
`PROGRESS.md`. The two codebases are twins — a lesson learned in one is nearly always true in
the other, so when you add an entry here, consider adding it there too.

## Platform updates & changes

<!-- progress:platform -->
- **2026-12-28** — Weekly update (2026-27): schedule rc=0, backfill rc=0, took 30s, committed and pushed
- **2026-12-22** — Weekly update (2026-27): schedule rc=0, backfill rc=0, took 410s, committed and pushed
- **2026-12-20** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1732s
- **2026-12-13** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1660s
- **2026-12-13** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1508s
- **2026-12-12** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1272s
- **2026-12-12** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1177s
- **2026-12-12** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1158s
- **2026-12-10** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1174s
- **2026-12-08** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 29s
- **2026-12-08** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 36s
- **2026-12-08** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1403s
- **2026-12-07** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1233s
- **2026-12-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1170s
- **2026-12-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1099s
- **2026-12-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1122s
- **2026-12-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 61s
- **2026-12-05** — Team Lab: new Game state table (share of match time leading / level / trailing, net minutes, scored first, points won from behind, points dropped from winning positions), from a per-match goal timeline m.gt that build_data.py reads from matches_detail. The Box entries and Distance tables had code in app.js but no host element in index.html, so they never showed; both now have cards.
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 52s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 53s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 53s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 54s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 53s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 53s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 58s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 62s
- **2026-12-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 63s
- **2026-12-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 61s
- **2026-12-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 61s
- **2026-12-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 52s
- **2026-12-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 58s
- **2026-12-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 64s
- **2026-12-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 54s
- **2026-12-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 65s
- **2026-12-02** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 76s
- **2026-12-01** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 76s
- **2026-12-01** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 73s
- **2026-12-01** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 49s
- **2026-12-01** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 52s
- **2026-12-01** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 93s
- **2026-11-30** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1143s
- **2026-11-29** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1610s
- **2026-11-29** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1187s
- **2026-11-29** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 124s
- **2026-11-29** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1247s
- **2026-11-29** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1500s
- **2026-11-28** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1618s
- **2026-11-28** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 2171s
- **2026-11-28** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1615s
- **2026-11-28** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1342s
- **2026-11-24** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 25s
- **2026-11-24** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1100s
- **2026-11-23** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1030s
- **2026-11-22** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1034s
- **2026-11-22** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1200s
- **2026-11-22** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1150s
- **2026-11-21** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1120s
- **2026-11-21** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1152s
- **2026-11-21** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1168s
- **2026-11-21** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1238s
- **2026-11-17** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 33s
- **2026-11-10** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 46s
- **2026-11-08** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1890s
- **2026-11-08** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-08** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-08** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-08** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-08** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-08** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-08** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-01** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-01** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-01** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-11-01** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-10-15** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 65s
- **2026-10-13** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1252s
- **2026-10-11** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 1658s
- **2026-10-11** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: To https://github.com/RShiri/XLALIGA.git ! [rejected] main -> main (fetch first) error: failed to push some refs to 'https://github.com/RShiri/XLALIGA.git' hint: Updates were rejected because , took 2585s
- **2026-10-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: To https://github.com/RShiri/XLALIGA.git ! [rejected] main -> main (fetch first) error: failed to push some refs to 'https://github.com/RShiri/XLALIGA.git' hint: Updates were rejected because , took 30s
- **2026-09-22** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 744s
- **2026-09-22** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 23024s
- **2026-09-20** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-09-20** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=True, took 23s
- **2026-09-17** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-09-16** — Weekly update (2026-27): skipped — another update was still running after 20 min (it re-scans the whole season)
- **2026-09-15** — Shipped xT (per-90, progressive-only, per xt_prototype.py's resolved design) and integrated the trained xgot_core model into build_match_details.py (xgot_model field) and build_players.py (goals-prevented now prefers full-coverage model over FotMob's partial one). Verified live: Trent Alexander-Arnold tops xT-added, Joan Garcia tops goals-prevented.
- **2026-09-15** — Resolved the xT leaderboard bias flagged earlier: per-90 + progressive-actions-only (item 3's definition) produces a sensible creativity leaderboard (Trent Alexander-Arnold, Alex Baena, Arda Guler) vs raw sums (dominated by centre-backs/keepers). Recommended default if xT ever ships: per-90, progressive-only, 900+ min floor. Still a prototype, not wired into anything.
- **2026-09-15** — Prototyped xT (Expected Threat, PLAN_new_models.md item 5) in xg_core/xt_prototype.py: 16x12 zone grid, Markov transition model, value surface via fixed-point iteration. Value surface itself is sound (validated against La Liga 2025-26). Raw per-action leaderboard is dominated by centre-backs/keepers (known xT caveat, not a bug) -- left as an open design question rather than shipped. Not yet a package or wired into any dashboard.
- **2026-09-15** — Added goalkeeper goals-prevented (xGOT faced - conceded, via FotMob's xgot), progressive passes/carries per player (StatsBomb definition), and PPDA per team (season avg) -- PLAN_new_models.md items 2-4. All pure arithmetic, no new model. GK/progressive stats surface via Standouts; PPDA is a new Standings column.
- **2026-09-15** — xGOT: FotMob's per-shot xGOT surfaced (xgot_fotmob in build_match_details.py, mirrors xg_fotmob/xg_understat), and _fotmob_shots backfilled across ~97% of raw matches (was ~10%) so it actually has coverage. Also trained a placement-based xGOT model in C:\Users\puzik\XG V3 (xgot_core/: 47,189 on-target shots, La Liga+EPL, AUC 0.937, corr 0.893 vs FotMob's own xGOT) -- not yet integrated into any dashboard build.
- **2026-09-15** — Added player headshot photos: FotMob player id captured per lineup (_fotmob_player_ids, scraper.py), matched to WhoScored-keyed player records by team+surname in build_players.py (Players table) and build_match_details.py (Match Centre lineups); backfilled across all ~1570 already-scraped matches via a one-off HTTP re-fetch (laliga/backfill_fotmob_player_ids.py). 96% of players matched a photo.
- **2026-09-13** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 14s
- **2026-09-08** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 13s
- **2026-09-08** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 840s
- **2026-09-07** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 856s
- **2026-09-07** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 832s
- **2026-09-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 990s
- **2026-09-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git commit failed: On branch feat/dashboard-beta Changes not staged for commit: (use "git add/rm <file>..." to update what will be committed) (use "git restore <file>..." to discard changes in working directory) mo, took 980s
- **2026-09-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 850s
- **2026-09-06** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 859s
- **2026-09-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 851s
- **2026-09-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 834s
- **2026-09-05** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 903s
- **2026-09-04** — Weekly update (2026-27): schedule rc=0, backfill rc=0, pushed=False, git push failed: fatal: The current branch feat/dashboard-beta has no upstream branch. To push the current branch and set the remote as upstream, use git push --set-upstream origin feat/dashboard-beta To have th, took 882s
- **2026-09-03** — Match Centre: in-browser 'Download image' (match_export.js) draws scoreboard, goals, stat bars and shot map to a canvas PNG in the Broadcast skin; works on GitHub Pages with no server. Pipeline PNG kept as secondary link.
- **2026-09-03** — render_missing.py: renders PNGs from raw JSONs for bulk-scraped matches (MD3 26/27 had none) and publishes to laliga_png/; build_data links the published copy; Match Centre PNG button falls back to the season record; first rebuild step in server.py
- **2026-09-03** — feat/dashboard-beta: Broadcast Kinetic skin (direction B) applied site-wide: lime signal colour, chamfered plates, slanted tabs/chips, hatched bars, Barlow Condensed/Barlow, champion lower-third, winner-coloured match-stat bars
- **2026-09-02** — backfill.py's end-of-batch rebuild (renderer._refresh_web_dashboard_db) now runs build_split.py last, so the scheduled weekly/per-fixture tasks regenerate the per-season bundles the redesigned site actually loads (data/index.js + data/<season>.js). Before this only the Scraper button and build_site.py did, so an automated scrape would have left the live site on stale bundles.
- **2026-09-02** — feat/dashboard-beta: new 'Telemetry' skin (cyan signal colour, grid ground, bracketed panels, Chakra Petch + IBM Plex), plus phases 3-5 of the UI audit (single-row header, KPI readouts, sticky phone standings, Match Centre section bar, Player Lab grid, collapsible explainers, empty/loading states)
- **2026-09-02** — feat/dashboard-beta: per-season data bundles (build_split.py -> data/index.js + data/<season>.js, no document.write/Date.now), player_lab keyed by season (fixes cross-season stat bloat), Match Centre team-colour collision guard, design tokens + Bricolage Grotesque/IBM Plex, ARIA tabs + URL hash state, labels/focus/reduced-motion, red text contrast fix
- **2026-08-24** — Added a 'Results & table only' button: build_schedule + build_data + push, no browser, about a minute. The site's standings/results/fixtures/projection never needed Chrome — only the shot maps and Match Centre do — so the safe update is now one click away from the heavy one.
- **2026-08-24** — Matchday reconstruction is now earliest-fit packing: fixtures in date order dropped into the earliest round with a free slot and neither team in it. Beats splitting on team-recurrence (which fragmented the season into 40 rounds) and puts postponed matches back in their real round.
- **2026-08-24** — 2026/27 promoted clubs: added colours for Deportivo A Coruña, Malaga and Racing Santander (plus the FotMob/WhoScored name variants). Crests still need 'py laliga/download_crests.py' on a machine that can reach FotMob's CDN.
- **2026-08-24** — 26/27 readiness sweep: scraper.fotmob_fetch_wc_matches migrated off the retired live-only endpoint to /api/data/matches (legacy XML only if the new one returns nothing); defaultSeason now follows the newest PLAYED season instead of being pinned to 2025-26; backfill/scrape_whoscored --season defaults to the newest schedule on disk; git_ops finally pushes shots.js + player_lab/ and finds the raw JSON under matches/<season>/; build_schedule warns about clubs with no colour or crest.
- **2026-08-24** — FotMob moved the fixture feed: api.fotmob.com/matches?date= is now LIVE-ONLY (root <live>/<exmatches>, ?date ignored) — which is why 2026-27 came back empty on every date. The spine now uses www.fotmob.com/api/data/leagues?id=87&season=2026%2F2027 (whole season in one request, with round numbers), with /api/data/matches?date= as the per-day fallback and the old XML as a last resort.
- **2026-08-23** — build_schedule is now incremental by default: it sweeps from a few days before the last finished match to a fortnight ahead and merges into the existing schedule (--full for the whole season). It also parses the feed as XML or JSON, and says why a sweep found nothing instead of silently reporting 0.
- **2026-08-22** — Scraper panel collapsed to a single '⚡ Update everything' button — picks the season, refreshes fixtures, scrapes what's missing, rebuilds and publishes in one click; the season/action/id/limit controls moved behind an Advanced toggle.
- **2026-08-22** — Scraper panel: added a Commit & push button, made publish-when-done the default, and folded the fixture refresh into the scrape action (optional step — a FotMob outage no longer blocks the scrape). All pushes now go through the local clone's remote instead of git_ops.
- **2026-08-22** — Added this journal (`PROGRESS.md` + `laliga/progress_log.py`) and a
  **Scraper button** in the dashboard, served by the local control API in `server.py`
  (`py server.py` → http://localhost:8778/laliga_dashboard/index.html). The button runs the
  same scrape/rebuild commands as the CLI and writes its result here automatically.
- **2026-07-30** — Match page: calibrated in-play win-probability chart.
- **2026-07-07** — Wired the **v3 (23-feature) xG** + retrained xA into both the dashboard and
  the PNGs; added seasons **2022/23 and 2023/24** (schedule spine + rich WhoScored layer), so
  four full seasons are live (1520 match-centre pages).
- **2026-07-07** — Premium dark/gold theme; Player Lab layout aligned with XEPL.
- **2026-07-04** — Added `.nojekyll` so GitHub Pages serves the static dashboard directly.
- **2026-07-04** — Premier League code extracted out of this repo into standalone
  **RShiri/XEPL**; La Liga stays here.
- **2026-07-03** — `xg_core/` became the canonical model home (no hard-coded coefficients);
  copies vendored into XWORLDCUPTWIT and BCNPROJECT so all three stay identical.
- **2026-07-02** — Render hook now also refreshes `shots.js` + `player_lab/` (26/27-ready).

## Lessons — what worked / what didn't

<!-- progress:lessons -->
- ✅ **Worked** _fotmob_ — FotMob /api/data/* returns 401 without a signed x-mas header (since 30 Nov 2026). The public pages carry the same payload in __NEXT_DATA__ props.pageProps: /leagues/87/fixtures/x?season=A-B and /match/<id>. laliga/fotmob_pages.py maps API URL -> page and every FotMob fetcher falls back to it, token-free. Same fix applies to XEPL. Also: a postponed match keeps its old 'finished' 0-0 unless merge_matches lets a future kickoff un-finish it, and its stub raw file must leave laliga/matches/ or build_data counts it as played.  (2026-12-06)
- ✅ **Worked** _fotmob_ — ESPN results fallback (fill_from_espn) recovered all 8 missing 2026-27 results (MD14 Espanyol-Getafe, MD23 RSO-RMA + BAR-ATM played 2 Dec, five MD15 games); WhoScored goal events matched ESPN on all 8. Two fixes needed on the untested cloud version: ESPN's scoreboard returns 400 for a dates=A-B range, so query one day at a time; and ESPN names Deportivo de La Coruna plain 'Deportivo' (a noise token), so alias it to 'coruna'. Same ESPN fallback applies to XEPL (league eng.1).  (2026-12-06)
- ❌ **Didn't work** _fotmob_ — FotMob outage root cause (from 2026-11-30 ~01:30): FotMob put its JSON endpoints (/api/data/leagues, /api/data/matches, /api/data/matchDetails) behind auth - every token-free call returns HTTP 401, and the old api.fotmob.com/matches?date= XML feed now answers 200 with an empty <live> doc. build_schedule.py swallowed the 401s and printed '14 days answered fine', so every run exited rc=0 with no new results for a week. Also applies to XEPL (same FotMob code path).  (2026-12-06)
- ❌ **Didn't work** — FotMob stopped returning new La Liga results after 30 Nov 2026 (Espanyol-Getafe MD14, two MD23 games on 2 Dec, MD15) but build_schedule.py still exited 0 and rewrote the old file every hour, so weekly_update logged 'schedule rc=0' for 5 days. Now: overdue matches get their score from ESPN's scoreboard, anything still missing makes build_schedule exit 3, finished-detection also accepts status.reason FT/AET/Pen, and auto_update keeps retrying for 7 days instead of 72h.  (2026-12-05)
- ❌ **Didn't work** — Scheduled pushes were rejected (fetch first) from 2026-10-06 because 3 Team Lab commits were pushed to GitHub from elsewhere and never pulled locally. weekly_update.py now merges origin and retries on a rejected push (generated-file conflicts keep the local build).  (2026-10-11)
- ✅ **Worked** — WhoScored pipeline fully recovered for 2026-27: four --redo-partial passes today (21 -> 15 -> 4 -> 1 -> 0 partial matches) via three scraper.py fixes -- (1) connection-reset retry with driver recreation in both whoscored_search_match_id and whoscored_fetch_match, (2) accent-folded + prefix-stripped team-name matching (_ws_team_key, ported from scrape_whoscored.py's proven _key()), (3) treating plain read-timeouts as retriable alongside connection resets. Verified clean with 'py laliga/backfill.py --season 2026-27 --redo-partial' reporting 'Backfill 2026-27: 0 match(es) to scrape (of 50 finished). Backfill done: 0 ok, 0 failed.' with no partial-matches line at all. Ran the full local rebuild chain by hand afterward (render_missing, build_match_details, build_players, build_database, build_shots, build_data, build_player_lab, build_split last) -- matched backfill.py's own automatic rebuild hash exactly (v=aa30b627de), confirming nothing was stale. Spot-verified in a live local server: dashboard shows '50 MATCHES PLAYED · 50 WITH XG', and the Match Centre for a recovered match (5868014, Deportivo A Coruna vs Elche) renders full lineups/pass-network/dribbles/goal-replays with 'Combined from 3 sources: FotMob . WhoScored . Understat'. Per this session's explicit user instruction, changes were committed locally (5 commits) but NOT pushed to origin/main -- that is left for the user to do themselves.  (2026-09-14)
- ❌ **Didn't work** — _looks_like_conn_reset only matched ConnectionResetError/'Connection aborted'/etc, not a plain HTTPConnectionPool 'Read timed out' -- confirmed 2026-09-14 (Malaga vs Deportivo A Coruna, id=5868027, pass 3): base 1 (season-less URL) hit ConnectionResetError twice (both retries used), then base 2 (season-specific URL, the same one that hung for 120s back in the very first sanity test) just stalled past the 120s Selenium read timeout on driver.get() -- a different urllib3 exception class for the same underlying network flakiness, so the retry-and-recreate-driver logic never triggered and the match was reported not-found even though its ID resolves fine. Added 'Read timed out' and 'Max retries exceeded' to _looks_like_conn_reset's marker list.  (2026-09-14)
- ✅ **Worked** — After the accent-key fix (_ws_team_key) and the driver.get(base) retry-continue fix, pass 2 of --redo-partial (2026-09-14, 15 targets from pass 1) recovered 12/15 to full WhoScored data. The 3 remaining (Deportivo A Coruna vs Elche id=5868014, Atletico Madrid vs Villarreal id=5868022, Malaga vs Deportivo A Coruna id=5868027) are confirmed NOT accent/name-matching failures -- verified via full log trace: id=5868014's search found match ID 1993900 cleanly at week 0 (accent fix working correctly), but whoscored_fetch_match then exhausted all 3 retry attempts to ConnectionResetError(10054) in a row (00:53:24, 00:53:50, 00:54:14), all within a ~50s window that also preceded the 01:00 Task-Scheduler lock collision -- looks like a genuinely bad network window, not a code bug. Same signature (search succeeds, fetch retries all reset) suspected for the other two given they ran in the same early window. A third --redo-partial pass should clear these if the network settles.  (2026-09-14)
- ✅ **Worked** — Confirmed the cross-process scrape lock (_runlock.py) is working correctly under real contention: at 2026-09-14T01:00:08 the manual --redo-partial pass 2 batch logged 'scrape_lock: another scraper is running -- waiting...' and paused for ~25 minutes (until 01:25:04) rather than launching a second concurrent Chrome session. Confirmed via Get-ScheduledTask that a per-match Task Scheduler entry (LaLigaScrape_202627_5868058_RealSociedad_vs_AtleticoMadrid, registered by register_tasks.ps1) fired at exactly 1:00:01 AM and held the lock. This explains what would otherwise look like a hang during a long manual batch -- when 26/27 per-match scheduled tasks are armed, a manual backfill run can be delayed by however long the colliding scheduled run takes, and total wall-clock time for a batch is NOT just the sum of per-match durations. Worth checking 'scrape_lock: another scraper is running' in the log (not just process liveness) before concluding a run is stuck.  (2026-09-14)
- ❌ **Didn't work** — The driver.get(base)-reset recovery added earlier (recreate driver, 'break' to try the next base) still lost matches: confirmed 2026-09-14 (Atlético Madrid vs Villarreal, second --redo-partial pass) that BOTH bases hit ConnectionResetError on their very first driver.get() attempt each -- the stage_attempt retry budget (range(1,3)) was only ever consumed by resets INSIDE the week-scan loop, never by a reset on driver.get() itself, so each base effectively got exactly one try before 'scanned 0 week(s) across 2 stage pages'. Changed the except block: on a connection reset, recreate the driver AND continue (retry the SAME base's driver.get(), up to 2 attempts) instead of always break -- only break immediately for a non-reset failure or after the 2nd attempt on this base.  (2026-09-14)
- ❌ **Didn't work** — The connection-reset retry added to whoscored_search_match_id's week-scan loop didn't cover driver.get(base) itself (the navigation BEFORE the week loop starts) -- that had its own except block that just logged a warning and moved to the next base with the SAME driver. Confirmed 2026-09-13 (fotmob-id 5868048, Rayo Vallecano vs Racing Santander): driver.get() on base 1 hit ConnectionResetError(10054), then base 2's driver.get() immediately failed too with WinError 10061 'actively refused' on the SAME now-dead chromedriver session (visible as 3 URL-retry warnings first) -- reported 'scanned 0 week(s) across 2 stage page(s))' even though neither base was genuinely exhausted, just silently swallowed as a real 'not found'. Added the same _looks_like_conn_reset check + driver recreation to this except block that the week-scan loop already had.  (2026-09-13)
- ❌ **Didn't work** — whoscored_search_match_id's h_key/a_key used plain re.sub(r'[^a-z0-9]', '', name.lower()) on the raw team name, which just DELETES an accented char instead of transliterating it and keeps club-suffix noise ('Deportivo ', 'RCD ', etc.) that WhoScored's own href/label usually omits. Confirmed 2026-09-13 during the --redo-partial batch: 'Deportivo A Coruña vs Elche' reported 'not found' after scanning all 82 weeks across BOTH stage pages (not a Cloudflare block -- a genuine key mismatch), h_key computed as 'deportivoacorua' (missing the second n, plus the unstripped 'deportivo' prefix) instead of the WhoScored-matching 'acoruna'. Ported scrape_whoscored.py's proven _key() logic (NFKD accent-fold + club-prefix stripping + the bare-'Deportivo'-means-La-Coruna special case) into scraper.py as _ws_team_key() and switched whoscored_search_match_id to use it -- can't import scrape_whoscored.py's _key() directly since that module imports FROM scraper.py (circular import), so kept identical by hand. Verified: _ws_team_key('Deportivo A Coruña')=='acoruna', _ws_team_key('Real Madrid')=='realmadrid' vs _ws_team_key('Atletico Madrid')=='atleticomadrid' (still distinct, no Real-strip regression). This match needs another --redo-partial pass to pick up the fix -- it was already 'not found' once this batch under the old key logic.  (2026-09-13)
- ❌ **Didn't work** — Superseding the 2026-09-13-earlier lesson 'pinned the 2026-27 season-specific WhoScored URL... season-less redirect stopped working': in the SAME retest above, the season-specific URL (.../Seasons/11213/Spain-LaLiga, now tried first) hung for a full 120s Selenium read-timeout (HTTPConnectionPool read timed out) before falling through, while the season-less URL (.../Regions/206/Tournaments/4/Spain-LaLiga, now second) resolved instantly and correctly found the SAME match used as that lesson's counter-example (Real Madrid vs Rayo Vallecano, WhoScored id 1994162, MD5) at week 0. WhoScored's redirect behaviour is evidently inconsistent over time, not a one-way regression -- reordered _WS_DEFAULT_URLS in laliga/scraper.py to try the season-less URL first (both URLs are still always tried; this only changes which one eats the 120s timeout when one is briefly bad). Saves up to ~2 minutes per match search across a 21-match batch. Evidence: 2026-09-13T22:54:24-22:56:58 in the same run as the retry-recovery lesson above.  (2026-09-13)
- ✅ **Worked** — Retested fotmob-id 5868057 (LALIGA_VISIBLE=1) against a new patch (recreate-driver-and-retry-from-week-0 on ConnectionResetError in whoscored_search_match_id; same isolated-profile/masked-webdriver setup + 3-attempt retry added to whoscored_fetch_match): whoscored_fetch_match hit the SAME ConnectionResetError(10054) on attempt 1/3, recreated its session, and succeeded on attempt 2/3 -- 'WhoScored: parsed 1586 events', saved with _sources=[fotmob, whoscored, understat] (previously this exact failure mode silently fell back to FotMob-only, 42 shot events, no WhoScored/Understat regression). Confirms the retry-with-fresh-driver approach recovers real data instead of just logging a warning and giving up. Evidence: run at 2026-09-13T22:57:21-22:58:03, laliga/matches/2026-27/5868057.json.  (2026-09-13)
- ❌ **Didn't work** — But visible mode is not a full fix on its own: the same run then hit ConnectionResetError(10054, 'An existing connection was forcibly closed by the remote host') about 21s into the week-paging loop (22:44:42-22:45:03Z, 2026-09-13) and fell back to FotMob-only for 5868057. This is the 'whoscored_fetch_match connection reset' item from the prior session's notes, except it happened inside whoscored_search_match_id's paging loop itself, not just in whoscored_fetch_match -- so BOTH functions' network calls (driver.get, find_elements, execute_script click) need retry-on-ConnectionResetError, not just a headless->visible switch. Evidence: full log at run_match --fotmob-id 5868057 --season 2026-27 --no-post with LALIGA_VISIBLE=1, saved 2026-09-13T22:45:03.  (2026-09-13)
- ✅ **Worked** — LALIGA_VISIBLE=1 confirmed to matter: re-tested fotmob-id 5868057 (Real Madrid vs Rayo Vallecano) with a real Chrome window and whoscored_search_match_id got PAST the initial load this time -- it reached 'scanning stage .../Seasons/11213/Spain-LaLiga' and began the week-paging loop, something headless mode never did (headless logged 'not found' with 0 weeks scanned). This confirms headless is at least PART of the blocker.  (2026-09-13)
- ❌ **Didn't work** — The calendar-pagination fix for whoscored_search_match_id still failed on 2026-09-13: all 21 partial matches were 'not found' within one page load, no evidence of ever paging back. Root cause: the plain-Selenium fallback in scraper.py (used by run_match.py/backfill.py) never isolated its Chrome profile or masked navigator.webdriver, unlike scrape_whoscored.py's proven _plain_driver(), so WhoScored/Cloudflare likely served it a stripped or challenge page with no calendar markup, and the pagination loop had nothing to click on week 0 and gave up instantly. Matched the plain-Selenium setup to _plain_driver() (isolated --user-data-dir, --window-size, navigator.webdriver masking), added the same retry-on-empty-read pattern harvest_ids() already uses (a page can still be mid-load after the fixed sleep), and added diagnostic logging on a week-0 failure (match-link count, prev-button count, HTML byte count, and a Cloudflare-challenge text check) so a repeat failure gives a concrete lead instead of another blind guess.  (2026-09-13)
- ❌ **Didn't work** — whoscored_search_match_id (the single-match lookup used by run_match.py/backfill.py/weekly_update.py/every scheduled task) loaded the tournament page ONCE with no calendar pagination, unlike scrape_whoscored.py's bulk crawler which already pages back week-by-week via #dayChangeBtn-prev. WhoScored's tournament page is now a weekly calendar, not a season-long fixture list, so the single-page scan only ever saw whichever week the page opened to (the current/upcoming one) and reported every earlier match as 'not found' even after pinning the correct season URL. Confirmed: py laliga/backfill.py --season 2026-27 --redo-partial still failed WhoScored for all 19 partial matches (MD1-MD6) post-URL-fix, each logging 'match ID not found (scanned 2 stage page(s))'. Gave whoscored_search_match_id the same #dayChangeBtn-prev pagination harvest_ids already has (up to ~41 weeks back per base URL).  (2026-09-13)
- ❌ **Didn't work** — _parse_fotmob_shots (laliga/scraper.py) mirrored away-team shot x/y (100-x, 100-y) on the theory FotMob gives attacking-perspective coords needing a flip -- but FotMob's shots are ALREADY attacking-perspective (target always high x), same convention as WhoScored events and xg_core's fixed x_sb=120 target (neither of those flips by side). The flip re-mirrored correct away-team coordinates back toward their own goal, so every away shot in a FotMob-only match (WhoScored event stream missing) scored near the model's 0.002 clip floor regardless of true quality. Confirmed on Valencia 0-5 Barcelona (2026-09-06, id 5868049): match total model xG was 0.15 despite 5 real goals, because a close-range finish at raw x=103.9 got flipped to x=-3.9. This is most of what made the XG Efficiency Lab's 2026-27 correlation only r=0.49 and goals run 40% above summed xG -- confirmed the same signature (away shots pinned near the 0.006 floor) in at least 4 of the season's most extreme team-matches, all sharing sources=[fotmob,understat] with no whoscored. Removed the flip; matches already scraped this way need a redo (backfill.py --redo-partial re-attempts WhoScored, which bypasses this parser entirely; anything that still falls back to FotMob-only now stores correct coordinates).  (2026-09-13)
- ❌ **Didn't work** — WhoScored stopped reliably redirecting the season-less tournament URL (Regions/206/Tournaments/4/Spain-LaLiga) to the 2026-27 fixtures list by early September 2026 -- the match-id lookup started missing recent fixtures (Real Madrid vs Rayo Vallecano MD5, WhoScored id 1994162) even though the match existed at the explicit .../Seasons/11213/Spain-LaLiga URL. Pinned the season-specific URL as the primary LALIGA_WS_BASES entry, season-less kept as fallback. Season id 11213 is 2026-27 and must be bumped (or overridden via LALIGA_WHOSCORED_URLS) once 2027-28 starts.  (2026-09-13)
- ❌ **Didn't work** — Commit 270ae1d pasted the build_split step into output_filename() instead of the rebuild list: renderer.py on main did not compile (IndentationError line 1386), so any clone at that commit could not import the renderer at all and the batch rebuild never ran build_split. Always py_compile renderer.py after editing the rebuild list.  (2026-09-13)
- ❌ **Didn't work** — Per-fixture tasks use -StartWhenAvailable, so every trigger missed while the PC was off fires together at boot (5 parallel weekly_update.py runs after MD5). Only run_match.py held the scrape lock; weekly_update.py now takes it for the whole run and exits if another instance is still busy.  (2026-09-13)
- ❌ **Didn't work** _whoscored-scrape_ — The user-data-dir fix (below) didn't fully explain today's scrape failures: after 3 failed retry attempts, chrome.exe processes had grown to 150 with only ~1.6GB/16GB RAM free. Each failed attempt crashes chromedriver mid-navigation (driver.get -> WinError 10054/10061) without a driver.quit(), orphaning that launch's Chrome process tree instead of cleaning it up. Under memory pressure this likely cascades: less RAM -> more crashes -> more orphans. Stopped retrying rather than compound it further; left the 150 chrome.exe processes for the user to close/restart rather than mass-killing them (can't safely distinguish orphans from real browser windows from here).  (2026-09-02)
- ❌ **Didn't work** _whoscored-scrape_ — Two back-to-back plain-Selenium scrape attempts (fresh chromedriver, different ports 23506/31626) both failed with WinError 10061/10054 right after launch, while ~50 orphaned chrome.exe processes from the earlier successful MD3 batch scrape were still running on the machine. Root cause not confirmed, but a stale/locked default Chrome user-data-dir is the leading suspect since scrape_whoscored.py's make_driver() doesn't set a unique --user-data-dir. Left the orphaned chrome.exe processes alone (risk of closing the user's own browser tabs) rather than mass-killing them.  (2026-09-02)
- ✅ **Worked** _fotmob-rounds_ — FotMob's season payload (/api/data/leagues?id=87) holds SEVERAL equally long fixture lists; only fixtures.allMatches carries 'round'. build_schedule.py used max(lists, key=len), grabbing a team-centric list with no round field, so the date-based fallback ran and mis-numbered rescheduled games (39 rounds not 38; Real Madrid v Real Sociedad as md3 not md1). Fix: tie-break the list choice on how many entries actually report a round. Also fold accents before declaring a club unknown - FotMob alternates Malaga/Malaga and Deportivo Alaves/Deportivo Alaves, and a miss silently renders the club grey in PNGs.  (2026-08-28)
- ❌ **Didn't work** — Skipping the per-match dashboard refresh in batches silently dropped the Match Centre pages: matches_detail/<id>.js was ONLY written by the per-match path (build_match_details.write_detail), and the end-of-batch rebuild ran the other five builders but not that one. 12 of 14 scraped matches went live with no match page. The batch rebuild now runs build_match_details.main() too.  (2026-08-24)
- ✅ **Worked** — Two cheap wins on scrape time and stability: remember that undetected-chromedriver is broken after the FIRST failure (it was retried at every browser launch — 3x per match, ~5s each plus a driver-patching dance), and stop launching a browser for Understat after it returns nothing twice (it has been dead since the AJAX move). Roughly halves the browser launches per match.  (2026-08-24)
- ❌ **Didn't work** — backfill rebuilt the ENTIRE dashboard after every match (renderer's refresh hook re-reads every season and rewrites every derived file). For a 14-match batch that is 14 full rebuilds racing a live Chrome — it crashed the machine twice. Batches now set LALIGA_SKIP_DASHBOARD_REFRESH=1 and rebuild once at the end.  (2026-08-24)
- ❌ **Didn't work** — FotMob's season payload carries NO round field — confirmed with --dump-sample: each match has only id, home, away, status, pageUrl and an empty tournament.stage. Matchday has to be reconstructed; don't go looking for the field again.  (2026-08-24)
- ✅ **Worked** — Matchday inference now tries the payload order AND kickoff order, validating each by 'no team twice in a round'. FotMob's season view is date-ordered, not round-ordered, so the first attempt fails and the second succeeds — and if both fail it leaves matchday empty instead of publishing a wrong table.  (2026-08-24)
- ❌ **Didn't work** — A WhoScored failure used to be invisible and permanent: the match still saved (FotMob shots only, no event stream), so _already_scraped counted it done and no later run would ever fill in the maps/lineups. backfill now classifies each match none/partial/full and --redo-partial retries only the partials.  (2026-08-24)
- ✅ **Worked** — Probing candidate endpoints from the user's own machine (--probe-endpoints) found the replacement in one shot: /api/matches 404s but /api/data/matches works, and /api/data/leagues returns the entire season. When a source dies, enumerate doors rather than guessing one.  (2026-08-24)
- ❌ **Didn't work** — A sweep printing '0 matches so far' told us nothing: ET.fromstring failures were swallowed by 'except Exception: continue', so a FotMob format change looked identical to 'no fixtures yet'. Failure counters + a verdict line now distinguish blocked / format-changed / no-such-league / not-published.  (2026-08-23)
- ❌ **Didn't work** _deploy_ — `git_ops.push_match_update` copies `data.js`, `players.js`,
  `matches_detail/` and `database/` but **not** `shots.js` or `player_lab/`, so auto-pushed
  matches leave the live Team Lab and Player Lab stale even though the renderer regenerates
  them locally.  (2026-08-22)
- ❌ **Didn't work** _seasons_ — `defaultSeason` is pinned to `"2025-26"` in
  `laliga_dashboard/build_data.py`, and `build_database.py` exports only that default season.
  A new season goes live in the switcher but the site still lands on the old one.  (2026-08-22)
- ✅ **Worked** _scraping_ — when undetected-chromedriver broke on **Chrome 149**
  (`SessionNotCreatedException`), falling back to plain Selenium via Selenium Manager fixed it.
  The fallback catches `except Exception`, not just `ImportError` — keep it that way.  (2026-08-22)
- ❌ **Didn't work** _team matching_ — `scrape_whoscored._key` stripping "real" collapsed
  "Real Madrid" → "madrid", which substring-matched "atletico**madrid**" and **scrambled the
  two Madrid clubs' fixtures**. Keep "real"; verify the mapping is collision-free before any
  bulk re-scrape.  (2026-08-22)
- ✅ **Worked** _data integrity_ — FotMob's historical feed sometimes reports a real result as
  0-0 (2 in 2023/24, 6 in 2024/25). Preferring the scraped WhoScored fulltime score over the
  schedule score in `build_data.py` fixed the standings and made a stale schedule spine
  harmless.  (2026-08-22)
- ❌ **Didn't work** _sources_ — Understat moved to AJAX loading, so the old `JSON.parse`
  blob scrape returns nothing. WhoScored is the bulk source; `laliga/understat.py` still needs
  updating for the new structure.  (2026-08-22)
- ❌ **Didn't work** _publishing_ — publishing PNGs to `LaLiga/` aliased the `laliga/` code
  folder on a case-insensitive filesystem. The publish dir is **`laliga_png/`**
  (env `LALIGA_PNG_SUBDIR`).  (2026-08-22)
- ❌ **Didn't work** _rebuilds_ — `tools/regen_unified.py` can't feed the pass-level xA model
  (derived files lack full pass qualifiers). Use the canonical `laliga_dashboard/build_*.py`
  builders, and point `LALIGA_MATCH_DIR` at a copy that actually has the raw scrapes.  (2026-08-22)
- ❌ **Didn't work** _front-end_ — `players.js` fields are `g`/`a`/`xg`/`mp`, not
  `goals`/`assists`; reading the long names showed 0 for every player.  (2026-08-22)
- ✅ **Worked** _repo size_ — keeping raw match JSONs gitignored (~2 MB each, 769 MB/season)
  and shipping only the derived `matches_detail/*.js` (~74 MB) keeps the repo clonable.  (2026-08-22)

## Scrape log

<!-- progress:scrapes -->
| When | Season | Trigger | Target | Result | Took | Notes |
|---|---|---|---|---|---|---|
| 2026-12-28 23:09 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-22 09:06 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 6m 16s | — |
| 2026-12-20 21:47 | 2026-27 | backfill.py | 3 match(es) | ✅ 3 saved | 28m 19s | — |
| 2026-12-13 21:00 | 2026-27 | backfill.py | 2 match(es) | ✅ 2 saved | 26m 54s | — |
| 2026-12-13 01:27 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 24m 20s | — |
| 2026-12-12 22:54 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 20m 27s | — |
| 2026-12-12 20:52 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 50s | — |
| 2026-12-12 18:22 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 30s | — |
| 2026-12-10 00:22 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 50s | — |
| 2026-12-08 20:33 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-12-08 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-12-08 01:34 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 22m 23s | — |
| 2026-12-07 01:31 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 19m 56s | — |
| 2026-12-06 23:00 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 54s | — |
| 2026-12-06 20:44 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 17m 44s | — |
| 2026-12-06 18:29 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 17m 51s | — |
| 2026-12-06 04:30 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-06 04:11 | 2026-27 | backfill.py | 8 match(es) | ✅ 8 saved | 27m 49s | — |
| 2026-12-05 20:12 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-05 19:57 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-05 18:42 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-05 18:12 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 1s | — |
| 2026-12-05 16:42 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-05 12:42 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-05 10:42 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-12-05 09:42 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-12-05 09:06 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 1s | — |
| 2026-12-04 17:27 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-04 09:27 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-04 05:27 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-04 03:27 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-04 02:27 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-12-04 01:48 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-04 01:47 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 4s | — |
| 2026-12-02 06:12 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-12-01 21:57 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 4s | — |
| 2026-12-01 17:57 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 4s | — |
| 2026-12-01 15:57 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-12-01 14:57 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-12-01 14:12 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-11-30 01:30 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 17s | — |
| 2026-11-29 23:07 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 25m 21s | — |
| 2026-11-29 21:15 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 19m 08s | — |
| 2026-11-29 20:28 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 4s | — |
| 2026-11-29 18:31 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 19m 55s | — |
| 2026-11-29 01:35 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 23m 37s | — |
| 2026-11-28 23:07 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 25m 47s | — |
| 2026-11-28 21:01 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 32m 11s | — |
| 2026-11-28 19:21 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 25m 20s | — |
| 2026-11-28 03:27 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 21m 47s | — |
| 2026-11-24 13:18 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-11-24 01:29 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 17m 44s | — |
| 2026-11-23 01:28 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 16m 50s | — |
| 2026-11-22 22:58 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 16m 54s | — |
| 2026-11-22 19:42 | 2026-27 | backfill.py | 2 match(es) | ✅ 2 saved | 19m 23s | — |
| 2026-11-22 01:30 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 30s | — |
| 2026-11-21 22:59 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 07s | — |
| 2026-11-21 20:45 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 41s | — |
| 2026-11-21 18:30 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 51s | — |
| 2026-11-21 01:31 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 19m 39s | — |
| 2026-11-17 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 3s | — |
| 2026-11-10 07:15 | 2026-27 | backfill.py | 4 match(es) | ✅ 4 saved | 25m 07s | — |
| 2026-11-10 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 6s | — |
| 2026-11-09 06:23 | 2026-27 | backfill.py | backlog MD11-12 · 7 match(es) | ✅ 7 saved | 28m 57s | manual, by date |
| 2026-11-09 05:52 | 2026-27 | backfill.py | 2026-11-08 · 5 match(es) | ✅ 5 saved | 26m 01s | manual, by date |
| 2026-11-08 19:20 | 2026-27 | backfill.py | 3 match(es) | ✅ 3 saved | 19m 35s | — |
| 2026-11-03 07:21 | 2026-27 | backfill.py | 3 match(es) | ✅ 3 saved | 21m 05s | — |
| 2026-11-01 19:23 | 2026-27 | backfill.py | 3 match(es) | ✅ 3 saved | 23m 32s | — |
| 2026-10-27 07:25 | 2026-27 | backfill.py | 3 match(es) | ✅ 3 saved | 25m 31s | — |
| 2026-10-26 01:18 | 2026-27 | backfill.py | 3 match(es) | ✅ 3 saved | 18m 29s | — |
| 2026-10-22 00:18 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 18m 17s | — |
| 2026-10-20 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 1s | — |
| 2026-10-19 01:15 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 14m 51s | — |
| 2026-10-18 22:46 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 45s | — |
| 2026-10-18 18:16 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 16m 27s | — |
| 2026-10-17 22:46 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 16m 28s | — |
| 2026-10-17 20:31 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 16m 26s | — |
| 2026-10-17 18:16 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 16m 34s | — |
| 2026-10-17 01:16 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 16m 19s | — |
| 2026-10-15 02:23 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 2s | — |
| 2026-10-13 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 1s | — |
| 2026-10-13 01:20 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 20m 17s | — |
| 2026-10-12 01:16 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 55s | — |
| 2026-10-11 22:45 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 53s | — |
| 2026-10-11 21:03 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 1s | — |
| 2026-10-11 20:30 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 41s | — |
| 2026-10-11 18:15 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 44s | — |
| 2026-10-11 01:14 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 14m 21s | — |
| 2026-10-10 22:46 | 2026-27 | backfill.py | 2 match(es) | ✅ 2 saved | 15m 50s | — |
| 2026-10-10 01:16 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 52s | — |
| 2026-10-06 12:52 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 1s | — |
| 2026-09-29 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-09-22 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-09-21 23:23 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 59s | — |
| 2026-09-20 21:01 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 46m 13s | — |
| 2026-09-20 18:46 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 45m 48s | — |
| 2026-09-20 07:58 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 1s | — |
| 2026-09-20 01:46 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 45m 54s | — |
| 2026-09-19 23:16 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 46m 24s | — |
| 2026-09-19 21:01 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 46m 12s | — |
| 2026-09-19 18:46 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 46m 12s | — |
| 2026-09-19 01:47 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 46m 55s | — |
| 2026-09-18 14:22 | 2026-27 | backfill.py | 2 match(es) | ✅ 2 saved | 18m 10s | — |
| 2026-09-18 12:20 | 2026-27 | backfill.py | 8 match(es) | ✅ 8 saved | 28m 30s | — |
| 2026-09-15 07:44 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 44m 49s | — |
| 2026-09-14 02:43 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-09-14 02:42 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 15m 31s | — |
| 2026-09-14 02:25 | 2026-27 | backfill.py | 4 match(es) | ✅ 3 saved, 1 already had data | 8m 00s | Third --redo-partial pass, LALIGA_VISIBLE=1, ran fully under both the accent-key fix and the driver.get(base)-continue-retry fix: 3/4 recovered to full WhoScored data cleanly (avg ~2m17s/match once fixes were live), confirming both fixes work. Target grew from the expected 3 to 4 because a 4th match (id=5868058, Real Sociedad vs Atletico Madrid) had been freshly scraped FotMob-only by a colliding Windows Task Scheduler run around 01:00-01:25 (see the scrape-lock-contention lesson). Only 1 remains (Malaga vs Deportivo A Coruna, id=5868027): confirmed NOT an accent-key issue (search resolves the ID fine) -- base 1 hit 2x ConnectionResetError (both retries exhausted), base 2 then hit a 120s HTTPConnectionPool read-timeout, which _looks_like_conn_reset does NOT currently treat as retriable (only aborted/reset connections, not plain timeouts). |
| 2026-09-14 02:25 | 2026-27 | backfill.py | 4 match(es) | ✅ 4 saved | 24m 25s | — |
| 2026-09-14 01:58 | 2026-27 | backfill.py | 15 match(es) | ✅ 15 saved | 1h 06m | — |
| 2026-09-14 00:52 | 2026-27 | backfill.py | 21 match(es) | ✅ 6 saved, 15 already had data | 1h 33m | First --redo-partial pass this session, LALIGA_VISIBLE=1: 21 ok/0 failed per backfill.py, but only 6 of 21 got the full WhoScored event stream -- 15 still FotMob-only. Ran under the connection-reset-retry + URL-reorder + accent-key fixes landed MID-BATCH (scraper.py edits don't affect an already-running process), so most of these 15 are expected to clear on the next --redo-partial pass rather than being genuinely unavailable. |
| 2026-09-14 00:51 | 2026-27 | backfill.py | 21 match(es) | ✅ 21 saved | 1h 44m | — |
| 2026-09-13 23:06 | 2026-27 | run_match.py | FotMob id 5868057 | ✅ 1 saved | 12m 12s | — |
| 2026-09-13 22:53 | 2026-27 | run_match.py | FotMob id 5868057 | ✅ 1 saved | 9m 26s | — |
| 2026-09-13 14:35 | 2026-27 | backfill.py | 19 match(es) | ✅ 19 saved | 28m 45s | — |
| 2026-09-13 04:06 | 2026-27 | backfill.py | 19 match(es) | ✅ 19 saved | 29m 29s | — |
| 2026-09-13 03:14 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-09-08 07:00 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-09-08 01:43 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 13m 51s | — |
| 2026-09-07 23:14 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 14m 00s | — |
| 2026-09-07 01:13 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 13m 43s | — |
| 2026-09-06 22:46 | 2026-27 | backfill.py | 2 match(es) | ✅ 2 saved | 16m 24s | — |
| 2026-09-06 22:46 | 2026-27 | backfill.py | 2 match(es) | ✅ 2 saved | 16m 09s | — |
| 2026-09-06 20:29 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 13m 52s | — |
| 2026-09-06 01:14 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 14m 10s | — |
| 2026-09-05 22:44 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 13m 58s | — |
| 2026-09-05 20:28 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 13m 40s | — |
| 2026-09-05 01:14 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 14m 42s | — |
| 2026-09-04 01:14 | 2026-27 | backfill.py | 1 match(es) | ✅ 1 saved | 14m 13s | — |
| 2026-09-03 19:32 | 2026-27 | scrape_whoscored.py | WhoScored ids 1993919 | ✅ 1 saved | 16s | — |
| 2026-09-03 19:31 | 2026-27 | scrape_whoscored.py | fixtures sweep | ⚠️ 27 already had data, 11 failed | 11m 22s | 3 id(s) not in the schedule |
| 2026-09-03 19:19 | 2026-27 | scrape_whoscored.py | WhoScored ids 5868033 | ⚠️ 1 failed | 25s | — |
| 2026-09-02 14:36 | 2026-27 | scrape_whoscored.py | fixtures sweep | ⚠️ 9 saved, 18 already had data, 11 failed | 11m 12s | 3 id(s) not in the schedule |
| 2026-08-28 19:02 | 2026-27 | backfill.py | 6 match(es) | ✅ 6 saved | 20m 38s | — |
| 2026-08-28 16:13 | 2026-27 | dashboard button | Scrape every played match not scraped yet | ✅ done | 15s | — |
| 2026-08-28 16:13 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-08-28 16:13 | 2026-27 | dashboard button | results & table | ⚠️ no data | 1s | stopped by user |
| 2026-08-28 16:13 | 2026-27 | dashboard button | Scrape every played match not scraped yet | ⚠️ no data | 34s | stopped by user |
| 2026-08-28 16:13 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-08-28 16:08 | 2026-27 | dashboard button | Scrape every played match not scraped yet | ✅ done | 12s | — |
| 2026-08-28 16:08 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-08-28 16:07 | 2026-27 | dashboard button | Scrape every played match not scraped yet | ✅ done | 12s | — |
| 2026-08-28 16:07 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-08-28 16:07 | 2026-27 | dashboard button | Scrape every played match not scraped yet | ⚠️ no data | 14m 40s | stopped by user |
| 2026-08-24 17:14 | 2026-27 | dashboard button | Scrape every played match not scraped yet | ✅ 12 saved | 38m 29s | — |
| 2026-08-24 17:14 | 2026-27 | backfill.py | 12 match(es) | ✅ 12 saved | 37m 49s | — |
| 2026-08-23 03:32 | 2026-27 | dashboard button | Scrape every played match not scraped yet | ✅ done | 2m 13s | — |
| 2026-08-23 03:32 | 2026-27 | backfill.py | 0 match(es) | ⚠️ no data | 0s | — |
| 2026-07-07 | 2022-23 | bulk backfill (historic) | full season · 380 matches | ✅ 380 saved | — | Archived-season WhoScored path; 583 players |
| 2026-07-07 | 2023-24 | bulk backfill (historic) | full season · 380 matches | ✅ 380 saved | — | Archived-season WhoScored path; 598 players |
| 2026-07-04 | 2024-25 | bulk backfill (historic) | full season · 380 matches | ✅ 380 saved | — | Archived-season WhoScored path; 589 players |
| 2026-07-01 | 2025-26 | bulk backfill (historic) | full season · 380 matches | ✅ 380 saved | — | 600 players; the default season |
