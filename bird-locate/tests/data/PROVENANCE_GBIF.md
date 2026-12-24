# Provenance of the frozen GBIF tables

Written by `make_frozen_gbif.py`; do not edit by hand. Every number in these tables is what GBIF answered.

- Built: 2026-11-29 (the access date), command `python tests/data/make_frozen_gbif.py` from `bird-locate/`.
- Source: GBIF (`https://api.gbif.org`), dataset `4fa7b334-ce0d-4e88-aaae-2e0c138d049e`, "EOD – eBird Observation Dataset", DOI 10.15468/aomfnb, published 2026-10-01, records from 1800-01-01 to 2025-12-31.
- Licence: CC BY 4.0 (`http://creativecommons.org/licenses/by/4.0/legalcode`). These tables are derived from the dataset and are passed on under the same licence, with this citation, which is the one GBIF gives for the dataset:
  > Imani J, Audette C, Auer T, Barker S, Barry J, Charnoky M, Crowley C, Curtis J, Davies I, Davis C, Diaz R, Feinberg S, Fink D, Ganger J, Garrett J, Hanks C, Hayes M, Hochachka W, Iliff M, Jordan A, Ligocki S, Long T, Morris W, Morrow S, Oldham L, Padilla Obregon F, Robinson O, Rodewald A, Schloss M, Sims B, Smith A, Smith J, Smith M, Stillman A, Stokowski M, Strimas-Mackey M, Sullivan B, Tedeschi A, Weber D, Wolf H, Wood C (2026). EOD – eBird Observation Dataset. Cornell Lab of Ornithology. Sampling event dataset https://doi.org/10.15468/aomfnb accessed via GBIF.org on 2026-11-29.
- Filters on every request: `datasetKey` as above, `country=US`, `year=2015,2025`; tiles also `month=9`, `srs=EPSG:4326`, `bin=square`, `squareSize=64`, zoom 1, tiles x = 0 and 1.
- Species: the 43 bird classes with E >= 0.5 in `oyster_bay_detections.csv` (the Oyster Bay hour, see PROVENANCE.md). Month 9: the recording was made on 2026-09-08.
- Configuration SHA-256 of the GBIF source at build time: `94189c72ae9b9488d6c1dd166e1e6b54fc8765f3bb93e1135478bc5dd4a8af84`.
- Requests go through `birdloc.gbif.Client`: one at a time, at least 1 s apart, cached on disk. Client name sent: the generic one in `birdloc/net.py`. No account, key, name or email.

| File | Rows | Bytes | What |
|---|---|---|---|
| `gbif_names.csv` | 44 | 3653 | for each of the 43 classes, and for one old name (`Accipiter cooperii`) that the dataset does not know: how the dataset holds it (gbif_species_key: 1, none: 1, not_in_search_area: 3, verbatim_name: 39), with the record counts the rule looked at (blank = not asked) |
| `gbif_m09_counts.csv` | 553 | 29851 | per geohash-3 cell (`ix`, `iy`: west edge = -180 + ix * 1.40625, north edge = 90 - iy * 1.40625): eBird checklists in month 9, and records of 15 classes; cells of the rectangle around CONUS with any count |
| `gbif_tile_sample.csv` | 2 | 1833 | the two month-9 tiles of Pitangus sulphuratus as received (hex), with the search API's count of the same records (9621), which the decoded tiles add up to |
| `gbif_replies.csv` | 7 | 14693 | answers replayed byte for byte by the tests' server (HTTP 200: 6, HTTP 204: 1): GBIF's species-match reply for each name the rule looked up by key, and both month-9 tiles of Larus glaucescens (tile 1 answered HTTP 204, no records); with the time each was answered |
