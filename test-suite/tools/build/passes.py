"""Find every aircraft pass near each candidate site, then the best 40-minute window per site.

Usage: passes.py cand.json near.pkl sites_all.json out.json
"""
import datetime as dt
import json
import pickle
import re
import sys

import numpy as np

FT = 0.3048
C = 343.0
GEOID = -30.0          # rough US geoid: ellipsoid height = orthometric + GEOID
CLIP_S = 40 * 60
MARGIN_S = 180         # a search fly-over's closest approach must be this far inside the clip
DAY0, DAY1 = dt.datetime(2024, 4, 6, 13, tzinfo=dt.timezone.utc), dt.datetime(2024, 4, 6, 23, 59, tzinfo=dt.timezone.utc)

types = json.load(open("types.txt"))


def klass(t, cat):
    d = types.get(t or "", [None, None])[1]
    if d:
        if d[0] == "H" or d[0] == "G":
            return "rotor" if d[0] == "H" else "other"
        e = d[2]
        return {"P": "piston", "T": "turboprop", "J": "jet", "E": "other"}.get(e, "other")
    if cat in ("A7",):
        return "rotor"
    if cat in ("A1",):
        return "unknown-light"
    if cat in ("A3", "A4", "A5"):
        return "jet"
    return "unknown"


def enu(lat, lon, lat0, lon0):
    R = 6371000.0
    x = np.radians(lon - lon0) * R * np.cos(np.radians(lat0))
    y = np.radians(lat - lat0) * R
    return x, y


def passes_for(site, ac):
    out = []
    lat0, lon0, h0 = site["lat"], site["lon"], site["elev_m"]
    for icao, a in ac.items():
        p = a["pts"]
        t = p[:, 0]
        if t[-1] < DAY0.timestamp() - 600 or t[0] > DAY1.timestamp() + 600:
            continue
        x, y = enu(p[:, 1], p[:, 2], lat0, lon0)
        geom, baro = p[:, 4] * FT, p[:, 3] * FT
        off = np.nanmedian(geom - baro) if np.isfinite(geom - baro).any() else 0.0
        h = np.where(np.isfinite(geom), geom, baro + off) - (h0 + GEOID)
        good = np.isfinite(h)
        if good.sum() < 3:
            continue
        t, x, y, h, gs, trk = t[good], x[good], y[good], h[good], p[good, 5], p[good, 6]
        # split at gaps > 60 s, interpolate each piece to 1 s
        cuts = np.where(np.diff(t) > 60)[0] + 1
        for seg in np.split(np.arange(len(t)), cuts):
            if len(seg) < 3:
                continue
            ts = np.arange(np.ceil(t[seg[0]]), np.floor(t[seg[-1]]) + 1)
            if len(ts) < 20:
                continue
            X, Y, H = (np.interp(ts, t[seg], v[seg]) for v in (x, y, h))
            R = np.sqrt(X ** 2 + Y ** 2 + H ** 2)
            i = int(np.argmin(R))
            if R[i] > 6000 or i == 0 or i == len(R) - 1:
                continue
            # local minima only once per piece (closest); quality = largest raw-sample gap within +-60 s
            near = t[seg][(t[seg] > ts[i] - 60) & (t[seg] < ts[i] + 60)]
            qgap = float(np.max(np.diff(np.concatenate([[ts[i] - 60], near, [ts[i] + 60]]))))
            j = seg[np.argmin(np.abs(t[seg] - ts[i]))]
            out.append(dict(icao=icao, reg=a["r"], type=a["t"], desc=a["desc"], cls=klass(a["t"], a["cat"]),
                            t_cpa=float(ts[i]), t_heard=float(ts[i] + R[i] / C), slant_m=round(float(R[i])),
                            agl_m=round(float(H[i])), gs_kt=None if not np.isfinite(gs[j]) else round(float(gs[j])),
                            track=None if not np.isfinite(trk[j]) else round(float(trk[j])), track_gap_s=round(qgap, 1)))
    return sorted(out, key=lambda q: q["t_heard"])


def best_window(site, ps, intervals):
    prop = [q for q in ps if q["cls"] in ("piston", "turboprop", "unknown-light") and q["slant_m"] <= 3000 and q["track_gap_s"] <= 30]
    cands = []
    for a, b, _ in intervals:
        a = max(dt.datetime.fromisoformat(a).replace(tzinfo=dt.timezone.utc), DAY0).timestamp()
        b = min(dt.datetime.fromisoformat(b).replace(tzinfo=dt.timezone.utc), DAY1).timestamp()
        for s in np.arange(np.ceil(a / 60) * 60, b - CLIP_S, 60):
            e = s + CLIP_S
            inside = [q for q in prop if s + MARGIN_S <= q["t_heard"] <= e - MARGIN_S]
            close = [q for q in ps if s <= q["t_heard"] <= e and q["slant_m"] <= 3000 and q["cls"] != "jet"]
            jets = [q for q in ps if s <= q["t_heard"] <= e and q["slant_m"] <= 2000 and q["cls"] == "jet"]
            if len(inside) < 2:
                continue
            ts = sorted(q["t_heard"] for q in inside)
            spread = ts[-1] - ts[0]
            if spread < 300:
                continue
            busy = len(close)
            score = min(len(inside), 4) * 10 - max(0, busy - 5) * 6 - len(jets) * 3 + min(spread, 1500) / 300
            cands.append((score, s, inside, busy, len(jets)))
    if not cands:
        return None
    sc, s, inside, busy, nj = max(cands, key=lambda c: c[0])
    two = sorted(inside, key=lambda q: q["slant_m"])[:2]
    ang = None
    if two[0]["track"] is not None and two[1]["track"] is not None:
        d = abs(two[0]["track"] - two[1]["track"]) % 180
        ang = round(min(d, 180 - d))
    return dict(score=round(sc, 1), start_utc=dt.datetime.fromtimestamp(s, dt.timezone.utc).isoformat(),
                n_search_passes=len(inside), n_close_nonjet=busy, n_close_jets=nj, crossing_deg=ang)


def main():
    cand, near, allsites, out = sys.argv[1:5]
    ac = pickle.load(open(near, "rb"))
    full = {s["id"]: s for s in json.load(open(allsites))}
    res = []
    for site in json.load(open(cand)):
        ps = passes_for(site, ac)
        w = best_window(site, ps, full[site["id"]]["intervals"])
        res.append(dict(site, passes=ps, window=w))
    json.dump(res, open(out, "w"))
    ok = [r for r in res if r["window"]]
    print(f"{len(ok)} of {len(res)} sites have a 40-min daytime window with >= 2 well-tracked propeller passes within 3 km")
    for r in sorted(ok, key=lambda r: -r["window"]["score"])[:30]:
        w = r["window"]
        print(f"  id {r['id']:>9} ESID {r['esid']:>4} {r['sched']:>4}  lat {r['lat']:6.2f} lon {r['lon']:7.2f}  {w['start_utc'][11:16]} UTC"
              f"  search {w['n_search_passes']}  close non-jet {w['n_close_nonjet']:2d}  jets {w['n_close_jets']}  cross {w['crossing_deg']}  score {w['score']}")


if __name__ == "__main__":
    main()
