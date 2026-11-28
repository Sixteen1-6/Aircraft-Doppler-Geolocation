"""Step 5: the hold-out check and the verdict.

Fly-overs the search never saw (config holdout_s) are a fair test of a candidate: at the right
spot, on the clock that candidate found, some real propeller plane or helicopter is heard closest
within +-15 s of each of them, within 10 km. A wrong spot that fitted the two search fly-overs by
coincidence has no reason to have one. Only timing is used: a faint pass gives its time well but
not its distance (at Oyster Bay a plane turning 8 km out read as a 750 m straight pass).

The chance that a random spot matches one hold-out is about
(slow passes per day within 10 km) x 30 s / 86,400 s.

Verdict (fixed before the first blind test):
  located      the audio's #1 matches at least one hold-out, and more of them than any other
               checked candidate (the top N_CHECK distinct pairs that reproduce the traced curves)
  ambiguous    #1 matches, but another candidate matches as many; or there are no hold-outs and
               #1 leads #2 by less than 10 % on the audio
  not located  #1 matches no hold-out
"""
import json

import numpy as np
from scipy.spatial import cKDTree

from common import (C, HOLD_R, HOLD_TOL, HOLD_V, HOLDOUT_S, N_CHECK, QUIET_R, WORK, grade, load_cache, resample,
                    truth)

from flyloc import geo


def main():
    ranked = [r for r in json.load(open(WORK / "ranked.json")) if r["trace_check"]["consistent"] is not False]
    hyps, seen = [], set()
    for r in ranked:                                   # best hypothesis per distinct pair
        key = (r["hex1"], r["hex2"])
        if key not in seen:
            seen.add(key)
            hyps.append(r)
    hyps = hyps[:N_CHECK]
    if not hyps:
        print("no candidate reproduces the traced curves: not located")
        return
    z, cls = load_cache()
    S = resample(z, cls, tuple(QUIET_R))
    X = geo.ecef(S["lat"], S["lon"], S["h"])
    tree = cKDTree(X)
    print(f"hold-outs at {[round(t, 1) for t in HOLDOUT_S]} s (+-{HOLD_TOL:.0f} s), any non-jet within "
          f"{HOLD_R / 1000:.0f} km:")
    expected = 0.0
    for i, r in enumerate(hyps):
        o = geo.ecef(r["lat"], r["lon"], r["elev"] - 30.0 + 2.0)
        idx = np.asarray(tree.query_ball_point(o, HOLD_R), np.int64)
        hits, n_day = [None] * len(HOLDOUT_S), 0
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
                for h, th in enumerate(HOLDOUT_S):
                    if abs(heard - th) <= HOLD_TOL and (hits[h] is None or rng[j] < hits[h]["dist_m"]):
                        row = S["src"][S["fid"][k]]
                        hits[h] = {"plane": f"{z['reg'][row] or z['icao'][row]} {z['type'][row]}",
                                   "dist_m": float(rng[j]), "heard_s": float(heard)}
        p1 = min(1.0, n_day * 2 * HOLD_TOL / 86400.0)
        r["holdout"], r["holdout_matches"], r["holdout_chance_each"] = hits, sum(h is not None for h in hits), p1
        expected += 1 - (1 - p1) ** len(HOLDOUT_S) if HOLDOUT_S else 0.0
        txt = "; ".join(f"{h['plane']} at {h['dist_m'] / 1000:.1f} km, heard {h['heard_s']:.0f} s" for h in hits if h)
        print(f"  {i + 1:2d}. {r['flight1']} + {r['flight2']}  score {r['total']:.2f}: "
              f"{r['holdout_matches']}/{len(HOLDOUT_S)} matched {('(' + txt + ')') if txt else ''} "
              f"(chance each {p1:.0%})")
    m = [r["holdout_matches"] for r in hyps]
    margin = (hyps[0]["total"] - hyps[1]["total"]) / hyps[0]["total"] if len(hyps) > 1 else 1.0
    if not HOLDOUT_S:
        verdict = "located (audio only)" if margin >= 0.10 else "ambiguous (no hold-out; audio margin < 10 %)"
    elif m[0] == 0:
        verdict = "not located: the audio's #1 matches no hold-out"
    elif all(m[0] > x for x in m[1:]):
        verdict = "located"
    else:
        verdict = f"ambiguous: {sum(x >= m[0] for x in m[1:])} other candidate(s) match as many hold-outs"
    best = hyps[0]
    print(f"\naudio margin #1 over #2: {margin * 100:.1f} %; candidates expected to match a hold-out by chance: "
          f"{expected:.2f}")
    print(f"VERDICT: {verdict}")
    print(f"answer: {best['lat']:.5f}, {best['lon']:.5f}, recording start "
          f"{np.datetime64(int(round(best['rec_start_utc'])), 's')} UTC")
    json.dump({"verdict": verdict, "margin": margin, "expected_chance": expected, "candidates": hyps},
              open(WORK / "holdout.json", "w"), indent=1, default=float)
    key = truth()
    if key is None:
        print("\nno answer key (blind): not graded")
        return
    print("\nanswer key (grading only):")
    for i, r in enumerate(hyps):
        tag = "TRUE PAIR" if [r["hex1"], r["hex2"]] == list(key.get("pair", [])) else ""
        print(f"  {i + 1:2d}. {grade(r['lat'], r['lon']) / 1000:8.2f} km from the answer  {tag}")


if __name__ == "__main__":
    main()
