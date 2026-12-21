# v3.2 PR-2: diagnostics in new files (`dev/diagnostics`, stacked on `dev/quiet-heard`)

## What

The picker, step 2 and step 5 now each write a sidecar file that records what they tried and why. **No existing
output changes and no printed line changes.** That covers pairs\*.npz, coarse.npz, ranked.json, holdout.json, the
picker's config/E/H files, the `cN box` lines and the VERDICT/finalist lines.

| File | Written by | Contents |
| --- | --- | --- |
| `work/NAME.candidates.json` (next to `boxes.json`) | `pick_events.py` | Every box tried, single or merged: box times; the full fit with its sigmas, `implausible` and notes; the drop reasons; the share of the box's (and core's) frames that afg gated in the spectrogram; the traced and fitted pitch slopes over the first and last 10 s of the trace; and the box's status (`kept` with its name E1/H2…, `dropped`, `replaced` by a merged box, or `failed` with the afg error). It is written twice: once before the "needs two" stop (`stage: measured`), so a failed pick can still be audited, and again with names after the config (`stage: picked`). |
| `WORK/pairs_diag.json` | `step2_pairs.py` | Piece pairs with a valid crossing more than NODE_HALF × NODE_STEP = 1.6 km from the kept one, i.e. outside the centre of step 4's grid. The count is split into crossing pairs and strips, and into those whose far crossing is ≥ 120 s from the kept one in plane A's time (another meeting; the threshold is a choice). The list gives the 500 farthest, as rows of pairs.npz. |
| `WORK/holdout_diag.json` | `step5_holdout.py` | `checks`: every curve check of a timed plane, with its rms, ok flag, pitch step, which criterion opened the power gate (`vz`, `speed`, `vz+speed`, `closed`, or `short` when ADS-B has too few samples) with dvz and v_ratio, and its best rms with one pitch (`ok_one_pitch`). `power_gate` sums this up over confirmations, including `only_by_speed_gate`: confirmations that need a step that only the speed criterion allowed (plan 4e). `null`: every luck trial that had a timed plane, with its best rms, plane count and ok flag; `null_per_flyover` gives the totals. `minima`: per finalist, its n_hour and, per ADS-B piece within HOLD_R, the local range minima inside the n_hour window [−3600, len+3600] s (all, at a track end, at a matched speed). |

Other changes:
- `diagnostics.py` (new, no I/O, imports only numpy) does the counting.
- `step5_holdout.power_gate_why()` states the gate's two criteria separately. `power_gate` itself is untouched, and
  a test checks that the two agree.
- `curve_check` gets an optional `diag=None` dict. With the default, the code path is the old one.
- `dev/golden.py` hashes `*_diag.json` under a separate `"diag"` key and `compare` ignores it. Without this, the
  new files would show up as "only in B" against a v3.1 record and break the hash gate. A record made before PR-2
  still compares equal. `candidates.json` lives in `REPO/work/`, which golden never hashed.
- `ruff.toml` gets `known-local-folder = ["diagnostics"]` so the import sorts last.
- The README has a short section listing the three files.
- Privacy: planes appear as cache rows, never registrations or ICAO codes, and step 5's diagnostics times are
  recording seconds, never UTC.

## Why

Plan §PR-2: dropped fits and the matcher's reach can't be audited today, and the pick logs aren't in git. The
counts feed decisions that were deferred:
- 4a: how often a piece has more than one range minimum in the n_hour window;
- 4e: how often a confirmation exists only because the speed criterion opened the gate;
- step 2's best-crossing-per-pair rule.

## How it was verified (no ADS-B, no spectrograms, no network here)

- **Picker, bit for bit.** Ran on `afg simulate` recordings (seeds 7 and 11) and on a cut, altered one: the seed 7
  audio cut to 700 s with three synthetic chirps. That run gives two `implausible` drops and the "needs two" stop.
  Each was run on `dev/quiet-heard` and on this branch. The stdout logs, the recording folder (config, E/H json and
  csv) and the work json/csv files are identical. The only difference is the checkout's absolute path in the trace
  CSV header and `trace_csv`. `candidates.json` was checked by hand in both stages.
- **Steps 2 and 5, bit for bit.** I wrote a synthetic harness: a fake ADS-B day of 29 planes, including a plane
  that descends after closest approach, a plane that flies past twice, and 25 random ones. It adds a fake recording
  whose traces are the true planes' Doppler and a stand-in ranked.json with 6 finalists. It runs
  `step2_pairs.main()` and `step5_holdout.main()` in process. On base and on this branch the stdout is identical,
  and golden's content hashes of pairs.npz, holdout.json and tracks_holdout.npz are identical (holdout.json is also
  byte-identical). The harness is not committed; a copy is in the scratchpad as `dev_diagnostics_e2e_run_steps.py`.
  In that run:
  - the flown-twice plane shows 2 minima at every finalist;
  - the descending plane's gate reads `vz+speed`;
  - pairs_diag found 8 of 14 pairs with a crossing beyond 1.6 km, all within 28-72 s of the kept one, so 0 count
    as "another meeting". One meeting smears its valid crossings over several km, which is why the time split
    was added.
- **Unit tests:** `tests/test_diagnostics.py` (23 tests) covers:
  - strict JSON output;
  - trace end slopes on a clean trace and on one cut near closest approach;
  - the gated share;
  - `far_crossings` and `write_pairs_diag`;
  - `range_minima` against a two-pass circuit and a track end, independent of sample order and ball size;
  - `minima_per_piece`;
  - `power_gate_why` against `power_gate` on 8 cases, and the gate labels;
  - `gate_summary`;
  - `curve_check` giving the same answer with and without `diag`, on a synthetic pass with a power cut;
  - `write_holdout_diag`;
  - golden keeping diag files apart.

  The whole suite: `python -m pytest walkthrough/oyster_bay/us/tests`, 156 passed. `ruff check .` is clean, and
  py_compile passes on every changed file.

## Must still be checked on real data

1. **Run the hash gate** (`dev/regress.py` and `dev/golden.py compare` against the PR-1 v3.1 record) on every dev
   clip. Expect zero differences, with the new `*_diag.json` only under `"diag"`.
2. **Run time.** Expected extra cost:
   - picker: one CSV read and two masks per box;
   - step 2: the valid-crossing arrays are kept until the end, about as large as the existing per-crossing Python
     loop;
   - step 5: one extra neighbour range per sample in reach, plus one unsplit `curve_fits` per timed check where
     the gate opened.

   Confirm step 2's memory on a busy CONUS day and step 5's time (~20-60 s today).
3. **Size:** holdout_diag.json lists every null trial that has a plane and every piece with a minimum, per
   finalist. With up to 150 finalists that may reach a few MB; check, and trim if it is unwieldy.
4. **Read the numbers with judgement:**
   - `ANOTHER_S = 120 s` is a choice;
   - the end slopes are least squares over 10 s, so a tracer excursion at the box edge shows up as a steep slope
     (seen in the synthetic run);
   - `gated_fraction` uses the default spectrogram's `gated` mask, the one tracing uses.
5. Check that slides.py and trace_report.py, which show source code, still render. Their regexes are unaffected,
   since no printed line changed.
