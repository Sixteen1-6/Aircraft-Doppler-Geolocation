"""v3.2 PR-5c: mode K/C's evidence (kt_evidence.py), decoys (modes.decoys) and verdict (kt_verdict.decide), on synthetic
data only: no ADS-B day, no spectrogram, no network. The end-to-end runs on kt_world's synthetic recording are in
test_kt_verdict.py."""
import json
import math
import os
import subprocess
import sys

import kt_evidence as ke
import kt_verdict as kv
import numpy as np
import pytest
import step5_holdout as s5
from conftest import US, write_recording
from scipy.stats import binom
from test_quiet_heard import MIC, QUIET, REC0, REC_LEN, ST, draw, flat_tracks, noise, track

import quiet_heard as qh

import modes
import settings

T0 = float(np.datetime64("2024-01-01T12:00:00", "s").astype("int64"))
SALT = bytes(range(16))


# ---- p_luck as a dynamic program --------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(4))
def test_p_luck_dp_equals_step5s_enumeration_up_to_ten_holdouts(seed):
    """The dynamic program gives step5_holdout.p_luck's enumeration to 1e-9 for n <= 10 (unequal q, repeated q, q = 1,
    thresholds at a confirmed subset's own evidence, at random, at 0 and just above 0), and p_reach's for n <= 8
    (its enumeration is O(4^n))."""
    rng = np.random.default_rng(seed)
    for trial in range(30):
        n = int(rng.integers(1, 11))
        q = rng.uniform(0.002, 0.9, n)
        q[rng.random(n) < 0.25] = 1 / 53
        q[rng.random(n) < 0.1] = 1.0
        w = np.log(1 / np.clip(q, 1e-9, 1.0))
        js = list(range(n))
        sub = rng.random(n) < 0.5
        for e in (float(w[sub].sum()), float(rng.uniform(0, w.sum() * 1.1)), 0.0, 5e-10, -1.0):
            assert ke.p_luck_dp(q, w, e) == pytest.approx(s5.p_luck(js, e, q, w), abs=1e-9), (trial, e)
        if n <= 8:
            for ps in (s5.p_luck(js, float(w[sub].sum()), q, w), float(rng.uniform(0, 1)), 1.0, 0.0):
                assert ke.p_reach_dp(q, w, ps) == pytest.approx(s5.p_reach(js, ps, q, w), abs=1e-9), (trial, ps)


def test_p_luck_dp_is_the_binomial_tail_for_many_equal_holdouts():
    """60 equal hold-outs (beyond any enumeration): k confirmations, each worth ln(1/q0), have p_luck = P(Bin >= k)."""
    q0, n = 0.03, 60
    q, w = np.full(n, q0), np.full(n, math.log(1 / q0))
    for k in (1, 3, 7, 12):
        assert ke.p_luck_dp(q, w, k * w[0]) == pytest.approx(binom.sf(k - 1, n, q0), rel=1e-9)
        assert ke.p_reach_dp(q, w, binom.sf(k - 1, n, q0)) == pytest.approx(binom.sf(k - 1, n, q0), rel=1e-9)


def test_p_luck_dp_on_a_coarse_grid_stays_close():
    """Past max_states distinct sums the grid coarsens: still within a few per mille of the exact value."""
    rng = np.random.default_rng(3)
    q = rng.uniform(0.01, 0.4, 12)
    w = np.log(1 / q)
    e = float(w[:5].sum())
    exact = ke.p_luck_dp(q, w, e)
    assert exact == pytest.approx(s5.p_luck(list(range(12)), e, q, w), abs=1e-9)
    s, p, res = ke.luck_dist(q, w, max_states=64)
    assert len(s) <= 64 and res > settings.KC_DP_RES and p.sum() == pytest.approx(1.0)
    assert ke.p_luck_dp(q, w, e, max_states=64) == pytest.approx(exact, rel=0.2, abs=2e-3)


# ---- hold-outs and their luck --------------------------------------------------------------------------------------

def test_the_52_shifts_tile_120_to_900_s_either_way():
    sh = np.array(ke.K_SHIFTS)
    assert len(sh) == 52 == 2 * (900 - 120) / 30 and settings.K_SHIFT_STEP == 2 * settings.HOLD_TOL
    pos = np.sort(sh[sh > 0])
    assert np.allclose(-np.sort(-sh[sh < 0])[::-1], -pos[::-1]) and np.allclose(np.diff(pos), 30.0)
    assert pos[0] - settings.HOLD_TOL == 120.0 and pos[-1] + settings.HOLD_TOL == 900.0   # windows tile 120..900 s


def test_a_group_moves_by_one_shared_shift_and_skips_landing_on_another_group():
    """Two detections 10 s apart are one group; a shift that lands either of them on the third fly-over (another group)
    is skipped for the whole group, as step 5 skips a shift that lands on another fly-over."""
    fly = [{"t": 1000.0}, {"t": 1010.0}, {"t": 1500.0}]
    oks = ke.group_shifts(fly, [[0, 1], [2]])
    sh = ke.K_SHIFTS
    assert {sh[q] for q in set(range(52)) - oks[0]} == {495.0} and {sh[q] for q in set(range(52)) - oks[1]} == {-495.0}
    assert len(oks[0]) == len(oks[1]) == 51
    alone = ke.group_shifts(fly, [[0], [1], [2]])            # apart, each also skips landing on its neighbour
    assert len(alone[0]) == len(alone[1]) == 51 and alone[0] == alone[1]


def test_per_finalist_q_is_never_below_the_pooled_q():
    """q = max(pooled, own): a busy finalist keeps its own (higher) luck rate; a quiet one takes the pooled one."""
    rng = np.random.default_rng(1)
    held = [[0, 1], [0, 1], [1], [0]]
    lucky = [{0: 0, 1: 3}, {0: 9, 1: 0}, {1: 1}, {0: 0}]
    q, own, pool = ke.luck_q(lucky, [52, 40], held)
    assert pool[0] == pytest.approx((0 + 9 + 0 + 1) / (3 * 52 + 1)) and pool[1] == pytest.approx((3 + 0 + 1 + 1) /
                                                                                                  (3 * 40 + 1))
    for k, v in q.items():
        assert v >= pool[k[1]] - 1e-15 and v >= own[k] - 1e-15 and v == max(pool[k[1]], own[k])
    assert q[(1, 0)] == own[(1, 0)] == 10 / 53 > pool[0] and q[(0, 0)] == pool[0] > own[(0, 0)]
    for _ in range(50):                                       # and at random
        nf, ng = 6, 3
        held = [sorted(rng.choice(ng, int(rng.integers(1, ng + 1)), replace=False).tolist()) for _ in range(nf)]
        lucky = [{g: int(rng.integers(0, 10)) for g in h} for h in held]
        q, own, pool = ke.luck_q(lucky, [52] * ng, held)
        assert all(v >= pool[g] and v >= own[(i, g)] for (i, g), v in q.items())


def test_heard_passes_join_a_detection_group_once_and_chain_by_the_group_gap():
    det = {0: (0.02, False), 1: (0.05, True)}
    times = {0: [1000.0, 1010.0], 1: [1500.0]}
    heard = [{"row": 7, "t": 1005.0, "q": 0.01, "conf": True},     # the plane of group 0, heard: joins it
             {"row": 7, "t": 1012.0, "q": 0.02, "conf": False},    # the same plane at the same time (another member)
             {"row": 8, "t": 1800.0, "q": 0.03, "conf": True},     # no detection near: a heard-only group ...
             {"row": 9, "t": 1825.0, "q": 0.04, "conf": False},    # ... chained with this one (within 30 s)
             {"row": 10, "t": 2100.0, "q": 0.05, "conf": False}]
    items = ke.combine(det, heard, times)
    assert [(x["kind"], x["group"], x["rows"]) for x in items] == [("detection", 0, [7]), ("detection", 1, []),
                                                                     ("heard", None, [8, 9]), ("heard", None, [10])]
    assert items[0]["q"] == pytest.approx(0.04) and items[0]["conf"]           # union bound, one plane counted once
    assert items[1]["q"] == 0.05 and items[2]["q"] == pytest.approx(0.07) and items[2]["conf"]
    assert not items[3]["conf"]
    e, p, q, w = ke.score_items(items)
    assert e == pytest.approx(math.log(1 / 0.04) + math.log(1 / 0.05) + math.log(1 / 0.07))
    assert p == pytest.approx(s5.p_luck(list(range(4)), e, q, w), abs=1e-12)


# ---- the heard test at a finalist ---------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def heard_world():
    """The heard tests' flat world (test_quiet_heard): a plane heard at 1000 s (its tone drawn), another one silent at
    800 s, both 1.5 km from the microphone."""
    W, f, t = noise(4)
    a, b = track(t_cpa=1000.0), track(t_cpa=800.0, d=-1500.0)
    draw(W, f, t, a, MIC, 110.0, level_db=10.0)
    return qh.build_map(W, f, t), flat_tracks([(3, a, 3000.0), (4, b, 3000.0)])


def test_a_heard_plane_is_a_holdout_priced_by_its_own_wrong_time_null(heard_world):
    hm, (tr, axes) = heard_world
    null_ok = ~qh.inside(hm.t0 + hm.dt * np.arange(len(hm.ok)), qh.event_spans([], 25.0))
    lst = qh.check_spot(tr, np.arange(len(tr.t)), MIC, axes, REC0, REC_LEN, hm, QUIET, null_ok, ST, None, None)
    hold, unheard = ke.heard_holdouts(lst)
    by_row = {h["row"]: h for h in hold}
    assert by_row[3]["conf"] and by_row[3]["verdict"] == qh.HEARD
    n_null = next(p["n_null"] for a in lst for p in a["passes"] if a["row"] == 3)
    assert by_row[3]["q"] == pytest.approx(1 / (n_null + 1)) and n_null >= ST.min_null   # its rank among the blocks
    assert by_row[4]["conf"] is False and [u["row"] for u in unheard] == [4]           # tested, not heard: unconfirmed
    # an unheard airframe at the best answer only downgrades "located" to "ambiguous"
    items = ke.combine({}, hold, {})
    e, p, _, _ = ke.score_items(items)
    ans = {"answer": 0, "items": items, "evidence": e, "p_luck": p, "in_region": True, "unheard": unheard,
           "lat": 0.0, "lon": 0.0, "rec_start_utc": REC0}
    assert ke.verdict_of([ans])["verdict"].startswith("ambiguous: 1 aircraft in range")
    assert ke.verdict_of([dict(ans, unheard=[])])["verdict"] == "located"


def test_the_heard_scan_peaks_at_the_right_clock(heard_world):
    hm, (tr, axes) = heard_world
    a, b = int(tr.first[0]), int(tr.first[1])
    V = qh.velocity(tr.t[a:b], tr.gs[a:b], tr.trk[a:b], tr.h[a:b], axes)
    mics = MIC + np.array([[e * axes[0] + n * axes[1] for e, n in ST.offsets]]).reshape(-1, 3)
    null_ok = np.ones(len(hm.ok), bool)
    heard_c = next(p["heard"] for p in qh.passes(tr.t[a:b], tr.X[a:b], MIC, REC0, 3000.0, QUIET))
    offs = np.arange(-60.0, 60.5, 1.0)
    on, T = ke.heard_scan(hm, tr.t[a:b], tr.X[a:b], V, mics, REC0, heard_c, QUIET, null_ok, ST, offs)
    assert on[offs == 0][0] and abs(offs[np.argmax(T)]) <= 2.0
    on2, T2 = ke.heard_scan(hm, tr.t[a:b], tr.X[a:b], V, mics, REC0 - 40.0, heard_c + 40.0, QUIET, null_ok, ST, offs)
    assert on2[offs == 40][0] and abs(offs[np.argmax(T2)] - 40.0) <= 2.0    # a clock 40 s early peaks at +40 s
    silent = flat_tracks([(4, track(t_cpa=800.0, d=-1500.0), 3000.0)])[0]  # the silent plane: never heard
    a, b = int(silent.first[0]), int(silent.first[1])
    V = qh.velocity(silent.t[a:b], silent.gs[a:b], silent.trk[a:b], silent.h[a:b], axes)
    h4 = next(p["heard"] for p in qh.passes(silent.t[a:b], silent.X[a:b], MIC, REC0, 3000.0, QUIET))
    on3, _ = ke.heard_scan(hm, silent.t[a:b], silent.X[a:b], V, mics, REC0, h4, QUIET, null_ok, ST, offs)
    assert not on3.any()


# ---- answers and the run's own verdict ------------------------------------------------------------------------------

def _answer(k, conf, q=1 / 53, n=3, inr=True, lat=0.0):
    items = [{"kind": "detection", "group": g, "rows": [], "passes": [], "t": 0.0, "q": q, "conf": g < conf}
             for g in range(n)]
    e, p, _, _ = ke.score_items(items)
    return {"answer": k, "items": items, "evidence": e, "p_luck": p, "in_region": inr, "unheard": [], "lat": lat,
            "lon": 0.0, "rec_start_utc": T0, "window": "given", "members": [k]}


def test_the_verdict_counts_every_other_confirming_answer_and_ties():
    ans = [_answer(0, 3), _answer(1, 1), _answer(2, 0)]
    v = ke.verdict_of(ans)
    want = ke.p_reach_dp(np.full(3, 1 / 53), np.full(3, math.log(53)), ans[0]["p_luck"])   # answer 1 only (2 is silent)
    assert v["verdict"] == "located" and v["best"] == 0 and v["e_others"] == pytest.approx(want)
    assert ke.verdict_of([_answer(0, 2), _answer(1, 2)])["verdict"].startswith("ambiguous: 2 answers")
    many = [_answer(0, 1, q=0.3)] + [_answer(k, 1, q=0.3) for k in range(1, 4)]
    assert ke.verdict_of(many)["verdict"].startswith("ambiguous")
    assert ke.verdict_of([_answer(0, 0)])["verdict"] == "not located: no candidate confirms a hold-out"
    assert ke.verdict_of([])["verdict"].startswith("not located")


def test_the_region_picks_the_best_answer_inside_and_reports_the_best_outside():
    ans = [_answer(0, 3, inr=False, lat=1.0), _answer(1, 2)]
    v = ke.verdict_of(ans, region=[0, 0, 1, 1])
    assert v["best"] == 1 and v["best_outside_region"]["answer"] == 0 and v["best_outside_region"]["lat"] == 1.0
    v = ke.verdict_of([_answer(0, 3, inr=False)], region=[0, 0, 1, 1])
    assert v["best"] is None and v["verdict"] == "not located: no candidate in the region confirms a hold-out"


# ---- decoys ------------------------------------------------------------------------------------------------------

def _run(tol=3.0, start=T0, alts=(), mode=None):
    inp = modes.validate({"start_utc": start, "tol_s": tol, "alternatives": list(alts)})
    run = modes.select_run(inp, mode, salt=SALT)
    modes.day_check(run, "2024-01-01", 2400.0)
    return run


def test_decoys_are_19_seeded_starts_within_2_h_plus_the_whole_hour_alternatives():
    run = _run()
    d = modes.decoys(run, "2024-01-01", 2400.0)
    rand = [x["offset_s"] for x in d if x["kind"] == "random"]
    hours = [x["offset_s"] for x in d if x["kind"] == "hour"]
    assert len(rand) == settings.KC_DECOYS == 19 and len(set(rand)) == 19
    assert all(2 * 3.0 + 60.0 < abs(o) <= 7200.0 for o in rand) and all(o == round(o) for o in rand)
    assert sorted(hours) == [-3600.0, 3600.0, 14400.0, 18000.0, 21600.0, 25200.0, 28800.0]
    assert [x["k"] for x in d] == list(range(1, 27)) and d == modes.decoys(run, "2024-01-01", 2400.0)   # seeded
    # windows clear every searched window (an alternative is a hypothesis, never a decoy); all on the ADS-B day
    run2 = _run(alts=[{"offset_s": 3600.0, "why": "DST"}])
    d2 = modes.decoys(run2, "2024-01-01", 2400.0)
    assert 3600.0 not in [x["offset_s"] for x in d2] and -3600.0 not in [x["offset_s"] for x in d2]
    assert all(min(abs(x["offset_s"] + a - b) for a in (0, 3600) for b in (0, 3600)) > 66.0 for x in d2)
    late = _run(start=T0 + 9 * 3600)                          # 21:00 UTC: little of the day is left after the start
    d3 = modes.decoys(late, "2024-01-01", 2400.0)
    day_end = T0 + 12 * 3600
    assert all(T0 + 9 * 3600 + x["offset_s"] + 2400 + 3 <= day_end for x in d3)
    assert [x["offset_s"] for x in d3 if x["kind"] == "hour"] == [-3600.0, 3600.0]   # +4 h and later: off the day
    c = _run(tol=1800.0)                                      # mode C, tau 30 min: the range widens to keep room
    dc = modes.decoys(c, "2024-01-01", 2400.0)
    assert all(abs(x["offset_s"]) > 2 * 1800 + 60 for x in dc) and max(abs(x["offset_s"]) for x in dc) > 7200
    assert [x["offset_s"] for x in dc if x["kind"] == "hour"] == [14400.0, 18000.0, 21600.0, 25200.0, 28800.0]


def test_a_decoy_run_moves_every_window_and_writes_its_own_folder(tmp_path):
    """A fresh interpreter, as a step runs, with KC_DECOY=2: WORK is the tag folder's D02/, every window moved by
    decoy 2's offset, the inputs and tag unchanged; KC_DECOY out of range is refused; without it, the given run."""
    rec = write_recording(tmp_path / "recs", "kd", date="2024-01-01")
    p = tmp_path / "in.json"
    p.write_text(json.dumps({"start_utc": T0, "tol_s": 60, "alternatives": [{"offset_s": 600, "why": "x"}]}))
    code = ("import common, json; print(json.dumps([str(common.WORK), common.WINDOWS, common.RUN.get('decoy'), "
            "len(common.RUN['decoys'])]))")
    env = {k: v for k, v in os.environ.items() if k not in ("INPUTS", "INPUTS_MODE", "KC_DECOY")}
    env.update(WALK_DATA=str(tmp_path / "walk"), INPUTS=str(p), RECORDING=str(rec))
    given = json.loads(subprocess.run([sys.executable, "-c", code], env=env, cwd=US, capture_output=True, text=True,
                                      check=True).stdout.splitlines()[-1])
    dec = json.loads(subprocess.run([sys.executable, "-c", code], env=dict(env, KC_DECOY="2"), cwd=US,
                                    capture_output=True, text=True, check=True).stdout.splitlines()[-1])
    assert given[2] is None and dec[0] == str(os.path.join(given[0], "D02")) and dec[3] == given[3]
    off = dec[2]["offset_s"]
    assert dec[2]["k"] == 2 and [w[0] for w in dec[1]] == [w[0] + off for w in given[1]]
    assert [w[1] for w in dec[1]] == [w[1] for w in given[1]] == [60.0, 60.0]
    r = subprocess.run([sys.executable, "-c", code], env=dict(env, KC_DECOY="99"), cwd=US, capture_output=True,
                       text=True)
    assert r.returncode != 0 and "KC_DECOY='99'" in r.stderr


# ---- the K/C verdict: the table of PLAN_v3.2 §1.4 -----------------------------------------------------------------

def _ev(verdict="located", p=1e-4, scan_flag=False, scan_best=0.0, lat=40.0, start=T0):
    ans = {"answer": 0, "members": [0, 1], "lat": lat, "lon": -100.0, "rec_start_utc": start, "window": "given",
           "p_luck": p, "evidence": 9.0}
    return {"answers": [ans], "best": 0, "best_p_luck": p, "e_others": 0.01, "verdict": verdict,
            "scan": {"best_offset": scan_best, "best_in": 9.0, "best_out": 12.0 if scan_flag else 9.0,
                     "flagged": scan_flag, "tau": 3.0, "pad": 60.0}}


def _decoys(ps=None, hours=1.0):
    ps = [1.0] * 19 if ps is None else ps
    out = [{"k": k + 1, "kind": "random", "offset_s": 100.0 * (k + 1), "label": f"decoy {100 * (k + 1):+d} s",
            "p_luck": x} for k, x in enumerate(ps)]
    out += [{"k": 20, "kind": "hour", "offset_s": -3600.0, "label": "-3600 s (DST, 1 h ahead)", "p_luck": hours}]
    return out


def _hold_a(verdict="located", lat=40.0, start=T0):
    return {"verdict": verdict, "finalists": [0] if verdict.startswith("located") else [],
            "candidates": [{"lat": lat, "lon": -100.0, "rec_start_utc": start}]}


def test_the_verdict_table():
    # row 1: located, checks pass; A not located, or the same answer
    for a in (None, _hold_a("ambiguous: 2 candidates"), _hold_a(), _hold_a(lat=40.01, start=T0 + 5)):
        r = kv.decide("K", _ev(), _decoys(), a, 3.0)
        assert r["row"] == 1 and r["verdict"].startswith("located (given time); mode A: ") and r["located"]
    assert r["conflict"]["conflict"] is False and r["decoys"]["beaten"] and r["decoys"]["p"] == pytest.approx(0.05)
    # row 2: A located elsewhere (> 5 km, or a start further than tau + CLOCK_SLACK)
    for a in (_hold_a(lat=40.1), _hold_a(start=T0 + 3.0 + settings.CLOCK_SLACK + 1)):
        r = kv.decide("K", _ev(), _decoys(), a, 3.0)
        assert r["row"] == 2 and r["verdict"].startswith("conflict: given time suspect; nothing located")
        assert r["located"] is None
    # row 3: K/C not located or ambiguous, checks pass: A's verdict, K's noted
    r = kv.decide("C", _ev("ambiguous: 2 answers have the same evidence"), _decoys(), _hold_a(), 3.0)
    assert r["row"] == 3 and r["verdict"] == ("located (mode A's verdict); mode C: ambiguous: 2 answers have the same "
                                              "evidence")
    # row 4: a decoy does as well (a tie counts against the given time), or a whole-hour alternative, or the scan
    r = kv.decide("K", _ev(), _decoys([1.0] * 18 + [1e-4]), None, 3.0)
    assert r["row"] == 4 and "the given time is not supported" in r["verdict"] and r["offset_s"] == 1900.0
    assert r["decoys"]["p"] == pytest.approx(2 / 20) and r["verdict"].startswith("not located: mode A has no result")
    r = kv.decide("K", _ev(), _decoys(hours=1e-6), _hold_a(), 3.0)
    assert r["row"] == 4 and r["offset_s"] == -3600.0
    assert "best offset -3600 s (-3600 s (DST, 1 h ahead))" in r["verdict"]
    assert r["verdict"].startswith("located (mode A's verdict); the given time is not supported")
    r = kv.decide("K", _ev(scan_flag=True, scan_best=42.0), _decoys(), None, 3.0)
    assert r["row"] == 4 and r["offset_s"] == 42.0 and "offset scan peaks at +42 s" in r["verdict"]
    r = kv.decide("K", _ev("not located: no candidate confirms a hold-out", p=1.0), _decoys(), None, 3.0)
    assert r["row"] == 4 and r["offset_s"] is None and "none stands out" in r["verdict"]     # nothing anywhere: a tie


# ---- shift-as-truth: a wrong given time is "located" at most 1 time in 20 ----------------------------------------

def _luck_start(rng, n_fin=12, n_groups=4, shifts=52):
    """One start's run when every finalist is wrong (luck only): finalist i confirms group g with chance r[i, g], at
    the start and at each luck shift alike. The rates are heavy-tailed and shared by a busy start (busy), and differ
    from finalist to finalist: the luck model's own q is then often wrong, which only the decoys can catch."""
    busy = rng.lognormal(0.0, 1.0)
    r = np.clip(busy * rng.lognormal(-3.5, 1.2, (n_fin, n_groups)), 0.0, 0.6)
    conf = rng.random((n_fin, n_groups)) < r
    lucky = (rng.random((n_fin, n_groups, shifts)) < r[..., None]).sum(axis=-1)
    held = [list(range(n_groups))] * n_fin
    q, _, _ = ke.luck_q([{g: int(lucky[i, g]) for g in range(n_groups)} for i in range(n_fin)], [shifts] * n_groups,
                        held)
    times = {g: [300.0 * g] for g in range(n_groups)}
    answers = []
    for i in range(n_fin):
        items = ke.combine({g: (q[(i, g)], bool(conf[i, g])) for g in range(n_groups)}, [], times)
        e, p, _, _ = ke.score_items(items)
        answers.append({"answer": i, "members": [i], "items": items, "evidence": e, "p_luck": p, "in_region": True,
                        "unheard": [], "lat": 40.0 + 0.1 * i, "lon": -100.0, "rec_start_utc": T0, "window": "given"})
    ev = ke.verdict_of(answers)
    ev["answers"] = answers
    return ev


def test_shift_as_truth_a_decoy_time_given_as_the_start_is_rarely_located():
    """PLAN_v3.2 PR-5's check without the key: when the given time is wrong (here: a luck-only run, every finalist
    wrong), any "located" is false. Over 300 synthetic recordings, the given time and its 19 decoys are 20 exchangeable
    wrong starts; "located" must come out at most 1/20 of the time (tolerance: 3 binomial sigmas). Each start in turn
    as the given one is located at most once per recording (only a strict winner beats the other 19)."""
    rng = np.random.default_rng(2026)
    n_rec, located, own = 300, 0, 0
    for _ in range(n_rec):
        evs = [_luck_start(rng) for _ in range(20)]
        dec = [{"k": k, "kind": "random", "offset_s": 100.0 * k, "label": f"decoy {k}", "p_luck": e["best_p_luck"]}
               for k, e in enumerate(evs[1:], 1)]
        r = kv.decide("K", evs[0], dec, None, 3.0)
        located += r["row"] == 1
        own += evs[0]["verdict"] == "located"
        each = 0
        for s in range(20):                                   # every start in turn as the given one
            d = [{"k": k, "kind": "random", "offset_s": 1.0 * k, "label": "", "p_luck": e["best_p_luck"]}
                 for k, e in enumerate(evs) if k != s]
            each += kv.decide("K", evs[s], d, None, 3.0)["row"] == 1
        assert each <= 1
    bound = 1 / 20 + 3 * math.sqrt(0.05 * 0.95 / n_rec)
    assert located / n_rec <= bound, (located, own)
    assert located <= own                                    # the decoys only ever remove a "located"
