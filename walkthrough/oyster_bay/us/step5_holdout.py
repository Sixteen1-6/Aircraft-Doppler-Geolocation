"""Step 5: the hold-out check. The recording has a faint third fly-over at ~1,409 s that steps 2-4
never saw. At the right spot, on the clock the winner found, some real propeller plane or
helicopter must be heard closest within +-15 s of it, within 10 km. A wrong spot that fitted
fly-overs 1 and 2 by coincidence has no reason to have one. Only timing is used: a faint pass
gives its time well but not its distance (here a plane turning 8 km out, which a straight-line
fit reads as 750 m). That rule was set in an earlier session after seeing the answer key, so it
is a check, not part of the ranking.

The chance that a random spot passes is about (slow passes per day within 10 km) x 30 s / 86,400 s.
"""
import json

import numpy as np
from scipy.spatial import cKDTree

from common import (C, E3_T, HOLD_R, HOLD_TOL, HOLD_V, QUIET_R, TRUTH, WORK, Terrain, grade, load_cache,
                    resample)

from flyloc import geo

N_CHECK = 15


def main():
    ranked = [r for r in json.load(open(WORK / "ranked.json")) if r["trace_check"]["consistent"] is not False]
    hyps, seen = [], set()
    for r in ranked:                                   # best hypothesis per distinct pair
        key = (r["hex1"], r["hex2"])
        if key not in seen:
            seen.add(key)
            hyps.append(r)
    hyps = hyps[:N_CHECK]
    z, cls = load_cache()
    S = resample(z, cls, tuple(QUIET_R))
    X = geo.ecef(S["lat"], S["lon"], S["h"])
    tree = cKDTree(X)
    print(f"hold-out at {E3_T:.1f} s +-{HOLD_TOL:.0f} s, any non-jet within {HOLD_R / 1000:.0f} km:")
    for i, r in enumerate(hyps):
        o = geo.ecef(r["lat"], r["lon"], r["elev"] - 30.0 + 2.0)
        idx = np.asarray(tree.query_ball_point(o, HOLD_R), np.int64)
        hit, n_day = None, 0
        if idx.size:
            rng = np.linalg.norm(X[idx] - o, axis=1)
            fid = S["fid"][idx]
            order = np.lexsort((rng, fid))
            for j in order[np.concatenate([[True], np.diff(fid[order]) != 0])]:     # closest sample per piece
                k = idx[j]
                if not HOLD_V[0] <= S["gs"][k] <= HOLD_V[1]:
                    continue
                n_day += 1
                heard = S["t"][k] + rng[j] / C - r["rec_start_utc"]
                if abs(heard - E3_T) <= HOLD_TOL and (hit is None or rng[j] < hit[1]):
                    row = S["src"][S["fid"][k]]
                    hit = (f"{z['reg'][row] or z['icao'][row]} {z['type'][row]}", rng[j], heard)
        chance = min(1.0, n_day * 2 * HOLD_TOL / 86400.0)
        r["holdout"] = None if hit is None else {"plane": hit[0], "dist_m": float(hit[1]), "heard_s": float(hit[2])}
        r["holdout_chance"] = chance
        h = f"{hit[0]} at {hit[1] / 1000:.1f} km, heard {hit[2]:.0f} s" if hit else "nothing"
        print(f"  {i + 1:2d}. {r['flight1']} + {r['flight2']}  score {r['total']:.2f}: {h} (chance {chance:.0%})")
    json.dump(hyps, open(WORK / "holdout.json", "w"), indent=1, default=float)
    print("\nanswer key (grading only):")
    for i, r in enumerate(hyps):
        tag = "TRUE PAIR" if (r["hex1"], r["hex2"]) == TRUTH["pair"] else ""
        print(f"  {i + 1:2d}. {grade(r['lat'], r['lon']) / 1000:8.2f} km from the answer  {tag}")


if __name__ == "__main__":
    main()
