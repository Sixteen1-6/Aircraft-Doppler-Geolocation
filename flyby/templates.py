"""Where does the sound fall like that of a passing plane? Straight fly-bys as templates.

A plane that passes at speed v and closest distance d draws one curve, whatever its engine: its pitch and the number of
the harmonic only shift the curve up or down on the logarithmic scale. So a few hundred templates (speed x distance)
serve every plane. Each is laid on the picture at every time and pitch, and what lies on it is added up.

The same search is run a second time with every template reversed in time. A pass never makes the pitch rise, so rising
finds are false by construction: they show, in this very recording, how good a find luck and clutter can make.
"""
import math
from itertools import pairwise

import numpy as np
from numba import njit, prange

from .listen import FREQUENCY, HIGH, HOP, LOW, PITCHES, WINDOWS
from .units import BIN, SOUND

SPEEDS = np.geomspace(30, 150, 16)                     # m/s
FALLS = np.geomspace(0.15, 20, 34)                     # m/s per s, speed^2 / distance: how fast it slows
NEAREST, FARTHEST = 150.0, 8000.0                      # m
KEEP_SPEED, KEEP_DISTANCE = (20.0, 190.0), (80.0, 12_000.0)     # a find outside these is no plane
REACH_U, REACH_T = 2.0, 120.0  # a template covers |v t / d| <= 2, where 96 % of what can be heard lies, at most 120 s
SHORTEST = 8.0                 # and at least 8 s each side
NOTE = (38.0, 330.0)           # Hz, lowest harmonics tried
HARMONICS = 12
COST = 2.0                     # a harmonic counts from two standard deviations on (nats)
PIECES = 5                     # a curve is cut into five equal pieces and scores the smaller of its sum and five times
                               # its median piece: a steady tone that only crosses it earns nothing
SCALES = ((1, 3.4, 99.0), (2, 1.7, 3.4), (4, 0.0, 1.7))         # columns added up, for falls from .. to: a slow curve
                               # stays within a row for longer. Each scale has its own level of luck
APART = 8.0                    # s, two finds closer than this are one
TAIL = 20                      # rising finds that set the level of luck
CHUNKS = 8


def curve(t, v, d):
    """Pitch over the plane's own pitch, t seconds after the closest point is heard, on a straight pass."""
    t = np.asarray(t, float) + d / SOUND
    s = (SOUND ** 2 * t - np.sqrt(SOUND ** 2 * v * v * t * t + d * d * (SOUND ** 2 - v * v))) / (SOUND ** 2 - v * v)
    return 1 / (1 + v * v * s / (SOUND * (t - s)) / SOUND)


def _bank(scale):
    """The templates of one scale: (speed, fall, distance), shift in rows and weight per column, and the pieces."""
    merge, low, high = scale
    hop = HOP * merge
    shape = np.array([(v, k, v * v / k) for v in SPEEDS for k in FALLS
                      if NEAREST <= v * v / k <= FARTHEST and low <= k < high])
    t = np.arange(-int(REACH_T / hop), int(REACH_T / hop) + 1) * hop
    shift = np.zeros((len(shape), len(t)), np.int32)
    weight = np.zeros((len(shape), len(t)), np.float32)
    cuts = np.zeros((len(shape), PIECES + 1), np.int32)
    for i, (v, _, d) in enumerate(shape):
        u = v * t / d
        weight[i] = np.where((np.abs(u) <= REACH_U) | (np.abs(t) <= SHORTEST), 1 / (1 + u * u), 0)
        shift[i] = np.round(np.log(curve(t, v, d)) / BIN)
        energy = np.cumsum(weight[i].astype(float) ** 2)
        cuts[i, 0] = np.flatnonzero(weight[i])[0]
        cuts[i, 1:] = np.searchsorted(energy, energy[-1] * np.arange(1, PIECES + 1) / PIECES - 1e-9) + 1
    return shape, shift, weight, cuts


@njit(parallel=True, fastmath=True, cache=True)
def _lay(padded, pad_t, pad_f, columns, shift, weight, cuts, rising, harmonic, notes, t_from, t_to, every, noise,
         known):
    """The best score over all templates at every column, and which template and lowest harmonic made it.

    What a template collects in each row is divided by its own noise: the median over time of what it collects there,
    smoothed over rows. A note's score adds z^2/2 - COST over its harmonics where that is positive."""
    half = shift.shape[1] // 2
    best = np.zeros((CHUNKS, columns), np.float32)
    made = np.zeros((CHUNKS, columns, 2), np.int32)
    order = np.arange(len(shift))
    for q in prange(CHUNKS):
        got = np.empty((columns, PIECES, PITCHES), np.float32)
        e, note = np.empty(PITCHES, np.float32), np.empty(notes, np.float32)
        for a in order[q::CHUNKS]:
            n = 0
            seen = np.empty((PITCHES, columns // every + 1), np.float32)
            for t in range(columns):
                if (t < t_from or t >= t_to) and (known or t % every):
                    continue
                got[t] = 0
                for g in range(PIECES):
                    row = got[t, g]
                    for i in range(cuts[a, g], cuts[a, g + 1]):
                        w, at = weight[a, i], pad_f + shift[a, i]
                        cells = padded[t + pad_t + (half - i if rising else i - half)][at:at + PITCHES]
                        for b in range(PITCHES):
                            row[b] += w * cells[b]
                if t % every == 0 and not known:
                    for b in range(PITCHES):
                        seen[b, n] = abs(got[t, 0, b] + got[t, 1, b] + got[t, 2, b] + got[t, 3, b] + got[t, 4, b])
                    n += 1
            one_over = noise[a]
            if not known:
                total = np.zeros(PITCHES + 1)
                for b in range(PITCHES):
                    total[b + 1] = total[b] + np.median(seen[b, :n])
                for b in range(PITCHES):
                    lo, hi = max(0, b - 10), min(PITCHES, b + 11)
                    one_over[b] = 1 / (1.4826 * (total[hi] - total[lo]) / (hi - lo) + 1e-9)
            for t in range(max(0, t_from), min(columns, t_to)):
                c0, c1, c2, c3, c4 = got[t, 0], got[t, 1], got[t, 2], got[t, 3], got[t, 4]
                for b in range(PITCHES):
                    lo1, hi1 = min(c0[b], c1[b]), max(c0[b], c1[b])
                    lo2, hi2 = min(c2[b], c3[b]), max(c2[b], c3[b])
                    x, y = max(lo1, lo2), min(hi1, hi2)
                    median = max(min(x, y), min(max(x, y), c4[b]))
                    z = min(PIECES * median, lo1 + hi1 + lo2 + hi2 + c4[b]) * one_over[b]
                    e[b] = max(0.5 * z * z - COST, 0.0) if z > 0 else 0.0
                note[:] = 0
                for o in harmonic:
                    for b in range(min(notes, PITCHES - o)):
                        note[b] += e[b + o]
                top = 0
                for b in range(1, notes):
                    if note[b] > note[top]:
                        top = b
                if note[top] > best[q, t]:
                    best[q, t], made[q, t, 0], made[q, t, 1] = note[top], a, top
    score, which = np.zeros(columns, np.float32), np.zeros((columns, 2), np.int32)
    for t in range(columns):
        q = np.argmax(best[:, t])
        score[t], which[t] = best[q, t], made[q, t]
    return score, which


@njit(parallel=True, fastmath=True, cache=True)
def _fits(cells, pad, shift, weight, base, notes):
    """How well each curve fits, for each shift in pitch: sum of z^2/2 over the harmonics whose rows start at base."""
    out = np.empty((len(shift), notes), np.float32)
    for j in prange(len(shift)):
        total = np.zeros(notes, np.float32)
        for h in range(len(base)):
            got = np.zeros(notes, np.float32)
            for i in range(len(weight)):
                at = pad + base[h] + shift[j, i]
                row = cells[i, at:at + notes]
                for q in range(notes):
                    got[q] += weight[i] * row[q]
            for q in range(notes):
                if got[q] > 0:
                    total[q] += 0.5 * got[q] * got[q]
        out[j] = total
    return out


def collect(picture, columns, shift, weight):
    """What lies on a curve, for the curve starting at every row: the weighted sum over its columns."""
    out = np.zeros(PITCHES)
    for c, s, w in zip(columns, shift, weight):
        a, b = max(0, -s), min(PITCHES, PITCHES - s)
        out[a:b] += w * picture[c, a + s:b + s]
    return out


def spread(x):
    """Standard deviation from the median size, which loud things barely move."""
    return 1.4826 * float(np.median(np.abs(x))) + 1e-9


def peaks(score, hop, apart=APART):
    """Columns of the highest scores, strongest first, at least `apart` seconds from each other."""
    y, out, r = score.copy(), [], int(apart / hop)
    while True:
        i = int(np.argmax(y))
        if y[i] <= 0:
            return out
        out.append(i)
        y[max(0, i - r):i + r + 1] = 0


def luck(scores):
    """False finds expected in this recording at a given score or higher, from an exponential through the best rising
    ones."""
    s = np.sort(np.asarray(scores, float))[::-1]
    n = min(TAIL, max(2, len(s) - 1))
    low = float(s[n]) if len(s) > n else 0.0
    scale = float(np.mean(s[:n] - low)) + 1e-6
    return lambda x: float(n * np.exp(-(x - low) / scale))


class Search:
    """The templates over one picture, all of it or only a stretch. The picture is changed as finds are blanked."""

    def __init__(self, picture):
        self.picture = picture
        self.banks = [_bank(s) for s in SCALES]
        self.noise = {}
        self.harmonic = np.round(np.log(np.arange(1, HARMONICS + 1)) / BIN).astype(np.int32)
        self.notes = int(np.searchsorted(FREQUENCY, NOTE[1]))
        self.merge()

    def merge(self):
        """The picture at each scale, with a margin all around. To be called after the picture has changed."""
        self.padded = []
        for (m, *_), (_, shift, *_) in zip(SCALES, self.banks):
            n = len(self.picture) // m
            p = self.picture[:n * m].reshape(n, m, -1).sum(1) / np.sqrt(m) if m > 1 else self.picture
            t, f = shift.shape[1] // 2, int(np.abs(shift).max()) + 1
            self.padded.append((np.pad(p, ((t, t), (f, f))).astype(np.float32), t, f, n))

    def run(self, scale, rising, t_from=0.0, t_to=1e9):
        """Best score per column between two times, and the (template, row of the lowest harmonic) that made it."""
        padded, pad_t, pad_f, n = self.padded[scale]
        _, shift, weight, cuts = self.banks[scale]
        hop = HOP * SCALES[scale][0]
        known = (scale, rising) in self.noise
        noise = self.noise.setdefault((scale, rising), np.empty((len(shift), PITCHES), np.float32))
        return _lay(padded, pad_t, pad_f, n, shift, weight, cuts, rising, self.harmonic, self.notes,
                    int(max(t_from, 0) / hop), int(min(n, math.ceil(t_to / hop))), int(8 / hop), noise, known)

    def find(self, scale, which, column, rising, score):
        """A find as a dict: when it is closest (t, as heard), speed v, fall k, distance d, lowest harmonic."""
        v, k, d = self.banks[scale][0][which[0]]
        return dict(t=(column + 0.5) * HOP * SCALES[scale][0], v=v, k=k, d=d, note=float(FREQUENCY[which[1]]),
                    sign=-1 if rising else 1, scale=scale, score=float(score))

    def _columns(self, find, reach):
        """Columns within `reach` seconds of the find, and the time in each (backwards for a rising one)."""
        t = find["sign"] * ((np.arange(len(self.picture)) + 0.5) * HOP - find["t"])
        c = np.flatnonzero(np.abs(t) <= reach)
        return c, t[c]

    def score(self, find, noise=None):
        """A find's score on the picture as it is now, and its noise (pass that in to compare before and after)."""
        c, t = self._columns(find, REACH_T)
        u = find["v"] * t / find["d"]
        keep = (np.abs(u) <= REACH_U) | (np.abs(t) <= SHORTEST)
        c, t, w = c[keep], t[keep], 1 / (1 + u[keep] ** 2)
        shift = np.round(np.log(curve(t, find["v"], find["d"])) / BIN).astype(int)
        energy = np.cumsum(w ** 2)
        cut = np.r_[0, np.searchsorted(energy, energy[-1] * np.arange(1, PIECES) / PIECES) + 1, len(w)]
        got = np.stack([collect(self.picture, c[a:b], shift[a:b], w[a:b]) for a, b in pairwise(cut)])
        noise = noise or spread(got.sum(0))
        z = np.minimum(PIECES * np.median(got, 0), got.sum(0)) / noise
        row = np.round(np.log(np.arange(1, HARMONICS + 1) * find["note"] / LOW) / BIN).astype(int)
        z = np.maximum(z[row[(row >= 0) & (row < PITCHES)]], 0)
        return float(np.maximum(z * z / 2 - COST, 0).sum()), noise

    def blank(self, find):
        """Take a find out of the picture: its harmonics, and every row that stands out along the same curve."""
        c, t = self._columns(find, max(10 * find["d"] / find["v"], 30.0))
        u = find["v"] * t / find["d"]
        w = np.where(((np.abs(u) <= REACH_U) | (np.abs(t) <= SHORTEST)) & (np.abs(t) <= REACH_T), 1 / (1 + u * u), 0)
        shift = np.round(np.log(curve(t, find["v"], find["d"])) / BIN).astype(int)
        along = collect(self.picture, c[w > 0], shift[w > 0], w[w > 0])
        rows = np.flatnonzero((along > 3 * spread(along))
                              | near_harmonics(np.arange(1, int(HIGH / find["note"]) + 1) * find["note"]))
        for i, s in zip(c, shift):
            r = rows + s
            self.picture[i, r[(r >= 0) & (r < PITCHES)]] = 0


def near_harmonics(frequencies):
    """Rows that hold part of these pitches: each is as wide as the window blurs it."""
    seconds = np.select([high > FREQUENCY for _, high, _ in WINDOWS], [s for *_, s in WINDOWS], WINDOWS[-1][2])
    out = np.zeros(PITCHES, bool)
    for f in frequencies:
        row = min(PITCHES - 1, int(np.log(max(f, LOW) / LOW) / BIN))
        out |= np.abs(FREQUENCY - f) <= f * 0.005 + 2 / seconds[row]
    return out


def climb(picture, find, rounds=5):
    """From a template to the best straight pass near by: small steps in time, fall and speed as long as they help.
    Adds the find's harmonics, as (frequency, strength in standard deviations)."""
    for _ in range(rounds):
        k, v = find["k"], find["v"]
        t = find["t"] + np.arange(-4, 5) * 0.5 * max(1.0, 1.7 / k)
        better = _best_near(picture, find, t, k * np.exp(np.arange(-6, 7) * 0.05), v * np.exp(np.arange(-5, 6) * 0.05))
        better["v"] = min(max(better["v"], 25.0), 190.0)
        still = (abs(better["t"] - find["t"]) < 1e-6 and abs(np.log(better["k"] / k)) < 0.025
                 and abs(np.log(better["v"] / v)) < 0.025)
        find = dict(better, d=better["v"] ** 2 / better["k"])
        if still:
            break
    return find


def _best_near(picture, find, times, falls, speeds, fine=2, reach=0.03):
    """The best of a grid of straight passes, on the harmonics that the find lights up, pitch free within 3 %."""
    merge = next(m for m, low, _ in SCALES if find["k"] >= low)
    t = (np.arange(len(picture) // merge) + 0.5) * HOP * merge - find["t"]
    c = np.flatnonzero(np.abs(t) <= min(max(3 * find["d"] / find["v"], 12.0), 180.0))
    if len(c) == 0:
        return dict(find, lines=[(find["note"], 0.0)])
    t = find["sign"] * t[c]
    cells = picture[c[0] * merge:(c[-1] + 1) * merge].reshape(len(c), merge, PITCHES).sum(1)
    w = (1 / (1 + (find["v"] * t / find["d"]) ** 2)).astype(np.float32)
    along = collect(cells, np.arange(len(c)), np.round(np.log(curve(t, find["v"], find["d"])) / BIN).astype(int), w)
    noise = spread(along)
    n = np.arange(1, int(HIGH / find["note"]) + 1)
    row = np.clip(np.round(np.log(n * find["note"] / LOW) / BIN).astype(int), 0, PITCHES - 1)
    z = np.array([along[max(0, r - 2):r + 3].max() for r in row]) / noise
    order = np.argsort(-z)
    use = [i for i in order if z[i] >= max(3.0, 0.25 * z[order[0]])][:8] or [order[0]]
    x = np.arange(PITCHES * fine - fine + 1) / fine              # half rows: the pitch between two rows
    r0 = np.minimum(x.astype(int), PITCHES - 2)
    cells = (cells[:, r0] * (1 - (x - r0)) + cells[:, r0 + 1] * (x - r0)) / noise
    tt, kk, vv = (g.ravel() for g in np.meshgrid(times, falls, speeds, indexing="ij"))
    shift = np.round(np.log(curve(t[None] + find["sign"] * (find["t"] - tt[:, None]), vv[:, None],
                                  (vv * vv / kk)[:, None])) / BIN * fine).astype(np.int32)
    half = int(reach / BIN * fine)
    base = np.round(np.log(n[use] * find["note"] / LOW) / BIN * fine).astype(np.int32) - half
    pad = int(np.abs(shift).max()) + 2 * half + 2 + int(max(0, -base.min()))
    more = int(max(0, base.max() + 2 * half + 1 - cells.shape[1]))
    fit = _fits(np.pad(cells, ((0, 0), (pad, pad + more))).astype(np.float32), pad, shift, w, base, 2 * half + 1)
    j, q = np.unravel_index(int(np.argmax(fit)), fit.shape)
    return dict(find, t=float(tt[j]), k=float(kk[j]), v=float(vv[j]),
                note=float(find["note"] * np.exp((q - half) / fine * BIN)),
                lines=[(float(n[i] * find["note"]), float(z[i])) for i in use])
