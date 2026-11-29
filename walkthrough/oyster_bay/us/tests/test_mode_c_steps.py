"""v3.2 PR-5a, mode C in steps 4 and 5: the given clock reaches afg's scorer (cfg["clock"] = (start, tau +
CLOCK_SLACK)) only in mode C, and step 5 keeps the finalists inside the windows, says which one each used, and
leaves the rest to PR-5c's hook. Mode A passes no clock and filters nothing. Values: choice."""
import json

import numpy as np
import pytest
import step4_score as s4
import step5_holdout as s5

import modes
import settings

T0 = float(np.datetime64("2024-01-01T12:00:00", "s").astype("int64"))
SALT = bytes(16)                         # a fixed test salt (kc_salt makes a random one per WALK_DATA)


def _run(tol=60.0, alts=()):
    return modes.select_run(modes.validate({"start_utc": T0, "tol_s": tol, "alternatives": list(alts)}), salt=SALT)


@pytest.fixture
def scored(monkeypatch):
    seen = []

    def fake_score_point(model, spec, evs, obs, fids, tcs, cfg, *a):
        seen.append(cfg)
        return {"total": 1.0}
    monkeypatch.setattr(s4, "score_point", fake_score_point)
    cand = np.zeros(3, s4.CAND_DTYPE)
    cand["lat"], cand["lon"] = 38.0, -97.0
    monkeypatch.setattr(s4, "G", {"model": None, "spec": None, "evs": [], "cand": cand,
                                  "cfg": s4.make_cfg(False, 60.0, 4.0, settings.F_REL, (1, 2))})
    return seen


def test_mode_a_coarse_pass_has_no_clock(scored):
    s4._coarse([0, 1, 2])
    assert all(c is s4.G["cfg"] for c in scored) and "clock" not in s4.G["cfg"]


def test_mode_c_coarse_pass_scores_each_spot_on_its_windows_clock(scored):
    run = _run(alts=[{"offset_s": 3600.0, "why": "DST"}])
    clocks = modes.scorer_clocks(modes.clock_windows(run))
    assert clocks == [(T0, 60.0 + settings.CLOCK_SLACK), (T0 + 3600.0, 60.0 + settings.CLOCK_SLACK)]
    s4.G.update(cfgs=[dict(s4.G["cfg"], clock=c) for c in clocks], cwin=np.array([1, 0, 1]))
    s4._coarse([0, 1, 2])
    assert [c["clock"] for c in scored] == [clocks[1], clocks[0], clocks[1]]
    assert all({k: v for k, v in c.items() if k != "clock"}.keys() == s4.G["cfg"].keys() for c in scored)


def test_mode_c_fine_pass_passes_the_clock(monkeypatch):
    got = []

    def fake(sub, *a, **kw):
        got.append((len(sub), a[-1], kw))
        return [], None, None
    monkeypatch.setattr(s4, "score_candidates", fake)
    cand = np.zeros(4, s4.CAND_DTYPE)
    monkeypatch.setattr(s4, "G", {"cand": cand, "pi": np.array([0, 0, 1, 2]), "R": None, "spec": None, "evs": [],
                                  "ter": None})
    s4._fine_clock((np.array([0, 2]), (T0, 64.0)))
    s4._fine(np.array([1]))
    assert got[0] == (3, settings.F_REL, {"clock": (T0, 64.0)})
    assert got[1] == (1, settings.F_REL, {})                  # mode A's call: no clock


# ---- step 5 ------------------------------------------------------------------------------------------------------

@pytest.fixture
def ranked(monkeypatch, tmp_path):
    hyps = [{"rec_start_utc": T0 + dt, "hex1": f"a{k}", "hex2": "b", "trace_check": {"consistent": True}}
            for k, dt in enumerate([0.0, 63.0, 65.0, 3590.0, 1800.0, -10.0])]
    (tmp_path / "ranked.json").write_text(json.dumps(hyps))
    monkeypatch.setattr(s5, "WORK", tmp_path)
    monkeypatch.setattr(s5, "FLY", [{"name": n} for n in ("E1", "E2", "H1")], raising=False)
    return hyps


def test_mode_a_finalists_take_no_window(ranked, monkeypatch):
    monkeypatch.setattr(s5, "RUN", None)
    monkeypatch.setattr(s5, "CLOCK", None)
    out = s5.finalists()
    assert [r["hex1"] for r in out] == [f"a{k}" for k in range(6)] and all("clock_window" not in r for r in out)


def test_mode_c_finalists_are_inside_a_window_and_name_it(ranked, monkeypatch, capsys):
    monkeypatch.setattr(s5, "RUN", _run(alts=[{"offset_s": 3600.0, "why": "DST"}]))
    monkeypatch.setattr(s5, "CLOCK", None)
    out = s5.finalists()
    assert [(r["hex1"], r["clock_window"]) for r in out] == [("a0", "given"), ("a1", "given"),
                                                             ("a3", "+3600 s (DST)"), ("a5", "given")]
    assert "4 of 6 consistent hypotheses start within one of the 2 clock window(s) (tol + 4 s)" in \
        capsys.readouterr().out


def test_mode_c_one_window_keeps_what_v31s_clock_keeps(ranked, monkeypatch):
    monkeypatch.setattr(s5, "RUN", None)
    monkeypatch.setattr(s5, "CLOCK", {"rec_start_utc": T0, "tol_s": 60.0})
    v31 = [r["hex1"] for r in s5.finalists()]
    monkeypatch.setattr(s5, "RUN", _run())
    monkeypatch.setattr(s5, "CLOCK", None)
    assert [r["hex1"] for r in s5.finalists()] == v31 == ["a0", "a1", "a5"]


def test_pr5c_hook_is_a_marked_no_op(capsys):
    hyps = [{"x": 1}]
    assert modes.pr5c_hook(_run(), hyps) is hyps
    assert "PR-5c" in capsys.readouterr().out
    assert "kt_evidence.py" in modes.pr5c_hook.__doc__ and "kt_verdict.py" in modes.pr5c_hook.__doc__


# ---- step 4's main(), the scorer stubbed (no spectrogram, no ADS-B day) ---------------------------------------------

class _Pool:
    """multiprocessing.Pool's stand-in: the same calls, in this process (so the stubs see them)."""

    def __init__(self, n):
        assert 1 <= n <= 4

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def map(self, f, items):
        return list(map(f, items))


def _step4(monkeypatch, tmp_path, run, wins, win=None):
    """step4_score.main() on three pairs, every afg call stubbed: returns (clock per coarse spot, pair of each spot,
    [(pairs, clock)] per fine group). Plane A of pair 0 implies start T0 - 605 s, pair 1 T0, pair 2 T0 - 1220 s."""
    from types import SimpleNamespace
    evs = s4.events()[0]
    off = np.array([-605.0, 0.0, -1220.0])
    d = np.full(3, 1000.0)
    t_a = T0 + evs[0]["t_rec"] - d / settings.C + off
    P = {"row_a": np.array([0, 2, 4]), "row_b": np.array([1, 3, 5]), "t_a": t_a, "t_b": t_a + 900.0, "d_a": d,
         "d_b": d, "lat": np.full(3, 38.0), "lon": np.full(3, -97.0), "strip": np.zeros(3), "strip_e": np.zeros(3),
         "strip_n": np.zeros(3), "cost": np.zeros(3), "dgap": np.zeros(3)}
    if win is not None:
        P["win"] = np.asarray(win, np.int64)
    np.savez(tmp_path / "pairs_quiet.npz", **P)
    owner = {f: (f, P["t_a"][f // 2] - 500.0 if f % 2 == 0 else P["t_b"][f // 2] - 500.0,
                 P["t_a"][f // 2] + 500.0 if f % 2 == 0 else P["t_b"][f // 2] + 500.0) for f in range(6)}
    coarse, fine = [], []

    def score_point(model, spec, evs_, obs, fids, tcs, cfg, *a):
        coarse.append(cfg.get("clock"))
        return {"total": 1.0 + fids[0]}

    def score_candidates(sub, *a, **kw):
        pairs = sorted({int(x) for x in s4.G["pi"][sub["node_id"]]})
        fine.append((pairs, kw.get("clock")))
        return [{"total": 1.0 + p, "trace_check": {"consistent": True}, "fid1": 2 * p, "fid2": 2 * p + 1,
                 "rec_start_utc": T0, "lat": 38.0, "lon": -97.0, "scales": 1.0} for p in pairs], None, None

    class Fl:
        hex = np.array([f"h{k}" for k in range(6)])

        def __init__(self, path):
            pass

        def label(self, f):
            return f"F{f}"

    ter = SimpleNamespace(prefetch=lambda la, lo: None, sample=lambda la, lo: np.zeros(np.shape(la)))
    for k, v in {"WORK": tmp_path, "RUN": run, "WINDOWS": wins, "G": {}, "Pool": _Pool, "TOP_PAIRS": 10,
                 "load_cache": lambda: ({"icao": np.array([f"i{k}" for k in range(6)])}, None),
                 "afg_tracks": lambda z, cls, win_, path: owner, "Flights": Fl,
                 "Resampled": lambda fl, dt: SimpleNamespace(n=0), "Terrain": lambda: ter,
                 "audio": SimpleNamespace(load_spec=lambda p: None, steady_view=lambda s, x: s),
                 "effective_delta_max": lambda evs_, x: 4.0, "CurveModel": lambda R, c: None,
                 "score_point": score_point, "score_candidates": score_candidates,
                 "trace_check": lambda *a: None, "rank_consistent": lambda r, n: r, "truth": lambda: None}.items():
        monkeypatch.setattr(s4, k, v)
    s4.main()
    pi = np.load(tmp_path / "coarse.npz")["pair"]
    return coarse, pi, fine


def test_step4_main_mode_c_scores_each_pair_on_the_window_step2_gave_it(monkeypatch, tmp_path):
    """Windows (T0, 600 s) and (T0 - 1220 s, 600 s): pair 0's plane A implies T0 - 605 s, nearest the given clock,
    but step 2 found both planes fit the other window only (win 1). Step 4 scores it on that window's clock, in the
    coarse pass and in its own fine group (a PR-5a review: plane A alone picked the given clock)."""
    run = _run(tol=600.0, alts=[{"offset_s": -1220.0, "why": "x"}])
    wins = modes.clock_windows(run)
    clocks = modes.scorer_clocks(wins)                     # sorted by start: [the alternative's, the given one's]
    assert clocks == [(T0 - 1220.0, 604.0), (T0, 604.0)]
    coarse, pi, fine = _step4(monkeypatch, tmp_path, run, wins, win=[1, 0, 1])
    want = {0: clocks[0], 1: clocks[1], 2: clocks[0]}
    assert len(coarse) == pi.size == 3 * (2 * settings.NODE_HALF + 1) ** 2
    assert all(c == want[int(p)] for c, p in zip(coarse, pi))
    assert sorted(fine) == [([0], clocks[0]), ([1], clocks[1]), ([2], clocks[0])]   # per-clock groups, one pair each
    assert json.loads((tmp_path / "ranked.json").read_text())[0]["flight1"] == "F4"


def test_step4_main_mode_c_needs_steps_2_window_per_pair(monkeypatch, tmp_path):
    run = _run()
    with pytest.raises(SystemExit, match="re-run step 2"):
        _step4(monkeypatch, tmp_path, run, modes.clock_windows(run))


def test_step4_main_mode_a_passes_no_clock(monkeypatch, tmp_path):
    coarse, _pi, fine = _step4(monkeypatch, tmp_path, None, ())
    assert coarse and all(c is None for c in coarse)
    assert [c for _, c in fine] == [None] * len(fine) and sorted(p for g, _ in fine for p in g) == [0, 1, 2]
