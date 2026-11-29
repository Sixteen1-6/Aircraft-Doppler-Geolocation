"""Pass table + retarded-time Doppler templates for every aircraft within 10 km slant of the recorder.
Input nearby_traces.json (raw adsb.lol points). Output passes.csv, curves.npz, oat_report.txt."""

import csv
import json
import time
from collections import Counter

import numpy as np
from scipy.signal import find_peaks

import common as K

t_run = time.time()
with open(K.WORK + "/nearby_traces.json") as f:
    D = json.load(f)
DUR = D["dur"]
with open(K.TYPES) as f:
    table = json.load(f)
C = K.C
SRC = {0: "geometric", 1: "baro+own_offset", 2: "barometric_only"}
rows, curves = [], {}
oat = []
for icao, a in sorted(D["aircraft"].items()):
    base = a["timestamp"]
    cat = None
    P = []
    for e in a["trace"]:
        ex = e[8] if len(e) > 8 and isinstance(e[8], dict) else None
        if ex:
            cat = ex.get("category", cat)
            if "oat" in ex:
                oat.append((round(base + e[0] - K.REC0, 1), e[3], ex.get("oat"), ex.get("tat"), ex.get("mach"), icao))
        num = lambda v: float(v) if isinstance(v, (int, float)) else np.nan
        geom = num(e[10]) if len(e) > 10 else np.nan
        P.append(
            (
                base + e[0],
                e[1],
                e[2],
                num(e[3]),
                geom,
                num(e[4]),
                num(e[5]),
                num(e[7]),
                1.0 if e[3] == "ground" else 0.0,
            )
        )
    P = np.array(P, float)
    if len(P) < 3:
        continue
    P = P[np.argsort(P[:, 0], kind="stable")]
    P = P[np.concatenate([[True], np.diff(P[:, 0]) > 0.05])]
    baro, geom = P[:, 3], P[:, 4]
    both = np.isfinite(baro) & np.isfinite(geom)
    if both.sum() >= 3:
        off = float(np.median((geom - baro)[both]))
        h_ft = np.where(np.isfinite(geom), geom, baro + off)
        src_arr = np.where(np.isfinite(geom), 0, 1)  # 0 geometric, 1 baro + own median offset
    elif np.isfinite(geom).any():
        h_ft, src_arr = geom, np.zeros(len(P), int)
    else:
        h_ft, src_arr = baro, np.full(len(P), 2)  # 2 barometric only (treated as MSL)
    # height above the microphone: geometric is ellipsoidal, baro-only is taken as MSL
    h = np.where(src_arr == 2, h_ft * K.FT - K.OBS_H_MSL, h_ft * K.FT - K.OBS_H_ELL)
    ok = np.isfinite(h) & np.isfinite(P[:, 5]) & np.isfinite(P[:, 6]) & (P[:, 8] == 0)
    P, h, src_arr = P[ok], h[ok], src_arr[ok]
    if len(P) < 3:
        continue
    x, y = K.enu(P[:, 1], P[:, 2])
    t = P[:, 0]
    cuts = np.where(np.diff(t) > 60)[0] + 1  # split at gaps > 60 s
    for seg in np.split(np.arange(len(t)), cuts):
        if len(seg) < 3 or t[seg[-1]] - t[seg[0]] < 20:
            continue
        ts = np.arange(np.ceil(t[seg[0]] * 2) / 2, t[seg[-1]], 0.5)  # 0.5 s emission-time grid
        X, Y, H = (np.interp(ts, t[seg], v[seg]) for v in (x, y, h))
        gs = np.interp(ts, t[seg], P[seg, 5]) * K.KT
        trk = np.radians(P[seg, 6])
        trk_i = np.arctan2(np.interp(ts, t[seg], np.sin(trk)), np.interp(ts, t[seg], np.cos(trk)))
        vr_raw = np.where(np.isfinite(P[seg, 7]), P[seg, 7], 0.0)
        vz = np.interp(ts, t[seg], vr_raw) * K.FPM
        vx, vy = gs * np.sin(trk_i), gs * np.cos(trk_i)
        R = np.sqrt(X**2 + Y**2 + H**2)
        vrad = (vx * X + vy * Y + vz * H) / R  # > 0 receding
        ratio = 1.0 / (1.0 + vrad / C)  # f_received / f_source for sound emitted at ts
        t_heard = ts + R / C - K.REC0  # arrival time, s from recording start
        elev = np.degrees(np.arcsin(np.clip(H / R, -1, 1)))
        pk, _ = find_peaks(-R, prominence=300.0, distance=120)  # local minima of slant range
        cand = {int(i) for i in pk if R[i] < 10000.0}
        ig = int(np.argmin(R))
        if R[ig] < 10000.0:
            cand.add(ig)
        for i in sorted(cand):
            th = float(t_heard[i])
            if th < -30 or th > DUR + 30:
                continue
            edge = i == 0 or i == len(R) - 1
            j = seg[int(np.argmin(np.abs(t[seg] - ts[i])))]
            near = t[seg][(t[seg] > ts[i] - 30) & (t[seg] < ts[i] + 30)]
            gap = float(np.max(np.diff(np.concatenate([[ts[i] - 30], near, [ts[i] + 30]]))))
            m60 = (ts > ts[i] - 60) & (ts < ts[i] + 60)
            vr60 = float(np.mean(vz[m60]) / K.FPM)
            lab = ""
            for when, sel in (("arr", t > ts[i]), ("dep", t < ts[i])):
                low = sel & (h < 600.0)
                if low.any():
                    for ap, (alat, alon) in K.AIRPORTS.items():
                        ax, ay = K.enu(P[low, 1], P[low, 2], alat, alon)
                        if np.min(np.hypot(ax, ay)) < 6000.0:
                            lab += f"{when}:{ap} "
            phase = "descending" if vr60 < -300 else ("climbing" if vr60 > 300 else "level")
            pid = f"{icao}_{int(round(th)):04d}"
            rows.append(
                dict(
                    pass_id=pid,
                    icao=icao,
                    reg=a.get("r") or "",
                    type=a.get("t") or "",
                    desc=a.get("desc") or "",
                    cls=K.klass(a.get("t"), cat, table),
                    category=cat or "",
                    slant_m=round(float(R[i])),
                    horiz_m=round(float(np.hypot(X[i], Y[i]))),
                    height_m=round(float(H[i])),
                    elev_deg=round(float(elev[i]), 1),
                    alt_src=SRC[int(src_arr[j])],
                    gs_ms=round(float(gs[i]), 1),
                    gs_kt=round(float(gs[i] / K.KT), 1),
                    track_deg=round(float(np.degrees(trk_i[i]) % 360), 1),
                    vrate_fpm=round(vr60),
                    phase=phase,
                    airport=lab.strip(),
                    t_cpa_utc=time.strftime("%H:%M:%S", time.gmtime(ts[i])),
                    t_cpa_emit_s=round(float(ts[i] - K.REC0), 1),
                    t_heard_s=round(th, 1),
                    max_gap_s=round(gap, 1),
                    edge=int(edge),
                    ratio_min=round(float(ratio[m60].min()), 4),
                    ratio_max=round(float(ratio[m60].max()), 4),
                )
            )
            m = (t_heard > th - 200) & (t_heard < th + 200)
            curves[pid + "__t"] = t_heard[m].astype(np.float64)
            curves[pid + "__ratio"] = ratio[m].astype(np.float64)
            curves[pid + "__elev"] = elev[m].astype(np.float32)
            curves[pid + "__R"] = R[m].astype(np.float32)

rows.sort(key=lambda r: r["t_heard_s"])
with open(K.WORK + "/passes.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
np.savez_compressed(K.WORK + "/curves.npz", **curves)
with open(K.WORK + "/oat_report.txt", "w") as f:
    f.write("t_rec_s alt_baro_ft oat_C tat_C mach icao   (readsb-derived OAT, aircraft inside the kept box)\n")
    for r in sorted(oat, key=lambda r: r[0]):
        f.write(" ".join(str(v) for v in r) + "\n")
print(f"{len(rows)} passes within 10 km slant; {len(oat)} OAT samples; {time.time() - t_run:.1f} s")
for lim in (2000, 3500, 5000, 10000):
    sel = [r for r in rows if r["slant_m"] <= lim and 0 <= r["t_heard_s"] <= DUR]
    print(lim, len(sel), dict(Counter(r["cls"] for r in sel)))
