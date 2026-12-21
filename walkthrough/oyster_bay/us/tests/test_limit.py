"""The run limit (limit.py): decided from counts alone, the same on every machine and on a resumed run."""
import json

import numpy as np
import pytest
import step4_score as s4

import limit
from settings import RUN_COST_S, RUN_LIMIT_S

REC = 2400.0


def units(step, seconds):
    return int(seconds / RUN_COST_S[step])


def left(rec_len=REC, searches=1):
    """The predicted seconds free for a first search's counted work."""
    return RUN_LIMIT_S - limit.fixed_s(rec_len) - searches * RUN_COST_S["search"]


def test_a_search_that_fits_is_recorded(tmp_path, capsys):
    assert limit.check(tmp_path, "", "pairs", units("pairs", 10), REC)
    led = json.loads((tmp_path / "limit.json").read_text())
    assert led["searches"][""]["pairs"]["s"] == pytest.approx(10, abs=0.2) and led["predicted_s"] < RUN_LIMIT_S
    assert not (tmp_path / "stopped.json").exists() and "run limit" in capsys.readouterr().out


def test_a_first_search_past_the_limit_ends_the_run(tmp_path, capsys):
    assert not limit.check(tmp_path, "", "pairs", units("pairs", left() + 5), REC)
    s = json.loads((tmp_path / "stopped.json").read_text())
    assert s["reason"] == limit.TOO_MANY and s["verdict"].startswith("not located: too many flights to search (")
    assert f"VERDICT: {s['verdict']}" in capsys.readouterr().out
    assert limit.check(tmp_path, "", "pairs", 1, REC) and not (tmp_path / "stopped.json").exists()   # no stale marker


def test_a_later_search_is_left_out_and_not_counted(tmp_path):
    assert limit.check(tmp_path, "", "pairs", units("pairs", left(searches=2) - 5), REC)
    assert limit.check(tmp_path, "S2", "pairs", units("pairs", 1), REC)
    before = limit.total_s(limit.read(tmp_path), REC)
    assert not limit.check(tmp_path, "S2", "score", units("score", 20), REC)
    assert (tmp_path / "S2" / "skipped.json").exists() and not (tmp_path / "stopped.json").exists()
    led = limit.read(tmp_path)
    assert list(led["searches"]) == [""] and limit.total_s(led, REC) < before


def test_a_resumed_run_decides_the_same(tmp_path):
    for _ in range(3):                                    # the same steps again: their entries are replaced, not added
        assert limit.check(tmp_path, "", "pairs", units("pairs", 30), REC)
        assert limit.check(tmp_path, "", "quiet", 100, REC)
        assert limit.check(tmp_path, "", "score", 8100, REC)
        t = limit.total_s(limit.read(tmp_path), REC)
    assert t == pytest.approx(limit.fixed_s(REC) + RUN_COST_S["search"] + 30 + 100 * RUN_COST_S["quiet"]
                              + 8100 * RUN_COST_S["score"], abs=0.3)


def test_a_recording_too_long_to_search_says_so(tmp_path):
    long = (RUN_LIMIT_S - RUN_COST_S["fixed"]) / RUN_COST_S["audio_s"]
    assert not limit.check(tmp_path, "", "pairs", 0, long)
    assert json.loads((tmp_path / "stopped.json").read_text())["reason"] == limit.TOO_LONG


def test_too_few_flyovers(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("WALK_DATA", str(tmp_path))
    limit.main(["stop", "R", "2024-01-01", "--kept", "1"])
    s = json.loads((tmp_path / "us" / "R" / "stopped.json").read_text())
    assert s["reason"] == limit.TOO_FEW and s["kept"] == 1
    assert "VERDICT: not located: too few usable fly-overs (the sound holds 1" in capsys.readouterr().out


def test_spot_count_is_what_step_4_lays():
    """The spots counted before step 4 are the ones prepare() lays: 81 for a crossing, five rows along a strip."""
    r = np.random.default_rng(0)
    strip = np.concatenate([np.zeros(3), r.uniform(1, 9000, 200), [400.0, 800.0, 1e-9]])
    want = 0
    for h in strip:
        want += 5 * np.arange(-h - s4.NODE_STEP, h + s4.NODE_STEP + 1e-6, s4.NODE_STEP).size if h > 0 else 81
    assert s4.spot_count(strip) == want
