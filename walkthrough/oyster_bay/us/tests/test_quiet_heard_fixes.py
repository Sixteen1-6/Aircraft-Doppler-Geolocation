"""Tests of the five changes PLAN_v3.2.md asks of the heard quiet check before it is used (PR-1b), on synthetic data.

1. the test tone is drawn into a copy of the map and put through the same search and null as a real tone;
2. every QUIET_*/HEARD_*/EVENT_EXEMPT_S override is named (common.frozen_overrides), logged, recorded, and refused
   by run.sh when FROZEN=1;
3. quiet_audit.py --suite-clip reads DEV_TRUTH under the harness's custody rule, TS01-TS06 only;
4. every pass of an airframe is tested, not only its closest;
5. "unknown" aircraft that fly faster than 186 m/s (median ground speed) are left out of heard mode.

The flat synthetic world and the helpers are test_quiet_heard.py's.
"""
import json
import os
import shutil
import subprocess

import numpy as np
import pytest
import test_quiet_heard as base
from conftest import REPO, US
from numpy.lib.stride_tricks import as_strided
from test_quiet_heard import MIC, QUIET, REC0, REC_LEN, ST, draw, flat_tracks, heard_time, judge, noise, track

import common
import quiet_heard as qh


@pytest.fixture(scope="module")
def clean():
    return noise(0)


# ---- 1. the test tone is drawn into the map -------------------------------------------------------------------

def _window(hm, tr, st=ST):
    """What heard_test sees for a pass: on-time block start, all block starts, block length, used window frames."""
    tq, XV = qh.densify(tr[0], np.hstack([tr[1], tr[2]]), hm.dt)
    t_rx, g, _ = qh.doppler_factor(tq, XV[:, :3], XV[:, 3:], MIC[None, :])
    col_c = hm.col(heard_time(tr[0], tr[1]))
    shifts, on_track, _, _ = qh.curve_shifts(hm, col_c, REC0, t_rx, g, st)
    nh = int(round(st.half_s / hm.dt))
    ns = int(round(st.slack_s / hm.dt))
    on, starts, L = qh.null_blocks(hm, col_c - nh, 2 * nh + 1, ns, base.null_ok(hm))
    cols = col_c - nh + np.arange(2 * nh + 1)
    return on, starts, L, cols[on_track], shifts[0, on_track]


def test_tone_block_equals_a_map_rebuilt_with_the_tone(clean):
    """block_with_tone changes only the on-time block, exactly as a whole map with the tone drawn in would have
    it; the wrong-time blocks of that whole map are those of the untouched map, so the null need not run again."""
    W0, f, t = clean
    hm = qh.build_map(W0, f, t)
    on, starts, L, cols, sh = _window(hm, track(t_cpa=1000.0))
    rows = hm.row(110.0) + sh
    blk = qh.block_with_tone(hm, hm.cum[on: on + L + 1], on, cols, rows, 8.0)
    raw = hm.raw.copy()                                           # the whole map with the tone, built the long way
    for d in (-1, 0, 1):
        raw[cols, rows + d] = np.maximum(raw[cols, rows + d], 8.0)
    zn = qh._units(raw, hm.med, hm.sig, hm.floor_rows, hm.cap)
    zn[~hm.ok] = 0.0
    cum = np.zeros_like(hm.cum)
    ncol = len(hm.ok)
    cum[hm.pad + 1: hm.pad + ncol + 1] = np.cumsum(np.where(hm.ok[:, None], zn - hm.mean, 0.0), axis=0,
                                                   dtype=np.float64)
    cum[hm.pad + ncol + 1:] = cum[hm.pad + ncol]
    assert np.allclose(np.diff(blk, axis=0), np.diff(cum[on: on + L + 1], axis=0), atol=1e-3)
    assert not np.allclose(np.diff(blk, axis=0), np.diff(hm.cum[on: on + L + 1], axis=0), atol=1e-3)
    for s in starts:                                              # the null's blocks: no change at all
        assert np.allclose(np.diff(cum[s: s + L + 1], axis=0), np.diff(hm.cum[s: s + L + 1], axis=0), atol=1e-3)
    quiet = qh.block_with_tone(hm, hm.cum[on: on + L + 1], on, cols, rows, -100.0)   # below every cell: no change
    assert np.array_equal(quiet, hm.cum[on: on + L + 1])


def test_drawn_tone_is_found_and_a_too_flat_one_is_not(clean):
    """With afg's steady-tone view, a test tone along a curve that moves is drawn, scored by the full search and
    found: the silent pass is "unheard". Along a curve too flat to survive steady-tone removal it is not drawn,
    so it is not found and the pass is "masked", never "unheard" (a real tone there is erased as well)."""
    from afg.audio import remove_steady  # (common.py put afg on the path)
    W0, f, t = clean
    W0, f = W0[:1000], f[:1000]                                          # 18-262 Hz (speed)
    low = qh.Settings(**{**ST.__dict__, "inject_f0": (60.0, 90.0)})

    def run(W, tr, st=ST):
        hm = qh.build_map(remove_steady(W, 0.2, 20.0), f, t, steady_s=20.0)
        return qh.judge_track(hm, *tr, MIC[None, :], REC0, heard_time(tr[0], tr[1]), QUIET, base.null_ok(hm), st,
                              detail=True)

    moving = track(t_cpa=1000.0, d=1200.0, v=55.0)
    res = run(W0, moving, low)
    assert res["verdict"] == qh.UNHEARD and res["injected"] == "whole 2/2"
    assert min(res["z_tone"]) >= ST.z
    flat = track(t_cpa=1000.0, d=2000.0, v=30.0)                        # 60-90 Hz moves < 0.1 Hz/s here
    res = run(W0, flat, low)
    assert res["verdict"] == qh.MASKED and res["why"] == "a test tone would not be found here"
    assert res["injected"] == "whole 0/2" and max(res["z_tone"]) < ST.z
    W = W0.copy()
    draw(W, f, t, flat, MIC, 60.0, level_db=10.0, harmonics=(1,))       # a real tone there: steady removal erases it
    assert run(W, flat, low)["verdict"] != qh.HEARD


def test_test_tone_level_matters(clean):
    """The tone is drawn at HEARD_INJECT_DB: at the level of the noise it is not found (masked), at 8 dB it is."""
    W0, f, t = clean
    tr = track(t_cpa=1000.0)
    faint = qh.Settings(**{**ST.__dict__, "inject_db": 2.0})
    assert judge(W0, f, t, tr)["verdict"] == qh.UNHEARD
    res = judge(W0, f, t, tr, st=faint)
    assert res["verdict"] == qh.MASKED and res["injected"].endswith("0/5")


# ---- 4. every pass ------------------------------------------------------------------------------------------------

def circling(t_first=420.0, R=9000.0, cx=9800.0, v=60.0, h=600.0, drift=0.2, dt=4.0, t_end=1800.0):
    """An aircraft flying a 9 km circle whose near side passes 0.8 km from the microphone, nearest at t_first
    (recording s), about once every 940 s. The circle drifts away at `drift` m/s, so the first pass is the closest."""
    t = np.arange(0.0, t_end + 1e-6, dt)
    w = v / R
    th = np.pi + w * (t - t_first)
    c = cx + drift * t
    X = np.stack([c + R * np.cos(th), R * np.sin(th), np.full(len(t), h)], axis=1)
    V = np.stack([drift - R * w * np.sin(th), R * w * np.cos(th), np.zeros(len(t))], axis=1)
    return REC0 + t, X, V


def test_passes_lists_every_range_minimum_of_a_circling_track():
    t, X, _ = circling()
    ps = qh.passes(t, X, MIC, REC0, 3000.0, QUIET)
    assert [round(p["heard"] / 10) for p in ps] == [42, 137]             # two laps, both heard in quiet time
    assert ps[0]["r"] < ps[1]["r"] and not any(p["edge"] or p["hidden"] for p in ps)
    assert qh.closest_pass(t, X, MIC, REC0, 3000.0, QUIET)["heard"] == ps[0]["heard"]   # the first build's one
    assert qh.passes(t, X, MIC, REC0, 3000.0, [(900.0, 1000.0)]) == []   # neither stay in range is in quiet time


def test_circling_airframe_heard_once_and_missed_once_is_unheard(clean):
    """The closest pass is heard, the next one is not: the first build excused the airframe by its closest pass;
    now the second pass is tested too, and the airframe counts as unheard."""
    W0, f, t = clean
    tr = circling()
    W = W0.copy()
    draw(W, f, t, tr, MIC, 100.0, level_db=10.0, when=lambda x: x < 900.0)   # engine heard on the first lap only
    hm = qh.build_map(W, f, t)
    trs, axes = flat_tracks([(4, tr, 3000.0)])
    lst = qh.check_spot(trs, np.arange(len(trs.t)), MIC, axes, REC0, REC_LEN, hm, QUIET, base.null_ok(hm), ST)
    assert len(lst) == 1 and lst[0]["row"] == 4
    assert [p["verdict"] for p in lst[0]["passes"]] == [qh.HEARD, qh.UNHEARD]
    assert lst[0]["verdict"] == qh.UNHEARD and lst[0]["heard"] == pytest.approx(1366.0, abs=3.0)
    assert not qh.pair_verdict([c["verdict"] for c in lst])[1]
    W = W0.copy()
    draw(W, f, t, tr, MIC, 100.0, level_db=10.0)                              # heard on both laps: excused
    hm = qh.build_map(W, f, t)
    lst = qh.check_spot(trs, np.arange(len(trs.t)), MIC, axes, REC0, REC_LEN, hm, QUIET, base.null_ok(hm), ST)
    assert [p["verdict"] for p in lst[0]["passes"]] == [qh.HEARD, qh.HEARD] and lst[0]["verdict"] == qh.HEARD


def test_pass_at_a_track_end_no_longer_hides_the_others(clean):
    """The closest pass is at the end of the data (skipped); the airframe's other pass is still tested."""
    W0, f, t = clean
    tr = circling()
    t_c = heard_time(tr[0], tr[1])                                            # the first, closest pass
    keep = tr[0] >= REC0 + t_c - 1.0                                          # the data start at its closest approach
    cut = tuple(a[keep] for a in tr)
    hm = qh.build_map(W0, f, t)
    trs, axes = flat_tracks([(4, cut, 3000.0)])
    lst = qh.check_spot(trs, np.arange(len(trs.t)), MIC, axes, REC0, REC_LEN, hm, QUIET, base.null_ok(hm), ST)
    assert [(p["verdict"], p["edge"]) for p in lst[0]["passes"]] == [(qh.SKIPPED, True), (qh.UNHEARD, False)]
    assert lst[0]["verdict"] == qh.UNHEARD


def test_passes_on_both_sides_of_a_hole_in_the_data(clean):
    """A piece with a hole in its samples (above the height limit, or no coverage): both stretches are searched."""
    W0, f, t = clean
    tr = circling()
    hole = (tr[0] > REC0 + 800.0) & (tr[0] < REC0 + 900.0)
    cut = tuple(a[~hole] for a in tr)
    trs, axes = flat_tracks([(4, cut, 3000.0)])
    assert len(trs.runs(0, 0, len(trs.t) - 1)) == 2
    hm = qh.build_map(W0, f, t)
    lst = qh.check_spot(trs, np.arange(len(trs.t)), MIC, axes, REC0, REC_LEN, hm, QUIET, base.null_ok(hm), ST,
                        stop_at=None)
    assert [round(p["heard"] / 10) for p in lst[0]["passes"]] == [42, 137]


def test_stop_at_still_counts_airframes_not_passes(clean):
    """Two silent passes of one airframe are one unheard airframe: QUIET_MIN_UNHEARD = 2 does not reject on them."""
    W0, f, t = clean
    hm = qh.build_map(W0, f, t)
    trs, axes = flat_tracks([(4, circling(), 3000.0)])
    lst = qh.check_spot(trs, np.arange(len(trs.t)), MIC, axes, REC0, REC_LEN, hm, QUIET, base.null_ok(hm), ST,
                        stop_at=2)
    assert len(lst) == 1 and lst[0]["verdict"] == qh.UNHEARD
    assert [p["verdict"] for p in lst[0]["passes"]] == [qh.UNHEARD, ""]       # decided at the first silent pass
    assert qh.pair_verdict([c["verdict"] for c in lst], min_unheard=2)[1]


# ---- 5. "unknown" jets ------------------------------------------------------------------------------------------

def test_unknown_aircraft_faster_than_186_mps_are_left_out():
    assert pytest.approx(186.0) == common.UNKNOWN_JET_GS
    start, length = np.array([0, 5, 10, 15]), np.array([5, 5, 5, 3])
    pts = np.full((18, 9), np.nan)
    pts[0:5, 5] = [400, 420, 150, 430, 440]               # knots: a jet with no type code (median 420 kt)
    pts[5:10, 5] = [300, 310, 330, 320, np.nan]           # a fast turboprop-like unknown: 315 kt = 162 m/s
    pts[10:15, 5] = [450, 460, 470, 480, 490]             # a typed jet: not "unknown", not this guard's business
    gs = qh.median_speeds(start, length, pts, [0, 1, 2, 3]) * 0.514444
    assert np.isnan(gs[3])                                 # no speeds broadcast
    cls = np.array(["unknown", "unknown", "jet", "unknown"])
    assert qh.fast_unknown(cls, gs, common.UNKNOWN_JET_GS).tolist() == [True, False, False, False]


# ---- 2. overrides -----------------------------------------------------------------------------------------------

NAMES = ["QUIET_MODE", "HEARD_Z", "EVENT_EXEMPT_S", "QUIET_WORKERS", "HEARD_TYPO", "EVENT_EXEMPT", "MY_QUIET_MODE",
         "QUIETMODE", "EVENT_EXEMPT_S2", "PATH"]


def test_frozen_overrides_names_every_quiet_setting():
    env = dict.fromkeys(NAMES, "1")
    assert common.frozen_overrides(env) == ["EVENT_EXEMPT_S", "HEARD_TYPO", "HEARD_Z", "QUIET_MODE", "QUIET_WORKERS"]
    assert common.frozen_overrides({}) == []
    assert common.frozen_overrides() == []                 # conftest clears them: tests run on the defaults


def test_step3_logs_and_refuses_overrides(monkeypatch, capsys):
    import step3_quiet
    assert step3_quiet.overrides_text() == ""
    monkeypatch.setenv("HEARD_Z", "4")
    monkeypatch.setenv("EVENT_EXEMPT_S", "120")
    assert step3_quiet.overrides_text() == "EVENT_EXEMPT_S=120, HEARD_Z=4"
    monkeypatch.setenv("FROZEN", "1")
    with pytest.raises(SystemExit, match="FROZEN=1"):
        step3_quiet.main()                                 # before it reads anything
    assert "settings overridden from the environment: EVENT_EXEMPT_S=120, HEARD_Z=4" in capsys.readouterr().out


FAKE = """#!/bin/bash
echo "$*" >> "$FAKE_LOG"
exit 0
"""


def _run_sh(tmp_path, extra):
    py = tmp_path / "fakepy"
    py.write_text(FAKE)
    py.chmod(0o755)
    log = tmp_path / "calls.log"
    (tmp_path / "walk").mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("ANSWER_KEY", "REC_ROOT", "RECORDING", "FROZEN")}
    env.update(WALK_DATA=str(tmp_path / "walk"), PYTHON=str(py), FAKE_LOG=str(log), **extra)
    r = subprocess.run(["bash", str(US / "run.sh"), "R", "audio.flac", "2024-04-06"], env=env, cwd=tmp_path,
                       capture_output=True, text=True)
    return r, (log.read_text().splitlines() if log.exists() else [])


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_run_sh_refuses_overrides_when_frozen(tmp_path):
    r, calls = _run_sh(tmp_path, dict.fromkeys(NAMES[:-1], "1") | {"FROZEN": "1"})
    assert r.returncode == 2 and calls == []
    listed = r.stderr.split("overrides frozen settings: ")[1].split("unset")[0].split()
    assert listed == common.frozen_overrides(dict.fromkeys(NAMES, "1"))       # the same names as common.py
    r, calls = _run_sh(tmp_path, {"FROZEN": "1"})                             # frozen and clean: runs
    assert r.returncode == 0 and calls
    r, calls = _run_sh(tmp_path, {"HEARD_Z": "4"})                            # an experiment, not frozen: runs
    assert r.returncode == 0 and calls


# ---- 3. the audit tool's suite clips -----------------------------------------------------------------------------

def test_audit_reads_dev_truth_for_dev_clips_only(tmp_path):
    import quiet_audit
    truth = tmp_path / "truth.json"
    truth.write_text(json.dumps({"TS03": {"lat": 1.5, "lon": -2.5, "rec_start_utc": 1000.0}}))
    assert quiet_audit.suite_site("TS03", str(truth)) == (1.5, -2.5, None, 1000.0)
    with pytest.raises(SystemExit, match="no entry"):
        quiet_audit.suite_site("TS05", str(truth))
    for clip in ("TS07", "TS20", "oyster_bay"):
        with pytest.raises(SystemExit, match="sealed"):
            quiet_audit.suite_site(clip, str(truth))
    with pytest.raises(SystemExit, match="DEV_TRUTH"):
        quiet_audit.suite_site("TS01", None)
    with pytest.raises(SystemExit, match="inside the repository"):              # custody: never read from git
        quiet_audit.suite_site("TS01", str(REPO / "no_such_truth.json"))
    truth.write_text(json.dumps({"TS03": {"lat": 1.5, "lon": -2.5, "rec_start_utc": 1000.0},
                                 "TS09": {"lat": 0, "lon": 0, "rec_start_utc": 0}}))
    with pytest.raises(SystemExit, match="outside the dev set"):
        quiet_audit.suite_site("TS03", str(truth))


def test_on_time_block_alone_scores_as_among_the_null_blocks():
    """_scores runs on any stack of blocks: the test tone's on-time block alone scores as it would among the null's."""
    W0, f, t = noise(3)
    hm = qh.build_map(W0, f, t)
    on, starts, L, _, _ = _window(hm, track(t_cpa=1000.0))
    nrow = hm.cum.shape[1]
    sb, sr = hm.cum.strides
    B = as_strided(hm.cum, shape=(len(hm.cum) - L, L + 1, nrow), strides=(sb, sb, sr),
                   writeable=False)[np.concatenate([[on], starts])]
    use = np.zeros(121, bool)
    use[20:100] = True
    shifts = np.zeros((1, 121), int)
    kw = dict(shifts=shifts, use=use, nh=60, ns=6, step=2, lo=100, hi=nrow - 10, nf=300, harm=[(140, 200), (222, 100)],
              n_pre=40, n_post=40, half_ok=True)
    T_all, best_all = qh._scores(B, **kw)
    T_on, best_on = qh._scores(B[:1], **kw)
    assert T_on[0] == T_all[0] and best_on == best_all
