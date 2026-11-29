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


def _run(tol=60.0, alts=()):
    return modes.select_run(modes.validate({"start_utc": T0, "tol_s": tol, "alternatives": list(alts)}))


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
    assert "TODO(PLAN_v3.2 PR-5c)" in modes.pr5c_hook.__doc__
