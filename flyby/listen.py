"""The recording as a picture: how loud each pitch is at each moment.

Pitch is held on a logarithmic scale (steps of half a percent), because a plane that passes shifts all its harmonics by
the same factor: on this scale they all draw the same line. Hum, wind and steady tones are taken out, so that every
cell of the picture says how far it stands above its own surroundings, in standard deviations.
"""
import math
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from itertools import product

import numba as nb
import numpy as np
from scipy import signal

from .units import BIN

RATE = 2000                    # Hz, the sound is brought down to this: nothing above 850 Hz is used
SHORTEST = 30.0                # s: shorter recordings are refused
HOP = 0.5                      # s between columns
LOW, HIGH = 36.0, 850.0        # Hz, from the slowest engine's note to where the harmonics drown
PITCHES = int(math.log(HIGH / LOW) / BIN) + 1
FREQUENCY = LOW * np.exp(BIN * np.arange(PITCHES))      # Hz of each row
WINDOWS = ((36, 90, 2.0), (90, 180, 1.5), (180, 360, 1.0), (360, 850, 0.6))      # Hz, Hz, seconds of sound per cell:
# long windows tell pitches apart better, but a plane's pitch moves on meanwhile, the more the higher it is
STEADY = 90.0                  # s: what sounds for half of this time is background; a slow pass crosses a row in 33 s
AROUND = 0.20                  # and what sounds in all rows within 20 % is a gust or a slammed door
LOUDEST = 4.6                  # a cell counts at most this many times the background's power (its 99th percentile)


def read(path):
    """The sound as one channel at RATE, whatever the file's format (ffmpeg reads it)."""
    exe = shutil.which("ffmpeg")
    if exe is None:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    command = [exe, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(4 * RATE), "-f", "f32le", "-"]
    r = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode or not r.stdout:
        with open(path, "rb") as f:
            if f.read(20) == b"version https://git-":
                raise ValueError(f"{path} is only a Git LFS pointer: `git lfs pull` fetches the recording itself")
        said = r.stderr.decode(errors="replace").strip().splitlines() or ["there is no sound in it"]
        raise ValueError(f"ffmpeg cannot read {path}: {said[-1]}")
    sound = signal.resample_poly(np.frombuffer(r.stdout, np.float32), 1, 4).astype(np.float32)
    if len(sound) < SHORTEST * RATE:
        raise ValueError(f"{path} is only {len(sound) / RATE:.0f} s long: a plane takes a minute or more to pass")
    return sound


@nb.njit(parallel=True, cache=True)
def _running_median(a, half, every):
    """Median over +-half columns, worked out every `every` columns, straight lines in between."""
    rows, n = a.shape
    out = np.empty_like(a)
    knots = (n - 1) // every + 2
    for i in nb.prange(rows):
        at, med = np.empty(knots), np.empty(knots)
        for k in range(knots):
            c = min(k * every, n - 1)
            at[k], med[k] = c, np.median(a[i, max(0, c - half):min(n, c + half + 1)])
        for t in range(n):
            k = min(t // every, knots - 2)
            w = (t - at[k]) / max(at[k + 1] - at[k], 1e-9)
            out[i, t] = med[k] * (1 - w) + med[k + 1] * w
    return out


def _power(x):
    """Power at each pitch and time [pitch, column], averaged over two windows half a hop apart."""
    columns, longest = int(len(x) / RATE / HOP), round(max(seconds for *_, seconds in WINDOWS) * RATE)
    power = np.empty((PITCHES, columns), np.float32)
    x = np.pad(x, (longest // 2, longest + int(RATE * HOP)))
    size, hop = 8192, int(RATE * HOP / 2)

    def part(job):
        (low, high, seconds), first = job
        rows, c = np.flatnonzero((low <= FREQUENCY) & (high > FREQUENCY)), np.arange(first, min(columns, first + 256))
        n = round(seconds * RATE)
        frames = np.lib.stride_tricks.sliding_window_view(x[longest // 2 - n // 2:], n)
        frames = frames[(c[:, None] * 2 + np.arange(2)).ravel() * hop + hop // 2]
        f = np.fft.rfft(frames * signal.windows.hann(n, sym=False).astype(np.float32), size, axis=1)
        p = (f.real ** 2 + f.imag ** 2).astype(np.float32)
        at = FREQUENCY[rows] * size / RATE
        k = np.floor(at).astype(int)
        w = (at - k)[None, :].astype(np.float32)
        p = p[:, k] * (1 - w) + p[:, k + 1] * w
        power[np.ix_(rows, c)] = p.reshape(len(c), 2, -1).mean(1).T

    with ThreadPoolExecutor(nb.get_num_threads()) as ex:
        list(ex.map(part, product(WINDOWS, range(0, columns, 256))))
    return power


def picture(x):
    """The picture [column, pitch]: 0 is background, 1 is one standard deviation of a single cell."""
    db = 10 * np.log10(_power(x) + 1e-20)
    db -= _running_median(db, int(STEADY / 2 / HOP), 4)
    db -= _running_median(np.ascontiguousarray(db.T), int(AROUND / BIN), 8).T
    p = np.minimum(10 ** (db / 10) * math.log(2), LOUDEST)
    p -= p.mean(1, keepdims=True)
    p /= p.std(1, keepdims=True) + 1e-9
    return np.ascontiguousarray(p.T.astype(np.float32))
