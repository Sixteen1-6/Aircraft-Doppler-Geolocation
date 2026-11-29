"""A second range source: eBird checklist frequency per geohash-3 cell and month, from GBIF's map tiles.

For a species s and a month m, two tile requests give k = the number of eBird records of s per cell, and two more
(shared by all species) give n = the number of eBird checklists per cell. k / n is the share of checklists that
report the species: a frequency corrected for where birders go, which the default range model's score is not.

    counts    GBIF ad-hoc occurrence tiles, EOD (the eBird Observation Dataset), country US, years 2015-2025
    effort    GBIF experimental event tiles, same filters (an event of this dataset is one checklist)
    cells     geohash-3, 1.40625 degrees both ways; zoom-1 tiles 1/0/0 and 1/1/0 in EPSG:4326, squareSize 64
    names     the identifier's scientific name as `verbatimScientificName`; if that finds too few US records,
              the GBIF species key of the name; a name the dataset does not know at all is "no range data"

Every response is cached on disk under $FLYOVER_DATA/birdloc/cache/gbif/ and never asked for twice. Requests go
out one at a time with at least a second between them (net.py). Data: CC BY 4.0, DOI 10.15468/aomfnb; cite it
with the access date when a table derived from it is passed on (README.md, "Data sources and licences").

The formulas that turn counts into a map are in score.py (`score_frequency`); the constants are `GbifConfig`.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import time
import urllib.parse
from pathlib import Path

import numpy as np

from birdloc import net, paths

EMPTY_TILE_TEXT = "missing the expected layer"   # body of the HTTP 400 a binned tile with no records answers
LAYER = "occurrence"                             # the event tiles use this layer name too


# ---------------------------------------------------------------------------------------------------------------
# vector tiles: just enough of the Mapbox Vector Tile format to read "total" per binned square


def _varint(buf, i):
    value = shift = 0
    while True:
        byte = buf[i]
        i += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, i
        shift += 7


def _fields(buf):
    """(field number, wire type, value) for every field of one protobuf message."""
    i, n = 0, len(buf)
    while i < n:
        key, i = _varint(buf, i)
        number, wire = key >> 3, key & 7
        if wire == 0:
            value, i = _varint(buf, i)
        elif wire == 2:
            size, i = _varint(buf, i)
            value = buf[i:i + size]
            i += size
        elif wire == 5:
            value = buf[i:i + 4]
            i += 4
        elif wire == 1:
            value = buf[i:i + 8]
            i += 8
        else:
            raise ValueError(f"vector tile: unsupported wire type {wire}")
        yield number, wire, value


def _packed(buf):
    out, i = [], 0
    while i < len(buf):
        value, i = _varint(buf, i)
        out.append(value)
    return out


def _zigzag(v):
    return (v >> 1) ^ -(v & 1)


def _value(buf):
    for number, _, v in _fields(buf):
        if number == 1:
            return bytes(v).decode("utf-8")
        if number == 2:
            return struct.unpack("<f", v)[0]
        if number == 3:
            return struct.unpack("<d", v)[0]
        if number in (4, 5):
            return v
        if number == 6:
            return _zigzag(v)
        if number == 7:
            return bool(v)
    return None


def read_tile(data):
    """The layers of a vector tile: [{"name", "extent", "features": [{"props", "bbox"}]}].

    bbox = (x0, y0, x1, y1) of the feature's geometry in tile pixels (y grows southwards), or None.
    """
    layers = []
    for number, _, layer_buf in _fields(data):
        if number != 3:
            continue
        name, extent, keys, values, features = "", 4096, [], [], []
        for f, _, v in _fields(layer_buf):
            if f == 1:
                name = bytes(v).decode("utf-8")
            elif f == 2:
                features.append(v)
            elif f == 3:
                keys.append(bytes(v).decode("utf-8"))
            elif f == 4:
                values.append(_value(v))
            elif f == 5:
                extent = v
        out = []
        for feature_buf in features:
            tags, geometry = [], []
            for f, _, v in _fields(feature_buf):
                if f == 2:
                    tags = _packed(v)
                elif f == 4:
                    geometry = _packed(v)
            props = {keys[tags[j]]: values[tags[j + 1]] for j in range(0, len(tags), 2)}
            xs, ys, x, y, i = [], [], 0, 0, 0
            while i < len(geometry):
                command, count = geometry[i] & 7, geometry[i] >> 3
                i += 1
                if command in (1, 2):                       # MoveTo, LineTo; ClosePath (7) has no arguments
                    for _ in range(count):
                        x += _zigzag(geometry[i])
                        y += _zigzag(geometry[i + 1])
                        i += 2
                        xs.append(x)
                        ys.append(y)
            out.append({"props": props, "bbox": (min(xs), min(ys), max(xs), max(ys)) if xs else None})
        layers.append({"name": name, "extent": extent, "features": out})
    return layers


def tile_cells(data, tile_x, gcfg):
    """{(ix, iy): total} for one zoom-1 tile. ix, iy number geohash-3 cells from longitude -180 and latitude 90:
    west edge = -180 + ix * cell_deg, north edge = 90 - iy * cell_deg. Empty bytes mean no records."""
    out = {}
    if not data:
        return out
    layers = read_tile(data)
    if [layer["name"] for layer in layers] != [LAYER]:
        raise ValueError(f"GBIF tile: expected one layer {LAYER!r}, found {[layer['name'] for layer in layers]}")
    layer, px = layers[0], gcfg.square_px
    if layer["extent"] != 4096:
        raise ValueError(f"GBIF tile: extent {layer['extent']}, expected 4096")
    per_tile = 4096 // px
    for feature in layer["features"]:
        total = feature["props"].get("total")
        if feature["bbox"] is None or total is None:
            raise ValueError("GBIF tile: a feature without a square or without a total")
        x0, y0, x1, y1 = feature["bbox"]
        if x1 - x0 > px or y1 - y0 > px:
            raise ValueError(f"GBIF tile: a bin of {x1 - x0} x {y1 - y0} pixels, larger than one cell ({px})")
        cx, cy = ((x0 + x1) // 2) // px, ((y0 + y1) // 2) // px
        if not (0 <= cx < per_tile and 0 <= cy < per_tile):
            continue                                        # a bin of the tile next door, drawn in the margin
        key = (tile_x * per_tile + cx, cy)
        out[key] = out.get(key, 0) + int(total)
    return out


# ---------------------------------------------------------------------------------------------------------------
# requests and their cache


class Client:
    """All requests to GBIF go through here: one at a time, cached for good, counted.

    A cached answer is a file named by the SHA-256 of its URL; an empty file is a tile with no records. With
    `offline=True` a request that is not in the cache raises net.NotObtained instead of going out.
    """

    def __init__(self, gcfg, cache_dir=None, offline=False):
        self.gcfg = gcfg
        self.dir = Path(cache_dir) if cache_dir else paths.cache_dir() / "gbif"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.n_requests = 0
        self.n_cached = 0
        self.seconds = 0.0

    # -- URLs ---------------------------------------------------------------------------------------------------

    def _base_filters(self, us=True):
        g = self.gcfg
        filters = {"datasetKey": g.dataset_key, "year": f"{g.year_from},{g.year_to}"}
        if us:
            filters["country"] = g.country
        return filters

    def _url(self, path, params):
        return f"{self.gcfg.api}{path}?{urllib.parse.urlencode(sorted(params.items()))}"

    def tile_url(self, kind, tile_x, filters, month):
        g = self.gcfg
        where = {"occurrence": "occurrence", "event": "experimental/event"}[kind]
        params = {**self._base_filters(), **filters, "month": str(month), "srs": "EPSG:4326", "bin": "square",
                  "squareSize": str(g.square_px)}
        return self._url(f"/v2/map/{where}/adhoc/{g.zoom}/{tile_x}/0.mvt", params)

    def count_url(self, filters, us=True):
        return self._url("/v1/occurrence/search", {**self._base_filters(us), **filters, "limit": "0"})

    def match_url(self, name):
        return self._url("/v1/species/match", {"name": name, "strict": "true", "class": "Aves"})

    # -- fetch --------------------------------------------------------------------------------------------------

    def _fetch(self, url, suffix):
        """The body for url, from the cache or from GBIF. Tiles (.mvt) may be empty; JSON may not."""
        file = self.dir / f"{hashlib.sha256(url.encode('utf-8')).hexdigest()[:32]}{suffix}"
        if file.is_file():
            self.n_cached += 1
            return file.read_bytes()
        if self.offline:
            raise net.NotObtained(f"not in the GBIF cache and offline: {url}")
        t0 = time.time()
        tile = suffix == ".mvt"
        status, body = net.get(url, passthrough=(400,) if tile else ())
        self.n_requests += 1
        self.seconds += time.time() - t0
        if tile and (status == 204 or (status == 400 and EMPTY_TILE_TEXT in body.decode("utf-8", "replace"))):
            body = b""                                   # both mean: no record matches in this tile
        elif status != 200:
            text = body.decode("utf-8", "replace").strip()[:200]
            raise net.NotObtained(f"HTTP {status} from GBIF: {text!r} for {url}")
        elif not body:
            raise net.NotObtained(f"HTTP 200 with an empty body from GBIF for {url}")
        part = file.with_name(file.name + ".part")
        part.write_bytes(body)
        os.replace(part, file)
        with open(self.dir / "requests.tsv", "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\t{status}\t{len(body)}\t{file.name}\t"
                     f"{url}\n")
        return body

    def _json(self, url):
        return json.loads(self._fetch(url, ".json").decode("utf-8"))

    # -- what the method asks for -------------------------------------------------------------------------------

    def tile_counts(self, kind, filters, month):
        """{(ix, iy): total} over both tiles: records (kind "occurrence") or checklists (kind "event")."""
        out = {}
        for tile_x in (0, 1):
            data = self._fetch(self.tile_url(kind, tile_x, filters, month), ".mvt")
            out.update(tile_cells(data, tile_x, self.gcfg))
        return out

    def count(self, filters, us=True):
        """Number of records of the dataset matching the filters, all months of the year window."""
        return int(self._json(self.count_url(filters, us))["count"])

    def dataset(self):
        """GBIF's record of the dataset: title, licence, DOI, and the citation text to pass on with the counts."""
        return self._json(f"{self.gcfg.api}/v1/dataset/{self.gcfg.dataset_key}")

    def species_key(self, name):
        """GBIF's species key for a scientific name, or None. Strict match, birds only."""
        doc = self._json(self.match_url(name))
        if doc.get("matchType") != "EXACT" or doc.get("rank") != "SPECIES" or doc.get("class") != "Aves":
            return None
        return doc.get("speciesKey") or doc.get("usageKey")


def resolve(client, scientific_name):
    """Under which filter the dataset holds a species. Returns {"how", "filter", "us_records", "world_records"}.

    how = verbatim_name       the name itself finds at least min_us_records US records
          gbif_species_key    it does not, but GBIF's key for the name does (a renamed species)
          not_in_search_area  neither does, yet the dataset knows the species elsewhere: it is not a US bird
          none                the dataset does not know the name: no range data, and it is said so
    A zero is never taken silently: a name that finds nothing is checked against the whole dataset first.
    """
    g = client.gcfg
    by_name = {"verbatimScientificName": scientific_name}
    us = client.count(by_name)
    if us >= g.min_us_records:
        return {"how": "verbatim_name", "filter": by_name, "us_records": us, "world_records": None}
    key = client.species_key(scientific_name)
    by_key = {"taxonKey": str(key)} if key else None
    us_key = client.count(by_key) if by_key else 0
    if us_key >= g.min_us_records:
        return {"how": "gbif_species_key", "filter": by_key, "us_records": us_key, "world_records": None}
    world = client.count(by_name, us=False)
    if world < g.min_world_records and by_key:
        world = max(world, client.count(by_key, us=False))
    how = "not_in_search_area" if world >= g.min_world_records else "none"
    return {"how": how, "filter": None, "us_records": max(us, us_key), "world_records": world}


# ---------------------------------------------------------------------------------------------------------------
# geohash-3 cells against the search grid


def cell_index(grid, gcfg):
    """How the search grid sits in the geohash-3 cells.

    Returns a dict: ix0, iy0 (numbers of the first column and row of a rectangle of cells that covers the grid
    with one cell to spare on every side), shape, row and col (per grid cell: its place in that rectangle),
    inside (rectangle cells that hold at least one grid cell), land_km2 (grid land area per rectangle cell), and
    for the interpolation row0, col0 (the cell whose centre is north-west of the grid cell's point) with
    wrow, wcol (how far the point lies towards the next cell centre south and east, 0 to 1).
    """
    x = (grid.lon + 180.0) / gcfg.cell_deg
    y = (90.0 - grid.lat) / gcfg.cell_deg
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    ix0, iy0 = int(ix.min()) - 1, int(iy.min()) - 1
    shape = (int(iy.max()) - iy0 + 2, int(ix.max()) - ix0 + 2)
    row, col = iy - iy0, ix - ix0
    land = np.zeros(shape, dtype=np.float64)
    np.add.at(land, (row, col), grid.area_km2)
    u, v = x - ix0 - 0.5, y - iy0 - 0.5                      # in cells, from the centre of the first column / row
    col0, row0 = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    return {"ix0": ix0, "iy0": iy0, "shape": shape, "row": row, "col": col, "inside": land > 0, "land_km2": land,
            "row0": row0, "col0": col0, "wrow": v - row0, "wcol": u - col0}


def on_grid(values, index):
    """Cell values -> the search grid, by bilinear interpolation between the centres of the four nearest cells.

    A recording can sit at the edge of a 1.4 degree cell; its frequencies are then a mix of both sides. At a
    cell centre the value is the cell's own.
    """
    r, c, wr, wc = index["row0"], index["col0"], index["wrow"], index["wcol"]
    return ((1 - wr) * (1 - wc) * values[r, c] + (1 - wr) * wc * values[r, c + 1]
            + wr * (1 - wc) * values[r + 1, c] + wr * wc * values[r + 1, c + 1])


def to_array(cells, index):
    """{(ix, iy): total} -> float64 array on the rectangle of cell_index; cells outside it are dropped."""
    out = np.zeros(index["shape"], dtype=np.float64)
    for (ix, iy), total in cells.items():
        r, c = iy - index["iy0"], ix - index["ix0"]
        if 0 <= r < out.shape[0] and 0 <= c < out.shape[1]:
            out[r, c] = total
    return out


def frequency(k, n, inside, gcfg):
    """(f, fbar): smoothed checklist frequency per cell, and the frequency over all cells of the search area.

    fbar = sum k / sum n over the cells of the search area.
    A cell with at least min_checklists checklists: f = (k + a * fbar) / (n + a), at most 1.
    A thinner cell: the mean f of those of its 8 neighbours that have enough checklists; fbar if none has.
    """
    n_all = float(n[inside].sum())
    fbar = float(k[inside].sum()) / n_all if n_all > 0 else 0.0
    a = gcfg.prior_checklists
    enough = n >= gcfg.min_checklists
    f = np.where(enough, np.minimum(1.0, (k + a * fbar) / (n + a)), 0.0)
    total = np.zeros_like(f)
    count = np.zeros_like(f)
    fp, ep = np.pad(f, 1), np.pad(enough.astype(np.float64), 1)
    rows, cols = f.shape
    for dr in (0, 1, 2):
        for dc in (0, 1, 2):
            if (dr, dc) != (1, 1):
                total += fp[dr:dr + rows, dc:dc + cols]
                count += ep[dr:dr + rows, dc:dc + cols]
    neighbours = np.where(count > 0, total / np.maximum(count, 1.0), fbar)
    return np.where(enough, f, neighbours), fbar


def checklists(client, month, index):
    """Checklists per cell in a month, on the rectangle of cell_index."""
    return to_array(client.tile_counts("event", {}, month), index)


def frequencies(client, species, month, grid, gcfg, log=None):
    """Checklist frequency on the search grid for a list of species.

    species: [(label, scientific_name), ...]. Returns (f, info, stats): f is float64 (n_cells, len(species)),
    the cells' smoothed frequency interpolated to the grid;
    info[label] = {"how", "us_records", "world_records", "fbar", "month_records"}; a species the dataset does
    not hold for the US gets f = 0 everywhere and fbar = 0.
    """
    t0 = time.time()
    index = cell_index(grid, gcfg)
    n = checklists(client, month, index)
    f = np.zeros((grid.n_cells, len(species)), dtype=np.float64)
    info = {}
    for j, (label, scientific_name) in enumerate(species):
        found = resolve(client, scientific_name)
        entry = {"how": found["how"], "us_records": found["us_records"], "world_records": found["world_records"],
                 "fbar": 0.0, "month_records": 0}
        if found["filter"]:
            k = to_array(client.tile_counts("occurrence", found["filter"], month), index)
            f2, fbar = frequency(k, n, index["inside"], gcfg)
            f[:, j] = on_grid(f2, index)
            entry.update(fbar=fbar, month_records=int(k[index["inside"]].sum()))
        info[label] = entry
        if log:
            log(f"  gbif  {scientific_name}: {entry['how']}, {entry['month_records']:,} records in month {month}")
    stats = {"month": month, "checklists_in_search_area": int(n[index["inside"]].sum()),
             "cells_in_search_area": int(index["inside"].sum()),
             "thin_cells": int((index["inside"] & (n < gcfg.min_checklists)).sum()),
             "requests": client.n_requests, "cached": client.n_cached,
             "request_seconds": round(client.seconds, 2), "seconds": round(time.time() - t0, 2)}
    return f, info, stats


def checklist_map(client, month, grid, gcfg):
    """The map that uses no audio: where that month's checklists were made.

    P(grid cell) = land area of the cell * checklists of its geohash cell / land area of that geohash cell, so a
    geohash cell's share of the map is its share of the checklists. A geohash cell with none counts as one, so
    that no place is impossible. Returns (p, stats).
    """
    index = cell_index(grid, gcfg)
    n = checklists(client, month, index)
    density = np.maximum(n, 1.0) / np.where(index["inside"], index["land_km2"], 1.0)
    p = grid.area_km2 * density[index["row"], index["col"]]
    stats = {"month": month, "checklists_in_search_area": int(n[index["inside"]].sum()),
             "cells_in_search_area": int(index["inside"].sum()),
             "cells_without_checklists": int((index["inside"] & (n < 1)).sum()),
             "requests": client.n_requests, "cached": client.n_cached}
    return p / p.sum(), stats


def source_block(gcfg, stats):
    """What a result records about this range source."""
    return {"name": "gbif", "config": gcfg.as_dict(), "config_sha256": gcfg.sha256(),
            "dataset": "EOD - eBird Observation Dataset, through GBIF", "dataset_doi": gcfg.dataset_doi,
            "licence": "CC BY 4.0", **stats}
