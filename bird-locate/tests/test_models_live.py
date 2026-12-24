"""Tests that run the real models (marker `model`): python -m pytest -m model

They recompute the frozen tables from the model files and compare. They are skipped, naming the missing file,
when the models are not under $FLYOVER_DATA/birdloc/models, and they never download anything.
"""
from __future__ import annotations

import json
import subprocess

import numpy as np
import pytest
from conftest import DATA, OYSTER_BAY, OYSTER_BAY_DATE, read_join, read_range

from birdloc import cli, grade, identify, rangemodel
from birdloc.config import DEFAULT
from birdloc.grid import build_grid

pytestmark = pytest.mark.model


def test_range_tables_recompute(need_models):
    geo_labels, geo_path = rangemodel.load_labels(DEFAULT)
    assert len(geo_labels) == 14082
    for name, step in (("range_w34_1deg.csv", 1.0), ("range_48w_3deg.csv", 3.0)):
        weeks, labels, frozen, _, _ = read_range(name)
        grid = build_grid(step)
        joins = rangemodel.join(labels, geo_labels)
        assert all(how == "exact" for _, how in joins)
        live, _ = rangemodel.compute(grid, [c for c, _ in joins], weeks, DEFAULT, geo_path, len(geo_labels),
                                     use_cache=False)
        assert live.shape == frozen.shape and live.dtype == np.float32
        assert float(np.abs(live - frozen).max()) <= 1e-4, name


def test_range_join_recompute(need_models):
    geo_labels, _ = rangemodel.load_labels(DEFAULT)
    frozen = read_join()
    live = rangemodel.join(list(frozen), geo_labels)
    assert [how for _, how in live] == [how for _, how in frozen.values()]
    assert sum(how == "none" for _, how in live) > 0          # some classes have no range column


def test_batched_range_equals_single_queries(need_models):
    geo_labels, geo_path = rangemodel.load_labels(DEFAULT)
    col = geo_labels.index("Pandion haliaetus_Osprey")
    lat, lon = [40.88, 35.96, 33.45], [-73.52, -83.92, -112.07]
    batch = rangemodel.at_points(lat, lon, [24], [col], DEFAULT, geo_path, len(geo_labels))[0, :, 0]
    single = [rangemodel.at_points([a], [b], [24], [col], DEFAULT, geo_path, len(geo_labels))[0, 0, 0]
              for a, b in zip(lat, lon)]
    assert np.allclose(batch, single, atol=1e-6)
    assert batch.round(3).tolist() == pytest.approx([0.961, 0.783, 0.547], abs=2e-3)      # as in the model probe


def _excerpt(wav, tmp_path):
    clip = tmp_path / "excerpt.wav"
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss", "600", "-t", "180",
                    "-i", str(wav), "-c", "copy", str(clip)], check=True)
    return clip


@pytest.mark.devdata
def test_identifier_recomputes_the_three_minute_table(need_models, need_devdata, tmp_path):
    facts = identify.run(_excerpt(need_devdata, tmp_path), tmp_path / "out", DEFAULT)
    live = identify.read_detections(tmp_path / "out" / "detections.csv")
    frozen = identify.read_detections(DATA / "oyster_bay_600s_180s_detections.csv")
    assert facts["n_rows"] == len(frozen) == len(live)
    for a, b in zip(live, frozen):
        assert (a["start_s"], a["label"], a["taxon_group"]) == (b["start_s"], b["label"], b["taxon_group"])
        assert float(a["confidence"]) == pytest.approx(float(b["confidence"]), abs=1e-3)


@pytest.mark.devdata
def test_locate_end_to_end_on_the_excerpt(need_models, need_devdata, tmp_path, capsys):
    """The command line on real audio, date known; then graded against the public Oyster Bay place."""
    clip = _excerpt(need_devdata, tmp_path)
    out = tmp_path / "run"
    assert cli.main(["locate", str(clip), "--date", OYSTER_BAY_DATE, "--out", str(out), "--no-map"]) == 0
    capsys.readouterr()
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "ok" and result["tool"]["config_sha256"] == DEFAULT.sha256()
    assert result["models"]["acoustic_file"].startswith("model-fp32-") and result["grid"]["n_cells"] == 13566
    assert result["input"]["audio_file"] == "excerpt.wav" and result["input"]["duration_s"] == pytest.approx(180, 1)
    assert set(result["timing_s"]) == {"identify", "range", "score", "report", "total"}
    g = grade.grade_run(out, *OYSTER_BAY)
    assert g["truth"]["snap_km"] == 0.0 and g["area_rank"] < 0.5        # better than no information


@pytest.mark.devdata
def test_identifier_recomputes_the_whole_hour(need_models, need_devdata, tmp_path):
    """The table most default tests rest on: every window detection of the hour (a few minutes)."""
    identify.run(need_devdata, tmp_path / "out", DEFAULT)
    live = identify.read_detections(tmp_path / "out" / "detections.csv")
    frozen = identify.read_detections(DATA / "oyster_bay_detections.csv")
    assert len(live) == len(frozen) == 1703
    for a, b in zip(live, frozen):
        assert (a["start_s"], a["label"], a["taxon_group"]) == (b["start_s"], b["label"], b["taxon_group"])
        assert float(a["confidence"]) == pytest.approx(float(b["confidence"]), abs=1e-3)
