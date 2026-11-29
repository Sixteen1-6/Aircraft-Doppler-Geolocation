"""Refined second pass, written after looking at the first-pass PNGs (which showed fan-tone ridges that are audible
for only 20-40 s with a drifting source frequency, and ground-reflection fringes confined to roughly 50-600 Hz that
sweep too fast for a 2 s average).

 (A) tone search, f0 300-6000 Hz, 5.86 Hz bins, two statistics along the true retarded-time Doppler curve:
       S1 = mean over heard CPA -40..+25 s;  S2 = best 20 s sub-window (centre within -45..+30 s).
     Nulls: the same curve shifted +-20..+-60 s (5 s steps) and the time-reversed curve at shifts -60..+60 s.
     Shifts that land within 12 s of ANOTHER jet's heard CPA (<= 6 km) are flagged; statistics are given with and
     without them (a shifted template can lock onto the neighbour's real tone).
 (B) fringe search in 40-800 Hz at 0.34 s / 2.93 Hz resolution: cepstrum of the per-frame flattened dB spectrum,
     summed along tau(t) = 2 h sin(elevation(t)) / c for mic heights h = 2..60 m; nulls = time shifts as above.

    python 06_refine.py [pass_id ...]   (default: all passes <= 6 km slant plus the two calibration propeller passes)
Appends to refine.jsonl, figures to png/<id>_refine.png."""

import csv
import importlib.util
import json
import os
import sys
import time

import numpy as np
from scipy.ndimage import map_coordinates, uniform_filter1d

import common as K

_spec = importlib.util.spec_from_file_location("pa", str(K.HERE / "04_pass_analysis.py"))
pa = importlib.util.module_from_spec(_spec)
_argv, sys.argv = sys.argv, [sys.argv[0]]
_spec.loader.exec_module(pa)
sys.argv = _argv
plt = pa.plt

PAD = 100.0
F0S = np.geomspace(300.0, 6000.0, 1500)  # 0.2 % steps
SH = [s for s in range(-60, 61, 5) if abs(s) >= 20]
RSH = list(range(-60, 61, 5))
DTC = 0.1
SUB = 20.0
H_GRID = np.geomspace(2.0, 60.0, 180)
FR = dict(nfft=16384, hop=4096, f_lo=40.0, f_hi=800.0, nq=2048, tavg=0.5)


def series(W, t, f, tq, r, f0s):
    """Clipped whitened dB sampled along f0 * r(t): array (n_f0, n_t) with NaN where the curve is undefined."""
    ok = np.isfinite(r)
    out = np.full((len(f0s), len(tq)), np.nan, np.float32)
    if ok.sum() < 50:
        return out
    ti = (tq[ok] - t[0]) / (t[1] - t[0])
    fi = f0s[:, None] * r[None, ok] / (f[1] - f[0])
    v = map_coordinates(W, [np.broadcast_to(ti, fi.shape), fi], order=1, mode="constant", cval=0.0)
    out[:, ok] = np.clip(v, 0.0, pa.CLIP)
    return out


def stats(V, tq, tc):
    """S1 (mean over -40..+25 s) and S2 (best 20 s sub-window) per f0; returns (S1, S2, centre time of the S2
    window)."""
    rel = tq - tc
    m1 = (rel >= -40) & (rel <= 25)
    with np.errstate(invalid="ignore"):
        S1 = np.nanmean(V[:, m1], axis=1) if np.isfinite(V[:, m1]).mean() > 0.6 else np.full(V.shape[0], np.nan)
    n = int(round(SUB / DTC))
    Vz = np.where(np.isfinite(V), V, 0.0)
    cs = np.cumsum(np.concatenate([np.zeros((V.shape[0], 1), np.float32), Vz], axis=1), axis=1)
    cn = np.cumsum(np.concatenate([[0], np.isfinite(V[0]).astype(int)]))
    mv = (cs[:, n:] - cs[:, :-n]) / n
    full = (cn[n:] - cn[:-n]) == n
    cen = rel[: mv.shape[1]] + SUB / 2
    use = full & (cen >= -45) & (cen <= 30)
    if not use.any():
        return S1, np.full(V.shape[0], np.nan), np.full(V.shape[0], np.nan)
    mv = np.where(use[None, :], mv, -1.0)
    j = np.argmax(mv, axis=1)
    return S1, mv[np.arange(len(j)), j], cen[j]


def zrank(true, nulls, keep):
    """true: (n_f0,), nulls: (n_null, n_f0). z of the true maximum against the pooled null values, and how many
    null curves have a maximum >= the true maximum."""
    N = nulls[keep]
    N = N[np.isfinite(N).all(axis=1)]
    if len(N) < 5 or not np.isfinite(true).any():
        return None
    mu, sd = float(N.mean()), float(N.std())
    j = int(np.nanargmax(true))
    nm = (N.max(axis=1) - mu) / sd
    return dict(
        f0=round(float(F0S[j]), 1),
        z=round(float((true[j] - mu) / sd), 2),
        null_max_z_max=round(float(nm.max()), 2),
        null_max_z_median=round(float(np.median(nm)), 2),
        n_ge=int((nm >= (true[j] - mu) / sd).sum()),
        n_null=len(N),
    )


def low_fringe(xs, sr, a):
    t, f, P = pa.stft_power(xs, sr, FR["nfft"], FR["hop"], FR["f_hi"])
    t = t + a
    b = f >= FR["f_lo"]
    f, P = f[b], P[:, b]
    P = uniform_filter1d(P, size=max(1, int(round(FR["tavg"] / (t[1] - t[0])))), axis=0, mode="nearest")
    D = 10.0 * np.log10(P + 1e-14)
    D -= np.median(D, axis=0, keepdims=True)
    Q, _ = np.linalg.qr(np.polynomial.legendre.legvander(np.linspace(-1, 1, len(f)), 3))
    Dd = D - (D @ Q) @ Q.T
    Cq = np.abs(np.fft.rfft(Dd * np.hanning(len(f)), n=FR["nq"], axis=1)).astype(np.float32)
    tau = np.arange(Cq.shape[1]) / (FR["nq"] * (f[1] - f[0]))
    k = (tau >= 3e-3) & (tau <= 120e-3)
    Cq, tau = Cq[:, k], tau[k]
    med = np.median(Cq, axis=0, keepdims=True)
    mad = np.median(np.abs(Cq - med), axis=0, keepdims=True) * 1.4826 + 1e-9
    return t, f, D, tau, (Cq - med) / mad


def fringe_scores(tC, tau, Cn, tc, ct, cel, shift):
    tq = tc + np.arange(-40.0, 40.0, 0.2)
    tq = tq[(tq > tC[0]) & (tq < tC[-1])]
    el = np.interp(tq - shift, ct, cel, left=np.nan, right=np.nan)
    ok = np.isfinite(el) & (el > 3.0)
    if ok.mean() < 0.6:
        return np.full(len(H_GRID), np.nan)
    tt = 2.0 * H_GRID[:, None] * np.sin(np.radians(el[None, ok])) / K.C
    qi = (tt - tau[0]) / (tau[1] - tau[0])
    ti = np.broadcast_to((tq[ok] - tC[0]) / (tC[1] - tC[0]), qi.shape)
    v = map_coordinates(Cn, [ti, qi], order=1, mode="constant", cval=0.0)
    return np.clip(v, -3.0, 15.0).mean(axis=1)


def main():
    with open(K.WORK + "/passes.csv") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ("slant_m", "t_heard_s", "height_m", "gs_ms", "elev_deg", "vrate_fpm"):
            r[k] = float(r[k])
    byid = {r["pass_id"]: r for r in rows}
    curves = np.load(K.WORK + "/curves.npz")
    sr, x = K.load_wav_mmap()
    DUR = len(x) / sr
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    todo = args or [
        r["pass_id"]
        for r in rows
        if 5 <= r["t_heard_s"] <= DUR - 5 and (r["slant_m"] <= 6000 or r["reg"] in ("N22NY", "N93CQ"))
    ]
    out_path = K.WORK + "/refine.jsonl"
    done = set()
    if os.path.exists(out_path) and "--redo" not in sys.argv:
        with open(out_path) as fh:
            done = {json.loads(ln)["pass_id"] for ln in fh if ln.strip()}
    t_all = time.time()
    for pid in todo:
        if pid in done:
            continue
        t0 = time.time()
        r = byid[pid]
        tc = r["t_heard_s"]
        a, b = max(0.0, tc - PAD), min(DUR - 2.0, tc + PAD)
        xs = np.asarray(x[int(a * sr) : int(b * sr)], dtype=np.float32) / 32768.0
        ct, cr, cel = curves[pid + "__t"], curves[pid + "__ratio"], curves[pid + "__elev"]
        nb = [
            o["t_heard_s"] - tc
            for o in rows
            if o["pass_id"] != pid and o["cls"] == "jet" and o["slant_m"] <= 6000 and abs(o["t_heard_s"] - tc) <= 80
        ]
        clean = lambda s, nb=nb: all(abs(s - d) > 12 for d in nb)

        # ---- (A) tones
        t, f, P = pa.stft_power(xs, sr, 8192, 2400, 9500.0)
        t = t + a
        W = pa.whiten(P, 51)
        del P
        tq = tc + np.arange(-60.0, 60.0, DTC)
        tq = tq[(tq > t[0]) & (tq < t[-1])]
        get = lambda tt, ct=ct, cr=cr: np.interp(tt, ct, cr, left=np.nan, right=np.nan)
        rq = get(tq)
        V = series(W, t, f, tq, rq, F0S)
        T1, T2, T2c = stats(V, tq, tc)
        N1, N2, keep = [], [], []
        for s in SH:
            s1, s2, _ = stats(series(W, t, f, tq, get(tq - s), F0S), tq, tc)
            N1.append(s1)
            N2.append(s2)
            keep.append(clean(s))
        for s in RSH:
            s1, s2, _ = stats(series(W, t, f, tq, get(2 * tc - tq + s), F0S), tq, tc)
            N1.append(s1)
            N2.append(s2)
            keep.append(True)
        N1, N2, keep = np.array(N1), np.array(N2), np.array(keep)
        allk = np.ones(len(keep), bool)
        rev = np.arange(len(keep)) >= len(SH)
        out = dict(
            pass_id=pid,
            reg=r["reg"],
            type=r["type"],
            cls=r["cls"],
            slant_m=r["slant_m"],
            t_heard_s=tc,
            neighbour_jet_offsets_s=[round(d, 1) for d in nb],
            n_shift_nulls_flagged=int((~keep).sum()),
            S1_all=zrank(T1, N1, allk),
            S1_clean=zrank(T1, N1, keep),
            S1_rev=zrank(T1, N1, rev),
            S2_all=zrank(T2, N2, allk),
            S2_clean=zrank(T2, N2, keep),
            S2_rev=zrank(T2, N2, rev),
        )
        j2 = int(np.nanargmax(T2)) if np.isfinite(T2).any() else 0
        out["S2_window_centre_s"] = round(float(T2c[j2]), 1) if np.isfinite(T2).any() else None

        # ---- (B) fringes
        tC, fC, D, tau, Cn = low_fringe(xs, sr, a)
        F0 = fringe_scores(tC, tau, Cn, tc, ct, cel, 0.0)
        FN = np.array([fringe_scores(tC, tau, Cn, tc, ct, cel, s) for s in SH])
        fk = np.array([clean(s) for s in SH])
        fr = None
        good = np.isfinite(FN).all(axis=1)
        if np.isfinite(F0).any() and good.sum() >= 5:
            fr = {}
            for name, kk in (("all", good), ("clean", good & fk)):
                if kk.sum() < 4:
                    continue
                mu, sd = float(FN[kk].mean()), float(FN[kk].std())
                j = int(np.nanargmax(F0))
                nm = (FN[kk].max(axis=1) - mu) / sd
                fr[name] = dict(
                    h_m=round(float(H_GRID[j]), 2),
                    z=round(float((F0[j] - mu) / sd), 2),
                    raw=round(float(F0[j]), 3),
                    null_max_z_max=round(float(nm.max()), 2),
                    null_max_z_median=round(float(np.median(nm)), 2),
                    n_ge=int((nm >= (F0[j] - mu) / sd).sum()),
                    n_null=int(kk.sum()),
                    null_best_h=[round(float(H_GRID[int(np.argmax(v))]), 1) for v in FN[kk]],
                )
        out["fringe"] = fr
        out["seconds"] = round(time.time() - t0, 1)
        with open(out_path, "a") as fh:
            fh.write(json.dumps(out) + "\n")

        # ---- figure
        tl = (max(a, tc - 60), min(b, tc + 60))
        fig = plt.figure(figsize=(17, 15), dpi=78)
        gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 1.0, 1.2])
        ax = fig.add_subplot(gs[0, :])
        ts = (tC >= tl[0]) & (tC <= tl[1])
        ax.imshow(
            D[ts].T,
            origin="lower",
            aspect="auto",
            cmap="viridis",
            vmin=-3,
            vmax=12,
            interpolation="nearest",
            extent=[tC[ts][0], tC[ts][-1], fC[0], fC[-1]],
        )
        ax.axvline(tc, color="w", lw=0.8, ls=":")
        ax.set_ylabel("Hz")
        ax.set_title(
            f"{pid} {r['reg']} {r['type']} ({r['cls']}) slant {r['slant_m'] / 1000:.2f} km, "
            f"height {r['height_m']:.0f} m, "
            f"elev at CPA {r['elev_deg']:.0f} deg, heard CPA {tc:.1f} s; other jets <= 6 km at "
            f"{', '.join(f'{d:+.0f} s' for d in nb) or 'none'}\n"
            "40-800 Hz, 0.34 s frames, dB re per-frequency median (fringe view)",
            fontsize=9,
        )
        ax = fig.add_subplot(gs[1, :])
        qs = tau <= 80e-3
        ax.imshow(
            Cn[np.ix_(ts, qs)].T,
            origin="lower",
            aspect="auto",
            cmap="magma",
            vmin=0,
            vmax=10,
            interpolation="nearest",
            extent=[tC[ts][0], tC[ts][-1], tau[qs][0] * 1e3, tau[qs][-1] * 1e3],
        )
        ax.axvline(tc, color="cyan", lw=0.8, ls=":")
        if fr and "all" in fr:
            tt = np.arange(tl[0], tl[1], 0.5)
            el = np.interp(tt, ct, cel, left=np.nan, right=np.nan)
            for k_ in (0.9, 1.1):
                ax.plot(tt, 2e3 * fr["all"]["h_m"] * np.sin(np.radians(el)) / K.C * k_, "--", color="cyan", lw=0.6)
            q = fr.get("clean", fr["all"])
            ax.set_title(
                f"cepstrogram of the 40-800 Hz band; guides = 2 h sin(elev)/c at +-10 % "
                f"for best h = {fr['all']['h_m']} m; "
                f"z {fr['all']['z']} vs all shift nulls (max {fr['all']['null_max_z_max']}, "
                f"{fr['all']['n_ge']}/{fr['all']['n_null']} >= true); "
                f"clean nulls: z {q['z']}, {q['n_ge']}/{q['n_null']}",
                fontsize=9,
            )
        ax.set_ylabel("quefrency (ms)")
        ax.set_ylim(tau[0] * 1e3, 80)
        best = out["S2_all"] or out["S1_all"]
        f0 = best["f0"] if best else 1000.0
        lo, hi = max(0.0, f0 * np.nanmin(rq) * 0.85), f0 * np.nanmax(rq) * 1.15
        for i, overlay in enumerate((False, True)):
            ax = fig.add_subplot(gs[2, i])
            pa.show(ax, t, f, W, tl, (lo, hi), target=450)
            ax.axvline(tc, color="cyan", lw=0.6, ls=":")
            if overlay:
                for k_ in (0.975, 1.025):
                    ax.plot(tq, f0 * rq * k_, "--", color="cyan", lw=0.7)
            if best:
                ax.set_title(
                    f"tone: best 20 s sub-window f0 {f0:.0f} Hz "
                    f"(window centre {out['S2_window_centre_s']:+.0f} s), z {best['z']} "
                    f"(null max {best['null_max_z_max']}, {best['n_ge']}/{best['n_null']} nulls >= true)"
                    + (" +-2.5 % guides" if overlay else ""),
                    fontsize=8,
                )
            ax.set_ylabel("Hz")
        fig.tight_layout()
        fig.savefig(f"{pa.FIG}/{pid}_refine.png")
        plt.close(fig)
        g = lambda d, k: d[k] if d else float("nan")
        print(
            f"{pid} {r['reg']:8s}{r['type']:5s}{r['cls'][:5]:6s}{r['slant_m'] / 1000:5.2f} km | "
            f"S1 f0 {g(out['S1_all'], 'f0'):7.1f} z {g(out['S1_all'], 'z'):5.1f} "
            f"ge {g(out['S1_all'], 'n_ge')}/{g(out['S1_all'], 'n_null')} "
            f"clean ge {g(out['S1_clean'], 'n_ge')}/{g(out['S1_clean'], 'n_null')} | "
            f"S2 f0 {g(out['S2_all'], 'f0'):7.1f} z {g(out['S2_all'], 'z'):5.1f} "
            f"ge {g(out['S2_all'], 'n_ge')}/{g(out['S2_all'], 'n_null')} "
            f"clean ge {g(out['S2_clean'], 'n_ge')}/{g(out['S2_clean'], 'n_null')} "
            f"rev ge {g(out['S2_rev'], 'n_ge')}/{g(out['S2_rev'], 'n_null')} | "
            f"fringe h {fr['all']['h_m'] if fr else float('nan')} z {fr['all']['z'] if fr else float('nan')} "
            f"ge {fr['all']['n_ge'] if fr else '-'}"
            f"/{fr['all']['n_null'] if fr else '-'} "
            f"clean ge {fr['clean']['n_ge'] if fr and 'clean' in fr else '-'} | {out['seconds']} s",
            flush=True,
        )
        del xs, W, V, D, Cn
    print(f"total {time.time() - t_all:.0f} s")


if __name__ == "__main__":
    main()
