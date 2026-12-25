"""Tests of run_blind.py: sizing, settings precedence, clip ranges, answers, and a batch on stand-in runs.

No audio, ADS-B data or uv needed: the batch test runs a small shell script in place of ./locate.
"""
import argparse
import hashlib
import itertools
import json
import os
import re
import stat
import sys
import textwrap
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_blind as rb

SUITE = {f"TS{i:02d}": {"clip": f"TS{i:02d}", "file": f"clips/TS{i:02d}.flac", "date_utc": "2024-04-06",
                        "sha256": "0" * 64} for i in range(1, 21)}
NOW = rb.pipeline_tag("v4")                            # the version that is there: run names end in it


def ns(**kw):
    base = {k[1]: None for k in rb.KEYS.values()}
    base["clips"] = []
    base.update(kw)
    return argparse.Namespace(**base)


# ------------------------------------------------------------------------------------------------------ sizing

def test_size_big_machine_is_limited_by_cores():
    j, t, notes = rb.size(10, cores=16, mem_gb=128)
    assert (j, t) == (7, 2)                       # 15 usable cores // 2 min threads = 7 jobs; 15 // 7 = 2 threads
    assert any("limited by cores" in n for n in notes)


def test_size_memory_limits_jobs():
    j, t, notes = rb.size(10, cores=16, mem_gb=32)   # 32 - 3.2 reserved = 28.8 GB // 8 = 3 jobs
    assert (j, t) == (3, 5)
    assert any("limited by memory" in n for n in notes)


def test_size_few_clips_get_more_threads():
    j, t, _ = rb.size(2, cores=24, mem_gb=128)
    assert (j, t) == (2, 11)


def test_size_small_machine_runs_one_at_a_time():
    assert rb.size(10, cores=4, mem_gb=15)[:2] == (1, 4)


def test_size_explicit_jobs_and_threads_win_and_warn():
    j, t, notes = rb.size(10, cores=8, mem_gb=16, jobs=6, threads=4)
    assert (j, t) == (6, 4)
    assert any(n.startswith("warning:") for n in notes)      # 6 x 8 GB over a 14 GB budget
    assert any("threads on" in n for n in notes)             # 24 threads on 7 usable cores


def test_size_threads_given_derives_jobs():
    j, t, _ = rb.size(10, cores=33, mem_gb=256, threads=8)
    assert (j, t) == (4, 8)


def test_size_reserves_and_memory_per_clip_are_settings():
    j, t, _ = rb.size(10, cores=10, mem_gb=64, reserve_cores=0, reserve_mem_gb=0, mem_per_clip_gb=4, min_threads=1)
    assert (j, t) == (10, 1)


def test_size_never_more_jobs_than_clips():
    assert rb.size(1, cores=64, mem_gb=512, jobs=8)[0] == 1


# ---------------------------------------------------------------------------------------------------- settings

def test_precedence_flag_env_config_default():
    cfg = {"jobs": 3, "threads": 5, "mem_per_clip_gb": 4, "clips": ["TS11", "TS12"]}
    env = {"BLIND_THREADS": "6", "BLIND_CORES": "12"}
    s, src = rb.resolve(ns(jobs=2), cfg, env=env, cfg_name="cfg.toml")
    assert (s["jobs"], src["jobs"]) == (2, "flag")
    assert (s["threads"], src["threads"]) == (6, "env BLIND_THREADS")
    assert (s["cores"], src["cores"]) == (12, "env BLIND_CORES")
    assert (s["mem_per_clip_gb"], src["mem_per_clip_gb"]) == (4.0, "cfg.toml")
    assert s["clips"] == "TS11,TS12"
    assert s["mem_gb"] is None and src["mem_gb"] is None


def test_step4_workers_counts_as_threads_last():
    s, src = rb.resolve(ns(engine="v3.3"), {}, env={"STEP4_WORKERS": "3"})
    assert (s["threads"], src["threads"]) == (3, "env STEP4_WORKERS")
    assert rb.resolve(ns(), {}, env={"STEP4_WORKERS": "3"})[0]["threads"] is None              # v3.3's own setting
    s, _ = rb.resolve(ns(), {"threads": 9}, env={"STEP4_WORKERS": "3"})
    assert s["threads"] == 9


def test_booleans_and_bad_values():
    s, _ = rb.resolve(ns(), {"caffeinate": "no", "warmup": True}, env={"BLIND_ALLOW_KNOWN_HISTORY": "yes"})
    assert s["caffeinate"] is False and s["warmup"] is True and s["allow_known_history"] is True
    with pytest.raises(ValueError):
        rb.resolve(ns(), {}, env={"BLIND_JOBS": "many"})
    with pytest.raises(ValueError):
        rb.resolve(ns(), {"jobs": -1}, env={})
    with pytest.raises(ValueError):
        rb.resolve(ns(), {"warmup": "maybe"}, env={})


def test_config_files_toml_json_and_lookup(tmp_path):
    toml = tmp_path / "blind.toml"
    toml.write_text('[blind]\njobs = 4\nclips = "TS11-TS13"\n')
    assert rb.read_config(toml) == {"jobs": 4, "clips": "TS11-TS13"}
    js = tmp_path / "b.json"
    js.write_text(json.dumps({"threads": 2}))
    assert rb.read_config(js) == {"threads": 2}
    bad = tmp_path / "bad.toml"
    bad.write_text("jobz = 4\n")
    with pytest.raises(ValueError, match="unknown setting"):
        rb.read_config(bad)
    assert rb.config_path(str(js), env={}) == js
    assert rb.config_path(None, env={"BLIND_CONFIG": str(toml)}) == toml
    with pytest.raises(FileNotFoundError):
        rb.config_path(str(tmp_path / "missing.toml"), env={})
    user = tmp_path / "xdg" / "flyover" / "blind.toml"
    user.parent.mkdir(parents=True)
    user.write_text("jobs = 1\n")
    local = rb.SUITE / "blind.local.toml"
    if not local.exists():                                   # the repo-local file comes first; skip if one exists
        assert rb.config_path(None, env={"XDG_CONFIG_HOME": str(tmp_path / "xdg")}) == user


def test_example_config_parses():
    cfg = rb.read_config(rb.TOOLS / "blind.example.toml")
    assert set(cfg) <= set(rb.KEYS)


def test_expand_clips():
    assert rb.expand_clips("TS11-TS13", SUITE) == ["TS11", "TS12", "TS13"]
    assert rb.expand_clips("ts14, TS11 TS12-TS12", SUITE) == ["TS14", "TS11", "TS12"]
    with pytest.raises(ValueError):
        rb.expand_clips("TS21", SUITE)
    with pytest.raises(ValueError):
        rb.expand_clips("TS13-TS11", SUITE)


def test_expand_clips_takes_a_set_by_name():
    suite = {**SUITE, "TS21": {"set": "development"}, "TS22": {"set": "sealed"}, "TS23": {"set": "sealed"}}
    assert rb.expand_clips("sealed", suite) == ["TS22", "TS23"]
    assert rb.expand_clips("TS20, Sealed TS22", suite) == ["TS20", "TS22", "TS23"]


def test_jobs_are_grouped_by_date():
    jobs = [rb.Job(c, {"date_utc": d}, c, [], None) for c, d in (("A", "d1"), ("B", "d2"), ("C", "d1"))]
    assert [[j.cid for j in day] for day in rb.by_date(jobs)] == [["A", "C"], ["B"]]


def test_forbidden_environment_is_refused():
    with pytest.raises(SystemExit):
        rb.check_env({"QUIET_WORKERS": "4"})
    with pytest.raises(SystemExit):
        rb.check_env({"ANSWER_KEY_FILE": "/k.json"})
    rb.check_env({"STEP4_WORKERS": "4", "PATH": "/bin"})


def test_a_clip_is_checked(tmp_path):
    (tmp_path / "clips").mkdir()
    (tmp_path / "clips" / "TS11.flac").write_text("version https://git-lfs.github.com/spec/v1\noid sha256:00\n")
    (tmp_path / "clips" / "TS13.flac").write_bytes(b"sound")
    assert "Git LFS pointer" in rb.check_clip(SUITE["TS11"], tmp_path)
    assert "missing" in rb.check_clip(SUITE["TS12"], tmp_path)
    assert "does not match" in rb.check_clip(SUITE["TS13"], tmp_path)
    assert rb.check_clip(dict(SUITE["TS13"], sha256=hashlib.sha256(b"sound").hexdigest()), tmp_path) is None


def test_another_suite(tmp_path, monkeypatch, capsys):
    """A folder with its own clips.json: all of its clips by default, from there, and with a batch folder of its own."""
    clean_env(monkeypatch)
    suite = tmp_path / "more clips"
    suite.mkdir()
    clips = [{"clip": c, "file": f"clips/{c}.flac", "date_utc": d, "sha256": "0" * 64}
             for c, d in (("TS901", "2024-04-06"), ("TS902", "2024-04-08"))]
    (suite / "clips.json").write_text(json.dumps({"clips": clips}))
    how = ["--suite", str(suite), "--data", str(tmp_path / "data"), "--dry-run"]
    assert rb.main(how) == 0
    out = capsys.readouterr().out
    assert "2 clip(s) TS901, TS902;" in out and f"{suite}/clips/TS902.flac 2024-04-08 --name TS902_{NOW}" in out
    assert rb.main(["TS902", *how]) == 0 and "1 clip(s) TS902;" in capsys.readouterr().out
    monkeypatch.setattr(rb.shutil, "which", lambda t: f"/bin/{t}")
    monkeypatch.setattr(rb.subprocess, "run", lambda *a, **k: argparse.Namespace(returncode=0, stdout="ok", stderr=""))
    with pytest.raises(SystemExit):
        rb.main(how[:-1])                                              # its clips aren't there
    assert "TS901.flac is missing" in capsys.readouterr().err
    assert [p.name for p in (tmp_path / "data").iterdir()] == [f"blind_{NOW}_more-clips"]
    (suite / "sealed").mkdir()
    (suite / "sealed" / "answer_key.json").write_text("{}")
    with pytest.raises(SystemExit):
        rb.main(how)
    assert "answer key" in capsys.readouterr().err


def test_pipeline_tag():
    assert rb.pipeline_tag("v3.3") == "v33"
    assert re.fullmatch(r"v4\d*", rb.pipeline_tag("v4"))


# ----------------------------------------------------------------------------------------------------- answers

def write_run(data, name, holdout=None, ranked=None, verdict=None):
    w = data / "us" / name
    w.mkdir(parents=True, exist_ok=True)
    if holdout is not None:
        (w / "holdout.json").write_text(json.dumps(holdout))
    if ranked is not None:
        (w / "ranked.json").write_text(json.dumps(ranked))
    if verdict:
        (data / f"{name}.holdout.log").write_text(f"...\nVERDICT: {verdict}\n  finalist ...\n")


def test_answer_of_a_flyby_run(tmp_path):
    w = tmp_path / "results" / "a"
    w.mkdir(parents=True)
    out = {"outcome": "located", "reason": "3 fly-overs fit", "seconds": {"Listening": 10.4, "Searching": 60.0},
           "guess": {"lat": 1.0, "lon": 2.0, "start_utc": "2024-04-06 16:01:40"}}
    (w / "outcome.json").write_text(json.dumps(out))
    assert rb.answer(tmp_path, "a") == (1.0, 2.0, "2024-04-06T16:01:40Z", "located: 3 fly-overs fit", "best place")
    (w / "outcome.json").write_text(json.dumps(dict(out, outcome="not located", reason="no plane", guess=None)))
    assert rb.answer(tmp_path, "a") == (None, None, None, "not located: no plane", "best place")


def test_only_answers_of_this_commit_count(tmp_path):
    """A batch that goes on keeps what it has; after a new commit everything is run, and nothing old is left to find."""
    def write(name, text):
        (tmp_path / "results" / name).mkdir(parents=True, exist_ok=True)
        (tmp_path / "results" / name / "outcome.json").write_text(text)

    out = json.dumps({"outcome": "located", "reason": "", "guess": None, "seconds": {"lines": 10.4, "search": 60.0}})
    jobs = [rb.Job(c, {"date_utc": "2024-04-08"}, c, [], tmp_path / c) for c in ("a", "b", "c")]
    write("a", out)
    write("b", "")                                                     # the disk was full
    (tmp_path / "plan.json").write_text(json.dumps({"commit": "new"}))
    assert [j.cid for j in rb.finished(jobs, tmp_path, tmp_path, "new")] == ["a"] and jobs[0].t1 == 70
    assert rb.outcome(tmp_path, "b") is None and not (tmp_path / "results" / "b" / "outcome.json").exists()
    assert rb.finished(jobs, tmp_path, tmp_path, "newer") == [] and rb.answer(tmp_path, "a")[3] is None


def test_answer_takes_the_first_finalist(tmp_path):
    cands = [{"lat": 1, "lon": 2, "rec_start_utc": 1712419200.4, "search": 0},
             {"lat": 3, "lon": 4, "rec_start_utc": 1712419300, "search": 1}]
    write_run(tmp_path, "a", holdout={"verdict": "located", "finalists": [1], "candidates": cands})
    assert rb.answer(tmp_path, "a") == (3, 4, "2024-04-06T16:01:40Z", "located", "step 5 finalist")


def test_answer_without_finalist_and_without_holdout(tmp_path):
    cands = [{"lat": 5, "lon": 6, "rec_start_utc": 1712419200, "search": 1},
             {"lat": 7, "lon": 8, "rec_start_utc": 1712419200, "search": 0}]
    write_run(tmp_path, "b", holdout={"verdict": "not located: x", "finalists": [], "candidates": cands})
    assert rb.answer(tmp_path, "b")[:2] == (7, 8)
    write_run(tmp_path, "c", ranked=[{"lat": 9, "lon": 10, "rec_start_utc": 1712419200}],
              verdict="not located: no candidate confirms a hold-out")
    lat, lon, _, verdict, source = rb.answer(tmp_path, "c")
    assert (lat, lon, source) == (9, 10, "step 4 best (no holdout.json)")
    assert verdict.startswith("not located")
    assert rb.answer(tmp_path, "nothing") == (None, None, None, None, None)


# ------------------------------------------------------------------------------------------------------- batch

def stand_in(tmp_path, fail_before_extract=()):
    """A script in place of ./locate: after a moment it writes NAME.extract.log, then step 5's files."""
    script = tmp_path / "fake_locate.sh"
    fails = " ".join(fail_before_extract)
    script.write_text(textwrap.dedent(f"""\
        #!/bin/bash
        name=$1; data=$2
        echo "started $name $(date +%s.%N)" >> "$data/starts.txt"
        for f in {fails}; do [ "$name" = "$f" ] && {{ echo "picker failed"; exit 1; }}; done
        sleep 0.3
        echo "cached US positions in x (0 s)" > "$data/$name.extract.log"
        sleep 0.5
        mkdir -p "$data/us/$name"
        echo '{{"verdict": "located", "finalists": [0],' \\
             '"candidates": [{{"lat": 1.5, "lon": 2.5, "rec_start_utc": 0}}]}}' > "$data/us/$name/holdout.json"
        echo "VERDICT: located" > "$data/$name.holdout.log"
        echo "STEP4_WORKERS=$STEP4_WORKERS FROZEN=$FROZEN"
        """))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def make_jobs(tmp_path, script, names):
    return [rb.Job(n, SUITE["TS11"], n, ["bash", str(script), n, str(tmp_path)], tmp_path / f"{n}.locate.log")
            for n in names]


def test_batch_warms_up_then_fans_out(tmp_path):
    script = stand_in(tmp_path)
    jobs = make_jobs(tmp_path, script, ["A", "B", "C", "D"])
    env = dict(os.environ, STEP4_WORKERS="3", FROZEN="1")
    done, left = rb.run_batch(jobs, 3, env, tmp_path, warmup=True, poll_s=0.05)
    assert sorted(j.cid for j in done) == ["A", "B", "C", "D"] and left == []
    assert all(j.code == 0 for j in done)
    starts = {ln.split()[1]: float(ln.split()[2]) for ln in (tmp_path / "starts.txt").read_text().splitlines()}
    warm_at = (tmp_path / "A.extract.log").stat().st_mtime
    assert all(starts[n] >= warm_at - 0.05 for n in "BCD")          # the rest start only once A has warmed up
    assert "STEP4_WORKERS=3 FROZEN=1" in (tmp_path / "B.locate.log").read_text()
    assert rb.answer(tmp_path, "C")[:2] == (1.5, 2.5)


def test_batch_moves_warmup_on_when_the_first_run_fails_early(tmp_path):
    script = stand_in(tmp_path, fail_before_extract=("A",))
    jobs = make_jobs(tmp_path, script, ["A", "B", "C"])
    done, _ = rb.run_batch(jobs, 2, dict(os.environ), tmp_path, warmup=True, poll_s=0.05)
    codes = {j.cid: j.code for j in done}
    assert codes == {"A": 1, "B": 0, "C": 0}
    starts = [ln.split()[1] for ln in (tmp_path / "starts.txt").read_text().splitlines()]
    assert starts == ["A", "B", "C"]


def test_batch_without_warmup_respects_jobs(tmp_path):
    script = stand_in(tmp_path)
    jobs = make_jobs(tmp_path, script, ["A", "B", "C", "D", "E"])
    done, _ = rb.run_batch(jobs, 5, dict(os.environ), tmp_path, warmup=False, poll_s=0.05)
    assert len(done) == 5
    t = sorted(float(ln.split()[2]) for ln in (tmp_path / "starts.txt").read_text().splitlines())
    assert t[-1] - t[0] < 0.5                                         # all five at once


def start_times(tmp_path):
    return sorted(float(ln.split()[2]) for ln in (tmp_path / "starts.txt").read_text().splitlines())


def test_batch_stops_after_two_warmup_failures(tmp_path):
    script = stand_in(tmp_path, fail_before_extract=("A", "B", "C", "D"))
    jobs = make_jobs(tmp_path, script, ["A", "B", "C", "D"])
    done, left = rb.run_batch(jobs, 4, dict(os.environ), tmp_path, warmup=True, poll_s=0.05)
    assert [j.cid for j in done] == ["A", "B"] and [j.cid for j in left] == ["C", "D"]


def test_batch_goes_on_when_no_plane_is_heard(tmp_path):
    """Such a run ends well before it needs the day's flights: nothing is broken."""
    script = tmp_path / "silent.sh"
    script.write_text("exit 0\n")
    done, left = rb.run_batch(make_jobs(tmp_path, script, ["a", "b", "c", "d"]), 2, dict(os.environ), tmp_path,
                              poll_s=0.05)
    assert [j.code for j in done] == [0] * 4 and not left


def test_batch_jobs_file_changes_the_limit(tmp_path):
    script = stand_in(tmp_path)
    jobs = make_jobs(tmp_path, script, ["A", "B", "C"])
    jf = tmp_path / "jobs"
    jf.write_text("3\n")
    done, _ = rb.run_batch(jobs, 1, dict(os.environ), tmp_path, warmup=False, poll_s=0.05, jobs_file=jf)
    assert len(done) == 3
    t = start_times(tmp_path)
    assert t[-1] - t[0] < 0.5                                          # the file's 3, not the argument's 1


def test_batch_waits_for_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(rb, "free_mem_gb", lambda: 1.0)
    script = stand_in(tmp_path)
    jobs = make_jobs(tmp_path, script, ["A", "B", "C"])
    done, _ = rb.run_batch(jobs, 3, dict(os.environ), tmp_path, warmup=False, poll_s=0.05, mem_per_clip_gb=7)
    assert len(done) == 3
    t = start_times(tmp_path)
    assert all(b - a >= 0.7 for a, b in itertools.pairwise(t))              # one at a time: never 7 GB free


@pytest.mark.skipif(os.name == "nt", reason="ps")
def test_batch_measures_each_clips_process_group(tmp_path):
    script = stand_in(tmp_path)
    jobs = make_jobs(tmp_path, script, ["A"])
    done, _ = rb.run_batch(jobs, 1, dict(os.environ), tmp_path, warmup=False, poll_s=0.05)
    assert done[0].tree_gb > 0


def test_core_kinds_by_their_names(monkeypatch):
    vals = {"hw.perflevel0.physicalcpu": "6", "hw.perflevel0.name": "Super",
            "hw.perflevel1.physicalcpu": "12", "hw.perflevel1.name": "Performance"}
    monkeypatch.setattr(rb, "_sysctl", vals.get)
    monkeypatch.setattr(rb.sys, "platform", "darwin")
    assert rb.detect_cores()[1] == "6 Super + 12 Performance cores"


def test_free_memory_from_vm_stat(monkeypatch):
    out = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:      65536.\n"
           "Pages active:     900000.\nPages inactive:   131072.\nPages speculative: 65536.\n")
    monkeypatch.setattr(rb.sys, "platform", "darwin")
    monkeypatch.setattr(rb.subprocess, "run", lambda *a, **k: argparse.Namespace(stdout=out))
    assert rb.free_mem_gb() == pytest.approx(4.0)                 # (65536 + 131072 + 65536) x 16 KiB


def test_missing_tools_stop_before_anything_runs(monkeypatch, tmp_path, capsys):
    clean_env(monkeypatch)
    real = rb.shutil.which
    monkeypatch.setattr(rb.shutil, "which", lambda t: None if t == "aria2c" else real(t))
    monkeypatch.setattr(rb.subprocess, "run", lambda *a, **k: pytest.fail("ran something"))
    monkeypatch.setattr(rb, "detect_cores", lambda: (8, ""))
    monkeypatch.setattr(rb, "detect_mem_gb", lambda: (32.0, "total"))
    with pytest.raises(SystemExit):
        rb.main(["TS11", "--data", str(tmp_path)])
    assert "aria2c" in capsys.readouterr().err


def clean_env(monkeypatch):
    for k in list(os.environ):
        if k in rb.FORBIDDEN or k.startswith(("BLIND_", *rb.FORBIDDEN_PREFIXES)):
            monkeypatch.delenv(k)


def test_share_scales_the_detected_machine(capsys, monkeypatch):
    clean_env(monkeypatch)
    monkeypatch.setattr(rb, "detect_cores", lambda: (16, ""))
    monkeypatch.setattr(rb, "detect_mem_gb", lambda: (64.0, "total"))
    assert rb.main(["TS11-TS20", "--share", "0.5", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "7 usable cores (8 - 1 reserved), 28.8 GB budget (32.0 - 3.2 reserved)" in out
    assert "engine v4, 3 at once, 2 cores each" in out
    with pytest.raises(SystemExit):
        rb.main(["--share", "1.5", "--dry-run"])


def test_dry_run_prints_plan(capsys, monkeypatch):
    clean_env(monkeypatch)
    assert rb.main(["TS11-TS12", "--cores", "8", "--mem-gb", "32", "--dry-run", "--data", "/tmp/fd"]) == 0
    out = capsys.readouterr().out
    assert "2 clip(s) TS11, TS12; engine v4, 2 at once, 3 cores each" in out
    assert f"--name TS11_{NOW} --data /tmp/fd --cores 3 --no-hum" in out
    assert rb.main(["TS11", "--engine", "v3.3", "--dry-run", "--data", "/tmp/fd"]) == 0
    assert "--name TS11_v33 --data /tmp/fd --engine v3.3" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        rb.main(["TS11", "--engine", "v2", "--dry-run"])


def test_a_run_past_the_limit_has_a_verdict_and_no_location(tmp_path):
    """v3.3 (limit.py): a run that ended before step 5 has no answer, whatever its finished steps left."""
    w = tmp_path / "us" / "TS11_v33"
    w.mkdir(parents=True)
    (w / "stopped.json").write_text(json.dumps({"verdict": "not located: too many flights to search (x)"}))
    (w / "ranked.json").write_text(json.dumps([{"lat": 1.0, "lon": 2.0, "rec_start_utc": 0}]))
    assert rb.answer(tmp_path, "TS11_v33") == (None, None, None, "not located: too many flights to search (x)", None)
