"""dev/regress.py: custody rules, the copies it runs on, and its grading, on synthetic run folders."""
import json
import re

import golden
import numpy as np
import pytest
import regress
from conftest import write_recording

import common

IDS = list(regress.load_clips()[0])


def test_constants_match_the_pipeline():
    assert regress.HOLD_TOL == common.HOLD_TOL
    assert regress.CONUS == golden.CONUS == common.CONUS


def test_clips_json_is_the_dev_set_and_truth_free():
    clips, modes = regress.load_clips()
    assert set(clips) == {"oyster_bay", "oyster_bay_auto", "TS01", "TS02", "TS03", "TS04", "TS05", "TS06"}
    assert {m["tol_s"] for m in modes.values()} == {None, 3, 15, 60}
    for c in clips.values():
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", c["date"])
        if c["recording"]:
            assert (regress.US / "recordings" / c["recording"] / "config.json").is_file()
        else:
            assert c["pick"] and c["audio"].startswith("test-suite/clips/TS0")
    text = (regress.HERE / "clips.json").read_text()
    for word in ("lat", "lon", "rec_start_utc", "pair", "heard", "start_utc"):
        assert f'"{word}"' not in text
    assert not re.search(r"TS(0[7-9]|1\d|20)", text)                  # never a blind clip


# ---- custody ------------------------------------------------------------------------------------------------

def test_refuses_paths_inside_the_repository(tmp_path):
    with pytest.raises(SystemExit, match="inside the repository"):
        regress.refuse_inside(regress.REPO / "x" / "truth.json", "DEV_TRUTH")
    with pytest.raises(SystemExit, match="inside the repository"):
        regress.refuse_inside(regress.US / ".." / "us" / "out", "DEV_OUT")
    assert regress.refuse_inside(tmp_path / "out", "DEV_OUT") == (tmp_path / "out").resolve()


def test_refuses_a_symlink_into_the_repository(tmp_path):
    link = tmp_path / "link"
    link.symlink_to(regress.US, target_is_directory=True)
    with pytest.raises(SystemExit):
        regress.refuse_inside(link / "truth.json", "DEV_TRUTH")


def test_truth_inside_the_repository_is_refused_before_reading():
    with pytest.raises(SystemExit, match="inside the repository"):
        regress.load_truth(regress.US / "no-such-truth.json", IDS)


def _truth(tmp_path, d):
    p = tmp_path / "truth.json"
    p.write_text(json.dumps(d))
    return p


def test_truth_with_a_clip_outside_the_dev_set_is_refused(tmp_path):
    p = _truth(tmp_path, {"TS02": {"lat": 1, "lon": 2, "rec_start_utc": 3}, "TS09": {"lat": 1, "lon": 2,
                                                                                       "rec_start_utc": 3}})
    with pytest.raises(SystemExit, match="outside the dev set"):
        regress.load_truth(p, IDS)


def test_truth_is_parsed(tmp_path):
    p = _truth(tmp_path, {"TS02": {"lat": 40, "lon": -80, "rec_start_utc": "2000-01-01T12:00:00.5Z",
                                   "pair": ["aa", "bb"], "heard": [{"t": 100, "type": "C172", "v": 50, "d": 900}]},
                          "oyster_bay": {"lat": 41, "lon": -73, "rec_start_utc": 1.0}})
    t = regress.load_truth(p, IDS)
    assert t["TS02"]["rec_start_utc"] == np.datetime64("2000-01-01T12:00:00.5", "ms").astype("int64") / 1000
    assert t["oyster_bay"]["pair"] == [] and t["oyster_bay"]["heard"] == []
    with pytest.raises(SystemExit, match="lacks"):
        regress.load_truth(_truth(tmp_path, {"TS03": {"lat": 1}}), IDS)


def test_runs_never_see_the_truth_or_overrides(monkeypatch):
    for k in ("DEV_TRUTH", "ANSWER_KEY_FILE", "ANSWER_KEY", "START_UTC", "SPEC", "QUIET_MODE", "HEARD_X"):
        monkeypatch.setenv(k, "x")
    env = regress.clean_env({"WALK_DATA": "/w"})
    assert not {"DEV_TRUTH", "ANSWER_KEY_FILE", "ANSWER_KEY", "START_UTC", "SPEC", "QUIET_MODE", "HEARD_X"} & set(env)
    assert env["WALK_DATA"] == "/w"


# ---- copies and clock ---------------------------------------------------------------------------------------

def test_copy_drops_the_answer_key_and_old_results(tmp_path):
    src = write_recording(tmp_path / "src", "R")
    (src / "answer_key.json").write_text("{}")
    (src / "results").mkdir()
    (src / "results" / "holdout.json").write_text("{}")
    dst = regress.copy_recording(src, tmp_path / "dst" / "R")
    assert (dst / "config.json").is_file() and (dst / "E1.csv").is_file()
    assert not (dst / "answer_key.json").exists() and not (dst / "results").exists()


def test_clock_goes_into_every_search_config(tmp_path):
    rec = write_recording(tmp_path, "R")
    (rec / "S2").mkdir()
    (rec / "S2" / "config.json").write_text(json.dumps({"name": "R/S2", "events": ["../E1.json", "../H1.json"]}))
    regress.set_clock(rec, 946728000.5, 15)
    for p in (rec / "config.json", rec / "S2" / "config.json"):
        assert json.loads(p.read_text())["clock"] == {"rec_start_utc": 946728000.5, "tol_s": 15.0}
    regress.set_clock(rec)                                              # mode A: no clock anywhere
    for p in (rec / "config.json", rec / "S2" / "config.json"):
        assert "clock" not in json.loads(p.read_text())


def test_kept_fits_both_config_forms(tmp_path):
    assert regress.kept_fits(write_recording(tmp_path, "a", "v3")) == [("E1", 600.0), ("H1", 1000.0), ("E2", 1500.0)]
    assert regress.kept_fits(write_recording(tmp_path, "b", "v2")) == [("E1", 600.0), ("E2", 1500.0), ("H1", 1000.0)]
    assert regress.kept_fits(write_recording(tmp_path, "c", "v2-times"))[-1] == ("H1", 1000.0)


# ---- grading ------------------------------------------------------------------------------------------------

def test_picker_recall_and_precision():
    s = regress.picker_scores([600.0, 1000.0, 1500.0, 2000.0], [590.0, 1016.0, 1500.0])
    assert s["recall"] == pytest.approx(2 / 3) and s["precision"] == pytest.approx(2 / 4)
    assert s["missed_t"] == [1016.0] and s["unmatched_kept_t"] == [1000.0, 2000.0]
    s = regress.picker_scores([600.0], [585.0])                        # exactly HOLD_TOL apart: matched
    assert s["recall"] == 1.0 and s["precision"] == 1.0
    assert regress.picker_scores([], [])["recall"] is None


def test_haversine():
    assert regress.haversine_km(0, 0, 0, 1) == pytest.approx(111.195, abs=1e-3)
    assert regress.haversine_km(40, -73, 40, -73) == 0.0


ICAO = np.array(["a1", "b2", "c3", "d4", "e5"])


def _work(root, pair_rows=((0, 1), (2, 3)), quiet=(0, 1), order=(1, 0), finalists=(1,)):
    work = root / "walk" / "us" / "R"
    work.mkdir(parents=True)
    ra, rb = np.array([p[0] for p in pair_rows]), np.array([p[1] for p in pair_rows])
    np.savez(work / "pairs.npz", row_a=ra, row_b=rb)
    q = np.array(quiet, int)
    np.savez(work / "pairs_quiet.npz", row_a=ra[q], row_b=rb[q])
    np.savez(work / "coarse.npz", order=np.array(order), pair_score=np.zeros(len(order)))
    cand = [{"hex1": "c3", "hex2": "d4", "lat": 40.0, "lon": -80.0, "rec_start_utc": 1000.0,
             "trace_check": {"consistent": True}},
            {"hex1": "e5", "hex2": "e5", "lat": 0.0, "lon": 0.0, "rec_start_utc": 0.0,
             "trace_check": {"consistent": False}},
            {"hex1": "a1", "hex2": "b2", "lat": 40.01, "lon": -80.0, "rec_start_utc": 1002.0,
             "trace_check": {"consistent": None}}]
    (work / "ranked.json").write_text(json.dumps(cand))
    hold = [cand[0], cand[2]]
    (work / "holdout.json").write_text(json.dumps({"verdict": "located", "finalists": list(finalists),
                                                   "expected_chance_others": 0.2, "best_p_luck": 0.01,
                                                   "candidates": hold}))
    return work


def test_pair_stage(tmp_path):
    work = _work(tmp_path)
    s = regress.pair_stage(work, ICAO, ["a1", "b2"])
    assert s == {"step2": True, "step3": True, "coarse_rank": 2, "n_scored": 2, "fine_rank": 2,
                 "step5_candidate": True, "finalist": True, "order": "as given"}
    s = regress.pair_stage(work, ICAO, ["b2", "a1"])                    # key lists E2's plane first
    assert s["order"] == "reversed" and s["fine_rank"] == 2
    s = regress.pair_stage(work, ICAO, ["a1", "e5"])                    # never paired
    assert s["step2"] is False and s["step3"] is False and s["coarse_rank"] is None and s["finalist"] is False


def test_pair_stage_dropped_by_the_quiet_check(tmp_path):
    s = regress.pair_stage(_work(tmp_path, quiet=(1,), order=(0,)), ICAO, ["a1", "b2"])
    assert s["step2"] is True and s["step3"] is False and s["coarse_rank"] is None


def test_grade_run(tmp_path):
    _work(tmp_path)
    write_recording(tmp_path / "rec", "R")
    man = {"dir": str(tmp_path), "name": "R", "clip": "TS02", "mode": "tau3", "tol_s": 3, "status": "done",
           "verdict": "located", "seconds": 60.0, "reports_ok": True}
    truth = {"lat": 40.0, "lon": -80.0, "rec_start_utc": 1000.5, "pair": ["a1", "b2"],
             "heard": [{"t": 610.0, "type": "C172", "v": 50, "d": 900}, {"t": 2000.0, "type": "PA28"}]}
    m = regress.grade_run(man, truth, ICAO)
    assert m["n_finalists"] == 1 and m["e_others"] == 0.2
    assert m["error_km"] == pytest.approx(regress.haversine_km(40.0, -80.0, 40.01, -80.0))
    assert m["clock_err_s"] == pytest.approx(1.5) and m["located_wrong"] is False
    assert m["top_audio_error_km"] == 0.0
    assert m["picker"]["recall"] == 0.5 and m["picker"]["precision"] == pytest.approx(1 / 3)
    assert m["true_pair"]["finalist"] is True
    assert "lat" not in json.dumps(m) and "a1" not in json.dumps(m)      # no site or aircraft in the metrics
    blind = regress.grade_run(man, None, None)
    assert blind["verdict"] == "located" and "error_km" not in blind and "picker" not in blind


def test_summary_is_redacted(tmp_path):
    _work(tmp_path)
    write_recording(tmp_path / "rec", "R")
    man = {"dir": str(tmp_path), "name": "R", "clip": "TS02", "mode": "tau3", "status": "done", "verdict": "located"}
    m = regress.grade_run(man, {"lat": 40.0, "lon": -80.0, "rec_start_utc": 1000.5, "pair": ["a1", "b2"],
                                "heard": []}, ICAO)
    text = "\n".join(regress.summary_lines([m]))
    assert "TS02" in text and "located" in text and "40.0" not in text and "a1" not in text


def test_list_without_truth_skips_clock_modes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEV_OUT", str(tmp_path / "out"))
    monkeypatch.delenv("DEV_TRUTH", raising=False)
    assert regress.main(["--list", "--clips", "TS02", "--modes", "none,tau3"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert "skipped" not in out[0] and "skipped" in out[1]


def test_main_refuses_dev_out_inside_the_repository(monkeypatch):
    monkeypatch.setenv("DEV_OUT", str(regress.US / "dev-out"))
    with pytest.raises(SystemExit, match="inside the repository"):
        regress.main(["--list"])


# ---- one run, with run.sh stood in for -----------------------------------------------------------------------

def test_run_one_runs_blind_on_a_copy(tmp_path, monkeypatch):
    src = write_recording(tmp_path / "committed", "R")
    (src / "answer_key.json").write_text(json.dumps({"lat": 1.0}))
    monkeypatch.setenv("DEV_TRUTH", str(tmp_path / "truth.json"))
    monkeypatch.setenv("SPEC", "/somewhere/else.spec.npz")
    seen = {}

    def fake_run(cmd, cwd, env, stdout, stderr):
        seen.update(cmd=cmd, env=env)
        rec = regress.Path(env["REC_ROOT"]) / "R"
        seen["cfg"] = json.loads((rec / "config.json").read_text())
        seen["files"] = sorted(p.name for p in rec.iterdir())
        work = regress.Path(env["WALK_DATA"]) / "us" / "R"
        seen["terrain"] = (work / "terrain").resolve()
        (work / "holdout.json").write_text(json.dumps({"verdict": "located", "finalists": [0], "candidates": [
            {"lat": 1.0, "lon": 2.0, "rec_start_utc": 3.0}], "expected_chance_others": 0.1}))
        stdout.write("===== extract\n")
        return regress.subprocess.CompletedProcess(cmd, 1)          # reports failed after step 5: still done

    monkeypatch.setattr(regress.subprocess, "run", fake_run)
    c = {"recording": "R", "audio": "test-suite/clips/TS02.flac", "date": "2024-04-06"}
    dev_out, cache = tmp_path / "out", tmp_path / "out" / "cache"
    man = regress.run_one("TS02", "tau3", c, 3, src, None, 946728000.5, dev_out, tmp_path / "data", cache,
                          "/usr/bin/python3", False)
    env = seen["env"]
    assert "DEV_TRUTH" not in env and "SPEC" not in env
    assert env["ANSWER_KEY"].endswith("no-answer-key.json") and not regress.Path(env["ANSWER_KEY"]).exists()
    assert env["PYTHON"] == "/usr/bin/python3" and env["FLYLOC_DATA"] == str(tmp_path / "data")
    assert seen["cmd"][:3] == ["bash", str(regress.US / "run.sh"), "R"]
    assert seen["cfg"]["clock"] == {"rec_start_utc": 946728000.5, "tol_s": 3.0}
    assert "answer_key.json" not in seen["files"]
    assert seen["terrain"] == (cache / "terrain").resolve()
    assert man["status"] == "done" and man["verdict"] == "located" and man["reports_ok"] is False
    assert json.loads((dev_out / "runs" / "TS02" / "tau3" / "run.json").read_text())["status"] == "done"
    # a finished run is not repeated
    monkeypatch.setattr(regress.subprocess, "run", lambda *a, **k: pytest.fail("ran again"))
    assert regress.run_one("TS02", "tau3", c, 3, src, None, 946728000.5, dev_out, tmp_path / "data", cache,
                           "/usr/bin/python3", False)["status"] == "done"


def test_run_one_skips_and_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(regress.subprocess, "run", lambda *a, **k: pytest.fail("must not run"))
    c = {"recording": None, "pick": "TS04_v31", "audio": "test-suite/clips/TS04.flac", "date": "2024-04-06"}
    man = regress.run_one("TS04", "none", c, None, None, "only 1 usable fly-over(s): the search needs two", None,
                          tmp_path, tmp_path, tmp_path / "cache", "py", False)
    assert man["status"] == "stopped" and "only 1 usable" in man["verdict"]
    src = write_recording(tmp_path / "c", "R")
    man = regress.run_one("TS02", "tau15", {"recording": "R", "audio": "a", "date": "2024-04-06"}, 15, src, None,
                          None, tmp_path, tmp_path, tmp_path / "cache", "py", False)
    assert man["status"] == "skipped"


def test_run_one_failed_step(tmp_path, monkeypatch):
    def fake_run(cmd, cwd, env, stdout, stderr):
        stdout.write("===== extract 10:00:00\n===== pairs 10:01:00\nTraceback ...\n")
        return regress.subprocess.CompletedProcess(cmd, 1)

    monkeypatch.setattr(regress.subprocess, "run", fake_run)
    src = write_recording(tmp_path / "c", "R")
    man = regress.run_one("TS02", "none", {"recording": "R", "audio": "a", "date": "2024-04-06"}, None, src, None,
                          None, tmp_path, tmp_path, tmp_path / "cache", "py", False)
    assert man["status"] == "failed" and man["verdict"] == "failed at pairs (exit 1)"


def test_main_end_to_end_with_run_sh_stood_in(tmp_path, monkeypatch):
    """The whole harness on the committed TS02 pick: prepare and run.sh stood in, grading from a made-up truth."""
    real_run = regress.subprocess.run

    def fake_run(cmd, cwd=None, env=None, stdout=None, stderr=None, **kw):
        if cmd[0] != "bash":                                            # golden.py's git calls
            return real_run(cmd, cwd=cwd, env=env, stdout=stdout, stderr=stderr, **kw)
        work = regress.Path(env["WALK_DATA"]) / "us" / cmd[2]
        cfg = json.loads((regress.Path(env["REC_ROOT"]) / cmd[2] / "config.json").read_text())
        verdict = "located" if "clock" in cfg else "ambiguous: 2 candidates have the same hold-out evidence"
        (work / "holdout.json").write_text(json.dumps({"verdict": verdict, "finalists": [0], "candidates": [
            {"hex1": "a1", "hex2": "b2", "lat": 40.0, "lon": -80.0, "rec_start_utc": 1000.0}],
            "expected_chance_others": 0.25}))
        (regress.Path(env["WALK_DATA"]) / f"{cmd[2]}.holdout.log").write_text(f"VERDICT: {verdict}\n")
        return regress.subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(regress, "prepare_clip", lambda *a: (True, tmp_path / "prep.log"))
    monkeypatch.setattr(regress.subprocess, "run", fake_run)
    monkeypatch.setattr(regress, "region_icao", lambda data, date: ICAO)
    truth = tmp_path / "truth.json"
    truth.write_text(json.dumps({"TS02": {"lat": 40.0, "lon": -80.1, "rec_start_utc": 1001.0, "pair": ["a1", "b2"],
                                          "heard": [{"t": 1965.0, "type": "x", "v": 1, "d": 1}]}}))
    monkeypatch.setenv("DEV_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("DEV_TRUTH", str(truth))
    monkeypatch.setenv("WALK_DATA", str(tmp_path / "data"))
    assert regress.main(["--clips", "TS02", "--modes", "none,tau3"]) == 0
    out = tmp_path / "out"
    m = json.loads((out / "metrics.json").read_text())
    assert m["graded"] and [r["mode"] for r in m["runs"]] == ["none", "tau3"]
    assert m["runs"][1]["verdict"] == "located" and m["runs"][1]["error_km"] == pytest.approx(8.5, abs=0.1)
    assert m["runs"][1]["clock_err_s"] == -1.0 and m["runs"][1]["picker"]["recall"] == 1.0
    g = json.loads((out / "golden.json").read_text())
    assert sorted(g["runs"]) == ["TS02/none", "TS02/tau3"]
    assert g["runs"]["TS02/tau3"]["verdict"] == "VERDICT: located"
    s = (out / "summary.txt").read_text()
    assert "TS02" in s and "a1" not in s and "-80" not in s
