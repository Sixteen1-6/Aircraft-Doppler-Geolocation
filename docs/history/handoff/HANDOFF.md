# v3.2 build: hand-off (2026-11-29)

**PARKED (v3.3 PR-A, 2026-12-12): mode K never runs. See [PARKED_MODE_K.md](../../../walkthrough/oyster_bay/us/PARKED_MODE_K.md); every mode K part of
this page is kept as the record of what K did, and nothing in it runs.**

The plan is [PLAN_v3.2.md](../PLAN_v3.2.md) on `dev/v3.2-plan` (§5: decisions). Everything below was built on a
machine with **no ADS-B data, no spectrograms and no ffmpeg**. It was checked only with unit tests (324+), ruff and
synthetic harnesses. **Nothing has been run on real recordings.**

## Branches (stacked, each on the one before)

**2026-12-01: the whole stack, with `dev/v3.2-plan` (PLAN_v3.2.md), was merged into `main` through PR #35 (`dev/v32-h`), and these branches and their PRs were then deleted and closed.** The table is kept as the record of what each one did; `pr/` keeps each PR's description.

| Branch | Plan item | State |
| --- | --- | --- |
| `chore/v3.2-cleanup` | PR-0 cleanup, no result change | reviewed |
| `dev/harness` | PR-1: `us/dev/regress.py`, `golden.py`, `prepare.py`, `sim_e2e.py`, `us/tests/`, root CI | reviewed |
| `dev/quiet-heard` | PR-1b: merge of `dev/quiet-check-heard-aircraft` plus its five fixes (opt-in) | reviewed |
| `dev/diagnostics` | PR-2: `candidates.json`, `*_diag.json` sidecars | reviewed |
| `dev/refactor` | PR-3: `settings.py`, importable picker and step 5 parts | reviewed |
| `dev/v311-matcher` | 4a: step 5 tests every pass (v3.1.1) | reviewed |
| `dev/v311-holdv` | 4b: HOLD_V up to 186 m/s | reviewed |
| `dev/v311-hagl` | 4c: step 2 height above ground (low sites can still change slightly; the plan's "none" is too strong) | reviewed |
| `dev/v311-heights` | 4d: one height rule in the track builder | reviewed |
| `dev/v32-a` | 5a: `inputs.json`, mode dispatch, mode C | reviewed |
| `dev/v32-b` | 5b: K seeds, hold-out admission, scoring | reviewed |
| `dev/v32-c` | 5c: K/C evidence, decoys, wrong-input checks, verdict | reviewed |
| `dev/v32-d` | 5d: K-only picker (plain re-trace (afg edit), physical merge, seed guard on afg's windows) | reviewed |
| `dev/v32-fast` | PR #16 (compiled step 4 scorer) merged in, extended to modes C and K | reviewed |
| `dev/v32-e` | 5e: regress K/C and wrong-input runs, selftest_shift, K/C reports, V3.2.md, pulls | reviewed |
| `dev/v32-f` | 5f: the pass test (heard test + v4's traffic check as one measurement) in K/C, `KC_PASS_TEST` (default `heard`), `selftest_pass.py` | reviewed |
| `dev/v32-g` | PR #32 (`./locate AUDIO DATE`, every download through aria2, dependencies by uv) merged onto 5f; then mode K's decoy runs in parallel (`KC_DECOY_JOBS`, default 1: unchanged; `pr/dev_v32-g.md`, "Parallel decoys") | tested (suite, kt_world identity), not reviewed |
| `dev/v32-h` | [PLAN_v3.2-exact.md](../PLAN_v3.2-exact.md): no decoys, no wrong-time self-test, exact times by C, K as the fallback, `WITH_A`, `./locate --with-a` (v3.2.1; `pr/dev_v32-h.md`) | built (2026-12-01): suite, ruff, mode A identity vs `dev/v32-g` (synthetic harnesses, `run.sh` stand-in); reviewed once |

`pr/` holds each branch's PR description: what it does, which outputs change, and what must be checked on real data.
`harness/` holds the synthetic scripts used for those checks. They read the scratch folder and the repository root
from `SCRATCH` and `REPO` (the shell scripts) or from their own location (the Python ones); set those before reusing.

## Still to do (in order)

Done since this hand-off was first written (2026-11-29, later):
- **5d reviewed and fixed** (`dev/v32-d`, `d895d29`; `pr/dev_v32-d.md`).
- **PR #16, the compiled step 4 scorer, merged into the stack** (`dev/v32-fast`, after 5d; `pr/dev_v32-fast.md`),
  extended to modes C and K. `STEP4_MODE=reference` reproduces v3.1.1 bit for bit; the compiled default changes
  scores in about the 7th digit with the same ranking.
- **5e built and reviewed** (`dev/v32-e`; `pr/dev_v32-e.md`):
  - regress K/C (k3, k15, c60), `--wrong-time`, `--wrong-date` and the (fit − truth)/σ pulls;
  - `dev/selftest_shift.py`;
  - the K/C report sections;
  - `us/V3.2.md`.
- **5f built** (`dev/v32-f`; `pr/dev_v32-f.md`): `pass_test.py`, PR-1b's heard test and v4's step 6 traffic check
  combined into one exchangeable-rank measurement, used in K and C only behind `KC_PASS_TEST=pass` (default `heard`:
  every K/C output as before but the recorded mode); `dev/selftest_pass.py`, its luck check without the key.
  Reviewed, with fixes (pass mode only; the heard path and mode A unchanged): an answer's "unheard" is its
  representative's; passes chain by their curves' reach; every pass of the own search planes is skipped; step 3 never
  names `KC_PASS_TEST`; `golden.py` records it; the K/C reports name the evidence used; a chain of passes reaching
  two detection groups is one item; run.sh refuses a K/C folder made under another `KC_PASS_TEST`. Open calls f1-f3,
  f5-f9 in
  V3.2.md (f1: a found pass needs 53 (2w + 1) placements, an open limit).
- **Mode K's decoy runs in parallel** (`dev/v32-g`; `pr/dev_v32-g.md`, "Parallel decoys"): `KC_DECOY_JOBS=J`
  (default 1: the old loop, call for call) runs J decoy runs at once in run.sh, each its own job with the same calls,
  logs and skip rules, so K folders are identical whatever J (kt_world: file by file) and a folder made by ada57a2
  is finished by this code and the other way round. Mode C stays one at a time. Sizing, the collision audit and a
  stopped step's partial file: V3.2.md §1.7; open calls g1-g3.
- **PR-6 (the blind protocol) is dropped**, at the user's request. See V3.2.md.
- **The real-data checks below are the user's own.** The user runs them, with PR #16's faster step 4. This session
  ran none.

**Amendment, 2026-12-01 ([PLAN_v3.2-exact.md](../PLAN_v3.2-exact.md), decided by the user):** the decoys (5c, 5e's
reports, g's parallel decoys) and the wrong-time self-test (`selftest_shift.py`, `regress.py --wrong-time` and
`--wrong-date`) are to be removed; exact start times go through mode C's pair search, with mode K only as the fallback
when the picker keeps fewer than two fly-overs; with an input, mode A's steps 2-5 run only with `WITH_A=1`. Test clips
are fed with correct start times; wrong-time behaviour is not verified for now. Built as `dev/v32-h` on `dev/v32-g` (`pr/dev_v32-h.md`).
Where the items below mention decoys, the self-tests or wrong-time runs, this amendment replaces them.

Left:
4. **On a machine with the data (≥ 15 GB RAM, ffmpeg, about 10 GB disk for two ADS-B days):**
   - **Step 0:** reproduce the committed v3.1 records on `main`, tag `pipeline-v3.1`, then check determinism with
     `us/dev/golden.py`.
   - **Hash gates:** `golden.py` compare on every dev clip for each no-result-change branch (PR-0, PR-1, PR-1b, PR-2,
     PR-3, and 5a-5d's mode A). From `dev/v32-fast` on, run them with `STEP4_MODE=reference`, and compare the compiled
     default with `golden.py close`.
   - **v3.1.1 diffs:** each 4a-4d per-clip diff, redacted, with the gates: TS03 byte-identical; TS05 and TS02's
     1,523 km finalist never located; no "located" more than 5 km off.
   - **K/C on dev clips:** the runtime of the exact route (C at 3 s) and of the K fallback, and the graded results
     at the correct start times (no decoys and no wrong-time self-test after PLAN_v3.2-exact).
   - **Truth:** `DEV_TRUTH`, made by the grader outside git on a machine that never runs the blind batch.
5. **Open: v4 (`origin/timestampaudioclipeval`).** This is another contributor's competing next version. Its step 6
   traffic check is a strong idea. But its picker rules and several step 6 settings were taken from the TS02-TS06
   gradings, it changes the no-input path, and its session had read the suite's original README (which labels
   TS07-TS10). Recommendation:
   - take its infrastructure commits (memory-mapped cache, terrain retries, parallel step 2, batched step 3) behind
     the hash gate;
   - bring step 6 in as an opt-in K/C evidence layer, after re-deriving its settings;
   - leave its picker changes out.

   The user decides between v4 and v3.2.

**Do not run TS07-TS20** until v3.2 is frozen. PR-6 is dropped, so how those clips are run blind is the user's to decide
(plan §4 assumed PR-6's custody tooling).
