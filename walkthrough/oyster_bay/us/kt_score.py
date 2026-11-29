"""v3.2 mode K, scoring (PLAN_v3.2 §1.2 step 3, PR-5b): afg's own scorer on every patch kt_seed.py laid, one event.

Each seed (one fly-over fit) is its own search, scored with that one event and the given clock:
  1. afg's coarse pass (score_point, the spectrogram brightness under the curve the spot would hear from the plane's
     real ADS-B path) on every spot of every patch, with cfg["clock"] = (window start, tau + CLOCK_SLACK): a time
     shift that puts the start outside it is not allowed (4 processes, as step 4);
  2. the best K_TOP_PLANES planes of each window (step 4's TOP_PAIRS cut, per seed) go through afg's score_candidates
     with that one event (nev = 1) and clock=: the fine pass and the hill-climb to 25 m, both sides of a track kept;
  3. afg's trace_check: does the hypothesis' model curve reproduce the seed's traced points?
Every hypothesis whose curve reproduces the trace (trace_check consistent) and whose start lies inside its window
(tol + CLOCK_SLACK, step 5's rule per window) is a finalist: no top-25 cut (PLAN_v3.2 §1.2 step 3). The hold-out
evidence, the decoys and the verdict are PR-5c's; one curve alone is reproduced by many wrong planes (afg's
trace_check docstring), so a K finalist is a proposal, not a location.

Output: WORK (the K folder)/ranked_k.json: the run, per seed and window the counts and seconds, and every finalist
with its seed, window, plane, site, score, start and trace check. Mode K only.
"""
import os
import time
from multiprocessing import Pool

import numpy as np

from common import (
    CFG,
    CLOCK_SLACK,
    F_REL,
    K_TOP_PLANES,
    K_TRACK_PAD,
    KC_VERSION,
    RUN,
    SPEC,
    WINDOWS,
    WORK,
    C,
    Terrain,
    afg_tracks,
    load_cache,
    read_json,
    read_trace,
    write_json,
)

from afg import audio
from afg.geo import geodetic_to_ecef
from afg.scoring import CurveModel, effective_delta_max, make_cfg, score_candidates, score_point, trace_check
from afg.search import CAND_DTYPE
from afg.tracks import Flights, Resampled

from modes import describe

G = {}                                            # read-only state the worker processes inherit when they fork


def _coarse(chunk):
    """afg's coarse score of each spot in chunk, one event, the spot's window clock (G["cfgs"][G["cwin"][i]])."""
    model, spec, evs, cand = G["model"], G["spec"], G["evs"], G["cand"]
    out = np.full(len(chunk), -np.inf)
    for j, i in enumerate(chunk):
        cd = cand[i]
        obs = geodetic_to_ecef(cd["lat"], cd["lon"], cd["elev"] + 2.0)
        r = score_point(model, spec, evs, obs, [cd["fid1"]], [cd["t1_cpa"]], G["cfgs"][G["cwin"][i]])
        if r is not None:
            out[j] = r["total"]
    return out


def _fine(item):
    """afg's score_candidates on the spots of some planes of one window, one event, that window's clock."""
    fids, w = item
    sub = G["cand"][G["seed_mask"] & (G["cwin"] == w) & np.isin(G["cand"]["fid1"], fids)]
    ranked, _, _ = score_candidates(sub, G["R"], G["spec"], G["evs"], G["ter"], C, 2.0, len(fids), 4, 100.0, 1, None,
                                    (1, 2), "joint", 60.0, 4.0, F_REL, clock=G["clocks"][w])
    for r in ranked:
        r["win"] = int(w)
    return ranked


def afg_fids(owner, rows, t):
    """The afg track piece of each (cache row, time), as step 4 maps its pairs (-1 when no piece covers it)."""
    by_row = {}
    for f, (r, a, b) in owner.items():
        by_row.setdefault(r, []).append((f, a, b))
    return np.array([next((f for f, a, b in by_row.get(int(r), []) if a - 5 <= x <= b + 5), -1)
                     for r, x in zip(rows, t)], np.int64)


def top_planes(cs, fid, win, n):
    """The n best (window, plane) keys by their best coarse score (finite only), best first."""
    ok = np.isfinite(cs)
    best = {}
    for c, f, w in zip(cs[ok], fid[ok], win[ok]):
        k = (int(w), int(f))
        if c > best.get(k, -np.inf):
            best[k] = float(c)
    return sorted(best, key=lambda k: -best[k])[:n]


def in_clock(r, start, tau):
    """Step 5's clock rule for one window: the hypothesis' start within tau + CLOCK_SLACK of the window's."""
    return abs(r["rec_start_utc"] - start) <= tau + CLOCK_SLACK


def score_seed(s, fit, spots, wins, label):
    """One seed's search: returns (finalists, stats). s, fit: the seed (its index and kt_fits entry); spots: indices
    into G["cand"] of its spots; wins: the clock windows ((start, tau), ...: common.WINDOWS), label: their labels."""
    t0 = time.time()
    e = fit["constraints"]
    evs = [e]
    trace = tuple(read_trace(fit["trace_csv"]).T)
    dmax = effective_delta_max(evs, 4.0)
    clocks = [(start, tau + CLOCK_SLACK) for start, tau in wins]
    G.update(evs=evs, clocks=clocks,
             cfgs=[dict(make_cfg(False, 60.0, dmax, F_REL, (1, 2)), clock=ck) for ck in clocks])
    stats = {"seed": fit["name"], "spots": int(spots.size)}
    chunks = [c for c in np.array_split(spots, max(1, spots.size // 500)) if c.size] if spots.size else []
    cs = np.full(spots.size, -np.inf)
    if chunks:
        with Pool(4) as pool:
            cs = np.concatenate(pool.map(_coarse, chunks))
    cand = G["cand"]
    groups = []
    for w in range(len(clocks)):                 # each window's best K_TOP_PLANES planes, 4 processes per window
        m = G["cwin"][spots] == w
        fw = np.array([f for _, f in top_planes(cs[m], cand["fid1"][spots][m], G["cwin"][spots][m], K_TOP_PLANES)],
                      np.int64)
        groups += [(g, w) for g in np.array_split(fw, 4) if g.size]
    stats.update(coarse_scored=int(np.isfinite(cs).sum()), fine_planes=int(sum(g.size for g, _ in groups)))
    ranked = []
    if groups:
        sel = np.zeros(len(cand), bool)
        sel[spots] = True
        G["seed_mask"] = sel                     # this seed's spots only: each seed is its own search
        with Pool(min(4, len(groups))) as pool:
            ranked = sorted((r for part in pool.map(_fine, groups) for r in part), key=lambda r: -r["total"])
    trace_check(G["R"], ranked, evs, [trace], [fit["fit"]], C, 2.0, 60.0, F_REL)
    fin = []
    n_trace = n_clock = 0
    for r in ranked:
        start, tau = wins[r["win"]]
        ok_t = (r.get("trace_check") or {}).get("consistent") is True
        ok_c = in_clock(r, start, tau)
        n_trace += not ok_t
        n_clock += ok_t and not ok_c
        if ok_t and ok_c:
            r.update(seed=fit["name"], seed_index=int(s), window=label[r["win"]],
                     clock_offset_s=r["rec_start_utc"] - start)
            fin.append(r)
    stats.update(hypotheses=len(ranked), not_trace_consistent=n_trace, outside_clock=n_clock, finalists=len(fin),
                 seconds=round(time.time() - t0, 1))
    return fin, stats


def main():
    if RUN is None or RUN["mode"] != "K":
        raise SystemExit("kt_score.py is mode K's: set INPUTS to an inputs.json with tol_s <= 15 s")
    seeds = read_json(WORK / "seeds_k.json")
    P = dict(np.load(WORK / "patches_k.npz"))
    fits = seeds["fits"]
    label = [w["label"] for w in RUN["windows"] if w.get("searched", True)]
    n = len(P["lat"])
    print(f"mode K: {len(fits)} seed(s), {n} spots to score against {SPEC.name}")
    out = {"run": describe(RUN), "pipeline_version": KC_VERSION,
           "rule": "finalist: afg trace_check consistent with the seed's trace, start within tol + CLOCK_SLACK of its "
                   "window; one event per search (the seed), afg score_point / score_candidates with the given clock",
           "seeds": [], "finalists": []}
    if n:
        t0 = time.time()
        z, cls = load_cache()
        win = {}
        for r, t in zip(P["row"], P["t_cpa"]):
            a, b = win.get(int(r), (np.inf, -np.inf))
            win[int(r)] = (min(a, t - K_TRACK_PAD), max(b, t + K_TRACK_PAD))
        owner = afg_tracks(z, cls, win, WORK / "tracks_k.npz")
        del z, cls
        fl = Flights(WORK / "tracks_k.npz")
        R = Resampled(fl, dt=1.0)
        print(f"{len(win)} aircraft, {len(owner)} afg track pieces, {R.n} samples at 1 s ({time.time() - t0:.0f} s)")
        fid = afg_fids(owner, P["row"], P["t_cpa"])
        ok = fid >= 0
        print(f"{ok.sum()} of {n} spots have an afg track around their pass")
        ter = Terrain()
        ter.prefetch(P["lat"], P["lon"])
        cand = np.zeros(n, CAND_DTYPE)
        cand["node_id"] = np.arange(n)
        cand["lat"], cand["lon"], cand["elev"] = P["lat"], P["lon"], ter.sample(P["lat"], P["lon"])
        cand["fid1"], cand["t1_cpa"], cand["d1"] = fid, P["t_cpa"], P["d"]
        cand["fid2"], cand["t2_cpa"] = -1, np.nan
        score_steady = float(os.environ.get("SCORE_STEADY", CFG.get("score_steady", 0.0)))
        spec = audio.steady_view(audio.load_spec(SPEC), score_steady)
        print(f"scoring on {SPEC.name}"
              + (f" with steady tones over {score_steady:g} s removed" if score_steady else ""))
        G.update(model=CurveModel(R, C), spec=spec, cand=cand, cwin=P["win"], R=R, ter=ter)
        for s, f in enumerate(fits):
            spots = np.flatnonzero((P["seed"] == s) & ok)
            fin, st = score_seed(s, f, spots, WINDOWS, label)
            for r in fin:
                r["flight"], r["hex"], r["row"] = fl.label(r["fid1"]), str(fl.hex[r["fid1"]]), int(owner[r["fid1"]][0])
            out["seeds"].append(st)
            out["finalists"] += fin
            print(f"seed {f['name']}: {st['spots']} spots, {st['coarse_scored']} scored inside the clock, fine pass on "
                  f"{st['fine_planes']} planes, {st['hypotheses']} hypotheses, {st['finalists']} finalists "
                  f"({st['not_trace_consistent']} fail the trace check, {st['outside_clock']} outside the clock; "
                  f"{st['seconds']:.0f} s)")
            for i, r in enumerate(sorted(fin, key=lambda r: -r["total"])[:5]):
                print(f"    {i + 1}. score {r['total']:6.2f}  {r['lat']:.4f}, {r['lon']:.4f}  {r['flight']}  "
                      f"start {r['clock_offset_s']:+.1f} s from window {r['window']}  pitch x{r['scales'][0]:.3f}")
    out["finalists"].sort(key=lambda r: (r["seed_index"], -r["total"]))
    write_json(WORK / "ranked_k.json", out, indent=1, default=float)
    print(f"{len(out['finalists'])} finalists over {len(fits)} seed(s): hold-out evidence, decoys and the verdict come "
          f"in PR-5c (no verdict yet); wrote {WORK / 'ranked_k.json'}")


if __name__ == "__main__":
    main()
