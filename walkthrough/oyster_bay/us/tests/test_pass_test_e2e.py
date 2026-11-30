"""v3.2 PR-5f: mode K end to end with KC_PASS_TEST=pass on kt_world's synthetic recording (three heard planes, a
config.json with one kept event, the other passes detections K admits; kt_world.py): the given run, every decoy run and
the verdict, each a fresh interpreter (tests/kt_e2e.py), decoys 4 at a time. The pass test runs in the given run and in
every decoy run. At the true start the given time is supported (not flagged, no decoy does as well); started 1 h late
the given time is not supported. No ADS-B day, no network; nothing here is real (2024-01-01). About 2-4 min each."""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import kt_world
from conftest import US

import common  # noqa: F401 (puts afg and flyloc on sys.path)

from flyloc.geo import dist_m


def _step(root, steps, decoy=None):
    env = {k: v for k, v in os.environ.items() if k not in ("KC_DECOY", "INPUTS_MODE", "QUIET_WORKERS")}
    env["KC_PASS_TEST"] = "pass"
    if decoy:
        env["KC_DECOY"] = str(decoy)
    r = subprocess.run([sys.executable, str(US / "tests" / "kt_e2e.py"), str(root), steps], cwd=US, env=env,
                       capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, (steps, decoy, r.stdout[-3000:], r.stderr[-3000:])
    return r.stdout


def _run_k(tmp_path, shift=0.0):
    w = kt_world.build(tmp_path / "w", n_traffic=12, config=True, third=True)
    inp = json.loads(w["inputs"].read_text())
    if shift:
        inp["start_utc"] += shift
        inp.pop("alternatives", None)
    w["inputs"].write_text(json.dumps(inp))
    given = _step(w["root"], "seed,score,evidence")
    n = int(next(ln.split()[1] for ln in _step(w["root"], "decoys").splitlines() if ln.startswith("DECOYS ")))
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda k: _step(w["root"], "seed,score,evidence", k), range(1, n + 1)))
    out = _step(w["root"], "verdict")
    return next((w["walk"] / "us" / "syn").glob("K-*")), given, out, n


def test_the_true_start_with_the_pass_test_is_supported_and_its_planes_are_found(tmp_path):
    """Every evidence file (given and decoys) was made by the pass test; at the true site the other two planes' passes
    are found (hold-outs with q <= 1/53 from the pass test); the given time beats every decoy and the scan is not
    flagged, so the report is never row 4 ("not supported")."""
    k, given, out, n = _run_k(tmp_path)
    assert n == 26 and "KC_PASS_TEST=pass: pass test at" in given
    ev = json.loads((k / "evidence_k.json").read_text())
    res = json.loads((k / "result_k.json").read_text())
    assert ev["pass_test"] == "pass" and ev["pass_summary"]["verdicts"].get("found", 0) >= 2
    assert all(json.loads((d / "evidence_k.json").read_text())["pass_test"] == "pass" for d in k.glob("D*"))
    best = ev["answers"][ev["best"]]
    assert float(dist_m(best["lat"], best["lon"], kt_world.LAT, kt_world.LON)) <= 60.0 * (3.0 + 4.0) + 200.0
    rep = ev["finalists"][best["rep"]]
    found = [h for h in rep["heard"] if h["verdict"] == "found"]
    assert found and all(h["conf"] and h["q"] <= 1 / 53 + 1e-12 for h in found)
    assert res["row"] != 4 and res["decoys"]["beaten"] and not res["scan"]["flagged"], out
    assert ev["scan"]["pass_passes"] == len(rep["heard"])


def test_a_start_one_hour_off_with_the_pass_test_is_not_supported(tmp_path):
    k, _given, out, _ = _run_k(tmp_path, shift=3600.0)
    res = json.loads((k / "result_k.json").read_text())
    assert res["row"] == 4 and res["located"] is None and res["offset_s"] == -3600.0
    line = next(ln for ln in out.splitlines() if ln.startswith("VERDICT (K): "))
    assert "the given time is not supported" in line, out
    hour = next(d for d in res["decoy_p_luck"] if d["offset_s"] == -3600.0)
    assert hour["p_luck"] == min(d["p_luck"] for d in res["decoy_p_luck"]) and hour["p_luck"] < res["best_p_luck"]
