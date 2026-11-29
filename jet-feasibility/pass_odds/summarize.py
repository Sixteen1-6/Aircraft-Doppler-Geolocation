"""Summarise pass_odds.py's near.npz into summary.json: hourly chances by class, distance, weighting and time of day."""

import json
import os
import sys
from pathlib import Path

import numpy as np

DATA = Path(os.environ.get("FLYOVER_DATA") or Path.home() / "flyover-data")
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "work" / "pass-odds"
z = np.load(OUT / "near.npz")
near, ndist, Q = z["near"], z["ndist"], z["Q"]
npop = int(z["npop"])
wpop, warea = z["wpop"].astype(float), z["warea"].astype(float)
nq = Q.shape[0]
W = {"population": (slice(0, npop), wpop), "land_area": (slice(npop, nq), warea)}

# hourly minimum slant distance per class: (4, 24, nq)
hr = near.reshape(4, 24, 6, nq).min(axis=2)
utc = np.arange(24)[:, None]
local = (utc + np.round(Q[:, 1] / 15.0).astype(int)[None, :] + 1) % 24  # daylight time, by longitude
day = (local >= 8) & (local < 20)
PERIODS = {"daytime_08_20_local": day, "night_20_08_local": ~day, "all_24h": np.ones_like(day)}
GROUPS = {
    "prop": (0,),
    "prop+unknown": (0, 1),
    "prop+unknown+helicopter": (0, 1, 2),
    "helicopter": (2,),
    "jet": (3,),
    "any_aircraft": (0, 1, 2, 3),
}
RADII = (1500, 3000, 6000)


def wmean(x, mask, sl, w):
    """x, mask: (24, nq). Weighted share of (place, hour) cells in mask where x is true."""
    ww = w[None, :] * mask[:, sl]
    return float((x[:, sl] * ww).sum() / ww.sum())


res = {}
for wname, (sl, w) in W.items():
    res[wname] = {}
    for pname, pm in PERIODS.items():
        r = {}
        for g, cs in GROUPS.items():
            d = hr[list(cs)].min(axis=0)
            r[g] = {f"within_{R}m": round(100 * wmean(d <= R, pm, sl, w), 2) for R in RADII}
        tonal = hr[[0, 1, 2]].min(axis=0)
        jet = hr[3]
        r["jet_but_no_tonal_within_3000m"] = round(100 * wmean((jet <= 3000) & (tonal > 3000), pm, sl, w), 2)
        r["tonal_but_no_jet_within_3000m"] = round(100 * wmean((tonal <= 3000) & (jet > 3000), pm, sl, w), 2)
        r["both_within_3000m"] = round(100 * wmean((tonal <= 3000) & (jet <= 3000), pm, sl, w), 2)
        r["neither_within_3000m"] = round(100 * wmean((tonal > 3000) & (jet > 3000), pm, sl, w), 2)
        r["jet_within_1500m_but_no_tonal_within_3000m"] = round(
            100 * wmean((jet <= 1500) & (tonal > 3000), pm, sl, w), 2
        )
        names = ["prop", "prop+unknown", "prop+unknown+helicopter", "jet"]
        for gi, g in enumerate(names):
            r[f"two_or_more_distinct_{g}_within_3000m"] = round(100 * wmean(ndist[gi] >= 2, pm, sl, w), 2)
            r[f"one_or_more_distinct_{g}_within_3000m_check"] = round(100 * wmean(ndist[gi] >= 1, pm, sl, w), 2)
        both = ndist[2].astype(int) + ndist[3].astype(int)
        r["two_or_more_distinct_tonal_or_jet_within_3000m"] = round(100 * wmean(both >= 2, pm, sl, w), 2)
        r["mean_distinct_tonal_per_hour_3000m"] = round(wmean(ndist[2].astype(float), pm, sl, w), 3)
        r["mean_distinct_jet_per_hour_3000m"] = round(wmean(ndist[3].astype(float), pm, sl, w), 3)
        res[wname][pname] = r

    # 10-minute clips, daytime
    loc10 = np.repeat(local, 6, axis=0)
    day10 = (loc10 >= 8) & (loc10 < 20)
    ww = w[None, :] * day10[:, sl]
    t10 = near[[0, 1, 2]].min(axis=0)
    res[wname]["ten_minute_clip_daytime"] = {
        "prop+unknown+helicopter_within_3000m": round(100 * float(((t10[:, sl] <= 3000) * ww).sum() / ww.sum()), 2),
        "jet_within_3000m": round(100 * float(((near[3][:, sl] <= 3000) * ww).sum() / ww.sum()), 2),
        "jet_within_1500m": round(100 * float(((near[3][:, sl] <= 1500) * ww).sum() / ww.sum()), 2),
    }

    # how uneven it is: per place, share of its daytime hours with a tonal aircraft within 3 km
    tonal = hr[[0, 1, 2]].min(axis=0)[:, sl]
    d = day[:, sl]
    share = ((tonal <= 3000) & d).sum(axis=0) / np.maximum(d.sum(axis=0), 1)
    jshare = ((hr[3][:, sl] <= 3000) & d).sum(axis=0) / np.maximum(d.sum(axis=0), 1)
    tot = w.sum()
    res[wname]["places_by_share_of_daytime_hours_with_tonal_within_3000m"] = {
        "never_all_day": round(100 * w[share == 0].sum() / tot, 2),
        "under_25pct_of_hours": round(100 * w[(share > 0) & (share < 0.25)].sum() / tot, 2),
        "25_to_75pct_of_hours": round(100 * w[(share >= 0.25) & (share < 0.75)].sum() / tot, 2),
        "75pct_or_more_of_hours": round(100 * w[share >= 0.75].sum() / tot, 2),
    }
    res[wname]["places_by_share_of_daytime_hours_with_jet_within_3000m"] = {
        "never_all_day": round(100 * w[jshare == 0].sum() / tot, 2),
        "under_25pct_of_hours": round(100 * w[(jshare > 0) & (jshare < 0.25)].sum() / tot, 2),
        "25_to_75pct_of_hours": round(100 * w[(jshare >= 0.25) & (jshare < 0.75)].sum() / tot, 2),
        "75pct_or_more_of_hours": round(100 * w[jshare >= 0.75].sum() / tot, 2),
    }
    res[wname]["places_with_no_tonal_and_no_jet_within_3000m_all_daytime"] = round(
        100 * w[(share == 0) & (jshare == 0)].sum() / tot, 2
    )
    res[wname]["places_with_jet_but_never_tonal_within_3000m_daytime"] = round(
        100 * w[(share == 0) & (jshare > 0)].sum() / tot, 2
    )

    # by local hour, tonal within 3 km
    byh = {}
    for h in range(24):
        m = local == h
        byh[h] = [
            round(100 * wmean(hr[[0, 1, 2]].min(axis=0) <= 3000, m, sl, w), 1),
            round(100 * wmean(hr[3] <= 3000, m, sl, w), 1),
        ]
    res[wname]["by_local_hour_pct_[tonal,jet]_within_3000m"] = byh

with open(OUT / "run.json") as f:
    res["run"] = json.load(f)
with open(OUT / "summary.json", "w") as f:
    json.dump(res, f, indent=1)
print(json.dumps(res, indent=1))
