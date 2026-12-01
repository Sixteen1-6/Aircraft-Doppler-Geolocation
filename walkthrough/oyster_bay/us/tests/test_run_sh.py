"""run.sh with a stand-in interpreter: it honours PYTHON and REC_ROOT and calls the steps as before."""
import json
import os
import shutil
import subprocess

import pytest
from conftest import US, write_recording

FAKE = """#!/bin/bash
# stands in for python: records each call; '-c' prints a search's events as run.sh expects
echo "$RECORDING|$ANSWER_KEY|$*" >> "$FAKE_LOG"
[ "$1" = "-c" ] && echo "E1 + H1"
exit 0
"""


@pytest.fixture
def fake(tmp_path):
    py = tmp_path / "fakepy"
    py.write_text(FAKE)
    py.chmod(0o755)
    return py


def _run(tmp_path, fake, env_extra, cwd=None):
    log = tmp_path / "calls.log"
    env = {k: v for k, v in os.environ.items() if k not in ("ANSWER_KEY", "REC_ROOT", "RECORDING")}
    env.update(WALK_DATA=str(tmp_path / "walk"), PYTHON=str(fake), FAKE_LOG=str(log), **env_extra)
    (tmp_path / "walk").mkdir(exist_ok=True)
    r = subprocess.run(["bash", str(US / "run.sh"), "R", "audio.flac", "2024-04-06"], env=env, cwd=cwd or tmp_path,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return [ln.split("|") for ln in log.read_text().splitlines()], r.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_run_sh_reads_the_recording_from_rec_root(tmp_path, fake):
    rec = write_recording(tmp_path / "recs", "R")
    (rec / "S2").mkdir()
    (rec / "S2" / "config.json").write_text(json.dumps({"name": "R/S2", "events": ["../E1.json", "../H1.json"]}))
    calls, out = _run(tmp_path, fake, {"REC_ROOT": "recs", "ANSWER_KEY": str(tmp_path / "missing.json")})
    steps = [c[2].split()[1] if c[2].startswith("-u ") else c[2].split()[0] for c in calls]
    assert steps == ["step1_extract.py", "step2_pairs.py", "step3_quiet.py", "step4_score.py",       # no pick:
                     "-c", "step2_pairs.py", "step3_quiet.py", "step4_score.py",                     # config exists
                     "step5_holdout.py", "trace_report.py", "slides.py"]
    recs = [c[0] for c in calls]
    assert recs[:4] == [str(rec)] * 4                       # a relative REC_ROOT is taken from the caller's folder
    assert recs[5:8] == [str(rec / "S2")] * 3 and recs[8] == str(rec)
    assert all(c[1] == str(tmp_path / "missing.json") for c in calls)
    assert f"--key {tmp_path / 'missing.json'}" in calls[-1][2]
    assert "search S2: E1 + H1" in out


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_run_sh_default_recordings_folder(tmp_path, fake):
    calls, _ = _run(tmp_path, fake, {})
    # recordings/R does not exist under us/: the picker is called first, with the default folder
    assert calls[0][0] == str(US / "recordings" / "R") and "pick_events.py audio.flac --name R" in calls[0][2]
    assert "--key" not in calls[-1][2]
