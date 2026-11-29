"""Rerank the regenerated TS01 finalist pool against every flyover on one clock.

This is a reranker of the saved v3 candidate pool, not a new national search or
confidence verdict. Passage proposals deliberately retain v3's nearest sample
per flight-piece policy. No answer key is read; ranks are written before grading.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from dataclasses import asdict

# The fitter performs many small matrix operations; do not oversubscribe them.
# Set these before NumPy is imported (environment() below would be too late).
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')

import numpy as np
from scipy.spatial import cKDTree

from run_ts01 import ROOT, US, environment
from shared_curve import Settings, score_candidate


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def propose_passages(candidates, events, common, geo):
    """Shared proposal rule for anchors AND former holdouts at every candidate.

    As in v3, a flight piece contributes only its nearest spatial sample. This
    can miss repeat visits in a long continuous track; it is intentionally not
    changed in the scoring comparison. The extra five seconds cover the common
    clock search and do not allow separate per-event corrections.
    """
    z, cls = common.load_cache()
    samples = common.resample(z, cls, tuple(common.QUIET_R))
    positions = geo.ecef(samples['lat'], samples['lon'], samples['h'])
    tree = cKDTree(positions)
    proposals, windows = [], {}
    for i, candidate in enumerate(candidates):
        observer = geo.ecef(candidate['lat'], candidate['lon'],
                            candidate['elev'] - 30.0 + 2.0)
        indexes = np.asarray(tree.query_ball_point(observer, common.HOLD_R), dtype=np.int64)
        proposed = []
        if indexes.size:
            ranges = np.linalg.norm(positions[indexes] - observer, axis=1)
            pieces = samples['fid'][indexes]
            order = np.lexsort((ranges, pieces))
            first_per_piece = order[np.concatenate(([True], np.diff(pieces[order]) != 0))]
            for local in first_per_piece:
                sample = indexes[local]
                if not common.HOLD_V[0] <= samples['gs'][sample] <= common.HOLD_V[1]:
                    continue
                heard = samples['t'][sample] + ranges[local] / common.C - candidate['rec_start_utc']
                if not any(abs(heard - event['t']) <= common.HOLD_TOL + 5.0 for event in events):
                    continue
                row = int(samples['src'][samples['fid'][sample]])
                emission_time = float(samples['t'][sample])
                proposed.append((row, emission_time))
                start, end = windows.get(row, (np.inf, -np.inf))
                windows[row] = (min(start, emission_time - 400.0), max(end, emission_time + 400.0))
        proposals.append(proposed)
        print(f'Passage proposals {i + 1}/{len(candidates)}: {len(proposed)}', flush=True)
    # Return only the original cache and compact proposals. The large KD-tree
    # and sample arrays are released before constructing trajectory curves.
    return z, cls, proposals, windows


def main():
    os.environ.update(environment())
    # The Windows host can inherit GIT_CONFIG_COUNT while dropping its empty
    # VALUE entries. This read-only local HEAD lookup needs no injected config.
    # Resolve provenance before the expensive work so an error cannot lose it.
    code_commit = subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True,
        env=dict(os.environ, GIT_CONFIG_COUNT='0')).strip()
    sys.path.insert(0, str(US))
    import common
    import step5_holdout as baseline
    from afg.geo import geodetic_to_ecef
    from afg.scoring import CurveModel
    from afg.tracks import Flights, Resampled
    from flyloc import geo

    start = time.time()
    path = common.WORK / 'holdout.json'
    saved = json.loads(path.read_text(encoding='utf-8'))
    candidates = saved['candidates']
    if not candidates:
        raise ValueError('Baseline has no candidates to rerank')
    required = ('lat', 'lon', 'elev', 'rec_start_utc', 'hex1', 'hex2')
    if any(not all(field in c for field in required) for c in candidates):
        raise ValueError('Every baseline candidate needs complete geometry, clock, and flight identities')
    events = baseline.flyovers()
    if any(event['trace'] is None for event in events):
        raise ValueError('Shared curve scoring requires a trace for every configured event')
    names = [event['name'] for event in events]
    if len(set(names)) != len(names):
        raise ValueError('Configured flyover names must be unique')
    print(f'Reranking {len(candidates)} candidates against the same {len(events)} events: {names}', flush=True)
    settings = Settings()
    deltas = np.arange(-5.0, 5.01, 1.0)
    z, cls, proposals, windows = propose_passages(candidates, events, common, geo)
    icaos = z['icao'].copy()
    track_file = common.WORK / 'tracks_shared.npz'
    if windows:
        owner = common.afg_tracks(z, cls, windows, track_file)
    else:
        owner = {}
    del z, cls
    by_row = {}
    for fid, (row, a, b) in owner.items():
        by_row.setdefault(int(row), []).append((int(fid), float(a), float(b)))
    if owner:
        flights = Flights(track_file)
        trajectories = Resampled(flights, dt=1.0)
        model = CurveModel(trajectories, common.C)
    else:
        trajectories = model = None

    ranked = []
    for index, candidate in enumerate(candidates):
        observer = geodetic_to_ecef(candidate['lat'], candidate['lon'], candidate['elev'] + 2.0)
        passages, seen = [], set()
        unavailable, duplicate_aliases = 0, 0
        for row, emission_time in proposals[index]:
            for fid, a, b in by_row.get(row, []):
                if not a - 30.0 <= emission_time <= b + 30.0:
                    continue
                curve = model.curve(fid, observer, emission_time, half_s=100.0)
                if curve is None:
                    unavailable += 1
                    continue
                # Identify the sampled physical minimum, not its interpolated
                # floating CPA. Overlapping curve windows can describe the same
                # flyover and must not create extra assignment columns.
                curve_start, _ = trajectories.flight_slice(
                    fid, emission_time - 140.0, emission_time + 140.0)
                minimum_sample = int(curve_start + np.argmin(curve['rng']))
                passage_id = f'{icaos[row]}:{fid}:sample{minimum_sample}'
                if passage_id in seen:
                    duplicate_aliases += 1
                    continue
                seen.add(passage_id)
                # Same sample window and eligibility calculation as v3's
                # curve_check; the gate is computed for every event uniformly.
                lo, hi = trajectories.flight_slice(fid, emission_time - 150.0, emission_time + 150.0)
                gates = {event['name']: bool(baseline.power_gate(
                    trajectories, lo, hi, observer, emission_time, event)) for event in events}
                passages.append(dict(id=passage_id, icao=str(icaos[row]), fid=fid,
                                     t_rx=curve['t_rx'], ratio=curve['ratio'], rng=curve['rng'],
                                     t_cpa_rx=float(curve['t_cpa_rx']), power_gate_by_event=gates,
                                     minimum_sample=minimum_sample, cpa_at_curve_edge=bool(curve['edge'])))
        score = score_candidate(events, passages, float(candidate['rec_start_utc']),
                                deltas=deltas, settings=settings)
        for assignment in score['assignments']:
            passage = passages[assignment['passage_index']]
            assignment['icao'] = passage['icao']
            assignment['fid'] = passage['fid']
            assignment['cpa_at_curve_edge'] = passage['cpa_at_curve_edge']
        ranked.append(dict(candidate_index=index, original_candidate=dict(candidate),
                           hex1=candidate['hex1'], hex2=candidate['hex2'],
                           baseline_audio_score=float(candidate['total']),
                           baseline_holdout_evidence=float(candidate.get('holdout_evidence', 0.0)),
                           proposed_passages=len(proposals[index]), unavailable_curves=unavailable,
                           duplicate_passage_aliases=duplicate_aliases,
                           edge_curves=sum(p['cpa_at_curve_edge'] for p in passages),
                           **score))
        print(f'Scored {index + 1}/{len(candidates)}: {score["score"]:.6f}, '
              f'{len(score["assignments"])}/{len(events)} events, clock {score["delta"]:+.0f} s', flush=True)

    # Competition ranks do not hide ties behind incidental input ordering.
    for row in ranked:
        row['rank'] = 1 + sum(other['score'] > row['score'] + 1e-12 for other in ranked)
        row['baseline_evidence_rank'] = 1 + sum(
            other['baseline_holdout_evidence'] > row['baseline_holdout_evidence'] + 1e-12 for other in ranked)
    ranked.sort(key=lambda row: (-row['score'], row['candidate_index']))
    sources = [Path(__file__), Path(__file__).with_name('shared_curve.py'), US / 'common.py',
               US / 'step5_holdout.py', common.REC / 'config.json']
    for event in events:
        fit_path = common.REC / event['fit']
        fit = common.read_json(fit_path)
        sources.extend((fit_path, fit_path.parent / fit['trace_csv']))
    report = dict(kind='all-event shared-clock reranking of regenerated v3 finalists; not a confidence verdict',
                  code_commit=code_commit,
                  baseline_path=str(path), baseline_sha256=sha256(path),
                  source_sha256={str(p.relative_to(ROOT)): sha256(p) for p in sources},
                  settings=asdict(settings), shared_clock_deltas_s=deltas.tolist(),
                  proposal_policy=dict(radius_m=common.HOLD_R, timing_tolerance_s=common.HOLD_TOL + 5.0,
                                       speed_range_m_s=list(common.HOLD_V),
                                       closest_sample_per_piece=True,
                                       passage_identity='ICAO, track fid, global minimum-range sample index',
                                       edge_curve_policy='retained, explicitly flagged; coverage rules still apply',
                                       limitation='v3 nearest-per-piece proposals can miss repeated passes within one piece'),
                  events=[dict(name=e['name'], t=e['t'], f0=e['f0'], rms=e['rms']) for e in events],
                  candidate_count=len(candidates),
                  same_events_for_every_candidate=True, answer_key_read=False,
                  elapsed_s=time.time() - start, candidates=ranked)
    output = common.WORK / 'shared_ranking.json'
    temporary = output.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(output)
    print(f'Wrote {output}; no answer key read, no localization verdict emitted', flush=True)


if __name__ == '__main__':
    main()
