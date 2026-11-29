"""Behavior checks, including confounders and missing evidence."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagnose import compare, synthetic, sample_spec
from scoring import harmonic_evidence, sequence_evidence


class Diagnostics(unittest.TestCase):
    def test_two_distinct_failure_modes(self):
        rows = {r['candidate']: r for r in compare(synthetic(74))}
        true, bright, coherent = (rows[k] for k in ('truth', 'bright_single_tone', 'two_event_decoy'))
        self.assertGreater(bright['baseline'], true['baseline'])
        self.assertGreater(true['harmonic_pair'], bright['harmonic_pair'])
        self.assertGreater(coherent['harmonic_pair'], true['harmonic_pair'])
        self.assertGreater(true['harmonic_sequence'], coherent['harmonic_sequence'])

    def test_noise_has_no_strong_family_evidence(self):
        b = synthetic(19)
        b['W'] = np.random.default_rng(21).normal(0, .7, b['W'].shape)
        result = harmonic_evidence(b, b['event_t'][0], b['predicted_hz'][0, 0, 0], sample_spec)
        self.assertLess(result['score'], .1)

    def test_missing_fundamental_is_not_a_veto(self):
        b = synthetic(12)
        b['W'][b['f'] < 150] = 0
        result = harmonic_evidence(b, b['event_t'][2], b['predicted_hz'][0, 2, 2], sample_spec)
        self.assertGreater(result['score'], .5)
        self.assertEqual(result['support_by_harmonic'][0], 0)

    def test_broadband_brightness_is_not_a_tonal_family(self):
        b = synthetic(7)
        b['W'][:] = 25
        result = harmonic_evidence(b, b['event_t'][0], b['predicted_hz'][0, 0, 0], sample_spec)
        self.assertEqual(result['score'], 0)

    def test_gated_audio_adds_no_support(self):
        b = synthetic(7)
        b['gated'] = np.ones(len(b['t']), bool)
        result = harmonic_evidence(b, b['event_t'][0], b['predicted_hz'][0, 0, 0], sample_spec)
        self.assertEqual(result['score'], 0)

    def test_out_of_band_fails_instead_of_changing_harmonic_count(self):
        b = synthetic(7)
        with self.assertRaisesRegex(ValueError, 'bandwidth'):
            harmonic_evidence(b, b['event_t'][0], np.full(b['event_t'].shape[1], 250.), sample_spec)

    def test_one_passage_cannot_confirm_two_events(self):
        result = sequence_evidence([[.8], [.9]])
        self.assertEqual(result['matches'], [(1, 0)])
        self.assertEqual(result['unmatched_events'], [0])

    def test_impossible_timing_can_remain_unmatched(self):
        result = sequence_evidence([[.8, -np.inf], [-np.inf, -np.inf]])
        self.assertEqual(result['matches'], [(0, 0)])
        self.assertEqual(result['unmatched_events'], [1])

    def test_candidate_order_does_not_choose_the_winner(self):
        b = synthetic(31)
        before = {r['candidate']: r['harmonic_sequence'] for r in compare(b)}
        for field in ('names', 'predicted_hz', 'anchor_passages'):
            b[field] = b[field][::-1]
        after = {r['candidate']: r['harmonic_sequence'] for r in compare(b)}
        self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main()
