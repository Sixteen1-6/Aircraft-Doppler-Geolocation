"""The fly-overs in the picture, one falling line each.

A template (templates.py) finds where a pitch falls like that of a passing plane. From there the line is followed second
by second, both ways, through turns and changes of speed that no straight template can draw: all harmonics of the plane
are laid on top of each other, and the smooth path that collects the most is the line. Then everything that moves with
it is blanked, so that each plane is found once, and the search goes on for the next.
"""
import math
from dataclasses import dataclass, field, replace

import numba as nb
import numpy as np
from scipy.ndimage import gaussian_filter1d, uniform_filter1d

from . import engines, notes, templates
from .listen import FREQUENCY, HOP, LOW, PITCHES
from .units import BIN, SOUND

SIDE = 100                     # s: a line is followed at most this far from its middle
SHIFTS = 90                    # rows (45 %): and at most this far in pitch
LONG = 2 * SIDE + 1            # seconds in a line's arrays
LOST = 2.2                     # standard deviations over 7 s: below this for 6 s in a row, the line has ended
SHORTEST = 6                   # s
FULL = 8.0                     # a second counts for at most this many standard deviations
STANDS_OUT = 4.0               # standard deviations: a row that moves with the path is one of the plane's harmonics
IN_TUNE = 0.012                # and it must lie this close to a multiple of the plane's note
FALSE_FINDS = 3.0              # a line is kept if luck makes fewer than this many as good per recording
ROUNDS = 6
MOST = 16                      # lines that are compared with the flights: the strongest ones
SLOWEST = 0.45                 # m/s per s: slower falls than this are engines that wander


@dataclass
class Line:
    """One fly-over as heard. Arrays run second by second from SIDE seconds before `middle` to SIDE seconds after."""
    t: float                   # s into the recording: when the pitch falls fastest
    fall: float                # m/s per s: how fast the closing speed changes then
    middle: float              # s into the recording
    near: float                # s into the recording: the closest moment of the template that found it
    level: np.ndarray          # pitch, in rows of the picture
    strength: np.ndarray       # how clearly it is heard, squared; 0 where it is not
    harmonics: list            # (frequency at level SHIFTS, strength) of each harmonic
    spacing: float             # Hz between harmonics at level SHIFTS, 0 if unclear (engines.py)
    false_finds: float         # finds this good that luck would make in this recording
    stack: np.ndarray          # all harmonics on top of each other [second, row], for the report
    score: float = 0.0         # how clearly it was found; the clearest come first
    notes: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))      # all that moves with it: notes.heard()


@nb.njit(cache=True)
def _smooth_path(cells, fastest, bend):
    """The path with the largest sum through cells[second, row]: at most `fastest` rows per second, each row of change
    costs `bend`."""
    n, m = cells.shape
    total, came = np.full((n, m), -1e9, np.float32), np.zeros((n, m), np.int16)
    total[0] = cells[0]
    for t in range(1, n):
        for s in range(m):
            best, at = -1e9, s
            for u in range(max(0, s - fastest), min(m, s + fastest + 1)):
                x = total[t - 1, u] - bend * abs(u - s)
                if x > best:
                    best, at = x, u
            total[t, s], came[t, s] = best + cells[t, s], at
    path = np.empty(n, np.int64)
    path[-1] = np.argmax(total[-1])
    for t in range(n - 1, 0, -1):
        path[t - 1] = came[t, path[t]]
    return path


def _stack(picture, t, harmonics):
    """All harmonics on top of each other: cells[second, shift], noise 1 per cell; and the middle second's time."""
    f, w = np.array(harmonics, float).T
    rows = np.round(np.log(f / LOW) / BIN).astype(int)
    start = round(t / HOP)
    c = np.arange(-2 * SIDE, 2 * SIDE + 2) + start
    out, noise = np.zeros((len(c), 2 * SHIFTS + 1), np.float32), np.zeros(2 * SHIFTS + 1)
    shift = np.arange(-SHIFTS, SHIFTS + 1)
    heard = (c >= 0) & (c < len(picture))
    for wi, row in zip(w, rows):
        inside = (row + shift >= 0) & (row + shift < PITCHES)
        out[np.ix_(heard, inside)] += wi * picture[np.ix_(c[heard], (row + shift)[inside])]
        noise[inside] += wi * wi
    out /= np.sqrt(np.maximum(noise, 1e-9))
    out[:, noise < 0.1 * noise.max()] = 0
    return (out[0::2] + out[1::2]) / math.sqrt(2), (start + 1) * HOP


def _along(picture, middle, shift, first, last, strength):
    """Mean strength in every row along the path (the row where the path is at shift 0), and its noise."""
    out, total, start = np.zeros(PITCHES), 0.0, round(middle / HOP) - 1
    for s in range(first, last + 1):
        w = min(FULL, max(strength[s], 0))
        for c in (start + 2 * (s - SIDE), start + 2 * (s - SIDE) + 1):
            if 0 <= c < len(picture):
                a, b = max(0, -shift[s]), min(PITCHES, PITCHES - shift[s])
                out[a:b] += w * picture[c, a + shift[s]:b + shift[s]]
                total += w * w
    out /= np.sqrt(max(total, 1e-9))
    return out, templates.spread(out)


def _ends(strength, start):
    """First and last second of the line: from the start until it is lost."""
    ends = []
    for step, stop in ((-1, 0), (1, len(strength) - 1)):
        s, lost = start, 0
        while s != stop and lost < 6:
            s += step
            lost = lost + 1 if strength[s] < LOST else 0
        ends.append(s - step * lost)
    return ends


def _harmonics(picture, find, middle, path, start, first, last, strength):
    """The plane's harmonics: rows that move along the path and are in tune with its note."""
    along, noise = _along(picture, middle, path - path[start], first, last, strength)
    z = along / noise
    here = np.exp((path[start] - SHIFTS) * BIN)            # pitch at the start over the find's own
    out = []
    for r in sorted(range(3, PITCHES - 3), key=lambda i: -z[i]):
        if z[r] < STANDS_OUT:
            break
        n = FREQUENCY[r] / (find["note"] * here)
        if z[r] == z[r - 3:r + 4].max() and round(n) >= 1 and abs(n / round(n) - 1) < IN_TUNE:
            out.append((FREQUENCY[r] / here, z[r]))
    return out[:8]


def follow(picture, find):
    """The line that a find belongs to, or None if it is lost at once. Twice: with the find's harmonics, then with the
    ones that move along the first path."""
    harmonics = [(f, z) for f, z in find["lines"] if z > 0]
    fastest = int(max(3, min(12, math.ceil(1.8 * find["k"] / SOUND / BIN))))
    for turn in range(2):
        cells, middle = _stack(picture, find["t"], harmonics)
        cells = gaussian_filter1d(cells, 0.7, axis=1) / 0.63       # a line is wider than one row
        path = _smooth_path(cells, fastest, 0.25)
        strength = uniform_filter1d(cells[np.arange(LONG), path], 7)
        start = min(max(round(find["t"] - middle) + SIDE, 0), LONG - 1)
        first, last = _ends(strength, start)
        if last - first < SHORTEST:
            return None
        if turn == 0:
            harmonics = _harmonics(picture, find, middle, path, start, first, last, strength) or harmonics
    w = np.zeros(LONG)
    w[first:last + 1] = np.clip(strength[first:last + 1], 0, FULL)
    far = (np.arange(LONG) - start) / max(6.0, 2.5 * find["v"] / find["k"])
    w /= np.sqrt(1 + far ** 4)               # long after the pass there is little left to learn, and much to get wrong
    w[w < 1] = 0
    along, noise = _along(picture, middle, path - path[start], first, last, strength)
    return dict(cells=cells, middle=middle, path=path, start=start, first=first, last=last, strength=strength, w=w,
                harmonics=harmonics, notes=notes.heard(along, noise, path[start] - SHIFTS, STANDS_OUT))


def _blank(picture, line):
    """Take out everything that moves along the line."""
    shift = line["path"] - line["path"][line["start"]]
    along, noise = _along(picture, line["middle"], shift, line["first"], line["last"], line["strength"])
    here = np.exp((line["path"][line["start"]] - SHIFTS) * BIN)
    rows = (along > 3 * noise) | templates.near_harmonics([f * here for f, _ in line["harmonics"]])
    rows = np.flatnonzero(np.convolve(rows, np.ones(3), "same") > 0)
    begin = round(line["middle"] / HOP) - 1
    for s in range(max(0, line["first"] - 6), min(LONG, line["last"] + 7)):
        for c in (begin + 2 * (s - SIDE), begin + 2 * (s - SIDE) + 1):
            if 0 <= c < len(picture):
                r = rows + shift[s]
                picture[c, r[(r >= 0) & (r < PITCHES)]] = 0


def _measure(line, find, false_finds):
    """A followed line as a Line: its level between the rows, and when it falls fastest."""
    level = np.empty(LONG)
    for s, p in enumerate(line["path"]):
        a, b = max(0, p - 4), min(2 * SHIFTS + 1, p + 5)
        g = np.clip(line["cells"][s, a:b] - 0.35 * line["cells"][s, p], 0, None)
        level[s] = (g * np.arange(a, b)).sum() / g.sum() if g.sum() > 0 else p
    speed = uniform_filter1d(SOUND * (np.exp(-(line["path"] - SHIFTS) * BIN) - 1), 3)     # closing speed, m/s
    fall = np.full(LONG, -1.0)
    fall[4:-4] = (speed[8:] - speed[:-8]) / 8
    heard = line["w"] > 0
    fall[~(heard & (uniform_filter1d(heard.astype(float), 9) > 0.8))] = -1
    fall[np.abs(np.arange(LONG) - SIDE + line["middle"] - find["t"]) > 12] = -1
    s = int(np.argmax(fall))
    if fall[s] < SLOWEST or heard.sum() < 10:
        return None
    return Line(t=line["middle"] + s - SIDE, fall=float(fall[s]), middle=line["middle"], near=find["t"], level=level,
                strength=uniform_filter1d(line["w"].astype(np.float32), 5).astype(float) ** 2 * heard,
                harmonics=line["harmonics"], spacing=engines.spacing(line["harmonics"]), false_finds=false_finds,
                stack=line["cells"], score=float(find["first_score"]), notes=line["notes"])


def _new_finds(search, picture, scores, level_of_luck):
    """One round: the best finds left, strongest first, each blanked before the next is judged."""
    finds = []
    for (scale, rising), (score, which) in scores.items():
        hop = HOP * templates.SCALES[scale][0]
        near = int(templates.REACH_T / hop)
        for i in templates.peaks(score, hop, templates.APART / 2):
            if level_of_luck[scale](score[i]) * len(templates.SCALES) >= FALSE_FINDS:
                break
            if score[i] >= score[max(0, i - near):i + near + 1].max() / 3:        # not the shoulder of a louder one
                finds.append(search.find(scale, which[i], i, rising, score[i]))
    climbed = [(f, templates.climb(search.picture, f)) for f in finds]
    finds = [b for a, b in climbed if abs(a["t"] - b["t"]) <= templates.APART and abs(np.log(a["k"] / b["k"])) < 0.5]
    for f in finds:
        f["first_score"], f["noise"] = search.score(f)
    new = []
    for f in sorted(finds, key=lambda f: -f["first_score"]):
        if any(abs(f["t"] - o["t"]) <= templates.APART for o in new):
            continue
        now = search.score(f, f["noise"])[0] if new else f["first_score"]
        if now < 0.7 * f["first_score"]:                # most of it was another find's
            continue
        f["score"] = min(f["score"], now)
        f["line"] = follow(picture, f) if f["sign"] > 0 else None
        if f["line"]:
            _blank(search.picture, f["line"])
            _blank(picture, f["line"])
            begin = f["line"]["middle"] - SIDE
            f["span"] = (begin + f["line"]["first"], begin + f["line"]["last"])
        else:
            search.blank(f)
            half = max(10 * f["d"] / f["v"], 30.0)
            f["span"] = (f["t"] - half, f["t"] + half)
        new.append(f)
    return new


def find(picture):
    """The fly-overs in a picture, strongest first."""
    search, left = templates.Search(picture.copy()), picture.copy()
    scales = range(len(templates.SCALES))
    scores = {(s, rising): search.run(s, rising) for s in scales for rising in (False, True)}
    found = []

    def level_of_luck():
        return [templates.luck([f["score"] for f in found if f["sign"] < 0 and f["scale"] == s]
                               + [scores[s, True][0][i] for i in
                                  templates.peaks(scores[s, True][0], HOP * templates.SCALES[s][0])]) for s in scales]

    for _ in range(ROUNDS):
        new = _new_finds(search, left, scores, level_of_luck())
        if not new:
            break
        found += new
        search.merge()
        scores = {which: search.run(*which, [f["span"] for f in new]) for which in scores}
    luck, out = level_of_luck(), []
    for f in sorted(found, key=lambda f: -f["first_score"]):
        false_finds = luck[f["scale"]](f["score"]) * len(scales)
        (v0, v1), (d0, d1) = templates.KEEP_SPEED, templates.KEEP_DISTANCE
        if f["sign"] > 0 and f["line"] and false_finds < FALSE_FINDS and v0 <= f["v"] <= v1 and d0 <= f["d"] <= d1:
            out.append(_measure(f["line"], f, false_finds))
    return [line for line in out if line]


def together(files):
    """The fly-overs of several files from one device as those of one recording with holes: on one time line, clearest
    first. files: [(its fly-overs, when it began, s after the first one, its length, s), ...]. What luck may find is for
    all of them together, as in one long recording. So some that a file alone would just keep are left out."""
    sound, out = sum(length for *_, length in files), []
    for heard, begun, length in files:
        more = sound / length                          # luck gets so many times the chances it has in this file
        out += [replace(x, t=x.t + begun, middle=x.middle + begun, near=x.near + begun,
                        false_finds=x.false_finds * more) for x in heard if x.false_finds * more < FALSE_FINDS]
    return sorted(out, key=lambda x: -x.score)
