"""Step 4: score every surviving pair against the real spectrogram, with afg's own scorer.

For each pair, a 9 x 9 grid of microphone spots (400 m apart) is laid around its crossing point,
on the real ground. At each spot afg models, from the two planes' real ADS-B paths, the exact
curves the microphone would hear (emission-time Doppler, every turn and climb included) and
measures how bright the spectrogram is under them, with one shared clock for both events
(afg.scoring.score_point). The pitch of each tone may move by +-8 % (straight-line fits miss it
by up to ~6 %) and the clock by afg's few seconds.

1. Coarse pass on every spot of every pair (4 processes).
2. The best TOP_PAIRS pairs go through afg's score_candidates: fine pass and hill-climb to 25 m.
3. afg's trace_check: does the winner's model curve actually follow the traced ridge points?

Output: $WALK_DATA/us/<name>/ranked.json (fine hypotheses) and coarse.npz (every pair's best coarse score).

v3.2 mode C (PLAN_v3.2 §1.3, only with an inputs.json): the given clock is passed into afg's scorer, cfg["clock"] =
(start, tau + CLOCK_SLACK) for the coarse pass and score_candidates(clock=...) for the fine pass. With several
alternatives each pair gets the clock of the window step 2 found both its planes fit (pairs.npz "win", from
modes.pair_window; overlapping windows merged into one clock: modes.scorer_clocks, modes.window_spans). Mode A
passes no clock, as before.
"""
import os
import time
from multiprocessing import Pool

import numpy as np

from common import (
    CFG,
    F_REL,
    NODE_HALF,
    NODE_STEP,
    RUN,
    SPEC,
    TOP_PAIRS,
    WINDOWS,
    WORK,
    C,
    Terrain,
    afg_tracks,
    events,
    grade,
    load_cache,
    truth,
    write_json,
)

from afg import audio
from afg.geo import geodetic_to_ecef, offset_latlon
from afg.scoring import (
    CurveModel,
    effective_delta_max,
    make_cfg,
    rank_consistent,
    score_candidates,
    score_point,
    trace_check,
)
from afg.search import CAND_DTYPE
from afg.tracks import Flights, Resampled

from modes import not_in_k, scorer_clocks, window_spans

G = {}


def _coarse(chunk):
    model, spec, evs, cfg, cand = G["model"], G["spec"], G["evs"], G["cfg"], G["cand"]
    out = np.full(len(chunk), -np.inf)
    for j, i in enumerate(chunk):
        cd = cand[i]
        obs = geodetic_to_ecef(cd["lat"], cd["lon"], cd["elev"] + 2.0)
        c = cfg if "cwin" not in G else G["cfgs"][G["cwin"][i]]     # v3.2 mode C: the pair's window's clock
        r = score_point(model, spec, evs, obs, [cd["fid1"], cd["fid2"]], [cd["t1_cpa"], cd["t2_cpa"]], c)
        if r is not None:
            out[j] = r["total"]
    return out


def _fine(group):
    sub = G["cand"][np.isin(G["pi"], group)]
    ranked, _, _ = score_candidates(sub, G["R"], G["spec"], G["evs"], G["ter"], C, 2.0, len(group), 4, 100.0, 1, None,
                                    (1, 2), "joint", 60.0, 4.0, F_REL)
    return ranked


def _fine_clock(item):
    """v3.2 mode C: _fine on a group of pairs of one clock window, the clock passed to afg's score_candidates."""
    group, clock = item
    sub = G["cand"][np.isin(G["pi"], group)]
    ranked, _, _ = score_candidates(sub, G["R"], G["spec"], G["evs"], G["ter"], C, 2.0, len(group), 4, 100.0, 1, None,
                                    (1, 2), "joint", 60.0, 4.0, F_REL, clock=clock)
    return ranked


def main():
    not_in_k(RUN, "step4_score.py")                  # v3.2: mode K runs kt_score.py instead
    evs, traces, fits = events()
    P = dict(np.load(WORK / "pairs_quiet.npz"))
    n = len(P["lat"])
    print(f"{n} pairs to score against {SPEC.name}")
    t0 = time.time()
    z, cls = load_cache()
    win = {}
    for ra, rb, ta, tb in zip(P["row_a"], P["row_b"], P["t_a"], P["t_b"]):
        for r, t in ((int(ra), ta), (int(rb), tb)):
            a, b = win.get(r, (np.inf, -np.inf))
            win[r] = (min(a, t - 400.0), max(b, t + 400.0))
    owner = afg_tracks(z, cls, win, WORK / "tracks_pairs.npz")
    icao = z["icao"]
    del z, cls                    # the whole day's positions (GBs) are not needed again; free them before forking
    fl = Flights(WORK / "tracks_pairs.npz")
    R = Resampled(fl, dt=1.0)
    print(f"{len(win)} aircraft, {len(owner)} afg track pieces, {R.n} samples at 1 s ({time.time() - t0:.0f} s)")

    by_row = {}
    for f, (r, a, b) in owner.items():
        by_row.setdefault(r, []).append((f, a, b))
    fid_a = np.array([next((f for f, a, b in by_row.get(int(r), []) if a - 5 <= t <= b + 5), -1)
                      for r, t in zip(P["row_a"], P["t_a"])])
    fid_b = np.array([next((f for f, a, b in by_row.get(int(r), []) if a - 5 <= t <= b + 5), -1)
                      for r, t in zip(P["row_b"], P["t_b"])])
    ok = (fid_a >= 0) & (fid_b >= 0)
    print(f"{ok.sum()} of {n} pairs have afg tracks around both passes")

    # spots on the ground: a 9 x 9 grid around every crossing point; for a near-parallel pair (v2), a band
    # along its whole strip (the abeam line) and +-800 m across it
    ter = Terrain()
    k = np.arange(-NODE_HALF, NODE_HALF + 1) * NODE_STEP
    de0, dn0 = [a.ravel() for a in np.meshgrid(k, k)]
    strip = P.get("strip", np.zeros(n))
    pis, des, dns = [], [], []
    for i in np.flatnonzero(ok):
        if strip[i] > 0:
            ne, nn = P["strip_e"][i], P["strip_n"][i]            # unit vector along the strip (east, north)
            along = np.arange(-strip[i] - NODE_STEP, strip[i] + NODE_STEP + 1e-6, NODE_STEP)
            a2, c2 = [x.ravel() for x in np.meshgrid(along, np.arange(-2, 3) * NODE_STEP)]
            de_, dn_ = a2 * ne + c2 * nn, a2 * nn - c2 * ne
        else:
            de_, dn_ = de0, dn0
        pis.append(np.full(de_.size, i))
        des.append(de_)
        dns.append(dn_)
    pi, de, dn = np.concatenate(pis), np.concatenate(des), np.concatenate(dns)
    lat, lon = offset_latlon(P["lat"][pi], P["lon"][pi], de, dn)
    print(f"{pi.size} spots ({int((strip[ok] > 0).sum())} pairs are strips)")
    ter.prefetch(lat, lon)
    cand = np.zeros(pi.size, CAND_DTYPE)
    cand["node_id"] = np.arange(pi.size)
    cand["lat"], cand["lon"], cand["elev"] = lat, lon, ter.sample(lat, lon)
    cand["fid1"], cand["t1_cpa"], cand["fid2"], cand["t2_cpa"] = fid_a[pi], P["t_a"][pi], fid_b[pi], P["t_b"][pi]
    cand["d1"], cand["d2"] = P["d_a"][pi], P["d_b"][pi]
    score_steady = float(os.environ.get("SCORE_STEADY", CFG.get("score_steady", 0.0)))
    spec = audio.steady_view(audio.load_spec(SPEC), score_steady)   # optional steady-tone view for scoring
    print(f"scoring on {SPEC.name}" + (f" with steady tones over {score_steady:g} s removed" if score_steady else ""))
    dmax = effective_delta_max(evs, 4.0)
    G.update(model=CurveModel(R, C), spec=spec, evs=evs, cfg=make_cfg(False, 60.0, dmax, F_REL, (1, 2)), cand=cand)
    if RUN is not None:                  # v3.2 mode C (PLAN_v3.2 §1.3): the given clock into afg's scorer
        clocks = scorer_clocks(WINDOWS)  # (start, tau + CLOCK_SLACK) per window; overlapping windows merged
        if "win" not in P:
            raise SystemExit(f"{WORK / 'pairs_quiet.npz'} has no window per pair ('win'): re-run step 2 in this mode")
        pair_clock = window_spans(WINDOWS)[P["win"]]     # the window both planes fit (step 2), as its scorer clock
        G.update(cfgs=[dict(G["cfg"], clock=ck) for ck in clocks], cwin=pair_clock[pi])
        print(f"mode C: {len(clocks)} scorer clock(s), half-widths "
              f"{', '.join(f'{ck[1]:g}' for ck in clocks)} s (tau + CLOCK_SLACK)")
    t0 = time.time()
    chunks = np.array_split(np.arange(len(cand)), max(1, len(cand) // 500))
    with Pool(4) as pool:
        cs = np.concatenate(pool.map(_coarse, chunks))
    print(f"coarse pass: {len(cand)} spots in {time.time() - t0:.0f} s")
    pbest = np.full(n, -np.inf)
    np.maximum.at(pbest, pi, cs)
    order = np.argsort(-pbest)
    np.savez(WORK / "coarse.npz", pair_score=pbest, order=order, lat=cand["lat"], lon=cand["lon"], score=cs, pair=pi)

    # fine pass on the best pairs (afg's own score_candidates: re-scores their spots, refines to 25 m)
    top = order[:TOP_PAIRS]
    groups = [g for g in np.array_split(top, 4) if g.size]        # 4 processes, afg's score_candidates in each
    fine = _fine
    if RUN is not None:                                            # v3.2 mode C: each window's pairs with its clock
        groups = [(g, ck) for k, ck in enumerate(clocks) for g in np.array_split(top[pair_clock[top] == k], 4)
                  if g.size]
        fine = _fine_clock
    G.update(R=R, ter=ter, pi=pi)
    t0 = time.time()
    with Pool(min(4, len(groups))) as pool:
        ranked = sorted((r for part in pool.map(fine, groups) for r in part), key=lambda r: -r["total"])
    trace_check(R, ranked, evs, traces, fits, C, 2.0, 60.0, F_REL)
    ranked = rank_consistent(ranked, 2)
    print(f"fine pass: {len(ranked)} hypotheses from {len(top)} pairs in {time.time() - t0:.0f} s")
    for r in ranked:
        r["flight1"], r["flight2"] = fl.label(r["fid1"]), fl.label(r["fid2"])
        r["hex1"], r["hex2"] = str(fl.hex[r["fid1"]]), str(fl.hex[r["fid2"]])
    write_json(WORK / "ranked.json", ranked, indent=1, default=float)

    cons = [r for r in ranked if r["trace_check"]["consistent"] is not False]
    print(f"\n{len(cons)} of {len(ranked)} hypotheses reproduce the traced curves; best 10:")
    for i, r in enumerate(cons[:10]):
        print(f"  {i + 1:2d}. score {r['total']:6.2f}  {r['lat']:.4f}, {r['lon']:.4f}  "
              f"{r['flight1']} + {r['flight2']}  "
              f"start {time.strftime('%H:%M:%S', time.gmtime(r['rec_start_utc']))} UTC  pitch x{r['scales']}")
    if len(cons) > 1:
        leader = (cons[0]["fid1"], cons[0]["fid2"])
        runner_up = next(r["total"] for r in cons if (r["fid1"], r["fid2"]) != leader)
        print(f"margin over the next distinct pair: "
              f"{(cons[0]['total'] - runner_up) / cons[0]['total'] * 100:.0f} %")

    # ---- answer key: grading only ----
    key = truth()
    if key is None:
        print("\nno answer key (blind): not graded")
        return
    print("\nanswer key (grading only):")
    pair = tuple(key.get("pair", ()))
    if pair:                                             # where did the true pair get lost? (v2)
        def has(path):
            Q = np.load(path)
            return np.flatnonzero((icao[Q["row_a"]] == pair[0]) & (icao[Q["row_b"]] == pair[1]))
        in2, in3 = has(WORK / "pairs.npz"), has(WORK / "pairs_quiet.npz")
        print(f"  true pair {key.get('names', pair)}: step 2 {'kept' if in2.size else 'DROPPED (pairing)'}, "
              f"step 3 {'kept' if in3.size else ('DROPPED (quiet check)' if in2.size else '-')}")
        if in2.size and not in3.size:
            C3 = np.load(WORK / "pairs_checked.npz")
            j = has(WORK / "pairs_checked.npz")[0]
            print(f"    quiet violations {int(C3['quiet_violations'][j])}, first {C3['first_violator'][j]}")
        if in3.size:
            rank = int(np.flatnonzero(order == in3[0])[0]) + 1
            print(f"  coarse rank {rank} of {n}, best coarse score {pbest[in3[0]]:.2f} (leader {pbest[order[0]]:.2f})")
            fin = [i for i, r in enumerate(cons) if (r["hex1"], r["hex2"]) == pair]
            where = f"rank {fin[0] + 1} of the consistent hypotheses" if fin else "not in the fine pass"
            print(f"  fine pass: {where}")
    for i, r in enumerate(cons[:3]):
        clock = f"clock {r['rec_start_utc'] - key['rec_start_utc']:+.1f} s, " if key.get("rec_start_utc") else ""
        print(f"  #{i + 1}: {grade(r['lat'], r['lon']) / 1000:.2f} km from the answer, "
              f"{clock}pair {r['hex1']}+{r['hex2']}")


if __name__ == "__main__":
    main()
