"""The second range source (`--range gbif`): eBird checklist frequencies through GBIF.

Offline. The numbers are real: GBIF's answers for the bird classes of the Oyster Bay recording in September,
frozen in tests/data/ (PROVENANCE_GBIF.md). A small HTTP server on this machine replays them where the request
code itself is under test; nothing leaves the machine. Hand-written numbers appear only where a test checks the
arithmetic of a formula.
"""
from __future__ import annotations

import csv
import dataclasses
import hashlib
import http.server
import json
import threading
import time
import urllib.parse

import numpy as np
import pytest
from conftest import DATA, OYSTER_BAY, OYSTER_BAY_DATE

from birdloc import cases, cli, gbif, grade, identify, net, paths, pipeline, report, score
from birdloc.config import DEFAULT, GBIF_DEFAULT
from birdloc.grid import grid_for, haversine_km

MONTH = 9
V01_SHA = "29e77938847fedf39f28fb3697976b8fed0f6f6f6da3423a4e78e7022a96e0b4"
EMPTY_400 = "Tile is missing the expected layer: occurrence"   # the text GBIF sends (gbif.EMPTY_TILE_TEXT)


def _rows(name):
    with open(DATA / name, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


NAMES = _rows("gbif_names.csv")
COUNTS = _rows("gbif_m09_counts.csv")
TILES = _rows("gbif_tile_sample.csv")
REPLIES = {r["path_and_query"]: r for r in _rows("gbif_replies.csv")}      # GBIF's own answers, byte for byte
COUNTED = [c for c in COUNTS[0] if c not in ("ix", "iy", "checklists")]      # scientific names with frozen counts


def _cells(column):
    return {(int(r["ix"]), int(r["iy"])): int(r[column]) for r in COUNTS if int(r[column])}


# ---------------------------------------------------------------------------------------------------------------
# a server on this machine that answers like GBIF, from the frozen tables


class _Gbif(http.server.BaseHTTPRequestHandler):
    seen = None

    def log_message(self, *args):
        pass

    def _send(self, status, body=b"", kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        self.seen.append((url.path, q, self.headers.get("User-Agent")))
        name, key = q.get("verbatimScientificName"), q.get("taxonKey")
        if self.path in REPLIES:                                  # replayed as GBIF answered, status included
            row = REPLIES[self.path]
            kind = "application/x-protobuf" if url.path.endswith(".mvt") else "application/json"
            return self._send(int(row["http_status"]), bytes.fromhex(row["hex"]), kind)
        if url.path == "/v1/species/match":
            return self._send(404, b'{"error": "no frozen reply for this name"}')
        if url.path == "/v1/occurrence/search":
            row = next((r for r in NAMES if (name and r["scientific_name"] == name)
                        or (key and r["gbif_species_key"] == key)), None)
            column = ("us" if q.get("country") == "US" else "world") + "_records_by_" + ("name" if name else "key")
            if row is None or row[column] == "":
                return self._send(404, b'{"error": "not in the frozen table"}')
            return self._send(200, json.dumps({"count": int(row[column])}).encode())
        if url.path.endswith(".mvt"):
            tile_x = url.path.split("/")[-2]
            if name == "empty-400":
                # GBIF's other way of saying "no records here". The status is real (it answered HTTP 400 twice in the
                # test run, e.g. Auriparus flaviceps, January, tile 1), but the client keeps no body, so the text
                # sent here is the one quoted in the README, under a name that is obviously not a species.
                return self._send(400, EMPTY_400.encode(), "text/plain")
            if name == "broken":
                return self._send(400, b"Invalid request: some other problem", "text/plain")
            if name == "busy" and sum(s[1].get("verbatimScientificName") == "busy" for s in self.seen) == 1:
                return self._send(429)
            row = next((r for r in TILES if r["tile_x"] == tile_x), None)
            if name in (TILES[0]["scientific_name"], "busy") and row:
                return self._send(200, bytes.fromhex(row["hex"]), "application/x-protobuf")
        return self._send(404, b"not served")


@pytest.fixture
def server(monkeypatch):
    handler = type("Handler", (_Gbif,), {"seen": []})
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setattr(net, "MIN_GAP_S", 0.0)                   # no pause needed for this machine
    yield f"http://127.0.0.1:{httpd.server_address[1]}", handler.seen
    httpd.shutdown()
    httpd.server_close()


class FrozenClient(gbif.Client):
    """The real client, except that per-cell counts come from the frozen table instead of tiles."""

    def tile_counts(self, kind, filters, month):
        assert month == MONTH
        if kind == "event":
            return _cells("checklists")
        name = filters.get("verbatimScientificName") or next(
            r["scientific_name"] for r in NAMES if r["gbif_species_key"] == filters["taxonKey"])
        return _cells(name)


@pytest.fixture
def client(server, tmp_path):
    return FrozenClient(dataclasses.replace(GBIF_DEFAULT, api=server[0]), cache_dir=tmp_path / "gbif-cache")


def _species():
    """The Oyster Bay hour, keeping of the bird candidates only those whose counts are frozen (15) and the
    three classes the dataset does not report in the US."""
    species = identify.summarise(identify.read_detections(DATA / "oyster_bay_detections.csv"), DEFAULT)
    keep = set(COUNTED) | {r["scientific_name"] for r in NAMES if r["how"] == "not_in_search_area"}
    cand = set(score.frequency_candidates(species, DEFAULT))
    return [s for s in species if s["label"] not in cand or s["scientific_name"] in keep]


@pytest.fixture(scope="module")
def grid():
    return grid_for(DEFAULT)


# ---------------------------------------------------------------------------------------------------------------
# constants


def test_constants_are_frozen_and_the_default_configuration_is_untouched():
    g = GBIF_DEFAULT
    assert DEFAULT.sha256() == V01_SHA
    assert (g.dataset_key, g.dataset_doi) == ("4fa7b334-ce0d-4e88-aaae-2e0c138d049e", "10.15468/aomfnb")
    assert g.country == "US"
    assert (g.year_from, g.year_to, g.zoom, g.square_px, g.cell_deg, g.period) == (2015, 2025, 1, 64, 1.40625, "month")
    assert (g.prior_checklists, g.min_checklists, g.tau) == (20.0, 30, 0.5)
    assert (g.fbar_min, g.in_range_freq, g.min_us_records, g.min_world_records) == (1e-5, 0.003, 100, 100)
    assert g.square_px / 4096 * 90 == g.cell_deg                 # one bin of a zoom-1 tile is one geohash-3 cell
    with pytest.raises(dataclasses.FrozenInstanceError):
        g.tau = 1.0
    assert len(g.sha256()) == 64 and g.sha256() != dataclasses.replace(g, tau=1.0).sha256()
    assert "gbif" in pipeline.RANGE_SOURCES and pipeline.RANGE_SOURCES == cli.RANGE_SOURCES
    assert pipeline.RANGE_SOURCES[0] == "geomodel"               # the default


# ---------------------------------------------------------------------------------------------------------------
# tiles


def test_real_tiles_decode_to_the_count_the_search_api_gives():
    cells = {}
    for row in TILES:
        data = bytes.fromhex(row["hex"])
        assert len(data) == int(row["bytes"]) and hashlib.sha256(data).hexdigest() == row["sha256"]
        layers = gbif.read_tile(data)
        assert [(layer["name"], layer["extent"]) for layer in layers] == [("occurrence", 4096)]
        for f in layers[0]["features"]:
            x0, y0, x1, y1 = f["bbox"]
            assert (x1 - x0, y1 - y0) == (64, 64) and x0 % 64 == 0 and y0 % 64 == 0      # whole geohash-3 cells
        cells.update(gbif.tile_cells(data, int(row["tile_x"]), GBIF_DEFAULT))
    assert sum(cells.values()) == int(TILES[0]["search_api_count_both_tiles"]) == 9621
    assert cells == _cells(TILES[0]["scientific_name"])          # the counts table was built from the same tiles
    # Great Kiskadee in the US is a bird of the lower Rio Grande: the busiest cell is the one holding Brownsville
    (ix, iy), top = max(cells.items(), key=lambda kv: kv[1])
    west, north = -180 + ix * 1.40625, 90 - iy * 1.40625
    assert (ix, iy, top) == (58, 45, 6076)
    assert west <= -97.5 < west + 1.40625 and north - 1.40625 <= 25.9 < north


def test_a_tile_that_is_not_what_is_expected_is_refused():
    data = bytes.fromhex(TILES[0]["hex"])
    assert gbif.tile_cells(b"", 0, GBIF_DEFAULT) == {}
    with pytest.raises(ValueError, match="expected one layer"):
        gbif.tile_cells(data.replace(b"occurrence", b"occurrencX"), 0, GBIF_DEFAULT)
    with pytest.raises(ValueError, match="larger than one cell"):
        gbif.tile_cells(data, 0, dataclasses.replace(GBIF_DEFAULT, square_px=32))


# ---------------------------------------------------------------------------------------------------------------
# requests, the cache, and GBIF's two empty answers


def test_requests_are_cached_and_carry_only_the_filters(server, tmp_path):
    base, seen = server
    c = gbif.Client(dataclasses.replace(GBIF_DEFAULT, api=base), cache_dir=tmp_path / "cache")
    name = TILES[0]["scientific_name"]
    cells = c.tile_counts("occurrence", {"verbatimScientificName": name}, MONTH)
    assert sum(cells.values()) == 9621 and (c.n_requests, c.n_cached) == (2, 0)
    assert [s[0] for s in seen] == ["/v2/map/occurrence/adhoc/1/0/0.mvt", "/v2/map/occurrence/adhoc/1/1/0.mvt"]
    assert seen[0][1] == {"datasetKey": GBIF_DEFAULT.dataset_key, "country": "US", "year": "2015,2025", "month": "9",
                          "srs": "EPSG:4326", "bin": "square", "squareSize": "64", "verbatimScientificName": name}
    assert all(s[2] == net.USER_AGENT for s in seen)
    # the query is the one the frozen tile was fetched with
    assert c.tile_url("occurrence", 0, {"verbatimScientificName": name}, MONTH).split("?")[1] == TILES[0]["query"]
    assert c.tile_counts("occurrence", {"verbatimScientificName": name}, MONTH) == cells
    assert len(seen) == 2 and (c.n_requests, c.n_cached) == (2, 2)          # second time: no request at all
    again = gbif.Client(c.gcfg, cache_dir=tmp_path / "cache", offline=True)
    assert again.tile_counts("occurrence", {"verbatimScientificName": name}, MONTH) == cells
    with pytest.raises(net.NotObtained, match="not in the GBIF cache and offline"):
        again.count({"verbatimScientificName": name})
    log = (tmp_path / "cache" / "requests.tsv").read_text(encoding="utf-8").splitlines()
    assert len(log) == 2 and all(line.split("\t")[1] == "200" for line in log)
    assert c.tile_url("event", 1, {}, 5).startswith(f"{base}/v2/map/experimental/event/adhoc/1/1/0.mvt?")


def test_both_empty_answers_mean_zero_and_other_refusals_are_errors(server, tmp_path, monkeypatch):
    base, seen = server
    c = gbif.Client(dataclasses.replace(GBIF_DEFAULT, api=base), cache_dir=tmp_path / "cache")
    # GBIF's real answers for Glaucous-winged Gull in September: records in tile 0, HTTP 204 for tile 1, which
    # means no records there and is cached as an empty tile
    gull = {"verbatimScientificName": "Larus glaucescens"}
    tile0 = bytes.fromhex(REPLIES[c.tile_url("occurrence", 0, gull, MONTH).removeprefix(base)]["hex"])
    tile1 = REPLIES[c.tile_url("occurrence", 1, gull, MONTH).removeprefix(base)]
    assert len(tile0) == 4275 and (tile1["http_status"], tile1["bytes"]) == ("204", "0")
    cells = c.tile_counts("occurrence", gull, MONTH)
    assert cells and cells == gbif.tile_cells(tile0, 0, GBIF_DEFAULT)          # everything comes from tile 0
    assert c.tile_counts("occurrence", gull, MONTH) == cells and len(seen) == 2
    assert sorted(f.stat().st_size for f in (tmp_path / "cache").glob("*.mvt")) == [0, 4275]
    # HTTP 400 "missing the expected layer" on both tiles: no records, cached as such
    assert c.tile_counts("occurrence", {"verbatimScientificName": "empty-400"}, MONTH) == {}
    assert len(seen) == 4 and sorted(f.stat().st_size for f in (tmp_path / "cache").glob("*.mvt")) == [0, 0, 0, 4275]
    # any other HTTP 400 is not obtained, with the server's own words, and nothing is cached for it
    with pytest.raises(net.NotObtained, match="HTTP 400 from GBIF: 'Invalid request: some other problem'"):
        c.tile_counts("occurrence", {"verbatimScientificName": "broken"}, MONTH)
    assert len(list((tmp_path / "cache").glob("*.mvt"))) == 4
    # HTTP 429 is waited out and asked again
    waits = []
    monkeypatch.setattr(net.time, "sleep", waits.append)
    assert sum(c.tile_counts("occurrence", {"verbatimScientificName": "busy"}, MONTH).values()) == 9621
    assert waits == [2.0] and [s[1]["verbatimScientificName"] for s in seen[-3:]] == ["busy"] * 3


def test_the_pause_between_requests_is_at_least_a_second():
    assert net.MIN_GAP_S >= 1.0 and 429 in net.RETRY_STATUS


# ---------------------------------------------------------------------------------------------------------------
# names


def test_how_the_dataset_holds_a_name(client, server):
    _, seen = server
    crow = gbif.resolve(client, "Corvus ossifragus")
    assert crow == {"how": "verbatim_name", "filter": {"verbatimScientificName": "Corvus ossifragus"},
                    "us_records": 2932709, "world_records": None}
    assert len(seen) == 1                                                    # one request settles a found name
    wren = gbif.resolve(client, "Nannus hiemalis")                           # the dataset uses another genus
    assert (wren["how"], wren["filter"], wren["us_records"]) == ("gbif_species_key", {"taxonKey": "7340825"}, 655722)
    woodpecker = gbif.resolve(client, "Dryocopus martius")                   # a European bird, never in the US
    assert (woodpecker["how"], woodpecker["filter"]) == ("not_in_search_area", None)
    assert (woodpecker["us_records"], woodpecker["world_records"]) == (0, 156459)
    # an old name the dataset does not know (it files Cooper's Hawk under Astur): said so, not taken as zero
    old = gbif.resolve(client, "Accipiter cooperii")
    assert old == {"how": "none", "filter": None, "us_records": 0, "world_records": 0}
    # every bird class of the development recording was found under its own name or its key, or is not a US bird
    hows = [r["how"] for r in NAMES[:-1]]
    assert len(hows) == 43 and hows.count("verbatim_name") == 39 and "none" not in hows
    for r in NAMES[:-1]:
        assert gbif.resolve(client, r["scientific_name"])["how"] == r["how"], r["label"]


# ---------------------------------------------------------------------------------------------------------------
# cells, frequency, interpolation


def test_geohash_cells_against_the_grid(grid):
    index = gbif.cell_index(grid, GBIF_DEFAULT)
    assert int(index["inside"].sum()) == 484 and index["land_km2"].sum() == pytest.approx(grid.total_area_km2)
    west = -180 + (index["ix0"] + index["col"]) * 1.40625
    north = 90 - (index["iy0"] + index["row"]) * 1.40625
    assert np.all((west <= grid.lon) & (grid.lon < west + 1.40625))
    assert np.all((north - 1.40625 < grid.lat) & (grid.lat <= north))
    # a margin of one cell all round, so every grid point has four cell centres around it
    assert not index["inside"][0].any() and not index["inside"][-1].any()
    assert not index["inside"][:, 0].any() and not index["inside"][:, -1].any()
    assert index["row0"].min() >= 0 and index["row0"].max() + 1 < index["shape"][0]
    assert index["col0"].min() >= 0 and index["col0"].max() + 1 < index["shape"][1]
    assert index["wrow"].min() >= 0 and index["wrow"].max() < 1 and index["wcol"].min() >= 0 and index["wcol"].max() < 1
    # interpolation reproduces a constant and a field that is linear in longitude and latitude
    assert np.allclose(gbif.on_grid(np.full(index["shape"], 0.25), index), 0.25)
    rows, cols = np.indices(index["shape"])
    centre_lon = -180 + (index["ix0"] + cols + 0.5) * 1.40625
    centre_lat = 90 - (index["iy0"] + rows + 0.5) * 1.40625
    assert np.allclose(gbif.on_grid(centre_lon, index), grid.lon)
    assert np.allclose(gbif.on_grid(centre_lat, index), grid.lat)
    # Oyster Bay is in cell (75, 34), a tenth of a degree from its southern edge
    r, c = 34 - index["iy0"], 75 - index["ix0"]
    cell = grid.cell_of(*OYSTER_BAY)
    assert (index["row"][cell], index["col"][cell]) == (r, c) and index["row0"][cell] == r


def test_frequency_on_real_counts(grid):
    g = GBIF_DEFAULT
    index = gbif.cell_index(grid, g)
    n = gbif.to_array(_cells("checklists"), index)
    k = gbif.to_array(_cells("Corvus ossifragus"), index)
    f, fbar = gbif.frequency(k, n, index["inside"], g)
    assert int(n[index["inside"]].sum()) == 4743879 and fbar == pytest.approx(k[index["inside"]].sum() / 4743879)
    assert f.min() >= 0.0 and f.max() <= 1.0
    # a cell with plenty of checklists: (k + 20 fbar) / (n + 20). Oyster Bay's: 2,947 Fish Crow records on 91,530
    r, c = 34 - index["iy0"], 75 - index["ix0"]
    assert (k[r, c], n[r, c]) == (2947, 91530)
    assert f[r, c] == pytest.approx((2947 + 20 * fbar) / (91530 + 20)) and f[r, c] == pytest.approx(0.0322, abs=1e-4)
    # the thin cells of the search area take the mean of their neighbours that have enough checklists
    thin = np.argwhere(index["inside"] & (n < g.min_checklists))
    assert len(thin) == 2
    for r, c in thin:
        around = [(r + dr, c + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]
        good = [f[p] for p in around if n[p] >= g.min_checklists]
        assert good and f[r, c] == pytest.approx(np.mean(good))
    # a species with no record anywhere has frequency zero everywhere
    zero, zbar = gbif.frequency(np.zeros_like(n), n, index["inside"], g)
    assert zbar == 0.0 and not zero.any()


def test_frequency_arithmetic_by_hand():
    g = GBIF_DEFAULT
    n = np.array([[100.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 60.0]])
    k = np.array([[30.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 70.0]])     # 70 records on 60 checklists: capped
    inside = np.ones((3, 3), dtype=bool)
    f, fbar = gbif.frequency(k, n, inside, g)
    assert fbar == pytest.approx(100 / 160)
    assert f[0, 0] == pytest.approx((30 + 20 * 0.625) / 120) and f[2, 2] == 1.0
    assert f[1, 1] == pytest.approx((f[0, 0] + 1.0) / 2)                     # two neighbours with enough checklists
    assert f[0, 1] == pytest.approx(f[0, 0]) and f[2, 1] == pytest.approx(1.0)
    assert f[0, 2] == pytest.approx(fbar) and f[2, 0] == pytest.approx(fbar)  # no such neighbour: the overall mean
    # likelihood: flat for q = 0, f / b for q = 1, and its mean under the prior is 1 for any q
    freq = np.array([0.0, 0.1, 0.3])
    area = np.array([1.0, 1.0, 2.0])
    b = float(score.mean_frequency(freq[:, None], area)[0])
    assert b == pytest.approx(0.175)
    assert np.allclose(score.frequency_likelihood(0.0, freq, b), 1.0)
    assert np.allclose(score.frequency_likelihood(1.0, freq, b), freq / b)
    for q in (0.2, 0.6, 0.95):
        assert (area / area.sum()) @ score.frequency_likelihood(q, freq, b) == pytest.approx(1.0)
    assert score.frequency_likelihood(0.6, 0.0, b) == pytest.approx(0.4)     # the penalty for "absent" is bounded


# ---------------------------------------------------------------------------------------------------------------
# the development recording, scored with the frozen counts


@pytest.fixture
def scored(client, grid):
    species = _species()
    cand = score.frequency_candidates(species, DEFAULT)
    by_label = {s["label"]: s for s in species}
    f, info, stats = gbif.frequencies(client, [(lab, by_label[lab]["scientific_name"]) for lab in cand], MONTH, grid,
                                      GBIF_DEFAULT)
    res = score.score_frequency(species, info, cand, f, grid.area_km2, grid.lat, grid.lon, DEFAULT, GBIF_DEFAULT)
    return {"species": species, "cand": cand, "f": f, "info": info, "stats": stats, "res": res}


def test_development_recording_with_checklist_frequencies(scored, grid):
    res, info, stats = scored["res"], scored["info"], scored["stats"]
    assert len(scored["cand"]) == 18 and stats["month"] == 9 and stats["cells_in_search_area"] == 484
    assert stats["checklists_in_search_area"] == 4743879 and stats["thin_cells"] == 2
    status = {row["scientific_name"]: row for row in res["species"]}
    # the three classes that set E0 are the same three the range model sets aside
    controls = sorted(n for n, row in status.items() if row["status"] == "not_expected_in_search_area")
    assert controls == ["Dryocopus martius", "Larus michahellis", "Myiarchus swainsoni"]
    assert res["e0"] == pytest.approx(1.2476) and res["e_ctrl"] == pytest.approx(1.2476)
    assert len(res["used_labels"]) == 15 and res["alpha"] == 0.5 and res["s_q"] is None
    assert status["Nannus hiemalis"]["range_join"] == "gbif_species_key"
    assert status["Corvus ossifragus"]["q"] == pytest.approx(0.9454, abs=1e-4)
    index = gbif.cell_index(grid, GBIF_DEFAULT)
    crows = gbif.to_array(_cells("Corvus ossifragus"), index)
    assert info["Corvus ossifragus_Fish Crow"]["month_records"] == crows[index["inside"]].sum() == 141064
    assert crows.sum() == 141092                                 # 28 more in the margin cells, outside the grid
    assert {row["status"] for row in res["species"]} == {"used", "rejected", "not_scored",
                                                         "not_expected_in_search_area"}
    p = res["p_cells"]
    assert p.shape == (grid.n_cells,) and p.sum() == pytest.approx(1.0) and p.min() > 0
    assert res["verdict"] == "region" and not res["conflict"]["flagged"]
    # where the true place stands (15 of the 34 used classes; the whole run is in the README)
    cell = grid.cell_of(*OYSTER_BAY)
    stats_true = score.rank_stats(p, grid.area_km2, cell, DEFAULT)
    best = res["best"]["cell_index"]
    error_km = float(haversine_km(*OYSTER_BAY, grid.lat[best], grid.lon[best]))
    assert stats_true["m_denser"] < 0.9                                      # inside the 90 % region
    assert stats_true["a"] < 0.01 and error_km < 250
    assert res["regions"]["90"]["share_of_conus"] < 0.10
    got = (round(error_km), round(100 * stats_true["a"], 2), round(100 * res["regions"]["90"]["share_of_conus"], 1))
    assert got == PINNED


PINNED = (180, 0.11, 6.0)   # km to the true place, area rank %, 90 % region as % of CONUS (15 classes)


def test_properties_of_the_frequency_posterior(scored, grid):
    species, cand, f, info = scored["species"], scored["cand"], scored["f"], scored["info"]
    area = grid.area_km2
    used = scored["res"]["used_labels"]
    idx = [cand.index(lab) for lab in used]
    q = np.array([row["q"] for row in scored["res"]["species"] if row["status"] == "used"])
    b = score.mean_frequency(f[:, idx], area)
    p, out = score.frequency_posterior(f[:, idx], q, b, area, GBIF_DEFAULT)
    assert np.allclose(p[0], scored["res"]["p_cells"])
    # a species that is not believed at all changes nothing
    p0, _ = score.frequency_posterior(np.column_stack([f[:, idx], f[:, idx[0]]]), np.append(q, 0.0),
                                      np.append(b, b[0]), area, GBIF_DEFAULT)
    assert np.allclose(p0, p)
    # no species: the map is the prior
    flat, _ = score.frequency_posterior(f[:, :0], np.zeros(0), np.zeros(0), area, GBIF_DEFAULT)
    assert np.allclose(flat[0], grid.prior)
    # tau = 1 is sharper than tau = 0.5: a smaller 90 % region
    sharp, _ = score.frequency_posterior(f[:, idx], q, b, area, dataclasses.replace(GBIF_DEFAULT, tau=1.0))
    assert (score.region(sharp[0], area, 0.9, DEFAULT)[2] < score.region(p[0], area, 0.9, DEFAULT)[2])
    # out-of-range count: at Oyster Bay the three southern classes and Western Kingbird are below 0.3 % of checklists
    cell = grid.cell_of(*OYSTER_BAY)
    low = sorted(lab.split("_")[1] for lab, k in zip(used, idx) if f[cell, k] < GBIF_DEFAULT.in_range_freq)
    assert low == ["Black-bellied Whistling Duck", "Great Kiskadee", "Limpkin", "Western Kingbird"]
    assert out[0, cell] == 4
    # a name the dataset does not know is listed as no range data and is not a control
    info2 = {**info, cand[0]: {**info[cand[0]], "how": "none", "fbar": 0.0}}
    rows, e0, _ = score.classify_frequency(species, info2, dict(zip(cand, score.mean_frequency(f, area).tolist())),
                                           DEFAULT, GBIF_DEFAULT)
    assert next(r for r in rows if r["label"] == cand[0])["status"] == "no_range_data" and e0 == pytest.approx(1.2476)


def test_a_run_folder_and_its_grading(client, grid, tmp_path, capsys):
    species = _species()
    out = tmp_path / "run"
    out.mkdir()
    identify.write_detections(out / "detections.csv", identify.read_detections(DATA / "oyster_bay_detections.csv"))
    result = pipeline._locate_gbif(out, DEFAULT, "oyster_bay_48k_mono.wav", OYSTER_BAY_DATE,
                                   {"audio_sha256": None, "duration_s": None}, species, grid, {"identify": 0.0},
                                   time.time(), True, False, False, lambda *_: None, client,
                                   client.gcfg)
    report.write_json(out / "result.json", result)
    text = (out / "result.json").read_text(encoding="utf-8")
    for word in ("truth", '"error_km"', "Users", ":" + chr(92), "/" + "home/", "40.876"):
        assert word not in text, word
    src = result["range_source"]
    assert (src["name"], src["dataset_doi"], src["licence"]) == ("gbif", "10.15468/aomfnb", "CC BY 4.0")
    assert src["month"] == 9
    assert src["config"]["tau"] == 0.5 and len(src["config_sha256"]) == 64
    assert src["names"]["Nannus hiemalis_Winter Wren"]["how"] == "gbif_species_key"
    assert result["tool"]["config_sha256"] == V01_SHA and result["status"] == "ok"
    assert result["trust"] == {"E0": 1.2476, "E_ctrl": 1.2476, "alpha": 0.5, "S_q": None}
    assert result["models"]["geo_file"] is None and result["input"]["mode"] == "date_known"
    assert {"range", "score", "total"} <= set(result["timing_s"]) and result["range_stats"]["month"] == 9
    used = np.load(out / "range_used.npy")
    assert used.dtype == np.float32 and used.shape == (grid.n_cells, 15)
    g = grade.grade_run(out, *OYSTER_BAY)
    assert g["status"] == "ok" and g["inside"]["90"] and g["error_km"] < g["baseline_error_km"]
    at_truth = {s["label"].split("_")[1]: s for s in g["species_at_truth"]}
    assert len(at_truth) == 15 and at_truth["Fish Crow"]["in_range"] and not at_truth["Limpkin"]["in_range"]
    assert at_truth["Fish Crow"]["f"] == pytest.approx(float(used[g["truth"]["cell_index"], 0]), rel=1e-3)
    bands = grade.q_band_table([g])
    assert sum(b["n_species"] for b in bands) == 15 and sum(b["n_in_range"] for b in bands) == 11
    capsys.readouterr()


def test_the_default_source_writes_no_range_source_block(frozen, tmp_path):
    species = identify.summarise(frozen.rows, frozen.cfg)
    cand = score.candidates(species, frozen.joined, frozen.cfg)
    cols = [frozen.cand.index(lab) for lab in cand]
    result = pipeline.assemble(tmp_path, frozen.cfg, "a.wav", OYSTER_BAY_DATE, {}, species, frozen.joined, cand,
                               frozen.r[:, :, cols], frozen.grid, {}, time.time(), {}, {}, make_map=False,
                               log=lambda *_: None)
    assert "range_source" not in result and np.load(tmp_path / "range_used.npy").dtype == np.float16


# ---------------------------------------------------------------------------------------------------------------
# the map that uses no audio


def test_checklist_map_is_where_the_checklists_are(client, grid):
    p, stats = gbif.checklist_map(client, MONTH, grid, GBIF_DEFAULT)
    # one cell of the search area had no checklist that September; it counts as one, so no place is impossible
    assert p.sum() == pytest.approx(1.0) and p.min() > 0 and stats["cells_without_checklists"] == 1
    index = gbif.cell_index(grid, GBIF_DEFAULT)
    n = gbif.to_array(_cells("checklists"), index)
    share = np.zeros(index["shape"])
    np.add.at(share, (index["row"], index["col"]), p)
    counted = np.maximum(n[index["inside"]], 1.0)
    assert np.allclose(share[index["inside"]], counted / counted.sum())
    # the geohash cell with the most September checklists in the search area
    r, c = np.unravel_index(np.argmax(np.where(index["inside"], n, 0)), n.shape)
    assert (int(c) + index["ix0"], int(r) + index["iy0"]) == BUSIEST


BUSIEST = (74, 35)          # longitude -75.94 to -74.53, latitude 39.375 to 40.78: Philadelphia and New Jersey


def test_baseline_cases_writes_gradeable_runs(client, tmp_path, monkeypatch, capsys):
    manifest = tmp_path / "cases.json"
    case = {"id": "DEV1", "source": {"kind": "url", "url": "https://example.org/a.mp3"}, "bytes": 1, "sha256": "0" * 64,
            "ext": ".mp3", "date": OYSTER_BAY_DATE}
    manifest.write_text(json.dumps({"schema": "birdloc.cases/1", "cases": [case]}), encoding="utf-8")
    monkeypatch.setattr(paths, "CASES_FILE", manifest)
    assert cases.baseline_cases([], runs_dir=tmp_path / "base", client=client, gcfg=client.gcfg) == 0
    result = json.loads((tmp_path / "base" / "DEV1" / "result.json").read_text(encoding="utf-8"))
    assert result["verdict"] == "checklist_baseline" and result["n_species_used"] == 0
    assert result["input"] == {"case_id": "DEV1", "audio_file": None, "date": OYSTER_BAY_DATE,
                               "mode": "checklist_baseline"}
    g = grade.grade_run(tmp_path / "base" / "DEV1", *OYSTER_BAY)
    assert g["status"] == "ok" and g["species_at_truth"] is None and 0 <= g["area_rank"] <= 1
    assert set(g["inside"]) == {"50", "90"} and g["regions"]["90"]["share_of_conus"] < 0.9
    capsys.readouterr()


# ---------------------------------------------------------------------------------------------------------------
# command line


def test_the_gbif_source_needs_the_date(tmp_path, capsys):
    wav = tmp_path / "x.wav"
    wav.write_bytes(b"")
    assert cli.main(["locate", str(wav), "--no-date", "--range", "gbif", "--out", str(tmp_path / "o")]) == 1
    result = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "failed" and "the gbif range source needs the date" in result["error"]
    assert result["range_source"] == {"name": "gbif"}
    assert cli.main(["run-cases", "--no-date", "--range", "gbif"]) == 1
    with pytest.raises(SystemExit) as exc:
        cli.main(["locate", str(wav), "--date", OYSTER_BAY_DATE, "--range", "ebird"])
    assert exc.value.code == 2
    capsys.readouterr()


def test_run_folders_of_the_two_sources_are_kept_apart(tmp_path, monkeypatch):
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path))
    default = cases.default_runs_dir(False).relative_to(tmp_path).as_posix()
    other = cases.default_runs_dir(False, range_source="gbif").relative_to(tmp_path).as_posix()
    assert (default, other) == ("work/birdloc/runs/v0.1/date_known", "work/birdloc/runs/v0.1-gbif/date_known")
