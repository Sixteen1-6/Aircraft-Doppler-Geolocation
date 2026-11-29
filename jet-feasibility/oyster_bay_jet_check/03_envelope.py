"""Whole-recording band levels, per-pass loudness bump, and the jet-timing alignment statistic.
Reads the WAV through a memory map in batches (never the whole hour as float). Output envelope.npz,
envelope_bumps.csv, timing_alignment.json, envelope_overview.png, timing_alignment.png."""

import csv
import json
import time

import matplotlib
import numpy as np
from scipy.ndimage import median_filter, percentile_filter, uniform_filter1d
from scipy.signal import find_peaks

import common as K

t_run = time.time()
BANDS = {"b50_200": (50, 200), "b200_2000": (200, 2000), "b500_2000": (500, 2000), "b2000_6000": (2000, 6000)}
NFFT, HOP = 4096, 2048
SMOOTH_S = 3.0

sr, x = K.load_wav_mmap()
n = len(x)
DUR = n / sr
nfr = (n - NFFT) // HOP + 1
win = np.hanning(NFFT).astype(np.float32)
freqs = np.fft.rfftfreq(NFFT, 1 / sr)
masks = {k: (freqs >= a) & (freqs < b) for k, (a, b) in BANDS.items()}
lev = {k: np.empty(nfr, np.float32) for k in BANDS}
B = 2000
for k0 in range(0, nfr, B):
    k1 = min(nfr, k0 + B)
    seg = np.asarray(x[k0 * HOP : (k1 - 1) * HOP + NFFT], dtype=np.float32) / 32768.0
    fr = np.lib.stride_tricks.sliding_window_view(seg, NFFT)[::HOP]
    P = np.abs(np.fft.rfft(fr * win, axis=1)) ** 2
    for k, m in masks.items():
        lev[k][k0:k1] = P[:, m].sum(axis=1)
    del seg, fr, P
tf = (np.arange(nfr) * HOP + NFFT / 2) / sr
dt = HOP / sr
w = int(round(SMOOTH_S / dt)) | 1
L = {}
for k in BANDS:
    db = 10 * np.log10(lev[k] + 1e-20)
    L[k] = uniform_filter1d(
        median_filter(db, size=w, mode="nearest"), size=w // 2 | 1, mode="nearest"
    )  # 3 s median, then 1.5 s mean
np.savez_compressed(K.WORK + "/envelope.npz", t=tf, **{k: L[k] for k in BANDS}, **{k + "_raw": lev[k] for k in BANDS})
print(f"envelope: {nfr} frames, dt {dt * 1000:.1f} ms, dur {DUR:.1f} s, {time.time() - t_run:.1f} s")

with open(K.WORK + "/passes.csv") as f:
    rows = list(csv.DictReader(f))
for r in rows:
    for k in ("slant_m", "t_heard_s", "height_m", "gs_ms"):
        r[k] = float(r[k])
inrec = [r for r in rows if 0 <= r["t_heard_s"] <= DUR - 5]


TMAX = DUR - 2.0  # the file ends in a fade to digital silence: never sample the last 2 s


def samp(Lk, t):
    v = np.interp(t, tf, Lk, left=np.nan, right=np.nan)
    return np.where(np.asarray(t) > TMAX, np.nan, v)


# floor = running 20th percentile over +-150 s (on a 1 s grid for speed)
t1 = np.arange(0, DUR - 2.0, 1.0)
E = {}
for k in BANDS:
    l1 = samp(L[k], t1)
    l1 = np.where(np.isfinite(l1), l1, np.nanmedian(l1))
    floor = percentile_filter(l1, 20, size=301, mode="reflect")
    E[k] = (t1, l1, floor)

# ---- per-pass bump -------------------------------------------------------------------------------------
out = []
tt = np.arange(-20.0, 30.01, 0.25)
for r in inrec:
    tc = r["t_heard_s"]
    d = dict(pass_id=r["pass_id"], reg=r["reg"], type=r["type"], cls=r["cls"], slant_m=r["slant_m"], t_heard_s=tc)
    for k in BANDS:
        v = samp(L[k], tc + tt)
        if not np.isfinite(v).any():
            d[k + "_bump_db"], d[k + "_peak_off_s"] = "", ""
            continue
        i = int(np.nanargmax(v))
        fl = float(np.interp(tc, E[k][0], E[k][2]))
        d[k + "_bump_db"] = round(float(v[i]) - fl, 1)
        d[k + "_peak_off_s"] = round(float(tt[i]), 2)
        d[k + "_at_cpa_db"] = round(float(samp(L[k], tc)) - fl, 1)
    out.append(d)
with open(K.WORK + "/envelope_bumps.csv", "w", newline="") as f:
    keys = sorted(
        {k for d in out for k in d},
        key=lambda s: (s not in ("pass_id", "reg", "type", "cls", "slant_m", "t_heard_s"), s),
    )
    wr = csv.DictWriter(f, fieldnames=keys)
    wr.writeheader()
    wr.writerows(out)

# null distribution of the bump statistic: the same measure at clock-shifted times
SHIFTS = np.array([s for s in range(-600, 601, 10) if abs(s) >= 20], float)
res = {"shifts_s": [float(SHIFTS[0]), float(SHIFTS[-1]), 10.0], "smooth_s": SMOOTH_S, "sets": {}}


def bump_at(k, tcs):
    v = samp(L[k], tcs[:, None] + tt[None, :])
    fl = np.interp(tcs, E[k][0], E[k][2])
    ok = np.isfinite(v).all(axis=1)
    return np.where(ok, np.nanmax(np.where(np.isfinite(v), v, -1e9), axis=1) - fl, np.nan)


def excess_at(k, tcs):
    """mean over +-3 s of (level - floor) at the given times."""
    off = np.arange(-3, 3.01, 0.5)
    v = samp(L[k], tcs[:, None] + off[None, :]).mean(axis=1)
    return v - np.interp(tcs, E[k][0], E[k][2])


peaks = {}
for k in BANDS:
    t1_, l1, fl = E[k]
    pk, pr = find_peaks(l1, prominence=3.0, distance=8)
    peaks[k] = t1_[pk]

SETS = {
    "jet_le2km": ("jet", 2000),
    "jet_le3.5km": ("jet", 3500),
    "jet_le5km": ("jet", 5000),
    "jet_le10km": ("jet", 10000),
    "jet_5to10km": ("jet5_10", 10000),
    "nonjet_le10km": ("nonjet", 10000),
}
fine = np.arange(-120, 120.01, 1.0)
for name, (cl, lim) in SETS.items():
    if cl == "jet":
        sel = [r for r in inrec if r["cls"] == "jet" and r["slant_m"] <= lim]
    elif cl == "jet5_10":
        sel = [r for r in inrec if r["cls"] == "jet" and 5000 < r["slant_m"] <= lim]
    else:
        sel = [r for r in inrec if r["cls"] != "jet" and r["slant_m"] <= lim]
    tcs = np.array([r["t_heard_s"] for r in sel])
    res["sets"][name] = {"n": len(sel)}
    if len(sel) < 2:
        continue
    for k in BANDS:
        obs = float(np.nanmean(excess_at(k, tcs)))
        nul = np.array([np.nanmean(excess_at(k, tcs + s)) for s in SHIFTS])
        obs_b = float(np.nanmean(bump_at(k, tcs)))
        nul_b = np.array([np.nanmean(bump_at(k, tcs + s)) for s in SHIFTS])

        # peak matching: fraction of predicted times with an envelope peak (prominence >= 3 dB) within -5..+15 s
        def frac(ts_, k=k):
            ok = (ts_ > 20) & (ts_ < DUR - 20)
            if not ok.any():
                return np.nan
            d = peaks[k][None, :] - ts_[ok][:, None]
            return float(np.mean(((d >= -5) & (d <= 15)).any(axis=1)))

        obs_f = frac(tcs)
        nul_f = np.array([frac(tcs + s) for s in SHIFTS])
        curve = [float(np.nanmean(excess_at(k, tcs + s))) for s in fine]
        res["sets"][name][k] = {
            "excess_db_obs": round(obs, 2),
            "excess_null_mean": round(float(nul.mean()), 2),
            "excess_null_sd": round(float(nul.std()), 2),
            "excess_z": round(float((obs - nul.mean()) / nul.std()), 2),
            "excess_null_ge_obs": int((nul >= obs).sum()),
            "n_null": len(SHIFTS),
            "bump_db_obs": round(obs_b, 2),
            "bump_null_mean": round(float(nul_b.mean()), 2),
            "bump_null_sd": round(float(nul_b.std()), 2),
            "bump_z": round(float((obs_b - nul_b.mean()) / nul_b.std()), 2),
            "bump_null_ge_obs": int((nul_b >= obs_b).sum()),
            "peakmatch_obs": round(obs_f, 3),
            "peakmatch_null_mean": round(float(np.nanmean(nul_f)), 3),
            "peakmatch_null_sd": round(float(np.nanstd(nul_f)), 3),
            "peakmatch_z": round(float((obs_f - np.nanmean(nul_f)) / (np.nanstd(nul_f) + 1e-9)), 2),
            "peakmatch_null_ge_obs": int((nul_f >= obs_f).sum()),
            "n_peaks": int(len(peaks[k])),
            "fine_curve_peak_shift_s": float(fine[int(np.argmax(curve))]),
            "fine_curve_peak_db": round(max(curve), 2),
            "fine_curve": [round(c, 2) for c in curve],
        }
with open(K.WORK + "/timing_alignment.json", "w") as f:
    json.dump(res, f, indent=1)
for name, d in res["sets"].items():
    for k in BANDS:
        if k in d:
            q = d[k]
            print(
                f"{name:14s} n={d['n']:3d} {k:11s} excess {q['excess_db_obs']:5.2f} dB "
                f"(null {q['excess_null_mean']:5.2f}+-{q['excess_null_sd']:4.2f}) "
                f"z={q['excess_z']:5.2f} ge={q['excess_null_ge_obs']:3d}/{q['n_null']} | "
                f"bump z={q['bump_z']:5.2f} ge={q['bump_null_ge_obs']:3d} | "
                f"peakmatch {q['peakmatch_obs']:.2f} vs {q['peakmatch_null_mean']:.2f}+-{q['peakmatch_null_sd']:.2f} "
                f"z={q['peakmatch_z']:5.2f} "
                f"ge={q['peakmatch_null_ge_obs']:3d} | fine peak at {q['fine_curve_peak_shift_s']:+.0f} s"
            )

# ---- figures -------------------------------------------------------------------------------------------
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COL = {
    "jet": "tab:red",
    "turboprop": "tab:blue",
    "piston": "tab:green",
    "helicopter": "tab:purple",
    "unknown": "gray",
    "other": "gray",
}
fig, axs = plt.subplots(6, 1, figsize=(22, 20), dpi=70)
for i, ax in enumerate(axs):
    a, b = i * 600, (i + 1) * 600 + 10
    for k, c in (("b50_200", "0.6"), ("b200_2000", "k"), ("b2000_6000", "tab:orange")):
        m = (tf >= a) & (tf <= b)
        ax.plot(tf[m], L[k][m] - np.median(L[k]), color=c, lw=0.8, label=k if i == 0 else None)
    for r in inrec:
        if a <= r["t_heard_s"] <= b:
            c = COL.get(r["cls"], "gray")
            ax.axvline(
                r["t_heard_s"],
                color=c,
                lw=1.2 if r["slant_m"] <= 5000 else 0.5,
                ls="-" if r["slant_m"] <= 5000 else ":",
            )
            ax.text(
                r["t_heard_s"],
                21 if r["slant_m"] <= 5000 else 17,
                f"{r['type']} {r['slant_m'] / 1000:.1f}",
                color=c,
                fontsize=7,
                rotation=60,
            )
    ax.set_xlim(a, b)
    ax.set_ylim(-8, 28)
    ax.set_ylabel("dB re recording median")
    ax.grid(alpha=0.3)
axs[0].legend(loc="upper left", fontsize=8, ncol=3)
axs[0].set_title(
    "Band level (3 s smoothing) with predicted heard-CPA times: red jet, blue turboprop, green piston, "
    "purple helicopter; solid <= 5 km slant, dotted 5-10 km; label = type and slant range km"
)
axs[-1].set_xlabel("recording time (s)")
fig.tight_layout()
fig.savefig(K.WORK + "/envelope_overview.png")
plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(14, 4.5), dpi=80)
for name, ls in (("jet_le3.5km", "-"), ("jet_le5km", "--"), ("jet_le10km", ":"), ("jet_5to10km", "-.")):
    d = res["sets"].get(name, {})
    if "b200_2000" in d:
        axs[0].plot(fine, d["b200_2000"]["fine_curve"], ls, label=f"{name} (n={d['n']}) 200-2000 Hz")
        axs[1].plot(fine, d["b50_200"]["fine_curve"], ls, label=f"{name} (n={d['n']}) 50-200 Hz")
for ax in axs:
    ax.axvline(0, color="k", lw=0.5)
    ax.set_xlabel("clock shift added to predicted jet heard-CPA times (s)")
    ax.set_ylabel("mean level above running floor (dB)")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(K.WORK + "/timing_alignment.png")
plt.close(fig)
print(f"total {time.time() - t_run:.1f} s")
