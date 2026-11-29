"""The per-species table, checked on the frozen real detections of the Oyster Bay recording."""
from __future__ import annotations

import csv

import pytest
from conftest import DATA

from birdloc import identify
from birdloc.config import DEFAULT


def _clip():
    return identify.read_detections(DATA / "oyster_bay_600s_180s_detections.csv")


def test_three_minute_clip_matches_the_probe():
    """Counts and maxima of the 3-minute excerpt as first measured in the model probe (89 window detections;
    per class: windows listed, highest confidence)."""
    rows = _clip()
    assert len(rows) == 89
    table = {s["common_name"]: s for s in identify.summarise(rows, DEFAULT)}
    probe = {"Osprey": (4, 0.856), "Ring-billed Gull": (2, 0.721), "Common Tern": (3, 0.698),
             "American Herring Gull": (11, 0.688), "Mourning Dove": (1, 0.598), "Fall Field Cricket": (36, 0.552),
             "Laughing Gull": (5, 0.491), "Common Crane": (2, 0.435), "Black Woodpecker": (1, 0.104)}
    for name, (n_keep, cmax) in probe.items():
        assert table[name]["n_keep"] == n_keep, name
        assert table[name]["cmax"] == pytest.approx(cmax, abs=1e-3), name
    assert len(table) == 20


def test_evidence_is_the_sum_of_confidences_from_the_count_threshold():
    rows = _clip()
    table = {s["label"]: s for s in identify.summarise(rows, DEFAULT)}
    with open(DATA / "oyster_bay_600s_180s_detections.csv", encoding="utf-8", newline="") as fh:
        raw = [(r["label"], float(r["confidence"])) for r in csv.DictReader(fh)]
    for label, s in table.items():
        strong = [c for lab, c in raw if lab == label and c >= 0.25]
        assert s["n_windows"] == len(strong)
        assert s["E"] == pytest.approx(sum(strong), abs=1e-4)
        assert s["cmax"] == max(c for lab, c in raw if lab == label)
    # one window at 0.104: listed, but no evidence
    woodpecker = table["Dryocopus martius_Black Woodpecker"]
    assert (woodpecker["n_keep"], woodpecker["n_windows"], woodpecker["E"]) == (1, 0, 0.0)


def test_windows_are_three_seconds_without_overlap():
    rows = identify.read_detections(DATA / "oyster_bay_detections.csv")
    starts = {float(r["start_s"]) for r in rows}
    assert all(float(r["end_s"]) - float(r["start_s"]) == pytest.approx(3.0, abs=0.2) for r in rows)
    assert all(s % 3.0 == 0.0 for s in starts)
    assert min(float(r["confidence"]) for r in rows) >= DEFAULT.keep_conf
    assert max(float(r["end_s"]) for r in rows) <= 3603.0


def test_whole_hour_table_is_sorted_and_typed():
    species = identify.summarise(identify.read_detections(DATA / "oyster_bay_detections.csv"), DEFAULT)
    assert [s["E"] for s in species] == sorted((s["E"] for s in species), reverse=True)
    top = species[0]
    assert top["common_name"] == "Fish Crow" and top["taxon_group"] == "Aves" and top["n_windows"] > 300
    groups = {s["taxon_group"] for s in species}
    assert {"Aves", "Insecta", "Anthropogenic"} <= groups


def test_detections_round_trip(tmp_path):
    rows = _clip()
    identify.write_detections(tmp_path / "d.csv", rows)
    assert identify.read_detections(tmp_path / "d.csv") == rows
    assert (tmp_path / "d.csv").read_bytes() == (DATA / "oyster_bay_600s_180s_detections.csv").read_bytes()


def test_label_split():
    assert identify.split_label("Pandion haliaetus_Osprey") == ("Pandion haliaetus", "Osprey")
    assert identify.split_label("Motor vehicle_Motor vehicle") == ("Motor vehicle", "Motor vehicle")
