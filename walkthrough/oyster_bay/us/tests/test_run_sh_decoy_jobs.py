"""v3.2 dev/v32-g: run.sh's KC_DECOY_JOBS, mode K's decoy runs J at a time (default 1: one after another, as before).
Each decoy run is one background job that runs seed -> kscore -> evidence in order with its own KC_DECOY; at most J
run at once; a failed step starts no further decoy, the running ones finish, the failed decoy's log end is printed,
exit 1, no verdict; finished decoys are skipped (a folder made one at a time is finished J at a time); a bad value is
refused (exit 2) before any call. Mode C's decoys stay one at a time. A stand-in interpreter records every call (as
tests/test_run_sh_modes.py) and, for the decoy steps, when each starts and ends (S/E lines, appended in the order they
happen). tests/test_run_sh_decoy_jobs_world.py runs the real steps on kt_world's synthetic recording."""
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

import pytest
from conftest import REPO, US, write_recording

import common

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")

FAKE = """#!/bin/bash
# stands in for python: records each call; the decoy steps also record their start (S) and end (E) and take a moment
echo "$RECORDING|${INPUTS:-}|${INPUTS_MODE:-}|$*|${KC_DECOY:-}" >> "$FAKE_LOG"
[ "$1" = -c ] && echo "E1 + H1"
[ "$2" = step5_holdout.py ] && [ -n "${INPUTS:-}" ] && echo "VERDICT: unchecked (stand-in)"
[ "$1" = kt_verdict.py ] && [ "$2" = --decoys ] && echo "DECOYS ${FAKE_DECOYS:-0}"
[ "$1" = modes.py ] && [ "$2" = passtest ] && exec "$REAL_PY" "$@"
[ "$1" = modes.py ] && [ "$2" = plan ] && printf '%s\\n' "$FAKE_PLAN"
if [ -n "${KC_DECOY:-}" ]; then
    echo "S $KC_DECOY $2" >> "$FAKE_EVENTS"
    if [ -n "${FAKE_CHILD:-}" ]; then                    # a child that is not this script, as a step's pool workers
        "$REAL_PY" -c 'import sys, time; time.sleep(float(sys.argv[1]))' "${FAKE_SLEEP:-0.2}" "$FAKE_CHILD"
    else
        sleep "${FAKE_SLEEP:-0.2}"
    fi
    if [ "$KC_DECOY" = "${FAKE_FAIL_DECOY:-}" ] && [ "$2" = "${FAKE_FAIL_STEP:-}" ]; then
        echo "Traceback: boom in decoy $KC_DECOY"; echo "E $KC_DECOY $2 fail" >> "$FAKE_EVENTS"; exit 1
    fi
    echo "E $KC_DECOY $2" >> "$FAKE_EVENTS"
fi
[ "$2" = kt_verdict.py ] && echo "VERDICT (K): stand-in"
exit 0
"""
STEPS = ["kt_seed.py", "kt_score.py", "kt_evidence.py"]
OUTS = ["seeds_k.json", "ranked_k.json", "evidence_k.json"]


@pytest.fixture
def setup(tmp_path):
    py = tmp_path / "fakepy"
    py.write_text(FAKE)
    py.chmod(0o755)
    rec = write_recording(tmp_path / "recs", "R")
    inputs = tmp_path / "in.json"
    inputs.write_text("{}")                                   # the stand-in interpreter does not read it
    return py, rec, inputs


def _run(tmp_path, py, env_extra, script=None, tag="1"):
    log, ev = tmp_path / f"calls{tag}.log", tmp_path / f"events{tag}.log"
    env = {k: v for k, v in os.environ.items() if k not in ("ANSWER_KEY", "REC_ROOT", "RECORDING", "INPUTS",
                                                            "INPUTS_MODE", "KC_DECOY", "KC_PASS_TEST", "KC_DECOY_JOBS",
                                                            "FROZEN")}
    env.update(WALK_DATA=str(tmp_path / "walk"), PYTHON=str(py), FAKE_LOG=str(log), FAKE_EVENTS=str(ev),
               REC_ROOT="recs", REAL_PY=sys.executable, **env_extra)
    (tmp_path / "walk").mkdir(exist_ok=True)
    r = subprocess.run(["bash", str(script or US / "run.sh"), "R", "audio.flac", "2024-01-01"], env=env, cwd=tmp_path,
                       capture_output=True, text=True, timeout=300)
    calls = [ln.split("|") for ln in log.read_text().splitlines()] if log.exists() else []
    events = [ln.split() for ln in ev.read_text().splitlines()] if ev.exists() else []
    return r, calls, events


def _k(n, **extra):
    return {"INPUTS": "in.json", "FAKE_DECOYS": str(n), "FAKE_PLAN": "RUN K K-abc 1", **extra}


def _clock(text):
    return re.sub(r"\d{2}:\d{2}:\d{2}", "hh:mm:ss", text)


def _decoy_calls(calls):
    """{decoy: [script, ...]} of the calls made with KC_DECOY set, in the order each decoy made them."""
    out = {}
    for c in calls:
        if c[4]:
            out.setdefault(int(c[4]), []).append(c[3].split()[1])
    return out


def _max_running(events):
    run = top = 0
    for e in events:
        run += 1 if e[0] == "S" else -1
        top = max(top, run)
    return top


@pytest.mark.parametrize("value", [None, "", "1", "01"])
def test_one_job_is_the_sequential_loop(tmp_path, setup, value):
    """KC_DECOY_JOBS unset, empty, 1 (or 01): the calls (with their KC_DECOY) and stdout are those of the loop before
    dev/v32-g: decoy after decoy, seed, kscore, evidence each, the verdict last (tests/test_run_sh_modes.py holds the
    whole sequence; this ties every spelling of one job to the unset run)."""
    py, _rec, _inputs = setup
    base, c0, _ = _run(tmp_path, py, _k(3), tag="base")
    extra = {} if value is None else {"KC_DECOY_JOBS": value}
    r, calls, events = _run(tmp_path, py, _k(3, **extra))
    assert r.returncode == 0 and base.returncode == 0, r.stdout + r.stderr
    assert calls == c0 and _clock(r.stdout) == _clock(base.stdout) and r.stderr == base.stderr
    assert _max_running(events) == 1
    assert [int(c[4]) for c in calls if c[4]] == [1, 1, 1, 2, 2, 2, 3, 3, 3]
    assert "up to" not in r.stdout and "at once" not in r.stdout


def test_one_job_matches_run_sh_before_dev_v32_g(tmp_path, setup):
    """The same calls and stdout as run.sh at ada57a2 (dev/v32-g before this change), when git can show it."""
    old = subprocess.run(["git", "-C", str(REPO), "show", "ada57a2:walkthrough/oyster_bay/us/run.sh"],
                         capture_output=True, text=True)
    if old.returncode:
        pytest.skip("ada57a2 is not in this clone")
    od = tmp_path / "old_us"
    od.mkdir()
    (od / "run.sh").write_text(old.stdout)
    for f in ("modes.py", "settings.py"):                     # modes.py passtest runs for real
        (od / f).symlink_to(US / f)
    py, _rec, _inputs = setup
    r0, c0, _ = _run(tmp_path, py, _k(4), script=od / "run.sh", tag="old")
    r1, c1, _ = _run(tmp_path, py, _k(4, KC_DECOY_JOBS="1"), tag="new")
    assert r0.returncode == r1.returncode == 0, r1.stdout + r1.stderr
    assert c1 == c0 and _clock(r1.stdout) == _clock(r0.stdout)


def test_four_jobs_run_every_decoy_in_order_and_never_more_than_four(tmp_path, setup):
    py, _rec, inputs = setup
    r, calls, events = _run(tmp_path, py, _k(10, KC_DECOY_JOBS="4", FAKE_SLEEP="0.3"))
    assert r.returncode == 0, r.stdout + r.stderr
    dc = _decoy_calls(calls)
    assert sorted(dc) == list(range(1, 11)) and all(v == STEPS for v in dc.values())   # each decoy's chain in order
    assert all(c[1:3] == [str(inputs), "K"] for c in calls if c[4])
    for k in range(1, 11):                                    # each step ends before the next starts
        mine = [(e[0], e[2]) for e in events if e[1] == str(k)]
        assert mine == [(x, s) for s in STEPS for x in ("S", "E")]
    assert _max_running(events) == 4
    verdict = [i for i, c in enumerate(calls) if c[3] == "-u kt_verdict.py"]
    assert len(verdict) == 1 and verdict[0] > max(i for i, c in enumerate(calls) if c[4])
    assert calls[verdict[0]][4] == ""                         # the verdict never sees KC_DECOY
    assert "----- K-abc: 10 decoy run(s)" in r.stdout and "up to 4 decoy runs at once" in r.stdout
    assert r.stdout.count("===== K-abc.D") == 30 and "VERDICT (K): stand-in" in r.stdout
    logs = sorted(p.name for p in (tmp_path / "walk").glob("R.K-abc.D*.log"))
    assert logs == sorted(f"R.K-abc.D{k:02d}.{s}.log" for k in range(1, 11) for s in ("seed", "kscore", "evidence"))


def test_a_failed_decoy_step_starts_no_further_decoy_and_gives_no_verdict(tmp_path, setup):
    """Decoy 3's kscore fails: the running decoys finish their chains, no decoy is started after the failure is seen
    (with 2 jobs, at most decoys 1-5 ever start: 1-2, then 3-4, and a slot freed before the failure is seen), the
    failed step and its log end are printed, exit 1, no kt_verdict.py and no report."""
    py, _rec, _inputs = setup
    r, calls, _events = _run(tmp_path, py, _k(12, KC_DECOY_JOBS="2", FAKE_SLEEP="0.3", FAKE_FAIL_DECOY="3",
                                             FAKE_FAIL_STEP="kt_score.py"))
    assert r.returncode == 1, r.stdout + r.stderr
    dc = _decoy_calls(calls)
    assert dc[3] == ["kt_seed.py", "kt_score.py"] and 3 in dc
    assert set(dc) <= set(range(1, 6)) and max(dc) < 12
    assert all(v == STEPS for k, v in dc.items() if k != 3)  # the others ran to their end
    assert not any(c[3].startswith("-u kt_verdict.py") or ("trace_report.py --logs" in c[3] and "--kc" in c[3])
                   for c in calls)
    assert "run.sh: decoy run D03 failed at K-abc.D03.kscore" in r.stdout
    assert "Traceback: boom in decoy 3" in r.stdout and "decoy run D03 failed; no further decoy run is started" in \
        r.stdout
    assert "mode K done" not in r.stdout


def test_a_failed_first_decoy_with_one_job_is_still_run_s_exit(tmp_path, setup):
    """With one job the failure is run()'s, as before: its log end, exit 1, nothing after."""
    py, _rec, _inputs = setup
    r, calls, _ = _run(tmp_path, py, _k(4, FAKE_FAIL_DECOY="2", FAKE_FAIL_STEP="kt_seed.py"))
    assert r.returncode == 1 and "Traceback: boom in decoy 2" in r.stdout
    assert [int(c[4]) for c in calls if c[4]] == [1, 1, 1, 2] and "decoy run D02" not in r.stdout


@pytest.mark.parametrize("jobs", ["1", "4"])
def test_finished_decoys_are_skipped_on_resume(tmp_path, setup, jobs):
    """A K folder made one at a time and stopped (D01-D04 done, D05 seeded) is finished with either value: no call for
    a finished decoy, D05 from its kscore, D06-D08 whole; the same calls either way."""
    py, _rec, _inputs = setup
    w = tmp_path / "walk" / "us" / "R" / "K-abc"
    for k in range(1, 6):
        (w / f"D{k:02d}").mkdir(parents=True)
        for f in OUTS if k < 5 else OUTS[:1]:
            (w / f"D{k:02d}" / f).write_text("{}")
    r, calls, events = _run(tmp_path, py, _k(8, KC_DECOY_JOBS=jobs))
    assert r.returncode == 0, r.stdout + r.stderr
    dc = _decoy_calls(calls)
    assert dc == {5: STEPS[1:], 6: STEPS, 7: STEPS, 8: STEPS}
    assert _max_running(events) <= int(jobs)


@pytest.mark.parametrize("bad", ["0", "00", "-1", "abc", "1.5", "2 ", " 2", "99999", "4x"])
def test_a_bad_value_is_refused_before_any_call(tmp_path, setup, bad):
    py, _rec, _inputs = setup
    r, calls, _ = _run(tmp_path, py, _k(2, KC_DECOY_JOBS=bad))
    assert r.returncode == 2 and calls == [] and f"KC_DECOY_JOBS={bad}: give a whole number" in r.stderr


def test_without_inputs_the_value_is_not_read(tmp_path, setup):
    """Mode A alone never reads it: a bad value changes nothing (tests/test_run_sh.py: mode A's calls)."""
    py, _rec, _inputs = setup
    env = {"FAKE_PLAN": ""}
    r0, c0, _ = _run(tmp_path, py, env, tag="a0")
    r1, c1, _ = _run(tmp_path, py, dict(env, KC_DECOY_JOBS="abc"), tag="a1")
    assert r0.returncode == r1.returncode == 0 and c1 == c0 and _clock(r1.stdout) == _clock(r0.stdout)


def test_mode_c_decoys_stay_one_at_a_time(tmp_path, setup):
    py, _rec, _inputs = setup
    r, calls, events = _run(tmp_path, py, {"INPUTS": "in.json", "FAKE_DECOYS": "3", "FAKE_PLAN": "RUN C C-abc 1",
                                           "KC_DECOY_JOBS": "4"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert _max_running(events) == 1
    assert [int(c[4]) for c in calls if c[4]] == [1] * 5 + [2] * 5 + [3] * 5   # steps 2-5 and evidence, in turn
    assert "----- C-abc: mode C's decoy runs one at a time (KC_DECOY_JOBS is mode K's)" in r.stdout


def test_frozen_and_locate_pass_it_through(tmp_path, setup):
    """It changes no result: not a frozen override (common.frozen_overrides, run.sh's FROZEN=1 check) and ./locate
    keeps it in run.sh's environment (not in its UNSET names or prefixes)."""
    assert "KC_DECOY_JOBS" not in common.frozen_overrides({"KC_DECOY_JOBS": "4", "STEP4_WORKERS": "2"})
    loader = importlib.machinery.SourceFileLoader("locate_script", str(REPO / "locate"))
    spec = importlib.util.spec_from_loader("locate_script", loader)
    loc = importlib.util.module_from_spec(spec)
    loader.exec_module(loc)
    assert "KC_DECOY_JOBS" not in loc.UNSET and not "KC_DECOY_JOBS".startswith(loc.UNSET_PREFIXES)
    assert "KC_DECOY_JOBS" in loc.__doc__
    py, _rec, _inputs = setup
    r, calls, events = _run(tmp_path, py, _k(4, KC_DECOY_JOBS="2", FROZEN="1"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert _max_running(events) == 2 and json.dumps(sorted(_decoy_calls(calls))) == "[1, 2, 3, 4]"


@pytest.mark.skipif(shutil.which("pgrep") is None, reason="needs pgrep")
def test_stopping_run_sh_stops_its_decoy_jobs_and_their_steps(tmp_path, setup):
    """SIGTERM to run.sh while four decoy runs are in their first step: the jobs, their running steps and the steps'
    own children (as kt_evidence's heard-test pool workers) stop too (none is left running, no step starts
    afterwards), run.sh exits 143 and says so."""
    import signal
    import time
    py, _rec, _inputs = setup
    env = {k: v for k, v in os.environ.items() if k not in ("ANSWER_KEY", "REC_ROOT", "RECORDING", "INPUTS",
                                                            "INPUTS_MODE", "KC_DECOY", "KC_PASS_TEST", "FROZEN")}
    ev = tmp_path / "events.log"
    env.update(WALK_DATA=str(tmp_path / "walk"), PYTHON=str(py), FAKE_LOG=str(tmp_path / "calls.log"),
               FAKE_EVENTS=str(ev), REC_ROOT="recs", REAL_PY=sys.executable, FAKE_SLEEP="30", KC_DECOY_JOBS="4",
               FAKE_CHILD=f"fakechild-{tmp_path.name}",
               **_k(8))
    (tmp_path / "walk").mkdir(exist_ok=True)
    p = subprocess.Popen(["bash", str(US / "run.sh"), "R", "audio.flac", "2024-01-01"], env=env, cwd=tmp_path,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    t0 = time.time()
    while (not ev.exists() or len(ev.read_text().splitlines()) < 4) and time.time() - t0 < 60:
        time.sleep(0.1)
    p.send_signal(signal.SIGTERM)
    _out, err = p.communicate(timeout=60)
    time.sleep(1.5)
    left = subprocess.run(["pgrep", "-f", str(py)], capture_output=True, text=True).stdout.split()
    left += subprocess.run(["pgrep", "-f", env["FAKE_CHILD"]], capture_output=True, text=True).stdout.split()
    assert p.returncode == 143 and "run.sh: stopped; the decoy runs that were running are stopped too" in err
    assert left == []
    assert [e[0] for e in (ln.split() for ln in ev.read_text().splitlines())] == ["S"] * 4
