"""dev/golden.py: content hashes that ignore how and where a file was written, and see any change of a value."""
import json

import golden
import numpy as np


def _arrays():
    return {"lat": np.array([40.1, 40.2]), "row_a": np.array([3, 7], np.int64), "first": np.array(["", "N1 C172"])}


def test_npz_written_twice_hashes_the_same(tmp_path):
    a, b = tmp_path / "a.npz", tmp_path / "b.npz"
    np.savez(a, **_arrays())
    np.savez_compressed(b, **dict(reversed(list(_arrays().items()))))    # other member order, compressed
    assert a.read_bytes() != b.read_bytes()
    ha, hb = golden.canon_npz(a), golden.canon_npz(b)
    assert ha == hb and sorted(ha["arrays"]) == ["first", "lat", "row_a"]


def test_npz_sees_a_value_a_dtype_and_a_shape(tmp_path):
    base = tmp_path / "base.npz"
    np.savez(base, **_arrays())
    h0 = golden.canon_npz(base)
    for i, change in enumerate([{"lat": np.array([40.1, 40.2000001])}, {"row_a": np.array([3, 7], np.int32)},
                                {"lat": np.array([[40.1, 40.2]])}]):
        p = tmp_path / f"c{i}.npz"
        np.savez(p, **dict(_arrays(), **change))
        h = golden.canon_npz(p)
        assert h["sha256"] != h0["sha256"]
        assert [k for k in h["arrays"] if h["arrays"][k] != h0["arrays"][k]] == list(change)


def test_json_order_and_layout_do_not_count(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps({"verdict": "located", "finalists": [0], "x": 1.5}, indent=1))
    b.write_text(json.dumps({"x": 1.5, "finalists": [0], "verdict": "located"}))
    assert golden.canon_json(a) == golden.canon_json(b)
    b.write_text(json.dumps({"x": 1.5000000001, "finalists": [0], "verdict": "located"}))
    assert golden.canon_json(a) != golden.canon_json(b)


def test_json_paths_into_the_run_are_stripped():
    t1 = json.dumps({"name": "TS02_v31ks", "spec": "work/TS02_v31ks.spec.npz", "log": "/out/a/runs/x.log",
                     "rec": "/home/u/repo/walkthrough/oyster_bay/us/recordings/TS02_v31ks", "sub": "TS02_v31ks/S2",
                     "win": "C:\\data\\x.npz", "msg": "wrote /out/a/runs/x.log", "note": "picked TS02_v31ks"})
    t2 = json.dumps({"name": "TS02_v31ks", "spec": "work/TS02_v31ks.spec.npz", "log": "/elsewhere/b/runs/x.log",
                     "rec": "/tmp/dev/runs/TS02/none/rec/TS02_v31ks", "sub": "TS02_v31ks/S2",
                     "win": "D:/other/x.npz", "msg": "wrote /elsewhere/b/runs/x.log", "note": "picked TS02_v31ks"})
    c1 = golden.canon_json_text(t1, ("/out/a",))
    c2 = golden.canon_json_text(t2, ("/elsewhere/b",))
    assert c1 == c2
    d = json.loads(c1)
    assert d["name"] == "TS02_v31ks" and d["note"] == "picked TS02_v31ks"         # not paths: kept
    assert d["spec"] == "work/TS02_v31ks.spec.npz" and d["sub"] == "TS02_v31ks/S2"  # relative paths are values
    assert d["log"] == d["rec"] == d["win"] == d["msg"] == "<path>"


def test_relative_paths_are_compared():
    a = golden.canon_json_text(json.dumps({"spec": "work/R.spec.npz", "name": "R/S2"}))
    assert a != golden.canon_json_text(json.dumps({"spec": "work/R2.spec.npz", "name": "R/S2"}))
    assert a != golden.canon_json_text(json.dumps({"spec": "work/R.spec.npz", "name": "R/S3"}))


def test_only_the_pickers_files_of_a_recording_are_hashed(tmp_path):
    rec = tmp_path / "R"
    (rec / "S2").mkdir(parents=True)
    (rec / "results").mkdir()
    for f in ("config.json", "E1.json", "E1.csv", "H1.json", "H1.csv", "answer_key.json", "notes.json",
              "S2/config.json", "results/holdout.json"):
        (rec / f).write_text("{}")
    assert [p.relative_to(rec).as_posix() for p in golden.rec_files(rec)] == \
        ["E1.csv", "E1.json", "H1.csv", "H1.json", "S2/config.json", "config.json"]


def test_npz_handles_are_closed(tmp_path):
    p = tmp_path / "a.npz"
    np.savez(p, x=np.arange(3))
    golden.canon_npz(p)
    p.unlink()                                                # would fail on Windows with a handle still open
    p2 = tmp_path / "o.npz"
    np.savez(p2, x=np.array([{"a": 1}], dtype=object))       # the allow_pickle path
    assert golden.canon_npz(p2)["arrays"]["x"]


def _run(root, verdict="VERDICT: located", lat=40.0):
    work, rec = root / "walk" / "us" / "R", root / "rec" / "R"
    (work / "terrain").mkdir(parents=True)
    rec.mkdir(parents=True)
    np.savez(work / "pairs.npz", lat=np.array([lat]))
    (work / "holdout.json").write_text(json.dumps({"verdict": verdict[9:], "finalists": [0]}))
    (work / "terrain" / "9_1_2.png").write_bytes(b"tile")                  # not hashed
    (rec / "config.json").write_text(json.dumps({"name": "R", "spec": "work/R.spec.npz"}))
    (rec / "E1.csv").write_text("t,f\n1,2\n")
    log = root / "walk" / "R.holdout.log"
    log.write_text(f"timing 12 s\n{verdict}\n  finalist (#1 ...)\nother\n")
    return golden.run_hashes("R", work, rec, log, roots=(root,))


def test_run_hashes_and_compare(tmp_path):
    a = _run(tmp_path / "a")
    b = _run(tmp_path / "b")
    assert sorted(a["files"]) == ["rec/E1.csv", "rec/config.json", "work/holdout.json", "work/pairs.npz"]
    assert a["verdict"] == "VERDICT: located"
    assert golden.compare({"runs": {"x": a}}, {"runs": {"x": b}}) == []
    c = _run(tmp_path / "c", verdict="VERDICT: ambiguous: 2 candidates", lat=41.0)
    diffs = golden.compare({"runs": {"x": a}}, {"runs": {"x": c}})
    assert any("verdict" in d for d in diffs)
    assert any("work/pairs.npz differs (arrays lat)" in d for d in diffs)
    assert any("work/holdout.json differs" in d for d in diffs)
    assert golden.compare({"runs": {"x": a}}, {"runs": {}}) == ["x: only in A"]


def test_main_compare_exit_codes(tmp_path):
    a = _run(tmp_path / "a")
    pa, pb = tmp_path / "a.json", tmp_path / "b.json"
    pa.write_text(json.dumps({"env": {"PYTHONHASHSEED": "1"}, "runs": {"x": a}}))
    pb.write_text(json.dumps({"env": {"PYTHONHASHSEED": "2"}, "runs": {"x": a}}))
    assert golden.main(["compare", str(pa), str(pb)]) == 0
    a2 = dict(a, verdict="VERDICT: not located")
    pb.write_text(json.dumps({"env": {}, "runs": {"x": a2}}))
    assert golden.main(["compare", str(pa), str(pb)]) == 1


def test_environment_records_versions_and_inputs(tmp_path):
    audio = tmp_path / "a.flac"
    audio.write_bytes(b"audio")
    env = golden.environment(None, [], [audio], [], None)
    assert env["versions"]["numpy"] == np.__version__
    assert "PYTHONHASHSEED" in env["env"]
    assert env["inputs"]["audio:a.flac"]["sha256"] == golden.sha256_file(audio)


def test_terrain_record_is_the_tiles_read(tmp_path):
    """Review fix: a re-run over an old WORK reads its WORK/terrain tiles first and the shared folder (which
    common.Terrain always creates) for the rest, so the record hashes both, the WORK copy winning, as
    common.Terrain.path reads them. One folder alone hashes as before."""
    walk = tmp_path / "walk"
    old, shared = walk / "us" / "R" / "terrain", walk / "terrain"
    old.mkdir(parents=True)
    (old / "9_1_2.png").write_bytes(b"old tile")
    assert golden._terrain(walk, "R") == [old]
    alone = golden.environment(None, [], [], [], golden._terrain(walk, "R"))["inputs"]["terrain_cache"]
    assert alone == golden.environment(None, [], [], [], old)["inputs"]["terrain_cache"] and alone["tiles"] == 1
    shared.mkdir()                                            # empty: what Terrain() makes on a re-run
    assert golden._terrain(walk, "R") == [old, shared]
    assert golden.environment(None, [], [], [], golden._terrain(walk, "R"))["inputs"]["terrain_cache"] == alone
    (shared / "9_1_2.png").write_bytes(b"other copy")          # not read: the WORK copy is
    (shared / "9_1_3.png").write_bytes(b"new tile")
    both = golden.environment(None, [], [], [], golden._terrain(walk, "R"))["inputs"]["terrain_cache"]
    assert both["tiles"] == 2
    merged = tmp_path / "merged"
    merged.mkdir()
    (merged / "9_1_2.png").write_bytes(b"old tile")
    (merged / "9_1_3.png").write_bytes(b"new tile")
    assert both == golden.environment(None, [], [], [], merged)["inputs"]["terrain_cache"]
    assert golden._terrain(tmp_path / "none", "R") == []
    assert "terrain_cache" not in golden.environment(None, [], [], [], [])["inputs"]


def test_record_dev_out(tmp_path):
    for out in ("a", "b"):                                   # the same run in two DEV_OUTs
        rd = tmp_path / out / "runs" / "TS02" / "none"
        _run(rd)
        audio = tmp_path / "x.flac"
        audio.write_bytes(b"audio")
        man = {"clip": "TS02", "mode": "none", "name": "R", "date": "2024-04-06", "audio": str(audio),
               "data": str(tmp_path / "data"), "cache": str(tmp_path / "cache"), "status": "done", "spec": None}
        (rd / "run.json").write_text(json.dumps(man))
        skipped = tmp_path / out / "runs" / "TS02" / "tau3"
        skipped.mkdir(parents=True)
        (skipped / "run.json").write_text(json.dumps(dict(man, mode="tau3", status="skipped")))
    a, b = golden.record_dev_out(tmp_path / "a"), golden.record_dev_out(tmp_path / "b")
    assert list(a["runs"]) == ["TS02/none"] and golden.compare(a, b) == []
    ins = a["env"]["inputs"]
    assert ins["type_table"]["missing"] and ins["region_2024-04-06"]["missing"]
    assert ins["audio:x.flac"]["sha256"] == golden.sha256_file(tmp_path / "x.flac")
