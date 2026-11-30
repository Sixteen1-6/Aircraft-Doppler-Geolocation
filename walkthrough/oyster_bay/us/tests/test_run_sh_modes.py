"""v3.2 PR-5a: run.sh with INPUTS runs mode A first (with no INPUTS in its environment), then each K/C run of the plan
modes.py prints, in WORK/<tag>/ with its own logs, reusing A's picker output. PR-5b: mode K runs kt_seed.py and
kt_score.py, also when the picker stops short of two fly-overs (mode A ends there). PR-5c: each K/C run then runs
kt_evidence.py, every decoy run (KC_DECOY=k: the same steps again) and kt_verdict.py. PR-5e: then its own reports
(trace_report.py and slides.py --kc <its folder>, without INPUTS: they read mode A's files), after mode A's unchanged
report call. PR-5f: before each K/C run's first step, `modes.py passtest <its folder>` (run for real) refuses a folder
made under another KC_PASS_TEST. Without INPUTS the calls are mode A's (tests/test_run_sh.py). A stand-in interpreter
records every call."""
import json
import os
import shutil
import subprocess
import sys

import pytest
from conftest import US, write_recording

FAKE = """#!/bin/bash
# stands in for python: records each call with the K/C variables; answers modes.py's plan and run.sh's '-c'
echo "$RECORDING|${INPUTS:-}|${INPUTS_MODE:-}|$*|${KC_DECOY:-}" >> "$FAKE_LOG"
[ "$1" = "-c" ] && echo "E1 + H1"
[ "$2" = step5_holdout.py ] && [ -n "${INPUTS:-}" ] && echo "VERDICT: unchecked (stand-in)"
[ "$1" = kt_verdict.py ] && [ "$2" = --decoys ] && echo "DECOYS ${FAKE_DECOYS:-0}"
[ "$1" = modes.py ] && [ "$2" = passtest ] && exec "$REAL_PY" "$@"   # PR-5f: the real check (no common.py import)
[ "$1" = modes.py ] && [ "$2" = plan ] && { [ -n "${FAKE_PLAN_FAIL:-}" ] && exit 2; printf '%s\\n' "$FAKE_PLAN"; }
[ "$2" = pick_events.py ] && [ -n "${FAKE_PICK_FAIL:-}" ] && { echo "only 1 usable fly-over(s): the search needs two"
                                                                exit 1; }
[ "$2" = pick_events.py ] && [ -n "${FAKE_PICK_CRASH:-}" ] && { echo "RuntimeError: afg spectrogram failed"; exit 1; }
[ "$2" = trace_report.py ] && [ -n "${FAKE_KC_REPORT_FAIL:-}" ] && [[ "$*" == *"--kc"*"K-abc"* ]] && exit 1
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
    env.pop("KC_PASS_TEST", None)
    env.update(WALK_DATA=str(tmp_path / "walk"), PYTHON=str(py), FAKE_LOG=str(log), REC_ROOT="recs",
               REAL_PY=sys.executable, **env_extra)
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
    reports = ["trace_report.py", "slides.py"]                     # PR-5e: each K/C run's own, after its verdict
    check = ["modes.py"]                                           # PR-5f: modes.py passtest, before each K/C run
    assert steps == ["modes.py"] + a_steps + check + k_steps + verdict + reports + check + c_steps + c_verdict + \
        reports
    w = tmp_path / "walk" / "us" / "R"
    checks = [c for c in calls if " passtest " in f" {c[3]} "]
    assert [c[3] for c in checks] == [f"modes.py passtest {w}/K-abc", f"modes.py passtest {w}/C-abc"]
    assert [c[1:3] for c in checks] == [[str(inputs), "K"], [str(inputs), "C"]] and {c[4] for c in checks} == {""}
    calls = [c for c in calls if c not in checks]
    a_rep = [c[3] for c in calls[1:1 + len(a_steps)] if _step(c) in reports]
    assert a_rep == [f"-u trace_report.py --logs {tmp_path / 'walk' / 'R'} --out {w}/report/trace",   # A's: as before
                     f"-u slides.py --logs {tmp_path / 'walk' / 'R'} --out {w}/report/slides"]
    kc_rep = [c for c in calls[1 + len(a_steps):] if _step(c) in reports]
    for c, tag in zip(kc_rep, ["K-abc", "K-abc", "C-abc", "C-abc"]):
        assert f"--kc {w}/{tag} --out {w}/{tag}/report/" in c[3]    # into the K/C folder, never over A's report
        assert c[1:3] == ["", ""] and c[0] == str(rec) and c[4] == ""   # no INPUTS: they read mode A's files
    calls = calls[:1 + len(a_steps)] + [c for c in calls[1 + len(a_steps):] if _step(c) not in reports]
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
        "R.K-abc.kscore.log", "R.K-abc.measure.log", "R.K-abc.seed.log", "R.K-abc.slides.log", "R.K-abc.trace.log",
        "R.K-abc.verdict.log"]
    assert "===== mode C (C-abc, 2 clock window(s))" in r.stdout
    assert "[mode C, v3.1.1's rule, unchecked] VERDICT: unchecked (stand-in)" in r.stdout   # labelled, never bare
    logs = sorted(p.name for p in (tmp_path / "walk").glob("R.C-abc.*.log"))
    one = ["S2.pairs", "S2.quiet", "S2.score", "evidence", "holdout", "pairs", "quiet", "score"]
    assert logs == sorted([f"R.C-abc.D01.{x}.log" for x in one]
                          + [f"R.C-abc.{x}.log" for x in one + ["verdict", "trace", "slides"]])


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_finished_c_steps_are_skipped(tmp_path, setup):
    py, _rec, inputs = setup
    c = tmp_path / "walk" / "us" / "R" / "C-abc"
    (c / "S2").mkdir(parents=True)
    for f in ("pairs.npz", "pairs_quiet.npz", "ranked.json", "holdout.json", "S2/pairs.npz", "S2/pairs_quiet.npz",
              "S2/ranked.json", "evidence_k.json", "result_k.json"):
        (c / f).write_text("{}" if f.endswith("_k.json") else "x")   # PR-5f: read by the check (no key: heard)
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_PLAN": "RUN C C-abc 1"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert [x[3] for x in calls if x[1]] == [f"modes.py passtest {c}"]   # every C step's output exists: none runs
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
    """Every line of v3.1.1's run.sh body is still there, in order; the K/C part comes after A has finished. PR-5e:
    mode A's report calls are v3.1.1's, word for word, and the K/C reports are called only after a K/C verdict."""
    src = (US / "run.sh").read_text()
    for ln in ('run trace trace_report.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/trace"',
               'run slides slides.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/slides"'):
        assert f"\n{ln}\n" in src and src.index(ln) < src.index('[ -n "$KC" ] || exit 0')
    body = src[src.index("while read -r _ MODE TAG NWIN"):]
    assert body.count('kc_reports "$TAG"') == 2
    assert all(body.index('run "$TAG.verdict" kt_verdict.py', i) < body.index('kc_reports "$TAG"', i)
               for i in (0, body.index('kc_reports "$TAG"') + 1))
    assert src.index("unset INPUTS INPUTS_MODE KC_DECOY") < src.index('run pick pick_events.py')
    assert src.index('echo "trace:  $W/report/trace/index.html"') < src.index('[ -n "$KC" ] || exit 0') < \
        src.index("while read -r _ MODE TAG NWIN")
    assert src.index("while read -r _ MODE TAG NWIN") < src.index('modes.py passtest "$W/$TAG"')   # PR-5f: K/C only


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
    assert [_step(c) for c in calls] == ["modes.py", "pick_events.py", "modes.py", "modes.py", "step1_extract.py",
                                         "kt_measure.py", "kt_seed.py", "kt_score.py", "kt_evidence.py",
                                         "kt_verdict.py", "kt_verdict.py", "trace_report.py", "slides.py"]
    w = tmp_path / "walk" / "us" / "R"                               # PR-5e: the K report, with INPUTS (no config.json:
    assert all(f"--kc {w}/K-abc --out {w}/K-abc/report/" in c[3] for c in calls[-2:])   # K's base config), A has none
    assert calls[1][1:3] == ["", ""]                               # the pick is mode A's: no INPUTS
    assert calls[2][3] == f"modes.py passtest {w}/K-abc"           # PR-5f: before K's base config (no common.py)
    kb = calls[3][3].split()
    assert kb[:3] == ["modes.py", "kbase", str(inputs)] and kb[kb.index("--name") + 1] == "R"
    assert kb[kb.index("--spec") + 1].endswith("/work/R.spec.npz") and calls[3][1:3] == [str(inputs), "K"]
    assert all(c[1:3] == [str(inputs), "K"] for c in calls[2:])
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


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_a_failed_kc_report_does_not_skip_the_next_run(tmp_path, setup):
    """PR-5e: K's report fails; its verdict stands, the C run still runs (its reports too), and run.sh ends with
    exit 1 saying which report failed."""
    py, _rec, inputs = setup
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_KC_REPORT_FAIL": "1",
                                   "FAKE_PLAN": "RUN K K-abc 1\nRUN C C-abc 1"})
    assert r.returncode == 1
    assert "the K-abc reports failed" in r.stderr and "===== mode C done" in r.stdout
    c_rep = [c for c in calls if "--kc" in c[3] and "C-abc" in c[3]]
    assert [_step(c) for c in c_rep] == ["trace_report.py", "slides.py"]


def _finished(tmp_path, mode):
    """A finished K or C folder (every step's output, the decoy's evidence, the verdict and the reports), made with
    the heard test: evidence_k.json "pass_test": "heard", the decoy's from before PR-5f (no key)."""
    w = tmp_path / "walk" / "us" / "R" / f"{mode}-abc"
    files = (["measure/measure_k.json", "seeds_k.json", "ranked_k.json", "D01/seeds_k.json", "D01/ranked_k.json"]
             if mode == "K" else ["pairs.npz", "pairs_quiet.npz", "ranked.json", "holdout.json", "S2/pairs.npz",
                                  "S2/pairs_quiet.npz", "S2/ranked.json", "D01/pairs.npz", "D01/holdout.json"])
    for f in files:
        (w / f).parent.mkdir(parents=True, exist_ok=True)
        (w / f).write_text("x")
    (w / "evidence_k.json").write_text(json.dumps({"pass_test": "heard"}))
    (w / "D01" / "evidence_k.json").write_text("{}")
    (w / "result_k.json").write_text(json.dumps({"pass_test": "heard"}))
    (w / "report" / "slides").mkdir(parents=True)
    return w


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("mode,new", [("K", "pass"), ("C", "off")])
def test_a_finished_kc_folder_is_refused_after_kc_pass_test_changed(tmp_path, setup, mode, new):
    """PR-5f: a finished folder made with the heard test, run again with another KC_PASS_TEST: run.sh refuses it
    (exit 1) before any of its steps, naming the files to delete; mode A's steps ran first, as before. With
    KC_PASS_TEST unchanged it is skipped as before (only the check and the reports run)."""
    py, _rec, inputs = setup
    w = _finished(tmp_path, mode)
    r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_DECOYS": "1", "FAKE_PLAN": f"RUN {mode} {mode}-abc 1",
                                   "KC_PASS_TEST": new})
    assert r.returncode == 1, r.stdout + r.stderr
    err = r.stderr[r.stderr.index("run.sh: KC_PASS_TEST"):]          # (after the stand-in's missing logs' grep notes)
    assert err.startswith(f"run.sh: KC_PASS_TEST is {new!r} but {w} holds heard/pass evidence made with 'heard' in "
                          "evidence_k.json, D01/evidence_k.json, result_k.json (")
    assert [ln.strip() for ln in err.splitlines()[1:-1]] == [
        f"{w}/evidence_k.json", f"{w}/D01/evidence_k.json", f"{w}/result_k.json", f"{w}/report/"]
    kc = [c[3] for c in calls if c[1]]
    assert kc == [f"modes.py passtest {w}"]                          # no K/C step, no verdict, no report
    assert "slides.py" in [_step(c) for c in calls] and f"===== mode {mode} done" not in r.stdout   # A ran
    (tmp_path / "calls.log").unlink()
    for v in ({}, {"KC_PASS_TEST": "heard"}):                          # unchanged: skipped as before
        r, calls = _run(tmp_path, py, {"INPUTS": str(inputs), "FAKE_DECOYS": "1",
                                       "FAKE_PLAN": f"RUN {mode} {mode}-abc 1", **v})
        assert r.returncode == 0 and "KC_PASS_TEST" not in r.stderr, r.stdout + r.stderr
        assert [c[3] for c in calls if c[1]] == [f"modes.py passtest {w}"]
        kc_rep = [_step(c) for c in calls if "--kc" in c[3]]
        assert kc_rep == ["trace_report.py", "slides.py"] and f"===== mode {mode} done" in r.stdout
        (tmp_path / "calls.log").unlink()
