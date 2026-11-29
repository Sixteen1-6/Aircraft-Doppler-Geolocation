"""Read-only scoring ablation on a replay bundle or a seeded synthetic fixture.

No answer labels enter score calculation. Production search is unchanged.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts'))
from afg.audio import sample_spec
from afg.physics import doppler_linear
from afg.scoring import _event_scores
from scoring import harmonic_evidence, sequence_evidence


def synthetic(seed):
    """A deliberate failure-mode fixture, not an aircraft performance benchmark.

    Full tonal decoy ties the truth on the first two events; a single-tone decoy
    is brighter still. Event three resolves the full tonal decoy. Generation
    includes smooth RPM variation absent from the supplied candidate curves.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(0., 200., 0.5)
    f = np.arange(20., 600., 0.5)
    W = rng.normal(0, 0.7, (f.size, t.size)).astype(np.float32)
    centers = np.array([35., 100., 165.])
    event_t = centers[:, None] + np.arange(-18., 18.5, 0.5)
    curves = np.full((3, 3, 3, event_t.shape[1]), np.nan)
    # Candidates: truth, bright single-tone clutter, coherent two-event decoy.
    for i, center in enumerate(centers):
        true_f = doppler_linear(t, 100., 60., 1000., center)
        wobble = 0.13 * np.sin(t / 4 + i)
        envelope = np.exp(-0.5 * ((t - center) / 16.) ** 8)
        for h in (1, 2, 3):
            W += (8 * envelope * np.exp(-0.5 * ((f[:, None] - h * (true_f + wobble)) / 0.7) ** 2)).astype(np.float32)
        curves[0, i, i] = doppler_linear(event_t[i], 100., 60., 1000., center)
        if i < 2:
            decoy = doppler_linear(t, 132., 40., 1400., center)
            W += (25 * envelope * np.exp(-0.5 * ((f[:, None] - decoy) / 0.7) ** 2)).astype(np.float32)
            curves[1, i, i] = doppler_linear(event_t[i], 132., 40., 1400., center)
            # Stronger multi-harmonic distraction; sequence must break this tie.
            decoy2 = doppler_linear(t, 155., 45., 1800., center)
            for h in (1, 2, 3):
                W += (10 * envelope * np.exp(-0.5 * ((f[:, None] - h * decoy2) / 0.7) ** 2)).astype(np.float32)
            curves[2, i, i] = doppler_linear(event_t[i], 155., 45., 1800., center)
    return dict(t=t, f=f, W=W, event_t=event_t, predicted_hz=curves,
                names=np.array(['truth', 'bright_single_tone', 'two_event_decoy']),
                anchor_passages=np.array([[0, 1], [0, 1], [0, 1]]))


def compare(bundle):
    spec = {k: bundle[k] for k in ('t', 'f', 'W')}
    if 'gated' in bundle:
        spec['gated'] = bundle['gated']
    times, predicted = bundle['event_t'], bundle['predicted_hz']
    if predicted.ndim != 4 or predicted.shape[1] != len(times) or predicted.shape[3] != times.shape[1]:
        raise ValueError('predicted_hz must have axes candidate,event,unique passage,time')
    rows = []
    for k, name in enumerate(bundle['names']):
        quality = np.full(predicted.shape[1:3], -np.inf)
        details = []
        baseline = 0.0
        for i in range(len(times)):
            for j in range(predicted.shape[2]):
                hz = predicted[k, i, j]
                if not np.isfinite(hz).any():
                    continue
                result = harmonic_evidence(spec, times[i], hz, sample_spec)
                quality[i, j] = result['score']
                details.append(dict(event=i, passage=j, **result))
            if i < 2:
                j = int(bundle['anchor_passages'][k, i])
                hz = predicted[k, i, j]
                if not np.isfinite(hz).all():
                    baseline = -np.inf
                    continue
                # Exact existing brightness sampler on the SAME fixed predictions.
                # This deliberately does not reproduce the full national grid search.
                center = float(np.mean(times[i]))
                cur = {'t_rx': times[i], 'ratio': hz / 100.}
                baseline += float(_event_scores(spec, cur, 0., center, 100.,
                    (times[i, -1] - times[i, 0]) / 2, times[i, 1] - times[i, 0],
                    np.array([0.]), np.array([1.]), (1,))[0, 0])
        pair_score = sum(quality[i, int(bundle['anchor_passages'][k, i])] for i in range(2))
        seq = sequence_evidence(quality)
        rows.append(dict(candidate=str(name), baseline=baseline, harmonic_pair=float(pair_score),
                         harmonic_sequence=seq['score'], assignment=seq, evidence=details))
    for metric in ('baseline', 'harmonic_pair', 'harmonic_sequence'):
        # Competition rank: ties do not turn into fabricated wins via input order.
        for row in rows:
            row[metric + '_rank'] = 1 + sum(r[metric] > row[metric] + 1e-9 for r in rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, help='Real replay NPZ; otherwise run synthetic fixtures')
    parser.add_argument('--seeds', type=int, default=20)
    parser.add_argument('--out', type=Path, default=ROOT / 'work/harmonic_sequence/results.json')
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error('--seeds must be positive')
    if args.bundle:
        with np.load(args.bundle, allow_pickle=False) as data:
            runs = [compare(data)]
        kind = 'replay: fixed supplied predictions, not a nationwide search'
    else:
        runs = [compare(synthetic(seed)) for seed in range(args.seeds)]
        kind = 'synthetic failure-mode experiment; NOT blind1 audio'
    # Serialization marks failed hypotheses as null rather than non-standard Infinity.
    for run in runs:
        for row in run:
            for key, value in list(row.items()):
                if isinstance(value, float) and not np.isfinite(value):
                    row[key] = None
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    report = dict(kind=kind, source_commit=commit, production_changed=False, runs=runs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print(kind)
    for row in runs[0]:
        print(row['candidate'], {key: row[key] for key in
              ('baseline', 'harmonic_pair', 'harmonic_sequence', 'baseline_rank',
               'harmonic_pair_rank', 'harmonic_sequence_rank')})
    if not args.bundle:
        for metric in ('baseline', 'harmonic_pair', 'harmonic_sequence'):
            wins = sum(run[0][metric] > max(r[metric] for r in run[1:]) + 1e-9 for run in runs)
            print(f'Truth unique first under {metric}: {wins}/{len(runs)} fixtures')
    print(args.out)


if __name__ == '__main__':
    main()
