"""Skip work whose inputs have not changed since the last build (incremental site build).

A full build re-reads every raw match file (2+ GB per league) although a weekly update changes a
handful. This keeps, next to the raw scrapes (git-ignored), a small cache:

* per match: the signature of everything matches_detail/<id>.js is made from (the raw file's size
  and mtime, the builder code, the schedule names, the FotMob extras, the PNG) -> skip if unchanged
  and the output file is still there;
* per season: the signature of the whole season folder + the code -> reuse that season's player
  rows instead of aggregating 380 raw files again.

The code signature covers every .py in the dashboard folder, xg_core*/ and xgot_core/ (code and model files), and the package's
team_colors.py, shot_rules.py and assist_rules.py, so any change to how pages are built rebuilds everything. Set <PKG>_FULL_BUILD=1
(or delete the cache file) to force a full build.
"""
import glob
import hashlib
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_PKG = os.path.basename(_HERE).replace("_dashboard", "")
CACHE = os.path.join(_ROOT, _PKG, "matches", ".build_cache.json")
FULL = os.environ.get(_PKG.upper() + "_FULL_BUILD") == "1"

_code = None
_data = None


def code_sig():
    """Hash of the code (and model files) the builders run."""
    global _code
    if _code is None:
        h = hashlib.sha1()
        files = sorted(glob.glob(os.path.join(_HERE, "*.py")))
        for d in ("xg_core", "xg_core_v3", "xgot_core"):   # the shot models and their weights
            files += sorted(glob.glob(os.path.join(_ROOT, d, "**", "*"), recursive=True))
        files += [os.path.join(_ROOT, _PKG, f) for f in ("team_colors.py", "shot_rules.py", "assist_rules.py")]
        for f in files:
            if os.path.isfile(f) and "__pycache__" not in f:
                h.update(os.path.relpath(f, _ROOT).encode())
                with open(f, "rb") as fh:
                    h.update(fh.read())
        _code = h.hexdigest()
    return _code


def sig(*parts):
    """Stable hash of JSON-able parts plus the code signature."""
    return hashlib.sha1(json.dumps([code_sig(), parts], sort_keys=True, default=str).encode()).hexdigest()


def file_stamp(path):
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns]


def folder_stamp(folder):
    return [[os.path.basename(f)] + file_stamp(f) for f in sorted(glob.glob(os.path.join(folder, "*.json")))]


def _load():
    global _data
    if _data is None:
        _data = {}
        if not FULL and os.path.exists(CACHE):
            try:
                with open(CACHE, encoding="utf-8") as fh:
                    _data = json.load(fh)
            except (OSError, ValueError):
                _data = {}
    return _data


def get(section, key, signature):
    """The cached value when its signature matches, else None."""
    ent = _load().get(section, {}).get(key)
    if ent and ent.get("sig") == signature:
        return ent.get("val", True)
    return None


def put(section, key, signature, val=True):
    _load().setdefault(section, {})[key] = {"sig": signature, "val": val}


def drop(section, keep):
    """Forget entries of a section that are no longer built (deleted matches)."""
    sec = _load().get(section, {})
    for k in [k for k in sec if k not in keep]:
        del sec[k]


def save():
    if _data is None:
        return
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(_data, fh, separators=(",", ":"))
    os.replace(tmp, CACHE)
