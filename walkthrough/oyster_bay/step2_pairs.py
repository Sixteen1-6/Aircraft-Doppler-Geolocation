"""Step 2: the flight-first search. Which pairs of real flights could have made fly-overs 1 and 2?

Instead of testing millions of possible microphone spots (a grid over the US), start from the
planes. For a straight pass, the microphone sits on the line through the plane's position that
is perpendicular to its heading, at the moment of closest approach (CPA). So:

  1. Keep every flight sample whose speed fits a fly-over (event 1 or event 2).
  2. Pair an event-1 sample with an event-2 sample when the time between the two moments
     they would be heard matches the gap measured in the recording (918 s).
  3. Intersect the two perpendicular lines: that point is the only place on the ground that
     could have heard both planes at closest approach. Keep it if the distances it implies
     match each curve's steepness k = v^2/d.

Output: $FLYLOC_DATA/walk/pairs.npz, one row per surviving flight pair (best moment only).
"""
import time

import numpy as np
from scipy.spatial import cKDTree

from common import C, CONUS, DATE, WORK, event

from flyloc import adsb, geo

DT = 4.0              # resample step for the search (s); the exact model in step 3 uses 1 s
V_TOL = 0.25          # speed window: +-25 % around each curve's fitted speed
K_TOL = 0.20          # steepness window: +-20 % (k is the well-measured quantity)
GAP_TOL = 12.0        # +-s on the time between the two fly-overs (fit error + 4 s sampling)
R_MAX = 9500.0        # a plane further than this horizontally is not audible here
MIN_CROSS_DEG = 15.0  # below this the two lines barely cross and the point is ill-defined
Z_GROUND = -30.0      # ground height guess (ellipsoidal m, = sea level near NY); step 3 refines


def heights(p):
    """Ellipsoidal height (m) for raw points, the same rule flyloc uses."""
    baro, geom = p[:, 3], p[:, 4]
    both = np.isfinite(baro) & np.isfinite(geom)
    if both.sum() >= 3:
        off = float(np.median(geom[both] - baro[both]))
        return np.where(np.isfinite(geom), geom, baro + off) * geo.FT
    if np.isfinite(geom).any():
        return geom * geo.FT
    return baro * geo.FT - 30.0


def resample(cache, classes=("prop", "unknown")):
    """Every non-jet flight as samples every DT s: flight id, time, lat, lon, height,
    ground speed, heading. Gaps > 45 s split a flight into pieces (they are not joined)."""
    with np.load(cache, allow_pickle=False) as z:
        icao, reg, typ, cat = z["icao"], z["reg"], z["type"], z["cat"]
        start, length, pts = z["start"], z["length"], z["pts"]
    table = adsb.type_table()
    cols = {k: [] for k in ("fid", "t", "lat", "lon", "h", "gs", "trk")}
    keep = []
    for k in range(len(icao)):
        cls = adsb.classify(str(typ[k]), str(cat[k]), table)
        if cls not in classes:
            continue
        p = pts[start[k]: start[k] + length[k]]
        p = p[np.argsort(p[:, 0], kind="stable")]
        p = p[np.concatenate([[True], np.diff(p[:, 0]) > 0.05])]
        h = heights(p)
        ok = np.isfinite(h) & np.isfinite(p[:, 5]) & np.isfinite(p[:, 6])
        p, h = p[ok], h[ok]
        if len(p) < 3:
            continue
        brk = np.where(np.diff(p[:, 0]) > 45.0)[0] + 1
        for seg in np.split(np.arange(len(p)), brk):
            t = p[seg, 0]
            if t[-1] - t[0] < 60:
                continue
            tq = np.arange(np.ceil(t[0] / DT) * DT, t[-1], DT)
            if len(tq) < 3:
                continue
            fid = len(keep)
            keep.append(k)
            trk = np.radians(p[seg, 6])
            cols["fid"].append(np.full(len(tq), fid, np.int32))
            cols["t"].append(tq)
            cols["lat"].append(np.interp(tq, t, p[seg, 1]))
            cols["lon"].append(np.interp(tq, t, p[seg, 2]))
            cols["h"].append(np.interp(tq, t, h[seg]))
            cols["gs"].append(np.interp(tq, t, p[seg, 5]) * geo.KT)
            cols["trk"].append(np.arctan2(np.interp(tq, t, np.sin(trk)), np.interp(tq, t, np.cos(trk))))
    S = {k: np.concatenate(v) for k, v in cols.items()}
    S["src"] = np.array(keep)          # flight piece -> row in the cache
    S["icao"], S["reg"], S["type"] = icao[keep], reg[keep], typ[keep]
    return S


def main():
    e1, e2 = event("ev1"), event("ev2")
    gap = e2["t_cpa"] - e1["t_cpa"]
    print(f"fly-over 1: heard loudest at {e1['t_cpa']:.1f} s, v={e1['v']:.0f} m/s, d={e1['d']:.0f} m, k={e1['k']:.2f}")
    print(f"fly-over 2: heard loudest at {e2['t_cpa']:.1f} s, v={e2['v']:.0f} m/s, d={e2['d']:.0f} m, k={e2['k']:.2f}")
    print(f"gap between them: {gap:.1f} s (+-{GAP_TOL:.0f})")

    t0 = time.time()
    S = resample(adsb.cache_path(DATE, CONUS))
    nfl = len(S["src"])
    print(f"{nfl} non-jet flight pieces over the US, {len(S['t'])} samples at {DT:.0f} s ({time.time() - t0:.0f} s)")

    # local flat coordinates (km) are enough for neighbours: use ECEF, which needs no projection
    X = geo.ecef(S["lat"], S["lon"], np.zeros_like(S["h"]))          # ground point under the plane
    hagl = S["h"] - Z_GROUND

    def pick(e):
        m = (S["gs"] >= e["v"] * (1 - V_TOL)) & (S["gs"] <= e["v"] * (1 + V_TOL))
        d_nom = S["gs"] ** 2 / e["k"]
        m &= (hagl < np.minimum(d_nom * (1 + K_TOL), R_MAX + 3000)) & (hagl > 30)
        idx = np.flatnonzero(m)
        heard = S["t"][idx] + d_nom[idx] / C       # when this sample would be heard, if it were the CPA
        return idx, heard

    ia, ha = pick(e1)
    ib, hb = pick(e2)
    print(f"samples fast enough: {len(ia)} for fly-over 1 ({np.unique(S['fid'][ia]).size} flights), "
          f"{len(ib)} for fly-over 2 ({np.unique(S['fid'][ib]).size} flights)")

    # neighbours in (space, heard-time): B must be heard `gap` after A and be within 2*R_MAX
    slack = GAP_TOL + K_TOL * (e1["d"] + e2["d"]) / C
    tscale = 2 * R_MAX / slack                       # metres per second of time difference
    PA = np.column_stack([X[ia], (ha + gap) * tscale])
    PB = np.column_stack([X[ib], hb * tscale])
    tree = cKDTree(PB)
    rad = np.hypot(2 * R_MAX, 2 * R_MAX)
    lat0, lon0 = S["lat"], S["lon"]

    best = {}
    n_near = 0
    t0 = time.time()
    for s in range(0, len(ia), 20000):
        sl = slice(s, s + 20000)
        nb = tree.query_ball_point(PA[sl], rad)
        a_loc = np.repeat(np.arange(s, min(s + 20000, len(ia))), [len(x) for x in nb])
        if a_loc.size == 0:
            continue
        b_loc = np.concatenate([np.asarray(x, np.int64) for x in nb if len(x)])
        n_near += a_loc.size
        a, b = ia[a_loc], ib[b_loc]
        # local east/north (m) around plane A
        e_, n_, _ = geo.enu_basis(lat0[a], lon0[a])
        dXb = X[b] - X[a]
        gb = np.column_stack([np.einsum("ij,ij->i", dXb, e_), np.einsum("ij,ij->i", dXb, n_)])
        ua = np.column_stack([np.sin(S["trk"][a]), np.cos(S["trk"][a])])          # heading (east, north)
        ub = np.column_stack([np.sin(S["trk"][b]), np.cos(S["trk"][b])])
        cross = ua[:, 0] * ub[:, 1] - ua[:, 1] * ub[:, 0]
        ok = np.abs(cross) > np.sin(np.radians(MIN_CROSS_DEG))
        # microphone X: (X - A).ua = 0 and (X - B).ub = 0  ->  solve 2x2
        rhs2 = np.einsum("ij,ij->i", gb, ub)
        with np.errstate(divide="ignore", invalid="ignore"):
            # X = s * na with na = (-ua_n, ua_e); then s * (na . ub) = rhs2
            na = np.column_stack([-ua[:, 1], ua[:, 0]])
            sA = rhs2 / np.einsum("ij,ij->i", na, ub)
        xm = sA[:, None] * na
        rA = np.abs(sA)
        rB = np.hypot(*(xm - gb).T)
        ok &= (rA < R_MAX) & (rB < R_MAX)
        dA = np.hypot(rA, hagl[a])
        dB = np.hypot(rB, hagl[b])
        kA, kB = S["gs"][a] ** 2 / dA, S["gs"][b] ** 2 / dB
        ok &= np.abs(kA / e1["k"] - 1) < K_TOL
        ok &= np.abs(kB / e2["k"] - 1) < K_TOL
        dgap = (S["t"][b] + dB / C) - (S["t"][a] + dA / C) - gap
        ok &= np.abs(dgap) < GAP_TOL
        if not ok.any():
            continue
        # microphone lat/lon
        mlat, mlon = geo.offset(lat0[a][ok], lon0[a][ok], xm[ok, 0], xm[ok, 1])
        cost = (dgap[ok] / GAP_TOL) ** 2 + ((kA[ok] / e1["k"] - 1) / K_TOL) ** 2 + ((kB[ok] / e2["k"] - 1) / K_TOL) ** 2
        for j, (fa, fb, c) in enumerate(zip(S["fid"][a][ok], S["fid"][b][ok], cost)):
            key = (int(fa), int(fb))
            if key not in best or c < best[key][0]:
                best[key] = (c, mlat[j], mlon[j], S["t"][a][ok][j], S["t"][b][ok][j],
                             dA[ok][j], dB[ok][j], dgap[ok][j])
    print(f"{n_near} nearby (sample, sample) combinations checked, {len(best)} flight pairs survive "
          f"({time.time() - t0:.0f} s)")

    keys = np.array(list(best.keys()), np.int64).reshape(-1, 2)
    vals = np.array([v for v in best.values()]).reshape(-1, 8)
    np.savez(WORK / "pairs.npz", fid_a=keys[:, 0], fid_b=keys[:, 1], cost=vals[:, 0], lat=vals[:, 1],
             lon=vals[:, 2], t_a=vals[:, 3], t_b=vals[:, 4], d_a=vals[:, 5], d_b=vals[:, 6], dgap=vals[:, 7],
             src=S["src"], icao=S["icao"], reg=S["reg"], type=S["type"])
    print(f"wrote {WORK / 'pairs.npz'}")


if __name__ == "__main__":
    main()
