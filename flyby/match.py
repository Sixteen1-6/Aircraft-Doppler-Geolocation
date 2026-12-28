"""How well does a plane's curve fit a line, and how often does luck fit as well?

For a place and a start time, a plane's path says at which pitch it should have been heard, second by second, up to the
engine's own note. The part of the line that lies on this curve is their *share*: 1 is a perfect fit. How close counts
as "on the curve" depends on how steady the engine and the wind were, which nobody knows, so four tolerances are tried
and averaged.

What a share is worth is measured, not assumed. In every run, some thousand planes picked at random from the same day
are laid on every line at many moments: how often do they reach that share? The worth of a match is

    ln( how often the right plane has this share  /  how often a random plane has it ).

So a line that any plane fits (short, flat, or like the curves of many planes) is worth little, and one that hardly any
plane fits is worth a lot, without a rule for each case.
"""
import math
from collections import namedtuple

import numba as nb
import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.stats import beta

from . import engines, notes
from .ground import ear_height
from .lines import SHIFTS, SIDE
from .units import BIN, SOUND, cos_lat

Sky = namedtuple("Sky", "flight t y x h vy vx vz order cell_start cell_t ground kind aircraft")
Heard = namedtuple("Heard", "level strength first last total middle t spacing")
Notes = namedtuple("Notes", "classes exact quick mean share")              # see note_tables()

# Tolerance of a fit: in pitch, times PITCH_ERROR + SHIFT_ERROR per row of shift; and in time, s. The first two are for
# the search, the other four judge: from an engine as steady as a clock to one that hunts, or gusty wind.
PITCH_ERROR, SHIFT_ERROR = 0.7, 0.03                   # rows of half a percent
TOLERANCES = np.array([(3.0, 4.0), (2.0, 2.0), (0.5, 0.5), (1.0, 0.8), (2.0, 0.8), (4.0, 0.8)])
JUDGE = (2, 3, 4, 5)
# Shares that the right planes have at each tolerance: beta distributions, set by hand between two fits, to 64 and to 68
# pairs at known places (build clips)
RIGHT = ((6.0, 0.7), (5.5, 0.9), (5.5, 3.3), (5.5, 1.9), (5.5, 1.1), (5.0, 0.6))
UNSEEN = 0.35                  # what a part of the line counts for where the plane's track has no data
# Who is heard: ln(odds) that a passing plane is one of the lines, from 119 passes at known places (build clips).
# At the closest point: constant, ln(distance / 3 km), ln(sine of the elevation / 0.2), ln(speed / 55 m/s)
ODDS = (-0.2, -3.0, 2.4, 3.0)
ODDS_RANGE = (-6.0, 3.5)
FARTHEST = 8000.0              # m: planes that never come closer are not heard
LEVELS = 40                    # steps of share in the tables
RAREST = 0.002                 # s of start time per plane (some 50 planes in 100,000): rarer shares are extrapolated
PLANES = 100_000               # random planes that show what luck does. With 20,000 luck hung on which ones were drawn
FITS = 0.7                     # share at the widest tolerance from which a random plane tells where luck puts its pitch
BLUR = 3.0                     # rows: how smoothly that is spread
ROUGH = 4                      # rows: how far off the plane's own pitch may be in the first pass over the country


def stretches(length):
    """When there was sound: [[from, to], ...] in s since the start of the recording. length: that of a recording in one
    piece, or these stretches themselves, if it has holes."""
    return np.array([(0.0, length)] if np.ndim(length) == 0 else length, float)


def as_arrays(lines):
    """The heard lines as one Heard: arrays [line] or [line, second]."""
    strength = np.stack([x.strength for x in lines])
    on = [np.flatnonzero(s) for s in strength]
    return Heard(np.stack([x.level for x in lines]), strength, np.array([s[0] for s in on]),
                 np.array([s[-1] for s in on]), strength.sum(1), np.array([x.middle for x in lines]),
                 np.array([x.t for x in lines]),
                 np.array([math.log(x.spacing) if x.spacing > 0 else 0.0 for x in lines]))


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def curve(sky, i, y, x, ear, t_from, t_to, pitch, when):
    """What the flight of sample i sounds like at the place (y, x), ear metres high, between two times. pitch: rows from
    the engine's own note; when: the time it is heard. Returns the number of points, and at the closest one: distance,
    pitch, height above the ear, speed; the flight's first sample used, and the step between samples."""
    n, flight, cl = len(sky.t), sky.flight[i], cos_lat(y)
    a = i
    while a > 0 and sky.flight[a - 1] == flight and sky.t[a] > t_from - 25:
        a -= 1
    while a < n - 1 and sky.flight[a + 1] == flight and sky.t[a] < t_from - 25:
        a += 1
    step = 1 if t_to - t_from < 4 * (len(pitch) - 10) else 2
    m, k = 0, a
    while k < n and sky.flight[k] == flight and sky.t[k] < t_to + 2 and m < len(pitch):
        m += 1
        k += step
    for u in range(m):
        k = a + u * step
        dx, dy, dz = (sky.x[k] - x) * cl, sky.y[k] - y, sky.h[k] - ear
        far = math.sqrt(dx * dx + dy * dy + dz * dz)
        r = (dx * sky.vx[k] + dy * sky.vy[k] + dz * sky.vz[k]) / far / SOUND
        w = r / (2 + r)                                # ln(1 + r) as a series: runs in vector registers
        q = w * w
        pitch[u] = -2 * w * (1 + q * (1 / 3 + q * (1 / 5 + q * (1 / 7 + q * (1 / 9 + q * (1 / 11 + q / 13)))))) / BIN
        when[u] = far
    near, c = 1e12, 0
    for u in range(m):
        if when[u] < near:
            near, c = when[u], u
    for u in range(m):
        when[u] = sky.t[a + u * step] + when[u] / SOUND
    k = a + c * step
    return m, near, pitch[c], sky.h[k] - ear, math.hypot(sky.vx[k], sky.vy[k]), a, step


@nb.njit(cache=True, nogil=True, error_model="numpy")
def stands_for(when, u, m):
    """Seconds of the recording that point u of a curve stands for. They differ: what a plane does while it comes
    closer is heard in quick motion, and what it does while it leaves in slow motion."""
    return 0.5 * (when[min(u + 1, m - 1)] - when[max(u - 1, 0)])


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def lay(heard, j, pitch, when, m, closest, begin, on, count):
    """Lays a curve on line j. begin: the time of the line's second 0. on[.., point]: line minus curve, slope of the
    line squared, tolerance squared, strength (of all the seconds that the point stands for). Returns points, strength
    covered, and the likeliest note (rows)."""
    k, covered, low, high = 0, 0.0, 1000, 0
    count[:] = 0
    level, strength = heard.level[j], heard.strength[j]
    for u in range(m):
        s = when[u] - begin
        a = int(math.floor(s))
        if a < heard.first[j] or a + 1 > heard.last[j] or strength[a] <= 0:
            continue
        slope = min(8.0, abs(level[a + 1] - level[a]))
        off = level[a] + (s - a) * (level[a + 1] - level[a]) - pitch[u]
        heavy = strength[a] * stands_for(when, u, m)
        on[0, k], on[1, k] = off, slope * slope
        on[2, k], on[3, k] = (PITCH_ERROR + SHIFT_ERROR * abs(pitch[u] - closest)) ** 2, heavy
        covered += heavy
        k += 1
        b = int(math.floor(off + 0.5)) + 210
        if 14 <= b < 406:
            count[b] += heavy
            low, high = min(low, b), max(high, b)
    if high < low:
        return 0, 0.0, 0.0
    best, b0, b1, s = -1.0, low, low, 0.0              # the seven rows that hold the most
    for b in range(low - 3, high + 4):
        s += count[b + 3] - count[b - 4]
        if s > best * 1.0001:
            best, b0, b1 = s, b, b
        elif s >= best * 0.9999 and b == b1 + 1:
            b1 = b
    return k, covered, 0.5 * (b0 + b1) - 210


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def share(on, k, covered, note, scale, pitch_tolerance, time_tolerance):
    """The part of the line that lies on the curve, and the engine's note (rows) that makes it largest. scale: one over
    the line's strength."""
    if k <= 0:
        return 0.0, 0.0
    off, slope, error, strength = on[0], on[1], on[2], on[3]
    p2, t2, got = pitch_tolerance ** 2, time_tolerance ** 2, 0.0
    for turn in range(4):                              # from three times the tolerance down to once
        c = (0.5 / 9 if turn == 0 else 0.5 / 2.89 if turn == 1 else 0.5) / 1024
        weight, pull, got = 0.0, 0.0, 0.0
        for u in range(k):
            e = off[u] - note
            v = 1 / (p2 * error[u] + t2 * slope[u])
            w = max(0.0, 1 - c * e * e * v)            # exp(-e^2 v / 2) as (1 - z/1024)^1024
            w *= w; w *= w; w *= w; w *= w; w *= w     # noqa: E702
            w *= w; w *= w; w *= w; w *= w; w *= w     # noqa: E702
            w *= strength[u]
            got += w
            weight += w * v
            pull += w * v * e
        if turn < 3 and weight > 0:
            note += pull / weight
    return min(1.0, got * scale + UNSEEN * max(0.0, 1 - covered * scale)), note


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def odds(distance, height, speed):
    """ln(odds) that a plane passing like this is heard as a line."""
    d = math.log(distance)
    elevation = max(-2.3, math.log(max(height, 1.0)) - d - math.log(0.2))
    e = ODDS[0] + ODDS[1] * (d - math.log(3000.0)) + ODDS[2] * elevation + ODDS[3] * math.log(max(speed, 20.0) / 55)
    return min(ODDS_RANGE[1], max(ODDS_RANGE[0], e))


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def silence(chance, kept):
    """What it costs, in ln, that a passing plane is none of the lines. chance: ln(odds) that it is heard. kept: which
    part of all lines is compared: when there are more than MOST, the plane may be one of the others."""
    heard = math.exp(chance)
    return math.log1p(heard) - math.log1p((1 - kept) * heard)


# ------------------------------------------------------------------------------------------------------ what luck does
OFFSETS = np.r_[-90:-12:6.0, -12:12:1.5, 12:91:6.0]    # s: moments at which a random plane is laid on a line
CHUNKS = 32


@nb.njit(cache=True, parallel=True, error_model="numpy")
def _random_planes(sky, heard, sample, side, offsets, tolerances):
    """Planes at random against every line. Returns seconds[tolerance, line, share]: how long, per pass, a plane has
    such a share, over all moments; planes likely to be heard, which pass more places per hour, count more. And
    pitches[line, row]: how long those that fit (FITS) have their own pitch there."""
    lines, width = len(heard.t), 200
    seconds = np.zeros((CHUNKS, len(tolerances), lines, LEVELS))
    pitches = np.zeros((CHUNKS, lines, 2 * SHIFTS + 1))
    total = np.zeros(CHUNKS)
    for c in nb.prange(CHUNKS):
        pitch, when, on, count = np.empty(width), np.empty(width), np.empty((4, width)), np.empty(420)
        for i, off in zip(sample[c::CHUNKS], side[c::CHUNKS]):
            v = math.hypot(sky.vx[i], sky.vy[i])
            y = sky.y[i] - off * sky.vx[i] / v         # a place to the side of the plane
            x = sky.x[i] + off * sky.vy[i] / v / cos_lat(y)
            ear = ear_height(y, x, sky.ground)
            m, near, closest, height, _, _, _ = curve(sky, i, y, x, ear, sky.t[i] - 330, sky.t[i] + 330, pitch, when)
            if m < 10 or near > 1.05 * math.hypot(off, sky.h[i] - ear):          # the plane came closer at another time
                continue
            chance = odds(near, height, v)
            if chance < -2.5:
                continue
            w = v / (1 + math.exp(-chance))
            total[c] += w
            steepest, middle = -1.0, when[0]
            for u in range(2, m - 2):
                fall = (pitch[u - 2] - pitch[u + 2]) / (when[u + 2] - when[u - 2])
                if abs(when[u] - sky.t[i]) < 90 and fall > steepest:
                    steepest, middle = fall, when[u]
            for j in range(lines):
                for o in range(len(offsets) - 1):
                    begin = middle - (heard.t[j] - heard.middle[j] + SIDE) + 0.5 * (offsets[o] + offsets[o + 1])
                    k, covered, note = lay(heard, j, pitch, when, m, closest, begin, on, count)
                    for q in range(len(tolerances)):
                        s, own = share(on, k, covered, note, 1 / heard.total[j], tolerances[q, 0], tolerances[q, 1])
                        if q == 0 and s >= FITS and 0 <= own <= 2 * SHIFTS:
                            pitches[c, j, int(own + 0.5)] += w * (offsets[o + 1] - offsets[o])
                        lost = q == 0 and s < 0.35     # a finer tolerance can't do better than the coarsest
                        for z in range(q, len(tolerances) if lost else q + 1):
                            seconds[c, z, j, min(LEVELS - 1, int(s * LEVELS))] += w * (offsets[o + 1] - offsets[o])
                        if lost:
                            break
    return seconds.sum(0) / total.sum(), pitches.sum(0) / total.sum()


def luck(day, sky, heard, planes=PLANES, reach=7000.0, seed=1):
    """How long a random plane fits each line, per pass and share: seconds[tolerance, line, share]; and per row in which
    its own pitch would lie then: [line, row]."""
    rng = np.random.default_rng(seed)
    i = rng.integers(0, len(day.t), int(planes * 1.7))
    i = i[(day.above[i] > 60) & (day.above[i] < 7000) & (np.hypot(day.vx[i], day.vy[i]) > 15)][:planes]
    return _random_planes(sky, heard, i, rng.uniform(-reach, reach, len(i)), OFFSETS, TOLERANCES)


def from_near(rank):
    """Chance that the line of this rank (0 is the strongest) comes from a plane near by that is in the flight data; the
    others are far planes, planes without a transponder, and things that aren't planes (build clips)."""
    return 0.04 + 0.79 / (1 + ((np.asarray(rank) + 1) / 4.2) ** 4)


def worth(seconds, length, kept=1.0):
    """What a share is worth, ln(right plane / random plane): table[tolerance, line, share]. length: the recording's;
    kept: see silence()."""
    near = from_near(np.arange(seconds.shape[1]))
    which = kept * near / near.sum()                   # chance that a heard plane is this line and not another
    edges = np.arange(LEVELS + 1) / LEVELS
    out = np.zeros(seconds.shape)
    for q in range(seconds.shape[0]):
        right = np.maximum(np.diff(beta.cdf(edges, *RIGHT[q])), 1e-3)
        for j in range(seconds.shape[1]):
            by_luck = _smooth(seconds[q, j]) * which[j] ** -1 / length      # chance that a random pass has this share
            out[q, j] = np.log(right / by_luck) - np.log(1 - near[j])       # and that the line is no plane near by
    # a better fit never counts for less: too few of the known pairs fit nearly perfectly to say how rare that is
    return np.clip(np.maximum.accumulate(out, axis=2), -6, 16)


def _smooth(seconds):
    """Seconds per share as a smooth falling curve; beyond the rarest share seen it goes on falling at the same rate."""
    at_least = seconds[::-1].cumsum()[::-1]
    y = np.log(np.maximum(at_least, 1e-30))
    seen = np.flatnonzero(at_least >= RAREST)
    k = int(seen[-1]) if len(seen) else 0
    back = max(0, k - 6)
    rate = min(-0.05, (y[k] - y[back]) / max(1, k - back)) if k > back else -0.2
    n = np.arange(LEVELS)
    y = np.where(n <= k, y, y[k] + rate * (n - k))
    y = np.minimum.accumulate(np.convolve(np.pad(y, 1, mode="edge"), [0.25, 0.5, 0.25], "valid"))
    at_least = np.exp(np.append(y, -50.0))
    return np.maximum(at_least[:-1] - at_least[1:], 0.02 * at_least[:-1])


@nb.njit(cache=True, nogil=True, error_model="numpy")
def look_up(table, s):
    """A table's value at share s, straight lines between its steps."""
    z = min(LEVELS - 1.001, max(0.0, s * LEVELS - 0.5))
    k = int(z)
    return table[k] + (z - k) * (table[k + 1] - table[k])


@nb.njit(cache=True, nogil=True, error_model="numpy")
def note_worth(tables, kind, j, spacing, note):
    """What the notes of line j add to a match. tables: from note_tables(); kind: see numbered(); spacing: the line's
    (ln Hz); note: where the plane's own pitch lies (rows)."""
    if kind >= KINDS:
        return _at(tables.exact[j, kind - KINDS], note)
    c = _class(spacing, note)
    return tables.classes[kind, c] if c >= 0 else 0.0


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _class(spacing, note):
    """The class of a line's spacing (engines.EDGES), with the Doppler shift taken out; -1: none."""
    at, c = spacing + (note - SHIFTS) * BIN, -1
    for edge in EDGES:
        if at >= edge:
            c += 1
    return c if spacing > 0 and c < len(EDGES) - 1 else -1


@nb.njit(cache=True, nogil=True, error_model="numpy")
def note_worth_known(tables, kind, j, spacing, note, odds, keep):
    """Which type an aircraft is, is one fact, however often it passes. So this much of what the notes are worth for all
    lines of one aircraft is counted more than once: ln(their worth together, as odds, for the average plane of the day)
    where line j joins the others. odds: how likely each kind and type is by the others, tables.share without any;
    keep: line j is one of the others from now on."""
    if kind == engines.OTHER:                          # nothing is known about its notes
        return 0.0
    first, end = (1, KINDS) if kind < KINDS else (KINDS, len(odds))
    c = _class(spacing, note) if kind < KINDS else 0
    total = 0.0
    for t in range(first, end):
        mean = tables.mean[j, t - KINDS] if kind >= KINDS else math.exp(tables.classes[t, c]) if c >= 0 else 1.0
        total += odds[t] * mean
        if keep:
            odds[t] *= mean
    return math.log(total)


@nb.njit(cache=True, nogil=True, error_model="numpy")
def rough_note_worth(tables, kind, j, spacing, note):
    """The same for the first pass, which knows the plane's own pitch only within ROUGH rows: the best among these."""
    if kind >= KINDS:
        return _at(tables.quick[j, kind - KINDS], note)
    return note_worth(tables, kind, j, spacing, SHIFTS)


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _at(row, note):
    """A row of the exact or quick table at a pitch, straight lines between its steps."""
    z = min(len(row) - 1.001, max(0.0, note - SHIFTS + len(row) // 2))
    k = int(z)
    return row[k] + (z - k) * (row[k + 1] - row[k])


KINDS = len(engines.NAMES)
EDGES = tuple(float(v) for v in engines.EDGES)


def numbered(day, kinds):
    """For each flight the number of its type in notes.TYPES, after the KINDS; for the other types the kind of engine.
    kinds: that of each plane."""
    number = {t: KINDS + n for n, t in enumerate(notes.TYPES)}
    return np.array([number.get(str(t), k) for t, k in zip(day.type, kinds)], np.int16)[day.plane]


def note_tables(day, kinds, kind, lines, pitches, samples=200_000, seed=3):
    """What the notes of the lines are worth, for the planes that would be heard at a random place that day. classes:
    engines.worth(). exact: notes.worth() [line, type, row], from SHIFTS - notes.REACH to SHIFTS + notes.REACH, and one
    more at both ends for all that lies beyond. quick: the best within ROUGH rows. mean: what the notes of a line are
    worth on average, as odds, for a plane of each type at the pitches of luck, [line, type]. share: what part of the
    planes heard that day are of each kind of engine (the first KINDS, without the unknown ones) and of each type.
    kinds: the kind of engine of each plane; kind: see numbered(); pitches: from luck()."""
    rng = np.random.default_rng(seed)
    i = rng.integers(0, len(day.t), samples)
    v = np.hypot(day.vx[i], day.vy[i])
    keep = (day.above[i] > 60) & (day.above[i] < 7000) & (v > 15)
    i, v = i[keep], v[keep]
    height = day.above[i]
    far = np.hypot(rng.uniform(0, 7000, len(i)), height)
    chance = np.array([odds(a, b, c) for a, b, c in zip(far, height, v)])
    passes, flight = v / (1 + np.exp(-chance)), day.flight[i]          # a fast plane passes more places per hour
    common = np.bincount(kinds[day.plane[flight]], passes, KINDS)
    share = np.bincount(kind[flight], passes, KINDS + len(notes.TYPES))[KINDS:]
    near = slice(SHIFTS - notes.REACH, SHIFTS + notes.REACH + 1)
    luck = gaussian_filter1d(pitches + 1e-12, BLUR, axis=1)[:, near]
    luck /= luck.sum(1, keepdims=True)
    exact = notes.worth(notes.agree(lines), share, luck)
    mean = np.einsum("jtr,jr->jt", np.exp(exact), luck)
    exact = np.pad(exact, ((0, 0), (0, 0), (1, 1)), constant_values=math.log(notes.OTHERWISE))
    engine, of_type = _heard_that_day(day.above, day.vy, day.vx, day.flight, kinds[day.plane], kind, len(share))
    engine[engines.OTHER] = 0
    return Notes(engines.worth(common), exact, maximum_filter1d(exact, 2 * ROUGH + 1, axis=2), mean,
                 np.concatenate([engine / engine.sum(), of_type / max(1.0, of_type.sum())]))


@nb.njit(cache=True, nogil=True, parallel=True, error_model="numpy")
def _heard_that_day(above, vy, vx, flight, engine, kind, types):
    """How many planes are heard at a random place that day, by kind of engine and by type, from every sample of every
    flight and one more of each: a rare type that was missing here would be a new fact at every pass."""
    by_engine, by_type = np.zeros((CHUNKS, KINDS)), np.zeros((CHUNKS, types))
    for c in nb.prange(CHUNKS):
        for i in range(c * len(above) // CHUNKS, (c + 1) * len(above) // CHUNKS):
            v, height = math.hypot(vx[i], vy[i]), above[i]
            if v > 15 and 60 < height < 7000:
                far = 7000 * (i * 0.6180339887498949 % 1)               # evenly spread, as good as random
                heard = v / (1 + math.exp(-odds(math.hypot(far, height), height, v)))
                by_engine[c, engine[flight[i]]] += heard
                if kind[flight[i]] >= KINDS:
                    by_type[c, kind[flight[i]] - KINDS] += heard
    return by_engine.sum(0) + 1, by_type.sum(0) + 1
