"""From rough candidates to exact places, starts and planes.

For each candidate two questions are answered in turns: which plane made which line, and at which place and start do all
their curves fit best at once? Planes are handed to lines, best match first; then place, start and the engines' notes
move to where the lines lie closest to the curves (weighted least squares). It begins with a wide tolerance and ends
with the ones that judge. That can end a little beside the best fit, so the best places are solved once more, starting
from eight sides around each.

What a place is worth is one sum of natural logarithms:

    for each line that a plane fits     how much likelier the right plane does so than a random one (match.py),
                                        times the chance that a plane passing like this is heard at all
    for each plane near by without one  the chance that it was missed

Several lines of one aircraft tell its type only once: a further one counts for what it adds (notes.py). So a place
gains by planes that explain the lines, and loses by planes that should have been heard and were not.
"""
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, fields
from itertools import product

import numba as nb
import numpy as np

from . import match
from .flights import CELL, CELL_COLUMNS, CELL_ROWS, cell_of
from .ground import ear_height
from .lines import SIDE
from .match import FARTHEST, JUDGE, PITCH_ERROR, SHIFT_ERROR, TOLERANCES
from .units import BIN, SOUND, cos_lat

CLOSE = 12                     # planes that are tried for one line at one place: the closest ones
AGAIN = 100.0                  # s: a plane that comes back later than this makes another pass
TURNS = 5                      # the first two with the wide tolerances of the search
STEPS = 4                      # of least squares per turn
PRIOR, PRIOR_START = 500.0, 20.0       # m, s: how far the answer is expected from its candidate
POINTS = 200                   # of a curve
ROOM = 300                     # passes near one place
CHECKED = 20_000               # places for which the planes that were not heard are counted
APART, APART_START = 2000.0, 20.0      # m, s: closer places are the same answer
AROUND, AROUND_START = 400.0, 4.0      # m, s: how far beside a place its second solution starts


@dataclass
class Places:
    """Solved places, best first. Arrays [place] or [place, line]."""
    value: np.ndarray          # what the place is worth: matches + unheard
    y: np.ndarray
    x: np.ndarray
    start: np.ndarray          # s since midnight UTC
    unheard: np.ndarray        # the (negative) part of planes that were not heard
    passes: np.ndarray         # and how many of them should have been heard more likely than not
    sample: np.ndarray         # [place, line] the plane's sample closest to the place, -1: no plane
    share: np.ndarray          # [place, line] share of the line that lies on the plane's curve
    worth: np.ndarray          # [place, line] what the match adds to the value
    note: np.ndarray           # [place, line] the engine's own note, in rows of the line
    extra: np.ndarray          # points the place has besides, because it lies in a likely area or not (run.py)

    def __len__(self):
        return len(self.value)

    @property
    def points(self):
        return self.value + self.extra

    def take(self, k):
        return Places(**{f.name: getattr(self, f.name)[k] for f in fields(self)})


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _apart2(sky, i, y, x, ear, cl):
    """Distance between a sample and a place, squared."""
    return ((sky.x[i] - x) * cl) ** 2 + (sky.y[i] - y) ** 2 + (sky.h[i] - ear) ** 2


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _near_flights(sky, y, x, ear, t0, t1, out):
    """Flights within FARTHEST of a place between two times: for each, its sample closest to it. Returns how many."""
    row, _ = cell_of(y, x)
    n, cl, reach = 0, cos_lat(y), FARTHEST ** 2
    distance = np.empty(len(out))
    for r in range(max(0, row - 1), min(CELL_ROWS, row + 2)):
        column = cell_of((r - 0.5) * CELL, x)[1]
        for c in range(max(0, column - 1), min(CELL_COLUMNS, column + 2)):
            a, b = sky.cell_start[r * CELL_COLUMNS + c], sky.cell_start[r * CELL_COLUMNS + c + 1]
            if a == b:
                continue
            q = a + np.searchsorted(sky.cell_t[a:b], t0)
            while q < b and sky.cell_t[q] < t1:
                i = sky.order[q]
                q += 1
                d = _apart2(sky, i, y, x, ear, cl)
                if d > reach:
                    continue
                known, farthest = -1, 0
                for u in range(n):
                    if sky.flight[out[u]] == sky.flight[i]:
                        known = u
                    if distance[u] > distance[farthest]:
                        farthest = u
                if known < 0 and n < len(out):
                    known = n
                    distance[n] = 1e12
                    n += 1
                elif known < 0:                        # full: the farthest makes room
                    known = farthest
                if d < distance[known]:
                    distance[known], out[known] = d, i
    return n


@nb.njit(cache=True, nogil=True, fastmath=True, error_model="numpy")
def _judge(sky, heard, tables, notes, j, i, y, x, ear, begin, turn, pitch, when, on, count):
    """Line j against the flight of sample i. Returns what the match is worth, the ln(odds) that the plane is heard, the
    share, the engine's note and the tolerance that fits best."""
    m, near, closest, height, speed, _, _ = match.curve(
        sky, i, y, x, ear, begin + heard.first[j], begin + heard.last[j], pitch, when)
    if m < 3:
        return -1.0, 0.0, 0.0, 0.0, 0
    chance = match.odds(near, height, speed)
    k, covered, guess = match.lay(heard, j, pitch, when, m, closest, begin, on, count)
    scale = 1 / heard.total[j]
    if turn < JUDGE[0]:                                # still searching: one wide tolerance
        best = turn
        s, note = match.share(on, k, covered, guess, scale, TOLERANCES[best, 0], TOLERANCES[best, 1])
        value = match.look_up(tables[best, j], s)
    else:                                              # the mean over the four that judge
        total, top, s, note, best = 0.0, -1e9, 0.0, 0.0, JUDGE[0]
        for q in JUDGE:
            s_q, note_q = match.share(on, k, covered, guess, scale, TOLERANCES[q, 0], TOLERANCES[q, 1])
            value = match.look_up(tables[q, j], s_q)
            total += math.exp(value) / len(JUDGE)
            if value > top:
                top, s, note, best = value, s_q, note_q, q
        value = math.log(total)
    value += chance + match.note_worth(notes, sky.kind[sky.flight[i]], j, heard.spacing[j], note)
    return value, chance, s, note, best


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _hand_out(sky, heard, notes, near, found, total, note, value, given, known, odds):
    """Planes to lines, best match first: a line has one plane, and a pass makes one line. A further line of an aircraft
    is worth what it adds to the ones that it has. known: the part of total that was known by those. value and odds are
    used up."""
    lines = len(given)
    given[:], known[:], value[:] = -1, 0, total
    while True:
        best, line, plane = 0.0, -1, -1
        for j in range(lines):
            if given[j] < 0:
                for p in range(found[j]):
                    if value[j, p] > best:
                        best, line, plane = value[j, p], j, p
        if line < 0:
            return
        given[line], known[line] = plane, total[line, plane] - best
        i = near[line, plane]
        aircraft, kind = sky.aircraft[sky.flight[i]], sky.kind[sky.flight[i]]
        odds[:], of_it, by_now = notes.share, 0, 0.0
        for j in range(lines):
            if given[j] >= 0 and sky.aircraft[sky.flight[near[j, given[j]]]] == aircraft:
                by_now = match.note_worth_known(notes, kind, j, heard.spacing[j], note[j, given[j]], odds, True)
                of_it += 1
        by_now = max(0.0, by_now) if of_it > 1 else 0.0          # together never worth more than one by one
        for j in range(lines):
            for p in range(found[j]):
                k = near[j, p]
                if given[j] >= 0 or sky.aircraft[sky.flight[k]] != aircraft:
                    continue
                if sky.flight[k] == sky.flight[i] and abs(sky.t[k] - sky.t[i]) < AGAIN:
                    value[j, p] = -np.inf              # the same pass
                elif value[j, p] > -np.inf:
                    value[j, p] = total[j, p] + by_now - max(0.0, match.note_worth_known(
                        notes, kind, j, heard.spacing[j], note[j, p], odds, False))


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _pull(sky, heard, j, i, y, x, ear, begin, note, tolerance, wide, pitch, when, normal, right):
    """Adds what line j says about the place and start to the equations normal * (east, north, start) = right, with the
    engine's note left free. Returns (weight, pull on the note, and how the note follows the three)."""
    m, _, closest, _, _, a, step = match.curve(sky, i, y, x, ear, begin + heard.first[j], begin + heard.last[j], pitch,
                                               when)
    cl, level, strength = cos_lat(y), heard.level[j], heard.strength[j]
    pitch_tolerance, time_tolerance = TOLERANCES[tolerance, 0], TOLERANCES[tolerance, 1]
    scale = 10 / heard.total[j]                        # the whole line counts like ten independent points
    see = scee = scnn = scss = scen = sces = scns = se = sn = ss = re = rn = rs = r0 = 0.0
    for u in range(m):
        s = when[u] - begin
        k = int(math.floor(s))
        if k < heard.first[j] or k + 1 > heard.last[j] or strength[k] <= 0:
            continue
        off = level[k] + (s - k) * (level[k + 1] - level[k]) - pitch[u] - note
        slope = min(8.0, max(-8.0, level[k + 1] - level[k]))
        error = pitch_tolerance * (PITCH_ERROR + SHIFT_ERROR * abs(pitch[u] - closest))
        variance = (error ** 2 + (slope * time_tolerance) ** 2) * wide ** 2
        if off * off > 25 * variance:
            continue
        # how `off` changes per metre east and north and per second of start: the curve is heard at another time, and
        # the plane closes in at another speed
        q = a + u * step
        dx, dy, dz = (sky.x[q] - x) * cl, sky.y[q] - y, sky.h[q] - ear
        far = math.sqrt(dx * dx + dy * dy + dz * dz)
        r = (dx * sky.vx[q] + dy * sky.vy[q] + dz * sky.vz[q]) / far
        per = 1 / (far * (1 + r / SOUND)) / (SOUND * BIN)
        by_e = -slope * dx / (far * SOUND) - (sky.vx[q] - r * dx / far) * per
        by_n = -slope * dy / (far * SOUND) - (sky.vy[q] - r * dy / far) * per
        by_s = -slope
        w = scale * strength[k] * match.stands_for(when, u, m) * math.exp(-0.5 * off * off / variance) / variance
        see += w
        se += w * by_e
        sn += w * by_n
        ss += w * by_s
        scee += w * by_e * by_e
        scnn += w * by_n * by_n
        scss += w * by_s * by_s
        scen += w * by_e * by_n
        sces += w * by_e * by_s
        scns += w * by_n * by_s
        re -= w * by_e * off
        rn -= w * by_n * off
        rs -= w * by_s * off
        r0 += w * off
    if see <= 0:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    normal[0, 0] += scee - se * se / see
    normal[1, 1] += scnn - sn * sn / see
    normal[2, 2] += scss - ss * ss / see
    normal[0, 1] += scen - se * sn / see
    normal[0, 2] += sces - se * ss / see
    normal[1, 2] += scns - sn * ss / see
    right[0] += re + se * r0 / see
    right[1] += rn + sn * r0 / see
    right[2] += rs + ss * r0 / see
    return see, r0, se, sn, ss


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _three(n, b):
    """Solves the symmetric equations n * v = b for three unknowns; zeros if they have no single answer."""
    c00, c01 = n[1, 1] * n[2, 2] - n[1, 2] ** 2, n[0, 2] * n[1, 2] - n[0, 1] * n[2, 2]
    c02, c11 = n[0, 1] * n[1, 2] - n[0, 2] * n[1, 1], n[0, 0] * n[2, 2] - n[0, 2] ** 2
    c12, c22 = n[0, 1] * n[0, 2] - n[0, 0] * n[1, 2], n[0, 0] * n[1, 1] - n[0, 1] ** 2
    det = n[0, 0] * c00 + n[0, 1] * c01 + n[0, 2] * c02
    if not det > 0:
        return 0.0, 0.0, 0.0
    return ((c00 * b[0] + c01 * b[1] + c02 * b[2]) / det, (c01 * b[0] + c11 * b[1] + c12 * b[2]) / det,
            (c02 * b[0] + c12 * b[1] + c22 * b[2]) / det)


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _solve(sky, heard, tables, notes, first, last, place, sample, shares, worth, note_out):
    """Solves the candidates first..last. place[candidate] holds y, x, start and gets value, y, x, start."""
    lines = len(heard.t)
    near, found = np.zeros((lines, CLOSE), np.int64), np.zeros(lines, np.int64)
    total, value, chance = np.empty((lines, CLOSE)), np.empty((lines, CLOSE)), np.empty((lines, CLOSE))
    shared, note = np.empty((lines, CLOSE)), np.empty((lines, CLOSE))
    tolerance = np.zeros((lines, CLOSE), np.int64)
    given, before = np.empty(lines, np.int64), np.empty(lines, np.int64)
    at, known, odds = np.empty(lines), np.empty(lines), np.empty(len(notes.share))
    pitch, when, on, count = np.empty(POINTS), np.empty(POINTS), np.empty((4, POINTS)), np.empty(420)
    follow = np.zeros((lines, 5))
    normal, right = np.zeros((3, 3)), np.zeros(3)
    for c in range(first, last):
        y, x, start = place[c, 1], place[c, 2], place[c, 3]
        east = north = later = 0.0                     # moved so far
        ear = ear_height(y, x, sky.ground)
        for j in range(lines):
            begin = start + heard.middle[j] - SIDE
            found[j] = _near_flights(sky, y, x, ear, begin + heard.first[j] - 30, begin + heard.last[j] + 5, near[j])
        before[:] = -2
        for turn in range(TURNS):
            for j in range(lines):
                begin = start + heard.middle[j] - SIDE
                for p in range(found[j]):
                    total[j, p], chance[j, p], shared[j, p], note[j, p], tolerance[j, p] = _judge(
                        sky, heard, tables, notes, j, near[j, p], y, x, ear, begin, turn, pitch, when, on, count)
            _hand_out(sky, heard, notes, near, found, total, note, value, given, known, odds)
            same, planes = True, 0
            for j in range(lines):
                i = near[j, given[j]] if given[j] >= 0 else -1
                same, planes = same and i == before[j], planes + (i >= 0)
                before[j] = i
                if i >= 0:
                    at[j] = note[j, given[j]]
            if planes == 0 or turn == TURNS - 1 or (same and turn > JUDGE[0]):
                break
            for step in range(STEPS):
                normal[:], right[:] = 0, 0
                normal[0, 0] = normal[1, 1] = 1 / PRIOR ** 2
                normal[2, 2] = 1 / PRIOR_START ** 2
                right[0], right[1] = -east / PRIOR ** 2, -north / PRIOR ** 2
                right[2] = -later / PRIOR_START ** 2
                for j in range(lines):
                    if given[j] >= 0:
                        follow[j] = _pull(sky, heard, j, near[j, given[j]], y, x, ear,
                                          start + heard.middle[j] - SIDE, at[j], tolerance[j, given[j]],
                                          1.5 if step == 0 else 1.0, pitch, when, normal, right)
                de, dn, ds = _three(normal, right)
                part = min(1.0, 300 / max(1e-9, math.hypot(de, dn)), 6 / max(1e-9, abs(ds)))
                de, dn, ds = de * part, dn * part, ds * part
                for j in range(lines):
                    if given[j] >= 0 and follow[j, 0] > 0:
                        w, r, fe, fn, fs = follow[j]
                        at[j] += (r + fe * de + fn * dn + fs * ds) / w
                east, north, later = east + de, north + dn, later + ds
                x, y, start = x + de / cos_lat(y), y + dn, start + ds
                ear = ear_height(y, x, sky.ground)
                if abs(de) + abs(dn) < 2 and abs(ds) < 0.03:
                    break
        place[c, 0], place[c, 1], place[c, 2], place[c, 3] = 0, y, x, start
        for j in range(lines):
            p = given[j]
            if p >= 0:
                sample[c, j], shares[c, j], note_out[c, j] = near[j, p], shared[j, p], note[j, p]
                worth[c, j] = total[j, p] - known[j] - math.log1p(math.exp(chance[j, p]))
                place[c, 0] += worth[c, j]


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _unheard(sky, y, x, start, sound, samples, kept, who, chance):
    """Planes that passed the place during the recording and match no line: who (their closest samples) and chance, the
    ln(odds) that they are heard. A plane that circles counts once per AGAIN seconds, at its best moment. Returns how
    many there are, what they cost (the sum of ln(chance to miss them)), and how many should have been heard."""
    n, n_all, reach = 0, len(sky.t), FARTHEST ** 2
    row, _ = cell_of(y, x)
    ear, cl = ear_height(y, x, sky.ground), cos_lat(y)
    for r in range(max(0, row - 1), min(CELL_ROWS, row + 2)):
        column = cell_of((r - 0.5) * CELL, x)[1]
        for c in range(max(0, column - 1), min(CELL_COLUMNS, column + 2)):
            a, b = sky.cell_start[r * CELL_COLUMNS + c], sky.cell_start[r * CELL_COLUMNS + c + 1]
            if a == b:
                continue
            q = a + np.searchsorted(sky.cell_t[a:b], start - FARTHEST / SOUND - 4)
            while q < b and sky.cell_t[q] < start + sound[-1, 1] + 4:
                i = sky.order[q]
                q += 1
                if i == 0 or i == n_all - 1 or sky.flight[i - 1] != sky.flight[i] or sky.flight[i + 1] != sky.flight[i]:
                    continue
                height, speed = sky.h[i] - ear, math.hypot(sky.vx[i], sky.vy[i])
                d2 = _apart2(sky, i, y, x, ear, cl)
                if (d2 > reach or speed < 15 or height < 30 or d2 > _apart2(sky, i - 1, y, x, ear, cl)
                        or d2 >= _apart2(sky, i + 1, y, x, ear, cl)):
                    continue                           # too far, or not at its closest
                heard_at = sky.t[i] + math.sqrt(d2) / SOUND - start
                inside = False                         # there was sound then, and 10 s before and after
                for s in range(len(sound)):
                    inside |= sound[s, 0] + 10 <= heard_at <= sound[s, 1] - 10
                if not inside or n == len(who):
                    continue
                matched = False
                for k in samples:
                    if k >= 0 and sky.flight[k] == sky.flight[i] and abs(sky.t[k] - sky.t[i]) < AGAIN:
                        matched = True
                if not matched:
                    who[n], chance[n] = i, match.odds(math.sqrt(d2), height, speed)
                    n += 1
    cost, likely, done = 0.0, 0, 0
    while done < n:                                    # the best of those left, and out with its other moments
        best = done
        for u in range(done, n):
            if chance[u] > chance[best]:
                best = u
        who[done], who[best] = who[best], who[done]
        chance[done], chance[best] = chance[best], chance[done]
        i = who[done]
        cost -= match.silence(chance[done], kept)
        likely += chance[done] > 0
        done += 1
        m = done
        for u in range(done, n):
            k = who[u]
            if not (sky.flight[k] == sky.flight[i] and abs(sky.t[k] - sky.t[i]) < AGAIN):
                who[m], chance[m] = k, chance[u]
                m += 1
        n = m
    return done, cost, likely


def unheard(sky, y, x, start, length, samples, kept=1.0):
    """_unheard for one place: samples, ln(odds), and the sum."""
    who, chance = np.empty(ROOM, np.int64), np.empty(ROOM)
    n, cost, likely = _unheard(sky, y, x, start, match.stretches(length), samples, kept, who, chance)
    return who[:n], chance[:n], cost, likely


def distinct(places, most=1000):
    """The places that differ from all better ones, best first."""
    places, keep = join([places]), []
    cosine = np.array([cos_lat(v) for v in places.y])
    for i in range(len(places)):
        k = np.array(keep, int)
        if len(k) and np.any((np.hypot((places.x[k] - places.x[i]) * cosine[i], places.y[k] - places.y[i]) < APART)
                             & (np.abs(places.start[k] - places.start[i]) < APART_START)):
            continue
        keep.append(i)
        if len(keep) == most:
            break
    return places.take(np.array(keep, int))


def solve(sky, lines, tables, notes, candidates, starts, length, cores=1, most=1000, kept=1.0):
    """The best distinct places in each part of the country that was asked for: [Places, ...]. candidates: from the
    sweep; one that lies in several parts is solved once. starts: the earliest and latest start; length: of the
    recording, s; kept: see match.silence()."""
    heard = match.as_arrays(lines)

    def solved(y, x, start):
        """Each of these spots moved to where the curves fit best. The planes that were not heard aren't counted yet."""
        n = len(y)
        place = np.column_stack([np.zeros(n), y, x, start]).astype(float)
        sample = np.full((n, len(lines)), -1, np.int64)
        shares, worth, note = (np.zeros((n, len(lines))) for _ in range(3))
        list(ex.map(lambda a: _solve(sky, heard, tables, notes, a, min(n, a + 500), place, sample, shares, worth, note),
                    range(0, n, 500)))
        return Places(*place.T, np.zeros(n), np.zeros(n, int), sample, shares, worth, note, np.zeros(n))

    def good(places, parts):
        """Of the places in each part, given by their positions, the good ones, best first. Now the planes that were not
        heard count as well."""
        found = []
        for k in parts:
            k = k[(places.value[k] > 0) & (places.start[k] >= starts[0] - 3) & (places.start[k] <= starts[1] + 3)]
            found.append(k[np.argsort(-places.value[k], kind="stable")][:CHECKED])
        every = np.unique(np.concatenate(found))
        missed = ex.map(lambda i: unheard(sky, places.y[i], places.x[i], places.start[i], length, places.sample[i],
                                          kept)[2:], every)
        missed = np.array(list(missed)).reshape(-1, 2)
        places.unheard[every], places.passes[every] = missed.T
        places.value[every] += missed[:, 0]
        return [places.take(k) for k in found]

    with ThreadPoolExecutor(cores) as ex:
        every = np.unique(np.concatenate(candidates.parts))
        first = solved(candidates.y[every], candidates.x[every], candidates.start[every])
        best = [distinct(p, most) for p in good(first, [np.searchsorted(every, k) for k in candidates.parts])]
        at, which = np.unique(np.concatenate([np.column_stack([p.y, p.x, p.start]) for p in best]), axis=0,
                              return_inverse=True)
        parts = np.split(which.reshape(-1), np.cumsum([len(p) for p in best])[:-1])
        east = AROUND / np.array([cos_lat(v) for v in at[:, 0]])
        around = [good(solved(at[:, 0] + a * AROUND, at[:, 1] + b * east, at[:, 2] + c * AROUND_START), parts)
                  for a, b, c in product((-1, 1), repeat=3)]
    return [distinct(join([p, *sides]), most) for p, *sides in zip(best, *around)]


def join(found):
    """Places of several searches as one list, best first."""
    joined = Places(**{f.name: np.concatenate([getattr(p, f.name) for p in found]) for f in fields(Places)})
    return joined.take(np.argsort(-joined.points, kind="stable"))
