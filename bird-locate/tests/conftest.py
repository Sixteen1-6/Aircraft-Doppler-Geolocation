"""Shared test setup. Default tests are offline and need no model: they run on the frozen real tables in
tests/data/ (see PROVENANCE.md there). Tests that need the models or the network carry a marker."""
from __future__ import annotations

import csv
import dataclasses
import os
import socket
from pathlib import Path

import numpy as np
import pytest

from birdloc import identify, rangemodel, score
from birdloc.config import DEFAULT
from birdloc.grid import build_grid

DATA = Path(__file__).resolve().parent / "data"
OYSTER_BAY = (40.876466, -73.524951)      # public truth of the development clip (audio/clips.json)
OYSTER_BAY_DATE = "2026-09-08"


@pytest.fixture(autouse=True)
def _offline(request, monkeypatch):
    """No test downloads a model, and no test opens a connection beyond this machine unless marked `network`."""
    monkeypatch.setenv("BIRDNET_OFFLINE", "1")
    if request.node.get_closest_marker("network"):
        return
    real_connect = socket.socket.connect

    def guarded(sock, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("127.0.0.1", "::1", "localhost"):
            raise RuntimeError(f"network access to {host!r} in a test not marked `network`")
        return real_connect(sock, address, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded)


def model_files():
    """The V3.0 files a `model` test needs, as paths under $FLYOVER_DATA/birdloc/models."""
    root = Path(os.environ.get("FLYOVER_DATA") or Path.home() / "flyover-data") / "birdloc" / "models"
    return [root / "acoustic-models" / "v3.0" / "onnx" / "model-fp32-1486452fd754.onnx",
            root / "geo-models" / "v3.0" / "onnx" / "model-fp32-0de81d222c23.onnx"]


@pytest.fixture
def need_models():
    for f in model_files():
        if not f.is_file():
            pytest.skip(f"model file missing: $FLYOVER_DATA/birdloc/models/{f.parent.parent.parent.name}/"
                        f"{f.parent.parent.name}/onnx/{f.name} (not downloaded by tests)")


@pytest.fixture
def need_devdata():
    wav = Path(os.environ.get("FLYOVER_DATA") or Path.home() / "flyover-data") / "audio" / "oyster_bay_48k_mono.wav"
    if not wav.is_file():
        pytest.skip("development recording missing: $FLYOVER_DATA/audio/oyster_bay_48k_mono.wav")
    return wav


def read_range(name):
    """A frozen range table -> (weeks, labels, array float32 (weeks, cells, labels), lat, lon)."""
    with open(DATA / name, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    labels = rows[0][4:]
    body = rows[1:]
    weeks = sorted({int(r[0]) for r in body})
    n_cells = len(body) // len(weeks)
    values = np.array([[float(v) for v in r[4:]] for r in body], dtype=np.float32)
    lat = np.array([float(r[2]) for r in body[:n_cells]])
    lon = np.array([float(r[3]) for r in body[:n_cells]])
    return weeks, labels, values.reshape(len(weeks), n_cells, len(labels)), lat, lon


def read_join():
    """The frozen join of every detected class to the range model: {label: (column or None, how)}.
    The column number itself is not frozen (it is only an index into the model's output); 0 stands in."""
    with open(DATA / "oyster_bay_range_join.csv", encoding="utf-8", newline="") as fh:
        return {r["label"]: ((None if r["range_join"] == "none" else 0), r["range_join"])
                for r in csv.DictReader(fh)}


class Frozen:
    """The Oyster Bay hour on the 1 degree grid, week 34: real detections and real range scores."""

    def __init__(self):
        self.cfg = dataclasses.replace(DEFAULT, grid_step_deg=1.0)
        self.grid = build_grid(1.0, DEFAULT.lattice, DEFAULT.outline_file, DEFAULT.earth_radius_km)
        self.rows = identify.read_detections(DATA / "oyster_bay_detections.csv")
        self.species = identify.summarise(self.rows, self.cfg)
        self.weeks, self.cand, self.r, lat, lon = read_range("range_w34_1deg.csv")
        assert np.allclose(lat, self.grid.lat, atol=1e-4) and np.allclose(lon, self.grid.lon, atol=1e-4)
        self.joined = read_join()
        self.true_cell, self.snap_km = self.grid.locate_cell(*OYSTER_BAY)

    def score(self, **kw):
        return score.score(self.species, self.joined, self.cand, self.r, self.grid.area_km2, self.grid.lat,
                           self.grid.lon, kw.pop("cfg", self.cfg), date_known=True)


@pytest.fixture(scope="session")
def frozen():
    return Frozen()


@pytest.fixture(scope="session")
def frozen48():
    """Six used species, all 48 weeks, on the 3 degree grid."""
    weeks, labels, r, lat, lon = read_range("range_48w_3deg.csv")
    grid = build_grid(3.0, DEFAULT.lattice, DEFAULT.outline_file, DEFAULT.earth_radius_km)
    assert np.allclose(lat, grid.lat, atol=1e-4) and np.allclose(lon, grid.lon, atol=1e-4)
    cfg = dataclasses.replace(DEFAULT, grid_step_deg=3.0)
    rows = identify.read_detections(DATA / "oyster_bay_detections.csv")
    species = [s for s in identify.summarise(rows, cfg) if s["label"] in labels]
    joined = {k: v for k, v in read_join().items() if k in labels}
    return {"cfg": cfg, "grid": grid, "weeks": weeks, "labels": labels, "r": r, "species": species,
            "joined": joined}


__all__ = ["DATA", "OYSTER_BAY", "OYSTER_BAY_DATE", "model_files", "rangemodel", "read_join", "read_range"]
