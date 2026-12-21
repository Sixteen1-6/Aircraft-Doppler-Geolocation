# v3.2 PR-5d: the picker in K only (`dev/v32-d`, on `dev/v32-c`)

PLAN_v3.2 PR-5, "Picker, in K only. A keeps v3.1's picker by rule". **Mode A (no inputs.json) is unchanged:
v3.1.1, every output hash-identical to `dev/v32-c` on the synthetic harnesses; mode C never reads K's list.**
Commits: `a255177`, the hand-off `9dd5a72`, then the review fixes (see "Review fixes" at the end; the sections below
describe the fixed state).

## What

- **`kt_measure.py`** (mode K only; run.sh runs it before kt_seed). It measures the picker's MAX_TRY strongest
  falling boxes again, in the picker's order and with its tags (c1, c2, ...), into `K-<hash>/measure/`:
  1. **Plain re-trace.** `afg trace --steady 20 --plain-corridor`. The first pass finds the curve on the steady view,
     as the picker does. The second, model-guided corridor pass runs on the plain spectrogram, so the flat approach
     and departure that the steady view removes are traced and the fit gets its asymptotes back. Then `afg fit`, as
     the picker's. No new fit, and no new σ inflation.
  2. **Physical merge, in place of MERGE_GAP.** The traced pieces are taken in time order. A later piece (one that
     starts after the chain's last piece starts and ends after it ends) joins the chain when all of these hold:
     - it starts below the last piece's end, within the values of afg detect's rise tolerance, max(3 Hz, 3 %);
     - the jump is at most 10 Hz/s × gap + 2 Hz;
     - the hole is one the plan names. Either the gap lies where the joint curve has |u| ≤ 1, u = v (t − t_cpa)/d
       (window smear in the steep middle), or it is a gate's hole: its frames afg did not gate add up to no more
       than one analysis window (`win_s` from the trace header);
     - **one pass, not two planes** (review fix): the joint curve lies inside each piece's own afg search windows,
       `physics.search_constraints` of that piece's own `fit_linear` (same corr). Joint v must be in [v_min, v_max],
       joint k = v²/d in [k_min, k_max], and joint t_cpa within t_rec ± t_tol. A piece whose own fit fails or has
       n_eff < 8 gives no constraint;
     - the chain falls by at most 2v/(c+v), v being the top of afg's speed window for the joint curve. This bound is
       judged on the joint fit, so it rarely binds.

     Every candidate is tried and logged; of those that pass, the smallest gap joins (ties: the smallest jump). A
     chain is one trace file, fitted by afg fit, and replaces its pieces when that fit is admitted.
  - Output: `measure_k.json` holds every row (measured, failed, merged, replaced), what the picker did with the same
    boxes (`picker_status`, `picker_kept`), the admission and seed reasons (`admit`, `seed_why`), and every join
    tested with its numbers.
- **`kt_fits`**:
  - `load_fits(measured=)` reads that list. Rows standing for a picker's kept fit come first, under its name. Next
    come the config's kept fits that no row stands for, then the rest.
  - When K's admission refuses a standing row, the picker's own kept fit stands in, marked `"used": "picker"`
    (review fix). This does not happen when the row was refused as the same pass as a fit already taken.
  - `seed_reasons` (review fix): a fit seeds unless afg's whole speed window for it is faster than V_MAX
    (`v_min > 150`), or its whole distance window nearer than D_MIN (`d_max < 150`). The windows come from
    `search_constraints`, with nsig 3 and its floors. A fit that seeds nothing stays a hold-out.
- **`kt_seed`, `kt_score`:** the given run and every decoy read the same list. kt_score skips non-seeds.
  **`kt_verdict`** refuses a K folder whose decoys were seeded from another measurement (review fix).
- **afg** (en, synced to zh-CN by `tools/build.py`): `trace_curve(corridor_spec=)` and `trace --plain-corridor`, off
  by default, so every existing call is unchanged. Both references document it.

## Settings and their sources

| Setting | Value | Source |
|---|---|---|
| `K_TRACE_STEADY` | 20 s | the picker's own steady view (`pick_events.measure`, read by a test) |
| `K_MERGE_RISE_HZ`, `K_MERGE_RISE_REL` | 3 Hz, 3 % | the values of afg detect's rise tolerance (`max(3.0, 0.03 * median)`, read by a test); applied here to the pieces' end points |
| `K_MERGE_JUMP_HZ_S` | 10 Hz/s | afg trace's and detect's ridge jump limit (`max_jump_hz = 10 × hop` per frame, read by a test) |
| `K_MERGE_JUMP_HZ` | 2 Hz | choice: the end points are a frame and a refined bin each off the curve |
| `K_MERGE_U` | 1 | choice (PLAN PR-5: "where window smear … predicts a hole") |
| gate's hole | ungated ≤ one window | the trace's own `win_s`; no new number |
| per-piece windows | afg `search_constraints` | afg's own floored windows (nsig 3, 20 % + 4 % on v, 8 % + 4 % on k, t ± max(3σ, 4 s)) |
| piece too short | n_eff < 8 | `K_MIN_NEFF`, K's admission bar (PR-5b) |
| `K_MERGE_SMOOTH_S` | 5 s | afg detect's 5 s ridge smoothing |
| fall cap | 2v/(c+v) at search_constraints' v_max | physics (the most a straight pass can fall) and afg's window |
| seed guard | afg's v window vs V_MAX, d window vs D_MIN | the picker's cuts (V_MAX = afg plausibility's v_max, D_MIN choice since v1) on afg's windows; `K_SEED_NSIG` removed |

No number comes from a dev clip. There is no residual cut in K, no new percentage in its place and no new σ
inflation factor.

## Judgement calls (please confirm)

1. **The seed guard goes beyond the plan.** §1.2 step 1 seeds every usable fit. The guard refuses a seed only when
   no plane the picker could keep fits afg's own windows. With the floors that means v ≳ 197 m/s; the distance part
   almost never binds. An alternative is to drop the guard.
2. **The gating branch.** Accepting a hole as a gate's needs a gate mask in the spectrogram (`gated`). Without one
   only the |u| ≤ 1 rule applies.
3. **The smallest gap wins** among the candidates that pass, rather than the first that passes in time order.
4. **A fit at fit_linear's v lower bound (1 m/s) is still admitted**, as decided in PR-5b (judgement call 5). The
   review found that a departure-only plain re-trace can produce one. Adding the guard would change PR-5b's item 5.

## How it was verified (no ADS-B day or real spectrogram)

- **Mode A is hash-identical.** `harness/dev_v32-d_same_path.sh` compares `dev/v32-c` and `a255177` at one worktree
  path, with the base's golden.py, on:
  - the heights harnesses (none, mixed, sparse_mid);
  - the PR-2 e2e harness;
  - the picker on afg simulate seed 7, plain and with `--start-utc`;
  - run.sh with a stand-in interpreter and no INPUTS.

  All give **identical**. The review fixes touch no step 1-5 file, no picker file and no run.sh line. Their
  settings.py and common.py edits only remove `K_SEED_NSIG`, which mode A never read, and change comments.
- **pytest: 499 passed** (the whole `us/tests` suite), including:
  - `test_kt_measure.py`, 23 tests: the merge rule, two planes not joined, a gate's hole, an overlapping foreign
    line, the first box failing, the kept-fit fallback, the seed guard on afg's windows, the measured list, and the
    resume check;
  - `test_kt_measure_sim.py`: on afg simulate output, the plain re-trace recovers asymptote points, a split pass is
    merged, and the picker's files and its trace are unchanged;
  - afg's PlainCorridor tests.
- `ruff check .` is clean. `handoff/harness/` is now excluded: it holds scratch scripts, kept as a record. afg
  `tools/build.py check` passes.

## Must be checked on real data

1. The plain re-trace on Oyster Bay and on the split or misfit passes of TS03, TS04 and TS05: how many asymptote
   points it recovers, and how often a steady tone in the corridor is traced instead. The review's fallback keeps
   the picker's fit in that case.
2. The merge on real splits, and the per-piece window test on busy clips: how many joins it refuses, with their
   reasons, from `measure_k.json`.
3. kt_measure's runtime: one afg trace and one fit per falling box, MAX_TRY at most.
4. With `DEV_TRUTH`: (fit − truth)/σ for v, d and t_cpa of the measured fits against the picker's. This is a
   check, never a setting; it is on HANDOFF's 5e list.

## Review fixes

Two reviewers: statistics and correctness; mode-A identity, completeness and rules. Each finding was checked by two
independent skeptics.

Fixed:
- **Two planes joined into one seed** (major, confirmed by both). The rise, jump, |u| and fall tests are judged on
  the joint fit, so a free fit through two planes' pieces passed them. The repro joined 60 m/s / 600 m and
  50 m/s / 900 m into an admitted 104 m/s / 3.6 km seed. Now the joint curve must lie inside each piece's own afg
  windows. In the review's synthetic cases, every true split passes and every two-plane case fails.
- **The first box's failed trace crashed K** (major, both). corr is now taken from the first row that traced.
- **A picker kept fit vanished from K** when its re-measured row was refused (major, both). The picker's own fit
  stands in, marked. A row refused as the same pass as a fit already taken does not trigger it. A stopped pick
  falls back to candidates.json's kept row.
- **The seed guard dropped afg's floors** (both). It now reads `search_constraints`, and `K_SEED_NSIG` is removed.
  The plan's "σ-based rules keep afg's existing window floors" now holds.
- **Only the first candidate was tried** (both). Every candidate is tried and logged, and the smallest passing gap
  joins.
- **The gating branch was missing** (one of two skeptics). A gate's hole now joins outside |u| ≤ 1 when its ungated
  frames fit in one window; see judgement call 2.
- **Resuming a K folder across 5d** (one of two). kt_verdict refuses decoys seeded from another measurement.
- **`seed` meant the opposite in measure_k.json and seeds_k.json** (nit). measure_k.json now uses `seed_why`.
- **Harness scripts used the suite's ADS-B day and a contributor's home path** (both). They now use
  2024-01-01T12:00 (dev_v32-a, decision 6) and read `SCRATCH`/`REPO` or their own location.
- **The zh-CN reference lacked `--plain-corridor`** (nit). Added.
- **The rise tolerance was called "detect's own"** (nit, one of two). It is now described as the values of
  detect's tolerance, applied to end points.
- **This description was missing.** Added, and the (fit − truth)/σ check is now on HANDOFF's 5e list.

Not changed:
- A fit at the 1 m/s bound is still admitted: refuted by both skeptics as PR-5b's recorded decision. Judgement
  call 4.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
