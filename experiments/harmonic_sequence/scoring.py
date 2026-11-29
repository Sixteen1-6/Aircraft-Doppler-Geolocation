"""Experimental, bounded evidence scores. These are NOT probabilities.

Inputs are candidate-predicted received-frequency curves on a shared recording
clock. Geometry/clock fitting belongs upstream; no per-event time warping occurs.
"""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment


@dataclass(frozen=True)
class Settings:
    harmonics: tuple = (1, 2, 3)
    flank_hz: float = 4.0
    saturation_db: float = 12.0
    support_threshold: float = 0.25
    match_floor: float = 0.2
    miss_cost: float = 0.1


def harmonic_evidence(spec, times, fundamental, sample, settings=Settings()):
    """Compare one predicted harmonic family to the observed spectrogram.

    Saturated local contrast caps bright outliers. Concurrent support in two
    harmonics rewards a shared curve. Unsupported harmonics reduce evidence but
    never veto an event. Use the SAME harmonic set and bandwidth for every
    candidate. Out-of-band requests fail explicitly rather than favoring a
    candidate with fewer observable harmonics. Gated/missing frames add no support.
    """
    times, fundamental = np.asarray(times), np.asarray(fundamental)
    if times.ndim != 1 or times.shape != fundamental.shape or not times.size:
        raise ValueError("times and fundamental must be nonempty aligned vectors")
    if settings.flank_hz <= 0 or settings.saturation_db <= 0:
        raise ValueError("flank and saturation must be positive")
    h = np.asarray(settings.harmonics, float)
    if not h.size or np.any(h <= 0) or len(set(h)) != len(h):
        raise ValueError("harmonics must be distinct positive orders")
    frequencies = fundamental[:, None] * h
    finite = np.isfinite(frequencies)
    if np.any(finite & ((frequencies - settings.flank_hz < spec['f'][0]) |
                        (frequencies + settings.flank_hz > spec['f'][-1]))):
        raise ValueError("common harmonic set exceeds spectrogram bandwidth")
    valid = np.isfinite(fundamental) & (times >= spec['t'][0]) & (times <= spec['t'][-1])
    if 'gated' in spec:
        valid &= np.interp(times, spec['t'], spec['gated'].astype(float)) < 0.5
    safe = np.where(finite, frequencies, spec['f'][0])
    tt = np.broadcast_to(times[:, None], safe.shape)
    on = sample(spec, tt, safe, clip_db=None)
    left = sample(spec, tt, safe - settings.flank_hz, clip_db=None)
    right = sample(spec, tt, safe + settings.flank_hz, clip_db=None)
    contrast = np.maximum(0, on - np.maximum(left, right))
    strength = np.clip(contrast / settings.saturation_db, 0, 1)
    strength[~valid] = 0
    support = strength >= settings.support_threshold
    # Weak single-harmonic passages still get evidence; no mandatory 3/3 gate.
    simultaneous = np.minimum(support.sum(axis=1) / min(2, h.size), 1)
    score = 0.5 * strength.mean() + 0.5 * simultaneous.mean()
    return {'score': float(score), 'coverage': float(valid.mean()),
            'support_by_harmonic': support.mean(axis=0).tolist(),
            'joint_support': float((support.sum(axis=1) >= min(2, h.size)).mean())}


def sequence_evidence(quality, settings=Settings()):
    """Best one-to-one event/passage assignment, with unmatched audio allowed.

    quality[i,j] is evidence for observed event i and predicted passage j at ONE
    candidate location and clock. Impossible timing/curve matches are -inf.
    Each column must denote a UNIQUE physical passage, not multiple aliases or
    frequency-scale variants. Overlapping passages are allowed. An unmatched
    predicted passage is unpenalized until audibility is modeled. This is an
    association experiment, not a calibrated sequence likelihood or a verdict.
    """
    q = np.asarray(quality, float)
    if q.ndim != 2 or np.isnan(q).any() or np.isposinf(q).any():
        raise ValueError("quality must be a matrix without NaNs or positive infinity")
    n, m = q.shape
    if not n:
        return {'score': 0.0, 'matches': [], 'unmatched_events': []}
    if np.any(np.isfinite(q) & ((q < 0) | (q > 1))):
        raise ValueError("finite evidence must lie in [0, 1]")
    # One private dummy column per event permits every event to remain unmatched.
    gain = np.full((n, m + n), -settings.miss_cost)
    gain[:, :m] = q - settings.match_floor
    rows, cols = linear_sum_assignment(gain, maximize=True)
    matches = [(int(i), int(j)) for i, j in zip(rows, cols) if j < m]
    return {'score': float(gain[rows, cols].sum()), 'matches': matches,
            'unmatched_events': [int(i) for i, j in zip(rows, cols) if j >= m]}
