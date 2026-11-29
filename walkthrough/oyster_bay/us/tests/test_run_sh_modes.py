"""v3.2 PR-5a: run.sh with INPUTS runs mode A first (with no INPUTS in its environment), then each K/C run of the plan
modes.py prints, in WORK/<tag>/ with its own logs, reusing A's picker output. PR-5b: mode K runs kt_seed.py and
kt_score.py, also when the picker stops short of two fly-overs (mode A ends there). PR-5c: each K/C run then runs
kt_evidence.py, every decoy run (KC_DECOY=k: the same steps again) and kt_verdict.py. Without INPUTS the calls are mode
A's (tests/test_run_sh.py). A stand-in interpreter records every call."""
import json
import os
import shutil
import subprocess

import pytest
from conftest import US, write_recording

FAKE = """#!/bin/bash
# stands in for python: records each call with the K/C variables; answers modes.py's plan and run.sh's '-c'
echo "$RECORDING|${INPUTS:-}|${INPUTS_MODE:-}|$*|${KC_DECOY:-}" >> "$FAKE_LOG"
[ "$1" = "-c" ] && echo "E1 + H1"
[ "$2" = step5_holdout.py ] && [ -n "${INPUTS:-}" ] && echo "VERDICT: unchecked (stand-in)"
[ "$1" = kt_verdict.py ] && [ "$2" = --decoys ] && echo "DECOYS ${FAKE_DECOYS:-0}"
[ "$1" = modes.py ] && [ "$2" = plan ] && { [ -n "${FAKE_PLAN_FAIL:-}" ] && exit 2; printf '%s\\n' "$FAKE_PLAN"; }
[ "$2" = pick_events.py ] && [ -n "${FAKE_PICK_FAIL:-}" ] && { echo "only 1 usable fly-over(s): the search needs two"
                                                                exit 1; }
[ "$2" = pick_events.py ] && [ -n "${FAKE_PICK_CRASH:-}" ] && { echo "RuntimeError: afg spectrogram failed"; exit 1; }
exit 0
"""


@pytest.fixture
def setup(tmp_path):
    py = tmp_path / "fakepy"
    py.write_text(FAKE)
    py.chmod(0o755)
    rec = write_recording(tmp_path / "recs", "R")
    (rec / "S2").mkdir()
    (rec / "S2" / "config.json").write_text(json.dumps({"name": "R/S2", "events": ["../E1.json", "../H1.json"]}))
    inputs = tmp_path / "in.json"
    inputs.write_text("{}")                                   # the stand-in interpreter does not read it
    return py, rec, inputs


def _run(tmp_path, py, env_extra, cwd=None):
    log = tmp_path / "calls.log"
    env = {k: v for k, v in os.environ.items() if k not in ("ANSWER_KEY", "REC_ROOT", "RECORDING", "INPUTS",
                                                            "INPUTS_MODE", "KC_DECOY")}
    env.update(WALK_DATA=str(tmp_path / "walk"), PYTHON=str(py), FAKE_LOG=str(log), REC_ROOT="recs", **env_extra)
    (tmp_path / "walk").mkdir(exist_ok=True)
    r = subprocess.run(["bash", str(US / "run.sh"), "R", "audio.flac", "2024-01-01"], env=env, cwd=cwd or tmp_path,
                       capture_output=True, text=True)
    calls = [ln.split("|") for ln in log.read_text().splitlines()] if log.exists() else []
    return r, calls


def _step(c):
    a = c[3]
    return a.split()[1] if a.startswith("-u ") else a.split()[0]


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_inputs_run_mode_a_first_then_c(tmp_path, setup):
    py, rec, inputs = setup
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "INPUTS_MODE": "K", "KC_DECOY": "3", "FAKE_DECOYS": "1",
                                   "FAKE_PLAN": "RUN K K-abc 1\nRUN C C-abc 2"})
    assert r.returncode == 0, r.stdout + r.stderr
    steps = [_step(c) for c in calls]
    a_steps = ["step1_extract.py", "step2_pairs.py", "step3_quiet.py", "step4_score.py", "-c", "step2_pairs.py",
               "step3_quiet.py", "step4_score.py", "step5_holdout.py", "trace_report.py", "slides.py"]
    k_steps = ["kt_measure.py", "kt_seed.py", "kt_score.py", "kt_evidence.py"]   # PR-5d: kt_measure first, once
    c_steps = ["step2_pairs.py", "step3_quiet.py", "step4_score.py", "step2_pairs.py", "step3_quiet.py",
               "step4_score.py", "step5_holdout.py"]
    verdict = ["kt_verdict.py", "kt_seed.py", "kt_score.py", "kt_evidence.py", "kt_verdict.py"]   # --decoys, 1 decoy
    c_verdict = ["kt_evidence.py", "kt_verdict.py", *c_steps, "kt_evidence.py", "kt_verdict.py"]
    assert steps == ["modes.py"] + a_steps + k_steps + verdict + c_steps + c_verdict   # the plan first, no pick
    assert all(c[4] == "" for c in calls[:1 + len(a_steps)])      # mode A never sees KC_DECOY either
    assert calls[0][3] == f"modes.py plan {inputs} --date 2024-01-01" and calls[0][1:3] == ["", ""]
    n = 1 + len(a_steps)
    assert all(c[1:3] == ["", ""] for c in calls[1:n])             # mode A never sees INPUTS (nor INPUTS_MODE=K)
    assert all(c[1:3] == [str(inputs), "K"] for c in calls[n:n + 9])   # the K run: INPUTS and K, at the recording
    assert [c[0] for c in calls[n:n + 9]] == [str(rec)] * 9
    assert [c[4] for c in calls[n:n + 9]] == [""] * 5 + ["1"] * 3 + [""]   # its decoy run: KC_DECOY=1 (no measure)
    assert calls[n + 4][3] == "kt_verdict.py --decoys"
    n += 9
    assert all(c[1:3] == [str(inputs), "C"] for c in calls[n:])    # the C run: INPUTS and its mode
    one = [str(rec)] * 3 + [str(rec / "S2")] * 3 + [str(rec)] * 2              # steps 2-4, S2's, step 5, evidence
    assert [c[0] for c in calls[n:]] == one + [str(rec)] + one + [str(rec)]   # ... --decoys, decoy 1, the verdict
    assert [c[4] for c in calls[n:]] == [""] * 9 + ["1"] * 8 + [""]
    assert "===== mode K (K-abc, 1 clock window(s))" in r.stdout and "===== mode K done" in r.stdout
    assert sorted(p.name for p in (tmp_path / "walk").glob("R.K-abc.*.log")) == [
        "R.K-abc.D01.evidence.log", "R.K-abc.D01.kscore.log", "R.K-abc.D01.seed.log", "R.K-abc.evidence.log",
        "R.K-abc.kscore.log", "R.K-abc.measure.log", "R.K-abc.seed.log", "R.K-abc.verdict.log"]
    assert "===== mode C (C-abc, 2 clock window(s))" in r.stdout
    assert "[mode C, v3.1.1's rule, unchecked] VERDICT: unchecked (stand-in)" in r.stdout   # labelled, never bare
    logs = sorted(p.name for p in (tmp_path / "walk").glob("R.C-abc.*.log"))
    one = ["S2.pairs", "S2.quiet", "S2.score", "evidence", "holdout", "pairs", "quiet", "score"]
    assert logs == sorted([f"R.C-abc.D01.{x}.log" for x in one] + [f"R.C-abc.{x}.log" for x in one + ["verdict"]])


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_finished_c_steps_are_skipped(tmp_path, setup):
    py, _rec, inputs = setup
    c = tmp_path / "walk" / "us" / "R" / "C-abc"
    (c / "S2").mkdir(parents=True)
    for f in ("pairs.npz", "pairs_quiet.npz", "ranked.json", "holdout.json", "S2/pairs.npz", "S2/pairs_quiet.npz",
              "S2/ranked.json", "evidence_k.json", "result_k.json"):
        (c / f).write_text("x")
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_PLAN": "RUN C C-abc 1"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert [x for x in calls if x[1]] == []                       # every C step's output exists: none runs
    assert "step5_holdout.py" in [_step(x) for x in calls]       # (mode A's steps still run: their outputs are absent)
    assert "===== mode C done" in r.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_bad_inputs_stop_before_mode_a(tmp_path, setup):
    py, _rec, inputs = setup
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_PLAN_FAIL": "1"})
    assert r.returncode == 2 and [_step(c) for c in calls] == ["modes.py"]
    r, calls = _run(tmp_path, py, {"INPUTS": str(tmp_path / "missing" / "x.json"), "FAKE_PLAN": "RUN C C-abc 1"})
    assert r.returncode == 2


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_a_relative_inputs_path_is_the_callers(tmp_path, setup):
    """INPUTS=in.json, run from the folder that holds it: read there, not from us/ (run.sh cds into us/)."""
    py, _rec, inputs = setup
    decoy = US / "in.json"
    assert not decoy.exists()
    r, calls = _run(tmp_path, py, {"INPUTS": inputs.name, "FAKE_PLAN": "RUN C C-abc 1"}, cwd=inputs.parent)
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls[0][3] == f"modes.py plan {inputs} --date 2024-01-01"
    assert {c[1] for c in calls if c[1]} == {str(inputs)}


def test_run_sh_mode_a_lines_are_unchanged():
    """Every line of v3.1.1's run.sh body is still there, in order; the K/C part comes after A has finished."""
    src = (US / "run.sh").read_text()
    assert src.index("unset INPUTS INPUTS_MODE KC_DECOY") < src.index('run pick pick_events.py')
    assert src.index('echo "trace:  $W/report/trace/index.html"') < src.index('[ -n "$KC" ] || exit 0') < \
        src.index("while read -r _ MODE TAG NWIN")


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_mode_k_runs_when_the_picker_stops(tmp_path, setup):
    """PR-5b: with a K run planned, a picker that stops short of two fly-overs ends mode A there (no step runs), and
    mode K writes its base config (modes.py kbase), runs step 1 and its own two steps; mode C, which needs the
    picker's pairs, is skipped."""
    py, rec, inputs = setup
    (rec / "config.json").unlink()
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_PICK_FAIL": "1",
                                   "FAKE_PLAN": "RUN K K-abc 1\nRUN C C-abc 1"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert [_step(c) for c in calls] == ["modes.py", "pick_events.py", "modes.py", "step1_extract.py",
                                         "kt_measure.py", "kt_seed.py", "kt_score.py", "kt_evidence.py",
                                         "kt_verdict.py", "kt_verdict.py"]
    assert calls[1][1:3] == ["", ""]                               # the pick is mode A's: no INPUTS
    kb = calls[2][3].split()
    assert kb[:3] == ["modes.py", "kbase", str(inputs)] and kb[kb.index("--name") + 1] == "R"
    assert kb[kb.index("--spec") + 1].endswith("/work/R.spec.npz") and calls[2][1:3] == [str(inputs), "K"]
    assert all(c[1:3] == [str(inputs), "K"] for c in calls[3:])
    assert "mode A stopped at the picker" in r.stdout and "===== mode C (C-abc): skipped" in r.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_a_stopped_picker_still_stops_mode_a_without_k(tmp_path, setup):
    """Without a K run (no INPUTS, or a C plan only) a stopped pick ends run.sh with exit 1, as in v3.1.1."""
    py, rec, inputs = setup
    (rec / "config.json").unlink()
    for extra in ({}, {"INPUTS": str(inputs), "FAKE_PLAN": "RUN C C-abc 1"}):
        r, calls = _run(tmp_path, py, {"FAKE_PICK_FAIL": "1", **extra})
        assert r.returncode == 1 and _step(calls[-1]) == "pick_events.py", r.stdout
        assert "the search needs two" in r.stdout
        (tmp_path / "calls.log").unlink()


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_a_picker_crash_is_not_a_stop(tmp_path, setup):
    """PR-5b review: only "the search needs two" lets mode K go on without mode A; any other picker failure ends
    run.sh with exit 1 (K would read an earlier pick's files)."""
    py, rec, inputs = setup
    (rec / "config.json").unlink()
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_PICK_CRASH": "1", "FAKE_PLAN": "RUN K K-abc 1"})
    assert r.returncode == 1 and [_step(c) for c in calls] == ["modes.py", "pick_events.py"], r.stdout
    assert "afg spectrogram failed" in r.stdout and "mode A stopped" not in r.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_a_k_folder_from_another_state_of_the_recording_is_refused(tmp_path, setup):
    """PR-5b review: run.sh skips finished K steps, so a K folder made while the picker had stopped (k_base.json) is
    refused once config.json exists, and one seeded from a config.json is refused once it has gone."""
    py, rec, inputs = setup
    k = tmp_path / "walk" / "us" / "R" / "K-abc"
    k.mkdir(parents=True)
    (k / "k_base.json").write_text("{}")
    (k / "seeds_k.json").write_text("{}")
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_PLAN": "RUN K K-abc 1"})
    assert r.returncode == 1 and "when the picker stopped" in r.stderr and "delete that folder" in r.stderr
    assert "kt_seed.py" not in [_step(c) for c in calls] and "slides.py" in [_step(c) for c in calls]   # A ran
    (tmp_path / "calls.log").unlink()
    (k / "k_base.json").unlink()
    (rec / "config.json").unlink()
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_PICK_FAIL": "1", "FAKE_PLAN": "RUN K K-abc 1"})
    assert r.returncode == 1 and "from a config.json" in r.stderr
    assert [_step(c) for c in calls] == ["modes.py", "pick_events.py"]
