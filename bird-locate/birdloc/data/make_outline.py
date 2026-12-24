"""Build the committed CONUS outline from the US Census Bureau cartographic boundary file.

    python bird-locate/birdloc/data/make_outline.py PATH/TO/cb_2023_us_nation_20m.zip

Reads the KML inside the zip (standard library only), keeps the polygons whose bounding box lies inside
lat 24.3..49.5, lon -125..-66.5 (this drops Alaska, Hawaii and the territories), rounds coordinates to 3 decimals
and writes conus_cb2023_20m.geojson beside this script. Source and checksums: README.md in this folder.
"""
from __future__ import annotations

import hashlib
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = 24.3, 49.5, -125.0, -66.5
KML = "{http://www.opengis.net/kml/2.2}"
OUT = Path(__file__).with_name("conus_cb2023_20m.geojson")


def _ring(el):
    pts = []
    for tok in el.find(f"{KML}LinearRing/{KML}coordinates").text.split():
        lon, lat = tok.split(",")[:2]
        pts.append([round(float(lon), 3), round(float(lat), 3)])
    out = [pts[0]]
    for p in pts[1:]:
        if p != out[-1]:
            out.append(p)
    if out[0] != out[-1]:
        out.append(out[0])
    return out


def main(zip_path):
    raw = Path(zip_path).read_bytes()
    with zipfile.ZipFile(zip_path) as zf:
        name = next(n for n in zf.namelist() if n.endswith(".kml"))
        root = ET.fromstring(zf.read(name))
    polys, dropped = [], 0
    for poly in root.iter(f"{KML}Polygon"):
        outer = _ring(poly.find(f"{KML}outerBoundaryIs"))
        lons = [p[0] for p in outer]
        lats = [p[1] for p in outer]
        if min(lats) < LAT_MIN or max(lats) > LAT_MAX or min(lons) < LON_MIN or max(lons) > LON_MAX:
            dropped += 1
            continue
        if len(outer) < 4:
            dropped += 1
            continue
        holes = [r for r in (_ring(h) for h in poly.findall(f"{KML}innerBoundaryIs")) if len(r) >= 4]
        polys.append([outer] + holes)
    polys.sort(key=lambda p: -len(p[0]))
    doc = {
        "type": "Feature",
        "properties": {
            "name": "Contiguous United States (CONUS) outline",
            "source": "US Census Bureau cartographic boundary file cb_2023_us_nation_20m (KML)",
            "source_zip_sha256": hashlib.sha256(raw).hexdigest(),
            "kept": "polygons with bounding box inside lat 24.3..49.5, lon -125..-66.5; coordinates rounded to 3 dp",
        },
        "geometry": {"type": "MultiPolygon", "coordinates": polys},
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, separators=(",", ":"))
        fh.write("\n")
    n_pts = sum(len(r) for p in polys for r in p)
    print(f"{OUT.name}: {len(polys)} polygons kept, {dropped} dropped, {n_pts} vertices, {OUT.stat().st_size} bytes")
    print("sha256", hashlib.sha256(OUT.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
