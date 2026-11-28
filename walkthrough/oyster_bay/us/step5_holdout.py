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

Chance of a lucky confirmation (v2): measured. Every hold-out is checked again at 20 deliberately wrong
times (shifted 2-15 min) at every finalist, with the same trace; any confirmation there is luck. The rate
is (confirmations + 1) / (tries + 1). The timing-only chance (slow planes within 10 km within an hour of
the recording x 30 s) is still reported, and used for hold-outs that have no trace.

Verdict (fixed on the dev recordings before blind test 2):
  Each hold-out j gets a luck rate q_j: how often a random plane confirms it when it is moved to 20 wrong
  times, at every finalist ((confirmations + 1) / (tries + 1)). A confirmation is worth ln(1/q_j): a flat,
  boat-like trace that any distant plane can match is worth little, a real sweep or turn is worth a lot.
  A finalist's evidence is the sum over its confirmed hold-outs.
  located      exactly one finalist (of the top N_CHECK distinct pairs by audio that reproduce the traced
               curves) has the most evidence, and fewer than 0.5 of the other finalists are expected to
               reach it by luck (every subset of hold-outs, exactly)
  ambiguous    several finalists tie, or luck could reach the best evidence
  not located  no finalist confirms a hold-out (or, with no hold-outs, the audio's #1 leads #2 by less
               than 10 %)

Known start (config "start_utc"): the rule above is unchanged. Step 4 already holds every candidate's clock
within CLOCK_TOL of the given start; a hypothesis further off (a ranking made without the start) is dropped
here, and each candidate's clock minus the given start is reported.
"""

import numpy as np
from scipy.spatial import cKDTree

from common import (
    CLOCK,
    F_REL,
    HOLD_R,
    HOLD_TOL,
    HOLD_V,
    HOLDOUTS,
    N_CHECK,
    QUIET_R,
    REC,
    REC_LEN,
    WORK,
    C,
    afg_tracks,
    grade,
    load_cache,
    read_json,
    read_trace,
    resample,
    truth,
    write_json,
)

from afg.geo import geodetic_to_ecef
from afg.physics import doppler_from_track
from afg.tracks import Flights, Resampled
from flyloc import geo

CURVE_HALF = 60.0                       # s of trace either side of the hold-out compared with the model
SHIFTS = np.random.default_rng(7).uniform(120, 900, 20) * np.random.default_rng(8).choice([-1, 1], 20)


def curve_ok(R, owner, row, te, r, h):
    """Does this plane's real curve at candidate r run along hold-out h's traced ridge?"""
    obs = geodetic_to_ecef(r["lat"], r["lon"], r["elev"] + 2.0)
    best = (np.inf, 0.0)
    for f in [f for f, (rw, a, b) in owner.items() if rw == row and a - 30 <= te <= b + 30]:
        a, b = R.flight_slice(f, te - CURVE_HALF - 90, te + CURVE_HALF + 90)
        if b - a >= 10:
            t_rx, ratio, _ = doppler_from_track(R.t[a:b], R.ecef[a:b], R.vel[a:b], obs, 1.0, C)
            best = min(best, curve_fits(t_rx, ratio, r["rec_start_utc"], h))
    return best[0] <= max(4 * h["rms"], h["rms"] + 1.0)


def load_holdouts():
    out = []
    for h in HOLDOUTS:
        d = {"t": float(h["t"]), "trace": None}
        if h.get("fit"):
            e = read_json(REC / h["fit"])
            t, f = read_trace(REC / e["trace_csv"]).T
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
    ranked = [r for r in read_json(WORK / "ranked.json") if r["trace_check"]["consistent"] is not False]
    if CLOCK is not None:                              # known start: no candidate may be on another clock
        n_all = len(ranked)
        ranked = [r for r in ranked if abs(r["rec_start_utc"] - CLOCK[0]) <= CLOCK[1] + 1e-6]
        print(f"known start {np.datetime64(int(round(CLOCK[0] * 1000)), 'ms')} UTC: {n_all - len(ranked)} of {n_all} "
              f"hypotheses dropped for a clock more than {CLOCK[1]:.1f} s from it")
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
    null = []                                          # (i, j, shift q, row, utc, range) at deliberately wrong times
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
                    if h["trace"] is not None:                 # luck check: the same hold-out at wrong times
                        for q, sh in enumerate(SHIFTS):
                            if abs(heard - h["t"] - sh) <= HOLD_TOL:
                                null.append((i, j, q, int(S["src"][S["fid"][s_]]), float(S["t"][s_]), float(rng[k])))
        r["holdout_chance_each"] = min(1.0, n_hour / (REC_LEN + 7200.0) * 2 * HOLD_TOL)

    # pass 2: does the timed plane's real curve run along the hold-out's ridge?
    win = {}
    for row, te in [(x[2], x[3]) for x in timing] + [(x[3], x[4]) for x in null]:
        a, b = win.get(row, (np.inf, -np.inf))
        win[row] = (min(a, te - 400), max(b, te + 400))
    conf, null_conf = {}, set()
    if win:
        owner = afg_tracks(z, cls, win, WORK / "tracks_holdout.npz")
        fl = Flights(WORK / "tracks_holdout.npz")
        R = Resampled(fl, dt=1.0)
        for i, j, row, te, rng in timing:
            r, h = hyps[i], hol[j]
            label = f"{z['reg'][row] or z['icao'][row]} {z['type'][row]}"
            if h["trace"] is None:
                conf.setdefault((i, j), []).append((label, rng, None, True, row, te))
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
            conf.setdefault((i, j), []).append((label, rng, best[0], ok, row, te))
        for i, j, q, row, te, _rng in null:
            r, h = hyps[i], hol[j]
            hs = dict(h, trace=(h["trace"][0] + SHIFTS[q], h["trace"][1]))
            if curve_ok(R, owner, row, te, r, hs):
                null_conf.add((i, j, q))

    print(f"hold-outs at {[round(h['t'], 1) for h in hol]} s ({sum(h['trace'] is not None for h in hol)} with traces); "
          f"a match needs a plane heard within +-{HOLD_TOL:.0f} s, within {HOLD_R / 1000:.0f} km, whose curve fits:")
    nh = len(hol)
    cmat = np.zeros((len(hyps), nh), bool)             # confirmed hold-outs per finalist
    notes_all = []
    for i, r in enumerate(hyps):
        notes, r["holdout_hits"] = [], []
        for j in range(nh):
            c = conf.get((i, j), [])
            good = [x for x in c if x[3]]
            if good:
                cmat[i, j] = True
                x = min(good, key=lambda x: x[2] if x[2] is not None else 0)
                r["holdout_hits"].append({"holdout": j, "plane": x[0], "icao": str(z["icao"][x[4]]), "utc": x[5],
                                          "dist_m": x[1], "rms_hz": x[2]})
                fit_note = f" {x[2]:.2f} Hz" if x[2] is not None else " timing"
                notes.append(f"H{j + 1} {x[0]} {x[1] / 1000:.1f} km{fit_note}")
            elif c:
                x = min(c, key=lambda x: x[2] if x[2] is not None else 0)
                notes.append(f"H{j + 1} {x[0]} curve off {x[2]:.1f} Hz" if x[2] is not None and np.isfinite(x[2])
                             else f"H{j + 1} {x[0]} no track")
        notes_all.append(notes)

    # luck per hold-out, measured at wrong times; untraced hold-outs fall back to the timing chance
    per = len(hyps) * len(SHIFTS)
    q = np.array([(sum(1 for (i, jj, k) in null_conf if jj == j) + 1) / (per + 1) if h["trace"] is not None
                  else float(np.mean([r["holdout_chance_each"] for r in hyps])) for j, h in enumerate(hol)])
    w = np.log(1.0 / np.clip(q, 1e-9, 1.0))            # evidence of one confirmation: how rare it is by luck
    ev = cmat.astype(float) @ w if nh else np.zeros(len(hyps))
    print(f"luck check: each hold-out repeated at {len(SHIFTS)} wrong times at all {len(hyps)} finalists; "
          f"chance a random plane confirms it: " + ", ".join(f"H{j + 1} {q[j]:.4f}" for j in range(nh)))
    for i, r in enumerate(hyps):
        r["holdout_confirmed"], r["holdout_evidence"] = int(cmat[i].sum()), float(ev[i])
        note_txt = f" ({'; '.join(notes_all[i])})" if notes_all[i] else ""
        print(f"  {i + 1:2d}. {r['flight1']} + {r['flight2']}  score {r['total']:.2f}: "
              f"{int(cmat[i].sum())}/{nh} confirmed, evidence {ev[i]:.1f}{note_txt}")

    margin = (hyps[0]["total"] - hyps[1]["total"]) / hyps[0]["total"] if len(hyps) > 1 else 1.0
    best_e = float(ev.max()) if nh else 0.0
    fin = [i for i in range(len(hyps)) if nh and ev[i] >= best_e - 1e-9 and best_e > 0]
    # chance that luck alone gives one other finalist at least best_e: every subset of hold-outs, exactly
    p_null = 0.0
    if nh and best_e > 0:
        for mask in range(1, 2 ** nh):
            sel = np.array([(mask >> j) & 1 for j in range(nh)], bool)
            if w[sel].sum() >= best_e - 1e-9:
                p_null += float(np.prod(np.where(sel, q, 1 - q)))
    others = (len(hyps) - 1) * p_null
    if not hol:
        verdict = "located (audio only)" if margin >= 0.10 else "not located: no hold-out and audio margin < 10 %"
        fin = [0] if margin >= 0.10 else []
    elif best_e == 0:
        verdict = "not located: no candidate confirms a hold-out"
    elif len(fin) == 1 and others < 0.5:
        verdict = "located"
    elif len(fin) == 1:
        verdict = f"ambiguous: the evidence could be luck ({others:.2f} other finalists expected to reach it)"
    else:
        verdict = f"ambiguous: {len(fin)} candidates have the same hold-out evidence"
    print(f"\naudio margin #1 over #2: {margin * 100:.1f} %; best hold-out evidence {best_e:.1f}; other finalists "
          f"expected to reach it by luck: {others:.3f}")
    print(f"VERDICT: {verdict}")
    for i in fin:
        r = hyps[i]
        print(f"  finalist (audio #{i + 1}): {r['lat']:.5f}, {r['lon']:.5f}, recording start "
              f"{np.datetime64(int(round(r['rec_start_utc'])), 's')} UTC, {r['flight1']} + {r['flight2']}")
    if CLOCK is not None:
        for i, r in enumerate(hyps):
            r["clock_minus_given_s"] = float(r["rec_start_utc"] - CLOCK[0])
            print(f"  clock (audio #{i + 1}): {r['clock_minus_given_s']:+.2f} s from the given start")
    write_json(WORK / "holdout.json",
               {"verdict": verdict, "margin": margin, "expected_chance_others": others, "finalists": fin,
                "luck": {"shifts": len(SHIFTS), "per_holdout": q.tolist(), "evidence_weight": w.tolist()},
                "candidates": hyps}, indent=1, default=float)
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
