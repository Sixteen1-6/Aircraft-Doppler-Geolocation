"""v3.2 dev/v32-g: run.sh's mode K on kt_world's synthetic recording (three heard planes, a config.json with one kept
event; tests/kt_world.py), its own steps run for real (tests/kt_runsh.py, a stand-in interpreter that runs
tests/kt_e2e.py for kt_seed, kt_score, kt_evidence and kt_verdict; mode A's steps and the reports are stand-ins).
The whole K folder made with KC_DECOY_JOBS=1 (one decoy run after another, as before) and with KC_DECOY_JOBS=4
compare identical (every JSON and NPZ, timing fields and the root folder's path aside), result_k.json and the
VERDICT lines included; and a folder made one at a time and stopped part way (some D<kk>/ finished, one seeded only)
finished with KC_DECOY_JOBS=4 gives the same folder again. No ADS-B day, no network; nothing here is real
(2024-01-01). About 2-3 min."""
import json
import os
import shutil
import subprocess
import sys

import kt_runsh
import kt_world
import pytest
from conftest import US

import common  # noqa: F401 (puts afg and flyloc on sys.path)

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
SALT = "00112233445566778899aabbccddeeff"           # a fixed salt: the same K folder name in every copy (test only)


def _world(root):
    w = kt_world.build(root, n_traffic=12, config=True, third=True)
    (w["walk"]).mkdir(parents=True, exist_ok=True)
    (w["walk"] / ".kc_salt").write_text(SALT + "\n")
    return w


def _run_sh(root, shim, jobs, log):
    env = {k: v for k, v in os.environ.items() if k not in ("KC_PASS_TEST", "KC_DECOY", "INPUTS_MODE", "ANSWER_KEY",
                                                            "RECORDING", "QUIET_WORKERS", "KC_DECOY_JOBS")}
    env.update(KC_DECOY_JOBS=str(jobs), KT_ROOT=str(root), KT_RUNSH_LOG=str(log), PYTHON=str(shim),
               WALK_DATA=str(root / "walk"), REC_ROOT=str(root / "recs"), INPUTS=str(root / "inputs.json"))
    r = subprocess.run(["bash", str(US / "run.sh"), "syn", "audio.flac", "2024-01-01"], env=env, cwd=root,
                       capture_output=True, text=True, timeout=1500)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    return r.stdout


def _verdict(out):
    return [ln for ln in out.splitlines() if ln.startswith(("VERDICT", "  "))]


def _calls(log):
    return [json.loads(ln) for ln in log.read_text().splitlines()]


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    base = tmp_path_factory.mktemp("decoy_jobs")
    shim = base / "shim"
    shim.write_text(f'#!/bin/bash\nexec "{sys.executable}" "{US / "tests" / "kt_runsh.py"}" "$@"\n')
    shim.chmod(0o755)
    _world(base / "w0")
    out = {}
    for j in (1, 4):
        shutil.copytree(base / "w0", base / f"w{j}", symlinks=True)
        out[j] = _run_sh(base / f"w{j}", shim, j, base / f"calls{j}.log")
    return base, shim, out


def _kdir(root):
    return next((root / "walk" / "us" / "syn").glob("K-*"))


def test_one_and_four_jobs_make_the_same_k_folder(made):
    base, _shim, out = made
    k1, k4 = _kdir(base / "w1"), _kdir(base / "w4")
    assert k1.name == k4.name
    d1, d4 = kt_runsh.folder_digest(k1, base / "w1"), kt_runsh.folder_digest(k4, base / "w4")
    assert sorted(d1) == sorted(d4)
    assert [p for p in d1 if d1[p] != d4[p]] == []
    n = len(list(k1.glob("D*/evidence_k.json")))
    assert n == 26 and "result_k.json" in d1 and all(f"D{k:02d}/ranked_k.json" in d1 for k in range(1, n + 1))
    assert _verdict(out[1]) == _verdict(out[4]) and _verdict(out[1])[0].startswith("VERDICT (K): ")
    v1 = (base / "w1" / "walk" / f"syn.{k1.name}.verdict.log").read_text().replace(str(base / "w1"), "ROOT")
    v4 = (base / "w4" / "walk" / f"syn.{k4.name}.verdict.log").read_text().replace(str(base / "w4"), "ROOT")
    assert v1 == v4


def test_four_jobs_ran_four_at_a_time(made):
    """The calls themselves: one job runs the decoys one after another; four overlap, never more than four."""
    base, _shim, _out = made
    for j in (1, 4):
        calls = [c for c in _calls(base / f"calls{j}.log") if c["decoy"]]
        assert len(calls) == 26 * 3
        ev = sorted([(c["start"], 1) for c in calls] + [(c["end"], -1) for c in calls])
        run = top = 0
        for _t, d in ev:
            run += d
            top = max(top, run)
        assert top == j
        verdict = next(c for c in _calls(base / f"calls{j}.log") if c["script"] == "kt_verdict.py" and not c["args"])
        assert verdict["start"] >= max(c["end"] for c in calls)


def test_a_folder_made_one_at_a_time_is_finished_four_at_a_time(made, tmp_path):
    """w1's folder as if its sequential run stopped after decoy 13 (D14 seeded, its kscore not run): finished with
    four jobs, the same folder as w1's whole run, and the finished decoys are not run again."""
    base, shim, out = made
    root = tmp_path / "w"
    shutil.copytree(base / "w1", root, symlinks=True)
    k = _kdir(root)
    for p in [k / "result_k.json", k / "report"] + [k / f"D{i:02d}" for i in range(15, 27)]:
        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    for f in ("ranked_k.json", "tracks_k.npz", "evidence_k.json", "tracks_evidence.npz"):
        (k / "D14" / f).unlink(missing_ok=True)
    o = _run_sh(root, shim, 4, tmp_path / "calls.log")
    ran = sorted((c["decoy"], c["script"]) for c in _calls(tmp_path / "calls.log") if c["decoy"])
    steps = ("kt_seed.py", "kt_score.py", "kt_evidence.py")
    assert ran == sorted([("14", "kt_score.py"), ("14", "kt_evidence.py")]
                         + [(str(i), s) for i in range(15, 27) for s in steps])
    d1, dr = kt_runsh.folder_digest(_kdir(base / "w1"), base / "w1"), kt_runsh.folder_digest(k, root, base / "w1")
    assert sorted(d1) == sorted(dr) and [p for p in d1 if d1[p] != dr[p]] == []
    assert _verdict(o) == _verdict(out[1])
