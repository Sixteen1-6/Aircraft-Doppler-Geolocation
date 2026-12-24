"""Hum clock: when was this recorded, and on which power grid, from the mains hum in the sound.

The grid's frequency is 60 Hz give or take a few hundredths, the same everywhere on one grid, and never repeats.
A log of it for the day (seismic-enf rebuilds one from public seismometers) therefore dates any recording with a hum.

seismic-enf's own matcher first measures the hum's pitch every second and then correlates. That needs a clear hum.
Here nothing is measured first: for every possible start the log says where the hum should be, second by second and
in every harmonic, and the score is how much louder the recording is exactly there than around it. Faint hums add up.

    evidence(second, pitch) = sum over harmonics of ln(1 + power at that pitch / power around it)
    score(start) = how much evidence lies along the log's curve, against the same curve with its seconds shuffled

The shuffled curve has the same pitches in the wrong order. What stays at one pitch for the whole recording (a motor, a
crystal-driven device) fits both equally well, so it can't fake a time.

The recorder's own clock may run fast or slow, which shifts the hum by a constant share: that shift is searched too.
"""
from __future__ import annotations

import csv
import gzip
import shutil
import subprocess
from dataclasses import dataclass

import numpy as np

FS = 4000
BASE = 60.0
HARMONICS = (1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16)
HOP_S = 8
DEV = np.arange(-100, 100.1, 1.0) / 1000      # Hz at 60: how far from 60 the grid can be, plus the clock's shift
CLOCK = np.arange(-12, 12.1, 1.0) / 1000      # Hz at 60: 12 mHz is a clock 200 parts per million off
AWAY_S = 60                                   # another start counts as another answer from here on


def frame_s(h):
    """Longer frames see a fainter hum, but the grid moves h times faster in harmonic h."""
    return 32 if h <= 3 else 16 if h <= 8 else 8


def ffmpeg():
    """The program that reads sound files: the computer's own, else the one that comes with imageio-ffmpeg."""
    exe = shutil.which("ffmpeg")
    if exe is None:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    return exe


def load_audio(path, fs=FS):
    raw = subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(fs),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def loudness_map(x, fs=FS):
    """L[h, k, j]: evidence for a hum at 60 Hz + DEV[j] in harmonic h and the frame centred on centres[k]."""
    n_s = len(x) // fs
    centres = np.arange(16, n_s - 16 + 1, HOP_S)
    maps = []
    t = np.arange(len(x)) / fs
    for h in HARMONICS:
        if h * BASE > fs / 2 - 20:
            continue
        # bring harmonic h to 0 Hz and keep +-12.5 Hz around it
        q = fs // 25
        z = x * np.exp(-2j * np.pi * h * BASE * t).astype(np.complex64)
        m = len(z) // q
        win = np.hanning(2 * q + 1)[1:]
        win = (win / win.sum()).astype(np.float32)
        zz = np.concatenate([np.zeros(q // 2, z.dtype), z, np.zeros(2 * q, z.dtype)])
        d = np.lib.stride_tricks.sliding_window_view(zz, 2 * q)[::q][:m] @ win
        nf = frame_s(h) * 25
        w = np.hanning(nf)
        tt = (np.arange(nf) - nf / 2) / 25
        idx = (centres * 25 - nf // 2)[:, None] + np.arange(nf)
        F = d[np.clip(idx, 0, len(d) - 1)] * w
        on = np.abs(F @ np.exp(-2j * np.pi * np.outer(tt, h * DEV))) ** 2
        # the noise around it: 0.15 to 0.45 Hz per harmonic step away, both sides, at least 0.4 Hz wide
        lo, hi = 0.13 * h + 1.5 / frame_s(h) * 2, 0.13 * h + 1.5 / frame_s(h) * 2 + 1.5
        off = np.concatenate([-np.linspace(lo, hi, 24), np.linspace(lo, hi, 24)])
        floor = np.median(np.abs(F @ np.exp(-2j * np.pi * np.outer(tt, off))) ** 2, axis=1, keepdims=True) / np.log(2)
        maps.append(np.log1p(on / (floor + 1e-20)).astype(np.float32))
    return centres, np.array(maps)


def load_log(path):
    """A grid log -> (first second, Hz - 60 per second, nan where missing)."""
    t, f = [], []
    with gzip.open(path, "rt") as fh:
        for r in csv.DictReader(fh):
            t.append(np.datetime64(r["time_utc"].rstrip("Z")).astype("datetime64[s]").astype(np.int64))
            f.append(float(r["f_hz"]) - BASE)
    t = np.array(t)
    out = np.full(t.max() - t.min() + 1, np.nan)
    out[t - t.min()] = f
    return int(t.min()), out


@dataclass
class Match:
    start_unix: int
    score: float          # standard deviations above the other starts of this grid
    lead: float           # score minus that of the best start at least AWAY_S away
    clock_ppm: float
    covered: float        # share of the frames the log covers


def _scan(starts, t0, ref, centres, L, V):
    """Best score over the clock shifts at each start: (score, index into CLOCK, share of frames the log covers)."""
    nj, kk = len(DEV), np.arange(len(centres))
    best = np.full(len(starts), -np.inf, np.float32)
    arg = np.zeros(len(starts), int)
    cov = np.zeros(len(starts))
    for a in range(0, len(starts), 4096):
        b = slice(a, a + 4096)
        r = ref[(starts[b] - t0)[:, None] + centres]
        miss = ~np.isfinite(r)
        cov[b] = 1 - miss.mean(axis=1)
        j0 = np.round((np.nan_to_num(r) - DEV[0]) * 1000).astype(np.int64)
        for c, shift in enumerate(np.round(CLOCK * 1000).astype(int)):
            j = j0 + shift
            j = np.where(miss | (j < 0) | (j >= nj), nj, j)
            v = L[kk, j].sum(axis=1) / np.sqrt(V[j].sum(axis=1) + 1e-6)
            better = v > best[b]
            best[b][better] = v[better]
            arg[b][better] = c
    best[cov < 0.5] = np.nan
    return best, arg, cov


def match(centres, L, t0, log, first=None, last=None, step=4):
    """Try every start in [first, last] (unix seconds), then every second around the best.
    L: evidence with the harmonics added (loudness_map(...)[1].sum(0)). Returns (Match, starts, score per start)."""
    dur = int(centres[-1] + 16)
    ok = np.isfinite(log)
    k9 = np.ones(9)
    num, den = np.convolve(np.where(ok, log, 0), k9, "same"), np.convolve(ok.astype(float), k9, "same")
    ref = np.where(den > 4.5, num / np.maximum(den, 1e-9), np.nan)
    end = t0 + len(log) - dur
    first, last = max(first or t0, t0), min(last or end, end)
    # one more column, all zero, for the seconds the log misses
    mean, var = L.mean(axis=0), L.var(axis=0)
    Lz = np.concatenate([L - mean, np.zeros((len(L), 1), L.dtype)], axis=1)
    V = np.append(var, 0.0)
    starts = np.arange(first, last + 1, step)
    best, _, _ = _scan(starts, t0, ref, centres, Lz, V)
    if not np.isfinite(best).any():             # the log covers no start well enough
        return Match(int(first), 0.0, 0.0, 0.0, 0.0), starts, best
    i = int(np.nanargmax(best))
    o = best[(np.abs(starts - starts[i]) >= AWAY_S) & np.isfinite(best)]
    mid = np.median(o)
    sd = 1.4826 * np.median(np.abs(o - mid)) + 1e-9
    fine = np.arange(max(first, starts[i] - 2 * step), min(last, starts[i] + 2 * step) + 1)
    fb, fa, fc = _scan(fine, t0, ref, centres, Lz, V)
    k = int(np.nanargmax(fb))
    return (Match(int(fine[k]), float((fb[k] - mid) / sd), float((fb[k] - o.max()) / sd),
                  float(CLOCK[fa[k]] / BASE * 1e6), float(fc[k])), starts, (best - mid) / sd)
