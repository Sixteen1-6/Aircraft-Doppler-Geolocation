"""Grade a pipeline's answers against the test-suite answer key.

Usage:
    python test-suite/tools/grade.py RESULTS.json --key /outside/the/repo/answer_key.json
    ANSWER_KEY_FILE=/outside/the/repo/answer_key.json python test-suite/tools/grade.py RESULTS.json

The answer key is not in the working tree: the grader keeps a copy outside the repo (see REPO_MAP.md, "Grading")
and never on a machine or in a session that runs blind tests (see tools/blind_check.sh).

RESULTS.json is a list (or a dict keyed by clip id) of entries like
    {"clip": "TS01", "lat": 40.1, "lon": -83.0, "start_utc": "2024-04-06T15:45:12Z", "verdict": "located"}
`start_utc` and `verdict` are optional. A clip that is missing, or has no lat/lon, counts as "no answer".

The true site coordinates are not stored in this repository (most recorders sat at volunteers' homes). They are
read from each clip's public Zenodo record the first time you grade, and cached in ~/.cache/flyover-test-suite/.
"""
import argparse
import datetime as dt
import html
import json
import math
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "flyover-test-suite", "sites.json")


def load_json(path):
    with open(path) as f:
        return json.load(f)


def load_key(key=None):
    """The answer key as a dict, from --key or ANSWER_KEY_FILE (a copy kept outside the repo)."""
    key = key or os.environ.get("ANSWER_KEY_FILE")
    if not key:
        sys.exit("no answer key: pass --key PATH or set ANSWER_KEY_FILE (see REPO_MAP.md, \"Grading\")")
    return load_json(key)


def site_coords(record_id):
    cache = load_json(CACHE) if os.path.exists(CACHE) else {}
    key = str(record_id)
    if key not in cache:
        rq = urllib.request.Request(f"https://zenodo.org/api/records/{record_id}",
                                    headers={"User-Agent": "flyover-test-suite-grader"})
        with urllib.request.urlopen(rq, timeout=60) as resp:
            desc = json.load(resp)["metadata"]["description"]
        desc = html.unescape(re.sub("<[^>]+>", " ", desc))
        lat = float(re.search(r"Latitude:\s*(-?[\d.]+)", desc).group(1))
        lon = float(re.search(r"Longitude:\s*(-?[\d.]+)", desc).group(1))
        cache[key] = [lat, lon]
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w") as f:
            json.dump(cache, f)
    return cache[key]


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def parse_t(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--key", help="plaintext answer_key.json outside the repo (or set ANSWER_KEY_FILE)")
    a = ap.parse_args()
    key = {c["clip"]: c for c in load_key(a.key)["clips"]}
    res = load_json(a.results)
    if isinstance(res, dict):
        res = [dict(v, clip=k) for k, v in res.items()]
    res = {r["clip"]: r for r in res}
    print(f"{'clip':<6} {'difficulty':<10} {'verdict':<12} {'error':>10} {'clock error':>12}")
    for cid, k in key.items():
        r = res.get(cid)
        if not r or r.get("lat") is None:
            print(f"{cid:<6} {k['difficulty']:<10} {'no answer':<12}")
            continue
        d = km((r["lat"], r["lon"]), site_coords(k["zenodo_record"]))
        clock = ""
        if r.get("start_utc"):
            clock = f"{(parse_t(r['start_utc']) - parse_t(k['true_start_utc'])).total_seconds():+.1f} s"
        err = f"{d * 1000:.0f} m" if d < 10 else f"{d:.1f} km"
        print(f"{cid:<6} {k['difficulty']:<10} {r.get('verdict', '')!s:<12} {err:>10} {clock:>12}")


if __name__ == "__main__":
    main()
