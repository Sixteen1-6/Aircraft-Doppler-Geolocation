"""Tests of make_clips.py and of grade.py's counts: made-up flights and sound, no downloads."""
import json
import random
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade
import make_clips as mc

LAT, LON, T0 = 40.0, -83.0, 1712500000.0


def flight(t_near, east_m, height_m, speed=60.0, icao="a1"):
    """A propeller plane flying north past the site, abeam it (east_m to the side) at t_near."""
    t = np.arange(t_near - 200, t_near + 200, 5.0)
    n = np.ones(len(t))
    lat, lon = mc.geo.offset(LAT, LON, n * east_m, speed * (t - t_near))
    pts = np.column_stack([t, lat, lon, n * np.nan, n * (height_m + mc.GEOID) / mc.geo.FT, n * speed / mc.geo.KT,
                           n * 0, n * 0, n * 0])
    return mc.adsb.flights_from_points([(icao, "N1", "C172", "", "prop", pts)], geoid=mc.GEOID)


def test_passes_give_the_closest_approach_when_it_is_heard():
    p, = mc.passes(flight(T0 + 300, 800.0, 600.0), LAT, LON, 0.0)
    assert p["slant_m"] == pytest.approx(1000, abs=5)
    assert p["heard_utc"] == pytest.approx(T0 + 300 + 1000 / mc.C, abs=1.5)
    assert "flight" not in mc.public(p)
    json.dumps(mc.public(p))


def test_window_kinds():
    heard, near = np.array([400.0, 1000.0, 5000.0]), np.array([True, True, True])
    assert mc.kind_of(heard, near, 0.0) == "rich"
    assert mc.kind_of(heard, near & [True, False, True], 0.0) is None             # two heard, one of them far
    assert mc.kind_of(heard, near, 900.0) == "sparse"
    assert mc.kind_of(np.array([400.0, 500.0]), near[:2], 0.0) is None            # too close together
    assert mc.kind_of(np.array([100.0, 1000.0]), near[:2], 0.0) is None           # one too near the edge


def test_windows_stay_inside_the_recording():
    iv = [[mc.iso(T0), mc.iso(T0 + 4000)]]
    w = mc.pick_windows([], iv, random.Random(1))
    assert set(w) == {"sparse"} and T0 <= w["sparse"] <= T0 + 4000 - mc.CLIP_S and w["sparse"] % 60 == 0


def test_silence_that_was_filled_in_is_found():
    x = np.random.default_rng(0).integers(-50, 50, 40000)
    assert mc.dead_runs(x, 4000) == []
    x[8000:14000] = 0
    (start, length), = mc.dead_runs(x, 4000)
    assert start == pytest.approx(2.0, abs=0.01) and length == pytest.approx(1.5, abs=0.01)


def recording(flights, start, seconds, seed=0):
    """Noise with every flight's falling tone in it, as the site would hear it."""
    here = mc.geo.ecef(LAT, LON, mc.GEOID)
    t = np.arange(int(seconds * mc.FS)) / mc.FS
    x = np.random.default_rng(seed).normal(0, 1.0, len(t))
    for i, fl in enumerate(flights):
        ratio = np.interp(t, t[::200], np.nan_to_num(fl.track.ratio(start + t[::200], here, mc.C)))
        x += np.where(ratio > 0, 0.25, 0) * np.sin(2 * np.pi * np.cumsum((90 + 25 * i) * ratio) / mc.FS)
    return (x * 2000).astype(np.int16)


class FakeDay:
    def __init__(self, flights):
        self.all = flights

    def flights(self, lat, lon):
        return self.all


@pytest.fixture
def three(monkeypatch):
    fl = [f for i, (t, e) in enumerate([(200, 600), (620, -900), (1000, 1200)])
          for f in flight(T0 + t, e, 700.0, 55 + 5 * i, f"a{i}")]
    monkeypatch.setattr(mc, "ground", lambda lat, lon: 0.0)
    monkeypatch.setattr(mc, "decode", lambda path, fs: recording(fl, T0, 1200))
    return fl


def test_check_finds_the_clock_error(three):
    r = mc.check("x", LAT, LON, mc.iso(T0 + 37), search_s=60, day=FakeDay(three))       # the clock is 37 s ahead
    assert r["confirmed"] and r["clock_error_s"] == pytest.approx(37, abs=1.0)
    assert mc.utc(r["start_true_utc"]) == pytest.approx(T0, abs=1.0)
    assert abs(r["best_fit_from_site_m"]["east"]) <= 500 and abs(r["best_fit_from_site_m"]["north"]) <= 500


def test_check_refuses_other_flights(three):
    other = [f for i, (t, e) in enumerate([(330, 700), (560, 500), (820, -900)])
             for f in flight(T0 + t, e, 500.0, 70, f"b{i}")]
    assert not mc.check("x", LAT, LON, mc.iso(T0), search_s=60, day=FakeDay(other))["confirmed"]


def entry(rec, confirmed, error=5.0):
    return {"id": rec, "start_utc": mc.iso(T0), "check": {"confirmed": confirmed, "clock_error_s": error,
                                                          "clock_spread_s": 0.5, "passes": []}}


def test_a_window_without_planes_takes_its_recorders_clock():
    a, b, c = mc.settle([entry("r1", True), entry("r1", False, None), entry("r2", False, None)])
    assert a["true_start_utc"] == b["true_start_utc"] == mc.iso(T0 - 5)
    assert (a["clock_from"], b["clock_from"]) == ("itself", "the recorder") and "true_start_utc" not in c


def test_split_keeps_recorders_apart_and_both_kinds_in_both_sets():
    clips = [{"id": f"r{i // 2}", "kind": k, "n": i} for i, k in enumerate(["rich", "sparse"] * 10)]
    dev, sealed = mc.split(clips, 10, 10, random.Random(3))
    assert len(dev) == len(sealed) == 10
    assert not {c["id"] for c in dev} & {c["id"] for c in sealed}
    assert sum(c["kind"] == "sparse" for c in dev) == 5


def test_lots_drawn_before_the_cut_are_kept():
    clips = [{"id": i, "date_utc": f"2024-04-0{7 + i % 2}", "set": ("development", "sealed")[i % 2]} for i in range(8)]
    dev, sealed = mc.presplit(clips, random.Random(1))
    assert sorted(c["id"] for c in dev) == [0, 2, 4, 6] and sorted(c["id"] for c in sealed) == [1, 3, 5, 7]
    with pytest.raises(SystemExit, match="date_utc in both"):
        mc.presplit([*clips, {"id": 9, "date_utc": "2024-04-07", "set": "sealed"}], random.Random(1))
    with pytest.raises(SystemExit, match="id in both"):
        mc.presplit([*clips, {"id": 0, "date_utc": "2024-04-08", "set": "sealed"}], random.Random(1))


def test_draw_publishes_no_answer(tmp_path, monkeypatch):
    suite = tmp_path / "suite"
    (suite / "clips").mkdir(parents=True)
    (suite / "sealed").mkdir()
    (suite / "sealed" / "MANIFEST.tsv").write_text("# blob\n")
    (suite / "clips.json").write_text(json.dumps({"clips": [{"clip": "TS20"}]}))
    monkeypatch.setattr(mc, "SUITE", suite)
    monkeypatch.setattr(mc, "decode", lambda path, fs: np.zeros(fs * mc.CLIP_S, np.int16))       # no ffmpeg in CI
    clips = []
    for i in range(4):
        f = tmp_path / f"{i}.flac"
        f.write_bytes(b"clip %d" % i)
        clips.append({"id": f"r{i}", "file": str(f), "kind": "rich", "lat": 40.123 + i, "lon": -83.456,
                      "date_utc": "2024-04-07", "true_start_utc": mc.iso(T0), "clock_uncertainty_s": 1.0, "passes": [],
                      "source": "somewhere", "licence": "CC BY 4.0", "credit": "someone"})
    (tmp_path / "checked.json").write_text(json.dumps(clips))
    mc.main(["draw", str(tmp_path / "checked.json"), "--private", str(tmp_path / "private"), "--dev", "2",
             "--sealed", "2"])
    new = json.loads((suite / "clips.json").read_text())["clips"][1:]
    assert [(c["clip"], c["set"]) for c in new] == [("TS21", "development"), ("TS22", "development"),
                                                   ("TS23", "sealed"), ("TS24", "sealed")]
    assert new[0]["duration_s"] == mc.CLIP_S
    assert set(new[0]) == {"clip", "file", "set", "date_utc", "duration_s", "sample_rate_hz", "channels", "format",
                           "sha256"}
    key = json.loads((tmp_path / "private" / "sealed_key.json").read_text())
    assert [c["clip"] for c in key["clips"]] == ["TS23", "TS24"] and key["clips"][0]["lat"] > 40
    assert "seed" not in json.loads((tmp_path / "private" / "development_key.json").read_text())
    assert (suite / "sealed" / "MANIFEST.tsv").read_text().count("external-curator") == 2


def test_draw_refuses_a_private_folder_in_the_repository(tmp_path):
    with pytest.raises(SystemExit, match="outside the repository"):
        mc.main(["draw", "x.json", "--private", str(mc.REPO / "work"), "--dev", "1", "--sealed", "1"])


def test_grade_counts_right_wrong_and_claims_on_sparse_clips(tmp_path, monkeypatch, capsys):
    clips = [("TS21", "rich"), ("TS22", "rich"), ("TS23", "rich"), ("TS24", "sparse"), ("TS25", "sparse")]
    key = {"clips": [{"clip": c, "kind": k, "lat": 40.0, "lon": -83.0, "true_start_utc": mc.iso(T0)}
                     for c, k in clips]}
    res = [{"clip": "TS21", "lat": 40.001, "lon": -83.0, "verdict": "located"},
           {"clip": "TS22", "lat": 41.0, "lon": -83.0, "verdict": "located by sound alone"},
           {"clip": "TS23", "lat": 40.0, "lon": -83.0, "verdict": "ambiguous: two places"},
           {"clip": "TS24", "lat": 45.0, "lon": -90.0, "verdict": "located"}]
    (tmp_path / "k.json").write_text(json.dumps(key))
    (tmp_path / "r.json").write_text(json.dumps(res))
    monkeypatch.setattr(sys, "argv", ["grade.py", str(tmp_path / "r.json"), "--key", str(tmp_path / "k.json")])
    grade.main()
    out = capsys.readouterr().out
    assert "rich: 3 clips; located 2: 1 right, 1 wrong; ambiguous 1; not located 0" in out
    assert "sparse: 2 clips; located 1: 0 right, 1 wrong; ambiguous 0; not located 1" in out
    assert "a place was claimed for 1 of 2" in out
