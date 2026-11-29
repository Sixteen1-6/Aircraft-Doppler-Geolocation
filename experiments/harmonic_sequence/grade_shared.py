"""Grade a previously written reranking by known flight-pair identity only.

This command is separate from scoring. It does not feed labels back into the
candidate generator or scorer, and it does not expose microphone coordinates.
"""
import argparse
import json
from pathlib import Path

from run_ts01 import DATA


def summarize(report, pair):
    rows = report['candidates']
    wanted = set(pair)
    found = [r for r in rows if {r['hex1'], r['hex2']} == wanted]
    if not found:
        return {'candidate_count': len(rows), 'pair_present': False}
    hits = []
    for row in found:
        original = row['original_candidate']
        old = row['baseline_holdout_evidence']
        tied = sum(abs(r['baseline_holdout_evidence'] - old) <= 1e-12 for r in rows)
        old_rank = row['baseline_evidence_rank']
        hits.append(dict(candidate_index=row['candidate_index'],
                         baseline_primary_audio_rank=original['audio_rank'],
                         baseline_search=original['search_events'],
                         baseline_pooled_rank_range=[old_rank, old_rank + tied - 1],
                         new_rank=row['rank'], new_score=row['score'],
                         shared_clock_correction_s=row['delta'],
                         event_scores=row['event_scores'],
                         matches=[dict(event=a['event'], icao=a['icao'], score=a['score'],
                                       raw_rms_hz=a['raw_rms_hz'], pitch_step=a['pitch_step'])
                                  for a in row['assignments']]))
    return dict(candidate_count=len(rows), pair_present=True, known_pair=pair,
                event_names=[e['name'] for e in report['events']], hits=hits,
                top_scores=[dict(candidate_index=r['candidate_index'], rank=r['rank'],
                                 score=r['score'], pair=[r['hex1'], r['hex2']],
                                 event_scores=r['event_scores']) for r in rows[:5]],
                interpretation='Ranks within this regenerated finalist pool; no localization confidence claim')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pair', nargs=2, required=True)
    parser.add_argument('--input', type=Path, default=DATA / 'us/TS01_v3/shared_ranking.json')
    args = parser.parse_args()
    report = json.loads(args.input.read_text(encoding='utf-8'))
    result = summarize(report, args.pair)
    target = args.input.with_name('shared_grade.json')
    target.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
