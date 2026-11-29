"""v3.2 PR-2: small helpers for the diagnostics sidecars (no I/O, no imports from the pipeline).

The picker, step 2 and step 5 write what they tried and why into new files next to their outputs; no result
of theirs changes. These helpers do the counting, so it can be tested on synthetic numbers:
  work/NAME.candidates.json   (pick_events.py) every box tried: fit, sigmas, drop reasons, gated share, end slopes
  WORK/pairs_diag.json        (step 2) piece pairs whose valid crossings lie farther apart than step 4's grid reaches
  WORK/holdout_diag.json      (step 5) the power gate's criteria, every luck trial's best rms, range minima per piece
"""
import math

import numpy as np

END_S = 10.0                    # s of trace at each end for the end slopes (choice: about a sixth of a GA pass)
END_MIN_PTS = 5                 # fewer traced points than this in an end: no slope


def clean(obj):
    """obj with every non-finite float (NaN, inf) as None and NumPy scalars and arrays as plain Python, so the file
    is strict JSON."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        return float(obj) if math.isfinite(obj) else None
    return obj


# ---- picker ---------------------------------------------------------------------------------------------------

def read_trace_csv(path):
    """(t, f) of an afg trace CSV (comment and header lines skipped, as the picker counts its points)."""
    with open(path) as fh:
        rows = [ln.split(",")[:2] for ln in fh if ln[:1] not in "#t" and ln.strip()]
    a = np.array(rows, float).reshape(-1, 2)
    return a[:, 0], a[:, 1]


def _slope(t, f):
    t = t - t.mean()
    return float((t * (f - f.mean())).sum() / (t * t).sum())


def trace_end_slopes(t, f, model=None, span_s=END_S, min_pts=END_MIN_PTS):
    """The traced pitch's slope (Hz/s, least squares) over the first and over the last span_s of the trace, and the
    fitted curve's slope over the same points (model: t -> Hz). A trace that still falls steeply where it stops was
    likely cut at the box edge; one whose slope differs from the fit's at an end turned or changed power there.
    Returns {"start": {...}, "end": {...}}, each {t0, t1, n, slope_hz_s, fit_slope_hz_s} or None (too few points)."""
    t, f = np.asarray(t, float), np.asarray(f, float)
    out = {}
    for side in ("start", "end"):
        if t.size < min_pts:
            out[side] = None
            continue
        sel = t <= t.min() + span_s if side == "start" else t >= t.max() - span_s
        ts, fs = t[sel], f[sel]
        if ts.size < min_pts or np.ptp(ts) <= 0:
            out[side] = None
            continue
        d = {"t0": float(ts.min()), "t1": float(ts.max()), "n": int(ts.size), "slope_hz_s": _slope(ts, fs),
             "fit_slope_hz_s": None}
        if model is not None:
            fm = np.asarray(model(ts), float)
            if np.all(np.isfinite(fm)):
                d["fit_slope_hz_s"] = _slope(ts, fm)
        out[side] = d
    return out


def gated_fraction(spec, t0, t1):
    """Share of the spectrogram's frames inside [t0, t1] that afg gated (speech, transients: zeroed before tracing);
    None when the spectrogram has no gate mask or no frame falls inside."""
    if spec is None or "gated" not in spec or "t" not in spec:
        return None
    t = np.asarray(spec["t"], float)
    g = np.asarray(spec["gated"], bool)
    if g.shape != t.shape:
        return None
    sel = (t >= t0) & (t <= t1)
    return float(g[sel].mean()) if sel.any() else None


# ---- step 2 ---------------------------------------------------------------------------------------------------

def far_crossings(fa, fb, lat, lon, keys, best_lat, best_lon, far_m, t=None, best_t=None):
    """Piece pairs with valid crossings farther than far_m from the one step 2 keeps (its lowest-cost crossing, the
    centre of step 4's scoring grid): a spot the grid does not reach. One meeting of two planes smears its valid
    crossings over a few km (the gap and steepness windows), so t (plane A's sample time of each crossing) and best_t
    (the kept crossing's) also give how far apart in time the far crossings are: minutes mean another meeting.
    fa, fb, lat, lon: every valid crossing (pieces and spot); keys (n, 2): the kept pairs, with their kept spots
    best_lat, best_lon. Returns (crossings per kept pair, farthest crossing from the kept one in m, largest |t - best_t|
    in s among the crossings farther than far_m; 0 where none or no times), each of length n."""
    keys = np.asarray(keys, np.int64).reshape(-1, 2)
    n = len(keys)
    count, far, far_dt = np.zeros(n, np.int64), np.zeros(n), np.zeros(n)
    fa, fb = np.asarray(fa, np.int64), np.asarray(fb, np.int64)
    if n == 0 or fa.size == 0:
        return count, far, far_dt
    kc = (keys[:, 0] << 32) | keys[:, 1]
    order = np.argsort(kc, kind="stable")
    kc_sorted = kc[order]
    xc = (fa << 32) | fb
    pos = np.clip(np.searchsorted(kc_sorted, xc), 0, n - 1)
    hit = kc_sorted[pos] == xc                         # every valid crossing belongs to a kept pair; guard anyway
    k = order[pos[hit]]
    blat, blon = np.asarray(best_lat, float)[k], np.asarray(best_lon, float)[k]
    la, lo = np.asarray(lat, float)[hit], np.asarray(lon, float)[hit]
    # equirectangular distance: exact enough at the 1-10 km this counts
    dn = np.radians(la - blat) * 6371000.0
    de = np.radians(lo - blon) * 6371000.0 * np.cos(np.radians(0.5 * (la + blat)))
    d = np.hypot(dn, de)
    np.add.at(count, k, 1)
    np.maximum.at(far, k, d)
    if t is not None and best_t is not None:
        dt = np.abs(np.asarray(t, float)[hit] - np.asarray(best_t, float)[k])
        np.maximum.at(far_dt, k, np.where(d > far_m, dt, 0.0))
    return count, far, far_dt


# ---- step 5 ---------------------------------------------------------------------------------------------------

def range_minima(X, fid, idx, d0, o):
    """Which of the samples idx (indices into X, sorted or not) are local minima of the range to o along their own
    piece: no farther than the previous sample and nearer than the next, as afg's cpa_events counts them. d0: their
    ranges. Samples of a piece are consecutive in X (common.resample). Returns (is_min, edge), edge = the minimum is
    a piece's first or last sample (a track end)."""
    X, fid = np.asarray(X, float), np.asarray(fid)
    idx = np.asarray(idx, np.int64)
    d0 = np.asarray(d0, float)
    n = len(fid)
    hp = (idx > 0) & (fid[np.maximum(idx - 1, 0)] == fid[idx])
    hn = (idx < n - 1) & (fid[np.minimum(idx + 1, n - 1)] == fid[idx])
    dp = np.where(hp, np.linalg.norm(X[np.maximum(idx - 1, 0)] - o, axis=1), np.inf)
    dn = np.where(hn, np.linalg.norm(X[np.minimum(idx + 1, n - 1)] - o, axis=1), np.inf)
    is_min = (d0 <= dp) & (d0 < dn)
    return is_min, is_min & ~(hp & hn)


def minima_per_piece(pieces, is_min, edge, in_window, speed_ok):
    """Per piece, its range minima inside the window: [piece, minima, at a track end, at a speed step 5 matches].
    Only pieces with at least one minimum in the window, sorted by piece."""
    pieces = np.asarray(pieces, np.int64)
    m = np.asarray(is_min, bool) & np.asarray(in_window, bool)
    if not m.any():
        return []
    p = pieces[m]
    e, s = np.asarray(edge, bool)[m], np.asarray(speed_ok, bool)[m]
    u, inv = np.unique(p, return_inverse=True)
    n_min = np.bincount(inv, minlength=u.size)
    n_edge = np.bincount(inv, weights=e, minlength=u.size).astype(int)
    n_spd = np.bincount(inv, weights=s, minlength=u.size).astype(int)
    return [[int(a), int(b), int(c), int(d)] for a, b, c, d in zip(u, n_min, n_edge, n_spd)]


def gate_label(why):
    """One word for power_gate_why's result: 'short' (too few ADS-B samples each side), 'vz', 'speed', 'vz+speed' or
    'closed'; None when no track piece was checked."""
    if not why:
        return None
    if not why["samples_ok"]:
        return "short"
    return "+".join(k for k, x in (("vz", why["vz_open"]), ("speed", why["speed_open"])) if x) or "closed"


def gate_summary(conf_rows):
    """Counts over the confirmations (rows of holdout_diag's 'checks' with ok true): which criterion opened the gate,
    how many used a pitch step, and how many confirm only through a gate the speed criterion alone opened (4e's
    candidate: those would be lost without it)."""
    out = {"confirmations": 0, "timing_only": 0, "closed": 0, "short": 0, "vz": 0, "speed": 0, "vz+speed": 0,
           "no_track": 0, "with_pitch_step": 0, "only_by_speed_gate": 0}
    for c in conf_rows:
        if not c["ok"]:
            continue
        out["confirmations"] += 1
        if c["rms_hz"] is None and c.get("timing_only"):
            out["timing_only"] += 1
            continue
        g = c.get("gate")
        out[g if g in out else "no_track"] += 1
        if c.get("pitch_step"):
            out["with_pitch_step"] += 1
            if g == "speed" and not c.get("ok_one_pitch"):
                out["only_by_speed_gate"] += 1
    return out
