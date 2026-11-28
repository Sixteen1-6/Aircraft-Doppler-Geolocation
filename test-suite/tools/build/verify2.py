"""Find the recorder's clock error and check which ADS-B passes are audible, using falling-tone energy.

1. Spectrogram (2 kHz, 2 s Hann, 0.25 s hop), whitened.
2. Falling-line detector: integrate the spectrogram along short line segments (+-2 s) with downward slopes
   of 0.5-24 Hz/s, minus the same integral along a flat line. Per frame, D(t) = mean of the 20 strongest
   frequency bins. D peaks when a fly-over's tone is falling, i.e. around closest approach.
3. Predicted pass times P(t): a 6 s-wide bump at each non-jet pass within 3 km (heard time, file-name clock).
4. Clock offset: the shift (+-600 s) that best lines D up with P. Its prominence over all other shifts is
   reported as a z-score.
5. A pass counts as heard when D within +-10 s of its corrected time is in the top 3 % of the whole clip.

Usage: verify2.py RECORD_ID CLIP.wav OUT_PREFIX [--offset S]   (--offset skips step 4)
"""
import datetime as dt
import json
import pickle
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from verify import spectrogram, HOP, curve

SLOPES = [-0.5, -1, -2, -4, -8, -16, -24]       # Hz/s
K = 8                                            # +-K frames = +-2 s


def falling_energy(L, df):
    L = np.clip(L, -3, 15).astype(np.float32)
    flat = np.zeros_like(L)
    for k in range(-K, K + 1):
        flat += np.roll(L, k, axis=0)
    best = np.full_like(L, -np.inf)
    for s in SLOPES:
        acc = np.zeros_like(L)
        for k in range(-K, K + 1):
            sh = int(round(s * k * HOP / df))
            acc += np.roll(np.roll(L, k, axis=0), sh, axis=1)
        best = np.maximum(best, acc)
    E = (best - flat) / (2 * K + 1)
    E[:, :40] = 0
    E[:, -40:] = 0
    top = np.sort(E, axis=1)[:, -20:]
    D = gaussian_filter1d(top.mean(axis=1), 4)
    return (D - np.median(D)) / (1.4826 * np.median(np.abs(D - np.median(D))) + 1e-9)


def main():
    rid, wav, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    fixed = float(sys.argv[sys.argv.index("--offset") + 1]) if "--offset" in sys.argv else None
    res = {r["id"]: r for r in json.load(open("passes_0406.json"))}
    site = res[rid]
    s0 = dt.datetime.fromisoformat(site["window"]["start_utc"]).timestamp()
    t, f, L = spectrogram(wav)
    D = falling_energy(L, f[1] - f[0])
    cand = [q for q in site["passes"] if q["cls"] != "jet" and q["slant_m"] <= 3000]
    shifts = np.arange(-600, 600.01, 1.0)
    if fixed is None:
        tot = np.zeros(len(shifts))
        for q in cand:
            th = q["t_heard"] - s0
            for i, sh in enumerate(shifts):
                j = int(round((th + sh - t[0]) / HOP))
                if 40 <= j < len(D) - 40:
                    tot[i] += D[j - 24:j + 25].max()     # within +-6 s
        k = int(np.argmax(tot))
        offset = float(shifts[k])
        far = tot[np.abs(shifts - offset) > 30]
        prom = float((tot[k] - np.median(far)) / (far.std() + 1e-9))
        runner = float(shifts[np.abs(shifts - offset) > 30][np.argmax(far)])
    else:
        offset, prom, runner, tot = fixed, float("nan"), float("nan"), None
    thr = np.quantile(D, 0.97)
    rows = []
    for q in site["passes"]:
        th = q["t_heard"] - s0 + offset
        if not (0 <= th <= 2400) or q["cls"] == "jet" or q["slant_m"] > 6000:
            continue
        j = int(round((th - t[0]) / HOP))
        win = D[max(0, j - 40):j + 41]
        peak = float(win.max()) if len(win) else float("nan")
        rows.append(dict(q, t_heard_clip=round(th, 1), falling_peak=round(peak, 1), heard=bool(peak >= thr)))
    fig, axs = plt.subplots(2, 1, figsize=(22, 8), sharex=True, gridspec_kw=dict(height_ratios=[3, 1]))
    axs[0].imshow(np.clip(L.T, -3, 12), origin="lower", aspect="auto", cmap="magma", extent=[t[0] / 60, t[-1] / 60, f[0], f[-1]])
    axs[0].set_ylim(30, 600)
    for r in rows:
        c = "cyan" if r["heard"] else "white"
        axs[0].axvline(r["t_heard_clip"] / 60, color=c, lw=0.7, ls="--", alpha=0.7)
        axs[0].text(r["t_heard_clip"] / 60, 560, f"{r['type']} {r['slant_m']}m", color=c, fontsize=8, rotation=90, va="top")
    axs[1].plot(t / 60, D, lw=0.6)
    axs[1].axhline(thr, color="r", lw=0.5)
    axs[1].set_xlabel("minutes into clip")
    fig.tight_layout()
    fig.savefig(out + ".png", dpi=65)
    json.dump(dict(clock_offset_s=offset, offset_prominence_z=round(prom, 1), runner_up_offset_s=runner,
                   threshold=round(float(thr), 2), passes=rows), open(out + ".verify.json", "w"), indent=1)
    print(f"  {rid}: clock offset {offset:+.0f} s (prominence z {prom:.1f}, runner-up {runner:+.0f} s)")
    for r in rows:
        print(f"    {r['t_heard_clip']:7.1f} s  {r['cls']:<13} {str(r['type']):<5} {r['slant_m']:5d} m  "
              f"falling {r['falling_peak']:5.1f}  {'HEARD' if r['heard'] else '-'}")


if __name__ == "__main__":
    main()
