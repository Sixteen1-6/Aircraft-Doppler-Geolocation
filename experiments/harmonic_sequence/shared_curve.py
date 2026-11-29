"""Experimental all-event scoring with ONE shared recording-clock correction.

This module consumes already predicted flight curves; it does not read keys,
retrieve tracks, generate locations, or issue a localization-confidence verdict.
Scores are bounded fit-quality summaries, not probabilities. Parameters are
fixed before the TS01 reranking experiment, rather than tuned to its answer.
"""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment


@dataclass(frozen=True)
class Settings:
    """Defaults reproduce the completed v3 replay exactly; V31 below is the v3.1-compatible preset."""
    pitch_relative: float = 0.08
    pitch_step_max: float = 0.25
    pitch_step_penalty: float = 0.05
    speed_gate_ratio: float = 1.25
    timing_tolerance: float = 15.0
    minimum_half_coverage: float = 0.5
    minimum_half_points: int = 5
    residual_cap_sigma: float = 4.0
    split_offsets: tuple = (-10.0, 0.0, 10.0)
    # Half-width of the before/after scale grid. None keeps v3's pitch_relative + pitch_step_max / 2.
    step_grid_half: float | None = None
    # v3.1: the geometric mean of the before/after scales must stay within this of 1. None = v3 (no bound).
    pitch_mean_max: float | None = None
    # Equal weight to the observed approach and departure halves; False pools every valid point (ablation).
    balanced_halves: bool = True


# v3.1's step model (step5_holdout.curve_fits): scale grid 1 +- 0.25 in 0.005 steps, relative step <= 25 %,
# geometric mean within +-8 %. Everything else as in the v3 replay.
V31 = Settings(step_grid_half=0.25, pitch_mean_max=0.08)

# Rounding allowance at the grid edges; v3.1 compares with no allowance, so exact-edge pairs may differ.
_EDGE = 1e-9


def _arrays(event, passage):
    tt, ff = (np.asarray(x, dtype=float) for x in event['trace'])
    tx, ratio = (np.asarray(passage[k], dtype=float) for k in ('t_rx', 'ratio'))
    if tt.ndim != 1 or ff.shape != tt.shape or tt.size < 2:
        raise ValueError('event trace must contain aligned nonempty time/frequency vectors')
    if not np.isfinite(tt).all() or not np.isfinite(ff).all() or np.any(np.diff(tt) <= 0):
        raise ValueError('event trace must be finite and strictly time-ordered')
    if tx.ndim != 1 or ratio.shape != tx.shape or tx.size < 2:
        raise ValueError('passage must contain aligned time/ratio vectors')
    if not np.isfinite(tx).all() or np.any(np.diff(tx) <= 0):
        raise ValueError('passage times must be finite and strictly increasing')
    if not np.isfinite(event['f0']) or event['f0'] <= 0 or not np.isfinite(event['rms']) or event['rms'] < 0:
        raise ValueError('event f0 must be positive and rms nonnegative')
    return tt, ff, tx, ratio


def _cpa(passage):
    if passage.get('t_cpa_rx') is not None:
        result = float(passage['t_cpa_rx'])
        if not np.isfinite(result):
            raise ValueError('passage CPA must be finite')
        return result
    rng = np.asarray(passage['rng'], dtype=float)
    if rng.shape != np.asarray(passage['t_rx']).shape or not np.isfinite(rng).any():
        raise ValueError('passage needs finite range samples or t_cpa_rx')
    return float(passage['t_rx'][int(np.nanargmin(rng))])


def _power_gate(event, passage, settings):
    # Same permissive policy as v3, including the known fitted-speed weakness.
    # Gates may be overridden per event when the caller has already computed it.
    event_id = event.get('id', event.get('name'))
    overrides = passage.get('power_gate_by_event', {})
    if event_id in overrides:
        return bool(overrides[event_id])
    speed = passage.get('speed')
    speed_gate = (speed is not None and speed > 0 and event.get('v') is not None
                  and event['v'] >= settings.speed_gate_ratio * speed)
    return bool(passage.get('power_gate', False) or speed_gate)


def fit_event(event, passage, rec_start, settings=Settings()):
    """Fit source pitch at a FIXED recording start; never search a local clock.

    Event fields: trace=(recording seconds, Hz), f0, rms, t (observed CPA),
    optional name/id and fitted speed v. Passage fields: id, t_rx (absolute
    seconds), ratio, rng or t_cpa_rx, optional speed, power_gate (climb gate),
    power_gate_by_event, allowed_event_ids. A unique passage id represents one
    flyover, not a frequency alias of it.

    Both halves around the OBSERVED event CPA receive equal residual weight.
    Residual squares are capped at (4*tolerance)^2 for isolated outlier robustness;
    unlike a global median, a bad half cannot vanish from the score. Tolerance is
    v3's max(4*rms, rms+1 Hz), fixed for an event across every candidate.
    """
    tt, ff, tx, ratio = _arrays(event, passage)
    if not np.isfinite(rec_start) or not np.isfinite(event['t']):
        raise ValueError('clock and event CPA must be finite')
    event_id = event.get('id', event.get('name'))
    allowed = passage.get('allowed_event_ids')
    gate = _power_gate(event, passage, settings)
    empty = dict(score=0.0, coverage=0.0, half_coverage=[0.0, 0.0],
                 robust_error_hz=None, raw_rms_hz=None, pitch_step=0.0,
                 scales=None, split_time=None, power_gate=gate)
    if allowed is not None and event_id not in allowed:
        return dict(empty, reason='event_not_allowed')
    cpa = _cpa(passage)
    if abs(cpa - rec_start - event['t']) > settings.timing_tolerance:
        return dict(empty, reason='arrival_time')
    pred = event['f0'] * np.interp(tt + rec_start, tx, ratio, left=np.nan, right=np.nan)
    valid = np.isfinite(pred) & (pred > 0)
    halves = (tt < event['t'], tt >= event['t'])
    counts = [int(h.sum()) for h in halves]
    cov = [float((valid & h).sum() / n) if n else 0.0 for h, n in zip(halves, counts)]
    empty.update(coverage=float(valid.mean()), half_coverage=cov)
    if min(counts) < settings.minimum_half_points or min(cov) < settings.minimum_half_coverage:
        return dict(empty, reason='insufficient_half_coverage')

    sigma = max(4.0 * float(event['rms']), float(event['rms']) + 1.0)
    valid_halves = [h & valid for h in halves]
    # Each valid sample carries half of its observed half's total weight (or, pooled, an equal share).
    weights = np.zeros(tt.size)
    if settings.balanced_halves:
        for h in valid_halves:
            weights[h] = 0.5 / h.sum()
    else:
        weights[valid] = 1.0 / valid.sum()
    coverage_factor = float(np.sqrt(cov[0] * cov[1]))
    cap2 = (settings.residual_cap_sigma * sigma) ** 2

    def losses(scales, selection=None):
        selected = valid if selection is None else valid & selection
        residual = ff[selected][None, :] - scales[:, None] * pred[selected][None, :]
        return np.minimum(residual ** 2, cap2) @ weights[selected]

    scales = 1 + np.linspace(-settings.pitch_relative, settings.pitch_relative, 33)
    loss = losses(scales)
    best_k = int(np.argmin(loss))
    best_loss = float(loss[best_k])
    best_score = float(coverage_factor * np.exp(-0.5 * best_loss / sigma ** 2))
    best_scales, best_split, best_step = (float(scales[best_k]),) * 2, None, 0.0

    if gate:
        width = (settings.pitch_relative + settings.pitch_step_max / 2 if settings.step_grid_half is None
                 else settings.step_grid_half)
        wide = 1 + np.arange(-width, width + 1e-9, 0.005)
        admissible = np.abs(wide[None, :] / wide[:, None] - 1) <= settings.pitch_step_max + 1e-12
        if settings.pitch_mean_max is not None:
            admissible &= np.abs(np.sqrt(wide[:, None] * wide[None, :]) - 1) <= settings.pitch_mean_max + _EDGE
        for offset in settings.split_offsets:
            split = cpa - rec_start + offset
            before = tt < split
            if min(int((valid & before).sum()), int((valid & ~before).sum())) < settings.minimum_half_points:
                continue
            combined = losses(wide, before)[:, None] + losses(wide, ~before)[None, :]
            combined = np.where(admissible, combined, np.inf)
            a, b = np.unravel_index(int(np.argmin(combined)), combined.shape)
            loss2 = float(combined[a, b])
            # Fixed complexity charge applies even to a near-zero split: using
            # the wider scale model is extra freedom, not a free fallback.
            score = max(0., coverage_factor * np.exp(-0.5 * loss2 / sigma ** 2)
                        - settings.pitch_step_penalty)
            if score > best_score:
                best_score, best_loss = float(score), loss2
                best_scales = (float(wide[a]), float(wide[b]))
                best_split = float(split)
                best_step = float(wide[b] / wide[a] - 1)
    model = pred * (best_scales[0] if best_split is None else
                    np.where(tt < best_split, best_scales[0], best_scales[1]))
    return dict(empty, score=best_score, robust_error_hz=float(np.sqrt(best_loss)),
                raw_rms_hz=float(np.sqrt(np.mean((ff[valid] - model[valid]) ** 2))),
                pitch_step=best_step, scales=list(best_scales), split_time=best_split,
                tolerance_hz=sigma, reason='fit')


def score_candidate(events, passages, rec_start, deltas=None, settings=Settings(), clock_mode='shared'):
    """Associate ALL events at ONE global delta, with equal event weights.

    Unmatched events contribute zero but remain in the mean's denominator.
    Predicted passages are unique columns and cannot explain multiple events.
    A missing predicted passage does not incur an audibility penalty. Candidate
    scores remain directly comparable only when given the same event list and
    the same passage-generation/search policy.

    clock_mode='independent' is a diagnostic control only: every event/passage
    pair picks its own delta from the same list, as if each flyover had its own
    clock. It shows how much the shared clock constrains a candidate.
    """
    if not events:
        raise ValueError('at least one event is required')
    if clock_mode not in ('shared', 'independent'):
        raise ValueError("clock_mode must be 'shared' or 'independent'")
    ids = [p['id'] for p in passages]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate passage ids would allow reusing the same flyover')
    deltas = np.asarray(np.arange(-5., 5.01, 1.) if deltas is None else deltas, dtype=float)
    if deltas.ndim != 1 or not deltas.size or not np.isfinite(deltas).all():
        raise ValueError('deltas must be a finite nonempty vector')
    n, m = len(events), len(passages)
    order = sorted(set(deltas.tolist()), key=lambda d: (abs(d), d))
    if clock_mode == 'independent':
        return _score_independent(events, passages, rec_start, order, settings, ids)
    best = None
    # Prefer the smaller absolute correction on ties, independent of input order.
    for delta in order:
        quality = np.zeros((n, m + n))
        fits = {}
        for i, event in enumerate(events):
            for j, passage in enumerate(passages):
                fit = fit_event(event, passage, rec_start + delta, settings)
                quality[i, j] = fit['score']
                fits[i, j] = fit
        rr, cc = linear_sum_assignment(quality, maximize=True)
        total = float(quality[rr, cc].sum() / n)
        if best is not None and total <= best['score'] + 1e-12:
            continue
        assigned = [(int(i), int(j)) for i, j in zip(rr, cc) if j < m and quality[i, j] > 0]
        matched = {i for i, _ in assigned}
        best = dict(score=total, delta=float(delta), rec_start_utc=float(rec_start + delta),
                    event_scores=[float(quality[i, j]) if j < m else 0.0 for i, j in zip(rr, cc)],
                    assignments=[dict(event_index=i, event=events[i].get('id', events[i].get('name', i)),
                                      passage_index=j, passage_id=ids[j], **fits[i, j]) for i, j in assigned],
                    unmatched_events=[i for i in range(n) if i not in matched],
                    events_total=n, passages_total=m)
    return best


def _score_independent(events, passages, rec_start, order, settings, ids):
    """Diagnostic: each event/passage pair keeps its best delta (smallest |delta| on ties)."""
    n, m = len(events), len(passages)
    quality = np.zeros((n, m + n))
    fits, chosen = {}, {}
    for delta in order:
        for i, event in enumerate(events):
            for j, passage in enumerate(passages):
                fit = fit_event(event, passage, rec_start + delta, settings)
                if (i, j) not in fits or fit['score'] > quality[i, j] + 1e-12:
                    quality[i, j], fits[i, j], chosen[i, j] = fit['score'], fit, float(delta)
    rr, cc = linear_sum_assignment(quality, maximize=True)
    assigned = [(int(i), int(j)) for i, j in zip(rr, cc) if j < m and quality[i, j] > 0]
    matched = {i for i, _ in assigned}
    return dict(score=float(quality[rr, cc].sum() / n), delta=None, rec_start_utc=None,
                event_scores=[float(quality[i, j]) if j < m else 0.0 for i, j in zip(rr, cc)],
                assignments=[dict(event_index=i, event=events[i].get('id', events[i].get('name', i)),
                                  passage_index=j, passage_id=ids[j], event_delta=chosen[i, j], **fits[i, j])
                             for i, j in assigned],
                unmatched_events=[i for i in range(n) if i not in matched],
                events_total=n, passages_total=m)
