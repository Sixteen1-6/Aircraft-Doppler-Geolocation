# Reference data

## `conus_cb2023_20m.geojson`: outline of the contiguous United States

| | |
|---|---|
| Source | US Census Bureau, cartographic boundary file `cb_2023_us_nation_20m` (1:20,000,000), KML edition |
| URL | https://www2.census.gov/geo/tiger/GENZ2023/kml/cb_2023_us_nation_20m.zip |
| Retrieved | 2026-11-28, 67,087 bytes, HTTP Last-Modified 2024-04-16 |
| SHA-256 of the zip | `9106b5d3e76b5f0fb657e110504c3593fb7116182c8cb25d4ce4b0ddcefe27a8` |
| Licence | Work of the US federal government: public domain in the United States (17 U.S.C. 105) |
| Conversion | `python birdloc/data/make_outline.py PATH/TO/cb_2023_us_nation_20m.zip` (standard library only) |
| Result | 23 polygons, 3,189 vertices, 54,685 bytes, SHA-256 `167c8912c1e4195b17ab7322c0062d0a2c5af02f559ce702faffc4d8a559a086` |

What the conversion does: reads the KML inside the zip, keeps the polygons whose bounding box lies inside
latitude 24.3 to 49.5 and longitude -125 to -66.5 (59 polygons are dropped: Alaska, Hawaii, the territories and
their islands), and rounds coordinates to 3 decimals (about 100 m).

Checked on the result (also in `tests/test_grid.py`): the outline follows the shoreline, so the Great Lakes
are outside (mid Lake Michigan, 43.5, -87.0, is not land) and Long Island is inside (40.8, -73.2 is land).

Limits: at 1:20,000,000 small islands and narrow inlets are generalised away. The grid keeps a cell when any of
its 25 sample points is on land, which keeps harbour and beach cells; a recording made on a small offshore island
can still fall outside every cell, and the grader then uses the nearest cell and records the distance.
