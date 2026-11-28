"""Grade a pipeline's answers against the test-suite answer key.

Usage:
    python test-suite/tools/grade.py RESULTS.json [--key test-suite/answers/answer_key.json]

RESULTS.json is a list (or a dict keyed by clip id) of entries like
    {"clip": "TS01", "lat": 40.1, "lon": -83.0, "start_utc": "2024-04-06T15:45:12Z", "verdict": "located"}
`start_utc` and `verdict` are optional. A clip that is missing, or has no lat/lon, counts as "no answer".
A clip whose verdict is "not located" also counts as "no answer" (the pipeline abstained); its top candidate's
error is shown in brackets for information.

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
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "flyover-test-suite", "sites.json")


def site_coords(record_id):
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    key = str(record_id)
    if key not in cache:
        rq = urllib.request.Request(f"https://zenodo.org/api/records/{record_id}",
                                    headers={"User-Agent": "flyover-test-suite-grader"})
        desc = json.load(urllib.request.urlopen(rq, timeout=60))["metadata"]["description"]
        desc = html.unescape(re.sub("<[^>]+>", " ", desc))
        lat = float(re.search(r"Latitude:\s*(-?[\d.]+)", desc).group(1))
        lon = float(re.search(r"Longitude:\s*(-?[\d.]+)", desc).group(1))
        cache[key] = [lat, lon]
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(cache, open(CACHE, "w"))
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
    ap.add_argument("--key", default=os.path.join(HERE, "..", "answers", "answer_key.json"))
    a = ap.parse_args()
    key = {c["clip"]: c for c in json.load(open(a.key))["clips"]}
    res = json.load(open(a.results))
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
        verdict = str(r.get("verdict", ""))
        if verdict.startswith("not located"):
            # the pipeline abstained: score it as no answer; its top candidate is shown for information only
            print(f"{cid:<6} {k['difficulty']:<10} {'no answer':<12} {'(' + err + ')':>10} {clock:>12}  "
                  f"abstained; top candidate in brackets")
            continue
        print(f"{cid:<6} {k['difficulty']:<10} {verdict:<12} {err:>10} {clock:>12}")


if __name__ == "__main__":
    main()
