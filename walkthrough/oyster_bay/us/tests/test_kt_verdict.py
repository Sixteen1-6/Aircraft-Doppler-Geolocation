"""v3.2 PR-5c: mode K end to end on kt_world's synthetic recording (heard planes, a config.json with one kept event,
the other passes detections K admits; kt_world.py), with the evidence, every decoy run and the verdict: with two
passes the true start is worth one hold-out (ambiguous among the many finalists), with three it locates, and a start
1 h off is not supported and the whole-hour decoy that undoes it is named. Each run is a fresh
interpreter (tests/kt_e2e.py: common.py reads the recording and KC_DECOY at import); decoys run 4 at a time. No
ADS-B day, no network. About 1-2 min each."""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import kt_world
import numpy as np
import pytest
from conftest import US

import common  # noqa: F401 (puts afg and flyloc on sys.path)

from flyloc.geo import dist_m


def _step(root, steps, decoy=None):
    env = {k: v for k, v in os.environ.items() if k not in ("KC_DECOY", "INPUTS_MODE", "QUIET_WORKERS")}
    if decoy:
        env["KC_DECOY"] = str(decoy)
    r = subprocess.run([sys.executable, str(US / "tests" / "kt_e2e.py"), str(root), steps], cwd=US, env=env,
                       capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, (steps, decoy, r.stdout[-3000:], r.stderr[-3000:])
    return r.stdout


def _run_k(tmp_path, shift=0.0, third=False):
    """kt_world (config, third) with the given start moved by shift (and no alternative when moved): the given K run
    with its evidence, every decoy run, then the verdict. Returns (K folder, verdict stdout, decoys)."""
    w = kt_world.build(tmp_path / "w", n_traffic=12, config=True, third=third)
    inp = json.loads(w["inputs"].read_text())
    if shift:
        inp["start_utc"] += shift
        inp.pop("alternatives", None)
    w["inputs"].write_text(json.dumps(inp))
    _step(w["root"], "seed,score,evidence")
    n = int(next(ln.split()[1] for ln in _step(w["root"], "decoys").splitlines() if ln.startswith("DECOYS ")))
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda k: _step(w["root"], "seed,score,evidence", k), range(1, n + 1)))
    out = _step(w["root"], "verdict")
    return next((w["walk"] / "us" / "syn").glob("K-*")), out, n


def test_two_fly_overs_at_the_given_time_are_worth_one_hold_out(tmp_path):
    """Given 2 s off with tau = 3 s, two passes: each seed group's finalists on the true plane confirm the other pass,
    and the two are one answer next to the site. A known time is worth about one fly-over (PLAN_v3.2 §1), so the
    answer is its better seed group (one confirmed group, never both) priced for having had two tries (about 2/51,
    not (1/51)^2); with some 40 other answers each able to reach that by luck, K's own verdict is "ambiguous", no
    decoy does as well and the scan is not flagged, so the report is A's verdict with K's noted (row 3)."""
    k, out, n = _run_k(tmp_path)
    assert n == 26                                                 # 19 random decoys + 7 whole-hour alternatives
    res = json.loads((k / "result_k.json").read_text())
    ev = json.loads((k / "evidence_k.json").read_text())
    line = next(ln for ln in out.splitlines() if ln.startswith("VERDICT (K): "))
    assert res["row"] == 3 and "mode K: ambiguous: the evidence could be luck" in line, out
    best = ev["answers"][ev["best"]]
    assert float(dist_m(best["lat"], best["lon"], kt_world.LAT, kt_world.LON)) <= 60.0 * (3.0 + 4.0) + 200.0
    assert len(best["subs"]) == 2 and all(len(s["items"]) == 1 and s["items"][0]["conf"] for s in best["subs"])
    assert len(best["confirmed_groups"]) == 1
    assert best["p_luck"] == pytest.approx(2 * best["p_luck_best_sub"], rel=0.05)
    assert best["p_luck_best_sub"] >= 1 / 53 - 1e-12 and ev["e_others"] >= 0.5 and ev["e_others_confirming"] < 0.5
    assert res["decoys"]["beaten"] and not res["scan"]["flagged"] and res["located"] is None


def test_the_true_start_locates_with_three_fly_overs(tmp_path):
    """Three passes: each seed group's finalists on the true plane confirm the other two (held out), the answer is
    next to the site, its luck is small enough against the other answers, no decoy does as well, the offset scan
    peaks inside +-(tau + CLOCK_SLACK); mode A has no result here, so the K verdict is "located (given time)"."""
    k, out, n = _run_k(tmp_path, third=True)
    assert n == 26
    res = json.loads((k / "result_k.json").read_text())
    ev = json.loads((k / "evidence_k.json").read_text())
    line = next(ln for ln in out.splitlines() if ln.startswith("VERDICT (K): "))
    assert res["row"] == 1 and line.startswith("VERDICT (K): located (given time); mode A: "), out
    a = res["located"]
    assert float(dist_m(a["lat"], a["lon"], kt_world.LAT, kt_world.LON)) <= 60.0 * (3.0 + 4.0) + 200.0
    assert abs(a["rec_start_utc"] - kt_world.REC0) <= 3.0 + 4.0 and a["window"] == "given"
    best = ev["answers"][ev["best"]]
    assert len(best["confirmed_groups"]) == 2 and ev["e_others"] < 0.5 and len(ev["shifts"]) == 52
    assert len(best["subs"]) >= 2 and best["p_luck"] >= best["p_luck_best_sub"]
    assert res["decoys"]["beaten"] and res["decoys"]["p"] == 0.05 and not res["scan"]["flagged"]
    assert all(d["p_luck"] > res["best_p_luck"] for d in res["decoy_p_luck"])
    for f in ev["finalists"]:                                      # q >= pooled for every finalist and group
        for g, q in f["q"].items():
            assert q >= ev["q_pool"][g] - 1e-15
    dec = sorted(p.name for p in k.glob("D*"))
    assert dec == [f"D{i:02d}" for i in range(1, 27)] and all((k / d / "evidence_k.json").exists() for d in dec)
    assert np.isclose(json.loads((k / "D20" / "ranked_k.json").read_text())["run"]["decoy"]["offset_s"], -3600.0)


def test_a_start_one_hour_off_is_not_supported(tmp_path):
    """Given 1 h late (a DST slip): nothing confirms at the given time, the -1 h decoy finds the true answer, so the
    given time is not supported and the report names that offset; nothing is located."""
    k, out, _ = _run_k(tmp_path, shift=3600.0)
    res = json.loads((k / "result_k.json").read_text())
    assert res["row"] == 4 and res["located"] is None and res["offset_s"] == -3600.0
    line = next(ln for ln in out.splitlines() if ln.startswith("VERDICT (K): "))
    assert "the given time is not supported" in line and "best offset -3600 s (-3600 s (DST, 1 h ahead))" in line
    assert not res["decoys"]["beaten"] and res["best_p_luck"] == 1.0
    hour = next(d for d in res["decoy_p_luck"] if d["offset_s"] == -3600.0)
    assert hour["p_luck"] < 0.1 and hour["p_luck"] == min(d["p_luck"] for d in res["decoy_p_luck"])
    assert [d["offset_s"] for d in res["decoy_p_luck"] if d["kind"] == "length"] == [-600.0, 600.0]
