"""Check measured TS01 ridges against frequency-shifted controls in real audio.

This is NOT a flight-pair/geolocation benchmark: references were traced from the
same audio. It tests whether the proposed local harmonic score behaves sensibly
on the downloaded recording before attempting a nationwide replay.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from diagnose import sample_spec
from afg.audio import compute_spectrogram
from scoring import harmonic_evidence, sequence_evidence

# Only the decoder is local; keep the installed NumPy/SciPy pair preferred.
sys.path.append(str(ROOT / 'work/harmonic_sequence/deps'))
import soundfile as sf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref', default='HEAD')
    parser.add_argument('--recording', choices=('TS01', 'TS01_v3'), default='TS01_v3',
                        help='Published configurations for the fixed TS01 audio asset')
    parser.add_argument('--out', type=Path, default=ROOT / 'work/harmonic_sequence/v3/real_audio.json')
    args = parser.parse_args()
    commit = subprocess.check_output(['git', 'rev-parse', args.ref], text=True).strip()
    code_commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    prefix = f'walkthrough/oyster_bay/us/recordings/{args.recording}/'
    config = json.loads(subprocess.check_output(['git', 'show', f'{commit}:{prefix}config.json'], text=True))
    # Anchor events first, then the same configured holdouts; no answer-key access.
    events = [Path(name).stem for name in config['events']]
    events += [Path(h['fit']).stem for h in config.get('holdouts', []) if h.get('fit')]
    events = list(dict.fromkeys(events))
    shifts = (-30., -20., -10., 0., 10., 20., 30.)
    clock_scores = {dt: [] for dt in shifts}
    clock_brightness = {dt: [] for dt in shifts}
    clip = ROOT / 'test-suite/clips/TS01.flac'
    result = {'kind': 'real-audio ridge diagnostic, NOT a location or flight-pair test',
              'source_commit': commit, 'data_ref_commit': commit, 'code_commit': code_commit,
              'diagnostic_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'experimental_scorer_sha256': hashlib.sha256((HERE / 'scoring.py').read_bytes()).hexdigest(),
              'recording_config': prefix + 'config.json',
              'audio_sha256': hashlib.sha256(clip.read_bytes()).hexdigest(),
              'controls': 'same measured ridge shifted -20 to +20 Hz; no time/pitch fitting',
              'spectrogram_settings': {'fmax': 1200., 'gate': False, 'local_hz': 20.},
              'clock_control_note': ('Fixed event-to-passage associations at shared offsets; '
                                     'not ambiguous sequence assignment, geographic candidates, or UTC recovery'),
              'events': []}
    for event in events:
        raw = subprocess.check_output(['git', 'show', f'{commit}:{prefix}{event}.csv'], text=True)
        trace = np.array([[float(x) for x in line.split(',')[:2]]
                          for line in raw.splitlines() if line.strip() and line[:1] not in '#t'])
        times = np.arange(trace[:, 0].min(), trace[:, 0].max(), .5)
        hz = np.interp(times, trace[:, 0], trace[:, 1])
        start, end = max(0, times.min() - 65), times.max() + 65
        with sf.SoundFile(clip) as source:
            fs = source.samplerate
            first = int(start * fs)
            source.seek(first)
            wave = source.read(int((end - start) * fs), dtype='float32')
        if wave.ndim > 1:
            wave = wave.mean(axis=1)
        spec = compute_spectrogram(wave, fs, fmax=1200., gate=False, local_hz=20.)
        spec['t'] += first / fs
        candidates = []
        for shift in range(-20, 21):
            pred = hz + shift
            baseline = float(sample_spec(spec, times, pred).mean())
            score = harmonic_evidence(spec, times, pred, sample_spec)
            candidates.append(dict(shift_hz=shift, baseline=baseline, **score))
        reference = next(row for row in candidates if row['shift_hz'] == 0)
        ranks = {metric: 1 + sum(row[metric] > reference[metric] + 1e-9 for row in candidates)
                 for metric in ('baseline', 'score')}
        result['events'].append(dict(event=event, reference_ranks=ranks, candidates=candidates))
        for dt in shifts:
            clock_scores[dt].append(harmonic_evidence(spec, times + dt, hz, sample_spec)['score'])
            clock_brightness[dt].append(float(sample_spec(spec, times + dt, hz).mean()))
        print(event, 'reference rank among 41 frequency shifts:', ranks,
              'harmonic support:', reference['support_by_harmonic'])
    clocks = []
    for dt in shifts:
        quality = np.full((len(events), len(events)), -np.inf)
        np.fill_diagonal(quality, clock_scores[dt])
        sequence = sequence_evidence(quality)
        clocks.append(dict(offset_seconds=dt, baseline_pair=sum(clock_brightness[dt][:2]),
                           harmonic_pair=sum(clock_scores[dt][:2]),
                           harmonic_sequence=sequence['score'], event_scores=clock_scores[dt],
                           assignment=sequence))
    zero = next(row for row in clocks if row['offset_seconds'] == 0)
    ranks = {metric: 1 + sum(row[metric] > zero[metric] + 1e-9 for row in clocks)
             for metric in ('baseline_pair', 'harmonic_pair', 'harmonic_sequence')}
    result.update(clock_controls=clocks, zero_offset_ranks=ranks)
    print('Zero shared-offset ranks among seven timing controls:', ranks)
    out = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(out)


if __name__ == '__main__':
    main()
