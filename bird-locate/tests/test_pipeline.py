"""`locate` end to end without the models: the range step is fed the frozen real tables (PROVENANCE.md) in place
of the range model, and the identifier is replaced by --detections with the frozen real detections. Also: what a
failed run writes about the machine, and which month the gbif source asks for."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest
from conftest import DATA, OYSTER_BAY_DATE, read_range

from birdloc import cli, gbif, identify, net, paths, pipeline, rangemodel, score
from birdloc.config import DEFAULT, GBIF_DEFAULT

AUDIO = paths.DATA_DIR / "README.md"       # an existing file for locate to hash; with --detections it is not decoded
FACTS = {"duration_s": 3600.18, "sample_rate_hz": 48000, "channels": 1}     # the Oyster Bay WAV (PROVENANCE.md)


def _range_labels():
    """The range model's labels for every detected class that it matched (the frozen join; all exact)."""
    with open(DATA / "oyster_bay_range_join.csv", encoding="utf-8", newline="") as fh:
        return [r["range_label"] for r in csv.DictReader(fh) if r["range_label"]]


@pytest.fixture
def frozen_models(monkeypatch):
    """The range model answers from a frozen table; the identifier must not be called at all."""
    state = {"table": None, "weeks_asked": []}
    geo_labels = _range_labels()

    def load_labels(cfg, allow_download=False):
        return geo_labels, Path("frozen-range-table.onnx")

    def compute(grid, cols, weeks, cfg, model_path, n_labels, use_cache=None):
        t_weeks, labels, r, lat, lon = read_range(state["table"])
        assert np.allclose(grid.lat, lat, atol=1e-4) and np.allclose(grid.lon, lon, atol=1e-4)
        state["weeks_asked"].append(list(weeks))
        k = [labels.index(geo_labels[c]) for c in cols]
        w = [t_weeks.index(x) for x in weeks]
        return r[w][:, :, k], {"points": 0, "cached_columns": 0, "seconds": 0.0}

    def no_identifier(*args, **kwargs):
        raise AssertionError("the identifier ran although --detections was given")

    monkeypatch.setattr(rangemodel, "load_labels", load_labels)
    monkeypatch.setattr(rangemodel, "compute", compute)
    monkeypatch.setattr(identify, "run", no_identifier)
    monkeypatch.setattr(identify, "audio_facts", lambda path: dict(FACTS))
    return state


def test_locate_with_saved_detections_and_the_date(frozen_models, tmp_path, capsys):
    frozen_models["table"] = "range_w34_1deg.csv"
    out = tmp_path / "run"
    code = cli.main(["locate", str(AUDIO), "--date", OYSTER_BAY_DATE, "--detections",
                     str(DATA / "oyster_bay_detections.csv"), "--no-map", "--dev-override", "grid_step_deg=1.0",
                     "--out", str(out)])
    capsys.readouterr()
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert code == 0 and result["status"] == "ok", result.get("error")
    assert frozen_models["weeks_asked"] == [[34]]                        # the date's week, and only that week
    assert result["input"]["mode"] == "date_known" and result["input"]["week"] == 34 and result["weeks"] is None
    assert result["models"]["detections_reused"] and result["tool"]["config_modified"]
    assert (out / "detections.csv").read_bytes() == (DATA / "oyster_bay_detections.csv").read_bytes()
    # the same numbers as scoring the frozen tables directly (test_score.py::test_oyster_bay_regression)
    assert result["n_species_used"] == 33 and result["verdict"] == "region"
    assert result["regions"]["90"]["share_of_conus"] == pytest.approx(0.2384, abs=5e-4)
    assert result["best"]["cell_index"] == 469 and (out / "range_used.npy").is_file()


def test_locate_with_saved_detections_and_no_date(frozen_models, frozen48, tmp_path, capsys):
    """Date unknown: all 48 weeks are asked for, and the result is the joint posterior of the 48-week table."""
    frozen_models["table"] = "range_48w_3deg.csv"
    keep = set(frozen48["labels"])                                       # the six species the table holds
    rows = [r for r in identify.read_detections(DATA / "oyster_bay_detections.csv") if r["label"] in keep]
    det = tmp_path / "six_species.csv"
    identify.write_detections(det, rows)
    out = tmp_path / "run"
    code = cli.main(["locate", str(AUDIO), "--no-date", "--detections", str(det), "--no-map",
                     "--dev-override", "grid_step_deg=3.0", "--out", str(out)])
    capsys.readouterr()
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert code == 0 and result["status"] == "ok", result.get("error")
    assert frozen_models["weeks_asked"] == [list(range(1, 49))]
    assert result["input"]["mode"] == "date_unknown" and result["input"]["date"] is None
    assert result["weeks"] is not None and len(result["weeks"]["posterior"]) == 48
    assert not (out / "range_used.npy").exists() and result["n_species_used"] == 6
    f = frozen48
    direct = score.score(f["species"], f["joined"], f["labels"], f["r"], f["grid"].area_km2, f["grid"].lat,
                         f["grid"].lon, f["cfg"], date_known=False)
    assert np.allclose(np.load(out / "posterior.npy"), direct["p_cells"], rtol=1e-9)
    assert result["weeks"]["posterior"] == pytest.approx(direct["weeks"]["posterior"].tolist(), rel=1e-5)


def test_the_gbif_source_asks_for_the_dates_month(monkeypatch, tmp_path):
    """The month comes from the date's characters 5 to 7: November is 11, not 1."""

    class MonthOnly(gbif.Client):
        def tile_counts(self, kind, filters, month):
            self.months.append(month)
            raise net.NotObtained("stopped once the month was known")

    monkeypatch.setattr(identify, "audio_facts", lambda path: dict(FACTS))
    for date, month in (("2026-11-08", 11), ("2026-12-31", 12), ("2026-09-08", 9)):
        client = MonthOnly(GBIF_DEFAULT, cache_dir=tmp_path / "gbif", offline=True)
        client.months = []
        result = pipeline.locate(AUDIO, date, tmp_path / date, DEFAULT, detections=DATA / "oyster_bay_detections.csv",
                                 make_map=False, log=lambda *_: None, range_source="gbif", gbif_client=client)
        assert result["status"] == "failed" and "stopped once the month was known" in result["error"]
        assert client.months == [month], date


# ---------------------------------------------------------------------------------------------------------------
# no machine path in a failed result


def test_error_text_loses_the_machine_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path / "data"))
    model = paths.data_root().resolve() / "birdloc" / "models" / "geo-models" / "v3.0" / "labels.txt"
    audio = (tmp_path / "aud" / "BL99_48k_mono.wav").resolve()
    text = (f"Not downloading https://example.org/labels.txt to {model}...; also {model.as_posix()}; "
            f"Error opening {str(audio)!r}: Format not recognised.")
    clean = paths.scrub(text, folders=[audio.parent])
    assert "$FLYOVER_DATA/birdloc/models/geo-models" in clean.replace("\\", "/")
    assert "Error opening 'BL99_48k_mono.wav'" in clean and "https://example.org/labels.txt" in clean
    for leak in (str(tmp_path.resolve()), tmp_path.resolve().as_posix(), str(Path.home().resolve())):
        assert leak.lower() not in clean.lower(), leak
    assert paths.scrub("no path here") == "no path here"


def test_a_failed_run_writes_no_machine_path(tmp_path, monkeypatch):
    """A file that is not audio makes the audio reader fail with its full path in the message; result.json
    must not carry it (error.txt, which stays in the data folder, keeps the whole traceback)."""
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path / "data"))
    folder = tmp_path / "aud"
    folder.mkdir()
    audio = folder / "BL99_48k_mono.wav"
    audio.write_bytes(AUDIO.read_bytes())                         # a real text file under an audio name
    result = pipeline.locate(audio, OYSTER_BAY_DATE, tmp_path / "out", DEFAULT,
                             detections=DATA / "oyster_bay_detections.csv", make_map=False, log=lambda *_: None)
    assert result["status"] == "failed" and "BL99_48k_mono.wav" in result["error"]
    saved = (tmp_path / "out" / "result.json").read_text(encoding="utf-8")
    for leak in (str(tmp_path.resolve()), tmp_path.resolve().as_posix(), str(tmp_path.resolve()).replace("\\", "\\\\"),
                 "Users"):
        assert leak not in saved and leak not in json.loads(saved)["error"], leak
    assert (tmp_path / "out" / "error.txt").is_file()
