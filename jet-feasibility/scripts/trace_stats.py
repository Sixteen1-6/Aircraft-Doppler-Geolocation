import collections
import gzip
import json
import os
import random
import sys

root = sys.argv[1]
random.seed(1)
files = []
for d in sorted(os.listdir(root)):
    p = os.path.join(root, d)
    if os.path.isdir(p):
        for f in os.listdir(p):
            if f.startswith("trace_full_"):
                files.append(os.path.join(p, f))
print("files", len(files))


def load(fn):
    with open(fn, "rb") as fh:
        b = fh.read()
    if b[:2] == b"\x1f\x8b":
        b = gzip.decompress(b)
    return json.loads(b)


# pass 1: all files header-level stats is expensive; sample
N = 4000
samp = random.sample(files, min(N, len(files)))
gaps = collections.defaultdict(list)  # band -> gaps
src = collections.Counter()
srcpts = collections.Counter()
flags = collections.Counter()
nac = 0
tilde = 0
JET_HINT = None
desc_ct = collections.Counter()
for fn in samp:
    try:
        j = load(fn)
    except Exception:
        continue
    nac += 1
    icao = j.get("icao", "")
    if icao.startswith("~"):
        tilde += 1
    db = j.get("dbFlags", 0) or 0
    if db & 1:
        flags["military"] += 1
    if db & 4:
        flags["PIA"] += 1
    if db & 8:
        flags["LADD"] += 1
    tr = j.get("trace", [])
    acsrc = collections.Counter()
    prev = None
    for p in tr:
        t = p[0]
        alt = p[3]
        gs = p[4]
        fl = p[6] or 0
        s = p[9] if len(p) > 9 else None
        srcpts[s] += 1
        acsrc[s] += 1
        if prev is not None and not (fl & 2):  # bit 2 (value 2) = new leg start
            dt = t - prev[0]
            if 0 < dt < 120 and isinstance(alt, (int, float)) and isinstance(prev[1], (int, float)):
                band = "<3000ft" if alt < 3000 else ("3000-10000ft" if alt < 10000 else (">=10000ft"))
                gaps[band].append(dt)
                gaps["all"].append(dt)
        prev = (t, alt)
    if acsrc:
        src[acsrc.most_common(1)[0][0]] += 1
print("aircraft sampled", nac, "non-ICAO (~) addresses", tilde)
print("dbFlags among sampled:", dict(flags))
print("dominant source per aircraft:", src.most_common())
tot = sum(srcpts.values())
print("points by source:", [(k, v, round(100 * v / tot, 2)) for k, v in srcpts.most_common()])
for band, g in gaps.items():
    g.sort()
    n = len(g)
    q = lambda f, g=g, n=n: g[min(n - 1, int(f * n))]
    print(
        band,
        f"n={n:d} median={q(0.5):.1f} p10={q(0.1):.1f} p25={q(0.25):.1f} p75={q(0.75):.1f} p90={q(0.9):.1f} "
        f"p99={q(0.99):.1f} mean={sum(g) / n:.1f}",
    )
