#!/usr/bin/env python3
"""Shared dashboard core: copy it from this repo (XLALIGA, the canonical copy) into another league repo.

    py tools/sync_core.py --target ../XEPL --check      # drift report, changes nothing
    py tools/sync_core.py --target ../XEPL --diff app.js  # unified diff of one file (what --apply would write)
    py tools/sync_core.py --target ../XEPL --apply      # write the core files into the target

The core is every file listed in tools/core_manifest.json (paths inside the dashboard folder). Each repo
describes itself in its own `league.json` (never synced). On the way the text of every core file is
translated from this league to the target one:

  * palette: this league's accent colour (hex, "r, g, b" and "r,g,b" forms) and its dim shade become the
    target's, then the target's own `subst` pairs apply (e.g. to move a category colour that collides with
    its accent);
  * names and paths: dashboard folder, crest folder, pipeline package ("laliga/" -> "epl/"), env prefix
    ("LALIGA_" -> "EPL_"), brand markup (La<span>Liga</span>), display name and short name.

Python builders read league.py, so they contain no league literals; the translation only keeps their
docstrings right. Files the target lists under "local" in its league.json are never written.
"""
import argparse
import difflib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_ROOT = os.path.dirname(HERE)


def load_league(root):
    with open(os.path.join(root, "league.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _rgb(hexc):
    h = hexc.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def pairs(src, dst):
    """Ordered (old, new) text replacements from league `src` to league `dst`."""
    out = []
    sp, dp = src.get("palette", {}), dst.get("palette", {})
    for k in ("accent", "accent_dim"):
        a = sp.get(k) or (src.get("accent") if k == "accent" else None)
        b = dp.get(k) or (dst.get("accent") if k == "accent" else None)
        if not a or not b or a.lower() == b.lower():
            continue
        out += [(a.lower(), b.lower()), (a.upper(), b.upper())]
        ra, rb = _rgb(a), _rgb(b)
        out += [(", ".join(map(str, ra)), ", ".join(map(str, rb))), (",".join(map(str, ra)), ",".join(map(str, rb)))]
    # names and paths (longest first so "team_logos/laliga" goes before "laliga/")
    sb, db = src.get("brand"), dst.get("brand")
    if sb and db:
        out.append((sb[0] + "<span>" + sb[1] + "</span>", db[0] + "<span>" + db[1] + "</span>"))
    for k in ("crests", "dash", "png_dir"):
        if src.get(k) != dst.get(k):
            out.append((src[k], dst[k]))
    out += [('class="' + src["key"] + '"', 'class="' + dst["key"] + '"'), ("body." + src["key"], "body." + dst["key"]),
            (src["pkg"] + "/", dst["pkg"] + "/"), (src["pkg"] + ".", dst["pkg"] + "."),
            (src["env"] + "_", dst["env"] + "_"),
            (src["name"], dst["name"])] + [(x, dst["name"]) for x in src.get("aliases") or []] + [ (src["name_he"], dst["name_he"]), (src["short"], dst["short"])]
    out += [(a, b) for a, b in (dst.get("subst") or {}).items()]
    return [(a, b) for a, b in out if a and a != b]


def translate(text, reps):
    # two passes through unique placeholders, so a replacement never feeds another one
    marks = []
    for i, (a, _) in enumerate(reps):
        m = "\x00%d\x00" % i
        text = text.replace(a, m)
        marks.append(m)
    for m, (_, b) in zip(marks, reps):
        text = text.replace(m, b)
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", required=True, help="path of the other league repo")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="report drift (default)")
    g.add_argument("--apply", action="store_true", help="write the core files")
    g.add_argument("--diff", metavar="FILE", help="show the diff for one core file")
    args = ap.parse_args()

    dst_root = os.path.abspath(args.target)
    src, dst = load_league(SRC_ROOT), load_league(dst_root)
    with open(os.path.join(HERE, "core_manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)["files"]
    local = set(dst.get("local") or [])
    reps = pairs(src, dst)
    src_dash, dst_dash = os.path.join(SRC_ROOT, src["dash"]), os.path.join(dst_root, dst["dash"])

    rows, changed = [], 0
    for rel in manifest:
        if args.diff and rel != args.diff:
            continue
        sp = os.path.join(src_dash, rel)
        if not os.path.exists(sp):
            rows.append(("MISSING-IN-CORE", rel, 0)); continue
        if rel in local:
            rows.append(("local", rel, 0)); continue
        new = translate(open(sp, encoding="utf-8").read().replace("\r\n", "\n"), reps)
        tp = os.path.join(dst_dash, rel)
        old = open(tp, encoding="utf-8").read().replace("\r\n", "\n") if os.path.exists(tp) else None
        if old == new:
            rows.append(("same", rel, 0)); continue
        n = 0 if old is None else sum(1 for l in difflib.ndiff(old.splitlines(), new.splitlines()) if l[:1] in "+-")
        rows.append(("new" if old is None else "differs", rel, n))
        if args.diff:
            sys.stdout.writelines(difflib.unified_diff((old or "").splitlines(True), new.splitlines(True),
                                                       "target/" + rel, "core/" + rel))
        if args.apply:
            os.makedirs(os.path.dirname(tp), exist_ok=True)
            with open(tp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(new)
            changed += 1
    if args.diff:
        return
    for st, rel, n in rows:
        print(f"  {st:16s} {rel}" + (f"  ({n} lines)" if n else ""))
    same = sum(1 for r in rows if r[0] == "same")
    print(f"sync_core: {len(rows)} core files, {same} in sync" + (f", {changed} written to {dst_root}" if args.apply else ""))
    if args.apply and changed:
        print("Now rebuild the target (its build_site.py, build_split.py last) and check it in the browser.")


if __name__ == "__main__":
    main()
