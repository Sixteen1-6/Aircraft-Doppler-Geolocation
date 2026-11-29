"""Stream every trace_full_*.json in adsb_conus/traces one file at a time; keep aircraft with a point inside a
+-0.20 deg lat / +-0.27 deg lon box (about 22 km) around the recorder during the recording window (+-10 min).
Writes nearby_traces.json (raw points of kept aircraft restricted to REC0-900 .. REC0+dur+900; nothing altered)."""

import gzip
import json
import os
import time
import wave

import common as K

LAT, LON = K.LAT, K.LON
REC0 = K.REC0  # 2026-09-08 20:17:30 UTC
ROOT = K.TRACES
os.makedirs(K.WORK, exist_ok=True)
OUT = K.WORK + "/nearby_traces.json"
with wave.open(K.WAV) as w:
    DUR = w.getnframes() / w.getframerate()
T0, T1 = REC0 - 600, REC0 + DUR + 600
t_start = time.time()
n = bad = 0
kept = {}
for sub in sorted(os.listdir(ROOT)):
    d = os.path.join(ROOT, sub)
    if not os.path.isdir(d):
        continue
    for name in os.listdir(d):
        if not name.startswith("trace_full_"):
            continue
        n += 1
        try:
            with open(os.path.join(d, name), "rb") as f:
                b = f.read()
            raw = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
            o = json.loads(raw)
        except Exception as ex:
            bad += 1
            print("BAD", name, repr(ex), flush=True)
            continue
        base = o.get("timestamp", 0.0)
        hit = False
        for e in o.get("trace") or []:
            t = base + e[0]
            if t < T0 or t > T1:
                continue
            la, lo = e[1], e[2]
            if la is not None and lo is not None and abs(la - LAT) < 0.20 and abs(lo - LON) < 0.27:
                hit = True
                break
        if hit:
            pts = [e for e in o["trace"] if REC0 - 900 <= base + e[0] <= REC0 + DUR + 900]
            kept[o["icao"]] = {k: o.get(k) for k in ("icao", "r", "t", "desc", "ownOp", "dbFlags", "timestamp")}
            kept[o["icao"]]["trace"] = pts
    if n % 5000 < 200:
        print(f"{sub}: {n} scanned, {len(kept)} kept, {time.time() - t_start:.0f} s", flush=True)
with open(OUT, "w") as f:
    json.dump({"rec0": REC0, "dur": DUR, "n_scanned": n, "n_bad": bad, "aircraft": kept}, f)
print(f"DONE {n} files scanned, {bad} unreadable, {len(kept)} kept, dur {DUR:.1f} s, {time.time() - t_start:.0f} s")
