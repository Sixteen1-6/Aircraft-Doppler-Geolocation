"""Per-second mains-hum frequency from one seismometer channel.

The method (8 s Hann frames stepped every second, complex demodulation to the hum line or its alias,
zoom FFT, parabolic peak, 6 dB SNR floor) is adapted from Provenance (provenance_fx/enf/seismic.py),
https://github.com/jdak907/provenance, MIT License, Copyright (c) 2026 Jeff Dumps.
"""
from __future__ import annotations

from fractions import Fraction

import numpy as np
from scipy.signal import resample_poly

FRAME_S = 8.0          # analysis frame
DEC_FS = 10.0          # complex baseband rate after demodulation
PAD = 8                # zero padding of each frame's FFT
MIN_SNR_DB = 6.0       # seconds below this are dropped


def alias_of(fs, harmonic, nominal=60.0):
    """Where harmonic k of the mains appears at sample rate fs: (centre Hz, sign).
    A 100 Hz channel sees 60 Hz folded to 40 Hz, running backwards (sign -1)."""
    f = (harmonic * nominal) % fs
    sign = 1
    if f > fs / 2:
        f, sign = fs - f, -1
    return f, sign


def track_segment(seg, harmonic=1, nominal=60.0, half=None):
    """Hum frequency of one contiguous segment, one value per whole UTC second.
    Returns (t, f_grid_hz, snr_db); t are integer UTC seconds at the frame centres."""
    empty = np.zeros(0, np.int64), np.zeros(0), np.zeros(0)
    fs = seg.fs
    fc, sign = alias_of(fs, harmonic, nominal)
    half = half or 0.12 * harmonic
    if len(seg.data) < (FRAME_S + 2) * fs or fc < 1 or fc > fs / 2 - 1:
        return empty
    x = seg.data - np.mean(seg.data)
    z = x * np.exp(-2j * np.pi * fc * np.arange(len(x)) / fs)
    q = fs / DEC_FS
    if abs(q - round(q)) > 1e-6:
        fr = Fraction(DEC_FS / fs).limit_denominator(200)
        up, down = max(1, fr.numerator), max(1, fr.denominator)
    else:
        up, down = 1, int(round(q))
    zd = resample_poly(z, up, down)
    fsd = fs * up / down
    nf = int(round(FRAME_S * fsd))
    nfft = nf * PAD
    t_first = int(np.ceil(seg.start + FRAME_S / 2))
    t_last = int(np.floor(seg.start + (len(zd) - nf) / fsd + FRAME_S / 2))
    if t_last < t_first:
        return empty
    T = np.arange(t_first, t_last + 1)
    k0 = np.round((T - FRAME_S / 2 - seg.start) * fsd).astype(int)
    keep = (k0 >= 0) & (k0 + nf <= len(zd))
    T, k0 = T[keep], k0[keep]
    win = np.hanning(nf)
    freqs = np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fsd))
    band = np.where(np.abs(freqs) <= half)[0]
    wide = np.abs(freqs) <= min(3.0, fsd / 2 * 0.9)
    df = freqs[1] - freqs[0]
    F = np.empty(len(T))
    S = np.empty(len(T))
    for a in range(0, len(T), 2048):
        idx = k0[a:a + 2048, None] + np.arange(nf)[None, :]
        P = np.abs(np.fft.fftshift(np.fft.fft(zd[idx] * win, nfft, axis=1), axes=1)) ** 2
        jj = band[np.argmax(P[:, band], axis=1)]
        rows = np.arange(len(jj))
        lo = np.log(P[rows, np.clip(jj - 1, 0, nfft - 1)] + 1e-30)
        mid = np.log(P[rows, jj] + 1e-30)
        hi = np.log(P[rows, np.clip(jj + 1, 0, nfft - 1)] + 1e-30)
        den = lo - 2 * mid + hi
        ok = np.abs(den) > 1e-12
        d = np.clip(np.where(ok, 0.5 * (lo - hi) / np.where(ok, den, 1), 0.0), -0.5, 0.5)
        F[a:a + len(jj)] = freqs[jj] + d * df
        S[a:a + len(jj)] = 10 * np.log10(P[rows, jj] / (np.median(P[:, wide], axis=1) + 1e-30) + 1e-30)
    return T.astype(np.int64), nominal + sign * F / harmonic, S


def track_on_grid(segs, t0, n, harmonic=1, nominal=60.0, min_snr=MIN_SNR_DB):
    """Tracks of all segments of one channel on a 1 s grid [t0, t0 + n). NaN where no hum."""
    f = np.full(n, np.nan)
    snr = np.full(n, np.nan)
    for s in segs:
        T, F, S = track_segment(s, harmonic, nominal)
        i = T - int(t0)
        m = (i >= 0) & (i < n)
        f[i[m]] = F[m]
        snr[i[m]] = S[m]
    f[~(snr >= min_snr)] = np.nan
    f[np.abs(f - nominal) > 0.5] = np.nan
    return f, snr


def hum_score(f, nominal=60.0):
    """How usable a short track is: share of seconds with a hum line that wanders like a grid.
    A line pinned at exactly the nominal value (crystal-locked electronics) scores 0."""
    ok = np.isfinite(f) & (np.abs(f - nominal) < 0.1)
    if ok.sum() < 60:
        return 0.0
    v = f[ok]
    if np.std(v) < 0.0007:          # grid wander over 10 min is several mHz; a crystal is flat
        return 0.0
    return float(ok.mean())
