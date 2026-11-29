"""Behavior checks for actual shared-clock fitting and source-pitch changes."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_curve import V31, Settings, fit_event, score_candidate


def make_case(center=30., shift=0., ident='flight', pitch_step=0.):
    times = np.arange(center - 20, center + 20.01, .5)
    tx = np.arange(center - 35, center + 35.01, .25)
    ratio = 1 - .15 * np.tanh((tx - center) / 3)
    ff = 100 * (1 - .15 * np.tanh((times - center) / 3))
    ff *= np.where(times >= center, 1 + pitch_step, 1.)
    event = dict(name=f'event_{center}', trace=(times, ff), f0=100., rms=.1, t=center, v=60.)
    passage = dict(id=ident, t_rx=tx + shift, ratio=ratio, rng=1000 + (tx - center) ** 2,
                   t_cpa_rx=center + shift, speed=60.)
    return event, passage


class SharedClock(unittest.TestCase):
    def test_shared_clock_cannot_apply_opposite_event_shifts(self):
        a, pa = make_case(center=30., shift=-4., ident='A')
        b, pb = make_case(center=100., shift=4., ident='B')
        joint = score_candidate([a, b], [pa, pb], 0.)
        independent = np.mean([score_candidate([e], [p], 0.)['score'] for e, p in ((a, pa), (b, pb))])
        self.assertGreater(independent, .99)
        self.assertLess(joint['score'], independent - .1)

    def test_one_clock_recovers_coherent_shift(self):
        a, pa = make_case(center=30., shift=3., ident='A')
        b, pb = make_case(center=100., shift=3., ident='B')
        got = score_candidate([a, b], [pa, pb], 0.)
        self.assertAlmostEqual(got['delta'], 3.)
        self.assertGreater(got['score'], .99)

    def test_one_passage_is_not_reused(self):
        event, passage = make_case()
        got = score_candidate([event, dict(event, name='second')], [passage], 0., deltas=[0.])
        self.assertEqual(len(got['assignments']), 1)
        self.assertAlmostEqual(got['score'], .5)
        with self.assertRaisesRegex(ValueError, 'duplicate passage'):
            score_candidate([event], [passage, passage], 0.)

    def test_missing_half_is_not_hidden_by_coverage_or_median(self):
        event, passage = make_case()
        keep = passage['t_rx'] < event['t']
        partial = dict(passage, **{k: passage[k][keep] for k in ('t_rx', 'ratio', 'rng')})
        got = fit_event(event, partial, 0.)
        self.assertEqual(got['score'], 0.)
        self.assertEqual(got['reason'], 'insufficient_half_coverage')

    def test_bad_half_is_not_hidden_by_perfect_half(self):
        event, passage = make_case()
        tt, ff = event['trace']
        event['trace'] = tt, ff + np.where(tt >= event['t'], 30., 0.)
        got = fit_event(event, passage, 0.)
        self.assertLess(got['score'], .1)

    def test_pitch_step_requires_gate_and_pays_penalty(self):
        event, passage = make_case(pitch_step=-.18)
        closed = fit_event(event, passage, 0.)
        opened = fit_event(event, dict(passage, power_gate=True), 0.)
        self.assertGreater(opened['score'], closed['score'] + .3)
        self.assertAlmostEqual(opened['pitch_step'], -.18, places=2)
        self.assertLessEqual(opened['score'], 1 - Settings().pitch_step_penalty + 1e-9)

    def test_v3_fitted_speed_gate_is_event_dependent(self):
        event, passage = make_case(pitch_step=-.18)
        opened = fit_event(dict(event, v=82.), dict(passage, speed=52.), 0.)
        self.assertTrue(opened['power_gate'])
        self.assertLess(opened['pitch_step'], -.1)

    def test_absent_event_stays_in_denominator(self):
        a, pa = make_case()
        b, _ = make_case(center=100.)
        one = score_candidate([a], [pa], 0., deltas=[0.])
        two = score_candidate([a, b], [pa], 0., deltas=[0.])
        self.assertAlmostEqual(two['score'], one['score'] / 2)
        self.assertEqual(two['unmatched_events'], [1])

    def test_timing_gate_is_checked_on_shared_clock(self):
        event, passage = make_case(shift=30.)
        self.assertEqual(fit_event(event, passage, 0.)['reason'], 'arrival_time')
        self.assertGreater(fit_event(event, passage, 30.)['score'], .99)


class V31Options(unittest.TestCase):
    def test_v31_mean_bound_rejects_one_sided_step_that_v3_allowed(self):
        # Approach at the nominal pitch, departure 20 % low: geometric mean 0.894, outside v3.1's +-8 %.
        event, passage = make_case(pitch_step=-.20)
        gated = dict(passage, power_gate=True)
        v3 = fit_event(event, gated, 0.)
        v31 = fit_event(event, gated, 0., V31)
        self.assertAlmostEqual(v3['pitch_step'], -.20, places=2)
        self.assertGreater(v3['score'], .9)
        self.assertLess(v31['score'], v3['score'] - .5)
        if v31['scales'] is not None:
            self.assertLessEqual(abs(np.sqrt(np.prod(v31['scales'])) - 1), .08 + 1e-9)

    def test_v31_keeps_a_centred_step(self):
        # Before 1.09, after 0.91 of nominal: an 16.5 % drop whose geometric mean stays near 1.
        event, passage = make_case()
        tt, ff = event['trace']
        event['trace'] = tt, ff * np.where(tt >= event['t'], .91, 1.09)
        got = fit_event(event, dict(passage, power_gate=True), 0., V31)
        self.assertGreater(got['score'], .9)
        self.assertAlmostEqual(got['pitch_step'], .91 / 1.09 - 1, places=2)

    def test_independent_clocks_absorb_opposite_shifts(self):
        a, pa = make_case(center=30., shift=-4., ident='A')
        b, pb = make_case(center=100., shift=4., ident='B')
        shared = score_candidate([a, b], [pa, pb], 0.)
        free = score_candidate([a, b], [pa, pb], 0., clock_mode='independent')
        self.assertGreater(free['score'], .99)
        self.assertLess(shared['score'], free['score'] - .1)
        self.assertIsNone(free['delta'])
        self.assertEqual(sorted(x['event_delta'] for x in free['assignments']), [-4., 4.])
        with self.assertRaisesRegex(ValueError, 'clock_mode'):
            score_candidate([a], [pa], 0., clock_mode='per-event')

    def test_pooled_residuals_let_a_dense_half_hide_a_sparse_bad_half(self):
        event, passage = make_case()
        center = event['t']
        tt = np.concatenate((np.arange(center - 20, center, .1), np.arange(center, center + 20.01, 1.)))
        ff = 100 * (1 - .15 * np.tanh((tt - center) / 3)) + np.where(tt >= center, 2.5, 0.)
        event['trace'] = tt, ff
        balanced = fit_event(event, passage, 0.)
        pooled = fit_event(event, passage, 0., Settings(balanced_halves=False))
        self.assertGreater(pooled['score'], balanced['score'] + .1)


if __name__ == '__main__':
    unittest.main()
