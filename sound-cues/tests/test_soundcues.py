"""Unit tests without downloads. The hum tests use a real grid log (seismic-enf/results) and noise: a made-up sound is
fine for checking the arithmetic, but says nothing about how often real clips can be dated."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from soundcues import hum, humclock  # noqa: E402 - found through the path above

LOG = ROOT.parent / "seismic-enf" / "results" / "US-EAST_20260908T1900_20260908T2230.csv.gz"


def sound(t0, log, start, seconds, level, ppm=0.0, seed=1):
    """Noise with a faint hum at 120 and 360 Hz that follows the log from `start` on."""
    fs = humclock.FS
    f = 60 + np.interp(np.arange(seconds * fs) / fs + start - t0, np.arange(len(log)), np.nan_to_num(log))
    phase = 2 * np.pi * np.cumsum(f * (1 + ppm * 1e-6)) / fs
    x = np.random.default_rng(seed).normal(0, 1, seconds * fs)
    return (x + level * np.sin(2 * phase) + level * np.sin(6 * phase)).astype(np.float32)


@pytest.fixture(scope="module")
def log():
    return humclock.load_log(LOG)


def test_a_faint_hum_is_dated_with_a_recorder_clock_that_is_off(log):
    t0, f = log
    start = t0 + 4321
    centres, L = humclock.loudness_map(sound(t0, f, start, 1200, 0.03, ppm=80))
    m, _, _ = humclock.match(centres, L.sum(axis=0), t0, f)
    assert abs(m.start_unix - start) <= 5
    assert m.lead > hum.MIN_LEAD
    assert abs(m.clock_ppm - 80) < 40


def test_noise_and_a_steady_tone_are_not_dated(log):
    t0, f = log
    n = 1200 * humclock.FS
    tone = 0.3 * np.sin(2 * np.pi * 120.0 * np.arange(n) / humclock.FS)
    for x in (np.zeros(n), tone):
        y = (x + np.random.default_rng(2).normal(0, 1, n)).astype(np.float32)
        centres, L = humclock.loudness_map(y)
        m, _, _ = humclock.match(centres, L.sum(axis=0), t0, f)
        assert m.lead < hum.MIN_LEAD


def test_starts_that_the_log_does_not_cover_are_left_out(log):
    t0, f = log
    g = f.copy()
    g[3000:9000] = np.nan
    centres, L = humclock.loudness_map(sound(t0, f, t0 + 5000, 600, 0.1))
    m, starts, score = humclock.match(centres, L.sum(axis=0), t0, g)
    assert np.isnan(score[(starts > t0 + 3400) & (starts < t0 + 8000)]).all()
    assert m.covered >= 0.5


def test_a_log_full_of_holes_and_a_short_clip_are_not_dated(log, monkeypatch):
    t0, f = log
    x = sound(t0, f, t0 + 900, 600, 0.1)
    centres, L = humclock.loudness_map(x)
    m, _, _ = humclock.match(centres, L.sum(axis=0), t0, np.full_like(f, np.nan))
    assert hum.decide({"US-EAST": m}, t0)["status"] == "not dated"
    monkeypatch.setattr(humclock, "load_audio", lambda path: x[:60 * humclock.FS])
    assert hum.date_clip("a minute.flac", "2026-09-08", logs={"US-EAST": LOG})["why"] == "the recording is too short"


def test_the_decision_needs_a_lead_over_every_grid():
    def m(score, lead):
        return humclock.Match(1_000_100, score, lead, 0.0, 1.0)

    far = hum.decide({"US-EAST": m(9, 4), "US-WEST": m(4.5, 0.2)}, 1_000_000)
    assert far["status"] == "dated"
    assert far["grid"] == "US-EAST"
    assert far["start_s"] == 100
    assert far["lead"] == 4
    close = hum.decide({"US-EAST": m(6, 2), "US-WEST": m(5, 0.2)}, 1_000_000)
    assert close["status"] == "not dated"
    assert "start_s" not in close


def test_the_chance_of_a_wrong_date_follows_the_false_alarm_test():
    assert hum.chance_wrong(0.1) == 1.0
    assert 0.04 < hum.chance_wrong(1.0) < 0.09
    assert 0.005 < hum.chance_wrong(1.5) < 0.012
