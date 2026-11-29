"""v3.2 PR-5a: run.sh with INPUTS runs mode A first (with no INPUTS in its environment), then each C run of the plan
modes.py prints, in WORK/<tag>/ with its own logs, reusing A's picker output; mode K is skipped until PR-5b. Without
INPUTS the calls are mode A's (tests/test_run_sh.py). A stand-in interpreter records every call."""
import json
import os
import shutil
import subprocess

import pytest
from conftest import US, write_recording

FAKE = """#!/bin/bash
# stands in for python: records each call with the K/C variables; answers modes.py's plan and run.sh's '-c'
echo "$RECORDING|${INPUTS:-}|${INPUTS_MODE:-}|$*" >> "$FAKE_LOG"
[ "$1" = "-c" ] && echo "E1 + H1"
[ "$2" = step5_holdout.py ] && [ -n "${INPUTS:-}" ] && echo "VERDICT: unchecked (stand-in)"
[ "$1" = modes.py ] && [ "$2" = plan ] && { [ -n "${FAKE_PLAN_FAIL:-}" ] && exit 2; printf '%s\\n' "$FAKE_PLAN"; }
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
                                                            "INPUTS_MODE")}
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
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "INPUTS_MODE": "K",
                                   "FAKE_PLAN": "RUN K K-abc 1\nRUN C C-abc 2"})
    assert r.returncode == 0, r.stdout + r.stderr
    steps = [_step(c) for c in calls]
    a_steps = ["step1_extract.py", "step2_pairs.py", "step3_quiet.py", "step4_score.py", "-c", "step2_pairs.py",
               "step3_quiet.py", "step4_score.py", "step5_holdout.py", "trace_report.py", "slides.py"]
    c_steps = ["step2_pairs.py", "step3_quiet.py", "step4_score.py", "step2_pairs.py", "step3_quiet.py",
               "step4_score.py", "step5_holdout.py"]
    assert steps == ["modes.py"] + a_steps + c_steps               # the plan first, no pick (A's is reused)
    assert calls[0][3] == f"modes.py plan {inputs} --date 2024-01-01" and calls[0][1:3] == ["", ""]
    n = 1 + len(a_steps)
    assert all(c[1:3] == ["", ""] for c in calls[1:n])             # mode A never sees INPUTS (nor INPUTS_MODE=K)
    assert all(c[1:3] == [str(inputs), "C"] for c in calls[n:])    # the C run: INPUTS and its mode
    assert [c[0] for c in calls[n:]] == [str(rec)] * 3 + [str(rec / "S2")] * 3 + [str(rec)]
    assert "mode K (K-abc): not built yet (PLAN_v3.2 PR-5b), skipped" in r.stdout
    assert "===== mode C (C-abc, 2 clock window(s))" in r.stdout
    assert "[mode C, unchecked until PR-5c] VERDICT: unchecked (stand-in)" in r.stdout   # labelled, never bare
    logs = sorted(p.name for p in (tmp_path / "walk").glob("R.C-abc.*.log"))
    assert logs == ["R.C-abc.S2.pairs.log", "R.C-abc.S2.quiet.log", "R.C-abc.S2.score.log", "R.C-abc.holdout.log",
                    "R.C-abc.pairs.log", "R.C-abc.quiet.log", "R.C-abc.score.log"]


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_finished_c_steps_are_skipped(tmp_path, setup):
    py, _rec, inputs = setup
    c = tmp_path / "walk" / "us" / "R" / "C-abc"
    (c / "S2").mkdir(parents=True)
    for f in ("pairs.npz", "pairs_quiet.npz", "ranked.json", "holdout.json", "S2/pairs.npz", "S2/pairs_quiet.npz",
              "S2/ranked.json"):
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
    assert src.index("unset INPUTS INPUTS_MODE") < src.index('run pick pick_events.py')
    assert src.index('echo "trace:  $W/report/trace/index.html"') < src.index('[ -n "$KC" ] || exit 0') < \
        src.index("while read -r _ MODE TAG NWIN")
