#!/usr/bin/env python3
"""
One weekly maintenance run: refresh fixtures/results, scrape whatever's newly
finished, rebuild the dashboard, and push — meant to be fired by a recurring
Windows Scheduled Task (see register_weekly_task.ps1) rather than the
per-match tasks in register_tasks.ps1.

Steps (season auto-detected as the newest SCHEDULE_*.json on disk, i.e.
whichever season is currently in progress):
    1. laliga/build_schedule.py --season <season>            (FotMob sweep, no browser)
       + laliga/fetch_team_stats.py --season <season>   (FotMob team distance per match)
    2. laliga/backfill.py --season <season> --limit BACKFILL_LIMIT
       (WhoScored scrape of up to BACKFILL_LIMIT newly-finished matches +
       a full dashboard rebuild — see backfill.py)
    3. git add -A && git commit && git push          (only if something changed;
       plain git, NOT git_ops/XWORLDCUPTWIT_REPO — see CLAUDE.md gotchas on why)

Every run appends one line to PROGRESS.md (via log_platform) so a scheduled
run that silently failed doesn't go unnoticed forever.

Only ONE instance runs at a time (laliga/_runlock.py). The per-fixture tasks
from register_fixture_tasks.ps1 use -StartWhenAvailable, so every trigger
missed while the PC was off fires together at boot; without the lock five
copies of this script then refresh, scrape, rebuild and push concurrently.
A second instance waits for the running one (up to LOCK_WAIT_S) and, since a
single run re-scans the whole season anyway, exits if the first is still busy.

BACKFILL_LIMIT caps how many matches a single run scrapes. The dashboard
rebuild (build_players.py especially) re-processes every match in every
season regardless of batch size and alone costs ~8-10 min, so an uncapped
backlog (e.g. several matches finished the same evening, or a backlog that
built up while the PC was off) can push a single run well past the per-task
ExecutionTimeLimit in register_fixture_tasks.ps1/register_weekly_task.ps1 —
Task Scheduler then kills it mid-run, and every task queued behind it times
out waiting for the lock and skips instead of scraping anything (this is
what silently stalled matchday 6 on 2026-09-16/17 — see PROGRESS.md). Capping
the batch bounds each run's worst-case duration; a backlog bigger than the
cap just drains over the next few triggers instead of blocking all of them.

Usage:
    py laliga/weekly_update.py                  # auto-detect season
    py laliga/weekly_update.py --season 2026-27  # force a season
    py laliga/weekly_update.py --no-push         # rebuild locally, skip git push
"""
from __future__ import annotations

import os
import sys
import time
import argparse
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHED_DIR = REPO_ROOT / "laliga" / "schedules"

sys.path.insert(0, str(REPO_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from laliga.progress_log import log_platform  # noqa: E402
from laliga._runlock import scrape_lock  # noqa: E402

PY = sys.executable or "py"

# The per-fixture tasks are killed by Task Scheduler after 50 min
# (register_fixture_tasks.ps1's ExecutionTimeLimit), so give up waiting for
# the lock well before that — leaving enough runway for BACKFILL_LIMIT
# matches + the full dashboard rebuild (~8-10 min fixed cost) to actually
# finish and push — and leave a PROGRESS.md line instead of just vanishing.
LOCK_WAIT_S = 20 * 60

# Matches scraped per run. Keeps a single run's worst-case duration bounded
# (see the module docstring) instead of trying the whole backlog at once and
# risking a mid-run kill. A backlog bigger than this drains over the next
# few triggers rather than blocking all of them — see the docstring above.
BACKFILL_LIMIT = 3


def _newest_season() -> str:
    names = sorted(p.stem.replace("SCHEDULE_", "") for p in SCHED_DIR.glob("SCHEDULE_*.json"))
    if not names:
        raise SystemExit("No SCHEDULE_*.json found under laliga/schedules — nothing to update.")
    return names[-1]


def _run(argv: list[str]) -> int:
    print(f"\n$ {' '.join(argv)}")
    proc = subprocess.run(argv, cwd=REPO_ROOT, env={**os.environ, "LALIGA_LOCK_HELD": "1"})
    return proc.returncode


# Git Credential Manager can wait forever for a sign-in window nobody sees during an unattended run,
# so pushes and pulls use the GitHub CLI's stored login instead (as XEPL / XUCL do).
_GH_AUTH = ("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential")


def _git(*args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


# Files this run regenerates. If GitHub changed them too (code pushed from another
# machine or a cloud session rebuilds them), our freshly built copy wins on a merge
# conflict; build_split.py then rewrites the cache hashes in index.html/match.html.
_GENERATED = ("laliga_dashboard/data", "laliga_dashboard/players.js", "laliga_dashboard/shots.js",
              "laliga_dashboard/matches_detail/", "laliga_dashboard/player_lab/",
              "laliga_dashboard/database/", "laliga_dashboard/index.html",
              "laliga_dashboard/match.html", "laliga_png/", "laliga/schedules/", "PROGRESS.md")


# What _stage() commits: this run's outputs only.
_STAGE = ("laliga_dashboard/data", "laliga_dashboard/data.js", "laliga_dashboard/players.js", "laliga_dashboard/shots.js",
          "laliga_dashboard/matches_detail", "laliga_dashboard/player_lab", "laliga_dashboard/player_pages",
          "laliga_dashboard/team_pages", "laliga_dashboard/database", "laliga_dashboard/index.html",
          "laliga_dashboard/match.html", "laliga_dashboard/team.html", "laliga_dashboard/compare.html",
          "laliga_dashboard/player_compare.html", "laliga_png", "laliga/schedules", "laliga/team_stats",
          "laliga/understat_cache", "team_logos", "PROGRESS.md")


def _stage_paths() -> list[str]:
    paths = [p for p in _STAGE if (REPO_ROOT / p).exists()]
    paths += [str(p.relative_to(REPO_ROOT)).replace("\\", "/") for p in (REPO_ROOT / "laliga").glob("ws_range_*.json")]
    return paths


def _changed() -> bool:
    """True when this run changed any of its outputs."""
    rc, out = _git("status", "--porcelain", "--", *_stage_paths())
    return rc == 0 and bool(out.strip())


def _stage() -> None:
    _git("add", "-A", "--", *_stage_paths())


def _sync_and_push() -> tuple[int, str]:
    """Push; if GitHub has commits we don't (rejected "fetch first"), merge them and retry.

    Without this, one commit pushed from anywhere else blocks every scheduled push forever
    (2026-10-06..11: four weekly runs scraped fine but never reached the site)."""
    rc, out = _git(*_GH_AUTH, "push")
    if rc == 0:
        return rc, out
    print(f"! push rejected, merging GitHub's commits first:\n{out[:300]}")
    rc, out = _git(*_GH_AUTH, "pull", "--no-rebase", "--no-edit", "--autostash")
    if rc != 0:
        _, conflicted = _git("diff", "--name-only", "--diff-filter=U")
        files = [f for f in conflicted.splitlines() if f.strip()]
        manual = [f for f in files if not f.startswith(_GENERATED)]
        if not files or manual:
            _git("merge", "--abort")
            return 1, f"merge with origin needs a manual fix ({', '.join(manual) or out[:150]})"
        # Data files: keep the copy this run just built. The two HTML pages are hand-edited
        # too (a design change can land on GitHub mid-run); for those take GitHub's version,
        # since the only thing this run changes in them is the ?v= cache hash, which
        # build_split.py rewrites below. "--ours" there would silently drop the other edits.
        pages = [f for f in files if f in ("laliga_dashboard/index.html", "laliga_dashboard/match.html")]
        data = [f for f in files if f not in pages]
        if data:
            _git("checkout", "--ours", "--", *data)
        if pages:
            _git("checkout", "--theirs", "--", *pages)
        _git("add", "--", *files)
        _run([PY, "laliga_dashboard/build_split.py"])  # re-hash index.html/match.html
        _stage()
        rc, out = _git("commit", "--no-edit")
        if rc != 0:
            return rc, f"merge commit failed: {out}"
    return _git(*_GH_AUTH, "push")


def main() -> None:
    ap = argparse.ArgumentParser(description="Weekly La Liga fixtures/results/scrape/push run.")
    ap.add_argument("--season", help="e.g. 2026-27; default = newest schedule on disk")
    ap.add_argument("--no-push", action="store_true", help="Rebuild only, skip git push.")
    args = ap.parse_args()

    season = args.season or _newest_season()
    with scrape_lock(timeout=LOCK_WAIT_S) as acquired:
        if not acquired:
            note = (f"Weekly update ({season}): skipped — another update was still "
                    f"running after {LOCK_WAIT_S // 60} min (it re-scans the whole season)")
            print(note)
            log_platform(note)
            return
        _update(season, args.no_push)


def _update(season: str, no_push: bool) -> None:
    started = time.time()
    print(f"── Weekly update — season {season} ──")

    rc1 = _run([PY, "laliga/build_schedule.py", "--season", season])
    # FotMob's "Total distance per match" team stat (tracking data the event scrape can't give).
    # Best-effort: a miss keeps the previous file and never fails the weekly run.
    _run([PY, "laliga/fetch_team_stats.py", "--season", season])
    _run([PY, "laliga/fetch_match_extras.py", "--season", season])  # Match Centre "More match stats"
    # Idempotent: rescales FotMob-only shots saved by the pre-2026-12-22 scraper (metres, not 0-100)
    # before backfill's rebuild reads them.
    _run([PY, "laliga/repair_fotmob_shots.py", "--season", season, "--rebuild"])
    # --redo-partial: also retry matches saved from FotMob alone (WhoScored blocked / over budget)
    rc2 = _run([PY, "laliga/backfill.py", "--season", season, "--limit", str(BACKFILL_LIMIT), "--redo-partial"])

    took = time.time() - started
    ok = rc1 == 0 and rc2 == 0
    summary = f"Weekly update ({season}): schedule rc={rc1}, backfill rc={rc2}, took {int(took)}s"
    print(f"\n{summary}")
    push_note = ""
    if no_push:
        print("--no-push given — skipping deploy.")
        log_platform(summary + ", not pushed (--no-push)")
    elif not (_changed() or not ok):
        print("Nothing changed — skipping commit/push.")
    else:
        # The PROGRESS.md line is written BEFORE the commit and goes into it, so the file is never
        # left modified for the next run to sweep into its commit. Only this run's generated files
        # are staged (never `git add -A`): a hand edit in progress stays out of the automatic commit.
        log_platform(summary + ", committed and pushed")
        _stage()
        rc, msg = _git("commit", "-m", f"[LaLiga] weekly update ({season})")
        if rc == 0:
            rc, out = _sync_and_push()
            if rc == 0:
                print("Pushed to GitHub.")
            else:
                push_note = f"git push failed: {out[:200]}"
        else:
            push_note = f"git commit failed: {msg[:200]}"
        if push_note:
            print(f"! {push_note}")
            # Left uncommitted on purpose: the next run commits this line with its own files.
            log_platform(f"Weekly update ({season}): {push_note}")
    ok = ok and not push_note

    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
