"""Every plane of the day at every spot of the country: where do several curves fit at once?

Seen from a spot, each passing plane has a moment when its pitch falls fastest. If that is the steepest moment of a
heard line, the recording must have started at a certain time. Sixteen points of the plane's curve around that moment
are laid on all lines at once, and what they share says what the match is worth. Matches of different lines that agree
on spot and start add up; planes that passed meanwhile and were not heard count against it. The best sums are the
candidates that solve.py works out exactly.

The country is swept in bands of 20 rows of the 500 m grid, one band per core at a time.
"""
import math
import queue
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numba as nb
import numpy as np
from scipy.ndimage import uniform_filter1d

from . import match
from .ground import COLUMNS, ROWS, STEP
from .lines import LONG, MOST, SIDE
from .match import LEVELS, ODDS, ODDS_RANGE, PITCH_ERROR, SHIFT_ERROR, TOLERANCES, UNSEEN
from .units import BIN, EAR_GPS, SOUND, cos_lat

BAND = 20                      # rows
REACH = 7000.0                 # m: farther planes are left to solve.py
FAINT = -1.4                   # ln(odds): and so are planes that are heard less often than one time in five
POINTS = 16                    # of a curve: 8 before the closest sample, 7 after
SCALES = (1, 2, 4)             # samples between points: 4, 8 or 16 s, the slower the curve the more
FAST, MEDIUM = 3.0, 1.0        # m/s per s: falls faster than this use the first scale, the second
HALF = (4, 8, 16)              # s: the steepness of a line is measured over +- this long, per scale
STEEPNESS = 0.15               # ln: how far the steepness may be off, besides
OFF_CENTRE = 350.0             # m: the farthest a place is from the middle of its cell
SEEN = 0.45                    # shares below this are never worth anything
GOOD = 1.0                     # what a match must be worth to count here
AGREE = 14.0                   # s: starts of matches at one spot that are taken for one
QUIET = 300.0                  # s: planes that were not heard are counted in blocks of this length
UNHEARD = 0.5                  # a plane not heard counts half here, because solve.py may still find its line
ENOUGH, SHORT = 4.0, 7200.0    # sums below ENOUGH are dropped at once, unless less than SHORT s of starts are allowed
KEEP = 200_000                 # candidates handed on
ROOM_PAIRS, ROOM_TESTS, ROOM_VOTES, ROOM_SPOTS = 12_000_000, 24_000_000, 6_000_000, 400_000     # per core and band
assert BAND * COLUMNS < 1 << 18 and MOST <= 16 and ROOM_PAIRS < 1 << 24                         # see _company()


@dataclass
class Candidates:
    """Spots and starts worth a closer look, best first."""
    y: np.ndarray
    x: np.ndarray
    start: np.ndarray          # s since midnight UTC
    value: np.ndarray
    parts: list                # for each part of the country the positions of the best KEEP that lie in it


def _shapes(lines):
    """Each line around its steepest moment, at the three scales. [scale, second, line]: level from there, one over the
    squared tolerance (/ 8), strength per second; [scale, line]: ln of the steepness, when it is reached, and the level
    there."""
    level, close, strength = (np.zeros((3, LONG, MOST), np.float32) for _ in range(3))
    steep, when, there = np.full((3, MOST), 99, np.float32), *np.zeros((2, 3, MOST), np.float32)
    s = np.arange(LONG)
    for j, line in enumerate(lines):
        heard = np.flatnonzero(line.strength)
        smooth = uniform_filter1d(np.interp(s, heard, line.level[heard]), 3)
        slope = np.minimum(np.abs(np.gradient(smooth)), 8)
        allowed = (np.abs(s - SIDE + line.middle - line.near) <= 12) & (s >= heard[0]) & (s <= heard[-1])
        for q, h in enumerate(HALF):
            fall = np.full(LONG, -1.0)
            fall[h:-h] = (smooth[:-2 * h] - smooth[2 * h:]) / (2 * h)
            fall[~allowed] = -1
            i, between = int(np.argmax(fall)), 0.0
            if 0 < i < LONG - 1 and min(fall[i - 1], fall[i + 1]) > 0:
                bend = fall[i - 1] - 2 * fall[i] + fall[i + 1]
                between = float(np.clip(0.5 * (fall[i - 1] - fall[i + 1]) / bend, -0.5, 0.5)) if bend < 0 else 0.0
            steep[q, j] = np.log(max(fall[i], 0.03) * BIN * SOUND)
            when[q, j] = line.middle + i - SIDE + between
            k = s - SIDE + i                           # the line's second for each second from the steepest moment
            ok = (k >= 0) & (k < LONG)
            there[q, j] = np.interp(i + between, s, smooth)
            level[q, ok, j] = smooth[k[ok]] - np.interp(i + between, s, smooth)
            strength[q, ok, j] = line.strength[k[ok]] / line.strength.sum()
            pitch, time = TOLERANCES[0]
            error = (pitch * (PITCH_ERROR + SHIFT_ERROR * np.abs(level[q, ok, j]))) ** 2 + (time * slope[k[ok]]) ** 2
            close[q, ok, j] = 1 / error / 8
    return steep, when, there, level, close, strength


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def _meet(sky, flights, first, end, row0, row1, starts, length, kept, cosines, quiet, latest, pair_i, pair_cell,
          pair_far):
    """Lists every (sample, cell) where the plane is closest to the cell just then and may be heard there, with ln of
    the distance. Adds up per cell and block of time what it costs that these planes were not heard. Returns how many
    pairs there are, listed or not."""
    fall_off = ODDS[1] - ODDS[2]
    n = 0
    for f in flights:
        for i in range(first[f] + 1, end[f] - 1):
            t, y, up = sky.t[i], sky.y[i], sky.h[i]
            v2 = sky.vx[i] ** 2 + sky.vy[i] ** 2
            if t < starts[0] - 40 or t > starts[1] + length + 40 or v2 < 225:
                continue
            r_here = min(ROWS - 1, max(0, int(y / STEP + 0.5)))
            c_here = min(COLUMNS - 1, max(0, int(sky.x[i] * cosines[r_here] / STEP + 0.5)))
            z = up - sky.ground[r_here, c_here] - EAR_GPS
            if z > REACH or z < 28:
                continue
            # ln(odds) = base + fall_off ln(distance) + ODDS[2] ln(height above the ear): how far is it heard?
            base = (ODDS[0] - ODDS[1] * math.log(3000.0) - ODDS[2] * math.log(0.2)
                    + ODDS[3] * math.log(math.sqrt(max(v2, 400.0)) / 55))
            reach = min(REACH, math.exp((FAINT - base - ODDS[2] * math.log(z + 100)) / fall_off))
            if reach < 600 or y < row0 * STEP - reach or y > (row1 - 1) * STEP + reach:
                continue
            # the cells closer to this sample than to the ones before and after lie between two lines
            y1, y2 = sky.y[i + 1] - y, sky.y[i - 1] - y
            x1, x2 = sky.x[i + 1] - sky.x[i], sky.x[i - 1] - sky.x[i]
            g1 = 0.5 * (y1 * y1 + (z + sky.h[i + 1] - up) ** 2 - z * z)
            g2 = 0.5 * (y2 * y2 + (z + sky.h[i - 1] - up) ** 2 - z * z)
            block = min(len(quiet) - 1, max(0, int((t + 6) / QUIET)))
            for r in range(max(row0, math.ceil((y - reach) / STEP)), min(row1, math.floor((y + reach) / STEP) + 1)):
                cl, dy = cosines[r], r * STEP - y
                right = math.sqrt(max(0.0, reach * reach - dy * dy))
                left = -right
                for along, side in ((x1 * cl, g1 + 0.5 * (x1 * cl) ** 2 - dy * y1),
                                    (x2 * cl, g2 + 0.5 * (x2 * cl) ** 2 - dy * y2)):
                    if along > 1e-3:
                        right = min(right, side / along)
                    elif along < -1e-3:
                        left = max(left, side / along)
                    elif side < 0:
                        right = left - 1
                east = sky.x[i] * cl
                for c in range(max(0, math.ceil((east + left) / STEP)),
                               min(COLUMNS, math.floor((east + right) / STEP) + 1)):
                    dz, dx = up - sky.ground[r, c] - EAR_GPS, c * STEP - east
                    d2 = dx * dx + dy * dy + dz * dz
                    if dz < 30 or d2 > reach * reach:
                        continue
                    far = 0.5 * math.log(d2)
                    chance = min(ODDS_RANGE[1], base + fall_off * far + ODDS[2] * math.log(dz))
                    if chance < FAINT:
                        continue
                    cell = (r - row0) * COLUMNS + c
                    if n < len(pair_i):
                        pair_i[n], pair_cell[n], pair_far[n] = i, cell, far
                    n += 1
                    # a plane that circles is one pass: its best moment within 100 s counts
                    cost, before = int(20 * match.silence(chance, kept) + 0.5), latest[0, cell]
                    if before >= first[f] and t - sky.t[before] < 100:
                        if cost <= latest[1, cell]:
                            continue
                        b = min(len(quiet) - 1, max(0, int((sky.t[before] + 6) / QUIET)))
                        quiet[b, cell] = max(0, int(quiet[b, cell]) - latest[1, cell])
                    quiet[block, cell] = min(255, int(quiet[block, cell]) + cost)
                    latest[0, cell], latest[1, cell] = i, cost
    return n


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def _vote(sky, heard, pair_i, pair_cell, pair_far, pairs, row0, starts, cosines, shapes, table, least, notes, tests,
          pair_open, vote_cell, vote_t, vote_line, vote_i, vote_value):
    """Lays the curves of the listed pairs on all lines. Each match worth something is a vote: cell, start, line,
    sample, worth. Returns how many there are.

    With room in tests, it only looks which lines are as steep as each curve and at which start the two would meet, and
    lists that there for _company. Otherwise it lays each curve on the lines whose bit is set in pair_open.

    The loops over points and lines have fixed lengths, so that they run in vector registers."""
    steep, when, there, level, close, strength = shapes
    lines, samples, n, glance = len(heard.t), len(sky.t), 0, len(tests) > 0
    one, zero, quarter = np.float32(1), np.float32(0), np.float32(0.25)
    gentlest = steep[:, :lines].min() - 0.5
    track = np.empty((3, 7, POINTS), np.float32)       # per scale: x, y, h, vx, vy, vz, t around the sample
    begin, stop, ready = np.zeros(3, np.int64), np.zeros(3, np.int64), np.zeros(3, np.bool_)
    pitch, at, lasts = np.empty(POINTS, np.float32), np.empty(POINTS, np.float32), np.empty(POINTS, np.float32)
    second = np.empty(POINTS, np.int32)
    got, note, covered = np.empty(MOST, np.float32), np.empty(MOST, np.float32), np.empty(MOST, np.float32)
    start, open_ = np.empty(MOST, np.float32), np.empty(MOST, np.float32)
    early, late = np.float32(starts[0]), np.float32(starts[1])
    last = -1
    for p in range(pairs):
        if not glance and pair_open[p] & 0xFFFF == 0:
            continue
        i, cell, far = pair_i[p], pair_cell[p], math.exp(pair_far[p])
        if i != last:
            last, v2 = i, sky.vx[i] ** 2 + sky.vy[i] ** 2
            ready[:] = False
        q = 0 if v2 / far > FAST else 1 if v2 / far > MEDIUM else 2
        if not ready[q]:
            ready[q] = True
            a = b = 0
            while a > -8 and i + SCALES[q] * (a - 1) >= 0 and sky.flight[i + SCALES[q] * (a - 1)] == sky.flight[i]:
                a -= 1
            while b < 7 and i + SCALES[q] * (b + 1) < samples and sky.flight[i + SCALES[q] * (b + 1)] == sky.flight[i]:
                b += 1
            begin[q], stop[q] = a + 8, b + 9
            for u in range(POINTS):
                k = i + SCALES[q] * min(b, max(a, u - 8))
                track[q, 0, u], track[q, 1, u], track[q, 2, u] = sky.x[k] - sky.x[i], sky.y[k] - sky.y[i], sky.h[k]
                track[q, 3, u], track[q, 4, u], track[q, 5, u] = sky.vx[k], sky.vy[k], sky.vz[k]
                track[q, 6, u] = sky.t[k] - sky.t[i] if a <= u - 8 <= b else 1e5
        a, b = begin[q], stop[q]
        if b - a < 5:
            continue
        # the curve: pitch (rows) at the time it is heard (s from the sample)
        r, c = row0 + cell // COLUMNS, cell % COLUMNS
        ear = float(sky.ground[r, c]) + EAR_GPS
        cl, x0 = np.float32(cosines[r]), np.float32(sky.x[i] * cosines[r] - c * STEP)
        y0, h0 = np.float32(sky.y[i] - r * STEP), np.float32(ear)
        tx, ty, th, tvx, tvy, tvz, tt = (track[q, 0], track[q, 1], track[q, 2], track[q, 3], track[q, 4], track[q, 5],
                                         track[q, 6])
        for u in range(POINTS):
            dx, dy, dz = tx[u] * cl + x0, ty[u] + y0, th[u] - h0
            d = np.sqrt(dx * dx + dy * dy + dz * dz)
            v = (dx * tvx[u] + dy * tvy[u] + dz * tvz[u]) / d * np.float32(1 / SOUND)
            pitch[u] = -(v - v * v * np.float32(0.5) + v * v * v * np.float32(1 / 3)) * np.float32(1 / BIN)
            at[u] = tt[u] + d * np.float32(1 / SOUND)
        # its steepest moment, between the points
        steepest, m = np.float32(-1), -1
        for u in range(max(a + 1, 4), min(b - 1, 13)):
            v = (pitch[u - 1] - pitch[u + 1]) / (at[u + 1] - at[u - 1])
            if v > steepest:
                steepest, m = v, u
        if steepest <= 0:
            continue
        ln_steep = np.float32(math.log(steepest * BIN * SOUND))
        if ln_steep < gentlest:
            continue
        s = 0.0
        if a + 1 < m < b - 2:
            before = (pitch[m - 2] - pitch[m]) / (at[m] - at[m - 2])
            after = (pitch[m] - pitch[m + 2]) / (at[m + 2] - at[m])
            bend = before - 2 * steepest + after
            if bend < 0:
                s = min(0.5, max(-0.5, 0.5 * (before - after) / bend))
        side = 1 if s > 0 else -1
        moment = np.float32(at[m] + abs(s) * (at[m + side] - at[m]))
        centre = np.float32(pitch[m] + abs(s) * (pitch[m + side] - pitch[m]))
        # which lines are as steep, and give a start that is allowed?
        within, any_line = np.float32(STEEPNESS + OFF_CENTRE / max(far, 500.0)), zero
        steep_q, when_q, now = steep[q], when[q], np.float32(sky.t[i] + moment)
        for j in range(MOST):
            start[j] = now - when_q[j]
            ok = (abs(ln_steep - steep_q[j]) < within) & (start[j] >= early) & (start[j] <= late)
            open_[j] = one if ok else zero
            any_line += open_[j]
        if any_line == zero:
            continue
        if glance:
            for j in range(lines):
                if open_[j] != zero:
                    if n < len(tests):
                        tests[n] = ((cell << 17 | int(start[j] - early)) << 4 | j) << 24 | p
                    n += 1
            continue
        # the share of each line: first where the engine's note lies, with twice the tolerance, then how much is on it
        for u in range(POINTS):
            k = int(at[u] - moment + np.float32(200.5)) - 200 + SIDE
            second[u] = k if a <= u < b and 0 <= k < LONG else -1
            lasts[u] = np.float32(0.5) * (at[min(u + 1, b - 1)] - at[max(u - 1, a)])        # match.stands_for
        level_q, close_q, strength_q = level[q], close[q], strength[q]
        got[:], note[:] = np.float32(1e-6), zero
        for u in range(POINTS):
            if second[u] < 0:
                continue
            l_, c_, s_ = level_q[second[u]], close_q[second[u]], strength_q[second[u]]
            seconds = lasts[u]
            for j in range(MOST):
                e = pitch[u] - centre - l_[j]
                w = max(zero, one - e * e * c_[j] * quarter)
                w = w * w * s_[j] * seconds
                got[j] += w
                note[j] += w * e
        for j in range(MOST):
            note[j] = note[j] / got[j]
        got[:], covered[:] = zero, zero
        for u in range(POINTS):
            if second[u] < 0:
                continue
            l_, c_, s_ = level_q[second[u]], close_q[second[u]], strength_q[second[u]]
            seconds = lasts[u]
            for j in range(MOST):
                e = pitch[u] - centre - l_[j] - note[j]
                w = max(zero, one - e * e * c_[j])
                w = w * w
                got[j] += w * w * s_[j] * seconds
                covered[j] += s_[j] * seconds
        any_line = zero
        for j in range(MOST):
            got[j] += np.float32(UNSEEN) * max(zero, one - covered[j])
            open_[j] = open_[j] if got[j] >= least[j] else zero
            any_line += open_[j]
        if any_line == zero:
            continue
        chance = match.odds(far, float(sky.h[i]) - ear, math.sqrt(v2))
        kind = sky.kind[sky.flight[i]]
        for j in range(lines):
            if open_[j] == zero or not (pair_open[p] | pair_open[p] >> 16) >> j & 1:
                continue
            value = match.look_up(table[j], min(1.0, got[j])) + match.rough_note_worth(
                notes, kind, j, heard.spacing[j], there[q, j] - centre - note[j])
            if value >= GOOD:
                if n < len(vote_cell):
                    vote_cell[n], vote_t[n], vote_line[n], vote_i[n] = cell, start[j], j, i
                    vote_value[n] = value + chance
                n += 1
    return n


@nb.njit(cache=True, nogil=True)
def _company(tests, pair_open):
    """Sets the bits in pair_open of the lines that have company: another line with another plane at the same cell and
    start. A plane makes one line, the one it fits better. So the lines that it may make instead are set too, 16 bits
    higher. tests: in order, each made of cell, start (s), line and pair, 18, 17, 4 and 24 bits."""
    for a in range(len(tests)):
        line, pair = 1 << (tests[a] >> 24 & 15), tests[a] & 0xFFFFFF
        b = a + 1
        while b < len(tests) and (tests[b] >> 28) - (tests[a] >> 28) <= AGREE + 1:
            line_b, pair_b = 1 << (tests[b] >> 24 & 15), tests[b] & 0xFFFFFF
            if pair == pair_b:
                pair_open[pair] |= (line | line_b) << 16
            elif line != line_b:
                pair_open[pair] |= line
                pair_open[pair_b] |= line_b
            b += 1


@nb.njit(cache=True, nogil=True)
def _add_up(order, cell, start, line, passed, value, lines, need, quiet, sound, enough, out_cell, out_t, out_value):
    """At each cell, starts where the best votes of at least `need` lines and as many planes agree within AGREE seconds,
    less the planes not heard there and then. order: the votes by cell and start. Returns how many are listed."""
    n, k, a = len(order), 0, 0
    best, by = np.zeros(lines), np.zeros(lines, np.int64)
    while a < n:
        b = a
        while b < n and cell[order[b]] == cell[order[a]]:
            b += 1
        c, last = cell[order[a]], -1e9
        for q in range(a, b):
            if b - a < need:
                break
            t = start[order[q]]
            best[:], by[:] = 0, -1
            for u in range(q, b):
                o = order[u]
                if start[o] > t + AGREE:
                    break
                if value[o] > best[line[o]]:
                    best[line[o]], by[line[o]] = value[o], passed[o]
            total, different = 0.0, 0
            for j in range(lines):
                beaten = best[j] <= 0
                for i in range(lines):                 # one plane makes one line: the better one
                    if by[i] == by[j] and (best[i] > best[j] or (best[i] == best[j] and i < j)):
                        beaten = True
                if not beaten:
                    total += best[j]
                    different += 1
            if different < need or total < enough:
                continue
            t += AGREE / 2
            missed = 0.0
            for s in range(len(sound)):
                since, until = (t + sound[s, 0]) / QUIET, (t + sound[s, 1]) / QUIET
                for block in range(max(0, int(since)), min(len(quiet) - 1, int(until)) + 1):
                    part = min(until, block + 1.0) - max(since, float(block))
                    missed += part * quiet[block, c]
            total -= UNHEARD * missed / 20
            if total < enough:
                continue
            if t - last > AGREE:
                if k < len(out_cell):
                    out_cell[k], out_t[k], out_value[k] = c, t, total
                    k += 1
                last = t
            elif total > out_value[k - 1]:
                out_t[k - 1], out_value[k - 1], last = t, total, t
        a = b
    return k


class _Room:
    """The memory one core works in."""

    def __init__(self, blocks):
        whole, real = np.int32, np.float32
        self.pairs = [np.empty(ROOM_PAIRS, kind) for kind in (whole, whole, real)]
        self.tests, self.pair_open = np.empty(ROOM_TESTS, np.int64), np.empty(ROOM_PAIRS, np.uint32)
        self.votes = [np.empty(ROOM_VOTES, kind) for kind in (whole, real, np.int8, whole, real)]
        self.spots = [np.empty(ROOM_SPOTS, kind) for kind in (np.int64, real, real)]
        self.quiet = np.zeros((blocks, BAND * COLUMNS), np.uint8)
        self.latest = np.zeros((2, BAND * COLUMNS), np.int32)


def sweep(day, sky, lines, table, notes, starts, length, need=2, cores=1, parts=(None,), kept=1.0):
    """The Candidates of the whole country, and which of them lie in each of these parts of it. starts: the earliest and
    latest start, s since midnight; length: of the recording, s; need: lines that must fit at a spot; parts: what says
    of places (y, x) which of them lie in that part, None: all; kept: see match.silence()."""
    enough, sound = ENOUGH if starts[1] - starts[0] > SHORT else 0.0, match.stretches(length)
    length = sound[-1, 1]
    heard, shapes = match.as_arrays(lines), _shapes(lines)
    table = table[0]                                   # what a share is worth at the widest tolerance
    top = np.maximum(max(0.0, float(notes.classes.max())), notes.quick.max((1, 2), initial=0.0))       # of each line
    least = np.full(MOST, 9, np.float32)               # the share from which a match with each line can be GOOD
    for j in range(len(lines)):
        good = np.flatnonzero(table[j] + top[j] >= GOOD)
        least[j] = max(SEEN, good[0] / LEVELS) if len(good) else 9
    cosines = np.array([cos_lat(r * STEP) for r in range(ROWS)])
    south, north = np.minimum.reduceat(day.y, day.first), np.maximum.reduceat(day.y, day.first)
    t0, t1 = np.minimum.reduceat(day.t, day.first), np.maximum.reduceat(day.t, day.first)
    during = (t1 > starts[0] - 60) & (t0 < starts[1] + length + 60)
    wide = (starts[0] - 8.0, starts[1] + 8.0)
    blocks = slice(max(0, int((starts[0] - 60) / QUIET)), int((starts[1] + length + 60) / QUIET) + 1)       # in use
    rooms = queue.Queue()
    for _ in range(cores):
        rooms.put(_Room(blocks.stop))

    def band(row0):
        row1 = min(ROWS, row0 + BAND)
        flights = np.flatnonzero((north > row0 * STEP - REACH) & (south < row1 * STEP + REACH) & during)
        room = rooms.get()
        try:
            room.quiet[blocks], room.latest[:] = 0, -1
            pairs = _meet(sky, flights, day.first, day.end, row0, row1, wide, length, kept, cosines, room.quiet,
                          room.latest, *room.pairs)
            listed = min(pairs, ROOM_PAIRS)
            vote = lambda tests: _vote(sky, heard, *room.pairs, listed, row0, wide, cosines, shapes, table, least,
                                       notes, tests, room.pair_open, *room.votes)
            tests = vote(room.tests) if need > 1 else 0
            if 0 < tests <= ROOM_TESTS:                # how well a line fits matters only where another one does too
                room.tests[:tests].sort()
                room.pair_open[:listed] = 0
                _company(room.tests[:tests], room.pair_open)
            else:
                room.pair_open[:listed] = 0xFFFF
            votes = vote(room.tests[:0])
            full = pairs > ROOM_PAIRS or votes > ROOM_VOTES
            cell, start, line, i, value = (v[:min(votes, ROOM_VOTES)] for v in room.votes)
            order = np.argsort(cell.astype(np.int64) << 32 | ((start.astype(float) + 5000) * 4096).astype(np.int64),
                               kind="stable")          # so that every computer comes to the same order
            passed = day.flight[i].astype(np.int64) * 4096 + (day.t[i] / 60).astype(np.int64)
            k = _add_up(order, cell, start, line, passed, value, len(lines), need, room.quiet, sound, enough,
                        *room.spots)
            cell, start, value = (v[:k].copy() for v in room.spots)
        finally:
            rooms.put(room)
        return cell + row0 * COLUMNS, start, value, full

    with ThreadPoolExecutor(cores) as ex:
        found = list(ex.map(band, range(0, ROWS, BAND)))
    if any(f[3] for f in found):
        print("  sweep: more planes than there is room for in some bands; the weakest matches there were left out")
    cell, start, value = (np.concatenate([f[k] for f in found]) for k in range(3))
    best = np.argsort(-value, kind="stable")
    row, column = np.divmod(cell[best], COLUMNS)
    y, x = row * STEP, column * STEP / cosines[row]
    inside = [np.flatnonzero(part(y, x) if part else np.ones(len(y), bool))[:KEEP] for part in parts]
    return Candidates(y, x, start[best].astype(float), value[best], inside)
