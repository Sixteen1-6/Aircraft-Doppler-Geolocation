"""Step 5: the hold-out check and the verdict.

Fly-overs the search never saw (config holdouts) are a fair test of a candidate. At the right spot, on
the clock that candidate found, a real propeller plane or helicopter is heard closest within +-15 s of
each of them, within 10 km, and (v2) the curve its real ADS-B path makes at that spot runs along the
hold-out's traced ridge:
  robust rms(traced pitch - s * f0 * ratio(t + delta)) <= max(4 x fit rms, fit rms + 1 Hz)
with the pitch scale s in 1 +- 8 % and the clock shift delta in +-5 s, over +-60 s of the hold-out, on at
least half of its traced points. That is afg's trace-check rule. A plane that is merely nearby at the
right moment does not trace the same curve, so luck rarely passes. A hold-out without a trace (older
configs) falls back to timing only.

Chance of a lucky timing match at a spot: (slow planes passing within 10 km within an hour either side
of the recording) / (recording length + 2 h) x 30 s. v1 used the whole day's average, which made a
busy afternoon look quiet (blind test 1).

Verdict (fixed on the dev recordings before blind test 2):
  located      exactly one of the checked candidates (the top N_CHECK distinct pairs by audio that
               reproduce the traced curves) has the most confirmed hold-outs (at least one), and fewer
               than 0.5 of the others are expected to reach that many by chance (timing chance, an
               upper bound once curves must also match)
  ambiguous    several candidates tie, or a lone match is within chance; all finalists are listed
  not located  no candidate confirms a hold-out (or, with no hold-outs, the audio's #1 leads #2 by
               less than 10 %)
"""
import json
from math import comb

import numpy as np
from scipy.spatial import cKDTree

from common import (C, F_REL, HOLD_R, HOLD_TOL, HOLD_V, HOLDOUTS, N_CHECK, QUIET_R, REC, REC_LEN, WORK,
                    afg_tracks, grade, load_cache, resample, truth)

from afg.geo import geodetic_to_ecef
from afg.physics import doppler_from_track
from afg.tracks import Flights, Resampled
from flyloc import geo

CURVE_HALF = 60.0                       # s of trace either side of the hold-out compared with the model


def load_holdouts():
    out = []
    for h in HOLDOUTS:
        d = {"t": float(h["t"]), "trace": None}
        if h.get("fit"):
            e = json.load(open(REC / h["fit"]))
            rows = [ln.split(",")[:2] for ln in open(REC / e["trace_csv"]) if ln[:1] not in "#t" and ln.strip()]
            t, f = np.array(rows, float).T
            sel = np.abs(t - d["t"]) <= CURVE_HALF
            d.update(trace=(t[sel], f[sel]), f0=float(e["fit"]["f0"]), rms=float(e["fit"]["rms_hz"]))
        out.append(d)
    return out


def curve_fits(t_rx, ratio, rec0, h):
    """Best (robust rms, coverage) of the model pitch along the hold-out's traced points."""
    tt, ff = h["trace"]
    best = (np.inf, 0.0)
    scales = 1 + np.linspace(-F_REL, F_REL, 33)
    for delta in np.arange(-5.0, 5.01, 0.5):
        r = np.interp(tt + rec0 + delta, t_rx, ratio, left=np.nan, right=np.nan)
        ok = np.isfinite(r)
        cov = ok.mean() if ok.size else 0.0
        if cov < 0.5:
            continue
        res = ff[ok][None, :] - scales[:, None] * h["f0"] * r[ok][None, :]
        rob = 1.4826 * np.median(np.abs(res), axis=1)
        j = int(np.argmin(rob))
        if rob[j] < best[0]:
            best = (float(rob[j]), float(cov))
    return best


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
        print("VERDICT: not located: no candidate reproduces the traced curves")
        return
    hol = load_holdouts()
    z, cls = load_cache()
    S = resample(z, cls, tuple(QUIET_R))
    X = geo.ecef(S["lat"], S["lon"], S["h"])
    tree = cKDTree(X)

    # pass 1: timing matches, and traffic near each spot around the recording
    timing = []                                        # (candidate i, hold-out j, cache row, utc heard, range m)
    for i, r in enumerate(hyps):
        o = geo.ecef(r["lat"], r["lon"], r["elev"] - 30.0 + 2.0)
        idx = np.asarray(tree.query_ball_point(o, HOLD_R), np.int64)
        n_hour = 0
        if idx.size:
            rng = np.linalg.norm(X[idx] - o, axis=1)
            fid = S["fid"][idx]
            order = np.lexsort((rng, fid))
            for k in order[np.concatenate([[True], np.diff(fid[order]) != 0])]:     # closest sample per piece
                s_ = idx[k]
                if not HOLD_V[0] <= S["gs"][s_] <= HOLD_V[1]:
                    continue
                heard = S["t"][s_] + rng[k] / C - r["rec_start_utc"]
                if -3600 <= heard <= REC_LEN + 3600:
                    n_hour += 1
                for j, h in enumerate(hol):
                    if abs(heard - h["t"]) <= HOLD_TOL:
                        timing.append((i, j, int(S["src"][S["fid"][s_]]), float(S["t"][s_]), float(rng[k])))
        r["holdout_chance_each"] = min(1.0, n_hour / (REC_LEN + 7200.0) * 2 * HOLD_TOL)

    # pass 2: does the timed plane's real curve run along the hold-out's ridge?
    win = {}
    for i, j, row, te, _ in timing:
        a, b = win.get(row, (np.inf, -np.inf))
        win[row] = (min(a, te - 400), max(b, te + 400))
    conf = {}
    if win:
        owner = afg_tracks(z, cls, win, WORK / "tracks_holdout.npz")
        fl = Flights(WORK / "tracks_holdout.npz")
        R = Resampled(fl, dt=1.0)
        for i, j, row, te, rng in timing:
            r, h = hyps[i], hol[j]
            label = f"{z['reg'][row] or z['icao'][row]} {z['type'][row]}"
            if h["trace"] is None:
                conf.setdefault((i, j), []).append((label, rng, None, True))
                continue
            fids = [f for f, (rw, a, b) in owner.items() if rw == row and a - 30 <= te <= b + 30]
            obs = geodetic_to_ecef(r["lat"], r["lon"], r["elev"] + 2.0)
            best = (np.inf, 0.0)
            for f in fids:
                a, b = R.flight_slice(f, te - CURVE_HALF - 90, te + CURVE_HALF + 90)
                if b - a < 10:
                    continue
                t_rx, ratio, _ = doppler_from_track(R.t[a:b], R.ecef[a:b], R.vel[a:b], obs, 1.0, C)
                fit = curve_fits(t_rx, ratio, r["rec_start_utc"], h)
                best = min(best, fit)
            ok = best[0] <= max(4 * h["rms"], h["rms"] + 1.0)
            conf.setdefault((i, j), []).append((label, rng, best[0], ok))

    print(f"hold-outs at {[round(h['t'], 1) for h in hol]} s ({sum(h['trace'] is not None for h in hol)} with traces); "
          f"a match needs a plane heard within +-{HOLD_TOL:.0f} s, within {HOLD_R / 1000:.0f} km, whose curve fits:")
    for i, r in enumerate(hyps):
        got, notes = 0, []
        for j, h in enumerate(hol):
            c = conf.get((i, j), [])
            good = [x for x in c if x[3]]
            if good:
                got += 1
                x = min(good, key=lambda x: x[2] if x[2] is not None else 0)
                notes.append(f"H{j + 1} {x[0]} {x[1] / 1000:.1f} km" + (f" {x[2]:.2f} Hz" if x[2] is not None else " timing"))
            elif c:
                x = min(c, key=lambda x: x[2] if x[2] is not None else 0)
                notes.append(f"H{j + 1} {x[0]} curve off {x[2]:.1f} Hz" if x[2] is not None and np.isfinite(x[2])
                             else f"H{j + 1} {x[0]} no track")
        r["holdout_confirmed"] = got
        print(f"  {i + 1:2d}. {r['flight1']} + {r['flight2']}  score {r['total']:.2f}: {got}/{len(hol)} confirmed"
              f"{' (' + '; '.join(notes) + ')' if notes else ''} (timing chance each {r['holdout_chance_each']:.0%})")

    m = np.array([r["holdout_confirmed"] for r in hyps])
    margin = (hyps[0]["total"] - hyps[1]["total"]) / hyps[0]["total"] if len(hyps) > 1 else 1.0
    mx = int(m.max()) if m.size else 0
    fin = [i for i in range(len(hyps)) if m[i] == mx] if mx > 0 else []
    nh = len(hol)

    def p_atleast(p, n, k):
        return sum(comb(n, q) * p ** q * (1 - p) ** (n - q) for q in range(k, n + 1))
    others = sum(p_atleast(r["holdout_chance_each"], nh, max(mx, 1)) for i, r in enumerate(hyps) if i not in fin[:1])
    if not hol:
        verdict = "located (audio only)" if margin >= 0.10 else "not located: no hold-out and audio margin < 10 %"
        fin = [0] if margin >= 0.10 else []
    elif mx == 0:
        verdict = "not located: no candidate confirms a hold-out"
    elif len(fin) == 1 and others < 0.5:
        verdict = "located"
    elif len(fin) == 1:
        verdict = f"ambiguous: the only match could be luck ({others:.2f} expected among the others by timing)"
    else:
        verdict = f"ambiguous: {len(fin)} candidates confirm {mx} hold-out(s)"
    print(f"\naudio margin #1 over #2: {margin * 100:.1f} %; others expected to reach {max(mx, 1)} by timing "
          f"chance: {others:.2f}")
    print(f"VERDICT: {verdict}")
    for i in fin:
        r = hyps[i]
        print(f"  finalist (audio #{i + 1}): {r['lat']:.5f}, {r['lon']:.5f}, recording start "
              f"{np.datetime64(int(round(r['rec_start_utc'])), 's')} UTC, {r['flight1']} + {r['flight2']}")
    json.dump({"verdict": verdict, "margin": margin, "expected_chance_others": others, "finalists": fin,
               "candidates": hyps}, open(WORK / "holdout.json", "w"), indent=1, default=float)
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
