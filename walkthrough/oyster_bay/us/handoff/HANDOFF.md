# v3.2 build: hand-off (2026-11-29)

The plan is [PLAN_v3.2.md](../PLAN_v3.2.md) on `dev/v3.2-plan` (§5: decisions). Everything below was built on a
machine with **no ADS-B data, no spectrograms and no ffmpeg**. It was checked only with unit tests (324+), ruff and
synthetic harnesses. **Nothing has been run on real recordings.**

## Branches (stacked, each on the one before; all pushed, none merged)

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
| `dev/v32-d` | 5d: K-only picker (plain re-trace (afg edit), physical merge, σ-aware seed guard) | **implemented, NOT reviewed** |

`pr/` holds each branch's PR description: what it does, which outputs change, and what must be checked on real data.
`harness/` holds the synthetic scripts used for those checks. They read the scratch folder and the repository root
from `SCRATCH` and `REPO` (the shell scripts) or from their own location (the Python ones); set those before reusing.

## Still to do (in order)

1. **Review and fix 5d** (`dev/v32-d`): two reviewers (statistics and correctness; mode-A identity, completeness and
   rules), then fixes.
2. **5e** (`dev/v32-e`, not started):
   - `regress.py` runs K and C at τ ∈ {3, 15, 60} plus the `--wrong-time` and `--wrong-date` options;
   - `dev/selftest_shift.py`;
   - a K/C section in `trace_report.py` and `slides.py`, with mode-A HTML unchanged;
   - `us/V3.2.md` (every setting with its source, plus the real-data checks owed);
   - `regress.py` grading reports (fit − truth)/σ for v, d and t_cpa of K's measured fits and of the picker's fits,
     from `DEV_TRUTH`, as a check and never as a setting (PLAN PR-5; 5d review). Only aggregates may be committed.
3. **PR-6 blind protocol** (plan §2 PR-6, §4): a grader tool for opaque-label `inputs.json` with a salted commitment,
   pre-registered rules in BLIND.md, a machine check in `blind_check.sh`, the batch script, and a dress rehearsal.
4. **On a machine with the data (≥ 15 GB RAM, ffmpeg, about 10 GB disk for two ADS-B days):**
   - **Step 0:** reproduce the committed v3.1 records on `main`, tag `pipeline-v3.1`, then check determinism with
     `us/dev/golden.py`.
   - **Hash gates:** `golden.py` compare on every dev clip for each no-result-change branch (PR-0, PR-1, PR-1b, PR-2,
     PR-3, and 5a-5d's mode A).
   - **v3.1.1 diffs:** each 4a-4d per-clip diff, redacted, with the gates: TS03 byte-identical; TS05 and TS02's
     1,523 km finalist never located; no "located" more than 5 km off.
   - **K/C on dev clips:** the self-tests and the runtime. Re-decide the 19 decoys after timing a run on Oyster Bay.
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

**Do not run TS07-TS20** until v3.2 is frozen and PR-6 exists. The blind batch spends all fourteen at once (plan §4).
