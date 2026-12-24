"""Rebuild the frozen real GBIF tables in this folder (the second range source, `--range gbif`).

    python tests/data/make_frozen_gbif.py [--offline]   (from the bird-locate/ folder; needs the network the
                                                         first time; --offline: from the cache only)

Nothing here is invented: every count is what GBIF answered for the eBird Observation Dataset, for the bird
classes the identifier heard in the Oyster Bay recording and the month it was made in (September). Answers are
read through birdloc.gbif.Client, so they come from its disk cache when they are there. PROVENANCE_GBIF.md is
rewritten with the request filters, the access date, the licence and the citation.
"""
from __future__ import annotations

import csv
import hashlib
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MONTH = 9                             # the development recording was made on 2026-09-08
COUNTED = [                           # the classes whose per-cell counts are frozen: the 12 used classes with
    "Corvus ossifragus_Fish Crow",    # the most evidence, and three southern ones heard with low trust
    "Melospiza melodia_Song Sparrow", "Sterna hirundo_Common Tern", "Larus smithsonianus_American Herring Gull",
    "Pandion haliaetus_Osprey", "Larus delawarensis_Ring-billed Gull", "Tyrannus verticalis_Western Kingbird",
    "Nannus hiemalis_Winter Wren", "Ardea herodias_Great Blue Heron", "Aix sponsa_Wood Duck",
    "Leucophaeus atricilla_Laughing Gull", "Zenaida macroura_Mourning Dove",
    "Dendrocygna autumnalis_Black-bellied Whistling Duck", "Pitangus sulphuratus_Great Kiskadee",
    "Aramus guarauna_Limpkin",
]
TILE_SPECIES = "Pitangus sulphuratus"     # its two September tiles are small enough to keep whole, as hex
OLD_NAME = ("(old name, not a label of the identifier) Cooper's Hawk", "Accipiter cooperii")
# ... the dataset files Cooper's Hawk under Astur cooperii; the old name finds nothing by name or by key
EMPTY_TILE_SPECIES = "Larus glaucescens"  # September: tile 0 has records, tile 1 was answered HTTP 204 (none)


def _write(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    return len(rows), path.stat().st_size


def main():
    sys.path.insert(0, str(HERE.parents[1]))
    from birdloc import gbif, identify, score
    from birdloc.config import DEFAULT as cfg
    from birdloc.config import GBIF_DEFAULT as gcfg
    from birdloc.grid import grid_for

    client = gbif.Client(gcfg, offline="--offline" in sys.argv[1:])
    grid = grid_for(cfg)
    index = gbif.cell_index(grid, gcfg)
    species = identify.summarise(identify.read_detections(HERE / "oyster_bay_detections.csv"), cfg)
    by_label = {s["label"]: s for s in species}
    cand = score.frequency_candidates(species, cfg)

    # 1. names: what the dataset holds under each candidate's name, with every number the rule looked at
    names = []
    found = {}
    for label, sci in [*((lab, by_label[lab]["scientific_name"]) for lab in cand), OLD_NAME]:
        got = gbif.resolve(client, sci)
        found[label] = got
        by_name = {"verbatimScientificName": sci}
        us_name = client.count(by_name)
        key = us_key = world_name = world_key = ""
        if got["how"] != "verbatim_name":
            key = client.species_key(sci) or ""
            us_key = client.count({"taxonKey": str(key)}) if key else ""
        if got["how"] in ("not_in_search_area", "none"):
            world_name = client.count(by_name, us=False)
            if world_name < gcfg.min_world_records and key:
                world_key = client.count({"taxonKey": str(key)}, us=False)
        names.append([label, sci, got["how"], us_name, key, us_key, world_name, world_key])
    n_names = _write(HERE / "gbif_names.csv", ["label", "scientific_name", "how", "us_records_by_name",
                                               "gbif_species_key", "us_records_by_key", "world_records_by_name",
                                               "world_records_by_key"], names)

    # 2. counts per geohash-3 cell: checklists, and records of the chosen classes
    events = client.tile_counts("event", {}, MONTH)
    counts = {label: client.tile_counts("occurrence", found[label]["filter"], MONTH) for label in COUNTED}
    rows = []
    for r in range(index["shape"][0]):
        for c in range(index["shape"][1]):
            cell = (index["ix0"] + c, index["iy0"] + r)
            row = [events.get(cell, 0), *(counts[label].get(cell, 0) for label in COUNTED)]
            if any(row):
                rows.append([*cell, *row])
    n_counts = _write(HERE / f"gbif_m{MONTH:02d}_counts.csv",
                      ["ix", "iy", "checklists", *(by_label[label]["scientific_name"] for label in COUNTED)], rows)

    # 3. two whole tiles as hex, and the search API's count of the same records as a cross-check
    tile_rows = []
    tile_total = 0
    for tile_x in (0, 1):
        url = client.tile_url("occurrence", tile_x, {"verbatimScientificName": TILE_SPECIES}, MONTH)
        data = client._fetch(url, ".mvt")
        tile_total += sum(gbif.tile_cells(data, tile_x, gcfg).values())
        query = url.split("?", 1)[1]
        tile_rows.append([TILE_SPECIES, MONTH, tile_x, len(data), hashlib.sha256(data).hexdigest(), query, data.hex()])
    search_total = client.count({"verbatimScientificName": TILE_SPECIES, "month": str(MONTH)})
    for row in tile_rows:
        row.insert(4, search_total)
    n_tiles = _write(HERE / "gbif_tile_sample.csv", ["scientific_name", "month", "tile_x", "bytes",
                                                     "search_api_count_both_tiles", "sha256", "query", "hex"],
                     tile_rows)
    if tile_total != search_total:
        raise SystemExit(f"tile sum {tile_total} differs from the search count {search_total}")

    # 4. answers exactly as GBIF gave them, for the test server to replay: the species-match replies of every
    #    name the rule looked up by key, and both September tiles of one species whose tile 1 GBIF answered with
    #    HTTP 204 (no records). The HTTP status is the one in the cache's log (requests.tsv).
    logged = {}
    for line in (client.dir / "requests.tsv").read_text(encoding="utf-8").splitlines():
        when, status, _size, _file, url = line.split("\t")
        logged[url] = (when, int(status))
    wanted = [("species_match", client.match_url(row[1]), ".json") for row in names if row[2] != "verbatim_name"]
    wanted += [("tile", client.tile_url("occurrence", x, {"verbatimScientificName": EMPTY_TILE_SPECIES}, MONTH),
                ".mvt") for x in (0, 1)]
    replies = []
    for what, url, suffix in wanted:
        body = client._fetch(url, suffix)
        when, status = logged[url]
        replies.append([what, url.removeprefix(gcfg.api), status, when, len(body), hashlib.sha256(body).hexdigest(),
                        body.hex()])
    n_replies = _write(HERE / "gbif_replies.csv", ["kind", "path_and_query", "http_status", "answered_utc", "bytes",
                                                   "sha256", "hex"], replies)
    statuses = ", ".join(f"HTTP {s}: {sum(r[2] == s for r in replies)}" for s in sorted({r[2] for r in replies}))

    meta = client.dataset()
    cover = meta["temporalCoverages"][0]
    how = {}
    for row in names:
        how[row[2]] = how.get(row[2], 0) + 1
    today = time.strftime("%Y-%m-%d")
    hows = ", ".join(f"{k}: {v}" for k, v in sorted(how.items()))
    lines = [
        "# Provenance of the frozen GBIF tables",
        "",
        "Written by `make_frozen_gbif.py`; do not edit by hand. Every number in these tables is what GBIF answered.",
        "",
        f"- Built: {today} (the access date), command `python tests/data/make_frozen_gbif.py` from `bird-locate/`.",
        f"- Source: GBIF (`{gcfg.api}`), dataset `{gcfg.dataset_key}`, \"{meta['title']}\", DOI {meta['doi']}, "
        f"published {meta['pubDate'][:10]}, records from {cover['start'][:10]} to {cover['end'][:10]}.",
        f"- Licence: CC BY 4.0 (`{meta['license']}`). These tables are derived from the dataset and are passed on "
        "under the same licence, with this citation, which is the one GBIF gives for the dataset:",
        f"  > {meta['citation']['text']}",
        f"- Filters on every request: `datasetKey` as above, `country={gcfg.country}`, "
        f"`year={gcfg.year_from},{gcfg.year_to}`; tiles also `month={MONTH}`, `srs=EPSG:4326`, `bin=square`, "
        f"`squareSize={gcfg.square_px}`, zoom {gcfg.zoom}, tiles x = 0 and 1.",
        f"- Species: the {len(cand)} bird classes with E >= 0.5 in `oyster_bay_detections.csv` (the Oyster Bay hour, "
        f"see PROVENANCE.md). Month {MONTH}: the recording was made on 2026-09-08.",
        f"- Configuration SHA-256 of the GBIF source at build time: `{gcfg.sha256()}`.",
        "- Requests go through `birdloc.gbif.Client`: one at a time, at least 1 s apart, cached on disk. Client name "
        "sent: the generic one in `birdloc/net.py`. No account, key, name or email.",
        "",
        "| File | Rows | Bytes | What |",
        "|---|---|---|---|",
        f"| `gbif_names.csv` | {n_names[0]} | {n_names[1]} | for each of the {len(cand)} classes, and for one old name "
        f"(`{OLD_NAME[1]}`) that the dataset does not know: how the dataset holds it ({hows}), with the record "
        "counts the rule looked at (blank = not asked) |",
        f"| `gbif_m{MONTH:02d}_counts.csv` | {n_counts[0]} | {n_counts[1]} | per geohash-3 cell (`ix`, `iy`: west edge "
        f"= -180 + ix * {gcfg.cell_deg}, north edge = 90 - iy * {gcfg.cell_deg}): eBird checklists in month {MONTH}, "
        f"and records of {len(COUNTED)} classes; cells of the rectangle around CONUS with any count |",
        f"| `gbif_tile_sample.csv` | {n_tiles[0]} | {n_tiles[1]} | the two month-{MONTH} tiles of {TILE_SPECIES} as "
        f"received (hex), with the search API's count of the same records ({search_total}), which the decoded tiles "
        "add up to |",
        f"| `gbif_replies.csv` | {n_replies[0]} | {n_replies[1]} | answers replayed byte for byte by the tests' server "
        f"({statuses}): GBIF's species-match reply for each name the rule looked up by key, and both month-{MONTH} "
        f"tiles of {EMPTY_TILE_SPECIES} (tile 1 answered HTTP 204, no records); with the time each was answered |",
    ]
    text = "\n".join(lines) + "\n"
    with open(HERE / "PROVENANCE_GBIF.md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(text)
    print(f"requests made now: {client.n_requests}; answers from the cache: {client.n_cached}")


if __name__ == "__main__":
    main()
