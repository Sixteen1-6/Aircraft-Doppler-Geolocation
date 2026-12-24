"""Grading: the small statistics (hand arithmetic) and the grading of runs built from the frozen real tables."""
from __future__ import annotations

import dataclasses
import json
import math
import shutil
import time

import numpy as np
import pytest
from conftest import DATA, OYSTER_BAY, OYSTER_BAY_DATE

from birdloc import cli, grade, identify, pipeline, report, score
from birdloc.config import DEFAULT

# ---------------------------------------------------------------------------------------------------------------
# arithmetic


def test_binomial_flags():
    assert grade.binom_cdf(6, 10, 0.9) == pytest.approx(0.0128, abs=1e-4)
    assert grade.binom_cdf(7, 10, 0.9) == pytest.approx(0.0702, abs=1e-4)
    assert grade.binom_cdf(15, 20, 0.9) == pytest.approx(0.0432, abs=1e-4)
    assert grade.binom_cdf(10, 10, 0.3) == 1.0 and grade.binom_cdf(-1, 10, 0.3) == 0.0
    assert "over-confident" in grade.calibration_verdict(5, 6, 10)["verdict"]
    assert grade.calibration_verdict(5, 7, 10)["verdict"] == "not shown to be miscalibrated (n = 10)"
    # 9 of 10 inside the 50 % regions: P(Bin(10, 0.5) >= 9) = 11 / 1024
    wide = grade.calibration_verdict(9, 10, 10)
    assert wide["verdict"] == "too wide" and wide["p_too_wide"] == pytest.approx(11 / 1024)
    assert "calibrated (" not in grade.calibration_verdict(5, 9, 10)["verdict"].replace("miscalibrated", "")


def test_clopper_pearson():
    lo, hi = grade.clopper_pearson(0, 10)
    assert lo == 0.0 and hi == pytest.approx(1 - 0.025 ** 0.1, abs=1e-6)          # 0.3085
    lo, hi = grade.clopper_pearson(10, 10)
    assert hi == 1.0 and lo == pytest.approx(0.025 ** 0.1, abs=1e-6)              # 0.6915
    lo, hi = grade.clopper_pearson(5, 10)
    assert lo == pytest.approx(1 - hi, abs=1e-9) and lo == pytest.approx(0.1871, abs=1e-4)


def test_permutation_test():
    m = np.full((4, 4), 0.5)
    np.fill_diagonal(m, 0.1)
    t = grade.permutation_test(m)
    assert t["p_value"] == pytest.approx(1 / 24) and t["method"].startswith("exact, 24")
    assert t["diagonal_minus_off_diagonal"] == pytest.approx(-0.4) and "carries location information" in t["claim"]
    flat = grade.permutation_test(np.full((4, 4), 0.3))
    assert flat["p_value"] == 1.0 and flat["claim"].startswith("not shown")
    small = grade.permutation_test(np.array([[0.1, 0.5, 0.5], [0.5, 0.1, 0.5], [0.5, 0.5, 0.1]]))
    assert small["p_value"] is None and small["claim"].startswith("not testable")
    assert small["t_obs"] == pytest.approx(0.1)
    big = np.full((9, 9), 0.5)
    np.fill_diagonal(big, 0.1)
    drawn = grade.permutation_test(big)                      # 9 clusters: seeded draws, +1 in both counts
    assert drawn["method"].startswith("9999 random") and 1e-4 <= drawn["p_value"] < 0.01
    assert grade.permutation_test(big)["p_value"] == drawn["p_value"]


def test_site_clusters_by_single_linkage():
    # points on one meridian: 0, 1 and 2.5 degrees of latitude are 111 km and 167 km apart, so they chain
    # into one cluster at 200 km although the ends are 278 km apart; 10 degrees is a second site.
    assert grade.clusters([0.0, 10.0, 1.0, 2.5], [0.0, 0.0, 0.0, 0.0], 200.0) == [0, 1, 0, 0]
    assert grade.clusters([0.0, 1.0, 2.5], [0.0, 0.0, 0.0], 100.0) == [0, 1, 2]


# ---------------------------------------------------------------------------------------------------------------
# runs built from the frozen tables (no model): the 1 degree grid, week 34


def _run(frozen, out_dir, rows=None, date=OYSTER_BAY_DATE, audio="oyster_bay_48k_mono.wav"):
    rows = frozen.rows if rows is None else rows
    species = identify.summarise(rows, frozen.cfg)
    cand = score.candidates(species, frozen.joined, frozen.cfg)
    cols = [frozen.cand.index(lab) for lab in cand]
    out_dir.mkdir(parents=True, exist_ok=True)
    identify.write_detections(out_dir / "detections.csv", rows)
    models = {"birdnet": None, "onnxruntime": None, "acoustic_file": None, "geo_file": "frozen table",
              "geo_threads": frozen.cfg.geo_threads, "detections_reused": True}
    return pipeline.assemble(out_dir, frozen.cfg, audio, date, {"audio_sha256": None, "duration_s": None}, species,
                             frozen.joined, cand, frozen.r[:, :, cols], frozen.grid, {"identify": 0.0, "range": 0.0},
                             time.time(), models, {}, make_map=False, log=lambda *_: None)


@pytest.fixture(scope="module")
def runs(frozen, tmp_path_factory):
    """Two real runs at one site: the whole hour, and the classes heard in the 3-minute excerpt."""
    root = tmp_path_factory.mktemp("runs")
    full = _run(frozen, root / "A1")
    report.write_json(root / "A1" / "result.json", full)
    part = _run(frozen, root / "A2", rows=identify.read_detections(DATA / "oyster_bay_600s_180s_detections.csv"))
    report.write_json(root / "A2" / "result.json", part)
    return root


def test_result_file_has_no_truth_and_no_machine_paths(runs):
    text = (runs / "A1" / "result.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert result["schema"] == "birdloc.result/1" and result["status"] == "ok"
    for word in ("truth", '"error_km"', "Users", ":" + chr(92), "/" + "home/"):
        assert word not in text, word
    for key in ("tool", "config", "models", "input", "grid", "species", "verdict", "verdict_reason", "best",
                "regions", "timing_s", "files", "created_utc", "n_species_used"):
        assert key in result, key
    assert result["tool"]["config_sha256"] != DEFAULT.sha256()       # this run used the 1 degree test grid
    assert result["input"]["week"] == 34 and result["input"]["mode"] == "date_known"
    assert set(result["regions"]) == {"50", "90"} and result["best"]["week"] is None
    assert {"area_km2", "share_of_conus", "n_cells", "mass"} <= set(result["regions"]["90"])
    assert {s["status"] for s in result["species"]} == {"used", "rejected", "no_range_data", "not_scored",
                                                        "not_expected_in_search_area"}
    assert round(result["best"]["lat"], 4) == result["best"]["lat"]
    regions = json.loads((runs / "A1" / "regions.geojson").read_text(encoding="utf-8"))
    assert [f["properties"]["level_percent"] for f in regions["features"]] == [50, 90]


def test_grade_one_run(runs, frozen):
    g = grade.grade_run(runs / "A1", *OYSTER_BAY)
    assert g["status"] == "ok" and g["truth"]["snap_km"] == 0.0 and not g["truth"]["truth_outside_grid"]
    assert g["truth"]["cell_index"] == frozen.true_cell
    assert g["inside"] == {"50": True, "90": True}
    assert g["cells_denser"] == 0 and g["percentile"] < 0.1
    assert g["error_km"] == pytest.approx(295.1, abs=0.2)
    assert g["baseline_error_km"] > 1500 and g["error_km"] < g["baseline_error_km"]
    assert g["log_score_bits"] == pytest.approx(5.662, abs=0.01)
    assert g["week"] is None
    at_truth = {s["label"]: s for s in g["species_at_truth"]}
    assert at_truth["Corvus ossifragus_Fish Crow"]["rt"] == 1.0 and len(at_truth) == 33
    # a far place is graded too: outside both regions, worse than no information
    far = grade.grade_run(runs / "A1", 39.5, -117.0)             # central Nevada
    assert far["inside"] == {"50": False, "90": False} and far["area_rank"] > 0.5 and far["log_score_bits"] < 0
    # a place at sea snaps to the nearest cell and is flagged
    sea = grade.grade_run(runs / "A1", 36.0, -70.0)
    assert sea["truth"]["truth_outside_grid"] and sea["truth"]["outside_search_area"]
    # 291 km off New Jersey on this 1 degree grid: flagged (the flag is at 50 km, not ten times that)
    shelf = grade.grade_run(runs / "A1", 38.0, -72.0)
    assert 50 < shelf["truth"]["snap_km"] < 500 and shelf["truth"]["outside_search_area"]
    # Lake Superior, 38 km from the nearest cell's evaluation point: off the grid, but not flagged
    lake = grade.grade_run(runs / "A1", 47.0, -88.0)
    assert lake["truth"]["truth_outside_grid"] and not lake["truth"]["outside_search_area"]
    assert 0 < lake["truth"]["snap_km"] < DEFAULT.snap_flag_km


def test_inside_a_region_is_decided_by_the_mass_strictly_denser(runs):
    """A true cell whose own tie group straddles 50 % is inside the 50 % region (M_denser < 0.5 <= u)."""
    _, cfg, grid, p = grade.load_run(runs / "A1")
    stats = [score.rank_stats(p, grid.area_km2, c, cfg) for c in range(grid.n_cells)]
    straddle = [c for c, st in enumerate(stats) if st["m_denser"] < 0.5 <= st["u"]]
    assert straddle                                              # on this real map: one cell, 631
    c = straddle[0]
    g = grade.grade_run(runs / "A1", float(grid.lat[c]), float(grid.lon[c]))
    assert g["truth"]["cell_index"] == c and g["u"] >= 0.5 and g["inside"]["50"]


def test_a_run_made_on_another_grid_is_refused(runs, tmp_path):
    out = tmp_path / "A1"
    shutil.copytree(runs / "A1", out)
    result = report.read_json(out / "result.json")
    result["grid"]["n_cells"] += 1
    report.write_json(out / "result.json", result)
    with pytest.raises(ValueError, match="not the grid this code builds"):
        grade.grade_run(out, *OYSTER_BAY)


def test_the_grade_command_writes_what_grade_run_gives(runs, tmp_path, capsys):
    out = tmp_path / "g"
    code = cli.main(["grade", str(runs / "A1" / "result.json"), "--lat", str(OYSTER_BAY[0]), "--lon",
                     str(OYSTER_BAY[1]), "--out", str(out)])
    capsys.readouterr()
    saved = json.loads((out / "grade.json").read_text(encoding="utf-8"))
    assert code == 0 and saved["schema"] == grade.GRADE_SCHEMA
    assert saved["cases"] == [json.loads(json.dumps(grade.grade_run(runs / "A1", *OYSTER_BAY)))]
    assert (out / "map_graded.png").is_file()


def test_cross_ranks_grade_every_map_against_every_place(runs, frozen, tmp_path):
    """a[i][j] is case j's true place in case i's map; a failed run's row is all 0.5 (the uniform map)."""
    failed = tmp_path / "F1"
    failed.mkdir()
    report.write_json(failed / "result.json", report.failed_result(frozen.cfg, "FileNotFoundError: no such audio",
                                                                    {"case_id": "F1", "date": OYSTER_BAY_DATE}))
    nevada = (39.5, -117.0)
    truths = [{"lat": OYSTER_BAY[0], "lon": OYSTER_BAY[1]}, {"lat": nevada[0], "lon": nevada[1]},
              {"lat": OYSTER_BAY[0], "lon": OYSTER_BAY[1]}]
    dirs = [runs / "A1", runs / "A2", failed]
    a = grade.cross_ranks(dirs, truths)
    for i, d in enumerate(dirs):
        for j, t in enumerate(truths):
            assert a[i, j] == pytest.approx(grade.grade_run(d, t["lat"], t["lon"])["area_rank"], abs=5e-5), (i, j)
    assert np.allclose(a[2], 0.5) and a[0, 0] < 0.01 < 0.5 < a[0, 1]
    # two site clusters: the matrix of the skill test is a, cluster by cluster
    two = tmp_path / "two"
    for name in ("A1", "A2"):
        shutil.copytree(runs / name, two / name)
    truth_file = tmp_path / "truth.json"
    truth_file.write_text(json.dumps({"schema": "birdloc.truth/1", "truth": {
        "A1": {"lat": OYSTER_BAY[0], "lon": OYSTER_BAY[1]}, "A2": {"lat": nevada[0], "lon": nevada[1]}}}),
        encoding="utf-8")
    s = grade.grade_cases(two, truth_file, tmp_path / "out")["summary"]
    assert s["clusters"]["n"] == 2
    a2 = grade.cross_ranks([two / "A1", two / "A2"], truths[:2])
    assert s["cluster_matrix"] == [[round(float(x), 4) for x in row] for row in a2]
    assert s["skill_test"]["t_obs"] == pytest.approx((a2[0, 0] + a2[1, 1]) / 2)
    assert s["skill_test"]["mean_off_diagonal"] == pytest.approx((a2[0, 1] + a2[1, 0]) / 2)


# ---------------------------------------------------------------------------------------------------------------
# a date-unknown run from the frozen 48-week table (3 degree grid), graded with the true date


def _run48(f, out_dir, date, cfg):
    weeks = [34] if date else list(range(1, 49))
    r = f["r"][[w - 1 for w in weeks]]
    out_dir.mkdir(parents=True, exist_ok=True)
    models = {"birdnet": None, "onnxruntime": None, "acoustic_file": None, "geo_file": "frozen table",
              "geo_threads": cfg.geo_threads, "detections_reused": True}
    result = pipeline.assemble(out_dir, cfg, "oyster_bay_48k_mono.wav", date, {"audio_sha256": None,
                               "duration_s": None}, f["species"], f["joined"], f["labels"], r, f["grid"],
                               {"identify": 0.0, "range": 0.0}, time.time(), models, {}, make_map=False,
                               log=lambda *_: None)
    report.write_json(out_dir / "result.json", result)
    return result


def test_the_week_is_graded_on_the_circle_and_paired_with_the_date_known_run(frozen48, tmp_path):
    cfg = dataclasses.replace(frozen48["cfg"], max_week_set=48)       # so that a best week is named
    unknown = _run48(frozen48, tmp_path / "U" / "C1", None, cfg)
    wk = unknown["weeks"]
    assert wk["best_week"] == 26
    g = grade.grade_run(tmp_path / "U" / "C1", *OYSTER_BAY, OYSTER_BAY_DATE)
    assert g["week"]["true_week"] == 34 and g["week"]["error_weeks"] == 8
    assert g["week"]["in_set90"] == (34 in wk["set90_weeks"]) and g["week"]["p_true_week"] == wk["posterior"][33]
    # 1 January is week 1: 25 weeks from week 26 one way, 23 the other way round the year
    assert grade.grade_run(tmp_path / "U" / "C1", *OYSTER_BAY, "2026-01-01")["week"]["error_weeks"] == 23
    # paired: the change in area rank against the date-known run of the same case
    _run48(frozen48, tmp_path / "K" / "C1", OYSTER_BAY_DATE, cfg)
    known = grade.grade_run(tmp_path / "K" / "C1", *OYSTER_BAY)
    diff = g["area_rank"] - known["area_rank"]
    assert diff != 0
    truth_file = tmp_path / "truth.json"
    truth_file.write_text(json.dumps({"schema": "birdloc.truth/1", "truth": {
        "C1": {"lat": OYSTER_BAY[0], "lon": OYSTER_BAY[1]}}}), encoding="utf-8")
    s = grade.grade_cases(tmp_path / "U", truth_file, tmp_path / "out", dates={"C1": OYSTER_BAY_DATE},
                          paired_runs_dir=tmp_path / "K")["summary"]
    assert s["paired_with_date_known"] == {"n_pairs": 1, "mean_change_in_area_rank": round(diff, 4),
                                           "n_worse_without_date": int(diff > 0)}
    assert s["weeks"]["n_with_best_week"] == 1 and s["weeks"]["mean_error_weeks"] == 8.0


def test_failed_run_is_graded_as_the_uniform_map(runs, frozen, tmp_path):
    out = tmp_path / "F1"
    out.mkdir()
    failed = report.failed_result(frozen.cfg, "FileNotFoundError: no such audio file: F1_48k_mono.wav",
                                  {"case_id": "F1", "audio_file": "F1_48k_mono.wav", "date": OYSTER_BAY_DATE,
                                   "mode": "date_known"})
    report.write_json(out / "result.json", failed)
    g = grade.grade_run(out, *OYSTER_BAY)
    assert g["status"] == "failed" and g["error"].startswith("FileNotFoundError")
    assert g["log_score_bits"] == 0.0 and g["u"] == pytest.approx(0.5) and g["area_rank"] == pytest.approx(0.5)
    assert g["error_km"] == g["baseline_error_km"]


def test_grade_cases(runs, tmp_path):
    truth = {"schema": "birdloc.truth/1", "truth": {
        k: {"lat": OYSTER_BAY[0], "lon": OYSTER_BAY[1], "uncertainty_km": 0.1, "provenance": "audio/clips.json"}
        for k in ("A1", "A2")}}
    truth_file = tmp_path / "truth.json"
    truth_file.write_text(json.dumps(truth), encoding="utf-8")
    doc = grade.grade_cases(runs, truth_file, tmp_path / "out", dates={"A1": OYSTER_BAY_DATE, "A2": OYSTER_BAY_DATE})
    s = doc["summary"]
    assert doc["schema"] == "birdloc.grade/1" and [g["case_id"] for g in doc["cases"]] == ["A1", "A2"]
    assert s["n_cases"] == 2 and s["n_failed"] == 0
    assert s["clusters"]["n"] == 1 and s["clusters"]["first_case_per_cluster"] == ["A1"]   # one site, one cluster
    assert s["skill_test"]["claim"].startswith("not testable")
    cal = s["calibration_one_case_per_cluster"]
    assert (cal["n"], cal["k50"], cal["k90"]) == (1, 1, 1) and cal["verdict"].startswith("not shown")
    assert sum(b["n"] for b in s["by_verdict"].values()) == 2
    assert s["q_bands"][0]["q_from"] == pytest.approx(0.317, abs=1e-3) and s["q_bands"][-1]["q_to"] == 0.95
    assert sum(b["n_species"] for b in s["q_bands"]) == sum(g["n_species_used"] for g in doc["cases"])
    assert len(s["u_values"]) == 2 and math.isfinite(s["mean_log_score_bits"])
    saved = json.loads((tmp_path / "out" / "grade.json").read_text(encoding="utf-8"))
    assert saved["summary"]["n_cases"] == 2
    text = grade.summary_markdown(doc)
    assert "| A1 | ok | region |" in text and "not shown to be miscalibrated (n = 1)" in text


def test_missing_truth_is_an_error_not_a_skip(runs, tmp_path):
    truth_file = tmp_path / "truth.json"
    truth_file.write_text(json.dumps({"schema": "birdloc.truth/1", "truth": {
        "A1": {"lat": OYSTER_BAY[0], "lon": OYSTER_BAY[1]}}}), encoding="utf-8")
    with pytest.raises(KeyError, match="A2"):
        grade.grade_cases(runs, truth_file, tmp_path / "out")
