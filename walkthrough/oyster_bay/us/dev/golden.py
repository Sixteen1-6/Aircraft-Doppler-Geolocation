"""Golden hashes: has a change left every pipeline output as it was?

Every output of a run is hashed by its content, not its bytes, so the same numbers give the same hash whatever
wrote the file and wherever it sits:
  .npz    per array: its name, dtype.str, shape and C-order bytes; arrays sorted by name (zip time stamps, member
          order and compression do not count)
  .json   json.loads, then dumps(sort_keys=True); strings that are paths into this run (they contain DEV_OUT, or
          contain a path separator and the run's NAME) become "<path>", so a run in another folder hashes the same
  other   the file's bytes (the picker's trace CSVs)
plus the verdict lines of step 5's log (VERDICT and finalist lines). Figures, reports, logs (they hold timings) and
the terrain tiles are not hashed.

'record' also writes the environment a run depends on: interpreter, numpy/scipy/matplotlib/pillow versions, the
BLAS build and thread variables, PYTHONHASHSEED, the git commit, and SHA-256 of the aircraft type table, of the
day's region npz (the ADS-B input) and of each audio file and spectrogram. Two records whose environments differ
can differ for that reason alone; 'compare' prints both.

    python dev/golden.py record DEV_OUT [--out FILE]          every run dev/regress.py made under DEV_OUT/runs/
    python dev/golden.py record --name NAME --walk WALK_DATA --rec RECORDINGS/NAME --out FILE   one run.sh run
    python dev/golden.py compare A.json B.json                 exit 1 if any output differs

Determinism: run the same matrix twice into two DEV_OUTs with different hash seeds and the same DEV_CACHE (so the
terrain tiles are the same files), then compare:
    PYTHONHASHSEED=1 DEV_OUT=/x/a python dev/regress.py ...
    PYTHONHASHSEED=2 DEV_OUT=/x/b python dev/regress.py ...
    python dev/golden.py compare /x/a/golden.json /x/b/golden.json
The record holds verdict text and hashes of run outputs: keep it in DEV_OUT, outside git.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
US = HERE.parent
REPO = US.parents[2]
CONUS = (24.0, -125.0, 50.0, -66.0)      # = common.CONUS (common is not imported: it reads a config at import)
SKIP_DIRS = {"terrain", "report", "tiles", "__pycache__"}
BLAS_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "MKL_CBWR", "OPENBLAS_CORETYPE")


def _h():
    return hashlib.sha256()


def sha256_file(path, chunk=1 << 22):
    h = _h()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def _array_hash(name, a):
    h = _h()
    h.update(name.encode())
    if a.dtype.hasobject:                               # pickled object arrays: their values, not their pointers
        h.update(b"object")
        h.update(repr(a.shape).encode())
        h.update(json.dumps(a.tolist(), sort_keys=True, default=repr).encode())
    else:
        h.update(a.dtype.str.encode())
        h.update(repr(tuple(a.shape)).encode())
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def canon_npz(path):
    """{'sha256': hash of the whole file's arrays, 'arrays': {name: hash}}: content only, sorted by array name."""
    try:
        z = np.load(path, allow_pickle=False)
        names = sorted(z.files)
        arrays = {k: _array_hash(k, z[k]) for k in names}
    except ValueError:                                  # an object array (the pipeline writes none today)
        z = np.load(path, allow_pickle=True)
        names = sorted(z.files)
        arrays = {k: _array_hash(k, z[k]) for k in names}
    h = _h()
    for k in names:
        h.update(f"{k}\0{arrays[k]}\n".encode())
    return {"sha256": h.hexdigest(), "arrays": arrays}


def strip_paths(obj, name=None, roots=()):
    """Replace every string that is a path into this run by "<path>" (see the module docstring)."""
    if isinstance(obj, dict):
        return {k: strip_paths(v, name, roots) for k, v in obj.items()}
    if isinstance(obj, list):
        return [strip_paths(v, name, roots) for v in obj]
    if isinstance(obj, str):
        if any(r and r in obj for r in roots):
            return "<path>"
        if name and name in obj and ("/" in obj or "\\" in obj):
            return "<path>"
    return obj


def canon_json_text(text, name=None, roots=()):
    return json.dumps(strip_paths(json.loads(text), name, roots), sort_keys=True)


def canon_json(path, name=None, roots=()):
    with open(path, encoding="utf-8") as f:
        return _h_text(canon_json_text(f.read(), name, roots))


def _h_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def file_hash(path, name=None, roots=()):
    path = Path(path)
    if path.suffix == ".npz":
        return canon_npz(path)
    if path.suffix == ".json":
        return {"sha256": canon_json(path, name, roots)}
    return {"sha256": sha256_file(path)}


def _files(root, patterns):
    out = []
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not SKIP_DIRS & set(rel.parts) and any(p.match(x) for x in patterns):
            out.append(p)
    return out


def verdict_lines(log):
    """Step 5's VERDICT line and finalist lines, as printed (run.sh shows the same lines)."""
    log = Path(log)
    if not log.exists():
        return []
    with open(log, errors="replace") as f:
        return [ln.rstrip("\n") for ln in f if ln.startswith(("VERDICT", "  finalist"))]


def run_hashes(name, work, rec, holdout_log, roots=()):
    """Hashes of one run: every npz/json under its work folder, the picker's files in its recording folder,
    and the verdict lines."""
    roots = tuple(str(r) for r in roots if r)
    files = {}
    if Path(work).is_dir():
        for p in _files(work, ("*.npz", "*.json")):
            files["work/" + p.relative_to(work).as_posix()] = file_hash(p, name, roots)
    if Path(rec).is_dir():
        for p in _files(rec, ("*.json", "*.csv")):
            files["rec/" + p.relative_to(rec).as_posix()] = file_hash(p, name, roots)
    lines = verdict_lines(holdout_log)
    return {"files": files, "verdict": next((ln for ln in lines if ln.startswith("VERDICT")), None),
            "verdict_lines_sha256": _h_text("\n".join(lines))}


# ---- environment --------------------------------------------------------------------------------------------

def _version(mod):
    try:
        m = __import__(mod)
        return getattr(m, "__version__", "?")
    except ImportError:
        return None


def _blas():
    try:
        cfg = np.show_config(mode="dicts")
        deps = cfg.get("Build Dependencies", {})
        return {k: {x: deps[k].get(x) for x in ("name", "version", "openblas configuration") if x in deps[k]}
                for k in ("blas", "lapack") if k in deps}
    except Exception as e:                              # older numpy: no dict mode
        return {"error": f"{type(e).__name__}: {e}"}


def _git():
    try:
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, check=True).stdout.strip()
        return {"commit": head, "dirty": bool(dirty)}
    except (OSError, subprocess.CalledProcessError):
        return None


def _maybe_sha(path):
    path = Path(path)
    return {"path_name": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size} if path.is_file() \
        else {"path_name": path.name, "missing": True}


def data_files(data, dates):
    """The aircraft type table and each date's region npz in flyloc's data folder (the pipeline's ADS-B input)."""
    if not data:
        return {}
    os.environ["FLYLOC_DATA"] = str(data)               # flyloc reads it when asked for a path
    sys.path.insert(0, str(REPO / "flyover-locate"))
    from flyloc import adsb, data_root
    out = {"type_table": _maybe_sha(data_root() / "icao_aircraft_types2.json")}
    for d in sorted(set(dates)):
        out[f"region_{d}"] = _maybe_sha(adsb.cache_path(d, CONUS))
    return out


def environment(data=None, dates=(), audio=(), specs=(), terrain=None):
    env = {"python": sys.version, "executable": sys.executable, "platform": platform.platform(),
           "machine": platform.machine(), "cpus": os.cpu_count(),
           "versions": {m: _version(m) for m in ("numpy", "scipy", "matplotlib", "PIL")},
           "blas": _blas(), "env": {k: os.environ.get(k) for k in (*BLAS_ENV, "PYTHONHASHSEED")}, "git": _git(),
           "inputs": data_files(data, dates)}
    for p in sorted(set(map(str, audio))):
        env["inputs"]["audio:" + Path(p).name] = _maybe_sha(p)
    for p in sorted(set(map(str, specs))):
        env["inputs"]["spec:" + Path(p).name] = file_hash(p)["sha256"] if Path(p).is_file() else "missing"
    if terrain and Path(terrain).is_dir():               # the shared tile cache: which tiles, with which content
        tiles = sorted(Path(terrain).glob("*.png"))
        h = _h()
        for t in tiles:
            h.update(f"{t.name}\0{sha256_file(t)}\n".encode())
        env["inputs"]["terrain_cache"] = {"tiles": len(tiles), "sha256": h.hexdigest()}
    return env


# ---- record / compare ---------------------------------------------------------------------------------------

def record_dev_out(dev_out):
    """Hashes of every run dev/regress.py made (one run.json per run under DEV_OUT/runs/)."""
    dev_out = Path(dev_out).resolve()
    runs, dates, audio, specs, data, cache = {}, [], [], [], None, None
    for m in sorted((dev_out / "runs").glob("*/*/run.json")):
        man = json.loads(m.read_text())
        if man.get("status") == "skipped":
            continue
        rd = m.parent
        runs[f"{man['clip']}/{man['mode']}"] = dict(
            run_hashes(man["name"], rd / "walk" / "us" / man["name"], rd / "rec" / man["name"],
                       rd / "walk" / f"{man['name']}.holdout.log", roots=(dev_out, rd)),
            status=man.get("status"))
        dates.append(man["date"])
        audio.append(man["audio"])
        if man.get("spec"):
            specs.append(man["spec"])
        data, cache = data or man.get("data"), cache or man.get("cache")
    terrain = Path(cache or dev_out / "cache") / "terrain"
    return {"env": environment(data, dates, audio, specs, terrain), "runs": runs}


def compare(a, b):
    """Differences between two records, as lines; [] when every output is the same."""
    out = []
    ra, rb = a["runs"], b["runs"]
    for k in sorted(set(ra) | set(rb)):
        if k not in ra or k not in rb:
            out.append(f"{k}: only in {'B' if k not in ra else 'A'}")
            continue
        x, y = ra[k], rb[k]
        if x.get("verdict") != y.get("verdict"):
            out.append(f"{k}: verdict {x.get('verdict')!r} -> {y.get('verdict')!r}")
        elif x.get("verdict_lines_sha256") != y.get("verdict_lines_sha256"):
            out.append(f"{k}: finalist lines differ")
        fx, fy = x["files"], y["files"]
        for f in sorted(set(fx) | set(fy)):
            if f not in fx or f not in fy:
                out.append(f"{k}: {f} only in {'B' if f not in fx else 'A'}")
            elif fx[f]["sha256"] != fy[f]["sha256"]:
                ax, ay = fx[f].get("arrays", {}), fy[f].get("arrays", {})
                arr = sorted(n for n in set(ax) | set(ay) if ax.get(n) != ay.get(n))
                out.append(f"{k}: {f} differs" + (f" (arrays {', '.join(arr)})" if arr else ""))
    return out


def env_diff(a, b):
    ea, eb = a.get("env", {}), b.get("env", {})
    out = []

    def walk(x, y, path):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                walk(x.get(k), y.get(k), f"{path}.{k}" if path else k)
        elif x != y:
            out.append(f"{path}: {x!r} -> {y!r}")
    walk(ea, eb, "")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record", help="hash every output of the runs under DEV_OUT (or of one run.sh run)")
    r.add_argument("dev_out", nargs="?", help="DEV_OUT of dev/regress.py")
    r.add_argument("--out", help="output file (default DEV_OUT/golden.json)")
    r.add_argument("--name", help="one run: its NAME")
    r.add_argument("--walk", help="one run: its WALK_DATA")
    r.add_argument("--rec", help="one run: its recordings/NAME folder")
    r.add_argument("--data", help="one run: flyloc's data folder (default FLYLOC_DATA, else WALK_DATA)")
    c = sub.add_parser("compare", help="compare two records; exit 1 if any output differs")
    c.add_argument("a")
    c.add_argument("b")
    a = ap.parse_args(argv)
    if a.cmd == "record":
        if a.name:
            if not (a.walk and a.rec and a.out):
                ap.error("one run needs --name, --walk, --rec and --out")
            walk = Path(a.walk).resolve()
            rec = Path(a.rec).resolve()
            cfg = json.loads((rec / "config.json").read_text())
            spec = REPO / cfg["spec"] if cfg.get("spec") else None
            data = a.data or os.environ.get("FLYLOC_DATA") or str(walk)
            res = {"env": environment(data, [cfg["date"]], [], [spec] if spec else [], walk / "us" / a.name /
                                      "terrain"),
                   "runs": {a.name: run_hashes(a.name, walk / "us" / a.name, rec, walk / f"{a.name}.holdout.log",
                                               roots=(walk,))}}
            out = Path(a.out)
        else:
            if not a.dev_out:
                ap.error("give DEV_OUT, or --name/--walk/--rec for one run")
            res = record_dev_out(a.dev_out)
            out = Path(a.out) if a.out else Path(a.dev_out) / "golden.json"
        out.write_text(json.dumps(res, indent=1, sort_keys=True))
        print(f"{len(res['runs'])} run(s) hashed -> {out}")
        return 0
    A, B = (json.loads(Path(p).read_text()) for p in (a.a, a.b))
    diffs = compare(A, B)
    envd = env_diff(A, B)
    if envd:
        print("environment differs (outputs may differ for that reason):")
        for ln in envd:
            print("  " + ln)
    if diffs:
        print(f"{len(diffs)} difference(s):")
        for ln in diffs:
            print("  " + ln)
        return 1
    print(f"identical: {len(A['runs'])} run(s), every output hashed the same")
    return 0


if __name__ == "__main__":
    sys.exit(main())
