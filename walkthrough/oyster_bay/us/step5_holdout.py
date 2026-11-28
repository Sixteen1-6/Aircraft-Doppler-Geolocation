"""Step 5: the hold-out check and the verdict.

Fly-overs the search never saw (config holdout_s) are a fair test of a candidate: at the right
spot, on the clock that candidate found, some real propeller plane or helicopter is heard closest
within +-15 s of each of them, within 10 km. A wrong spot that fitted the two search fly-overs by
coincidence has no reason to have one. Only timing is used: a faint pass gives its time well but
not its distance (at Oyster Bay a plane turning 8 km out read as a 750 m straight pass).

The chance that a random spot matches one hold-out is about
(slow passes per day within 10 km) x 30 s / 86,400 s.

Verdict (fixed on the Oyster Bay dev runs, before the first blind test):
  located      exactly one of the checked candidates (the top N_CHECK distinct pairs by audio that
               reproduce the traced curves) matches the most hold-outs (at least one), and fewer than
               0.5 of the other candidates are expected to match that many by chance
  ambiguous    several candidates match the most hold-outs, or a lone match is within chance;
               all finalists are listed
  not located  no candidate matches a hold-out (or, with no hold-outs, the audio's #1 leads #2 by
               less than 10 %)
The audio alone often cannot separate the finalists (Oyster Bay: 1 % between the truth and a pair
1,700 km away), so the hold-outs decide; the audio's order only picks the 15 finalists.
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
    m = np.array([r["holdout_matches"] for r in hyps])
    margin = (hyps[0]["total"] - hyps[1]["total"]) / hyps[0]["total"] if len(hyps) > 1 else 1.0
    mx = int(m.max()) if m.size else 0
    win = [i for i in range(len(hyps)) if m[i] == mx] if mx > 0 else []
    # chance that a candidate matches >= mx of the hold-outs by luck (binomial with its own rate)
    from math import comb
    def p_atleast(p, n, k):
        return sum(comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(k, n + 1))
    nh = len(HOLDOUT_S)
    others = sum(p_atleast(r["holdout_chance_each"], nh, max(mx, 1)) for i, r in enumerate(hyps) if i not in win[:1])
    if not HOLDOUT_S:
        verdict = "located (audio only)" if margin >= 0.10 else "not located: no hold-out and audio margin < 10 %"
        win = [0] if margin >= 0.10 else []
    elif mx == 0:
        verdict = "not located: no candidate matches a hold-out"
    elif len(win) == 1 and others < 0.5:
        verdict = "located"
    elif len(win) == 1:
        verdict = f"ambiguous: the only match could be luck ({others:.2f} chance matches expected among the others)"
    else:
        verdict = f"ambiguous: {len(win)} candidates match {mx} hold-out(s) ({others:.2f} expected by chance)"
    print(f"\naudio margin #1 over #2: {margin * 100:.1f} %; expected chance matches of >= {max(mx, 1)} "
          f"hold-out(s) among the other candidates: {others:.2f}")
    print(f"VERDICT: {verdict}")
    for i in win:
        r = hyps[i]
        print(f"  finalist (audio #{i + 1}): {r['lat']:.5f}, {r['lon']:.5f}, recording start "
              f"{np.datetime64(int(round(r['rec_start_utc'])), 's')} UTC, {r['flight1']} + {r['flight2']}")
    json.dump({"verdict": verdict, "margin": margin, "expected_chance_others": others, "finalists": win,
               "candidates": hyps},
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
