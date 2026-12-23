"""Grade a pipeline's answers against the test-suite answer key.

Usage:
    python test-suite/tools/grade.py RESULTS.json --key /outside/the/repo/answer_key.json
    ANSWER_KEY_FILE=/outside/the/repo/answer_key.json python test-suite/tools/grade.py RESULTS.json

The answer key is not in the working tree: the grader keeps a copy outside the repo (see REPO_MAP.md, "Grading")
and never on a machine or in a session that runs blind tests (see tools/blind_check.sh).

RESULTS.json is a list (or a dict keyed by clip id) of entries like
    {"clip": "TS01", "lat": 40.1, "lon": -83.0, "start_utc": "2024-04-06T15:45:12Z", "verdict": "located"}
`start_utc` and `verdict` are optional. A clip that is missing, or has no lat/lon, counts as "no answer".

The true site coordinates are not stored in this repository (most recorders sat at volunteers' homes). A key made
by make_clips.py holds them; for an older key they are read from each clip's public Zenodo record the first time you
grade, and cached in ~/.cache/flyover-test-suite/.

Under the table it counts the answers. Right means within 2 km of the true site (the rule fixed before TS11-TS20 were
graded). "sparse" clips hold at most one usable fly-over, so for them "not located" is the right answer. The range
after a share is its 95 % Wilson interval: with few clips it is wide.
"""
import argparse
import datetime as dt
import html
import json
import math
import os
import re
import sys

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
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "flyover-locate"))
        from flyloc import net  # every download goes through aria2c
        desc = json.loads(net.read(f"https://zenodo.org/api/records/{record_id}"))["metadata"]["description"]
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


RIGHT_KM = 2.0


def wilson(k, n, z=1.96):
    """The 95 % interval of a share k / n."""
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def said(verdict):
    """'located', 'ambiguous' or 'not located', whatever reason follows it."""
    v = str(verdict or "").lower()
    return next((w for w in ("not located", "ambiguous", "located") if v.startswith(w)), "not located")


def summary(rows):
    """The counts as lines of text. rows: (kind of clip, verdict word, error in km or None)."""
    lines = []
    for kind in sorted({k for k, _, _ in rows}):
        mine = [(v, d) for k, v, d in rows if k == kind]
        located = [d for v, d in mine if v == "located"]
        right = sum(d is not None and d <= RIGHT_KM for d in located)
        lo, hi = wilson(right, len(mine))
        lines.append(f"{kind}: {len(mine)} clips; located {len(located)}: {right} right, {len(located) - right} wrong; "
                     f"ambiguous {sum(v == 'ambiguous' for v, _ in mine)}; "
                     f"not located {sum(v == 'not located' for v, _ in mine)}")
        if kind == "sparse":
            lines.append(f"  a place was claimed for {len(located)} of {len(mine)}")
        else:
            lines.append(f"  located and right: {right / len(mine):.0%} ({lo:.0%} to {hi:.0%})")
    return lines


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
    rows = []
    print(f"{'clip':<6} {'kind':<10} {'verdict':<12} {'error':>10} {'clock error':>12}")
    for cid, k in key.items():
        kind, r = k.get("kind") or k.get("difficulty", ""), res.get(cid, {})
        verdict, d = said(r.get("verdict")), None
        if r.get("lat") is None:
            print(f"{cid:<6} {kind:<10} {'no answer':<12}")
        else:
            d = km((r["lat"], r["lon"]), (k["lat"], k["lon"]) if "lat" in k else site_coords(k["zenodo_record"]))
            clock = ""
            if r.get("start_utc"):
                clock = f"{(parse_t(r['start_utc']) - parse_t(k['true_start_utc'])).total_seconds():+.1f} s"
            err = f"{d * 1000:.0f} m" if d < 10 else f"{d:.1f} km"
            print(f"{cid:<6} {kind:<10} {verdict:<12} {err:>10} {clock:>12}")
        rows.append((kind, verdict, d))
    print("\n" + "\n".join(summary(rows)))


if __name__ == "__main__":
    main()
