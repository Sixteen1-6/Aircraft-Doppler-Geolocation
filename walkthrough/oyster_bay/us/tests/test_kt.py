"""v3.2 PR-5b, mode K (PLAN_v3.2 §1.2 steps 1-3): K's admission rule and hold-out groups (kt_fits.py), the patches a
seed lays beside each candidate track (kt_seed.py), and mode K end to end on a synthetic one-fly-over recording
(kt_world.py, kt_e2e.py): the picker stopped, and K still produces finalists. No ADS-B day, no network."""
import inspect
import json
import os
import subprocess
import sys

import kt_score
import kt_seed
import kt_world
import numpy as np
import pick_events
import pytest
import step2_pairs
from conftest import US, write_recording

import common

from afg import physics
from afg.geo import latlon_to_local_en

import kt_fits
import modes
import settings

T0 = kt_world.REC0


def fit(t, v=60.0, d=1500.0, f0=100.0, rms=0.2, n_eff=40.0, **kw):
    return {"t_cpa_rx": t, "v": v, "d": d, "f0": f0, "rms_hz": rms, "n_eff": n_eff,
            "sigma": {"t_cpa_rx": 0.5, "v": 1.0, "d": 30.0, "f0": 0.05}, **kw}


def write_box(work, tag, f, name="syn", points=60):
    """The picker's files for one box: work/NAME.TAG.json (an afg fit file) and .csv (its trace)."""
    cons = {"t_rec": f["t_cpa_rx"], "t_tol": 4.0, "v_min": f["v"] * 0.76, "v_max": f["v"] * 1.24, "k_min": 1.5,
            "k_max": 3.1, "d_min": 600.0, "d_max": 3700.0, "f0": f["f0"]}
    (work / f"{name}.{tag}.json").write_text(json.dumps({"name": tag, "fit": f, "constraints": cons}))
    (work / f"{name}.{tag}.csv").write_text("t,f\n" + "".join(f"{f['t_cpa_rx'] + k:.1f},100\n" for k in range(points)))


def candidates(work, rows, name="syn"):
    (work / f"{name}.candidates.json").write_text(json.dumps({"name": name, "candidates": rows}))


# ---- admission (kt_fits.admit_reasons, load_fits) -------------------------------------------------------------------

def test_admission_keeps_a_1_5_percent_residual_fit_and_drops_junk(tmp_path):
    """K has no residual cut and ignores afg's implausible flags (PLAN_v3.2 PR-5); its junk guards drop a fit fitted
    near the speed of sound, at d's bound, with too few points or too few effective points."""
    good = fit(500.0, rms=1.5)                                    # 1.5 % of its pitch: mode A's picker drops it
    assert pick_events.drop_reasons({"fit": good, "implausible": ["v=..."]}, 60) == ["implausible", "residual 1.5 %"]
    assert kt_fits.admit_reasons(good, 60) == []
    junk = fit(900.0, v=0.7 * settings.C, d=60000.0, n_eff=3.0)
    assert kt_fits.admit_reasons(junk, 12) == ["n_eff 3.0 < 8", "speed 240 m/s >= 0.5 c",
                                               "distance 60000 m at the fit's bound", "12 points"]
    assert kt_fits.admit_reasons(fit(1.0, d=5.0), 60) == ["distance 5 m at the fit's bound"]
    assert kt_fits.admit_reasons(fit(1.0, n_eff=8.0), 25) == []                  # the edges are admitted
    assert kt_fits.admit_reasons(fit(1.0, n_eff=7.99), 25) == ["n_eff 8.0 < 8"]
    assert kt_fits.admit_reasons(fit(1.0, n_eff=None), 25) == ["n_eff None < 8"]
    assert kt_fits.admit_reasons(fit(1.0, v=float("nan")), 60) == ["not finite"]
    work = tmp_path / "work"
    work.mkdir()
    for tag, f in (("c1", fit(300.0)), ("c2", good), ("c4", fit(303.0, v=63.0)), ("c5", junk)):
        write_box(work, tag, f)
    candidates(work, [{"tag": "c1", "status": "kept", "fit": fit(300.0), "points": 60},
                      {"tag": "c2", "status": "dropped", "drop": ["implausible", "residual 1.5 %"], "fit": good,
                       "points": 60},
                      {"tag": "c4", "status": "dropped", "fit": fit(303.0, v=63.0), "points": 60},   # c1's harmonic
                      {"tag": "c5", "status": "dropped", "fit": junk, "points": 12},
                      {"tag": "c6", "status": "failed", "error": "x"}])
    fits, dropped = kt_fits.load_fits({"name": "syn", "events": []}, tmp_path, work, "syn")
    assert [(f["name"], f["source"]) for f in fits] == [("c1", "kept"), ("c2", "admitted")]
    assert fits[1]["constraints"]["name"] == "c2" and fits[1]["points"] == 60
    assert {d["tag"]: d["why"][0] for d in dropped} == {"c4": "same pass as one already taken", "c5": "n_eff 3.0 < 8",
                                                        "c6": "no fit"}


def test_kept_fits_come_from_the_config_when_there_is_one(tmp_path):
    """With a config.json the picker's kept fits are its events and hold-outs (with their fit files), and a
    candidates.json row marked kept is not taken twice."""
    rec = write_recording(tmp_path / "recs", "syn")
    work = tmp_path / "work"
    work.mkdir()
    write_box(work, "c9", fit(1800.0, rms=1.2))
    candidates(work, [{"tag": "c1", "status": "kept", "fit": fit(600.0), "points": 60},
                      {"tag": "c9", "status": "dropped", "fit": fit(1800.0, rms=1.2), "points": 60}])
    cfg = json.loads((rec / "config.json").read_text())
    fits, dropped = kt_fits.load_fits(cfg, rec, work, "syn")
    assert [(f["name"], f["source"]) for f in fits] == [("E1", "kept"), ("E2", "kept"), ("H1", "kept"),
                                                        ("c9", "admitted")]
    assert fits[0]["trace_csv"] == str(rec / "E1.csv") and dropped == []
    fits, _ = kt_fits.load_fits(cfg, rec, work, "other")                  # another recording's candidates: unread
    assert [f["name"] for f in fits] == ["E1", "E2", "H1"]


def test_fit_d_bounds_are_afgs():
    src = inspect.getsource(physics.fit_linear)
    lo, hi = settings.FIT_D_BOUNDS
    assert f"lo = [0.5 * f.min(), 1.0, {lo}, t.min() - 600]" in src
    assert f"hi = [2.0 * f.max(), 0.85 * c, {hi}, t.max() + 600]" in src


def test_k_settings():
    assert settings.K_GROUP_GAP == 2 * settings.HOLD_TOL == 30.0
    assert settings.K_TOP_PLANES == settings.TOP_PAIRS
    assert inspect.signature(physics.search_constraints).parameters["nsig"].default == settings.K_NSIG_T
    assert settings.K_MIN_NEFF == 8.0 and settings.K_V_MAX_C == 0.5


# ---- hold-out groups ------------------------------------------------------------------------------------------------

def test_grouping_merges_two_detections_10_s_apart():
    fits = [{"name": n, "fit": fit(t)} for n, t in (("a", 300.0), ("b", 310.0), ("c", 400.0), ("d", 900.0))]
    assert not pick_events.same_pass(fits[1]["fit"], [fits[0]])      # 10 s apart: two detections, not one pass
    assert kt_fits.group_holdouts(fits) == [[0, 1], [2], [3]]
    chain = [{"name": n, "fit": fit(t)} for n, t in (("x", 350.0), ("y", 300.0), ("z", 325.0), ("w", 380.01))]
    assert kt_fits.group_holdouts(chain) == [[1, 2, 0], [3]]            # windows overlap in a chain; 30.01 s apart
    assert kt_fits.group_holdouts([]) == []
    assert kt_fits.shift_group([300.0, 310.0], 120.0) == [420.0, 430.0]    # one shared shift for the group


# ---- patches (kt_seed.seed_patches) ---------------------------------------------------------------------------------

def _day():
    tr = kt_world.TRUE
    planes = [("t00", kt_world.straight(tr["t_rec"], tr["v"], tr["trk"], tr["r_side"], tr["h"])),
              ("fast", kt_world.straight(tr["t_rec"], 120.0, 0.0, 1500.0, 400.0)),       # outside the speed window
              ("gone", kt_world.straight(tr["t_rec"] + 400.0, 60.0, 30.0, -1500.0, 400.0, t_span=150.0)),  # not
                                                                                       # airborne at the heard time
              ("twin", kt_world.straight(tr["t_rec"], 62.0, 200.0, -1800.0, 500.0))]          # another candidate
    z, cls = kt_world.cache(planes)
    S = common.resample(z, cls, ("prop",))
    return S, S["h"] - settings.GEOID_N                        # flat ground at sea level: hagl = h - GEOID_N


E = {"t_rec": 300.0, "t_tol": 4.0, "v_min": 48.0, "v_max": 74.0, "k_min": 1.8, "k_max": 2.9, "d_min": 700.0,
     "d_max": 3700.0, "f0": 100.0}


def _site_in_patch(S, P, Q, row_fid, site=(kt_world.LAT, kt_world.LON)):
    """The true site's (along, across) from the true plane's patch on its left, and that patch's spot ranges."""
    k = [i for i in range(len(P["fid"])) if P["fid"][i] == row_fid and P["side"][i] > 0]
    assert len(k) == 1
    k = k[0]
    de, dn = latlon_to_local_en(site[0], site[1], P["lat"][k], P["lon"][k])
    tr = P["trk"][k]
    along, across = de * np.sin(tr) + dn * np.cos(tr), -de * np.cos(tr) + dn * np.sin(tr)
    m = Q["patch"] == k
    spot = np.min(np.hypot(*latlon_to_local_en(Q["lat"][m], Q["lon"][m], site[0], site[1])))
    return along, across, P["half"][k], (P["r_lo"][k], P["r_hi"][k]), spot


def test_the_true_planes_patch_contains_the_true_site():
    S, hagl = _day()
    idx, th = step2_pairs.pick(S, E, hagl, step2_pairs.prefilter(S, E))
    tau, sig3 = 3.0, 1.5
    for err in (0.0, 3.0, -3.0):                             # the given start off by up to tau
        P, Q, cnt = kt_seed.seed_patches(S, hagl, idx, th, E, sig3, T0 + err, tau)
        fids = set(P["fid"].tolist())
        true_fid = int(np.flatnonzero(S["src"] == 0)[0])
        assert true_fid in fids and cnt["planes"] == 2 and cnt["patches"] == 4     # t00 and twin, both sides
        assert int(np.flatnonzero(S["src"] == 1)[0]) not in fids          # too fast
        assert int(np.flatnonzero(S["src"] == 2)[0]) not in fids          # landed before it
        along, across, half, (rlo, rhi), spot = _site_in_patch(S, P, Q, true_fid)
        assert abs(along) <= half and rlo <= across <= rhi, (err, along, across, half, rlo, rhi)
        assert half == pytest.approx(60.0 * (tau + sig3), rel=1e-6)                  # 2 v (tau + 3 sigma_t) long
        assert spot <= np.hypot(settings.NODE_STEP, settings.NODE_STEP) / 2          # spots at most NODE_STEP apart
        assert cnt["spots"] == len(Q["lat"]) and set(Q["patch"]) == set(range(cnt["patches"]))
    P, Q, cnt = kt_seed.seed_patches(S, hagl, idx, th, E, sig3, T0 + 30.0, tau)      # a clock 30 s off: the patch
    along, across, half, _, spot = _site_in_patch(S, P, Q, true_fid)                 # moves 30 v along the track
    assert along == pytest.approx(-30.0 * 60.0, abs=30.0) and abs(along) > half and spot > 1000.0


def test_patch_geometry_is_the_slant_window():
    """Across the track a patch runs from sqrt(d_lo^2 - h^2) to sqrt(d_hi^2 - h^2), d's window at the plane's own
    speed (step 2's strip windows), on both sides, and a region drops the spots outside it."""
    S, hagl = _day()
    idx, th = step2_pairs.pick(S, E, hagl, step2_pairs.prefilter(S, E))
    P, Q, cnt = kt_seed.seed_patches(S, hagl, idx, th, E, 1.5, T0, 3.0)
    for k in range(cnt["patches"]):
        gs, h = P["gs"][k], P["hagl"][k]
        dlo, dhi = max(gs ** 2 / E["k_max"], E["d_min"]), min(gs ** 2 / E["k_min"], E["d_max"])
        assert P["r_lo"][k] == pytest.approx(np.sqrt(dlo ** 2 - h ** 2))
        assert P["r_hi"][k] == pytest.approx(np.sqrt(dhi ** 2 - h ** 2))
        m = Q["patch"] == k
        assert np.all(np.sign(Q["across"][m]) == P["side"][k])
        assert np.allclose(Q["d"][m], np.hypot(Q["across"][m], h))
        assert np.allclose(Q["t_cpa"][m], P["t_c"][k] + Q["along"][m] / gs)
    region = [kt_world.LAT - 0.005, kt_world.LON - 0.2, kt_world.LAT + 0.2, kt_world.LON + 0.2]   # north of the site
    _, Q2, c2 = kt_seed.seed_patches(S, hagl, idx, th, E, 1.5, T0, 3.0, region)
    assert 0 < c2["spots"] < cnt["spots"] and c2["spots_outside_region"] == cnt["spots"] - c2["spots"]
    assert np.all((Q2["lat"] >= region[0]) & (Q2["lat"] <= region[2]))


def test_three_sigma_falls_back_to_t_tol():
    assert kt_seed.three_sigma_t({"t_tol": 4.0}, {"sigma": {"t_cpa_rx": 0.5}}) == 1.5
    assert kt_seed.three_sigma_t({"t_tol": 4.0}, {"sigma": {"t_cpa_rx": float("nan")}}) == 4.0


def test_top_planes_and_clock():
    cs = np.array([1.0, 5.0, -np.inf, 3.0, 4.0])
    assert kt_score.top_planes(cs, np.array([7, 7, 8, 9, 9]), np.zeros(5, int), 5) == [(0, 7), (0, 9)]
    assert kt_score.top_planes(cs, np.array([7, 7, 8, 9, 9]), np.zeros(5, int), 1) == [(0, 7)]
    assert kt_score.in_clock({"rec_start_utc": T0 + 7.0}, T0, 3.0)
    assert not kt_score.in_clock({"rec_start_utc": T0 - 7.01}, T0, 3.0)


# ---- the K folder and the steps -------------------------------------------------------------------------------------

def test_steps_2_to_5_refuse_mode_k():
    modes.not_in_k(None, "step2_pairs.py")
    modes.not_in_k({"mode": "C"}, "step2_pairs.py")
    with pytest.raises(SystemExit, match=r"kt_seed\.py and kt_score\.py"):
        modes.not_in_k({"mode": "K"}, "step4_score.py")
    for f in ("step2_pairs.py", "step3_quiet.py", "step4_score.py", "step5_holdout.py"):
        head = (US / f).read_text().split("\ndef main():\n", 1)[1].splitlines()[:2]
        assert any(ln.strip().startswith(f'not_in_k(RUN, "{f}")') for ln in head), f   # main's first lines


def test_k_folders_are_not_mode_as_outputs(tmp_path):
    """A K folder made before mode A wrote anything (the picker stopped) does not make A's folder look old."""
    (tmp_path / "K-0123456789ab").mkdir()
    (tmp_path / "K-0123456789ab" / "k_base.json").write_text("{}")
    assert not common._has_outputs(tmp_path)
    (tmp_path / "pairs.npz").write_text("x")
    assert common._has_outputs(tmp_path)


def test_k_base_stands_in_for_a_missing_config(tmp_path):
    w = kt_world.build(tmp_path / "w", n_traffic=0)
    env = dict(os.environ, WALK_DATA=str(w["walk"]))
    r = subprocess.run([sys.executable, "modes.py", "kbase", str(w["inputs"]), "--name", "syn", "--date", "2024-01-01",
                        "--spec", str(w["work"] / "syn.spec.npz"), "--boxes", str(w["work"] / "syn.boxes.json"),
                        "--repo", str(w["root"])], cwd=US, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    salt = modes.kc_salt(w["walk"])
    tag = f"K-{modes.input_hash(modes.load(w['inputs']), salt)}"
    base = json.loads((w["walk"] / "us" / "syn" / tag / "k_base.json").read_text())
    assert base["name"] == "syn" and base["rec_len"] == kt_world.REC_LEN and base["spec"] == "work/syn.spec.npz"
    assert base["events"] == [] and base["detections"] == [[260.0, 330.0]] and base["date"] == "2024-01-01"
    assert (w["walk"] / "us" / "syn" / tag / "VERSION").read_text().startswith("v3.2")
    got = modes.k_base(w["rec"], w["walk"], {"INPUTS": str(w["inputs"])})
    assert got == base
    c = tmp_path / "c.json"
    c.write_text(json.dumps({"start_utc": T0, "tol_s": 60}))
    with pytest.raises(SystemExit, match="mode C searches pairs"):
        modes.k_base(w["rec"], w["walk"], {"INPUTS": str(c)})
    with pytest.raises(SystemExit, match="no mode K base"):
        modes.k_base(w["rec"], tmp_path / "other_walk", {"INPUTS": str(w["inputs"])})
    code = "import common, json; print(json.dumps([common.CFG['name'], common.RUN['mode'], str(common.WORK)]))"
    r = subprocess.run([sys.executable, "-c", code], cwd=US, capture_output=True, text=True,
                       env=dict(env, RECORDING=str(w["rec"]), INPUTS=str(w["inputs"])))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["syn", "K", str((w["walk"] / "us" / "syn" / tag).resolve())]
    r = subprocess.run([sys.executable, "-c", code], cwd=US, capture_output=True, text=True,
                       env={k: v for k, v in env.items() if k not in ("INPUTS", "INPUTS_MODE")} | {
                           "RECORDING": str(w["rec"])})
    assert r.returncode != 0 and "config.json" in r.stderr                     # mode A still needs its config


def test_mode_k_on_a_one_fly_over_recording_produces_finalists(tmp_path):
    """The picker kept one fly-over and stopped ("the search needs two"): mode A has nothing to search. Mode K seeds a
    search with that one fit and, with the start known to 3 s (given 2 s off), puts finalists on the true plane next
    to the true site (along the track only as well as the clock allows: +-v (tau + CLOCK_SLACK))."""
    w = kt_world.build(tmp_path / "w")
    r = subprocess.run([sys.executable, str(US / "tests" / "kt_e2e.py"), str(w["root"])], cwd=US, capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    work = next((w["walk"] / "us" / "syn").glob("K-*"))
    seeds = json.loads((work / "seeds_k.json").read_text())
    assert [f["name"] for f in seeds["fits"]] == ["c1"] and seeds["groups"] == [["c1"]]
    assert {d["tag"] for d in seeds["dropped"]} == {"c2", "c3"}
    assert seeds["seeds"][0]["spots"] > 0 and "spots" in r.stdout
    P = np.load(work / "patches_k.npz")
    true = P["row"] == 0                                          # the true plane's cache row
    assert true.any() and set(P["side"][true]) == {-1.0, 1.0}
    d = np.hypot(*latlon_to_local_en(P["lat"][true], P["lon"][true], kt_world.LAT, kt_world.LON))
    assert d.min() <= np.hypot(settings.NODE_STEP, settings.NODE_STEP) / 2      # a spot of its patch at the site
    ranked = json.loads((work / "ranked_k.json").read_text())
    fin = ranked["finalists"]
    assert fin and all(f["seed"] == "c1" and f["window"] == "given" for f in fin)
    assert all(abs(f["rec_start_utc"] - (T0 + 2.0)) <= 3.0 + settings.CLOCK_SLACK for f in fin)
    assert all(f["trace_check"]["consistent"] is True for f in fin)
    tf = [f for f in fin if f["hex"] == "t00"]
    dist = [float(np.hypot(*latlon_to_local_en(f["lat"], f["lon"], kt_world.LAT, kt_world.LON))) for f in tf]
    assert min(dist) <= 60.0 * (3.0 + settings.CLOCK_SLACK) + 200.0, dist
    assert ranked["run"]["mode"] == "K" and ranked["seeds"][0]["finalists"] == len(fin)
    assert not (w["walk"] / "us" / "syn" / "ranked.json").exists()             # nothing written into mode A's folder
