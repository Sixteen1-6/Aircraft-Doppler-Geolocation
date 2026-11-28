"""Stream one adsb.lol day archive; keep every airborne point within RADIUS_KM of any candidate site.

Usage: near_sites.py ARCHIVE.tar SITES.json DAY OUT.pkl
Output: {icao: dict(r, t, desc, cat, pts=float array [t_utc, lat, lon, alt_baro_ft, alt_geom_ft, gs_kt, track_deg])}
"""
import gzip
import json
import pickle
import sys
import tarfile
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.spatial import cKDTree

RADIUS_KM = 10.0
R_E = 6371.0


def unit(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


SITES = None
TREE = None


def init(sites):
    global SITES, TREE
    SITES = np.array(sites)
    TREE = cKDTree(unit(SITES[:, 0], SITES[:, 1]))


def work(blobs):
    out = []
    chord = 2 * np.sin(RADIUS_KM / R_E / 2)
    for raw in blobs:
        try:
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            d = json.loads(raw)
        except (EOFError, OSError, ValueError, zlib.error):
            continue
        tr = d.get("trace") or []
        if not tr:
            continue
        ts = d.get("timestamp", 0.0)
        lat = np.array([p[1] if p[1] is not None else np.nan for p in tr], float)
        lon = np.array([p[2] if p[2] is not None else np.nan for p in tr], float)
        ok = np.isfinite(lat) & np.isfinite(lon) & (lat > 23) & (lat < 51) & (lon > -126) & (lon < -65)
        if not ok.any():
            continue
        idx = np.where(ok)[0]
        dist, _ = TREE.query(unit(lat[idx], lon[idx]), distance_upper_bound=chord)
        near = idx[np.isfinite(dist)]
        if not len(near):
            continue
        rows, cat = [], None
        for i in near:
            p = tr[i]
            alt = p[3]
            if alt == "ground" or alt is None:
                continue
            flags = p[6] or 0
            geom = p[10] if len(p) > 10 else None
            baro = alt
            if flags & 8:
                geom, baro = alt, None
            det = p[8] if len(p) > 8 else None
            if isinstance(det, dict) and cat is None:
                cat = det.get("category")
            f = lambda v: np.nan if v is None else float(v)
            rows.append((ts + p[0], p[1], p[2], f(baro), f(geom), f(p[4]), f(p[5])))
        if rows:
            out.append((d.get("icao"), d.get("r"), d.get("t"), d.get("desc"), cat, np.array(rows)))
    return out


def batches(path, n=200):
    b = []
    with tarfile.open(path, "r|*") as tf:
        for m in tf:
            if m.isfile() and "trace_full_" in m.name:
                b.append(tf.extractfile(m).read())
                if len(b) >= n:
                    yield b
                    b = []
    if b:
        yield b


def main():
    arc, sites_json, day, out = sys.argv[1:5]
    sites = [(s["lat"], s["lon"]) for s in json.load(open(sites_json))]
    res = {}
    with ProcessPoolExecutor(10, initializer=init, initargs=(sites,)) as ex:
        for k, chunk in enumerate(ex.map(work, batches(arc), chunksize=1)):
            for icao, r, t, desc, cat, pts in chunk:
                if icao in res:
                    res[icao]["pts"] = np.vstack([res[icao]["pts"], pts])
                else:
                    res[icao] = dict(r=r, t=t, desc=desc, cat=cat, pts=pts)
            if k % 50 == 0:
                print(f"  batch {k}: {len(res)} aircraft near sites", flush=True)
    for v in res.values():
        v["pts"] = v["pts"][np.argsort(v["pts"][:, 0])]
    pickle.dump(res, open(out, "wb"))
    print(f"{len(res)} aircraft came within {RADIUS_KM} km of a site")


if __name__ == "__main__":
    main()
