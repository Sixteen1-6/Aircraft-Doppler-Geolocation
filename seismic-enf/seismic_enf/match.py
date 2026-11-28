"""Date a recording: slide its mains-hum track along a grid-frequency record and find where it fits.

The recording is decoded with ffmpeg to 2 kHz mono. Each harmonic of 60 Hz up to 480 Hz is tracked;
the one whose line is clearest and wanders like a grid is used (rectifiers and LED drivers often put
more hum at 120, 240 or 360 Hz than at 60 Hz). The track is then compared with the record at every
start time in the search span. The answer is the best start; how far it stands above all the other
starts is the evidence. A match only means something if it beats the rest by a wide margin.
"""
from __future__ import annotations

import datetime as dt
import subprocess

import numpy as np

from .compare import load
from .consensus import smooth
from .mseed import Segment
from .track import hum_score, track_on_grid

AUDIO_FS = 2000
HARMONICS = tuple(range(1, 9))


def audio_track(path, harmonic=None, log=print):
    raw = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, "-ac", "1",
                          "-ar", str(AUDIO_FS), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(float)
    n = int(len(x) / AUDIO_FS)
    seg = Segment("audio", 0.0, float(AUDIO_FS), x)
    best = None
    for h in ([harmonic] if harmonic else HARMONICS):
        f, _ = track_on_grid([seg], 0, n, h, 60.0)
        s = hum_score(f)
        log(f"  {60 * h:3d} Hz: line in {np.isfinite(f).mean() * 100:4.1f}% of seconds, score {s:.2f}")
        if best is None or s > best[0]:
            best = (s, h, f)
    log(f"using {60 * best[1]} Hz (harmonic {best[1]})")
    return best[2], best[1], best[0]


def match(audio, record, search_start=None, search_end=None, harmonic=None, exclude_s=60, log=print):
    f_a, h, score = audio_track(audio, harmonic, log)
    return match_track(f_a, h, score, record, search_start, search_end, exclude_s)


def match_track(f_a, h, score, record, search_start=None, search_end=None, exclude_s=60, keep_curve=False):
    """match() for a hum track already measured (f_a: grid Hz per recording second). keep_curve=True also returns
    r at every start tried (_starts, _r) and the record (_t0, _rec) for plotting."""
    ref = load(record)
    if not ref:
        raise SystemExit("record is empty")
    r0, r1 = min(ref), max(ref)
    R = np.full(r1 - r0 + 1, np.nan)
    for t, v in ref.items():
        R[t - r0] = v
    na = len(f_a)
    lo = int(search_start.timestamp()) if search_start else r0
    hi = int(search_end.timestamp()) if search_end else r1 - na + 1
    a = smooth(f_a)
    Rs = smooth(R)
    starts = np.arange(max(lo, r0), min(hi, r1 - na + 1) + 1)
    if len(starts) == 0:
        raise SystemExit("the record does not cover the recording at any start in the search span")
    rr = np.full(len(starts), np.nan)
    for k, s in enumerate(starts):
        b = Rs[s - r0:s - r0 + na]
        m = np.isfinite(a) & np.isfinite(b)
        if m.sum() >= 120:
            rr[k] = np.corrcoef(a[m], b[m])[0, 1]
    j = int(np.nanargmax(rr))
    others = rr[np.abs(starts - starts[j]) > exclude_s]
    others = others[np.isfinite(others)]
    t_best = int(starts[j])
    b = R[t_best - r0:t_best - r0 + na]
    m = np.isfinite(f_a) & np.isfinite(b)
    err = (f_a[m] - b[m]) * 1000
    res = dict(
        harmonic_hz=60 * h, hum_score=round(score, 3), recording_s=na,
        best_start_utc=dt.datetime.fromtimestamp(t_best, dt.timezone.utc).isoformat(),
        r=round(float(rr[j]), 4),
        runner_up_r=round(float(others.max()), 4) if len(others) else None,
        z_vs_other_starts=(round(float((rr[j] - others.mean()) / (others.std() + 1e-12)), 1)
                           if len(others) > 10 else None),
        starts_searched=int(np.isfinite(rr).sum()), seconds_compared=int(m.sum()),
        rms_error_mhz=round(float(np.sqrt(np.mean(err ** 2))), 2),
        mean_bias_mhz=round(float(np.mean(err)), 2))
    if keep_curve:
        res.update(_starts=starts, _r=rr, _t0=r0, _rec=R)
    return res
