"""Step 2: which pairs of real flights could have made fly-overs 1 and 2?

Start from the planes, not from a grid of microphone spots. At closest approach a plane is
abeam the microphone, so the microphone lies on the ground line through the plane perpendicular
to its heading. For every propeller-plane sample whose speed fits fly-over 1, and every one that
fits fly-over 2 and would be heard the measured gap later, the two perpendicular lines cross at
the one spot that hears both planes at closest approach. Keep it if the distances there give
each curve's steepness k = v^2 / d (the well-measured number) within afg's windows.

v2: tracks within MIN_CROSS_DEG of parallel have no crossing point; for them the microphone lies on a strip
along the (nearly common) abeam line, bounded by both curves' steepness and distance windows. The strip's
middle and half-length are kept, and step 4 lays its spots along the whole strip. (v1 dropped these pairs,
which lost the true pair of blind test 1: its tracks were 6 degrees from parallel.)

Known start (config "start_utc", optional): recording time t is UTC START + t, so each fly-over must be heard
closest at a known UTC time. Only samples in that fly-over's time window are paired, a crossing point is kept
only if both planes are heard closest there within PAIR_CLOCK_TOL of their fly-over's time, and of a flight
pair's crossing points the one that fits the clock best is kept (instead of the best gap).

Output: $WALK_DATA/us/<name>/pairs.npz, one row per flight pair (its best crossing point or strip).
"""
import time

import numpy as np
from scipy.spatial import cKDTree

from common import (
    ALIGN_TOL,
    GAP_TOL,
    MIN_CROSS_DEG,
    PAIR_CLASSES,
    PAIR_CLOCK_TOL,
    R_MAX,
    START,
    WORK,
    C,
    clock_residual,
    clock_window,
    events,
    load_cache,
    resample,
)

from flyloc import geo


def main():
    (e1, e2), _, _ = events()
    gap = e2["t_rec"] - e1["t_rec"]
    for e in (e1, e2):
        print(f"{e['name']}: heard closest at {e['t_rec']:.1f} s, speed {e['v_min']:.0f}-{e['v_max']:.0f} m/s, "
              f"k {e['k_min']:.2f}-{e['k_max']:.2f}, slant {e['d_min']:.0f}-{e['d_max']:.0f} m")
    print(f"gap {gap:.1f} s (+-{GAP_TOL:.0f})")
    if START is not None:
        print(f"known start {np.datetime64(int(round(START * 1000)), 'ms')} UTC: E1 heard closest at "
              f"{np.datetime64(int(round(START + e1['t_rec'])), 's')}, E2 at "
              f"{np.datetime64(int(round(START + e2['t_rec'])), 's')}, each +-{PAIR_CLOCK_TOL:.0f} s")
    t0 = time.time()
    z, cls = load_cache()
    S = resample(z, cls, PAIR_CLASSES)
    print(f"{len(S['src'])} propeller/unknown flight pieces over the US, {len(S['t'])} samples at 4 s "
          f"({time.time() - t0:.0f} s)")
    X = geo.ecef(S["lat"], S["lon"], np.zeros_like(S["h"]))      # ground point under the plane
    hagl = S["h"] + 30.0                                          # ellipsoid -> roughly above sea level

    def pick(e):
        m = (S["gs"] >= e["v_min"]) & (S["gs"] <= e["v_max"]) & (hagl > 30)
        k_mid = 0.5 * (e["k_min"] + e["k_max"])
        d_nom = S["gs"] ** 2 / k_mid
        m &= (hagl < e["d_max"]) & (d_nom > e["d_min"] * 0.8) & (d_nom < e["d_max"] * 1.2)
        if START is not None:                                 # known start: only samples near this fly-over's time
            lo, hi = clock_window(e)
            m &= (S["t"] >= lo) & (S["t"] <= hi)
        idx = np.flatnonzero(m)
        return idx, S["t"][idx] + d_nom[idx] / C              # when this sample would be heard

    ia, ha = pick(e1)
    ib, hb = pick(e2)
    print(f"fast enough: {len(ia)} samples ({np.unique(S['fid'][ia]).size} pieces) for E1, "
          f"{len(ib)} ({np.unique(S['fid'][ib]).size}) for E2")
    slack = GAP_TOL + (e1["d_max"] + e2["d_max"]) / C
    tscale = 2 * R_MAX / slack
    tree = cKDTree(np.column_stack([X[ib], hb * tscale]))
    PA = np.column_stack([X[ia], (ha + gap) * tscale])
    rad = np.hypot(2 * R_MAX, 2 * R_MAX)
    best, n_near, t0 = {}, 0, time.time()
    for s in range(0, len(ia), 20000):
        nb = tree.query_ball_point(PA[s:s + 20000], rad)
        a_loc = np.repeat(np.arange(s, min(s + 20000, len(ia))), [len(x) for x in nb])
        if a_loc.size == 0:
            continue
        b_loc = np.concatenate([np.asarray(x, np.int64) for x in nb if len(x)])
        n_near += a_loc.size
        a, b = ia[a_loc], ib[b_loc]
        e_, n_, _ = geo.enu_basis(S["lat"][a], S["lon"][a])
        dXb = X[b] - X[a]
        gb = np.column_stack([np.einsum("ij,ij->i", dXb, e_), np.einsum("ij,ij->i", dXb, n_)])
        ua = np.column_stack([np.sin(S["trk"][a]), np.cos(S["trk"][a])])
        ub = np.column_stack([np.sin(S["trk"][b]), np.cos(S["trk"][b])])
        na = np.column_stack([-ua[:, 1], ua[:, 0]])
        cross = np.abs(ua[:, 0] * ub[:, 1] - ua[:, 1] * ub[:, 0]) > np.sin(np.radians(MIN_CROSS_DEG))
        ga, gp, nab = np.einsum("ij,ij->i", gb, ub), np.einsum("ij,ij->i", gb, na), np.einsum("ij,ij->i", na, ub)
        found = []                                   # (index into a/b, s along na, strip half-length)
        # (1) tracks that cross: the one spot where both planes are abeam
        with np.errstate(divide="ignore", invalid="ignore"):
            sc = ga / nab
        found.append((np.flatnonzero(cross), sc[cross], np.zeros(cross.sum())))
        # (2) near-parallel tracks (v2): the abeam lines nearly coincide, so the spot is a strip along them,
        # bounded by each curve's steepness and distance windows (|s| for A, |s - gp| for B)
        par = np.flatnonzero(~cross)
        if par.size:
            def r_range(e, gs, h):
                dlo = np.maximum(gs ** 2 / e["k_max"], e["d_min"])
                dhi = np.minimum(gs ** 2 / e["k_min"], e["d_max"])
                lo = np.sqrt(np.maximum(dlo ** 2 - h ** 2, 0.0))
                hi = np.where(dhi > h, np.sqrt(np.maximum(dhi ** 2 - h ** 2, 0.0)), -1.0)
                return lo, np.minimum(hi, R_MAX)
            alo, ahi = r_range(e1, S["gs"][a[par]], hagl[a[par]])
            blo, bhi = r_range(e2, S["gs"][b[par]], hagl[b[par]])
            g = gp[par]
            for sa in (1.0, -1.0):
                for sb in (1.0, -1.0):
                    A0, A1 = (alo, ahi) if sa > 0 else (-ahi, -alo)
                    B0, B1 = (g + blo, g + bhi) if sb > 0 else (g - bhi, g - blo)
                    lo, hi = np.maximum(A0, B0), np.minimum(A1, B1)
                    m = (ahi >= alo) & (bhi >= blo) & (hi >= lo)
                    found.append((par[m], 0.5 * (lo[m] + hi[m]), 0.5 * (hi[m] - lo[m])))
        idx = np.concatenate([f[0] for f in found])
        sv = np.concatenate([f[1] for f in found])
        half = np.concatenate([f[2] for f in found])
        if idx.size == 0:
            continue
        a, b, na_, gb_ = a[idx], b[idx], na[idx], gb[idx]
        xm = sv[:, None] * na_                                    # microphone, east/north of plane A
        rA, rB = np.abs(sv), np.hypot(*(xm - gb_).T)
        ok = (rA < R_MAX) & (rB < R_MAX)
        ok &= np.abs(sv * nab[idx] - ga[idx]) <= np.where(half > 0, ALIGN_TOL, np.inf)   # B abeam on the strip
        dA, dB = np.hypot(rA, hagl[a]), np.hypot(rB, hagl[b])
        kA, kB = S["gs"][a] ** 2 / dA, S["gs"][b] ** 2 / dB
        ok &= (kA >= e1["k_min"]) & (kA <= e1["k_max"]) & (dA >= e1["d_min"]) & (dA <= e1["d_max"])
        ok &= (kB >= e2["k_min"]) & (kB <= e2["k_max"]) & (dB >= e2["d_min"]) & (dB <= e2["d_max"])
        dgap = (S["t"][b] + dB / C) - (S["t"][a] + dA / C) - gap
        ok &= np.abs(dgap) < GAP_TOL + 2 * half / C               # a strip spans a range of heard times
        if START is not None:                                     # known start: both heard at their UTC times
            res1, res2 = clock_residual(e1, S["t"][a], dA), clock_residual(e2, S["t"][b], dB)
            ok &= (np.abs(res1) <= PAIR_CLOCK_TOL + half / C) & (np.abs(res2) <= PAIR_CLOCK_TOL + half / C)
        if not ok.any():
            continue
        mlat, mlon = geo.offset(S["lat"][a][ok], S["lon"][a][ok], xm[ok, 0], xm[ok, 1])
        cost = (dgap[ok] / GAP_TOL) ** 2
        if START is not None:                                     # keep the crossing point that fits the clock best
            cost = (res1[ok] ** 2 + res2[ok] ** 2) / PAIR_CLOCK_TOL ** 2
        for j, (fa, fb) in enumerate(zip(S["fid"][a][ok], S["fid"][b][ok])):
            key = (int(fa), int(fb))
            if key not in best or cost[j] < best[key][0]:
                best[key] = (cost[j], mlat[j], mlon[j], S["t"][a][ok][j], S["t"][b][ok][j], dA[ok][j], dB[ok][j],
                             dgap[ok][j], half[ok][j], na_[ok][j, 0], na_[ok][j, 1])
    print(f"{n_near} nearby sample pairs checked, {len(best)} flight pairs survive ({time.time() - t0:.0f} s)")
    keys = np.array(list(best.keys()), np.int64).reshape(-1, 2)
    v = np.array(list(best.values())).reshape(-1, 11)
    print(f"  of which {int((v[:, 8] > 0).sum())} near-parallel pairs searched as strips")
    np.savez(WORK / "pairs.npz", row_a=S["src"][keys[:, 0]], row_b=S["src"][keys[:, 1]], cost=v[:, 0], lat=v[:, 1],
             lon=v[:, 2], t_a=v[:, 3], t_b=v[:, 4], d_a=v[:, 5], d_b=v[:, 6], dgap=v[:, 7], strip=v[:, 8],
             strip_e=v[:, 9], strip_n=v[:, 10])
    print(f"wrote {WORK / 'pairs.npz'}")


if __name__ == "__main__":
    main()
