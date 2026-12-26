"""Turn many per-station hum tracks into one grid-frequency record, keeping only stations that agree.

A seismometer's 60 Hz line is only useful if it really follows the grid. Some stations carry a line
from their own electronics (inverters, crystal oscillators) that looks right on a spectrum but does
not wander with the grid. So no station is trusted on its own:

1. Seed: correlate every pair of stations over the whole span (lightly smoothed, best lag within
   +-5 s). The largest group of stations that agree with each other (r >= 0.7) is the seed core. If there is none,
   stations that agreed on other days may form one with r >= 0.5: in the noise of the day even good ones can fall short.
2. Check every station, in every 10-minute window, against the median of the core without itself
   (r >= 0.75 at its usual lag counts as a pass). A station counts in a window only inside a run of
   at least 3 passing windows, so one lucky window never lets a look-alike in.
3. Per second, take the weighted median of the stations that count, drop any more than 15 mHz from
   it, and take the median again. Store how many stations agreed and their spread.

The thresholds and the windowed rule follow Provenance's design (docs/live_enf_aggregator_design.md,
https://github.com/jdak907/provenance, MIT, Copyright (c) 2026 Jeff Dumps); the seeding by pairwise
agreement is new here, so the check also works where most candidate stations are look-alikes.
"""
from __future__ import annotations

import warnings

import numpy as np
from scipy.ndimage import uniform_filter1d

WINDOW_S = 600
R_SEED = 0.70
R_SEED_KNOWN = 0.50
R_PASS = 0.75
MAX_LAG_S = 5
LAG_TOL_S = 2
RUN_WINDOWS = 3
OUTLIER_HZ = 0.015
SMOOTH_S = 5
MIN_VALID = 0.5


def shift(x, lag):
    """y[t] = x[t + lag], NaN padded."""
    y = np.full_like(x, np.nan)
    if lag > 0:
        y[:-lag] = x[lag:]
    elif lag < 0:
        y[-lag:] = x[:lag]
    else:
        y[:] = x
    return y


def smooth(x, n=SMOOTH_S):
    """NaN-aware centred moving mean. Each station's tracking noise is white from second to second,
    the grid's wander is shared, so a short mean lifts r for true matches only."""
    ok = np.isfinite(x)
    num = uniform_filter1d(np.where(ok, x, 0.0), n, mode="nearest")
    den = uniform_filter1d(ok.astype(float), n, mode="nearest")
    with np.errstate(all="ignore"):
        y = num / den
    y[den < 0.5] = np.nan
    return y


def corr_lag(a, b, max_lag=MAX_LAG_S, min_n=120):
    """Best Pearson r of a(t + L) against b(t) for L in [-max_lag, max_lag] -> (r, L)."""
    best = (np.nan, 0)
    for L in range(-max_lag, max_lag + 1):
        x = shift(a, L)
        m = np.isfinite(x) & np.isfinite(b)
        if m.sum() < min_n:
            continue
        xa, xb = x[m] - x[m].mean(), b[m] - b[m].mean()
        den = np.sqrt((xa * xa).sum() * (xb * xb).sum())
        if den > 0:
            r = float((xa * xb).sum() / den)
            if not np.isfinite(best[0]) or r > best[0]:
                best = (r, L)
    return best


def _nanmedian(M):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmedian(M, axis=0)


def wmedian(vals, w):
    """Weighted median along axis 0, ignoring NaN. vals (k, n), w (k,)."""
    n = vals.shape[1]
    out = np.full(n, np.nan)
    order = np.argsort(np.where(np.isfinite(vals), vals, np.inf), axis=0)
    sv = np.take_along_axis(vals, order, 0)
    sw = np.where(np.isfinite(sv), w[order], 0.0)
    cw = np.cumsum(sw, 0)
    ok = cw[-1] > 0
    j = np.argmax(cw >= cw[-1] / 2, axis=0)
    out[ok] = sv[j[ok], np.arange(n)[ok]]
    return out


def seed_core(tracks, log=None, least=R_SEED):
    """Largest group of mutually agreeing stations over the whole span -> (ids, lags relative to it)."""
    ids = list(tracks)
    S = {i: smooth(tracks[i]) for i in ids}
    k = len(ids)
    R = np.full((k, k), np.nan)
    L = np.zeros((k, k), int)
    for a in range(k):
        for b in range(a + 1, k):
            r, lag = corr_lag(S[ids[a]], S[ids[b]])
            R[a, b] = R[b, a] = r
            L[a, b], L[b, a] = lag, -lag
    adj = np.nan_to_num(R) >= least
    # connected components of the agreement graph; keep the biggest
    seen, best = set(), []
    for s in range(k):
        if s in seen:
            continue
        comp, stack = [], [s]
        while stack:
            u = stack.pop()
            if u in seen:
                continue
            seen.add(u)
            comp.append(u)
            stack.extend(int(v) for v in np.where(adj[u])[0] if v not in seen)
        if len(comp) > len(best):
            best = comp
    if len(best) < 2:
        return [], {}, R, ids
    # lags relative to the best-connected member
    hub = max(best, key=lambda u: adj[u].sum())
    lags = {ids[u]: (0 if u == hub else int(L[u, hub])) for u in best}
    if log:
        log(f"  agreement core: {len(best)} of {k} stations agree with each other (r >= {least})")
    return [ids[u] for u in best], lags, R, ids


def build(tracks, log=None, known=()):
    """tracks: {id: 1 s array, all the same length and start}. known: the ids of stations that agreed on other days.
    Returns a dict with the consensus record and per-station diagnostics."""
    ids = list(tracks)
    n = len(next(iter(tracks.values())))
    out = dict(f=np.full(n, np.nan), n_sources=np.zeros(n, int), spread_mhz=np.full(n, np.nan),
               core=[], stations={})
    if len(ids) < 2:
        return out
    core, lags, _, _ = seed_core(tracks, log)
    if len(core) < 2:
        core, lags, _, _ = seed_core({i: tracks[i] for i in ids if i in known}, log, R_SEED_KNOWN)
    out["core"] = core
    if len(core) < 2:
        return out
    nw = int(np.ceil(n / WINDOW_S))
    passing = {i: np.zeros(nw, bool) for i in ids}
    rwin = {i: np.full(nw, np.nan) for i in ids}
    lagwin = {i: np.zeros(nw, int) for i in ids}
    for w in range(nw):
        a, b = w * WINDOW_S, min(n, (w + 1) * WINDOW_S)
        for i in ids:
            x = tracks[i][a:b]
            if np.isfinite(x).mean() < MIN_VALID:
                continue
            others = [j for j in core if j != i and np.isfinite(tracks[j][a:b]).mean() >= MIN_VALID]
            if not others:
                continue
            loo = _nanmedian(np.vstack([shift(tracks[j][a:b], lags[j]) for j in others]))
            r, L = corr_lag(smooth(x), smooth(loo))
            rwin[i][w], lagwin[i][w] = r, L
    for i in ids:
        good = np.isfinite(rwin[i]) & (rwin[i] >= R_PASS)
        usual = int(np.median(lagwin[i][good])) if good.any() else 0
        lags[i] = usual
        passing[i] = good & (np.abs(lagwin[i] - usual) <= LAG_TOL_S)
    usable = {}
    for i in ids:
        u = np.zeros(nw, bool)
        w = 0
        while w < nw:
            if passing[i][w]:
                e = w
                while e < nw and passing[i][e]:
                    e += 1
                if e - w >= RUN_WINDOWS:
                    u[w:e] = True
                w = e
            else:
                w += 1
        usable[i] = u
    for w in range(nw):
        a, b = w * WINDOW_S, min(n, (w + 1) * WINDOW_S)
        use = [i for i in ids if usable[i][w]]
        if not use:
            continue
        V = np.vstack([shift(tracks[i][a:b], lags[i]) for i in use])
        wt = np.array([max(rwin[i][w], 0.05) ** 2 for i in use])
        med = wmedian(V, wt)
        V2 = np.where(np.abs(V - med) <= OUTLIER_HZ, V, np.nan)
        med2 = wmedian(V2, wt)
        cnt = np.isfinite(V2).sum(0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            spread = np.nanmedian(np.abs(V2 - med2), axis=0) * 1000
        med2[cnt == 0] = np.nan
        out["f"][a:b], out["n_sources"][a:b], out["spread_mhz"][a:b] = med2, cnt, spread
    for i in ids:
        out["stations"][i] = dict(
            in_core=i in core, lag_s=int(lags.get(i, 0)),
            windows_used=int(usable[i].sum()), windows=nw,
            median_r=None if not np.isfinite(rwin[i]).any() else round(float(np.nanmedian(rwin[i])), 3))
    return out


def quality(n_sources):
    return np.where(n_sources >= 3, "good", np.where(n_sources == 2, "fair",
                    np.where(n_sources == 1, "single", "none")))
