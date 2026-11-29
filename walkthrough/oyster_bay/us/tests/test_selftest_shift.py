"""v3.2 PR-5e: dev/selftest_shift.py, the check without the key (PLAN_v3.2 PR-5): each random decoy in turn as the given
time, decided by kt_verdict.decide from a finished K run's files. Synthetic run folders only (the shapes kt_evidence
and kt_verdict write; every value made up): no ADS-B day, no pipeline run, no network."""
import hashlib
import json
import math
import os
import subprocess
import sys

import kt_verdict as kv
import numpy as np
import pytest
import selftest_shift as st
from conftest import US

T0 = 1712345678.0                    # a synthetic given start (s): it must never appear in the output
LAT, LON = 40.123456, -100.654321    # a synthetic site: likewise
TAG = "K-0123456789ab"
RANDOM = [-7000.0 + 731.0 * k for k in range(19)]          # 19 random decoy offsets (s), none within 2 tau + gap of 0
LABELLED = [("hour", -3600.0, "DST, 1 h ahead"), ("length", -2400.0, "the file's end stamp")]


def _ev(p, off=0.0, verdict=None, decoy=None, lat=LAT):
    """A kt_evidence.json of one start: one answer with best p_luck p (none when p = 1), at offset off from T0."""
    if verdict is None:
        verdict = "located" if p < 1.0 else "not located: no candidate confirms a hold-out"
    ev = {"answers": [], "best": None, "best_p_luck": float(p), "e_others": 0.02, "verdict": verdict,
          "shifts": [float(x) for x in range(52)], "group_shifts": [52, 40],
          "finalists": [{"q_own": {"0": 3 / 53, "1": 1 / 41}}, {"q_own": {"1": 2 / 41}}],
          "audio_margin": {"top": 0.2, "best": 0.2}}
    if p < 1.0:
        ev["answers"] = [{"answer": 0, "members": [0, 1], "lat": lat, "lon": LON, "rec_start_utc": T0 + off,
                          "window": "given", "p_luck": float(p), "evidence": -math.log(p)}]
        ev["best"] = 0
    if decoy is None:                                       # the given run's offset scan, inside the window
        ev["scan"] = {"best_offset": 1.0, "best_in": 5.0, "best_out": 4.0, "out_minus_in": -1.0, "flagged": False,
                      "tau": 3.0, "inside": 7.0, "pad": 60.0}
    else:
        ev["run"] = {"mode": "K", "pipeline_version": "v3.2", "decoy": decoy}
    return ev


def _decoys(p_rand, p_lab=1.0, verdicts=None):
    """modes.decoys' list (k, kind, offset_s, label) with each decoy's evidence."""
    out = []
    for k, (off, p) in enumerate(zip(RANDOM, p_rand), 1):
        out.append({"k": k, "kind": "random", "offset_s": off, "label": f"decoy {off:+.0f} s", "p": p})
    for kind, off, why in LABELLED:
        out.append({"k": len(out) + 1, "kind": kind, "offset_s": off, "label": f"{off:+.0f} s ({why})", "p": p_lab})
    for d in out:
        meta = {k: d[k] for k in ("k", "kind", "offset_s", "label")}
        d["ev"] = _ev(d["p"], d["offset_s"], (verdicts or {}).get(d["k"]), decoy=meta)
    return out


def _hold(lat=LAT, start=T0):
    return {"verdict": "located", "finalists": [0], "candidates": [{"lat": lat, "lon": LON, "rec_start_utc": start}]}


def write_run(root, p_given, p_rand, p_lab=1.0, hold_a=None, verdicts=None, given_verdict=None):
    """A finished K run folder as kt_verdict.main leaves it, inside a dev harness layout
    (root/runs/<clip>/<mode>/walk/us/syn/K-<hash>/): result_k.json is kt_verdict.decide's own output."""
    rd = root / "runs" / "SYN" / "tau3" / "walk" / "us" / "syn" / TAG
    rd.mkdir(parents=True)
    ev = _ev(p_given, verdict=given_verdict)
    decs = _decoys(p_rand, p_lab, verdicts)
    for d in decs:
        (rd / f"D{d['k']:02d}").mkdir()
        (rd / f"D{d['k']:02d}" / "evidence_k.json").write_text(json.dumps(d["ev"]))
    pool = [{"k": d["k"], "kind": d["kind"], "offset_s": d["offset_s"], "label": d["label"],
             "p_luck": d["ev"]["best_p_luck"], "verdict": d["ev"]["verdict"], "margin": 0.2} for d in decs]
    res = kv.decide("K", ev, pool, hold_a, 3.0)
    res["run"] = {"mode": "K", "pipeline_version": "v3.2",
                  "windows": [{"label": "given", "offset_s": 0.0, "tol_s": 3.0, "searched": True}]}
    (rd / "evidence_k.json").write_text(json.dumps(ev))
    (rd / "result_k.json").write_text(json.dumps(res, default=float))
    if hold_a is not None:
        (rd.parent / "holdout.json").write_text(json.dumps(hold_a))
    return rd


def test_a_true_given_start_leaves_every_rotated_start_unlocated(tmp_path):
    """The given time is true: its answer beats every decoy, some of which locate on their own by luck. With any
    decoy as the given time, the true start sits in its pool and does better, so none is located (row 4)."""
    rd = write_run(tmp_path, 1e-4, list(np.linspace(0.01, 0.5, 19)))
    r = st.check_run(rd)
    assert r["given"]["row"] == 1 and r["given"]["located"] and r["given"]["recomputed_row"] == 1
    assert r["n_rotated"] == 19 and r["n_located"] == 0 and r["rows"] == {"4": 19}
    assert all(x["failed"] and x["n_at_least_as_good"] >= 1 for x in r["rotated"])
    assert r["starts_located"] == 1 and not r["warnings"]
    assert r["check_2"].startswith("not exercised")
    assert r["n_clear"] == 19 and all(x["n_near"] == 0 for x in r["rotated"])


def test_exchangeable_equal_starts_are_never_located_ties_count_against():
    """Every start has the same p_luck and locates on its own: each, as the given time, ties with the rest, and a tie
    counts against it (kt_verdict.decoy_check), so nothing is located, the given start included."""
    run = _run_mem(1e-3, [1e-3] * 19)
    r = st.rotate(run)
    assert r["n_located"] == 0 and r["given"]["recomputed_row"] == 4 and r["starts_located"] == 0
    assert all(x["row"] == 4 and x["n_at_least_as_good"] == 19 and x["p"] == 1.0 for x in r["rotated"])


def test_a_planted_strong_decoy_is_located_exactly_when_rotated(tmp_path):
    """Decoy 7 is far stronger than the given start and every other decoy: rotated, it is the one located start
    (a false positive the report names), and the given start is then not supported (row 4)."""
    p = [0.5] * 19
    p[6] = 1e-6
    rd = write_run(tmp_path, 1e-3, p)
    r = st.check_run(rd)
    assert r["given"]["row"] == 4 and not r["given"]["located"]
    assert r["n_located"] == 1 and [x["k"] for x in r["located"]] == [7]
    x = r["located"][0]
    assert x["offset_s"] == RANDOM[6] and x["p"] == 0.05 and x["verdict"].startswith("located (given time)")
    assert r["starts_located"] == 1


def test_a_strong_whole_hour_decoy_is_never_rotated_but_beats_every_rotation(tmp_path):
    """Only random decoys are rotated (the whole-hour and recording-length ones are named mistakes, not draws), but
    they stay in every rotated pool as they are: a strong hour decoy fails the given start and every rotation."""
    rd = write_run(tmp_path, 1e-3, [0.2] * 19, p_lab=1e-7)
    r = st.check_run(rd)
    assert r["n_rotated"] == 19 and r["n_located"] == 0 and r["given"]["row"] == 4
    assert all(x["row"] == 4 for x in r["rotated"])


def test_nothing_to_test_is_row_3_everywhere(tmp_path):
    r = st.check_run(write_run(tmp_path, 1.0, [1.0] * 19))
    assert r["n_located"] == 0 and r["rows"] == {"3": 19} and r["given"]["row"] == 3


def test_mode_a_is_passed_as_kt_verdict_passes_it(tmp_path):
    """Mode A located at the given start: a strong decoy, rotated, locates at its own start, far from A's in time, so
    the rotated verdict is the conflict row (2), not "located"."""
    p = [0.5] * 19
    p[2] = 1e-6
    r = st.check_run(write_run(tmp_path, 1e-3, p, hold_a=_hold()))
    assert r["n_located"] == 0 and r["rows"] == {"2": 1, "4": 18}
    assert next(x for x in r["rotated"] if x["row"] == 2)["k"] == 3


def _run_mem(p_given, p_rand, verdicts=None):
    """read_run's dict without files."""
    decs = _decoys(p_rand, 1.0, verdicts)
    ev = _ev(p_given)
    pool = [{"k": d["k"], "kind": d["kind"], "offset_s": d["offset_s"], "label": d["label"],
             "p_luck": d["ev"]["best_p_luck"], "verdict": d["ev"]["verdict"], "margin": 0.2} for d in decs]
    res = kv.decide("K", ev, pool, None, 3.0)
    return {"dir": "mem", "mode": "K", "tau": 3.0, "ev": ev, "result": res, "hold_a": None, "warnings": [],
            "decoys": [dict(p, p_luck=d["ev"]["best_p_luck"], verdict=d["ev"]["verdict"], margin=0.2, ev=d["ev"])
                       for d, p in zip(decs, pool)]}


def test_exchangeable_wrong_starts_are_located_about_one_time_in_20():
    """The given time wrong: the given start and its 19 random decoys are 20 exchangeable starts (iid p_luck, each
    locating on its own). Each start's strict winner is located, so over 200 runs one start per run is located,
    the given or a rotated one; the rotated false-located rate is 1/20 within 3 binomial sigmas."""
    rng = np.random.default_rng(7)
    n = located = 0
    for _ in range(200):
        p = rng.uniform(1e-4, 0.5, 20)
        r = st.rotate(_run_mem(p[0], list(p[1:])))
        assert r["starts_located"] == 1
        n += r["n_rotated"]
        located += r["n_located"]
    assert n == 200 * 19
    assert abs(located / n - 0.05) <= 3 * math.sqrt(0.05 * 0.95 / n)
    s = st.summarize([{"n_rotated": n, "n_located": located, "given": {"located": False}}])
    assert s["bound"] == pytest.approx(0.05 + 3 * math.sqrt(0.05 * 0.95 / n)) and s["within_bound"]


def test_near_neighbours_are_counted_and_left_out_of_the_clear_rate():
    """Two random decoys 30 s apart (modes.decoys keeps decoys clear of the given start only, not of each other):
    each, rotated, has the other in its pool within tol + tol + KC_DECOY_GAP (3 + 3 + 60 s), re-testing its own
    traffic. Both strong and tied, neither is located (the bias the docstring names); the summary's clear rate
    leaves both out. decide() still sees the whole pool."""
    p = [0.5] * 19
    p[0] = p[1] = 1e-6
    run = _run_mem(1e-3, p)
    run["decoys"][1]["offset_s"] = RANDOM[0] + 30.0
    r = st.rotate(run)
    near = {x["k"]: x["n_near"] for x in r["rotated"]}
    assert near[1] == 1 and near[2] == 1 and sum(near.values()) == 2
    assert r["n_located"] == 0 and r["n_clear"] == 17 and r["n_located_clear"] == 0
    assert {x["k"]: x["row"] for x in r["rotated"]}[1] == 4
    s = st.summarize([r])
    assert s["n_clear"] == 17 and s["rate_clear"] == 0.0 and s["bound_clear"] == pytest.approx(st.bound(17))
    assert "clear rotations only" in st.text([dict(r, dir="mem", mode="K", tau=3.0, luck_shift=st.luck_view(
        run["ev"]))], [], s)
    assert not st.near([{"offset_s": 0.0, "tol": 3.0}], 67.0, 0.0, 60.0)
    assert st.near([{"offset_s": 0.0, "tol": 3.0}], 66.0, 0.0, 60.0)
    assert st.near([{"offset_s": 0.0, "tol": 3.0}, {"offset_s": 3600.0, "tol": 3.0}], 3630.0, 0.0, 60.0)


def test_the_luck_shift_view_says_what_the_file_holds():
    """No shift-as-truth re-score (which shifts were lucky is not written), but the lucky trials come back from q_own:
    (2 + 0 + 1) of (52 + 40 + 40) trials (q_own = (lucky + 1) / (shifts + 1))."""
    ls = st.luck_view(_ev(1e-3))
    assert ls["available"] is False and "kt_evidence re-run" in ls["why"]
    assert ls["n_shifts"] == 52 and ls["lucky_trials"] == 3 and ls["trials"] == 132
    assert ls["luck_rate"] == pytest.approx(3 / 132) and ls["e_others"] == 0.02
    assert st.luck_view({"verdict": "x"})["trials"] is None


def test_the_bound_is_one_in_20_plus_3_sigma():
    assert st.bound(19) == pytest.approx(0.05 + 3 * math.sqrt(0.05 * 0.95 / 19))
    assert st.bound(0) is None


def _tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*"))
            if p.is_file()}


def test_the_command_line_reads_only_and_prints_no_site_or_start(tmp_path):
    """The command line on a dev harness layout (--dev-out), in a fresh interpreter (common.py imported in its
    sandbox): exit 0, the run folders byte-identical and nothing added to them, nothing written to the tests'
    WALK_DATA, and neither the given start, nor any decoy's absolute start, nor the site in the text or the JSON."""
    p = [0.5] * 19
    p[6] = 1e-6
    rd = write_run(tmp_path / "dev", 1e-3, p, hold_a=_hold())
    before = _tree(tmp_path / "dev")
    walk = os.environ["WALK_DATA"]
    had = set(os.listdir(walk)) if os.path.isdir(walk) else set()
    out = tmp_path / "out.json"
    env = {k: v for k, v in os.environ.items() if k not in ("INPUTS", "KC_DECOY")}
    r = subprocess.run([sys.executable, str(US / "dev" / "selftest_shift.py"), "--dev-out", str(tmp_path / "dev"),
                        "--json", str(out)], cwd=US, env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    assert _tree(tmp_path / "dev") == before
    assert (set(os.listdir(walk)) if os.path.isdir(walk) else set()) == had
    assert f"{rd}: mode K" in r.stdout and "rotated 19 random decoy start(s)" in r.stdout
    data = json.loads(out.read_text())
    assert data["summary"]["n_located"] == 0 and data["summary"]["runs"] == 1   # decoy 7 conflicts with mode A
    blob = r.stdout + out.read_text()
    starts = [T0] + [T0 + o for o in RANDOM + [o for _, o, _ in LABELLED]]
    for t in starts:
        iso = str(np.datetime64(int(t), "s"))
        for s in (f"{int(t)}", f"{t:.6g}", f"{t:.4e}", iso, iso.replace("T", " ")):
            assert s not in blob, s
    for s in ("40.12", "100.65", "-100.6"):
        assert s not in blob, s


def test_an_unfinished_run_folder_exits_2(tmp_path):
    rd = write_run(tmp_path, 1e-3, [0.5] * 19)
    (rd / "D05" / "evidence_k.json").unlink()
    assert st.main([str(rd)]) == 2
    with pytest.raises(st.RunError, match=r"evidence_k\.json is missing"):
        st.check_run(rd)
    (rd / "result_k.json").write_text("{not json")
    with pytest.raises(st.RunError, match="cannot be read"):
        st.check_run(rd)
    assert st.main([str(tmp_path / "nowhere")]) == 2


def test_a_file_without_the_keys_is_unreadable_not_a_crash(tmp_path):
    """A decoy evidence or a result_k.json that is JSON but not kt_evidence's / kt_verdict's output: exit 2."""
    rd = write_run(tmp_path, 1e-3, [0.5] * 19)
    (rd / "D04" / "evidence_k.json").write_text("[]")
    with pytest.raises(st.RunError, match="lacks"):
        st.check_run(rd)
    assert st.main([str(rd)]) == 2
    (rd / "D04" / "evidence_k.json").write_text(json.dumps(_ev(0.5, RANDOM[3], decoy={"k": 4})))
    res = json.loads((rd / "result_k.json").read_text())
    del res["decoy_p_luck"][0]["p_luck"]
    (rd / "result_k.json").write_text(json.dumps(res))
    with pytest.raises(st.RunError, match="p_luck"):
        st.check_run(rd)


def test_a_stale_decoy_is_warned_about(tmp_path, capsys):
    """A decoy's evidence that disagrees with result_k.json (re-run after the verdict) is reported, and the given
    start's row is decided again from the files."""
    rd = write_run(tmp_path, 1e-4, [0.5] * 19)
    e = json.loads((rd / "D03" / "evidence_k.json").read_text())
    e["best_p_luck"] = 1e-6
    e["answers"][0]["p_luck"] = 1e-6
    (rd / "D03" / "evidence_k.json").write_text(json.dumps(e))
    assert st.main([str(rd)]) == 0
    txt = capsys.readouterr().out
    assert "decoy 3: its evidence's best p_luck differs" in txt
    assert "the given start decides to row 4 from these files, result_k.json says 1" in txt
    assert "<- LOCATED" in txt
