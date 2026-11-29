"""Grade a written v3.1 reranking by known flight-pair identity only (after ranking, separately).

It reads no coordinates and changes nothing in the ranking. For every variant it
reports where the known pair's answer group lands, against the v3.1 baseline
order (answer_p_luck, ties kept), and the score gap to the best other group.

    python experiments/harmonic_sequence/grade_v31.py --input RUN/shared_ranking_v31.json --pair HEX1 HEX2
"""
import argparse
import json
from pathlib import Path


def summarize(report, pair):
    rows = report['candidates']
    wanted = {p.lower() for p in pair}
    hits = [r for r in rows if {r['hex1'].lower(), r['hex2'].lower()} == wanted]
    out = dict(pool_size=report['pool_size'], eligible=report['eligible'], answer_groups=report['answer_groups'],
               baseline_verdict=report['baseline_verdict'], pair_present=bool(hits))
    if not hits:
        return out
    groups = {r['answer_group'] for r in hits}
    best = min(hits, key=lambda r: (r['baseline_group_rank'], r['candidate_index']))
    out['baseline'] = dict(candidate_number=best['candidate_index'] + 1, audio_rank=best['audio_rank'],
                           group_rank=best['baseline_group_rank'], groups_tied=best['baseline_groups_tied'],
                           in_baseline_finalists=best['candidate_index'] in (report['baseline_finalists'] or []),
                           answer_p_luck=best['answer_p_luck'])
    out['variants'] = {}
    for name in report['variants']:
        def score(r, name=name):
            return r['variants'][name].get('score', 0.0)
        mine = max(hits, key=score)
        other = [score(r) for r in rows if r['answer_group'] not in groups]
        top_other = max(other) if other else None
        v = mine['variants'][name]
        out['variants'][name] = dict(
            candidate_number=mine['candidate_index'] + 1, candidate_rank=v['rank'], group_rank=v['group_rank'],
            score=v.get('score'), event_scores=v.get('event_scores'), clock_correction_s=v.get('delta'),
            gap_to_best_other_group=None if top_other is None else v.get('score', 0.0) - top_other,
            matches=[dict(event=a['event'], icao=a['icao'], score=a['score'], raw_rms_hz=a['raw_rms_hz'],
                          pitch_step=a['pitch_step'], scales=a['scales'],
                          event_delta=a.get('event_delta')) for a in v.get('assignments', [])])
    out['interpretation'] = 'ranks within this v3.1 finalist pool; fit scores are not probabilities or confidence'
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--pair', nargs=2, required=True, help='ICAO hex codes of the known pair')
    args = parser.parse_args()
    report = json.loads(args.input.read_text(encoding='utf-8'))
    result = summarize(report, args.pair)
    target = args.input.with_name(args.input.stem + '_grade.json')
    target.write_text(json.dumps(result, indent=1, allow_nan=False), encoding='utf-8')
    print(json.dumps(result, indent=1, allow_nan=False))


if __name__ == '__main__':
    main()
