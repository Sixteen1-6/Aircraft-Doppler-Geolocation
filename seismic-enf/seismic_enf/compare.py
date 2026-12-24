"""Grade a rebuilt record against an independent grid-frequency log.

Reference formats:
  zenodo       De Din, Carta and Hartmann, Zenodo 10.5281/zenodo.17366693 (CC BY 4.0):
               'Time;f60;QI', UTC, f60 = deviation in mHz, QI 0 = measured (2 = filled gap, dropped).
               May be given as the .csv, a .csv.gz, or 'path/to.zip::member.csv'.
  seismic-enf  this tool's own CSV (time_utc,f_hz,...)
  osf          Jumar et al. power-grid-frequency database (OSF by5hu): 'time,frequency' rows, UTC.
"""
from __future__ import annotations

import datetime as dt
import gzip
import io
import zipfile

import numpy as np

from .consensus import shift


def _open_text(path):
    if "::" in path:
        zp, member = path.split("::", 1)
        z = zipfile.ZipFile(zp)
        return io.TextIOWrapper(z.open(member), encoding="utf-8", errors="replace")
    if path.endswith(".gz"):
        return gzip.open(path, "rt", errors="replace")
    return open(path, errors="replace")


def _epoch(s):
    return int(dt.datetime.fromisoformat(s.replace("Z", "").replace(" ", "T")[:19])
               .replace(tzinfo=dt.timezone.utc).timestamp())


def load(path, fmt="seismic-enf", t_min=None, t_max=None):
    """-> dict {utc second: Hz}. Rows outside [t_min, t_max] are skipped cheaply by text prefix."""
    lo = dt.datetime.fromtimestamp(t_min, dt.timezone.utc).strftime("%Y-%m-%d %H") if t_min else None
    hi = dt.datetime.fromtimestamp(t_max, dt.timezone.utc).strftime("%Y-%m-%d %H") if t_max else None
    out = {}
    with _open_text(path) as fh:
        next(fh, None)
        for ln in fh:
            if len(ln) < 20 or not ln[0].isdigit():
                continue
            key = ln[:13].replace("T", " ")
            if (lo and key < lo) or (hi and key > hi):
                continue
            if fmt == "zenodo":
                p = ln.rstrip().split(";")
                if len(p) < 3 or p[2].strip() != "0":
                    continue
                out[_epoch(p[0])] = 60.0 + float(p[1]) / 1000.0
            elif fmt == "osf":
                p = ln.rstrip().split(",")
                out[_epoch(p[0])] = float(p[1])
            else:
                p = ln.rstrip().split(",")
                out[_epoch(p[0])] = float(p[1])
    return out


def compare(ours_path, truth_path, truth_fmt="auto", max_lag=10):
    if truth_fmt == "auto":
        zen = "zenodo" in truth_path.lower() or truth_path.endswith(".zip") or "::" in truth_path
        truth_fmt = "zenodo" if zen else "seismic-enf"
    ours = load(ours_path)
    if not ours:
        return dict(error="no rows in our record")
    t0, t1 = min(ours), max(ours)
    truth = load(truth_path, truth_fmt, t0 - 3600, t1 + 3600)
    n = t1 - t0 + 1
    a = np.full(n, np.nan)
    b = np.full(n, np.nan)
    for t, v in ours.items():
        a[t - t0] = v
    for t, v in truth.items():
        if t0 <= t <= t1:
            b[t - t0] = v
    best = None
    for L in range(-max_lag, max_lag + 1):
        x = shift(a, L)
        m = np.isfinite(x) & np.isfinite(b)
        if m.sum() < 300:
            continue
        r = float(np.corrcoef(x[m], b[m])[0, 1])
        if best is None or r > best[0]:
            best = (r, L, m, x)
    if best is None:
        return dict(error="less than 5 minutes of overlap with the reference", ours_s=len(ours), truth_s=len(truth))
    r, L, m, x = best
    err = (x[m] - b[m]) * 1000
    r0m = np.isfinite(a) & np.isfinite(b)
    return dict(
        overlap_s=int(m.sum()), our_seconds=len(ours), reference_seconds_in_span=int(np.isfinite(b).sum()),
        r_at_best_lag=round(r, 4), best_lag_s=int(L),
        note_lag="ours(t + lag) matches reference(t)",
        r_at_lag_0=round(float(np.corrcoef(a[r0m], b[r0m])[0, 1]), 4) if r0m.sum() > 300 else None,
        rms_error_mhz=round(float(np.sqrt(np.mean(err ** 2))), 2),
        median_abs_error_mhz=round(float(np.median(np.abs(err))), 2),
        p95_abs_error_mhz=round(float(np.percentile(np.abs(err), 95)), 2),
        mean_bias_mhz=round(float(np.mean(err)), 2))
