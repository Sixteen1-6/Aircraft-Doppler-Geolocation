"""Per-pass analysis on the real audio: whitened spectrograms (two resolutions), Doppler-template tone search
with time-shift / time-reversal nulls, ground-reflection (cepstral) delay-track search, and figures.

    python 04_pass_analysis.py [pass_id ...]      (default: every jet <= 10 km slant plus every non-jet <= 10 km)

Appends one JSON line per pass to results.jsonl (passes already there are skipped unless --redo)."""

import csv
import json
import os
import sys
import time

import matplotlib
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import map_coordinates, median_filter, uniform_filter1d

import common as K

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HALF = 60.0  # s, scoring window half-width around the heard CPA
PAD = 100.0  # s, audio loaded either side (the time-median background uses all of it)
DT_CURVE = 0.2  # s, sampling along a curve
SHIFTS = [s for s in range(-60, 61, 5) if abs(s) >= 20]  # 18 time shifts
SPEC7 = [-60, -40, -20, 20, 40, 60]  # the specified subset (+ reversal)
WINDOWS = {"full": (-60.0, 60.0), "approach": (-60.0, 5.0), "inner": (-25.0, 25.0)}
LOW = dict(nfft=32768, hop=4800, fmax=1700.0, fw=41, f0=np.arange(80.0, 800.0, 0.5))  # 1.46 Hz bins, 0.68 s window
HIGH = dict(nfft=8192, hop=4800, fmax=9500.0, fw=51, f0=np.arange(600.0, 6000.01, 2.0))  # 5.86 Hz bins, 0.17 s window
CEP = dict(nfft=16384, hop=4096, f_lo=100.0, f_hi=5000.0, avg_s=2.0, nq=8192)  # 2.93 Hz bins
H_GRID = np.geomspace(0.3, 40.0, 160)  # m, mic height above the reflector
CLIP = 20.0
FIG = K.WORK + "/png"
os.makedirs(FIG, exist_ok=True)
COL = {
    "jet": "red",
    "turboprop": "deepskyblue",
    "piston": "lime",
    "helicopter": "magenta",
    "unknown": "white",
    "other": "white",
}


def stft_power(x, sr, nfft, hop, fmax, batch=128):
    win = np.hanning(nfft).astype(np.float32)
    v = sliding_window_view(x, nfft)[::hop]
    nfr = v.shape[0]
    nb = int(fmax / (sr / nfft)) + 1
    out = np.empty((nfr, nb), np.float32)
    for a in range(0, nfr, batch):
        F = np.fft.rfft(v[a : a + batch] * win, axis=1)[:, :nb]
        out[a : a + batch] = F.real**2 + F.imag**2
    return (np.arange(nfr) * hop + nfft / 2) / sr, np.arange(nb) * sr / nfft, out


def whiten(P, fw):
    D = 10.0 * np.log10(P + 1e-14)
    D -= np.median(D, axis=0, keepdims=True)  # per-frequency median over the loaded window
    D -= median_filter(D, size=(1, fw), mode="nearest")  # per-frame local median along frequency
    return D


def curve_scores(W, t0, dt, df, tq, r, f0s, wmasks):
    """Mean clipped whitened dB along f0 * r(t), for each f0 and each window mask. r may hold NaN."""
    ok = np.isfinite(r)
    out = np.full((len(wmasks), len(f0s)), np.nan)
    if ok.mean() < 0.6:
        return out
    ti = (tq[ok] - t0) / dt
    fi = f0s[:, None] * r[None, ok] / df
    v = map_coordinates(W, [np.broadcast_to(ti, fi.shape), fi], order=1, mode="constant", cval=0.0)
    np.clip(v, 0.0, CLIP, out=v)
    for i, m in enumerate(wmasks):
        mm = m[ok]
        if mm.sum() >= 20:
            out[i] = v[:, mm].mean(axis=1)
    return out


def tone_search(W, t, f, tc, ct, cr, f0s, comps):
    """Scores of the true curve, the null curves and the competitors' curves. Times are window-relative."""
    tq = tc + np.arange(-HALF, HALF, DT_CURVE)
    tq = tq[(tq > t[0]) & (tq < t[-1])]
    wm = [((tq - tc) >= a) & ((tq - tc) <= b) for a, b in WINDOWS.values()]
    dt, df = t[1] - t[0], f[1] - f[0]
    get = lambda tt: np.interp(tt, ct, cr, left=np.nan, right=np.nan)
    S_true = curve_scores(W, t[0], dt, df, tq, get(tq), f0s, wm)
    nulls, names = [], []
    for s in SHIFTS:
        nulls.append(curve_scores(W, t[0], dt, df, tq, get(tq - s), f0s, wm))
        names.append(("shift", s))
    for s in [0] + SHIFTS:
        nulls.append(curve_scores(W, t[0], dt, df, tq, get(2 * tc - tq + s), f0s, wm))
        names.append(("rev", s))
    N = np.array(nulls)  # (n_null, n_win, n_f0)
    res = {}
    spec7 = np.array([(k == "shift" and s in SPEC7) or (k == "rev" and s == 0) for k, s in names])
    for i, wname in enumerate(WINDOWS):
        if not np.isfinite(S_true[i]).any():
            continue
        Nw = N[:, i, :]
        good = np.isfinite(Nw).all(axis=1)
        if good.sum() < 5:
            continue
        mu, sd = float(np.nanmean(Nw[good])), float(np.nanstd(Nw[good]))
        z = (S_true[i] - mu) / sd
        j = int(np.nanargmax(z))
        nmax = (np.nanmax(Nw[good], axis=1) - mu) / sd
        g7 = good & spec7
        mu7, sd7 = float(np.nanmean(Nw[g7])), float(np.nanstd(Nw[g7]))
        nmax7 = (np.nanmax(Nw[g7], axis=1) - mu7) / sd7
        res[wname] = dict(
            f0=float(f0s[j]),
            z=round(float(z[j]), 2),
            raw=round(float(S_true[i, j]), 3),
            null_mean=round(mu, 3),
            null_sd=round(sd, 3),
            n_null=int(good.sum()),
            null_max_z_max=round(float(nmax.max()), 2),
            null_max_z_median=round(float(np.median(nmax)), 2),
            null_max_z_sd=round(float(nmax.std()), 2),
            n_null_max_ge=int((nmax >= z[j]).sum()),
            z7=round(float((S_true[i, j] - mu7) / sd7), 2),
            null7_max_z_max=round(float(nmax7.max()), 2),
            n_null7_max_ge=int((nmax7 >= (np.nanmax(S_true[i]) - mu7) / sd7).sum()),
            zcurve=z.astype(np.float32),
            null_env=((np.nanmax(Nw[good], axis=0) - mu) / sd).astype(np.float32),
        )
        cz = []
        for cid, (cct, ccr) in comps.items():
            Sc = curve_scores(W, t[0], dt, df, tq, np.interp(tq, cct, ccr, left=np.nan, right=np.nan), f0s, wm)[i]
            if np.isfinite(Sc).any():
                zc = (Sc - mu) / sd
                jc = int(np.nanargmax(zc))
                cz.append(dict(pass_id=cid, f0=float(f0s[jc]), z=round(float(zc[jc]), 2)))
        res[wname]["competitors"] = cz
    return res, tq, get(tq)


def cepstrogram(x, sr):
    t, f, P = stft_power(x, sr, CEP["nfft"], CEP["hop"], CEP["f_hi"])
    b = f >= CEP["f_lo"]
    f, P = f[b], P[:, b]
    dt = t[1] - t[0]
    Pa = uniform_filter1d(P, size=max(1, int(round(CEP["avg_s"] / dt))), axis=0, mode="nearest")
    D = 10.0 * np.log10(Pa + 1e-14)
    D -= np.median(D, axis=0, keepdims=True)
    xn = np.linspace(-1, 1, len(f))
    Q, _ = np.linalg.qr(np.polynomial.legendre.legvander(xn, 6))
    Dd = D - (D @ Q) @ Q.T  # remove the smooth trend along frequency
    Cq = np.abs(np.fft.rfft(Dd * np.hanning(len(f)), n=CEP["nq"], axis=1)).astype(np.float32)
    tau = np.arange(Cq.shape[1]) / (CEP["nq"] * (f[1] - f[0]))
    k = (tau >= 0.3e-3) & (tau <= 80e-3)
    Cq, tau = Cq[:, k], tau[k]
    med = np.median(Cq, axis=0, keepdims=True)
    mad = np.median(np.abs(Cq - med), axis=0, keepdims=True) * 1.4826 + 1e-9
    return t, f, D, tau, (Cq - med) / mad


def fringe_search(tC, tau, Cn, tc, ct, celev):
    tq = tc + np.arange(-45.0, 45.0, 0.25)
    tq = tq[(tq > tC[0]) & (tq < tC[-1])]
    dt, dq = tC[1] - tC[0], tau[1] - tau[0]

    def score(shift):
        el = np.interp(tq - shift, ct, celev, left=np.nan, right=np.nan)
        ok = np.isfinite(el) & (el > 1.0)
        if ok.mean() < 0.6:
            return np.full(len(H_GRID), np.nan)
        tq_ = 2.0 * H_GRID[:, None] * np.sin(np.radians(el[None, ok])) / K.C
        qi = (tq_ - tau[0]) / dq
        ti = np.broadcast_to((tq[ok] - tC[0]) / dt, qi.shape)
        v = map_coordinates(Cn, [ti, qi], order=1, mode="constant", cval=0.0)
        return np.clip(v, -3.0, 12.0).mean(axis=1)

    S = score(0.0)
    N = np.array([score(s) for s in SHIFTS])
    good = np.isfinite(N).all(axis=1)
    if not np.isfinite(S).any() or good.sum() < 5:
        return None
    mu, sd = float(N[good].mean()), float(N[good].std())
    z = (S - mu) / sd
    j = int(np.nanargmax(z))
    nmax = (N[good].max(axis=1) - mu) / sd
    return dict(
        h_m=round(float(H_GRID[j]), 2),
        z=round(float(z[j]), 2),
        null_max_z_max=round(float(nmax.max()), 2),
        null_max_z_median=round(float(np.median(nmax)), 2),
        n_null_max_ge=int((nmax >= z[j]).sum()),
        n_null=int(good.sum()),
        zcurve=z.astype(np.float32),
        null_env=((N[good].max(axis=0) - mu) / sd).astype(np.float32),
    )


def pool_max(A, target):
    """Max-pool along axis 1 (frequency) so narrow ridges survive display down-sampling."""
    k = max(1, A.shape[1] // target)
    n = (A.shape[1] // k) * k
    return A[:, :n].reshape(A.shape[0], n // k, k).max(axis=2), k


def show(ax, t, f, W, tlim, flim, vmax=12.0, target=520, cmap="magma", vmin=0.0):
    ts = (t >= tlim[0]) & (t <= tlim[1])
    fs = (f >= flim[0]) & (f <= flim[1])
    A = W[np.ix_(ts, fs)]
    A, k = pool_max(A, target)
    ax.imshow(
        A.T,
        origin="lower",
        aspect="auto",
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        interpolation="nearest",
        extent=[t[ts][0], t[ts][-1], f[fs][0], f[fs][0] + A.shape[1] * k * (f[1] - f[0])],
    )
    ax.set_xlim(*tlim)
    ax.set_ylim(*flim)


def main():
    t_all = time.time()
    with open(K.WORK + "/passes.csv") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ("slant_m", "t_heard_s", "height_m", "gs_ms", "horiz_m", "elev_deg", "vrate_fpm"):
            r[k] = float(r[k])
    byid = {r["pass_id"]: r for r in rows}
    curves = np.load(K.WORK + "/curves.npz")
    sr, x = K.load_wav_mmap()
    DUR = len(x) / sr
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    redo = "--redo" in sys.argv
    todo = args or [r["pass_id"] for r in rows if r["slant_m"] <= 10000 and 5 <= r["t_heard_s"] <= DUR - 5]
    resfile = K.WORK + "/results.jsonl"
    done = set()
    if os.path.exists(resfile) and not redo:
        with open(resfile) as fh:
            done = {json.loads(ln)["pass_id"] for ln in fh if ln.strip()}
    env = np.load(K.WORK + "/envelope.npz")
    for pid in todo:
        if pid in done:
            continue
        t_pass = time.time()
        r = byid[pid]
        tc = r["t_heard_s"]
        a, b = max(0.0, tc - PAD), min(DUR, tc + PAD)
        xs = np.asarray(x[int(a * sr) : int(b * sr)], dtype=np.float32) / 32768.0
        ct, cr, cel = curves[pid + "__t"], curves[pid + "__ratio"], curves[pid + "__elev"]
        others = [o for o in rows if o["pass_id"] != pid and abs(o["t_heard_s"] - tc) <= 90 and o["slant_m"] <= 10000]
        comps = {o["pass_id"]: (curves[o["pass_id"] + "__t"], curves[o["pass_id"] + "__ratio"]) for o in others}
        out = dict(
            pass_id=pid,
            reg=r["reg"],
            type=r["type"],
            cls=r["cls"],
            slant_m=r["slant_m"],
            t_heard_s=tc,
            others=[
                dict(
                    pass_id=o["pass_id"],
                    reg=o["reg"],
                    type=o["type"],
                    cls=o["cls"],
                    slant_m=o["slant_m"],
                    dt_s=round(o["t_heard_s"] - tc, 1),
                )
                for o in others
            ],
        )
        specs = {}
        for name, cfg in (("low", LOW), ("high", HIGH)):
            t, f, P = stft_power(xs, sr, cfg["nfft"], cfg["hop"], cfg["fmax"])
            t = t + a
            W = whiten(P, cfg["fw"])
            del P
            res, tq, rq = tone_search(W, t, f, tc, ct, cr, cfg["f0"], comps)
            specs[name] = (t, f, W, res, tq, rq)
            out[name] = {w: {k: v for k, v in d.items() if k not in ("zcurve", "null_env")} for w, d in res.items()}
        tC, fC, D, tau, Cn = cepstrogram(xs, sr)
        tC = tC + a
        fr = fringe_search(tC, tau, Cn, tc, ct, cel)
        out["fringe"] = {k: v for k, v in fr.items() if k not in ("zcurve", "null_env")} if fr else None
        del xs

        # ---------------- figure 1: spectrograms ----------------
        tl = (max(a, tc - HALF), min(b, tc + HALF))
        title = (
            f"{pid}  {r['reg']} {r['type']} ({r['cls']})  slant {r['slant_m'] / 1000:.2f} km, "
            f"height {r['height_m']:.0f} m, "
            f"{r['gs_ms']:.0f} m/s, {r['phase']} {r['vrate_fpm']:+.0f} fpm {r['airport']}  heard CPA {tc:.1f} s"
        )
        oth = "; ".join(
            f"{o['reg'] or o['icao']} {o['type']} {o['cls']} {o['slant_m'] / 1000:.1f} km "
            f"at {o['t_heard_s'] - tc:+.0f} s"
            for o in others
        )
        fig = plt.figure(figsize=(17, 15), dpi=78)
        gs = fig.add_gridspec(3, 4, height_ratios=[1.25, 1.25, 1.0])
        for row, name, flim in ((0, "low", (0, 1500)), (1, "high", (0, 8000))):
            t, f, W, res, tq, rq = specs[name]
            ax = fig.add_subplot(gs[row, :])
            show(ax, t, f, W, tl, flim, target=560)
            ax.axvline(tc, color="cyan", lw=0.8, ls=":")
            for o in others:
                if tl[0] < o["t_heard_s"] < tl[1]:
                    ax.plot(
                        [o["t_heard_s"]], [flim[1] * 0.985], "v", color=COL.get(o["cls"], "white"), ms=9, clip_on=False
                    )
            ax.set_ylabel(f"Hz ({name}: {f[1] - f[0]:.2f} Hz bins)")
            if row == 0:
                ax.set_title(title + "\nothers audible (+-90 s): " + (oth or "none"), fontsize=9)
        ci = 0
        for name in ("low", "high"):
            t, f, W, res, tq, rq = specs[name]
            d = res.get("full")
            if d is None:
                ci += 2
                continue
            f0 = d["f0"]
            lo, hi = f0 * np.nanmin(rq) * 0.93, f0 * np.nanmax(rq) * 1.07
            for overlay in (False, True):
                ax = fig.add_subplot(gs[2, ci])
                ci += 1
                show(ax, t, f, W, tl, (lo, hi), target=400)
                ax.axvline(tc, color="cyan", lw=0.6, ls=":")
                if overlay:
                    ax.plot(tq, f0 * rq * 1.02, "--", color="cyan", lw=0.7)
                    ax.plot(tq, f0 * rq * 0.98, "--", color="cyan", lw=0.7)
                ax.set_title(
                    f"{name} zoom at best f0 {f0:.1f} Hz, z {d['z']:.1f} (null max {d['null_max_z_max']:.1f})"
                    + (" +-2% guides" if overlay else ""),
                    fontsize=8,
                )
        fig.tight_layout()
        fig.savefig(f"{FIG}/{pid}_spec.png")
        plt.close(fig)

        # ---------------- figure 2: fringes, cepstrum, score curves, envelope ----------------
        fig = plt.figure(figsize=(17, 15), dpi=78)
        gs = fig.add_gridspec(4, 2, height_ratios=[1.2, 1.2, 0.8, 0.7])
        ax = fig.add_subplot(gs[0, :])
        show(ax, tC, fC, D, tl, (100, 5000), vmax=10, vmin=-4, cmap="viridis", target=560)
        ax.axvline(tc, color="w", lw=0.8, ls=":")
        ax.set_ylabel("Hz")
        ax.set_title(
            title + "\nfringe view: 2 s averaged power, dB re per-frequency median (no per-frame flattening)",
            fontsize=9,
        )
        ax = fig.add_subplot(gs[1, :])
        ts = (tC >= tl[0]) & (tC <= tl[1])
        qs = tau <= 30e-3
        ax.imshow(
            Cn[np.ix_(ts, qs)].T,
            origin="lower",
            aspect="auto",
            cmap="magma",
            vmin=0,
            vmax=8,
            interpolation="nearest",
            extent=[tC[ts][0], tC[ts][-1], tau[qs][0] * 1e3, tau[qs][-1] * 1e3],
        )
        ax.axvline(tc, color="cyan", lw=0.8, ls=":")
        if fr:
            tt = np.arange(tl[0], tl[1], 0.5)
            el = np.interp(tt, ct, cel, left=np.nan, right=np.nan)
            ax.plot(tt, 2e3 * fr["h_m"] * np.sin(np.radians(el)) / K.C * 1.08, "--", color="cyan", lw=0.6)
            ax.plot(tt, 2e3 * fr["h_m"] * np.sin(np.radians(el)) / K.C * 0.92, "--", color="cyan", lw=0.6)
            ax.set_title(
                f"cepstrogram (robust z per quefrency); guides: tau = 2 h sin(elev)/c for best h = {fr['h_m']} m, "
                f"z {fr['z']} (null max {fr['null_max_z_max']}, {fr['n_null_max_ge']} of {fr['n_null']} nulls >= true)",
                fontsize=9,
            )
        ax.set_ylabel("quefrency (ms)")
        ax.set_ylim(tau[qs][0] * 1e3, 30)
        for i, name in enumerate(("low", "high")):
            ax = fig.add_subplot(gs[2, i])
            res = specs[name][3]
            cfg = LOW if name == "low" else HIGH
            for w, c in (("full", "k"), ("approach", "tab:blue"), ("inner", "tab:green")):
                if w in res:
                    ax.plot(
                        cfg["f0"],
                        res[w]["zcurve"],
                        color=c,
                        lw=0.6,
                        label=f"true curve, {w}: best {res[w]['f0']:.1f} Hz z {res[w]['z']:.1f}",
                    )
            if "full" in res:
                ax.plot(
                    cfg["f0"],
                    res["full"]["null_env"],
                    color="tab:red",
                    lw=0.5,
                    alpha=0.8,
                    label="max over 37 null curves (full)",
                )
            ax.set_xlabel("source frequency f0 (Hz)")
            ax.set_ylabel("score (null sd)")
            ax.legend(fontsize=7)
            ax.grid(alpha=0.3)
        ax = fig.add_subplot(gs[3, 0])
        m = (env["t"] >= tc - PAD) & (env["t"] <= tc + PAD)
        for k, c in (("b50_200", "0.6"), ("b200_2000", "k"), ("b2000_6000", "tab:orange")):
            ax.plot(env["t"][m], env[k][m] - np.median(env[k]), color=c, lw=0.9, label=k)
        ax.axvline(tc, color="c", ls=":")
        for o in others:
            ax.axvline(
                o["t_heard_s"], color={"white": "gray"}.get(COL.get(o["cls"]), COL.get(o["cls"], "gray")), lw=0.6
            )
        ax.set_xlabel("recording time (s)")
        ax.set_ylabel("dB re recording median")
        ax.legend(fontsize=7)
        ax.grid(alpha=0.3)
        ax = fig.add_subplot(gs[3, 1])
        if fr:
            ax.semilogx(H_GRID, fr["zcurve"], "k", lw=0.8, label="true elevation track")
            ax.semilogx(H_GRID, fr["null_env"], color="tab:red", lw=0.6, label="max over shifted nulls")
            ax.legend(fontsize=7)
        ax.set_xlabel("mic height above reflector h (m)")
        ax.set_ylabel("fringe score (null sd)")
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(f"{FIG}/{pid}_fringe.png")
        plt.close(fig)

        out["seconds"] = round(time.time() - t_pass, 1)
        with open(resfile, "a") as fh:
            fh.write(json.dumps(out) + "\n")
        lo, hi = out["low"].get("full", {}), out["high"].get("full", {})
        print(
            f"{pid} {r['reg']:8s} {r['type']:5s} {r['cls']:10s} {r['slant_m'] / 1000:5.2f} km  "
            f"low f0 {lo.get('f0', float('nan')):7.1f} z {lo.get('z', float('nan')):5.1f} "
            f"(nullmax {lo.get('null_max_z_max', float('nan')):5.1f})  "
            f"high f0 {hi.get('f0', float('nan')):7.1f} z {hi.get('z', float('nan')):5.1f} "
            f"(nullmax {hi.get('null_max_z_max', float('nan')):5.1f})  "
            f"fringe z {fr['z'] if fr else float('nan')} "
            f"(nullmax {fr['null_max_z_max'] if fr else float('nan')})  {out['seconds']} s",
            flush=True,
        )
        del specs, D, Cn
    print(f"total {time.time() - t_all:.0f} s")


if __name__ == "__main__":
    main()
