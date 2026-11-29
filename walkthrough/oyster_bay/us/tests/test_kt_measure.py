"""v3.2 PR-5d: the picker in K only (kt_measure.py, kt_fits.seed_reasons / read_measured / load_fits(measured=)).
Synthetic Doppler curves and fit files only; tests on afg simulate recordings are in test_kt_measure_sim.py."""
import inspect
import json
import os

import kt_measure
import numpy as np
import pick_events
import pytest
from conftest import write_recording

from afg import physics

import kt_fits
import settings

TRUE = (120.0, 60.0, 600.0, 300.0)                     # f0 Hz, v m/s, d m, t_cpa s: d / v = 10 s


def piece(t0, t1, true=TRUE, scale=1.0, shift=0.0, seed=0):
    """Traced points of one curve between t0 and t1 (5 frames a second, 0.05 Hz of noise)."""
    t = np.arange(t0, t1, 0.2)
    f = physics.doppler_linear(t, *true) * scale + shift
    return t, f + np.random.default_rng(seed).normal(0, 0.05, t.size)


def join(a, b):
    return kt_measure.join_check(a[0], a[1], a[0], a[1], b[0], b[1], corr=np.sqrt(5.0))


# ---- the physical merge (join_check, chains) ------------------------------------------------------------------

def test_a_pass_split_across_closest_approach_joins():
    a, b = piece(220, 296), piece(304, 380, seed=1)           # an 8 s hole at u -0.4 .. +0.4
    ok, info, keep = join(a, b)
    assert ok, info["why"]
    assert keep.all() and info["gap_s"] == pytest.approx(8.0, abs=0.3)
    assert abs(info["u_end"]) <= 1 and abs(info["u_start"]) <= 1
    assert info["joint"]["v"] == pytest.approx(60.0, rel=0.03) and info["joint"]["d"] == pytest.approx(600, rel=0.05)
    assert info["fall"] <= info["fall_max"]


def test_a_split_on_the_flat_approach_is_not_joined():
    """A hole where the curve is nearly flat is not one smear or gating predicts: |u| > 1 refuses it."""
    ok, info, _ = join(piece(200, 268), piece(276, 380, seed=1))   # gap at u -3.2 .. -2.4
    assert not ok and any("outside |u| <= 1" in w for w in info["why"])


def test_a_harmonic_or_a_big_jump_is_not_joined():
    ok, info, _ = join(piece(220, 296), piece(304, 380, scale=2.0))        # the second harmonic after the hole
    assert not ok and any("above the last piece's end" in w for w in info["why"])
    ok, info, _ = join(piece(220, 299.6), piece(300.6, 380, shift=-25.0))    # 25 Hz down over a 1 s gap
    assert not ok and any(w.startswith("jump") for w in info["why"])
    assert info["jump_max_hz"] == pytest.approx(settings.K_MERGE_JUMP_HZ_S * info["gap_s"] + settings.K_MERGE_JUMP_HZ)
    fa = info["f_end"]
    assert info["rise_tol_hz"] == max(settings.K_MERGE_RISE_HZ, settings.K_MERGE_RISE_REL * fa)


def test_the_rise_tolerance_is_the_detectors():
    """A later piece may start a little above the earlier one's end (max(3 Hz, 3 %)), not more."""
    a = piece(220, 296)
    fa = float(a[1][-1])
    tol = max(3.0, 0.03 * fa)
    b = piece(304, 380, seed=1)
    lift = fa - float(b[1][0])                         # how far b starts below a's end
    up = (b[0], b[1] + lift + 0.8 * tol)
    assert not any("above the last piece's end" in w for w in join(a, up)[1]["why"])   # inside the tolerance
    ok, info, _ = join(a, (b[0], b[1] + lift + 1.2 * tol))
    assert not ok and any("above the last piece's end" in w for w in info["why"])


def test_the_fall_cap(monkeypatch):
    """The chain may fall at most 2v/(c+v), v the top of afg's speed window for the joint curve."""
    ok, info, _ = join(piece(220, 296), piece(304, 380, seed=1))
    vmax = info["joint"]["v_max"]
    assert info["fall_max"] == pytest.approx(2 * vmax / (settings.C + vmax))
    v, sv = info["joint"]["v"], info["joint"]["sigma_v"]
    assert vmax == pytest.approx(v + max(3 * sv, 0.2 * v) + 0.04 * v)     # afg's floors: 20 % + 4 %
    real = physics.search_constraints
    monkeypatch.setattr(kt_measure.physics, "search_constraints", lambda fit: {**real(fit), "v_max": 20.0})
    ok, info, _ = join(piece(220, 296), piece(304, 380, seed=1))
    assert not ok and any(w.startswith("falls") for w in info["why"])


def test_up_to_every_consecutive_piece_is_chained_and_an_overlapping_line_is_skipped():
    a, m, b = piece(220, 295), piece(298, 302, seed=1), piece(305, 380, seed=2)
    h = piece(225, 290, scale=2.0, seed=3)                         # the second harmonic of a, at the same time
    other = piece(900, 1000, true=(90.0, 50.0, 900.0, 950.0), seed=4)   # another pass, later
    pcs = [{"tag": k, "t": p[0], "f": p[1]} for k, p in (("c4", b), ("c1", a), ("c2", h), ("c3", m), ("c5", other))]
    found, joins = kt_measure.chains(pcs, corr=np.sqrt(5.0))
    assert [tags for tags, *_ in found] == [["c1", "c3", "c4"], ["c2"], ["c5"]]
    assert [(j["after"], j["piece"]) for j in joins if j["joined"]] == [("c1", "c3"), ("c1+c3", "c4")]
    assert ("c2", "c5") in [(j["after"], j["piece"]) for j in joins]          # every candidate is tried and logged
    _tags, t, _f, s = found[0]
    assert t.size == a[0].size + m[0].size + b[0].size and np.all(np.diff(t) > 0) and s.shape == t.shape


def test_overlapping_traces_of_one_pass_are_cut_where_the_next_starts():
    a, b = piece(220, 305), piece(300, 380, seed=1)              # box padding: the traces overlap by 5 s
    ok, info, keep = join(a, b)
    assert ok, info["why"]
    assert info["cut_points"] == int((a[0] >= 300).sum()) > 0 and info["gap_s"] < 0.5
    assert not keep[a[0] >= 300].any()


# ---- the picker's boxes, the measured rows -----------------------------------------------------------------------

def test_falling_boxes_are_the_pickers():
    rng = np.random.default_rng(0)
    boxes = [{"score_z": float(z), "trend": tr, "t0": 0, "t1": 1} for z, tr in
             zip(rng.uniform(1, 50, 40), rng.choice(["descending", "flat", "rising"], 40))]
    ours = kt_measure.falling_boxes(boxes)
    srt = sorted(boxes, key=lambda e: -e["score_z"])                # pick_events.main's own lines
    desc = [b for b in srt if b["trend"] == "descending"][:pick_events.MAX_TRY]
    assert [(b["tag"], b["score_z"]) for b in ours] == [(f"c{i + 1}", b["score_z"]) for i, b in enumerate(desc)]


def test_picker_notes_link_rows_to_the_kept_fits():
    rows = [{"tag": "c1+c3", "parts": ["c1", "c3"]}, {"tag": "c1", "parts": ["c1"]}, {"tag": "c2", "parts": ["c2"]},
            {"tag": "c4", "parts": ["c4"]}]
    cands = [{"tag": "c1", "status": "kept", "name": "E1"}, {"tag": "c2", "status": "dropped", "drop": ["x"]},
             {"tag": "c4", "status": "replaced"}, {"tag": "c4+c5", "status": "kept", "name": "H1"}]
    kt_measure.picker_notes(rows, cands)
    assert [r["picker_kept"] for r in rows] == [["E1"], ["E1"], [], ["H1"]]
    assert [r.get("picker_status") for r in rows] == [None, "kept", "dropped", "replaced"]


# ---- seeds: the picker's speed and distance cuts, sigma-aware -----------------------------------------------------

def test_seed_guard_reads_afgs_floored_windows():
    """5d review: refused only when afg's whole window (nsig 3 with its 20 % + 4 % speed floor, its d window) lies
    beyond the picker's cuts. 160 m/s with sigma 2: afg's window starts at 160 - (max(6, 32) + 6.4) = 121.6 m/s,
    so a 150 m/s plane fits it: a seed."""
    f = lambda v, d, sv, sd: {"v": v, "d": d, "sigma": {"v": sv, "d": sd}}
    assert kt_fits.seed_reasons(f(160, 1000, 2.0, 50)) == []
    w = physics.search_constraints({"v": 160.0, "d": 1000.0, "t_cpa_rx": 0.0, "f0": 100.0,
                                    "sigma": {"v": 2.0, "d": 50.0, "t_cpa_rx": 0.5, "f0": 0.1}})
    assert w["v_min"] == pytest.approx(121.6)
    assert kt_fits.seed_reasons(f(187, 1000, 2.0, 50)) == []             # 187 - (37.4 + 7.5) = 142.1 <= 150
    assert kt_fits.seed_reasons(f(200, 1000, 2.0, 50))[0].startswith("speed")   # 200 - (40 + 8) = 152 > 150
    assert kt_fits.seed_reasons(f(170, 100, float("nan"), None)) == []   # afg's fallbacks for a missing sigma
    assert kt_fits.seed_reasons(f(300, 1000, float("nan"), None))[0].startswith("speed")
    # the distance window reaches v_max^2 / k_min, far beyond d: the d cut binds only for a slow, near, tight fit
    w = physics.search_constraints({"v": 10.0, "d": 20.0, "t_cpa_rx": 0.0, "f0": 100.0,
                                    "sigma": {"v": 0.1, "d": 0.5, "t_cpa_rx": 0.5, "f0": 0.1}})
    want = ["distance"] if w["d_max"] < settings.D_MIN else []
    assert [x.split()[0] for x in kt_fits.seed_reasons(f(10.0, 20.0, 0.1, 0.5))] == want


def test_seed_nsig_is_afgs():
    assert not hasattr(settings, "K_SEED_NSIG")            # the seed guard reads afg's windows (5d review)
    assert (settings.K_MERGE_RISE_HZ, settings.K_MERGE_RISE_REL) == (3.0, 0.03)
    src = inspect.getsource(__import__("afg.audio", fromlist=["x"]))
    assert "max(3.0, 0.03 * float(np.median(sm)))" in src and "max_jump_hz = max(10.0 * hop, 2 * df)" in src
    assert settings.K_MERGE_JUMP_HZ_S == 10.0 and settings.K_TRACE_STEADY == 20.0
    assert '"--steady", 20,' in inspect.getsource(pick_events.measure)


# ---- load_fits with kt_measure's list ------------------------------------------------------------------------------

def _row(work, tag, t, status="measured", parts=None, kept=(), n_eff=40.0, v=60.0, **kw):
    f = {"t_cpa_rx": t, "v": v, "d": 1500.0, "f0": 100.0, "rms_hz": 0.2, "n_eff": n_eff,
         "sigma": {"t_cpa_rx": 0.5, "v": 1.0, "d": 30.0, "f0": 0.05}}
    cons = {"t_rec": t, "t_tol": 4.0, "v_min": 45.0, "v_max": 75.0, "k_min": 1.5, "k_max": 3.1, "d_min": 600.0,
            "d_max": 3700.0, "f0": 100.0}
    js, csv = work / f"syn.{tag}.json", work / f"syn.{tag}.csv"
    js.write_text(json.dumps({"name": tag, "fit": f, "constraints": cons}))
    csv.write_text("t,f\n" + "".join(f"{t + k:.1f},100\n" for k in range(60)))
    return {"tag": tag, "parts": parts or [tag], "status": status, "fit": f, "fit_json": str(js), "trace_csv": str(csv),
            "points": 60, "picker_kept": list(kept), **kw}


def test_load_fits_reads_the_measured_list(tmp_path):
    """Rows standing for a picker's kept fit come first under its name, then the config's kept fits no row stands for
    (here H1: its box was not measured), then the other rows; replaced and failed rows are dropped; same_pass and K's
    admission apply as before."""
    rec = write_recording(tmp_path / "recs", "syn")
    for n in ("E1", "E2", "H1"):
        e = json.loads((rec / f"{n}.json").read_text())
        e["fit"]["n_eff"] = 30.0
        (rec / f"{n}.json").write_text(json.dumps(e))
    work = tmp_path / "m"
    work.mkdir()
    rows = [_row(work, "c1+c4", 600.0, "merged", ["c1", "c4"], kept=["E1"]),
            _row(work, "c1", 598.0, "replaced", replaced_by="c1+c4", kept=["E1"]),
            _row(work, "c2", 1500.0, kept=["E2"]),
            _row(work, "c3", 2000.0),
            _row(work, "c4", 604.0, "replaced", replaced_by="c1+c4", kept=["E1"]),
            {"tag": "c5", "parts": ["c5"], "status": "failed", "error": "afg trace failed: x", "picker_kept": []},
            _row(work, "c6", 2100.0, n_eff=5.0),
            _row(work, "c7", 2003.0)]                           # the same pass as c3
    cfg = json.loads((rec / "config.json").read_text())
    fits, dropped = kt_fits.load_fits(cfg, rec, tmp_path / "nowork", "syn", measured={"rows": rows})
    assert [(f["name"], f["source"], f["tag"]) for f in fits] == [
        ("E1", "kept", "c1+c4"), ("E2", "kept", "c2"), ("H1", "kept", None), ("c3", "admitted", "c3")]
    assert fits[0]["trace_csv"] == str(work / "syn.c1+c4.csv")
    assert fits[0]["measured"] == {"tag": "c1+c4", "parts": ["c1", "c4"], "status": "merged"}
    assert "measured" not in fits[2] and fits[2]["trace_csv"] == str(rec / "H1.csv")
    why = {d["tag"]: d["why"][0] for d in dropped}
    assert why == {"c1": "replaced by c1+c4", "c4": "replaced by c1+c4", "c5": "no fit (afg trace failed: x)",
                   "c6": "n_eff 5.0 < 8", "c7": "same pass as one already taken"}


def test_without_a_config_the_measured_rows_stand_for_the_pickers_kept_tags(tmp_path):
    work = tmp_path / "m"
    work.mkdir()
    rows = [_row(work, "c1", 600.0, kept=["c1"]), _row(work, "c2", 1500.0)]
    fits, _ = kt_fits.load_fits({"events": []}, tmp_path, tmp_path / "nowork", "syn", measured={"rows": rows})
    assert [(f["name"], f["source"]) for f in fits] == [("c1", "kept"), ("c2", "admitted")]


def test_read_measured(tmp_path):
    d = tmp_path / "measure"
    assert kt_fits.read_measured(d) is None
    d.mkdir()
    (d / kt_fits.MEASURE_FILE).write_text(json.dumps({"rows": None, "note": "no boxes"}))
    assert kt_fits.read_measured(d) is None
    (d / kt_fits.MEASURE_FILE).write_text(json.dumps({"rows": []}))
    boxes = tmp_path / "syn.boxes.json"
    boxes.write_text("[]")
    os.utime(boxes, ns=(1, 1))
    assert kt_fits.read_measured(d, boxes) == {"rows": []}
    os.utime(boxes, ns=(2 * 10 ** 19, 2 * 10 ** 19))                 # boxes picked again after the measurement
    with pytest.raises(SystemExit, match="older than"):
        kt_fits.read_measured(d, boxes)
    assert kt_fits.measure_dir("/w", "rec/S2", "K-abc") == kt_fits.Path("/w/us/rec/K-abc/measure")


def test_mode_c_never_reads_the_measured_list():
    import kt_evidence
    src = inspect.getsource(kt_evidence)
    assert "measured" not in src and "load_fits(CFG, REC, PICK_WORK, NAME)" in src


# ---- 5d review fixes -----------------------------------------------------------------------------------------------

def test_two_planes_are_not_one_pass():
    """5d review: plane A (120 Hz, 60 m/s, 600 m, closest at 300 s) traced over 250-300 s and plane B (95 Hz, 50 m/s,
    900 m, closest at 340 s) over 310-400 s pass the rise, jump, |u| and fall tests on their joint fit, but the joint
    curve lies outside each piece's own afg windows."""
    a = piece(250, 300)
    b = piece(310, 400, true=(95.0, 50.0, 900.0, 340.0), seed=1)
    ok, info, _ = join(a, b)
    assert not ok and any(w.startswith("not one pass") for w in info["why"]), info["why"]
    assert all(w is not None for w in info["own_windows"])
    ok, info, _ = join(piece(220, 296), piece(304, 380, seed=1))       # a true split still joins
    assert ok, info["why"]


def test_a_short_piece_gives_no_window():
    assert kt_measure.own_window(*piece(300, 301)) is None              # 5 points: n_eff < 8 or no fit
    assert kt_measure.own_window(*piece(220, 296), corr=np.sqrt(5.0)) is not None


def test_an_overlapping_foreign_line_does_not_block_the_continuation():
    """5d review: a pass split into c1 (220-296 s) and c2 (304-380 s) with another plane's line c3 (about 200 Hz,
    250-420 s) overlapping c1's end: every candidate is tried, so c1 + c2 still join."""
    pcs = [{"tag": "c1", "t": piece(220, 296)[0], "f": piece(220, 296)[1]},
           {"tag": "c2", "t": piece(304, 380, seed=1)[0], "f": piece(304, 380, seed=1)[1]},
           {"tag": "c3", "t": piece(250, 420, true=(200.0, 70.0, 3000.0, 335.0), seed=2)[0],
            "f": piece(250, 420, true=(200.0, 70.0, 3000.0, 335.0), seed=2)[1]}]
    found, joins = kt_measure.chains(pcs, corr=np.sqrt(5.0))
    assert sorted(tags for tags, *_ in found) == [["c1", "c2"], ["c3"]]
    tried = [(j["after"], j["piece"], j["joined"]) for j in joins]
    assert ("c1", "c3", False) in tried and ("c1", "c2", True) in tried


def test_a_gates_hole_joins_outside_the_steep_middle():
    """The plan's other hole: a transient gate. A gap on the flat approach (|u| > 1) joins when afg gated it, i.e.
    its ungated frames add up to no more than one analysis window (win_s); half gated over 8 s does not."""
    a, b = piece(200, 268), piece(276, 380, seed=1)                    # gap at u -3.2 .. -2.4
    args = (a[0], a[1], a[0], a[1], b[0], b[1])
    ok, info, _ = kt_measure.join_check(*args, corr=np.sqrt(5.0), gated=lambda t0, t1: 0.95, win_s=1.0)
    assert ok and info["gate_hole"], info["why"]
    ok, info, _ = kt_measure.join_check(*args, corr=np.sqrt(5.0), gated=lambda t0, t1: 0.5, win_s=1.0)
    assert not ok and not info["gate_hole"] and any("not a gate's hole" in w for w in info["why"])
    ok, info, _ = kt_measure.join_check(*args, corr=np.sqrt(5.0), gated=None, win_s=1.0)   # no gate mask: |u| only
    assert not ok


def test_the_strongest_box_failing_does_not_stop_the_measurement(tmp_path):
    """5d review: measure() took corr from the first row, which has no trace when its afg trace failed."""
    boxes = [{"tag": f"c{i}", "t0": t0, "t1": t1, "core_t0": t0, "core_t1": t1, "fmin": 50, "fmax": 200,
              "score_z": 10.0 - i} for i, (t0, t1) in enumerate(((100, 200), (220, 296), (304, 380)), 1)]

    def afg(cmd, *args):
        args = [str(a) for a in args]
        out = args[args.index("--out") + 1]
        if cmd == "trace":
            t0 = float(args[args.index("--t0") + 1])
            if t0 == 100:
                raise RuntimeError("afg trace failed: no ridge")
            t, f = piece(t0, float(args[args.index("--t1") + 1]), seed=int(t0))
            with open(out, "w") as fh:
                fh.write("# afg trace win_s=1.0 hop_s=0.2\nt,f,snr_db\n")
                fh.writelines(f"{a:.3f},{b:.4f},10.00\n" for a, b in zip(t, f))
        else:
            t, f = np.loadtxt(args[0], delimiter=",", skiprows=2, usecols=(0, 1)).T
            fit = physics.fit_linear(t, f, corr_factor=np.sqrt(5.0))
            js = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in fit.items()}
            with open(out, "w") as fh:
                json.dump({"fit": js, "implausible": None, "notes": []}, fh, default=float)
    rows, _joins, _merges = kt_measure.measure(boxes, tmp_path, "syn", "spec.npz", afg=afg)
    st = {r["tag"]: r["status"] for r in rows}
    assert st["c1"] == "failed" and "no ridge" in next(r for r in rows if r["tag"] == "c1")["error"]
    assert st.get("c2+c3") == "merged" and st["c2"] == st["c3"] == "replaced", st


def test_a_refused_remeasure_gives_way_to_the_pickers_kept_fit(tmp_path):
    """5d review: a row standing for kept fit E2 that K's admission refuses (n_eff 5) no longer drops E2: the
    picker's own E2 stands in, marked; a row refused as the same pass as a fit already taken does not."""
    rec = write_recording(tmp_path / "recs", "syn")
    for n in ("E1", "E2", "H1"):
        e = json.loads((rec / f"{n}.json").read_text())
        e["fit"]["n_eff"] = 30.0
        (rec / f"{n}.json").write_text(json.dumps(e))
    cfg = json.loads((rec / "config.json").read_text())
    t_e2 = json.loads((rec / "E2.json").read_text())["fit"]["t_cpa_rx"]
    work = tmp_path / "m"
    work.mkdir()
    rows = [_row(work, "c2", t_e2, kept=["E2"], n_eff=5.0)]
    fits, dropped = kt_fits.load_fits(cfg, rec, tmp_path / "nowork", "syn", measured={"rows": rows})
    names = [f["name"] for f in fits]
    assert "E2" in names and names.index("E2") == 0
    e2 = fits[0]
    assert e2["measured"]["used"] == "picker" and e2["measured"]["status"] == "refused"
    assert e2["trace_csv"] == str(rec / "E2.csv")
    assert any(d["tag"] == "c2" and d["why"] == ["n_eff 5.0 < 8"] for d in dropped)


def test_seed_why_is_named_as_in_kt_seed():
    src = inspect.getsource(kt_measure.fit_row)
    assert 'row["seed_why"]' in src and 'row["seed"]' not in src


def test_the_verdict_refuses_decoys_seeded_from_another_measurement(tmp_path):
    """5d review: a K folder resumed across PR-5d could hold a given run seeded from one fit list and decoys from
    another; the verdict refuses it."""
    import kt_verdict
    given, d1, d2 = tmp_path, tmp_path / "D01", tmp_path / "D02"
    for d in (d1, d2):
        d.mkdir()
    for d in (given, d1, d2):
        (d / "seeds_k.json").write_text(json.dumps({"measured": "/w/measure/measure_k.json"}))
    kt_verdict.same_measurement(given, [d1, d2])
    (d2 / "seeds_k.json").write_text(json.dumps({"fits": []}))            # a pre-5d decoy: no "measured" key
    with pytest.raises(SystemExit, match="D02"):
        kt_verdict.same_measurement(given, [d1, d2])
