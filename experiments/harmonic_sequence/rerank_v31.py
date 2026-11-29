"""Rerank a pipeline-v3.1 finalist pool against every flyover on one recording clock.

Reads the v3.1 step 5 output (holdout.json) of one run and scores each eligible
finalist with shared_curve.py. It does not change the v3.1 search, verdict or
saved files and reads no answer key. It writes ranks, fit scores and its own
luck-screened verdict (below) beside v3.1's, for a later, separate grading step.

Eligibility follows v3.1: finalists marked left_out (searches built on a
suspect flyover) are excluded, and answer groups are v3.1's own. The baseline
order is v3.1's answer_p_luck (smaller is better), with ties kept as ties.

Run it with the same environment as the pipeline run, pointing --us at the
v3.1 walkthrough code that produced the run:

    WALK_DATA=/data RECORDING=/path/to/us/recordings/NAME \\
        python experiments/harmonic_sequence/rerank_v31.py --us /path/to/us

Variants rescore the same passages with one ingredient changed (diagnostic
controls, not alternatives to pick from after seeing the answer):
    v31               primary: v3.1 pitch model, shared clock, balanced halves, all flyovers
    v3_pitch          the completed v3 replay's pitch model (no geometric-mean bound)
    independent_clock each flyover may take its own clock correction
    pooled_residuals  every valid trace point weighted equally (no half balancing)
    no_step_charge    pitch-step model without the 0.05 complexity charge
    anchors_only      only the candidate's search anchors (what the search already fit)
    holdouts_only     only the candidate's own held-out flyovers (v3.1's evidence set)

Decision rule for the primary variant (fixed before the v3.1 TS01 rerank was run; mirrors v3.1's luck check):
    Luck samples: at every eligible finalist, the candidate's held-out flyovers are moved together to each of
    v3.1's 20 wrong times (step5_holdout.SHIFTS, skipping a shift that lands a moved flyover within HOLD_TOL + 5 s
    of another measured flyover); its anchors stay at their real times. The whole candidate is rescored with the
    same shared clock, pitch model and assignment. An answer group's luck sample is the best of its members.
    E[others] = (number of other groups) * (luck samples of other groups scoring >= the top score, + 1)
                / (luck samples of other groups, + 1)
    Verdict: "not located" if no group explains a held-out flyover (all their held-out event scores are zero);
    "ambiguous" if several groups tie for the top score, or E[others] >= 0.5; otherwise "located".
    Like v3.1's verdict this is a luck screen, not a calibrated probability that the answer is right.
"""
import argparse
import dataclasses
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rerank_ts01 import propose_passages, sha256  # noqa: E402
from shared_curve import V31, Settings, score_candidate  # noqa: E402

DELTAS = np.arange(-5.0, 5.01, 1.0)
PRIMARY = 'v31'
VARIANTS = {
    'v31': dict(settings=V31),
    'v3_pitch': dict(settings=Settings()),
    'independent_clock': dict(settings=V31, clock_mode='independent'),
    'pooled_residuals': dict(settings=dataclasses.replace(V31, balanced_halves=False)),
    'no_step_charge': dict(settings=dataclasses.replace(V31, pitch_step_penalty=0.0)),
    'anchors_only': dict(settings=V31, events='anchors'),
    'holdouts_only': dict(settings=V31, events='holdouts'),
}


E_OTHERS_MAX = 0.5                      # as v3.1: "located" needs fewer than 0.5 other answers expected by luck


def shared_verdict(group_scores, group_luck, group_explains_holdout, tol=1e-12):
    """Luck screen for the shared score (see the module docstring). Inputs are dicts keyed by answer group:
    the group's real score, its luck-sample scores, and whether it explains any held-out flyover."""
    ordered = sorted(group_scores, key=lambda g: -group_scores[g])
    top = ordered[0]
    best = group_scores[top]
    tied = [g for g in ordered if group_scores[g] >= best - tol]
    others = [g for g in group_scores if g != top]
    samples = [s for g in others for s in group_luck.get(g, [])]
    reach = sum(s >= best - tol for s in samples)
    e_others = len(others) * (reach + 1) / (len(samples) + 1) if others else 0.0
    own = group_luck.get(top, [])
    own_luck = (sum(s >= best - tol for s in own) + 1) / (len(own) + 1)
    if not any(group_explains_holdout.get(g) for g in group_scores):
        verdict = 'not located: no answer explains a held-out flyover'
    elif len(tied) > 1:
        verdict = f'ambiguous: {len(tied)} answers tie for the top shared score'
    elif e_others >= E_OTHERS_MAX:
        verdict = f'ambiguous: the top score could be luck ({e_others:.2f} other answers expected to reach it)'
    elif not group_explains_holdout.get(top):
        verdict = 'ambiguous: the top answer explains no held-out flyover'
    else:
        verdict = 'located'
    return dict(verdict=verdict, top_group=top, top_score=best, groups_tied_first=len(tied),
                expected_chance_others=e_others, luck_samples_other_groups=len(samples),
                luck_samples_reaching_top=reach, top_group_own_luck=own_luck,
                gap_to_second_group=(best - group_scores[ordered[1]]) if len(ordered) > 1 else None)


def ok_shifts(events, holdout_names, shifts, tol):
    """v3.1's rule per moved flyover: a shift may not land it within tol of another measured flyover."""
    moved = [e for e in events if e['name'] in holdout_names]
    return [q for q, sh in enumerate(shifts)
            if all(abs(m['t'] + sh - e['t']) > tol for m in moved for e in events if e is not m)]


def shifted(event, sh, q):
    tt, ff = event['trace']
    return dict(event, name=f'{event["name"]}@shift{q}', trace=(tt + sh, ff), t=event['t'] + sh, shifted_by=sh)


def near_any(passages, rec_start, events, slack):
    """Passages whose closest approach can fall inside some event's timing gate at any allowed clock."""
    times = np.array([rec_start + e['t'] for e in events])
    return [p for p in passages if np.min(np.abs(p['t_cpa_rx'] - times)) <= slack]


def head(path):
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=path, text=True,
                                       env=dict(os.environ, GIT_CONFIG_COUNT='0')).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def competition_ranks(values, smaller_is_better=False, tol=1e-12):
    """1 + number strictly better; ties share a rank and never depend on input order."""
    v = np.asarray(values, dtype=float)
    better = (v[None, :] < v[:, None] - tol) if smaller_is_better else (v[None, :] > v[:, None] + tol)
    return (1 + better.sum(axis=1)).tolist()


def allowed_deltas(candidate, clock, slack):
    """v3.1 clock option: keep the common correction inside the given start window."""
    if not clock:
        return DELTAS
    limit = clock['tol_s'] + slack
    keep = np.abs(candidate['rec_start_utc'] + DELTAS - clock['rec_start_utc']) <= limit + 1e-9
    return DELTAS[keep] if keep.any() else np.array([0.0])


def build_passages(candidate, proposals, by_row, icaos, model, trajectories, events, baseline):
    """Unique physical passages near the candidate, exactly as in the completed v3 replay."""
    from afg.geo import geodetic_to_ecef
    observer = geodetic_to_ecef(candidate['lat'], candidate['lon'], candidate['elev'] + 2.0)
    passages, seen = [], set()
    unavailable = duplicate_aliases = 0
    for row, emission_time in proposals:
        for fid, a, b in by_row.get(row, []):
            if not a - 30.0 <= emission_time <= b + 30.0:
                continue
            curve = model.curve(fid, observer, emission_time, half_s=100.0)
            if curve is None:
                unavailable += 1
                continue
            curve_start, _ = trajectories.flight_slice(fid, emission_time - 140.0, emission_time + 140.0)
            minimum_sample = int(curve_start + np.argmin(curve['rng']))
            passage_id = f'{icaos[row]}:{fid}:sample{minimum_sample}'
            if passage_id in seen:
                duplicate_aliases += 1
                continue
            seen.add(passage_id)
            lo, hi = trajectories.flight_slice(fid, emission_time - 150.0, emission_time + 150.0)
            gates = {event['name']: bool(baseline.power_gate(trajectories, lo, hi, observer, emission_time, event))
                     for event in events}
            passages.append(dict(id=passage_id, icao=str(icaos[row]), fid=fid, t_rx=curve['t_rx'],
                                 ratio=curve['ratio'], rng=curve['rng'], t_cpa_rx=float(curve['t_cpa_rx']),
                                 power_gate_by_event=gates, minimum_sample=minimum_sample,
                                 cpa_at_curve_edge=bool(curve['edge'])))
    return passages, unavailable, duplicate_aliases


def compact(score, passages):
    """Assignments with flight identity; drop the per-sample arrays."""
    out = dict(score)
    out['assignments'] = []
    for a in score['assignments']:
        p = passages[a['passage_index']]
        out['assignments'].append(dict(a, icao=p['icao'], fid=p['fid'], cpa_at_curve_edge=p['cpa_at_curve_edge']))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--us', type=Path, required=True, help='v3.1 walkthrough/oyster_bay/us directory')
    parser.add_argument('--out', default='shared_ranking_v31.json', help='file name inside the run folder')
    parser.add_argument('--no-luck', dest='luck', action='store_false',
                        help='skip the wrong-time luck samples (no verdict is then possible)')
    args = parser.parse_args()
    us = args.us.resolve()
    for name in ('WALK_DATA', 'RECORDING'):
        if not os.environ.get(name):
            raise SystemExit(f'set {name} as for the pipeline run')
    experiment_commit, pipeline_commit = head(HERE), head(us)
    sys.path.insert(0, str(us))
    import step5_holdout as baseline

    import common

    from afg.scoring import CurveModel
    from afg.tracks import Flights, Resampled
    from flyloc import geo
    if not hasattr(common, 'CLOCK') or not hasattr(baseline, 'flyovers'):
        raise SystemExit(f'{us} does not look like pipeline v3.1 (no CLOCK option)')

    start = time.time()
    path = common.WORK / 'holdout.json'
    saved = json.loads(path.read_text(encoding='utf-8'))
    pool = saved['candidates']
    live = [i for i, c in enumerate(pool) if not c.get('left_out')]
    excluded = {i: pool[i]['left_out'] for i in range(len(pool)) if i not in live}
    candidates = [pool[i] for i in live]
    if not candidates:
        raise SystemExit('no eligible (not left_out) finalists to rerank')
    required = ('lat', 'lon', 'elev', 'rec_start_utc', 'hex1', 'hex2', 'answer_group', 'answer_p_luck')
    if any(not all(k in c for k in required) for c in candidates):
        raise ValueError('every eligible v3.1 finalist needs geometry, clock, identities and its answer group')
    events = baseline.flyovers()
    if any(e['trace'] is None for e in events):
        raise ValueError('shared scoring requires a measured trace for every flyover')
    names = [e['name'] for e in events]
    print(f'{len(pool)} finalists, {len(candidates)} eligible ({len(excluded)} left out); '
          f'flyovers {names}; clock option {"on" if common.CLOCK else "off"}', flush=True)

    z, cls, proposals, windows = propose_passages(candidates, events, common, geo)
    icaos = z['icao'].copy()
    track_file = common.WORK / 'tracks_shared_v31.npz'
    owner = common.afg_tracks(z, cls, windows, track_file) if windows else {}
    del z, cls
    by_row = {}
    for fid, (row, a, b) in owner.items():
        by_row.setdefault(int(row), []).append((int(fid), float(a), float(b)))
    trajectories = model = None
    if owner:
        trajectories = Resampled(Flights(track_file), dt=1.0)
        model = CurveModel(trajectories, common.C)

    rows = []
    for k, c in enumerate(candidates):
        passages, unavailable, aliases = (build_passages(c, proposals[k], by_row, icaos, model, trajectories,
                                                         events, baseline) if model else ([], 0, 0))
        deltas = allowed_deltas(c, common.CLOCK, getattr(common, 'CLOCK_SLACK', 0.0))
        anchors = [e for e in events if e['name'] in c['search_events']]
        holdouts = [e for e in events if e['name'] not in c['search_events']]
        results = {}
        for vname, v in VARIANTS.items():
            subset = {'anchors': anchors, 'holdouts': holdouts}.get(v.get('events'), events)
            if not subset:
                results[vname] = None
                continue
            s = score_candidate(subset, passages, float(c['rec_start_utc']), deltas=deltas,
                                settings=v['settings'], clock_mode=v.get('clock_mode', 'shared'))
            results[vname] = compact(s, passages)
        rows.append(dict(candidate_index=live[k], audio_rank=c.get('audio_rank'), search=c.get('search'),
                         search_events=c.get('search_events'), hex1=c['hex1'], hex2=c['hex2'],
                         flight1=c.get('flight1'), flight2=c.get('flight2'),
                         answer_group=c['answer_group'], answer_p_luck=float(c['answer_p_luck']),
                         holdout_confirmed=c.get('holdout_confirmed'),
                         proposed_passages=len(proposals[k]), passages=len(passages),
                         unavailable_curves=unavailable, duplicate_passage_aliases=aliases,
                         edge_curves=sum(p['cpa_at_curve_edge'] for p in passages),
                         clock_deltas_s=[float(d) for d in deltas], variants=results))
        p = results[PRIMARY]
        print(f'  {k + 1:3d}/{len(candidates)} finalist #{live[k] + 1} (audio #{c.get("audio_rank")}): '
              f'{p["score"]:.6f} [{", ".join(f"{x:.3f}" for x in p["event_scores"])}], clock {p["delta"]:+.0f} s, '
              f'{len(passages)} passages', flush=True)
    del trajectories, model

    # Luck samples for the primary variant: held-out flyovers moved to v3.1's wrong times, anchors kept.
    luck_s = time.time()
    shifts = np.asarray(baseline.SHIFTS, dtype=float)
    plans, luck_events, known = [], list(events), {e['name'] for e in events}
    for c in candidates:
        hold = {e['name'] for e in events if e['name'] not in c['search_events']}
        cases = []
        for q in (ok_shifts(events, hold, shifts, common.HOLD_TOL + 5.0) if args.luck and hold else []):
            moved = [shifted(e, shifts[q], q) if e['name'] in hold else e for e in events]
            cases.append((q, moved))
            for e in moved:
                if e['name'] not in known:
                    known.add(e['name'])
                    luck_events.append(e)
        plans.append(cases)
    if any(plans):
        z, cls, proposals, windows = propose_passages(candidates, luck_events, common, geo)
        icaos = z['icao'].copy()
        track_file = common.WORK / 'tracks_shared_v31_luck.npz'
        owner = common.afg_tracks(z, cls, windows, track_file) if windows else {}
        del z, cls
        by_row = {}
        for fid, (row, a, b) in owner.items():
            by_row.setdefault(int(row), []).append((int(fid), float(a), float(b)))
        trajectories = model = None
        if owner:
            trajectories = Resampled(Flights(track_file), dt=1.0)
            model = CurveModel(trajectories, common.C)
        settings = VARIANTS[PRIMARY]['settings']
        slack = settings.timing_tolerance + float(np.max(np.abs(DELTAS))) + 1.0
        for k, (c, cases) in enumerate(zip(candidates, plans)):
            if not cases:
                continue
            passages = (build_passages(c, proposals[k], by_row, icaos, model, trajectories, luck_events,
                                       baseline)[0] if model else [])
            deltas = allowed_deltas(c, common.CLOCK, getattr(common, 'CLOCK_SLACK', 0.0))
            samples = []
            for q, moved in cases:
                usable = near_any(passages, float(c['rec_start_utc']), moved, slack)
                s = score_candidate(moved, usable, float(c['rec_start_utc']), deltas=deltas, settings=settings)
                samples.append(dict(shift_index=int(q), shift_s=float(shifts[q]), score=s['score'],
                                    event_scores=s['event_scores']))
            rows[k]['luck_samples'] = samples
            print(f'  luck {k + 1:3d}/{len(candidates)}: {len(samples)} wrong times, best '
                  f'{max(x["score"] for x in samples):.4f} (real {rows[k]["variants"][PRIMARY]["score"]:.4f})',
                  flush=True)
        del trajectories, model
    luck_elapsed = time.time() - luck_s

    # Candidate and answer-group ranks per variant; the v3.1 baseline is answer_p_luck over the same groups.
    group_ids = sorted({r['answer_group'] for r in rows})
    base_p = [min(r['answer_p_luck'] for r in rows if r['answer_group'] == g) for g in group_ids]
    base_rank = dict(zip(group_ids, competition_ranks(base_p, smaller_is_better=True)))
    summary = {}
    for vname in VARIANTS:
        scores = [r['variants'][vname]['score'] if r['variants'][vname] else 0.0 for r in rows]
        cand_rank = competition_ranks(scores)
        group_score = [max(s for s, r in zip(scores, rows) if r['answer_group'] == g) for g in group_ids]
        g_rank = dict(zip(group_ids, competition_ranks(group_score)))
        ordered = sorted(zip(group_score, group_ids), key=lambda x: -x[0])
        for r, rank in zip(rows, cand_rank):
            r['variants'][vname] = dict(r['variants'][vname] or {}, rank=rank, group_rank=g_rank[r['answer_group']])
        summary[vname] = dict(top_group=ordered[0][1], top_group_score=ordered[0][0],
                              gap_to_second_group=(ordered[0][0] - ordered[1][0]) if len(ordered) > 1 else None,
                              groups_tied_first=sum(abs(s - ordered[0][0]) <= 1e-12 for s, _ in ordered))
    for r in rows:
        r['baseline_group_rank'] = base_rank[r['answer_group']]
        r['baseline_groups_tied'] = sum(1 for g in group_ids if base_rank[g] == r['baseline_group_rank'])

    decision = None
    if args.luck and any('luck_samples' in r for r in rows):
        g_score, g_luck, g_explains = {}, {}, {}
        for g in group_ids:
            members = [r for r in rows if r['answer_group'] == g]
            g_score[g] = max(r['variants'][PRIMARY]['score'] for r in members)
            by_q = {}
            for r in members:
                for x in r.get('luck_samples', []):
                    by_q[x['shift_index']] = max(by_q.get(x['shift_index'], 0.0), x['score'])
            g_luck[g] = list(by_q.values())
            g_explains[g] = any(a['event'] not in r['search_events'] and a['score'] > 0
                                for r in members for a in r['variants'][PRIMARY].get('assignments', []))
        decision = shared_verdict(g_score, g_luck, g_explains)
        top_members = [r for r in rows if r['answer_group'] == decision['top_group']]
        decision['top_candidate_number'] = 1 + max(
            top_members, key=lambda r: r['variants'][PRIMARY]['score'])['candidate_index']
        decision['rule'] = (f'located iff one group has the top shared score, it explains a held-out flyover, and '
                            f'E[others] < {E_OTHERS_MAX} from wrong-time luck samples (module docstring)')
    elif args.luck:
        # No finalist has a held-out flyover (or none could be moved): nothing can be screened for luck.
        decision = dict(verdict='not located: no held-out flyover to check', top_group=None,
                        top_candidate_number=None, expected_chance_others=None,
                        rule='no held-out flyover, so no answer explains one (module docstring)')
    rows.sort(key=lambda r: (r['variants'][PRIMARY]['rank'], r['candidate_index']))

    sources = [Path(__file__), HERE / 'shared_curve.py', HERE / 'rerank_ts01.py', us / 'common.py',
               us / 'step5_holdout.py', common.REC / 'config.json']
    for e in events:
        fit_path = common.REC / e['fit']
        sources.extend((fit_path, fit_path.parent / common.read_json(fit_path)['trace_csv']))
    report = dict(kind='all-event shared-clock reranking of a v3.1 finalist pool; not a confidence verdict',
                  experiment_commit=experiment_commit, pipeline_commit=pipeline_commit,
                  baseline_path=str(path), baseline_sha256=sha256(path),
                  baseline_verdict=saved.get('verdict'), baseline_finalists=saved.get('finalists'),
                  baseline_expected_chance_others=saved.get('expected_chance_others'),
                  suspect_flyovers=saved.get('suspect_flyovers'),
                  source_sha256={str(p): sha256(p) for p in sources},
                  primary_variant=PRIMARY,
                  variants={k: dict(settings=dataclasses.asdict(v['settings']),
                                    clock_mode=v.get('clock_mode', 'shared'), events=v.get('events', 'all'))
                            for k, v in VARIANTS.items()},
                  clock_option=common.CLOCK or None, shared_clock_deltas_s=DELTAS.tolist(),
                  proposal_policy=dict(radius_m=common.HOLD_R, timing_tolerance_s=common.HOLD_TOL + 5.0,
                                       speed_range_m_s=list(common.HOLD_V), closest_sample_per_piece=True,
                                       limitation='nearest-per-piece proposals can miss repeated passes '
                                                  'within one piece'),
                  events=[dict(name=e['name'], t=e['t'], f0=e['f0'], rms=e['rms']) for e in events],
                  pool_size=len(pool), eligible=len(candidates),
                  left_out={str(i + 1): why for i, why in excluded.items()},
                  answer_groups=len(group_ids), summary=summary, shared_decision=decision,
                  luck_shifts_s=[float(s) for s in baseline.SHIFTS], luck_elapsed_s=luck_elapsed,
                  same_events_for_every_candidate=True, answer_key_read=False,
                  elapsed_s=time.time() - start, candidates=rows)
    out = common.WORK / args.out
    tmp = out.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(report, indent=1, allow_nan=False), encoding='utf-8')
    tmp.replace(out)
    print(f'baseline v3.1: {saved.get("verdict")}', flush=True)
    for vname, s in summary.items():
        gap = 'n/a' if s['gap_to_second_group'] is None else f'{s["gap_to_second_group"]:.4f}'
        print(f'  {vname:18s} top group {s["top_group"]} score {s["top_group_score"]:.4f}, gap {gap}, '
              f'{s["groups_tied_first"]} tied first', flush=True)
    if decision and decision.get('top_group') is not None:
        print(f'shared-score verdict ({PRIMARY}): {decision["verdict"]}; top finalist '
              f'#{decision["top_candidate_number"]}, E[others] {decision["expected_chance_others"]:.3f} from '
              f'{decision["luck_samples_other_groups"]} luck samples', flush=True)
    elif decision:
        print(f'shared-score verdict ({PRIMARY}): {decision["verdict"]}', flush=True)
    print(f'wrote {out} in {time.time() - start:.1f} s; no answer key read', flush=True)


if __name__ == '__main__':
    main()
