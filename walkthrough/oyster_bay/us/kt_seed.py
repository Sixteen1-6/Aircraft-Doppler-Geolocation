"""v3.2 mode K, seeds (PLAN_v3.2 §1.2 step 1, PR-5b): where each fly-over, heard at a known time, puts the microphone.

A known start (tau <= 15 s) removes the clock, so one fly-over is a search on its own: the picker's "needs two" stop
does not apply. Every usable fit (kt_fits.load_fits: the picker's kept fits and every other traced, falling
detection K admits) seeds its own search, and each searched clock window (the given start, and alternatives whose
tolerance selects K) is searched apart.

For one seed and one window (start, tau), in step 2's style (its prefilter, terrain and pick tests, reused):
  - the candidate ADS-B pieces: propeller/unknown samples whose ground speed is in the fit's v window, whose nominal
    slant gs^2 / k fits its d window, whose height above the ground is more than 30 m and below d_max, and that are
    heard (emission time + d / c) within the window's clock test, step 2's: start + t_rec +- (tau + t_tol +
    CLOCK_SLACK), any slant in the d window;
  - per piece, the sample heard nearest start + t_rec, moved along its track to the time it would be heard exactly
    then: the plane at closest approach;
  - at closest approach the microphone is abeam the plane, so it lies in two patches, left and right of the track, at
    the horizontal offset sqrt(d^2 - h_agl^2) for every d the fit allows at the plane's own speed (step 2's strip
    windows: max(gs^2 / k_max, d_min) .. min(gs^2 / k_min, d_max), across at most R_MAX), and along the track within
    +-gs (tau + 3 sigma_t) of the plane (the start's tolerance plus the fit's 3 sigma closest-approach time);
  - each patch is laid with spots at most NODE_STEP apart (step 4's grid step) along and across, edges included;
  - with a region in inputs.json, spots outside it are dropped (counted).
This is analytic placement (afg's run_search corridors exceed its node limit at CONUS scale: PLAN_v3.2 §1.2).

Output (the K folder, WALK_DATA/us/NAME/K-<hash>/): seeds_k.json (fits, dropped rows, hold-out groups, counts per
seed and window) and patches_k.npz (every spot: its seed, window, patch, cache row, plane time at closest approach,
lat/lon, slant). kt_score.py scores them. Mode K only (common.RUN, an inputs.json with tol_s <= 15 s).
"""
import time

import numpy as np
import step2_pairs

from common import (
    CFG,
    K_GROUP_GAP,
    K_NSIG_T,
    NAME,
    NODE_STEP,
    PAIR_CLASSES,
    R_MAX,
    REC,
    REPO,
    RUN,
    WINDOWS,
    WORK,
    load_cache,
    resample,
    write_json,
)

from flyloc import geo

from kt_fits import group_holdouts, load_fits
from modes import describe, heard_in_windows

PICK_WORK = REPO / "work"                        # the picker's folder: NAME.candidates.json and each box's fit/trace


def searched_windows(run):
    """The run's searched windows (the order of common.WINDOWS), as dicts with their labels."""
    return [w for w in run["windows"] if w.get("searched", True)]


def three_sigma_t(e, fit):
    """K_NSIG_T x the fit's sigma of its closest-approach time; afg search_constraints' own fallback, t_tol, when the
    fit has no finite sigma."""
    s = (fit.get("sigma") or {}).get("t_cpa_rx")
    return K_NSIG_T * float(s) if isinstance(s, (int, float)) and np.isfinite(s) else float(e["t_tol"])


def nearest_heard(S, idx, th, t_heard):
    """Per piece among the samples idx (heard at th), the one heard nearest t_heard: (sample indices, t_heard - its
    heard time)."""
    if idx.size == 0:
        return idx, np.zeros(0)
    fid = S["fid"][idx]
    o = np.lexsort((np.abs(th - t_heard), fid))
    first = np.r_[True, fid[o][1:] != fid[o][:-1]]
    j = o[first]
    return idx[j], t_heard - th[j]


def seed_patches(S, hagl, idx, th, e, sig3, start, tau, region=None):
    """One seed's patches in one clock window. S: common.resample's samples; hagl: their heights above the ground
    (step2_pairs.heights_above_ground); idx, th: step2_pairs.pick's samples for the fit's constraints e and when each
    would be heard; sig3: 3 sigma of the fit's closest-approach time (three_sigma_t); (start, tau): the window.
    Returns (patches, spots, counts): patches a dict of arrays per patch (piece, side +1 left / -1 right of the track,
    the plane at closest approach: lat, lon, t_c, gs, trk, hagl; across r_lo, r_hi, r_nom; along half), spots a dict
    of arrays per spot (patch, lat, lon, t_cpa: the plane's time abeam that spot, d: its slant, along, across)."""
    t_heard = start + e["t_rec"]
    m = heard_in_windows(S["t"][idx], e, [(start, tau)])
    pieces = int(np.unique(S["fid"][idx[m]]).size)
    j, dt = nearest_heard(S, idx[m], th[m], t_heard)
    gs, trk, h = S["gs"][j], S["trk"][j], hagl[j]
    ue, un = np.sin(trk), np.cos(trk)
    lat_c, lon_c = geo.offset(S["lat"][j], S["lon"][j], gs * dt * ue, gs * dt * un)
    t_c = S["t"][j] + dt
    dlo = np.maximum(gs ** 2 / e["k_max"], e["d_min"])          # step 2's strip windows (abeam_spots' r_range)
    dhi = np.minimum(gs ** 2 / e["k_min"], e["d_max"])
    ok = (dhi >= dlo) & (dhi > h)
    rlo = np.sqrt(np.maximum(dlo ** 2 - h ** 2, 0.0))
    rhi = np.minimum(np.sqrt(np.maximum(dhi ** 2 - h ** 2, 0.0)), R_MAX)
    ok &= rhi >= rlo
    dnom = np.clip(gs ** 2 / (0.5 * (e["k_min"] + e["k_max"])), dlo, dhi)
    rnom = np.clip(np.sqrt(np.maximum(dnom ** 2 - h ** 2, 0.0)), rlo, rhi)
    half = gs * (tau + sig3)
    P = {k: [] for k in ("fid", "side", "lat", "lon", "t_c", "gs", "trk", "hagl", "r_lo", "r_hi", "r_nom", "half")}
    Q = {k: [] for k in ("patch", "lat", "lon", "t_cpa", "d", "along", "across")}
    n_out = 0
    for i in np.flatnonzero(ok):
        a = np.linspace(-half[i], half[i], int(np.ceil(2 * half[i] / NODE_STEP)) + 1)
        r = np.linspace(rlo[i], rhi[i], int(np.ceil((rhi[i] - rlo[i]) / NODE_STEP)) + 1)
        A, Rr = (x.ravel() for x in np.meshgrid(a, r))
        for side in (1.0, -1.0):                 # left of the track is (-cos trk, sin trk) east/north
            de = A * ue[i] - side * Rr * un[i]
            dn = A * un[i] + side * Rr * ue[i]
            la, lo = geo.offset(np.full(A.size, lat_c[i]), np.full(A.size, lon_c[i]), de, dn)
            keep = np.ones(A.size, bool)
            if region is not None:
                keep = (la >= region[0]) & (la <= region[2]) & (lo >= region[1]) & (lo <= region[3])
                n_out += int((~keep).sum())
            if not keep.any():
                continue
            k = len(P["fid"])
            for key, val in (("fid", S["fid"][j[i]]), ("side", side), ("lat", lat_c[i]), ("lon", lon_c[i]),
                             ("t_c", t_c[i]), ("gs", gs[i]), ("trk", trk[i]), ("hagl", h[i]), ("r_lo", rlo[i]),
                             ("r_hi", rhi[i]), ("r_nom", rnom[i]), ("half", half[i])):
                P[key].append(val)
            Q["patch"].append(np.full(keep.sum(), k))
            Q["lat"].append(la[keep])
            Q["lon"].append(lo[keep])
            Q["t_cpa"].append(t_c[i] + A[keep] / gs[i])
            Q["d"].append(np.hypot(Rr[keep], h[i]))
            Q["along"].append(A[keep])
            Q["across"].append(side * Rr[keep])
    P = {k: np.asarray(v, np.int64 if k == "fid" else float) for k, v in P.items()}
    Q = {k: (np.concatenate(v) if v else np.zeros(0)).astype(np.int64 if k == "patch" else float)
         for k, v in Q.items()}
    counts = {"pieces": pieces, "planes": int(ok.sum()), "patches": len(P["fid"]), "spots": len(Q["lat"]),
              "spots_outside_region": n_out}
    return P, Q, counts


def main():
    if RUN is None or RUN["mode"] != "K":
        raise SystemExit("kt_seed.py is mode K's: set INPUTS to an inputs.json with tol_s <= 15 s (INPUTS_MODE=K "
                         "when it also selects C)")
    wins = searched_windows(RUN)
    region = RUN["inputs"].get("region")
    fits, dropped = load_fits(CFG, REC, PICK_WORK, NAME)
    print(f"mode K: {len(fits)} usable fly-over fit(s) "
          f"({sum(f['source'] == 'kept' for f in fits)} kept by the picker, "
          f"{sum(f['source'] == 'admitted' for f in fits)} admitted by K's rule), {len(dropped)} detection(s) not "
          f"used; {len(wins)} clock window(s): " + ", ".join(f"{w['label']} +- {w['tol']:g} s" for w in wins))
    for f in fits:
        fi = f["fit"]
        print(f"  {f['name']} ({f['source']}): heard closest {fi['t_cpa_rx']:.1f} s, {fi['v']:.0f} m/s, "
              f"{fi['d']:.0f} m, residual {fi['rms_hz'] / fi['f0'] * 100:.2f} %, "
              f"n_eff {fi.get('n_eff', float('nan')):.1f}")
    for d in dropped:
        print(f"  {d['tag']}: not used ({', '.join(d['why'])})")
    groups = group_holdouts(fits)
    print(f"hold-out groups (heard within {K_GROUP_GAP:g} s of each other: one test): "
          + "; ".join("+".join(fits[i]["name"] for i in g) for g in groups))
    out = {"run": describe(RUN), "region": region,
           "fits": fits, "dropped": dropped,
           "groups": [[fits[i]["name"] for i in g] for g in groups], "seeds": []}
    arrays = {k: [] for k in ("seed", "win", "patch", "row", "fid", "side", "lat", "lon", "t_cpa", "d", "along",
                              "across", "plane_lat", "plane_lon")}
    if fits:
        t0 = time.time()
        z, cls = load_cache()
        S = resample(z, cls, PAIR_CLASSES)
        del z, cls
        print(f"{len(S['src'])} propeller/unknown flight pieces, {len(S['t'])} samples at 4 s "
              f"({time.time() - t0:.0f} s)")
        need = np.zeros(S["t"].shape, bool)
        for f in fits:                           # one fit at a time: a day of samples x every fit would not fit
            need |= step2_pairs.needs_terrain(S, step2_pairs.prefilter(S, f["constraints"]))
        hagl, n_ter, n_tiles, dt = step2_pairs.heights_above_ground(S, need)
        print(f"terrain under {n_ter} samples ({n_tiles} tiles, {dt:.0f} s)")
        n_patch = 0
        for s, f in enumerate(fits):
            e = f["constraints"]
            idx, th = step2_pairs.pick(S, e, hagl, step2_pairs.prefilter(S, e))
            sig3 = three_sigma_t(e, f["fit"])
            for w, ((start, tau), lab) in enumerate(zip(WINDOWS, wins)):
                t1 = time.time()
                P, Q, cnt = seed_patches(S, hagl, idx, th, e, sig3, start, tau, region)
                n = len(Q["lat"])
                arrays["seed"].append(np.full(n, s))
                arrays["win"].append(np.full(n, w))
                arrays["patch"].append(Q["patch"] + n_patch)
                arrays["fid"].append(P["fid"][Q["patch"]] if n else np.zeros(0, np.int64))
                arrays["row"].append(S["src"][P["fid"][Q["patch"]]] if n else np.zeros(0, np.int64))
                arrays["side"].append(P["side"][Q["patch"]] if n else np.zeros(0))
                arrays["plane_lat"].append(P["lat"][Q["patch"]] if n else np.zeros(0))
                arrays["plane_lon"].append(P["lon"][Q["patch"]] if n else np.zeros(0))
                for k in ("lat", "lon", "t_cpa", "d", "along", "across"):
                    arrays[k].append(Q[k])
                n_patch += cnt["patches"]
                cnt.update(seed=f["name"], window=lab["label"], half_along_m=[float(P["half"].min()),
                           float(P["half"].max())] if cnt["patches"] else None, sigma3_t_s=sig3,
                           seconds=round(time.time() - t1, 1))
                out["seeds"].append(cnt)
                print(f"seed {f['name']}, window {lab['label']}: {cnt['pieces']} pieces airborne at the heard time, "
                      f"{cnt['planes']} within the fit's windows, {cnt['patches']} patches, {cnt['spots']} spots"
                      + (f" ({cnt['spots_outside_region']} spots outside the region dropped)" if region else ""))
    else:
        print("no usable fly-over: nothing to seed")
    A = {k: np.concatenate(v) if v else np.zeros(0) for k, v in arrays.items()}
    for k in ("seed", "win", "patch", "row", "fid"):
        A[k] = A[k].astype(np.int64)
    np.savez(WORK / "patches_k.npz", **A)
    out["spots"] = len(A["lat"])
    write_json(WORK / "seeds_k.json", out, indent=1, default=float)
    print(f"{len(A['lat'])} spots in all; wrote {WORK / 'seeds_k.json'} and {WORK / 'patches_k.npz'}")


if __name__ == "__main__":
    main()
