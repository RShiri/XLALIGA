#!/usr/bin/env python3
"""Function-level comparison of the league repos (the "one big comparison" before a core merge).

    py tools/compare_repos.py ../XEPL ../XUCL                # committed HEAD of each, report to stdout
    py tools/compare_repos.py ../XEPL --worktree             # the working folders instead of HEAD
    py tools/compare_repos.py ../XEPL --file laliga/scraper.py --show fotmob_xy_to_ws

For every Python file of the pipeline package and the dashboard builders, and every JS/CSS core file,
each top-level function (Python: def/class; JS: `function name(`) is normalised (league names and
paths translated to XLALIGA's, whitespace and CRLF ignored) and compared. Output per file:
  only-here   functions XLALIGA has and the other repo does not
  only-there  functions the other repo has and XLALIGA does not   <- candidates to port INTO XLALIGA
  differs     same name, different body                            <- read both, keep the better one
Files that exist only on one side are listed too.
"""
import argparse
import ast
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from sync_core import load_league, pairs, translate  # noqa: E402


def read_other(repo, rel, worktree):
    if worktree:
        p = os.path.join(repo, rel)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else None
    r = subprocess.run(["git", "-C", repo, "show", "HEAD:" + rel], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def ls_other(repo, folder, worktree):
    if worktree:
        base = os.path.join(repo, folder)
        return sorted(f for f in os.listdir(base)) if os.path.isdir(base) else []
    r = subprocess.run(["git", "-C", repo, "ls-tree", "--name-only", "HEAD", folder + "/"], capture_output=True, text=True)
    return sorted(os.path.basename(x) for x in r.stdout.split())


def norm(s):
    return re.sub(r"[ \t]+", " ", s.replace("\r\n", "\n")).strip()


def py_units(src):
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {"<unparsable>": src}
    lines = src.splitlines()
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[node.name] = "\n".join(lines[node.lineno - 1:node.end_lineno])
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            tg = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(tg, ast.Name) and tg.id.isupper():
                out["=" + tg.id] = "\n".join(lines[node.lineno - 1:node.end_lineno])
    return out


FN = re.compile(r"^\s*function\s+([A-Za-z0-9_$]+)\s*\(", re.M)


def js_units(src):
    """`function name(` blocks, cut at the next function start (good enough for a drift report)."""
    ms = list(FN.finditer(src))
    out = {}
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(src)
        name = m.group(1)
        if name in out:
            name += "#" + str(i)
        out[name] = src[m.start():end]
    return out


def css_units(src):
    out = {}
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", src):
        sel = norm(m.group(1)).split("\n")[-1]
        out[sel] = out.get(sel, "") + m.group(2)
    return out


def units(rel, src):
    if rel.endswith(".py"):
        return py_units(src)
    if rel.endswith(".js"):
        return js_units(src)
    if rel.endswith(".css"):
        return css_units(src)
    return {"<file>": src}


def compare(repo, worktree, only_file=None, show=None):
    me, other = load_league(ROOT), load_league(repo) if os.path.exists(os.path.join(repo, "league.json")) else None
    if other is None:   # repo not converted yet: guess its identity from the folder names
        key = next((d[:-10] for d in os.listdir(repo) if d.endswith("_dashboard")), None)
        other = guess(key)
    reps = pairs(other, me)          # translate THEIR text into XLALIGA's names
    with open(os.path.join(HERE, "core_manifest.json"), encoding="utf-8") as fh:
        core = json.load(fh)["files"]
    files = [(me["dash"] + "/" + f, other["dash"] + "/" + f) for f in core if f.endswith((".py", ".js", ".css"))]
    mine_pkg = sorted(f for f in os.listdir(os.path.join(ROOT, me["pkg"])) if f.endswith(".py"))
    theirs_pkg = ls_other(repo, other["pkg"], worktree)
    for f in sorted(set(mine_pkg) | {x for x in theirs_pkg if x.endswith(".py")}):
        files.append((me["pkg"] + "/" + f, other["pkg"] + "/" + f))
    report = {"repo": repo, "files": []}
    for mine_rel, their_rel in files:
        if only_file and only_file not in (mine_rel, their_rel):
            continue
        mp = os.path.join(ROOT, mine_rel)
        a = open(mp, encoding="utf-8").read() if os.path.exists(mp) else None
        b = read_other(repo, their_rel, worktree)
        if b is not None:
            b = translate(b.replace("\r\n", "\n"), reps)
        if a is None or b is None:
            report["files"].append({"file": mine_rel, "status": "only-here" if b is None else "only-there"}); continue
        ua, ub = units(mine_rel, a), units(mine_rel, b)
        if show:
            print("===== XLALIGA:", mine_rel, show, "\n", ua.get(show, "(none)"))
            print("===== other:", their_rel, show, "\n", ub.get(show, "(none)"))
            continue
        row = {"file": mine_rel,
               "only_here": sorted(k for k in ua if k not in ub),
               "only_there": sorted(k for k in ub if k not in ua),
               "differs": sorted(k for k in ua if k in ub and norm(ua[k]) != norm(ub[k])),
               "same": sum(1 for k in ua if k in ub and norm(ua[k]) == norm(ub[k]))}
        report["files"].append(row)
    return report


def guess(key):
    names = {"epl": ("Premier League", "פרמייר ליג", ["Premier", "League"], "EPL", "EPL"),
             "ucl": ("Champions League", "ליגת האלופות", ["Champions", "League"], "UCL", "UCL")}
    n = names.get(key, (key, key, [key, ""], key.upper(), key.upper()))
    return {"key": key, "pkg": key, "dash": key + "_dashboard", "png_dir": key + "_png", "crests": "team_logos/" + key,
            "env": key.upper(), "name": n[0], "name_he": n[1], "brand": n[2], "short": n[3], "xg_league": n[4], "palette": {}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repos", nargs="+")
    ap.add_argument("--worktree", action="store_true")
    ap.add_argument("--file")
    ap.add_argument("--show")
    ap.add_argument("--json", help="also write the full report here")
    args = ap.parse_args()
    allrep = []
    for repo in args.repos:
        rep = compare(os.path.abspath(repo), args.worktree, args.file, args.show)
        allrep.append(rep)
        if args.show:
            continue
        print("#", rep["repo"])
        for r in rep["files"]:
            if "status" in r:
                print(f"  {r['file']}: {r['status']}"); continue
            if not (r["only_here"] or r["only_there"] or r["differs"]):
                continue
            print(f"  {r['file']}  (same {r['same']})")
            for k in ("only_there", "differs", "only_here"):
                if r[k]:
                    print(f"    {k:10s} {', '.join(r[k][:40])}" + (" …" if len(r[k]) > 40 else ""))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(allrep, fh, indent=1)


if __name__ == "__main__":
    main()
