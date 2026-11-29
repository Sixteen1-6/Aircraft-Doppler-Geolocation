"""Step 4: score every surviving pair against the real spectrogram, with afg's own scorer.

For each pair, a 9 x 9 grid of microphone spots (400 m apart) is laid around its crossing point,
on the real ground. At each spot afg models, from the two planes' real ADS-B paths, the exact
curves the microphone would hear (emission-time Doppler, every turn and climb included) and
measures how bright the spectrogram is under them, with one shared clock for both events
(afg.scoring.score_point). The pitch of each tone may move by +-8 % (straight-line fits miss it
by up to ~6 %) and the clock by afg's few seconds.

1. Coarse pass on every spot of every pair.
2. The best TOP_PAIRS pairs go through afg's score_candidates: fine pass and hill-climb to 25 m.
3. afg's trace_check: does the winner's model curve actually follow the traced ridge points?

Speed: score_point runs compiled (fastscore.py, same arithmetic) on STEP4_WORKERS threads (default 4) in this
one process. No worker processes, so the 290 MB spectrogram and the tracks are not copied (Windows starts
pool workers empty: the old Pool(4) version failed there with KeyError). BLAS/OpenMP are held to one thread
so they do not fight the scoring threads. STEP4_MODE=reference runs afg's own score_point on one core instead.
STEP4_PRUNE=N (default 0 = off) scores only the middle spots of each pair first (the 3 x 3 around the
crossing; every other spot of a strip's centre line) and the full grid for the N best pairs only. That is
far less work, but a pair whose best spot is off-centre can miss the fine pass, so it can change results
and is a setting to fix before a test, not during one.

Output: $WALK_DATA/us/ranked.json (fine hypotheses) and coarse.npz (every pair's best coarse score).
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")         # before numpy loads: one BLAS thread, the scoring threads do the work

import time  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

import numpy as np  # noqa: E402

from common import (
    CFG,
    F_REL,
    NODE_HALF,
    NODE_STEP,
    SPEC,
    TOP_PAIRS,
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
from afg import scoring as afg_scoring
from afg.search import CAND_DTYPE
from afg.tracks import Flights, Resampled

MODE = os.environ.get("STEP4_MODE", "fast")             # fast | reference (afg's score_point, one core)
if MODE == "fast":
    try:
        import numba  # noqa: F401
    except ImportError:
        print("numba is not installed (pip install numba): using afg's own scorer on one core")
        MODE = "reference"
WORKERS = int(os.environ.get("STEP4_WORKERS", "4"))
PRUNE = int(os.environ.get("STEP4_PRUNE", "0"))         # 0: every spot of every pair (the default)


def coarse(model, spec, evs, cfg, cand, idx=None):
    """Joint coarse score of cand[idx] (all spots when idx is None); -inf where a track is missing."""
    cd = cand if idx is None else cand[idx]
    if MODE == "reference":
        out = np.full(len(cd), -np.inf)
        for j, c in enumerate(cd):
            obs = geodetic_to_ecef(c["lat"], c["lon"], c["elev"] + 2.0)
            r = score_point(model, spec, evs, obs, [c["fid1"], c["fid2"]], [c["t1_cpa"], c["t2_cpa"]], cfg)
            if r is not None:
                out[j] = r["total"]
        return out
    import fastscore
    obs = geodetic_to_ecef(cd["lat"], cd["lon"], cd["elev"] + 2.0)         # (n, 3)
    return fastscore.score_spots(model, spec, evs, obs, np.c_[cd["fid1"], cd["fid2"]],
                                 np.c_[cd["t1_cpa"], cd["t2_cpa"]], cfg)


def fine(R, spec, evs, ter, cand, pi, top):
    """afg's score_candidates on the top pairs, WORKERS groups at once (threads: the compiled scorer releases
    the GIL). Returns every group's hypotheses, best first."""
    if MODE != "reference":
        import fastscore
        afg_scoring.score_point = fastscore.score_point      # score_candidates looks it up at call time
    groups = [g for g in np.array_split(top, 1 if MODE == "reference" else WORKERS) if g.size]

    def run(group):
        sub = cand[np.isin(pi, group)]
        return score_candidates(sub, R, spec, evs, ter, C, 2.0, len(group), 4, 100.0, 1, None,
                                (1, 2), "joint", 60.0, 4.0, F_REL)[0]
    with ThreadPoolExecutor(len(groups)) as ex:
        return sorted((r for part in ex.map(run, groups) for r in part), key=lambda r: -r["total"])


def prepare():
    """Everything step 4 scores: the pairs' afg tracks, every spot on the ground, the spectrogram."""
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
    del z, cls                    # the whole day's positions (GBs) are not needed again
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
    pis, des, dns, mids = [], [], [], []
    for i in np.flatnonzero(ok):
        if strip[i] > 0:
            ne, nn = P["strip_e"][i], P["strip_n"][i]            # unit vector along the strip (east, north)
            along = np.arange(-strip[i] - NODE_STEP, strip[i] + NODE_STEP + 1e-6, NODE_STEP)
            a2, c2 = [x.ravel() for x in np.meshgrid(along, np.arange(-2, 3) * NODE_STEP)]
            de_, dn_ = a2 * ne + c2 * nn, a2 * nn - c2 * ne
            mid = (c2 == 0) & (np.round((a2 - along[0]) / NODE_STEP) % 2 == 0)   # STEP4_PRUNE's first look
        else:
            de_, dn_ = de0, dn0
            mid = (np.abs(de_) <= NODE_STEP + 1) & (np.abs(dn_) <= NODE_STEP + 1)
        mids.append(mid)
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
    return dict(evs=evs, traces=traces, fits=fits, P=P, n=n, icao=icao, fl=fl, R=R, ter=ter, pi=pi, cand=cand,
                mid=np.concatenate(mids), spec=spec, cfg=make_cfg(False, 60.0, dmax, F_REL, (1, 2)))


def main():
    S = prepare()
    evs, traces, fits, n, icao, fl, R, ter, pi, cand, spec, cfg = (
        S[k] for k in ("evs", "traces", "fits", "n", "icao", "fl", "R", "ter", "pi", "cand", "spec", "cfg"))
    model = CurveModel(R, C)
    if MODE != "reference":
        import numba
        numba.set_num_threads(WORKERS)
    print(f"scorer: {MODE}" + ("" if MODE == "reference" else f", {WORKERS} threads")
          + (f", prune: full grid for the best {PRUNE} pairs only" if PRUNE else ""))
    t0 = time.time()
    if PRUNE:
        mid = S["mid"]
        cs = np.full(len(cand), -np.inf)
        cs[mid] = coarse(model, spec, evs, cfg, cand, np.flatnonzero(mid))
        first = np.full(n, -np.inf)
        np.maximum.at(first, pi, cs)
        full = np.argsort(-first)[:PRUNE]
        rest = np.flatnonzero(~mid & np.isin(pi, full))
        cs[rest] = coarse(model, spec, evs, cfg, cand, rest)
        print(f"prune: {int(mid.sum())} middle spots, then {rest.size} more for the best {full.size} pairs")
    else:
        cs = coarse(model, spec, evs, cfg, cand)
    print(f"coarse pass: {len(cand)} spots in {time.time() - t0:.0f} s")
    pbest = np.full(n, -np.inf)
    np.maximum.at(pbest, pi, cs)
    order = np.argsort(-pbest)
    np.savez(WORK / "coarse.npz", pair_score=pbest, order=order, lat=cand["lat"], lon=cand["lon"], score=cs, pair=pi)

    # fine pass on the best pairs (afg's own score_candidates: re-scores their spots, refines to 25 m)
    top = order[:TOP_PAIRS]
    t0 = time.time()
    ranked = fine(R, spec, evs, ter, cand, pi, top)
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
