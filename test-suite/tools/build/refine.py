"""Refine a clip's clock offset to ~1 s with the exact Doppler curves of its heard passes.

For each heard pass, the curve its real ADS-B track predicts is slid over offset +-15 s (0.25 s steps) with its
base pitch searched over 40-600 Hz; brightness along the whole curve (+-90 s) is the score. Each pass's best
shift is reported; the clip's offset is the median of those shifts and its spread is the uncertainty.

Usage: refine.py RECORD_ID CLIP.wav V2_PREFIX
"""
import datetime as dt
import json
import pickle
import sys

import numpy as np

from verify import spectrogram, curve, HOP


def brightness(t, f, L, tr, ratio, shift):
    ti = np.round((tr + shift - t[0]) / HOP).astype(int)
    ok = (ti >= 0) & (ti < len(t))
    if ok.sum() < 200:
        return -np.inf, None
    ti, r = ti[ok], ratio[ok]
    f0s = np.arange(40, 600, 0.5)
    fi = np.round((f0s[:, None] * r[None, :] - f[0]) / (f[1] - f[0])).astype(int)
    valid = (fi >= 0) & (fi < len(f))
    vals = np.where(valid, L[np.broadcast_to(ti, fi.shape), np.clip(fi, 0, len(f) - 1)], 0.0)
    cnt = valid.sum(1)
    m = np.where(cnt >= 0.9 * len(ti), vals.sum(1) / np.maximum(cnt, 1), -np.inf)
    j = int(np.argmax(m))
    return float(m[j]), float(f0s[j])


def main():
    rid, wav, pre = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    v = json.load(open(pre + ".verify.json"))
    res = {r["id"]: r for r in json.load(open("passes_0406.json"))}
    ac = pickle.load(open("near_0406.pkl", "rb"))
    site = res[rid]
    s0 = dt.datetime.fromisoformat(site["window"]["start_utc"]).timestamp()
    t, f, L = spectrogram(wav)
    shifts = np.arange(-15, 15.01, 0.25) + v["clock_offset_s"]
    per = []
    for q in v["passes"]:
        if not q["heard"] or q["slant_m"] > 3000:
            continue
        tr, ratio = curve(site, ac[q["icao"]]["pts"], q["t_cpa"], s0)
        sc = [brightness(t, f, L, tr, ratio, sh) for sh in shifts]
        k = int(np.argmax([s for s, _ in sc]))
        per.append(dict(icao=q["icao"], type=q["type"], slant_m=q["slant_m"], shift=float(shifts[k]), f0_hz=sc[k][1]))
    sh = np.array([p["shift"] for p in per])
    fine = float(np.median(sh)) if len(sh) else v["clock_offset_s"]
    spread = float(np.median(np.abs(sh - fine))) if len(sh) > 1 else float("nan")
    v.update(clock_offset_fine_s=fine, clock_offset_spread_s=spread, per_pass_shift=per)
    json.dump(v, open(pre + ".verify.json", "w"), indent=1)
    print(f"  {rid}: coarse {v['clock_offset_s']:+.0f} s -> fine {fine:+.2f} s, per-pass "
          f"{[round(x, 2) for x in sh]} (median abs dev {spread:.2f} s)")


if __name__ == "__main__":
    main()
