# CLAUDE.md — XLALIGA project guide (read this first)

**La Liga match analytics.** Two outputs from one scraped dataset: an interactive **web
dashboard** (`laliga_dashboard/`, static site) and a per-match **PNG infographic**
(`laliga/renderer.py`). Ported from a World Cup 2026 analytics system to a round-robin league.

- **Live site:** https://rshiri.github.io/XLALIGA/  (root `index.html` redirects to `laliga_dashboard/`)
- **GitHub:** https://github.com/RShiri/XLALIGA  (public; GitHub Pages serves `main` root)
- **This folder** is a git clone linked to that repo (`origin` → XLALIGA.git). Commit + push here.

## CURRENT STATE (as of 2026-07)
- **Four full seasons live.** Each is 380/380 played, **380 with xG**, full standings + season
  projection, and a per-match Match Centre — **1520** interactive match-centre pages across the
  four. Pick any from the dashboard's season switcher:
  - **2025/26** — complete, **600 players**. The default season.
  - **2024/25** — complete, **589 players** (added via an archived-season WhoScored scrape).
  - **2023/24** — complete, **598 players** (Real Madrid champions; added 2026-07 same way).
  - **2022/23** — complete, **583 players** (Barcelona champions; added 2026-07 same way).
- **2026/27 = pipeline-ready, empty.** `laliga/schedules/SCHEDULE_2026-27.json` is a placeholder.
  When FotMob publishes the fixtures, one command fills it (see below) and the dashboard's
  season switcher shows it.
- **FotMob 0-0 glitch handling.** FotMob's historical feed occasionally reports a real result
  as 0-0 (2 in 2023/24, 6 in 2024/25). `build_data.py` now prefers the scraped WhoScored
  fulltime score over the schedule score whenever a match has a rich file, so standings stay
  correct. This ALSO makes the stale-2025/26-spine caveat moot: even if
  `schedules/SCHEDULE_2025-26.json` is an older 151-scored spine, the rich files fill every
  played match, so 25/26 stays 380/380 (still fine to re-run `build_schedule.py --season 2025-26`
  to refresh the spine itself).

## Repo layout
```
index.html                     chooser/redirect → laliga_dashboard/
laliga_dashboard/              the website (static, no build step at view time)
  index.html match.html        main dashboard + per-match "Match Centre"
  app.js match.js              front-end (app.js = league views; match.js = match centre)
  styles.css match.css
  data.js players.js shots.js  season-keyed builder outputs ← generated (NOT loaded by the site any more)
  data/index.js                window.LL_INDEX: season list + cache version `v` + team colours ← build_split.py (SHIPPED)
  data/<season>.js             ONE bundle per season (LL_DATA.seasons[s] + LL_PLAYERS[s] + LL_SHOTS[s]),
                               fetched on demand by app.js / match.js ← build_split.py (SHIPPED)
  player_lab/<season>/<team>.js per-team, per-SEASON player event maps ← build_player_lab.py (SHIPPED)
  matches_detail/<id>.js       per-match shots/passes/dribbles/goals/lineups ← generated (SHIPPED)
  team.html team.js team.css   per-club Team page (XI, scouting report, goal maps, flanks, minutes)
  team_pages/<season>.js       its data, all 20 clubs per season ← build_team_pages.py (SHIPPED)
  compare.html compare.js compare.css  "Compare all 20 clubs" page (reads team_pages + the season bundle)
  style_metrics.py             club style counters from the RAW events (used by build_team_pages)
  database/                    CSV + sqlite exports ← generated
  build_data.py build_players.py build_match_details.py build_database.py build_shots.py  builders
  build_split.py               splits the builder outputs into data/index.js + data/<season>.js (run LAST)
  xg_model.py                  shared shot-extraction + xG/xA (routes through xg_core/)
xg_core/                       THE CANONICAL calibrated models: v2 xG + pass-level xA
                               artifacts + XGScorer/XAScorer + training CLIs (see its
                               README; XWORLDCUPTWIT + BCNPROJECT carry vendored copies)
laliga/                        the pipeline
  build_schedule.py            FotMob token-free sweep → schedules/SCHEDULE_<season>.json
  scrape_whoscored.py          bulk WhoScored crawler (the main backfill tool — see below)
  run_match.py                 one-shot per match: scrape→render→refresh→push→whatsapp
  backfill.py                  batch wrapper over run_match
  scraper.py understat.py      3-source scrape/merge (FotMob 87 + WhoScored + Understat)
  renderer.py                  matplotlib PNG
  git_ops.py                   auto-deploy (clone+commit+push generated files + PNG)
  team_colors.py               20 clubs
  download_crests.py           club badges → team_logos/laliga/
  register_tasks.ps1           Windows Task Scheduler (per-match live auto-runs, for 26/27)
  schedules/                   SCHEDULE_<season>.json (fixtures + results + matchday)
  matches/<season>/<id>.json   raw scrapes — GIT-IGNORED (huge; see gotchas)
laliga_png/                    published PNGs (tracked)
team_logos/laliga/             20 crests
```

## Data model — two layers
1. **Schedule spine (token-free, no browser).** `build_schedule.py` sweeps FotMob's public
   feed (`api.fotmob.com/matches?date=`) for **league 87** ("LaLiga") → every fixture with
   real score + matchday. Drives **standings / results / fixtures / projection**.
2. **Rich per-match layer (browser scrape).** Each played match is deep-scraped from WhoScored
   into `laliga/matches/<season>/<id>.json`; the builders derive `matches_detail/<id>.js`
   (the shot/pass/dribble maps + all-goals-map + lineups) and player/xG aggregates. The site
   degrades gracefully — a match shows its result immediately and its rich views once scraped.

`window.LL_DATA` is **keyed by season**; the dashboard has a season switcher. League, not
tournament: a single standings table (UCL/UEL/Conference/relegation zones) + a Poisson season
projection replace the WC group tables / knockout bracket.

## How to run / update
```bash
# view locally (from this folder) — also serves the Scraper button's control API
py server.py               # → http://localhost:8778/laliga_dashboard/index.html
py server.py --no-control  # static files only (plain viewer, no API)

# refresh 2025/26 results/standings (fast, token-free)
py laliga/build_schedule.py --season 2025-26
py laliga_dashboard/build_data.py && py laliga_dashboard/build_split.py

# bring 2026/27 online once FotMob lists fixtures
py laliga/build_schedule.py --season 2026-27
py laliga_dashboard/build_data.py && py laliga_dashboard/build_split.py
powershell -File laliga/register_tasks.ps1 -Season 2026-27   # arm per-match live auto-runs

# (re)scrape rich per-match data (needs Chrome; ~1h for a full season)
py laliga/scrape_whoscored.py --season 2025-26                # full season (resumable)
py laliga/scrape_whoscored.py --season 2025-26 --ids 1914240  # specific WhoScored id(s)
# then render PNGs for anything the bulk crawler scraped (it saves JSON only) + publish to laliga_png/,
# and rebuild everything (build_shots.py reads matches_detail → shots.js for the Team Lab):
py laliga/render_missing.py --season 2025-26
py laliga_dashboard/build_match_details.py && py laliga_dashboard/build_players.py \
  && py laliga_dashboard/build_database.py && py laliga_dashboard/build_shots.py \
  && py laliga_dashboard/build_data.py && py laliga_dashboard/build_player_lab.py \
  && py laliga_dashboard/build_team_pages.py && py laliga_dashboard/build_player_pages.py \
  && py laliga_dashboard/build_split.py
```
**`build_split.py` must run last** (after build_data / build_players / build_shots): the site only
loads `data/index.js` + `data/<season>.js`, so without it the dashboard silently shows the previous
build. `build_site.py` and the Scraper button's rebuild already include it.
**`scrape_whoscored.py` is the workhorse** for rich data: WhoScored match ids aren't
range-enumerable, so it pages the **weekly** fixtures calendar back (`#dayChangeBtn-prev`),
scrapes each `/Matches/<id>/Live` `matchCentreData`, and maps it to the schedule by team names.
Resumable (skips matches already saved with events).

## Scraper button (no waiting for scheduled tasks)
`py server.py` serves the dashboard **and** a loopback control API (`/api/*`). While it runs, a
**⚡ Scraper** button appears in the dashboard header — on the local copy and on the live site
(the API sends the CORS + Private-Network headers Chrome needs for an https page calling
loopback). It runs the same commands the CLI does, streams their output into the panel, and
writes the outcome to `PROGRESS.md`:
refresh fixtures · scrape everything not yet scraped (optionally one matchday, or capped) ·
scrape specific WhoScored ids · scrape one FotMob id · rebuild the dashboard · commit + push.
**The panel is one button** — *⚡ Update everything*: it picks the season (the one with unscraped
played matches, else the newest), refreshes the fixture list, scrapes what's missing, rebuilds and
pushes. The fixture refresh is an optional step, so a FotMob outage doesn't block the scrape.
Everything else — season/action pickers, id and limit fields, a **Commit & push** button — lives
behind **Advanced ▾**. Pushing always goes through the local clone's own remote, never `git_ops`'
`XWORLDCUPTWIT_REPO`.
The browser never sends a command — it picks an action name and `server.py` builds the argv
(`server.ACTIONS`). Front-end: `laliga_dashboard/control.js` (injects nothing when no server
answers, so the public site is untouched). Optional shared secret: `LALIGA_CONTROL_TOKEN`.

## PROGRESS.md — the running journal
`PROGRESS.md` at the repo root logs **every scrape** (auto row from `run_match.py`,
`scrape_whoscored.py`, `backfill.py` and the Scraper button), **platform/site changes**, and
**what worked / what didn't** so the same mistakes aren't repeated. Append with
`py laliga/progress_log.py {scrape|platform|lesson|show}` or from the Scraper panel's note box.
XEPL keeps the same journal — a lesson in one repo usually applies to the other.

## Deploy / push
- `.env` is git-ignored — copy `.env.template` → `.env` and set `GIT_TOKEN` (GitHub PAT with
  `repo` scope) + optionally `FOTMOB_XMAS_TOKEN`. **`XWORLDCUPTWIT_REPO` must point at this repo**
  (`https://github.com/RShiri/XLALIGA.git`) so the auto-deploy pushes here, not the WC repo.
- Manual push after rebuilding: `git add -A && git commit -m "…" && git push` (first push asks
  for GitHub auth). GitHub Pages redeploys in ~1 min; hard-refresh (Ctrl+F5).
- `run_match.py` auto-pushes generated files via `git_ops.py` when `GIT_TOKEN` is set.

## Gotchas (hard-won — don't re-break these)
- **Header is two rows at every width, the same in XLALIGA and XEPL** — brand + season picker on row 1,
  `nav.tabs` takes the whole of row 2 (`order: 3; flex: 1 0 100%`). Don't bring back a one-row header
  breakpoint: nine tabs next to the wordmark got clipped behind the season picker on wide screens.
  Tab strips and the Match Centre section bar fade only on the side that hides more (`wireScrollFade` in
  `app.js`/`match.js`, `.scroll-fade` in `styles.css`).
- **"Season story" above the table is written client-side** (`app.js renderInsights`) from standings,
  `teamPoints()`/`AGG` and players — leader, best xG difference, over/under-achiever vs expected points,
  top scorer — each tile naming a different club where it can. Hebrew comes from `data-he-html` on
  each tile, so new sentences need both languages.
- **Player Lab URLs carry the player**: `#<season>/playerlab/<Team @@ Player>` is kept in the address bar
  and the "Copy link" button copies it; opening that link selects the player.
- **The site loads per-season bundles, not data.js.** `index.html`/`match.html` load `data/index.js`
  statically and `app.js`/`match.js` inject `data/<season>.js?v=<hash>` on demand (`loadSeason`).
  No `document.write`, no `Date.now()` cache-busters: `LL_INDEX.v` (a content hash written by
  `build_split.py`) is the cache-buster for season bundles, player_lab files and matches_detail.
  Forgetting `build_split.py` = the site silently shows the previous build.
- **Box entries (Team Lab "Box entries · per game") are derived, not scraped** — `build_data._box_entries`
  reads `laliga_dashboard/matches_detail/<id>.js` and counts completed open-play passes + successful
  take-ons that start outside the opponent's box (x≥83, 21.1≤y≤78.9) and end inside it; corners are
  excluded. Stored per match as `m.box = [home, away]`; `app.js renderBoxTable` averages made/allowed per
  team. WhoScored has no carry events, so dribble-free carries into the box aren't counted — the
  numbers run below Opta's "box entries". Needs `build_match_details.py` before `build_data.py`.
- **Game state (Team Lab "Game state")** — `build_data._goal_timeline` stores `m.gt = {len, g:[[min, 0 home|1 away]]}`
  from `matches_detail/<id>.js` goals (only when they add up to the final score); `app.js gameStateRows` turns it
  into % of time leading / level / trailing, scored-first %, points won from behind and points dropped from ahead.
  WhoScored minutes run through stoppage (45+2 = 47), so the clock is approximate around half-time.
- **Results safety net in `build_schedule.py`** — a fixture still unfinished 3h after kickoff gets its score from
  ESPN's scoreboard (`fill_from_espn`, matched on date + BOTH club names, `result_source: "espn"`); anything still
  overdue makes the script exit **3**, so PROGRESS.md shows `schedule rc=3` instead of a silent rc=0 (FotMob went
  quiet from 30 Nov 2026 for days without anyone noticing). `--no-espn` turns the fallback off.
- **FotMob's JSON API needs a signed `x-mas` header since 30 Nov 2026 (401 without it) — read the public pages
  instead.** `laliga/fotmob_pages.py` maps `/api/data/leagues?id=&season=` → `/leagues/<id>/fixtures/x?season=A-B`
  and `/api/data/matchDetails?matchId=` → `/match/<id>`, and returns the page's `__NEXT_DATA__ props.pageProps`,
  which has the same shape as the API payload. `build_schedule._fetch_json`, `fetch_match_extras._get` and
  `scraper.fotmob_fetch_match_details` fall back to it automatically. No token needed. The all-leagues day view
  (`/api/data/matches?date=`) has no page equivalent; the season view replaces it.
- **A stored result can be un-finished only when the match now kicks off in the future** (`build_schedule.merge_matches`
  → `_in_future`). Rayo–Athletic 5868088 was postponed from 10 Oct to 9 Dec and sat in the table as a phantom 0-0
  (plus a 230-event stub raw file, which `build_data` treats as played). A postponed game's stub raw file must be moved
  out of `laliga/matches/<season>/` (kept in `%LOCALAPPDATA%\XLALIGA\stale_matches\`).
- **Team page (`team.html` + `team.js` + `team.css`, data `team_pages/<season>.js` from `build_team_pages.py`)** — opened
  from the **Teams** tab cards and every team name in the Standings / Team Lab "When goals happen" tables;
  URL `team.html#<season>/<Team>`. Formation = starting WhoScored position codes grouped into lines
  (DR/DC/DL · DMC · MC/MR/ML/DMR/DML · AMx · FWx); probable XI = most used shape, each slot filled by whoever started
  there most. **Roles on the XI come from average position, not the WhoScored code** (`build_team_pages.add_roles`):
  each player's median touch per start (`matches_detail` `heat`) → `ap:[x,y]`; central midfielders (DMC/MC/AMC) are compared
  with the other central XI players on the same line — 2.5+ deeper drops a level, 2.5+ higher climbs one; a pair only
  splits one way (MC pair → holder marked DMC; DMC pair → runner marked MC). Wide players keep their code (winger
  touches sit high and would skew the mean). `team.js renderXI` draws width from `ap` and lifts high full-backs. Strengths/weaknesses = metrics ranked 1..20 (top/bottom 3), sentences in both languages in `team.js M`.
  Goal maps use the shooter's frame (x 100 = goal, y 100 = shooter's left); flank "allowed" is stored in the
  defending club's own frame. `build_team_pages.py` reads data.js → run after `build_data.py`, before `build_split.py`
  (whose `v` hash includes team_pages, and which versions team.html's assets).
- **Club comparison page (`compare.html` + `compare.js` + `compare.css`)** — linked from the Teams tab call-out
  (`#compareLink`, href set in `app.js renderTeams`) and the team page header (`#tpCompare`); URL `compare.html#<season>`.
  Eight graphics: rank grid (every metric's 1..20 rank, `C` catalogue in compare.js: dir hi / lo / n = style, no good or
  bad), one-metric strip, style map with presets (quadrant names are listed top-right, top-left, bottom-right,
  bottom-left; "better" is always right / up, lower-is-better axes are flipped), position race (last column = latest
  matchday with ≥5 games played; games brought forward from later rounds count there), club v club, where they win the
  ball (smoothed 12x8 `winGrid`), pass networks (`net`: XI at average position, links ≥1.5 passes/game, from
  `matches_detail` `recv`), and rolling-5 xG form. Hebrew for JS-drawn labels keys off `data-site-lang` (brand.js),
  not `lang`/`dir`.
- **Comparison page, graphics 9–12** (same `compare.html`): game state (`gameState` {lead/level/trail: [mins, xgF/90, xgA/90]},
  from `m.gt` + shot minutes), where they lose the ball (`lossGrid`, sorted by `ownLoss`), pass sonar (`sonar` 16 bins
  [share %, avg m, completion %], bin 0 = forward, counter-clockwise = to the left) and goal dependence (scorer shares from
  LL_PLAYERS). `pressShot` (high win → own shot within 10 s) and `ownLoss` (losses in own third, lower is better) are
  in the press group of the rank grid.
- **Player comparison page (`player_compare.html` + `player_compare.js`, styles in `compare.css`)** — linked from the
  Players tab (`#playerCompareLink`) and the club comparison header; URL `player_compare.html#<season>/<Team @@ Player>`.
  Position group = the code the player started in most (`team_pages` `ppos`, fallback `p.pos`): GK / CB / FB / CM / AM+wingers / FW.
  FWL/FWR (WhoScored's wide forwards in a 4-3-3) count as wingers, only FW as a striker.
  Percentiles are per group among players past the minutes floor (auto = 30% of the most minutes, 90..900). Player map
  scatter, percentile pizza + 6 most similar (distance between percentile vectors), player v player, best 5 per position.
  Each player also has `pctAll` (percentile v every outfield player): Player v player switches to it automatically when the
  two are in different groups, and "Other positions" in the similar list uses it to find cross-position look-alikes.
  Clicking a profile wedge or its label opens that stat's top 10 (`renderBoard`: same position or all outfield players,
  the current player's own rank added below when outside the top 10; a row opens that player's profile).
  Sections 5 (Season by season) and 6 (Finishing v xG) need every season: when they scroll near the screen the page
  loads the other `data/<s>.js` + `team_pages/<s>.js` (`loadAllSeasons`), builds each season's pool (`poolFor`, cached)
  and finds the player by WhoScored `pid` (name fallback; mid-season moves are summed). Role score = mean percentile over
  `ROLE[group]`. Finishing uses `npg` v `npxg` with a 90% Poisson band (xG ± 1.645·√xG).
- **Player profile additions (player_compare.js, 2026-12):**
  - Keepers: `gk_prev` (goals prevented = xGOT faced − conceded, per 90) and `save_pct` are derived in `DER`, only for
    `grp === "GK"`; keepers get their own KPI row, ROLE.GK and a column in "Best by position".
  - KPI "rating" is labelled **WhoScored rating** (it is WhoScored's, not FotMob's). Under 900 minutes the profile shows a
    "Small sample" chip (`SMALL`).
  - Labels on the player map and finishing chart share `placer()` (box avoidance).
  - Sections 5–6 read **`data/players_all.js`** (`window.LL_PSEASONS = {fields, seasons:{s:{crests, rows}}}`, ~0.4 MB,
    `pos` already resolved from team_pages `ppos`), written by `build_split.py` (`_players_all`), instead of loading every
    season bundle. `poolFor` uses the full LL_PLAYERS when loaded, else these rows.
  - "Where they play / Passing partners / Form, match by match" read **`player_pages/<season>.js`**
    (`build_player_pages.py`: 12x8 touch grid `h`, top-6 `to`/`fr` completed-pass partners, `f` = every appearance
    [id, date, opp, home, started, mins, rating, g, a, xg, xa, gf, ga]), loaded when a profile opens. Run it after
    build_data.py, before build_split.py (its `v` hash includes these files). Heat colour is scaled to the 95th-percentile
    cell so corner-flag touches don't wash it out.
  - "Download image" (`exportProfile`): the pizza SVG with computed styles inlined, drawn on a canvas; its text is redrawn
    with `fillText` so the web fonts apply. Colours come from what is on screen (works in both designs).
  - Player names link to the profile everywhere: `app.js pLink/profUrl` (Players table, leaders, Standouts, spotlight,
    radar head, Player Lab "Full profile →") and `team.js profUrl` (XI dots, starters table).
- **Club comparison 13–14:** set pieces (`renderSetPieces`, from LL_SHOTS: Corner / Set Piece / Free Kick, penalties apart,
  xG for/against per game, share of non-penalty xG) and home v away (`renderHomeAway`, points per game dumbbell from
  `LL_DATA.matches`).
- **Style metrics come from the raw event files** (`style_metrics.py`, called per match by `build_team_pages.py`):
  block height (avg x of ball wins), high ball wins (x ≥ 62), counter-press (% of open-play losses won back within 5 s
  — counts only an explicit ball-winning action, so it runs low, ~9%), field tilt, possession (FotMob stat), long-ball %,
  short goal kicks, aerial %, fouls, plus the ball-win grid. Raw files are git-ignored: a clone without them gets `null`
  for these and the page leaves them out. Reading ~1,700 raw files makes `build_team_pages.py` take ~1.5 min.
- **Distance covered (Team Lab "avg km per game") is FotMob's team stat, not the scrape** — it's
  tracking data, so no WhoScored/Opta event ever carries it. `laliga/fetch_team_stats.py --season <s>`
  finds the "distance" entry among the team stats in FotMob's league payload (falls back to guessed
  `data.fotmob.com/stats/87/season/<id>/<name>.json` URLs) and writes the tracked
  `laliga/team_stats/DISTANCE_<season>.json`; `build_data.build_distance` maps it onto schedule names
  by FotMob team id → `LL_DATA.seasons[s].distance`. `weekly_update.py` runs it before `backfill.py`.
  If FotMob renames the stat, `--dump` lists what the payload offers. Seasons without it show the
  empty state.
- **player_lab files are keyed by season** (`LL_PLAYERLAB[season][team]`, under `player_lab/<season>/`).
  The old team-only files summed every scraped season into one player (Raphinha "327 shots" in a
  3-match season). `build_player_lab.py` needs `data.js` for the id→season map: run it after `build_data.py`.
- **Match Centre team colours go through a collision guard** (`match.js teamColours`): if the two
  primaries are within ΔE 28 (Sevilla vs Atlético) the away side gets its secondary kit colour from
  `LL_INDEX.teamColors` (built from `laliga/team_colors.py`), then a neutral fallback. Keep the
  secondary colours in `team_colors.py` meaningful.
- **Dashboard state lives in the URL hash** (`#<season>/<view>`, e.g. `#2025-26/xg`); tabs are real
  ARIA tabs (`role=tab`, roving tabindex, arrow keys). A new view needs both a `<nav>` button and a
  `<section role="tabpanel">` with matching ids.
- **Minute floors scale with the season** (`app.js minsFloor`): Standouts filters default to "Auto"
  (30% of minutes played so far, capped at 450 / 900) and the per-90 leaderboards use the same floor, so
  a 3-matchday season is not empty. Explainers are `<details>` that remember their state in localStorage.
- **Match Centre section bar** (`match.js buildSectionNav`) is generated from the `.mv-block` list; a new
  block automatically gets a link. The page header is static there; the bar is what sticks.
- **Design tokens live at the top of `styles.css`** (colour, type scale, geometry). `--accent-2`, `--good`,
  `--bad`, `--card`, `--radius` remain as aliases for older inline references; use the semantic names
  (`--accent`, `--positive`, `--negative`, `--info`, `--goal`) in new code.
- **Current skin = "Broadcast Kinetic"** (feat/dashboard-beta, design direction B): carbon ground `#0c0d10`
  with a faint diagonal hatch, ONE signal colour (lime `#d7ff3a` = ahead / active / positive), red `#ff2a4d`
  the only other semantic colour, no border-radius anywhere (chamfered plates via `--plate-cut`, slanted
  tabs/chips via `--slant`), hatched bar fills (`--hatch-*`), Barlow Condensed for display/labels/numbers
  and Barlow for prose, both from Google Fonts. Match-stat bars colour the winning side with
  `:has(.sc-val.win)`. Chart colour literals in app.js/match.js mirror the tokens (lime, pale-blue
  `#9fd0ff` for on-target/info, red negative); change both when changing the palette. The header
  readout (`#hudStatus`) only shows at >=1500px so the nine tabs fit.
- **Alternate design (brand "Switch design" button, `html[data-site-style="c"]`) lives in `portfolio-theme.css`.**
  It re-colours chart literals through attribute selectors (`[fill="#d7ff3a"]`, `[style*="background:#9fd0ff"]`, …),
  so new charts must put the palette literals in `fill` / `stroke` attributes or inline `background:` styles, not in
  CSS classes, or they keep the Broadcast Kinetic colours in the other design. (An older "Telemetry" skin note was
  removed: it is no longer in styles.css.)
- **Rebuilding derived data in THIS clone needs `LALIGA_MATCH_DIR`** — the raw scrapes are
  git-ignored and absent here; point it at the dev copy before running the builders:
  `$env:LALIGA_MATCH_DIR = "..\XWORLDCUPTWIT\laliga\matches"`. The old
  `tools/regen_unified.py` path can't feed the pass-level xA model (derived files lack
  full pass qualifiers) — use the canonical builders.
- **xG/xA come from `xg_core/` artifacts** (no hard-coded coefficients anywhere anymore).
  Retrain with `py -m xg_core.train` / `py -m xg_core.train_xa`, then copy `xg_core/` to
  XWORLDCUPTWIT and BCNPROJECT-main so all three stay on identical models.
- **undetected-chromedriver is broken on Chrome 149** (SessionNotCreatedException). The scraper
  falls back to **plain Selenium** (Selenium Manager) which works. The fallback catches
  `except Exception` (not just `ImportError`) — keep it that way.
- **Team-matcher must NOT strip "real".** `scrape_whoscored._key` used to collapse
  "Real Madrid"→"madrid", which substring-matched "atletico**madrid**" and **scrambled the two
  Madrid clubs' fixtures**. Keep "real"; verify mapping collision-free before a bulk re-scrape.
- **players.js fields are `g`/`a`/`xg`/`mp`** (not `goals`/`assists`). `app.js` reads those.
- **Publish dir is `laliga_png/` NOT `LaLiga/`** — the filesystem is case-insensitive, so
  "LaLiga" aliases the `laliga/` code folder. Env var `LALIGA_PNG_SUBDIR`.
- **PNGs only exist for matches that went through `run_match.py`/`backfill.py`.** The bulk
  crawler `scrape_whoscored.py` saves raw JSON only, so a matchday scraped that way has no PNG
  link in the Data tab and no download button in the Match Centre until `laliga/render_missing.py`
  runs (it renders from the raw JSONs, no browser, and copies every PNG into `laliga_png/`; it is
  the first step of the Scraper button's rebuild). `build_data.py` links the *published*
  `laliga_png/` copy — a PNG that only lives in the git-ignored `laliga/output/` 404s on the live site.
- **The Match Centre also draws its own PNG in the browser** (`match_export.js`, the
  "Download image" button): scoreboard, goals, stat bars and shot map on a canvas in the site's
  skin, saved via `canvas.toBlob`. It needs no server, so it works on GitHub Pages for every match
  that has a detail file. The pipeline PNG (matplotlib) stays for WhatsApp/X posts and shows as the
  secondary "Pipeline PNG" link when it exists.
- **Raw match JSONs are gitignored** (`laliga/matches/20*/*.json`, ~2 MB each, 769 MB/season).
  The dashboard ships the derived `matches_detail/*.js` (~74 MB) instead. If you re-scrape,
  don't commit the raw folder.
- **Understat** changed its site (data now loads via AJAX, not `JSON.parse` blobs), so the bulk
  source is **WhoScored** (its events give shot/pass/dribble maps, players, and estimated xG via
  `xg_model.py`). `laliga/understat.py` is kept for match-level xG when a `FOTMOB_XMAS_TOKEN`
  isn't available, but needs updating for the new Understat structure.
- **No FotMob matchDetails token** by default → official xG/possession/venue aren't fetched;
  xG shown is estimated from WhoScored shots (same model as the PNGs). Set `FOTMOB_XMAS_TOKEN`
  in `.env` to add official figures.
- **Season "finished" state:** with all 380 played, the Projection tab shows the final table
  (no remaining fixtures to simulate) — that's expected.

## Ideas / next steps (optional)
- Backfill the PNG infographics (`renderer.py`) for each match into `laliga_png/`.
- Update `laliga/understat.py` to the new Understat AJAX structure for a second xG source.
- Add earlier seasons (23/24, …) — `build_schedule.py --season 2023-24` + a WhoScored scrape
  (24/25 is already done; follow the same archived-season path).
- Wire the `database/` CSV/sqlite downloads into the Data tab UI.

## Two local copies (avoid confusion)
- **This folder** (`Desktop\XLALIGA`) — the clean repo linked to GitHub. **Use this going forward.**
- `Desktop\XWORLDCUPTWIT\laliga*` — the original dev copy (has the 769 MB raw matches locally).
  Same code; the WC2026 system also lives there. Not linked to XLALIGA.
- **WhoScored goes through ONE polite session (`<pkg>/ws_session.py`, the same file in every league repo, Dec 2026).** `scraper.whoscored_fetch_match` / `whoscored_search_match_id` reuse one Chrome (a fresh one every 10 match pages), a persistent profile in `~/.rsoccer/ws_chrome`, an off-screen real window (not headless), a 60–120 s pause before each page, and budgets of 8 match pages per run / 40 per day for all leagues together (`~/.rsoccer/ws_budget.json`). A Cloudflare page stops every league for 7 days (`WS_COOLDOWN_DAYS`, `~/.rsoccer/ws_block.json`), then ONE probe page decides: blocked = another 7 days, loaded = normal budget and `--redo-partial` catches up. Short cool-downs (6-48 h) retried too often and renewed the block (Dec 2026); a fresh empty profile was blocked too ("Attention Required" = a firewall block, not a check); matches are then saved from FotMob alone and `--redo-partial` completes them later. Ids come from the cache `<pkg>/whoscored_ids.json` (git-ignored) or ONE load of the competition page per run (~70 recent/upcoming matches). No calendar paging any more: it was the heaviest traffic and crashed tabs. `py -m <pkg>.ws_session` prints the state.
