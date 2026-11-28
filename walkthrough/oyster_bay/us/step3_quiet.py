"""Step 3: the quiet check. Outside the two measured fly-overs the recording hears no propeller
plane, so at the right spot no propeller plane (3 km) or helicopter (2.5 km) passed closer than
that while it was quiet. Jets are not counted: an airliner on approach roars but makes no
propeller tone (Oyster Bay itself is under the LaGuardia approach, with 22 jets inside 3.5 km).

Each pair fixes the recording clock (E1's plane is heard closest at E1's recording time), so
"while it was quiet" is a fixed UTC window per pair. With a known start (config "start_utc") the
clock is that start for every pair. Output: $WALK_DATA/us/pairs_quiet.npz.
"""
import time

import numpy as np
from scipy.spatial import cKDTree

from common import QUIET_R, START, WORK, C, Terrain, events, load_cache, quiet_intervals, resample

from flyloc import geo


def main():
    evs, _, _ = events()
    quiet = quiet_intervals(evs)
    print("quiet stretches (recording s):", [(round(a), round(b)) for a, b in quiet])
    P = dict(np.load(WORK / "pairs.npz"))
    n = len(P["lat"])
    t0 = time.time()
    z, cls = load_cache()
    S = resample(z, cls, tuple(QUIET_R))
    low = S["h"] < 7000.0                      # higher than this is never within 3 km of the ground
    for k in ("t", "lat", "lon", "h", "gs", "fid"):
        S[k] = S[k][low]
    X = geo.ecef(S["lat"], S["lon"], S["h"])
    tree = cKDTree(X)
    rcls = cls[S["src"]]
    print(f"{len(S['src'])} non-jet pieces, {len(X)} samples below 7 km ({time.time() - t0:.0f} s)")
    ter = Terrain()
    ter.prefetch(P["lat"], P["lon"])
    elev = ter.sample(P["lat"], P["lon"])
    mic = geo.ecef(P["lat"], P["lon"], elev - 30.0 + 2.0)          # sea level -> ellipsoid, plus microphone
    rec0 = P["t_a"] + P["d_a"] / C - evs[0]["t_rec"]               # UTC of recording t = 0, per pair
    if START is not None:                                          # known start: the same clock for every pair
        P["rec0_pair"] = rec0
        rec0 = np.full(n, START)
        print(f"clock: the given start {np.datetime64(int(round(START * 1000)), 'ms')} UTC for every pair")
    thr = np.array([QUIET_R[c] for c in rcls])
    viol = np.zeros(n, int)
    first = [""] * n
    for i, idx in enumerate(tree.query_ball_point(mic, max(QUIET_R.values()))):
        if not idx:
            continue
        idx = np.asarray(idx)
        src = S["src"][S["fid"][idx]]
        idx = idx[(src != P["row_a"][i]) & (src != P["row_b"][i])]     # the event planes themselves
        if idx.size == 0:
            continue
        r = np.linalg.norm(X[idx] - mic[i], axis=1)
        heard = S["t"][idx] + r / C - rec0[i]
        bad = (r <= thr[S["fid"][idx]]) & np.any([(heard >= a) & (heard <= b) for a, b in quiet], axis=0)
        if bad.any():
            j = idx[bad][np.argmin(r[bad])]
            viol[i] = np.unique(S["fid"][idx[bad]]).size
            row = S["src"][S["fid"][j]]
            first[i] = f"{z['reg'][row] or z['icao'][row]} {z['type'][row]} {rcls[S['fid'][j]]}"
    keep = viol == 0
    print(f"quiet check: {keep.sum()} of {n} pairs pass ({time.time() - t0:.0f} s)")
    P.update(elev=elev, rec0=rec0, quiet_violations=viol, first_violator=np.array(first))
    np.savez(WORK / "pairs_checked.npz", **P)
    np.savez(WORK / "pairs_quiet.npz", **{k: v[keep] for k, v in P.items()})


if __name__ == "__main__":
    main()
