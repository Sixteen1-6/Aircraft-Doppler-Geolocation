"""v3.2 PR-5f: the pass test's plumbing in modes K and C (kt_evidence.py, kt_verdict.py, common.py, run.sh), on the flat
synthetic world of test_quiet_heard / test_pass_test: no ADS-B day, no real spectrogram, no network. KC_PASS_TEST=pass
puts pass_test's hold-outs and unheard airframes where the heard test's go; "heard" is today's path; "off" has neither.
The end-to-end K runs with KC_PASS_TEST=pass are in test_pass_test_e2e.py."""
import json
import os
import subprocess
import sys

import kt_evidence as ke
import kt_verdict as kv
import numpy as np
import pytest
from conftest import US
from scipy.spatial import cKDTree
from test_pass_test import A, B, _spec, _trace
from test_quiet_heard import MIC, QUIET, REC0, REC_LEN, ST, draw, flat_tracks, noise

import common
import pass_test as pt
import quiet_heard as qh

REPO = US.parents[2]


@pytest.fixture(scope="module")
def flat():
    """A heard at 1000 s (its tone drawn), B silent at 800 s; the heard map and the pass map of the same audio."""
    W, f, t = noise(4)
    draw(W, f, t, A, MIC, 110.0, level_db=10.0)
    tr, axes = flat_tracks([(3, A, 3000.0), (4, B, 3000.0)])
    return {"hm": qh.build_map(W, f, t), "pm": pt.map_from_spec({"f": f, "t": t, "W": W}), "tr": tr, "axes": axes,
            "tree": cKDTree(tr.X), "kept": [_trace(A, 110.0, 960.0, 1040.0)]}


def _hyp(start=REC0):
    return {"lat": 40.0, "lon": -100.0, "elev": 0.0, "rec_start_utc": start, "total": 1.0}


def _evaluate(items, specs=None, nf=1):
    """kt_evidence.evaluate on finalists with no detection group to hold out (no flight cache needed)."""
    return ke.evaluate([_hyp()] * nf, [], [], [[] for _ in range(nf)], specs or [_spec()] * nf, heard_items=items)


def test_pass_test_mode_reads_kc_pass_test_and_refuses_anything_else(monkeypatch):
    assert common.KC_PASS_TEST == "heard" and ke.pass_test_mode() == "heard"
    assert [ke.pass_test_mode(m) for m in ("pass", "off")] == ["pass", "off"]
    with pytest.raises(SystemExit, match="KC_PASS_TEST='heard2'"):
        ke.pass_test_mode("heard2")
    code = "import common; print(common.KC_PASS_TEST)"
    env = dict(os.environ, KC_PASS_TEST=" pass ")
    out = subprocess.run([sys.executable, "-c", code], cwd=US, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "pass"
    env["KC_PASS_TEST"] = ""                                         # empty is unset
    out = subprocess.run([sys.executable, "-c", code], cwd=US, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "heard"


def test_kc_pass_test_is_a_frozen_override_in_common_run_sh_and_blind_check():
    assert common.frozen_overrides({"KC_PASS_TEST": "pass", "KC_DECOY": "1"}) == ["KC_PASS_TEST"]
    for path in (US / "run.sh", REPO / "test-suite" / "tools" / "blind_check.sh"):
        assert "|^KC_PASS_TEST$'" in path.read_text(), path
    import regress
    assert "KC_PASS_TEST" not in regress.STRIP_ENV          # passed through to dev runs, as STEP4_MODE


def test_heard_mode_is_todays_path_and_off_has_no_heard_evidence(monkeypatch, flat):
    """kc_tests("heard") is load_heard() then heard_tests() (and nothing else); the evidence it gives equals the
    evidence of the same hold-outs handed in as heard_items, so "pass" and "off" enter evaluate exactly where the heard
    test does. "off": no heard item and no unheard airframe."""
    calls = []
    monkeypatch.setattr(ke, "load_heard", lambda: calls.append("load") or "HEARD")
    monkeypatch.setattr(ke, "heard_tests", lambda specs, heard: calls.append(("tests", heard)) or ["L"] * len(specs))
    assert ke.kc_tests("heard", [_spec()], []) == ("HEARD", ["L"], None, None) and calls == ["load", ("tests", "HEARD")]
    assert ke.kc_tests("heard", [], []) == (None, [], None, None)
    assert ke.kc_tests("off", [_spec(), _spec()], []) == (None, None, [([], []), ([], [])], None)
    monkeypatch.undo()
    null_ok = np.ones(len(flat["hm"].ok), bool)
    lst = qh.check_spot(flat["tr"], np.arange(len(flat["tr"].t)), MIC, flat["axes"], REC0, REC_LEN, flat["hm"], QUIET,
                        null_ok, ST, None, None)
    a = ke.evaluate([_hyp()], [], [], [[]], [_spec()], heard_lists=[lst])
    b = _evaluate([ke.heard_holdouts(lst)])
    a.pop("seconds")
    b.pop("seconds")
    assert json.dumps(a, default=float, sort_keys=True) == json.dumps(b, default=float, sort_keys=True)
    assert a["finalists"][0]["heard"] and a["finalists"][0]["unheard"]
    off = _evaluate([([], [])])
    assert off["finalists"][0]["heard"] == [] and off["finalists"][0]["unheard"] == []
    assert off["verdict"] == "not located: no hold-out to test"


def test_a_found_pass_is_a_holdout_with_its_exact_q_and_unheard_only_downgrades(flat):
    res = pt.test_spot(flat["pm"], flat["tr"], flat["tree"], _spec(), flat["kept"], rec_len=REC_LEN)
    by = {h["row"]: h for h in res["holdouts"]}
    assert by[3]["conf"] and by[3]["verdict"] == pt.FOUND and by[4]["verdict"] == pt.UNHEARD
    ev = _evaluate([(res["holdouts"], res["unheard"])])
    a = ev["answers"][0]
    found = next(x for x in a["items"] if x["conf"])
    assert found["kind"] == "heard" and found["q"] == pytest.approx(by[3]["q"]) and by[3]["q"] <= pt.S.PT_ALPHA
    assert a["evidence"] == pytest.approx(np.log(1.0 / by[3]["q"]))
    assert ev["verdict"].startswith("ambiguous: 1 aircraft in range at the best answer not heard")
    clean = _evaluate([(res["holdouts"], [])])                       # without the unheard airframe: located
    assert clean["verdict"] == "located" and clean["best_p_luck"] == ev["best_p_luck"]


def test_a_found_pass_joins_a_detection_group_within_30_s_and_counts_once(flat):
    res = pt.test_spot(flat["pm"], flat["tr"], flat["tree"], _spec(), flat["kept"], rec_len=REC_LEN)
    h = next(x for x in res["holdouts"] if x["row"] == 3)
    det = {0: (0.02, False)}
    items = ke.combine(det, [h, dict(h, t=h["t"] + 8.0, q=h["q"] / 2)], {0: [h["t"] + 25.0]})
    assert len(items) == 1 and items[0]["kind"] == "detection" and items[0]["conf"]
    assert items[0]["q"] == pytest.approx(0.02 + h["q"])             # one airframe once (largest q), union bound
    apart = ke.combine(det, [h], {0: [h["t"] + 45.0]})
    assert [x["kind"] for x in apart] == ["detection", "heard"]


def test_pass_tests_load_once_share_masks_and_the_scan_reads_the_found_rule(flat, monkeypatch, tmp_path):
    """kt_evidence.pass_tests: one map and one set of tracks for every finalist, finalists with the same own stretches
    share one masked map, the kept fits' traces set the tone level. offset_scan with the representative's pass scans:
    not flagged at the given clock, flagged from a clock 40 s early (the pass found 40 s away, outside +-(tau +
    CLOCK_SLACK), its best offset within the found plateau round +40 s)."""
    made = []
    real = pt.finalist_map
    monkeypatch.setattr(pt, "finalist_map", lambda *a, **k: made.append(1) or real(*a, **k))
    monkeypatch.setattr(ke, "REC_LEN", REC_LEN)
    t, fr = flat["kept"][0]
    csv = tmp_path / "kept.csv"
    csv.write_text("t,f\n" + "".join(f"{a:.2f},{b:.4f}\n" for a, b in zip(t, fr)))
    fits = [{"source": "kept", "trace_csv": str(csv)}, {"source": "candidate", "trace_csv": "/nonexistent"}]
    specs = [_spec(), _spec(), _spec(rec0=REC0 - 40.0, evs=[{"t_rec": 300.0, "half_span_s": 30.0}])]
    res = ke.pass_tests(specs, fits, tracks=(flat["tr"], flat["tree"]), pmap=flat["pm"])
    assert len(made) == 2 and res[0]["level"] == pytest.approx(pt.tone_level(flat["pm"], flat["kept"]))
    assert [x["holdouts"] for x in res[:2]] == [res[0]["holdouts"]] * 2
    ev = _evaluate([(r["holdouts"], r["unheard"]) for r in res[:1]])
    ans = ev["answers"][0]
    ans["_heard_rep"] = []
    sc = ke.offset_scan(ans, [_hyp()], [], [], [[]], _spec(), (REC0, 3.0), pass_scans=res[0]["scans"])
    assert not sc["flagged"] and sc["best_in"] > 0 and sc["pass_passes"] == len(res[0]["scans"])
    late = _evaluate([(res[2]["holdouts"], [])])
    la = late["answers"][0]
    assert not any(x["conf"] for x in la["items"])                   # not found at the wrong clock: nothing confirms
    la["_heard_rep"] = []
    la["items"][0]["conf"] = False
    sc2 = ke.offset_scan(la, [_hyp()], [], [], [[]], specs[2], (REC0 - 40.0, 3.0), pass_scans=res[2]["scans"])
    # flagged; the scan's best offset is the found plateau's end nearest the given time (offset_scan's tie rule): the
    # placements within +-w of the pass and those whose shifted curve still ranks among the m best all pass
    assert sc2["flagged"] and abs(sc2["best_offset"] - 40.0) <= 15.0
    heard_scan = ke.offset_scan(ans, [_hyp()], [], [], [[]], _spec(), (REC0, 3.0))
    assert "pass_passes" not in heard_scan                           # the heard path's scan dict is unchanged


def test_the_verdict_refuses_a_mix_of_heard_and_pass_evidence(tmp_path):
    ev = {"pass_test": "pass"}
    kv.same_pass_test(tmp_path, ev, {tmp_path / "D01": {"pass_test": "pass"}}, mode="pass")
    with pytest.raises(SystemExit, match="KC_PASS_TEST is 'heard' but the given run's evidence was made with 'pass'"):
        kv.same_pass_test(tmp_path, ev, {}, mode="heard")
    with pytest.raises(SystemExit, match="D02 differ"):
        kv.same_pass_test(tmp_path, ev, {tmp_path / "D02": {}}, mode="pass")      # no key: made by the heard test
    kv.same_pass_test(tmp_path, {}, {tmp_path / "D01": {}}, mode="heard")         # files from before PR-5f


def test_mode_a_never_imports_the_pass_test():
    """pass_test is imported only by kt_evidence (inside the pass branch) and dev/selftest_pass.py; importing
    kt_evidence (K/C) does not load it, and no mode A script reads KC_PASS_TEST; run.sh only lists it as a frozen
    override."""
    users = sorted(p.relative_to(US).as_posix() for p in list(US.glob("*.py")) + list(US.glob("dev/*.py"))
                   if "import pass_test" in p.read_text() and p.name != "pass_test.py")
    assert users == ["dev/selftest_pass.py", "kt_evidence.py"]
    readers = sorted(p.name for p in US.glob("*.py") if "KC_PASS_TEST" in p.read_text())
    assert readers == ["common.py", "kt_evidence.py", "kt_verdict.py", "modes.py", "pass_test.py", "settings.py"]
    # modes.py (imported by steps 2-5) reads it only in kc_pass_test, run.sh's K/C check's
    import modes
    src = (US / "modes.py").read_text()
    assert "from settings import KC_PASS_TEST" in src.split("def kc_pass_test(")[1].split("\ndef ")[0]
    assert "KC_PASS_TEST" not in src.split("from settings import (")[1].split(")")[0] and modes.kc_pass_test
    code = "import sys, kt_evidence; print('pass_test' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], cwd=US, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
    text = (US / "run.sh").read_text()
    code = "\n".join(ln.split(" # ")[0] for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    assert "pass_test" not in text and code.count("KC_PASS_TEST") == 1        # the frozen override's regex
    assert code.count('modes.py passtest "$W/$TAG" || exit 1') == 2         # PR-5f: the K/C check (no mode A line)


def test_the_scan_reads_each_pass_at_its_own_specs_clock(flat, monkeypatch):
    """C's specs carry the pair's clock (rec0), not the window's start, and the scan's offsets are from the window's
    start: a pass found at the spec's clock is read at offset rec0 - start, as heard_scan re-bases its heard time
    (h["t"] + (spec["rec0"] - start)). The finalist's clock is the true one; a window starting 40 s early puts the
    found pass at +40 s, outside +-(tau + CLOCK_SLACK): flagged. A window starting at the true clock: not flagged."""
    monkeypatch.setattr(ke, "REC_LEN", REC_LEN)
    res = pt.test_spot(flat["pm"], flat["tr"], flat["tree"], _spec(), flat["kept"], rec_len=REC_LEN)
    ans = _evaluate([(res["holdouts"], [])])["answers"][0]
    ans["_heard_rep"] = []
    early = ke.offset_scan(ans, [_hyp()], [], [], [[]], _spec(), (REC0 - 40.0, 3.0), pass_scans=res["scans"])
    assert early["flagged"] and abs(early["best_offset"] - 40.0) <= 15.0
    on_time = ke.offset_scan(ans, [_hyp()], [], [], [[]], _spec(), (REC0, 3.0), pass_scans=res["scans"])
    assert not on_time["flagged"] and on_time["best_in"] > 0
    rel = np.asarray(early["offsets"]) - 40.0                        # what found_at must be given
    want = pt.found_at(res["scans"][0], rel)
    assert (np.asarray(early["score"]) > 0)[want].all() and want.any()
