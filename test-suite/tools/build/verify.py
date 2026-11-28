"""Check that the ADS-B propeller passes predicted for a clip are really audible in it.

For each non-jet pass within 6 km whose heard closest approach falls inside the clip, the Doppler curve that
the real ADS-B track would produce at the site is predicted (emission-time range rate, sound at 343 m/s).
Its unknown base pitch f0 is searched over 40-600 Hz, and the best mean whitened brightness along the curve
(+-60 s around closest approach) is compared with the same search on the same curve shifted to 40 random
wrong times in the clip. z = (true - mean(wrong)) / sd(wrong).

Usage: verify.py RECORD_ID CLIP.wav OUT_PREFIX
"""
import datetime as dt
import json
import pickle
import sys
import wave

import numpy as np
from scipy.signal import resample_poly
from scipy.ndimage import median_filter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

C = 343.0
FT = 0.3048
GEOID = -30.0
FS = 2000
WIN, HOP = 2.0, 0.25
FMIN, FMAX = 30.0, 900.0
rng = np.random.default_rng(1)


def spectrogram(path):
    with wave.open(path) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32)
    x = resample_poly(x, FS, sr) if sr != FS else x
    n, h = int(WIN * FS), int(HOP * FS)
    win = np.hanning(n).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::h] * win
    P = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1 / FS)
    k = (f >= FMIN) & (f <= FMAX)
    L = 10 * np.log10(P[:, k] + 1e-6)
    # whiten: remove each frequency's running median over ~2 min and each frame's median
    L = L - median_filter(L, size=(int(120 / HOP), 1), mode="nearest")
    L = L - np.median(L, axis=1, keepdims=True)
    t = (np.arange(L.shape[0]) * h + n / 2) / FS
    return t, f[k], L


def curve(site, pts, t_cpa, t_rec0):
    """received time (clip seconds) and f/f0 over +-90 s of closest approach."""
    lat0, lon0, h0 = site["lat"], site["lon"], site["elev_m"]
    R = 6371000.0
    t = pts[:, 0]
    x = np.radians(pts[:, 2] - lon0) * R * np.cos(np.radians(lat0))
    y = np.radians(pts[:, 1] - lat0) * R
    geom, baro = pts[:, 4] * FT, pts[:, 3] * FT
    off = np.nanmedian(geom - baro) if np.isfinite(geom - baro).any() else 0.0
    z = np.where(np.isfinite(geom), geom, baro + off) - (h0 + GEOID)
    ok = np.isfinite(z)
    t, x, y, z = t[ok], x[ok], y[ok], z[ok]
    te = np.arange(t_cpa - 90, t_cpa + 90, 0.25)
    te = te[(te >= t[0]) & (te <= t[-1])]
    X, Y, Z = (np.interp(te, t, v) for v in (x, y, z))
    rng_m = np.sqrt(X ** 2 + Y ** 2 + Z ** 2)
    rdot = np.gradient(rng_m, te)
    tr = te + rng_m / C - t_rec0
    return tr, C / (C + rdot)


def score(t, f, L, tr, ratio, shift=0.0, step=0.5):
    """Best mean whitened brightness along f0*ratio(t) over f0 in 40-600 Hz -> (score, f0). Vectorised over f0."""
    ti = np.round((tr + shift - t[0]) / HOP).astype(int)
    ok = (ti >= 0) & (ti < len(t))
    if ok.sum() < 100:
        return np.nan, np.nan
    ti, r = ti[ok], ratio[ok]
    # keep only the falling part of the curve: where the pitch is changing (Doppler transition)
    slope = np.abs(np.gradient(r))
    keep = slope >= 0.15 * slope.max()
    if keep.sum() < 12:
        return np.nan, np.nan
    ti, r = ti[keep], r[keep]
    f0s = np.arange(40, 600, step)
    df = f[1] - f[0]
    fi = np.round((f0s[:, None] * r[None, :] - f[0]) / df).astype(int)
    valid = (fi >= 4) & (fi < len(f) - 4)
    T = np.broadcast_to(ti, fi.shape)
    on = L[T, np.clip(fi, 0, len(f) - 1)]
    side = 0.5 * (L[T, np.clip(fi - 4, 0, len(f) - 1)] + L[T, np.clip(fi + 4, 0, len(f) - 1)])
    vals = np.where(valid, on - side, 0.0)
    cnt = valid.sum(1)
    m = np.where(cnt >= 0.8 * len(ti), vals.sum(1) / np.maximum(cnt, 1), -np.inf)
    j = int(np.argmax(m))
    return float(m[j]), float(f0s[j])


def local_best(t, f, L, tr, ratio, base, span=8.0):
    """Best score allowing a small per-pass shift (ADS-B interpolation and position latency) -> (score, f0, shift)."""
    best = (-np.inf, None, 0.0)
    for d in np.arange(-span, span + 0.01, 1.0):
        v, f0 = score(t, f, L, tr, ratio, base + d)
        if np.isfinite(v) and v > best[0]:
            best = (v, f0, d)
    return best


def main():
    rid, wav, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    res = {r["id"]: r for r in json.load(open("passes_0406.json"))}
    ac = pickle.load(open("near_0406.pkl", "rb"))
    site = res[rid]
    s0 = dt.datetime.fromisoformat(site["window"]["start_utc"]).timestamp()
    t, f, L = spectrogram(wav)
    cand = [q for q in site["passes"] if -300 <= q["t_heard"] - s0 <= 2700 and q["cls"] != "jet" and q["slant_m"] <= 3000]
    curves = [curve(site, ac[q["icao"]]["pts"], q["t_cpa"], s0) for q in cand]
    shifts = np.arange(-240, 241, 2.0)
    tot = np.zeros(len(shifts))
    for tr, ratio in curves:
        v = np.array([score(t, f, L, tr, ratio, sh, step=2.0)[0] for sh in shifts])
        v = np.where(np.isfinite(v), v, np.nanmedian(v))
        tot += (v - np.median(v)) / (np.std(v) + 1e-9)
    k = int(np.argmax(tot))
    fine = np.arange(shifts[k] - 3, shifts[k] + 3.01, 0.25)
    totf = np.zeros(len(fine))
    for tr, ratio in curves:
        totf += np.array([score(t, f, L, tr, ratio, sh)[0] for sh in fine])
    offset = float(fine[int(np.argmax(totf))])
    others = tot[np.abs(shifts - shifts[k]) > 20]
    print(f"  clock offset: audio is {offset:+.2f} s late vs the file-name clock "
          f"(joint peak {tot[k]:.1f} vs next {others.max():.1f})")
    rows = []
    for q in site["passes"]:
        th = q["t_heard"] - s0 + offset
        if not (0 <= th <= 2400) or q["cls"] == "jet" or q["slant_m"] > 6000:
            continue
        tr, ratio = curve(site, ac[q["icao"]]["pts"], q["t_cpa"], s0)
        tr = tr + offset
        s_true, f0, dsh = local_best(t, f, L, tr, ratio, 0.0)
        null = []
        for _ in range(30):
            sh = rng.uniform(-2000, 2000)
            if abs(sh) < 150:
                continue
            v, _, _ = local_best(t, f, L, tr, ratio, sh)
            if np.isfinite(v):
                null.append(v)
        z = (s_true - np.mean(null)) / (np.std(null) + 1e-9) if len(null) > 10 else np.nan
        rows.append(dict(q, t_heard_clip=round(th + dsh, 1), local_shift_s=dsh, f0_hz=f0, z=round(float(z), 1), tr=tr + dsh, ratio=ratio))
    # figure
    fig, ax = plt.subplots(figsize=(22, 6))
    ax.imshow(np.clip(L.T, -3, 12), origin="lower", aspect="auto", cmap="magma",
              extent=[t[0] / 60, t[-1] / 60, f[0], f[-1]])
    for r in rows:
        if r["f0_hz"]:
            ax.plot((r["tr"]) / 60, r["f0_hz"] * r["ratio"], lw=0.8, ls="--",
                    color="cyan" if r["z"] >= 4 else "white", alpha=0.8)
            ax.text(r["t_heard_clip"] / 60, min(f[-1] - 20, r["f0_hz"] * 1.25), f"{r['type']} {r['slant_m']}m z{r['z']}",
                    color="cyan", fontsize=7, rotation=90)
    ax.set_ylim(30, 600)
    ax.set_xlabel("minutes into clip")
    ax.set_ylabel("Hz")
    fig.tight_layout()
    fig.savefig(out + ".png", dpi=70)
    keep = [{k: v for k, v in r.items() if k not in ("tr", "ratio")} for r in rows]
    json.dump(dict(clock_offset_s=offset, joint_peak=round(float(tot[k]), 1), joint_next=round(float(others.max()), 1),
                   passes=keep), open(out + ".verify.json", "w"), indent=1)
    for r in keep:
        flag = "AUDIBLE" if r["z"] >= 4 else ("weak" if r["z"] >= 2.5 else "-")
        print(f"  {r['t_heard_clip']:7.1f} s  {r['cls']:<13} {str(r['type']):<5} {r['slant_m']:5d} m  gs {r['gs_kt']} kt  "
              f"gap {r['track_gap_s']} s  f0 {r['f0_hz']}  z {r['z']:5.1f}  {flag}")


if __name__ == "__main__":
    main()
