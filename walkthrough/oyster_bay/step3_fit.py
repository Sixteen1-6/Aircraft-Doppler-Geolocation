"""Step 3: exact physics. For every candidate pair, how well do the real flight paths reproduce
the two measured Doppler curves?

For a microphone position and a recording start time, each plane's real ADS-B path predicts the
pitch heard at every second: the sound heard at time t left the plane earlier (it travels at
~343 m/s), and its pitch is shifted by how fast the plane was approaching or leaving at that
EARLIER moment. Turns, climbs and speed changes are all in the path, so nothing is assumed
straight.

We move the microphone (east, north; it stays on the real ground, +-40 m) and the recording start time until the
predicted curves sit on the measured ones, for both fly-overs at once on ONE shared clock.
The tone's true pitch f0 is unknown, so it is solved for each fly-over. Event 2 may slip a few
seconds against event 1 (its curve fit is imperfect), at a cost.

Score = RMS mismatch in Hz (lower is better). Output: $FLYLOC_DATA/walk/ranked.json
"""
import json
import time

import numpy as np
from scipy.optimize import least_squares

from common import C, CONUS, DATE, WORK, event, measured_curve

import terrain
from flyloc import adsb, geo

MIC_H = 2.0           # microphone height above the ground (m)
H_TOL = 40.0          # +-m the terrain data may be off by
SLIP_SIGMA = 4.0      # s: how far event 2 may slip against event 1 before it costs 1 Hz-equivalent
MISS_HZ = 5.0         # residual charged where the model has no flight data (track ends)


def load_tracks(z):
    """Exact 1 s tracks for just the flight pieces the candidates use."""
    with np.load(adsb.cache_path(DATE, CONUS), allow_pickle=False) as c:
        icao, reg, typ, desc, cat = c["icao"], c["reg"], c["type"], c["desc"], c["cat"]
        start, length, pts = c["start"], c["length"], c["pts"]
    rows = np.unique(np.concatenate([z["src"][z["fid_a"]], z["src"][z["fid_b"]]]))
    table = adsb.type_table()
    pieces = {}
    for r in rows:
        cls = adsb.classify(str(typ[r]), str(cat[r]), table)
        fl = adsb.flights_from_points([(str(icao[r]), str(reg[r]), str(typ[r]), str(desc[r]), cls,
                                        pts[start[r]: start[r] + length[r]])])
        pieces[int(r)] = fl
    return pieces


def piece_at(pieces, row, t):
    for f in pieces.get(int(row), []):
        if f.track.t[0] + 30 <= t <= f.track.t[-1] - 30:
            return f
    return None


def curve_resid(track, obs, T0, t, fm):
    r = track.ratio(T0 + t, obs, C)
    ok = np.isfinite(r)
    if ok.sum() < 10:
        return np.full(t.shape, MISS_HZ), np.nan
    f0 = float(np.sum(fm[ok] * r[ok]) / np.sum(r[ok] ** 2))
    res = np.where(ok, f0 * r - fm, MISS_HZ)
    return res, f0


def fit_pair(fa, fb, lat, lon, T0, curves):
    (t1, f1), (t2, f2) = curves

    def mic(x):
        la, lo = geo.offset(lat, lon, x[0], x[1])
        h = float(terrain.ground(la, lo)) + terrain.GEOID + MIC_H + x[2]
        return geo.ecef(la, lo, h), float(la), float(lo), h

    def resid(x):
        o = mic(x)[0]
        r1, _ = curve_resid(fa.track, o, x[3], t1, f1)
        r2, _ = curve_resid(fb.track, o, x[3] + x[4], t2, f2)
        slip = np.sqrt(len(t2)) * x[4] / SLIP_SIGMA
        return np.concatenate([r1, r2, [slip]])

    x0 = np.array([0.0, 0.0, 0.0, T0, 0.0])
    lo = [-4000, -4000, -H_TOL, T0 - 30, -15]
    hi = [4000, 4000, H_TOL, T0 + 30, 15]
    best = None
    for de, dn in ((0, 0), (600, 0), (-600, 0), (0, 600), (0, -600)):
        xi = x0.copy()
        xi[:2] = de, dn
        try:
            r = least_squares(resid, xi, bounds=(lo, hi), x_scale=[200, 200, 100, 2, 1], max_nfev=200)
        except ValueError:
            continue
        if best is None or r.cost < best.cost:
            best = r
    x = best.x
    o, mlat, mlon, h = mic(x)
    r1, f01 = curve_resid(fa.track, o, x[3], t1, f1)
    r2, f02 = curve_resid(fb.track, o, x[3] + x[4], t2, f2)
    return {"lat": mlat, "lon": mlon, "mic_h": h, "h_adjust": float(x[2]), "rec_start": float(x[3]),
            "slip_s": float(x[4]), "rms_hz": float(np.sqrt(np.mean(np.concatenate([r1, r2]) ** 2))),
            "rms1_hz": float(np.sqrt(np.mean(r1 ** 2))), "rms2_hz": float(np.sqrt(np.mean(r2 ** 2))),
            "f0_1": f01, "f0_2": f02}


def main():
    z = np.load(WORK / "pairs.npz")
    e1, e2 = event("ev1"), event("ev2")
    curves = [measured_curve(e1), measured_curve(e2)]
    t0 = time.time()
    pieces = load_tracks(z)
    print(f"built exact tracks for {len(pieces)} aircraft ({time.time() - t0:.0f} s)")
    print(f"terrain tiles: {terrain.prefetch(z['lat'], z['lon'])}")
    out = []
    t0 = time.time()
    for i in range(len(z["fid_a"])):
        ra, rb = z["src"][z["fid_a"][i]], z["src"][z["fid_b"][i]]
        fa, fb = piece_at(pieces, ra, z["t_a"][i]), piece_at(pieces, rb, z["t_b"][i])
        if fa is None or fb is None:
            continue
        T0 = z["t_a"][i] + z["d_a"][i] / C - e1["t_cpa"]
        res = fit_pair(fa, fb, float(z["lat"][i]), float(z["lon"][i]), T0, curves)
        res.update(plane_1=fa.label, plane_2=fb.label, icao_1=fa.icao, icao_2=fb.icao,
                   row_1=int(ra), row_2=int(rb))
        out.append(res)
        if len(out) % 250 == 0:
            print(f"  {len(out)} pairs fitted ({time.time() - t0:.0f} s)", flush=True)
    out.sort(key=lambda r: r["rms_hz"])
    json.dump(out, open(WORK / "ranked.json", "w"), indent=1)
    print(f"{len(out)} pairs fitted; best 10 (RMS mismatch, lower is better):")
    for k, r in enumerate(out[:10], 1):
        print(f" {k:2d}. {r['rms_hz']:5.2f} Hz  {r['lat']:.4f}, {r['lon']:.4f}  ground {r['mic_h'] - terrain.GEOID - MIC_H:5.0f} m  "
              f"slip {r['slip_s']:+.1f} s  {r['plane_1']} + {r['plane_2']}")


if __name__ == "__main__":
    main()
