"""Tests for the spectrogram refinements: running medians, the local noise
floor (--local-hz) and the steady-tone view (--steady).

Run from the repository root:  python -m unittest discover -s tests -v
Everything is synthetic; nothing is read from disk or the network.
"""
import os
import sys
import tempfile
import unittest

import numpy as np
from scipy.ndimage import median_filter

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "skills", "en", "audio-flyover-geolocation", "scripts")
sys.path.insert(0, os.path.abspath(SCRIPTS))

from afg import audio  # noqa: E402
from afg.physics import doppler_linear  # noqa: E402

FS = 4000


def tone(t, f):
    """Unit sine whose instantaneous frequency is f(t) (array)."""
    return np.sin(2 * np.pi * np.cumsum(f) / FS)


STEPS = (150.0, 146.0, 141.0, 152.0, 147.0, 142.0)   # Hz, 30 s each from t = 0: a boat engine changing gear


def boat_and_pass(dur=360.0, seed=0):
    """Noise, a stepped engine tone (STEPS, then off at 180 s) and a fly-over
    (f0 110 Hz, 60 m/s, 800 m) heard closest at 300 s. Each step is too short
    for the 120 s background to remove and longer than steady_s / 2."""
    t = np.arange(int(dur * FS)) / FS
    x = 0.01 * np.random.default_rng(seed).normal(size=t.size)
    eng = np.asarray(STEPS)[np.minimum((t // 30).astype(int), len(STEPS) - 1)]
    x += 0.004 * tone(t, eng) * (t < 30 * len(STEPS))
    x += 0.004 * tone(t, doppler_linear(t, 110.0, 60.0, 800.0, 300.0))
    return x


class RunningMedian(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.A = rng.normal(size=(120, 400)).astype(np.float32)
        self.A[30:40, 100:300] += 8.0

    def test_step_one_is_scipy_median_filter(self):
        for axis, size in ((0, 21), (1, 51), (1, 6)):
            shape = (size | 1, 1) if axis == 0 else (1, size | 1)
            ref = median_filter(self.A, size=shape, mode="nearest")
            self.assertTrue(np.array_equal(audio.running_median(self.A, size, axis), ref))

    def test_coarse_step_stays_close(self):
        ref = median_filter(self.A, size=(1, 51), mode="nearest")
        err = audio.running_median(self.A, 51, axis=1, step=5) - ref
        self.assertLess(float(np.sqrt(np.mean(err ** 2))), 0.1)

    def test_window_longer_than_the_data(self):
        out = audio.running_median(np.arange(5.0)[None, :], 99, axis=1)
        self.assertEqual(out.shape, (1, 5))
        self.assertTrue(np.all(np.isfinite(out)))


class SteadyView(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = audio.compute_spectrogram(boat_and_pass(), FS, 1.0, 0.2, 20, 600, 120)
        cls.view = audio.steady_view(cls.spec, 20.0)

    def level(self, spec, t0, t1, f):
        t, ff = spec["t"], spec["f"]
        sel = (t >= t0) & (t <= t1)
        return float(np.median(spec["W"][np.argmin(np.abs(ff - f)), sel]))

    def test_defaults_keep_steady_tones(self):
        self.assertEqual(self.spec["steady_s"], 0.0)
        self.assertEqual(self.spec["local_hz"], 0.0)
        for k, f in enumerate(STEPS):
            self.assertGreater(self.level(self.spec, 30 * k + 8, 30 * k + 22, f), 6.0)

    def test_steady_tone_removed_sweep_kept(self):
        for k, f in enumerate(STEPS):
            self.assertLess(self.level(self.view, 30 * k + 8, 30 * k + 22, f), 1.0)
        t = np.arange(285.0, 315.0, 0.2)                      # the steep middle of the pass
        f = doppler_linear(t, 110.0, 60.0, 800.0, 300.0)
        on = audio.sample_spec(self.view, t, f)
        self.assertGreater(float(np.median(on)), 6.0)

    def test_view_is_recorded_and_not_applied_twice(self):
        self.assertIs(audio.steady_view(self.spec, 0), self.spec)
        self.assertEqual(self.view["steady_s"], 20.0)
        self.assertIs(audio.steady_view(self.view, 20.0), self.view)
        self.assertIsNot(self.view["W"], self.spec["W"])     # a new array: the source spectrogram is untouched
        self.assertGreater(self.level(self.spec, 8, 22, STEPS[0]), 6.0)

    def test_steps_of_an_engine_are_not_flyovers(self):
        base = audio.detect_events(self.spec, 40, 400)
        clean = audio.detect_events(self.view, 40, 400)
        near_pass = [e for e in clean if e["core_t0"] - 30 <= 300 <= e["core_t1"] + 30]
        self.assertEqual(len(near_pass), 1)
        self.assertEqual(len(clean), 1, [(e["core_t0"], e["core_t1"]) for e in clean])
        self.assertGreater(len(base), 1)                     # the engine step fools the plain view

    def test_round_trip_keeps_the_settings(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.spec.npz")
            audio.save_spec(dict(self.spec, local_hz=20.0), p)
            z = audio.load_spec(p)
            self.assertEqual(z["local_hz"], 20.0)
            self.assertEqual(z["steady_s"], 0.0)


class LocalFloor(unittest.TestCase):
    def test_burst_leaves_no_stripe(self):
        """A low-pitched broadband burst (wind, a passing truck) is loud at low
        frequencies only. The whole-band median leaves it bright there and the
        transient gate blanks part of it; the +-20 Hz floor flattens it, gates
        nothing, and keeps a fly-over heard through it."""
        t = np.arange(int(240 * FS)) / FS
        rng = np.random.default_rng(1)
        x = 0.01 * rng.normal(size=t.size)
        burst = np.fft.irfft(np.fft.rfft(rng.normal(size=t.size)) / np.maximum(np.fft.rfftfreq(t.size, 1 / FS), 20.0),
                             t.size)
        x += 2.0 * burst / np.std(burst) * 0.01 * ((t > 100) & (t < 130))
        x += 0.004 * tone(t, doppler_linear(t, 80.0, 50.0, 600.0, 115.0))     # 94 -> 70 Hz, CPA inside the burst
        plain = audio.compute_spectrogram(x, FS, 1.0, 0.2, 20, 600, 120)
        local = audio.compute_spectrogram(x, FS, 1.0, 0.2, 20, 600, 120, local_hz=20.0)
        sel = (plain["t"] > 105) & (plain["t"] < 125)
        low = (plain["f"] > 30) & (plain["f"] < 60)                         # below the pass: burst only

        def stripe(spec):
            ok = sel & ~spec["gated"]
            return float(np.median(spec["W"][np.ix_(low, ok)]))

        self.assertGreater(stripe(plain), 3.0)
        self.assertGreater(float(plain["gated"][sel].mean()), 0.2)
        self.assertLess(abs(stripe(local)), 1.0)
        self.assertEqual(float(local["gated"][sel].mean()), 0.0)
        tt = local["t"][sel]
        on = audio.sample_spec(local, tt, doppler_linear(tt, 80.0, 50.0, 600.0, 115.0))
        self.assertGreater(float(np.median(on)), 6.0)


if __name__ == "__main__":
    unittest.main()
