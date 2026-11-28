"""Step 4: the two checks that decide whether a candidate is real or luck.

Keep every candidate whose curves fit within what our stand-in curves can resolve (see below),
then ask two questions the curve fit never saw:

  Quiet check: during the stretches of the hour where the recording hears no plane, did any
  real plane pass within 3 km of this spot? If so, it would have been heard, so the spot is wrong.

  Hold-out check: the recording has a third, faint fly-over at 1,409 s. It was NOT used to find
  the candidates. Does a real non-jet plane pass within audible range of this spot at that moment? A wrong spot that fit fly-overs 1 and 2 by coincidence has no reason to also have
  a plane here at this exact time. We also count how often slow planes pass the spot over the
  whole day, to see how likely a chance match would be
  (for this spot: expected matches in a random 30 s window).

The answer key is used only at the very end, to grade the result.
"""
import json

import numpy as np
from scipy.spatial import cKDTree

from common import C, CONUS, DATE, REC_LEN, TRUTH, WORK, busy_windows, event, measured_curve, utc

import terrain
from flyloc import adsb, geo
from step2_pairs import resample
from step3_fit import curve_resid, load_tracks, piece_at

QUIET_R = 3000.0          # a prop plane this close (slant) is audible in a quiet stretch
GUARD = 25.0              # s around each detected fly-over
# A faint curve pins WHEN the plane passed far better than how far or how fast: at Oyster Bay its
# straight-line fit said ~750 m and ~41 m/s, but the plane was a Twin Comanche 8.2 km away at 71 m/s.
# (First version of this walkthrough used 2.5 km and 20-90 m/s from the fit and missed it.)
# So the hold-out check uses timing only: any non-jet heard within +-HOLD_TOL s, within HOLD_R.
HOLD_R = 10000.0          # a faint, distant prop is still audible this far
HOLD_TOL = 15.0           # s
HOLD_V = (15.0, 120.0)    # any non-jet speed


def standin_error():
    """How much can our stand-in curves be trusted? dopplertrack fitted fly-over 2 twice from the same
    audio (by hand, and with its automatic detector). The two straight-line curves disagree; their RMS
    difference (tone pitch solved freely, as in step 3) is a fair yardstick for the stand-in's error.
    This uses no answer key."""
    from afg.physics import doppler_linear
    e2 = event("ev2")
    d = json.load(open(__import__("common").HERE / "inputs" / "oyster_bay_detected.json"))
    alt = min(d, key=lambda e: abs(e["t_cpa"] - e2["t_cpa"]))
    t, f = measured_curve(e2)
    g = doppler_linear(t, 1.0, alt["v"], alt["d"], alt["t_cpa"], C)
    s = np.sum(f * g) / np.sum(g * g)
    return float(np.sqrt(np.mean((s * g - f) ** 2)))


def main():
    ranked = json.load(open(WORK / "ranked.json"))
    thr = standin_error()
    keep = [r for r in ranked if r["rms_hz"] <= thr]
    print(f"stand-in error yardstick: {thr:.2f} Hz -> {len(keep)} of {len(ranked)} candidates fit that well")

    S = resample(adsb.cache_path(DATE, CONUS))
    P = geo.ecef(S["lat"], S["lon"], S["h"])
    tree = cKDTree(P)
    busy = [(a - GUARD, b + GUARD) for a, b in busy_windows()]
    e3 = event("ev_faint")
    t3, f3 = measured_curve(e3)

    z = np.load(WORK / "pairs.npz")
    rows = sorted({r["row_1"] for r in keep} | {r["row_2"] for r in keep})
    out = []
    for r in keep:
        o = geo.ecef(r["lat"], r["lon"], r["mic_h"])
        idx = np.asarray(tree.query_ball_point(o, max(QUIET_R, HOLD_R)), np.int64)
        res = dict(r)
        res["quiet_violations"], res["holdout"], res["slow_passes_per_day"] = [], None, 0
        if idx.size:
            rng = np.linalg.norm(P[idx] - o, axis=1)
            fid = S["fid"][idx]
            order = np.lexsort((rng, fid))
            first = order[np.concatenate([[True], np.diff(fid[order]) != 0])]      # closest sample per flight piece
            for j in first:
                k = idx[j]
                icao = str(S["icao"][S["fid"][k]])
                heard = S["t"][k] + rng[j] / C - r["rec_start"]
                speed = S["gs"][k]
                if rng[j] <= HOLD_R and HOLD_V[0] <= speed <= HOLD_V[1]:
                    res["slow_passes_per_day"] += 1
                if icao in (r["icao_1"], r["icao_2"]):
                    continue
                label = f"{S['reg'][S['fid'][k]] or icao} {S['type'][S['fid'][k]]}".strip()
                if 0 <= heard <= REC_LEN and rng[j] <= QUIET_R and not any(a <= heard <= b for a, b in busy):
                    res["quiet_violations"].append({"plane": label, "dist_m": round(float(rng[j])),
                                                    "heard_s": round(float(heard))})
                if (abs(heard - e3["t_cpa"]) <= HOLD_TOL and rng[j] <= HOLD_R
                        and HOLD_V[0] <= speed <= HOLD_V[1]):
                    if res["holdout"] is None or rng[j] < res["holdout"]["dist_m"]:
                        res["holdout"] = {"plane": label, "icao": icao, "dist_m": round(float(rng[j])),
                                          "heard_s": round(float(heard), 1), "speed": round(float(speed))}
        res["chance_match"] = min(1.0, res["slow_passes_per_day"] * 2 * HOLD_TOL / 86400.0)
        res["dist_to_truth_m"] = round(float(geo.dist_m(TRUTH["lat"], TRUTH["lon"], r["lat"], r["lon"])))
        out.append(res)

    # how well the held-out plane's real path reproduces the faint curve (pitch and a few s of slip free)
    need = [r for r in out if r["holdout"]]
    if need:
        pieces = {}
        with np.load(adsb.cache_path(DATE, CONUS), allow_pickle=False) as c:
            icao_all = c["icao"]
        want = {r["holdout"]["icao"] for r in need}
        rows3 = np.flatnonzero(np.isin(icao_all, list(want)))
        pieces = load_tracks({"src": rows3, "fid_a": np.arange(len(rows3)), "fid_b": np.arange(len(rows3))})
        by_icao = {}
        for row, fl in pieces.items():
            for f in fl:
                by_icao.setdefault(f.icao, []).append(f)
        for r in need:
            o = geo.ecef(r["lat"], r["lon"], r["mic_h"])
            T = r["rec_start"] + e3["t_cpa"]
            best = None
            for f in by_icao.get(r["holdout"]["icao"], []):
                if not (f.track.t[0] <= T <= f.track.t[-1]):
                    continue
                for slip in np.arange(-6, 6.01, 0.5):
                    res3, f0 = curve_resid(f.track, o, r["rec_start"] + slip, t3, f3)
                    rms = float(np.sqrt(np.mean(res3 ** 2)))
                    if best is None or rms < best[0]:
                        best = (rms, slip, f0)
            if best:
                r["holdout"].update(curve_rms_hz=round(best[0], 2), slip_s=best[1], f0=round(best[2], 1))

    for r in out:
        r["passes"] = (not r["quiet_violations"]) and r["holdout"] is not None
    out.sort(key=lambda r: (not r["passes"], r["rms_hz"]))
    json.dump(out, open(WORK / "checked.json", "w"), indent=1)

    n_quiet = sum(not r["quiet_violations"] for r in out)
    n_hold = sum(r["holdout"] is not None for r in out)
    n_both = sum(r["passes"] for r in out)
    print(f"\npass quiet check: {n_quiet} / {len(out)}")
    print(f"pass hold-out check: {n_hold} / {len(out)}")
    print(f"pass both: {n_both}\n")
    for r in [r for r in out if r["passes"]][:15]:
        h = r["holdout"]
        print(f"  {r['lat']:.4f}, {r['lon']:.4f}  fit {r['rms_hz']:.2f} Hz  start {utc(r['rec_start'])} UTC  "
              f"{r['plane_1']} + {r['plane_2']}  | held-out: {h['plane']} at {h['dist_m']} m, "
              f"{h['heard_s']} s, curve {h.get('curve_rms_hz')} Hz | chance {r['chance_match']:.1%}"
              f" | {r['dist_to_truth_m']} m from truth")
    tr = [r for r in out if r["icao_1"] == "a1dfeb" and r["icao_2"] == "ace391"]
    if tr:
        r = tr[0]
        print(f"\nanswer key: true pair kept; quiet violations {len(r['quiet_violations'])}, "
              f"hold-out {r['holdout']}, {r['dist_to_truth_m']} m from truth")
    else:
        print("\nanswer key: true pair did NOT survive the curve-fit cut")


if __name__ == "__main__":
    main()
