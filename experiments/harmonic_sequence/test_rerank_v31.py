"""Checks for the v3.1 reranker's pure helpers: ranks, clock window, luck shifts and the verdict rule."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rerank_v31 import allowed_deltas, competition_ranks, near_any, ok_shifts, shared_verdict, shifted


class Ranks(unittest.TestCase):
    def test_ties_share_a_rank(self):
        self.assertEqual(competition_ranks([0.5, 0.9, 0.5, 0.1]), [2, 1, 2, 4])
        self.assertEqual(competition_ranks([0.07, 0.07, 1.0], smaller_is_better=True), [1, 1, 3])


class ClockWindow(unittest.TestCase):
    def test_no_clock_keeps_full_sweep(self):
        self.assertEqual(len(allowed_deltas({'rec_start_utc': 100.0}, None, 2.0)), 11)

    def test_given_clock_limits_the_common_correction(self):
        got = allowed_deltas({'rec_start_utc': 100.0}, {'rec_start_utc': 98.0, 'tol_s': 1.0}, 0.0)
        self.assertEqual(got.tolist(), [-3.0, -2.0, -1.0])


class LuckShifts(unittest.TestCase):
    def test_shift_landing_on_another_flyover_is_skipped(self):
        events = [dict(name='E1', t=100.0), dict(name='H1', t=500.0), dict(name='E2', t=900.0)]
        shifts = np.array([-400.0, 200.0, 401.0, 421.0])
        # H1 - 400 lands on E1; H1 + 401 is within 20 s of E2; +200 and +421 (21 s past E2) are clear.
        self.assertEqual(ok_shifts(events, {'H1'}, shifts, 20.0), [1, 3])

    def test_shifted_copy_moves_trace_and_time_only(self):
        e = dict(name='H1', t=10.0, trace=(np.array([9.0, 11.0]), np.array([100.0, 99.0])), f0=100.0)
        s = shifted(e, 300.0, 4)
        self.assertEqual(s['name'], 'H1@shift4')
        self.assertEqual(s['t'], 310.0)
        self.assertEqual(s['trace'][0].tolist(), [309.0, 311.0])
        self.assertEqual(s['trace'][1].tolist(), [100.0, 99.0])
        self.assertEqual(e['t'], 10.0)

    def test_prefilter_keeps_passages_near_some_event(self):
        passages = [dict(id='a', t_cpa_rx=1100.0), dict(id='b', t_cpa_rx=1500.0)]
        kept = near_any(passages, 1000.0, [dict(t=95.0)], 21.0)
        self.assertEqual([p['id'] for p in kept], ['a'])


class Verdict(unittest.TestCase):
    def test_clear_winner_with_rare_luck_is_located(self):
        scores = {0: 0.86, 1: 0.76, 2: 0.75}
        luck = {0: [0.6] * 20, 1: [0.6] * 20, 2: [0.5] * 20}
        got = shared_verdict(scores, luck, {0: True, 1: True, 2: True})
        self.assertEqual(got['verdict'], 'located')
        self.assertAlmostEqual(got['expected_chance_others'], 2 * 1 / 41)
        self.assertAlmostEqual(got['gap_to_second_group'], 0.10)

    def test_frequent_luck_is_ambiguous(self):
        scores = {0: 0.86, 1: 0.76, 2: 0.75}
        luck = {0: [], 1: [0.9] * 10 + [0.5] * 10, 2: [0.5] * 20}
        got = shared_verdict(scores, luck, {0: True, 1: True, 2: True})
        self.assertGreaterEqual(got['expected_chance_others'], 0.5)
        self.assertTrue(got['verdict'].startswith('ambiguous: the top score could be luck'))

    def test_tie_is_ambiguous(self):
        got = shared_verdict({0: 0.8, 1: 0.8}, {0: [0.1], 1: [0.1]}, {0: True, 1: True})
        self.assertTrue(got['verdict'].startswith('ambiguous: 2 answers tie'))

    def test_nothing_explains_a_holdout(self):
        got = shared_verdict({0: 0.6, 1: 0.5}, {0: [0.1], 1: [0.1]}, {0: False, 1: False})
        self.assertTrue(got['verdict'].startswith('not located'))

    def test_top_without_holdout_is_not_located(self):
        got = shared_verdict({0: 0.7, 1: 0.5}, {0: [0.1] * 20, 1: [0.1] * 20}, {0: False, 1: True})
        self.assertEqual(got['verdict'], 'ambiguous: the top answer explains no held-out flyover')


if __name__ == '__main__':
    unittest.main()
