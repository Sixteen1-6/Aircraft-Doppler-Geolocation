# Next session: build dev/v32-h (PLAN_v3.2-exact)

Written 2026-12-01 for a fresh session (local or cloud) that has none of the earlier conversation.

## The task

Build [PLAN_v3.2-exact.md](../PLAN_v3.2-exact.md) (read it first, §3 is the change list, §5 the user's decisions) on
branch `dev/v32-h`, which starts at `dev/v32-g` (PR #34, the v3.2 stack tip) plus one docs commit. When done, open
**one draft PR**, base `dev/v32-g`. Never merge. Estimated 3-5 h.

In short:
- Remove the decoys everywhere: `modes.py`, `common.kc_run`, `run.sh` (incl. the `KC_DECOY_JOBS` parallel loop),
  `settings.py`, `kt_verdict.py`, the K/C report parts of `trace_report.py`, `slides.py`, `by_hand.py`, `./locate`,
  and the tests (incl. `test_run_sh_decoy_jobs*.py`).
- Remove the wrong-time self-test: `dev/selftest_shift.py` and its test; `regress.py --wrong-time` / `--wrong-date`
  and their tests and report rows; `golden.py`'s `EXCH` taken from `KC_DECOYS`.
- `kt_verdict.decide` without decoys (table in plan §3); the verdict runs again on every `run.sh` run.
- `modes.mode_of`: C for any tolerance up to 1 h, A beyond. K only as the fallback when the picker stops with "the
  search needs two" and tol <= 15 s. `modes.py plan` prints `A needed|optional`, `RUN C ...`, `FALLBACK K ...`;
  `select_run` without a mode gives C; `common.kc_run` and `modes.k_base` default to K when there is no config.json.
- With INPUTS, mode A's steps 2-5 and reports run only with `WITH_A=1` (also `true`/`yes`) or when a start's
  tolerance exceeds 1 h ("A needed"). Without INPUTS, `run.sh` must behave exactly as before.
- `regress.py`'s `k3`/`k15` become exact-route runs; `./locate` text and a `--with-a` option; keep the 5f pass test
  (`KC_PASS_TEST`) working; `KC_VERSION` = "v3.2.1"; extend the C-vs-v3.1-config-clock `pairs.npz` identity test
  (`tests/test_step2_windows.py`) to tol 3 and 15 s.
- Docs: `us/README.md`, `V3.2.md`, `handoff/HANDOFF.md` (the `dev/v32-h` row), a new `handoff/pr/dev_v32-h.md`.

## Checks before pushing

- `pip install -r requirements.txt pytest "ruff==0.17.6"`; the full `walkthrough/oyster_bay/us/tests` suite passes.
- `ruff check walkthrough/oyster_bay/us`: no finding that `dev/v32-g` does not already have.
- Mode A identity against `dev/v32-g`, no INPUTS: the synthetic harnesses in `handoff/harness/`
  (`dev_v311-heights_run_steps.py` with `HEIGHTS_BARO` none and mixed, `dev_diagnostics_e2e_run_steps.py`) hash
  identically with `dev/golden.py record`/`compare`, and `run.sh` with a stand-in interpreter makes the same calls and
  prints the same output.
- One review pass (a separate reviewer), then fix what it finds.

## Standing rules

- **Blind data:** never open, listen to or run TS07-TS20, `test-suite/sealed/MANIFEST.tsv` or anything it lists,
  test-clip answer keys, or `test-suite/tools/grade.py`. Dev data: TS01-TS06 and Oyster Bay.
- **No tuning to test clips:** every number needs a clip-independent source; a judgement value is labelled "choice".
  With no input, mode A (v3.1.1) stays bit-identical.
- **Committed files** never name aircraft (registration or ICAO), site coordinates or absolute test-clip times.
- **Before starting:** `git fetch` and `gh pr list`; the stack may have moved. Never reuse an existing PR name (5f is
  the pass test).
- **Settled by the user:** no decoys and no wrong-time verification for now (test clips are fed correct start times;
  it may be revisited later). Do not re-propose them. Their known cost is recorded in the plan §4.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; PR bodies end with the
  Claude Code line.
