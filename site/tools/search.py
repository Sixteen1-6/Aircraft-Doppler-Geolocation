"""Build the data of the walkthrough's chapters on the search, from one run on the Oyster Bay recording.

    python site/tools/search.py DATA [PART ...]

DATA: the folder of `./locate --data`, with the day 2026-09-08 ready in it (run the program on the recording once).
PART: sound, sky, crowd, places, fewer. All of them when none is named: about an hour on 4 cores, nearly all of it for
`fewer`, which repeats the whole search 96 times. What takes long is kept in DATA/how and not worked out twice.

Everything is measured by flyby/ itself; this script only watches its steps and writes down what the page shows. The
page repeats some of it live (how/js/lib/flyby.js). No aircraft is named by more than its type.
"""
import copy
import json
import math
import os
import pickle
import sys
import threading
from pathlib import Path

import numpy as np
from day import albers  # site/tools/day.py: the US map's projection
from local import LAT0, LON0  # site/tools/local.py: where the microphone stood
from names import TOWNS, TYPES
from PIL import Image

SITE = Path(__file__).resolve().parents[1]
REPO = SITE.parent
OUT = SITE / "how" / "data"
sys.path[:0] = [str(REPO), str(REPO / "flyover-locate")]
from flyby import flights, ground, lines, listen, match, run, solve, sweep, templates, units, verdict  # noqa: E402
from flyby.engines import kind_of  # noqa: E402

DATE, CORES = "2026-09-08", 4
START = 73050.0                                # s since midnight UTC: when the recording began, 20:17:30
Y0, X0 = units.to_map(LAT0, LON0)
PLANES = {1: 1, 5: 2, 7: 3, 2: 4, 11: 5}       # the program's lines that a plane explains -> their number on the page
NEAR = 14_000.0                                # m: flights this close to the microphone can be played with
CROWD = 800                                    # random planes that the page throws at a line
RAIN = 10_000, 6000                            # places in rain.bin: of the whole day, of the right hour
ACCOUNTS = 40                                  # so many of the best places can be looked into
TOLD = 767, 840, 949                           # and these, by their rank: the page tells about them (js/fig/account.js)
WITHIN = 21600, 10800, 3600, 1800, 900, 300, 120, 60, 30, 15       # s: how well one may know when the recording began
WORK = None                                    # DATA/how, set by main()


def kept(name, make):
    """What make() returns, worked out once and kept in WORK."""
    path = WORK / f"{name}.pickle"
    if not path.exists():
        path.write_bytes(pickle.dumps(make()))
    return pickle.loads(path.read_bytes())


def save(name, data):
    path = OUT / name
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(json.dumps(data, separators=(",", ":")))
    print(name, path.stat().st_size)


def image(name, levels, quality):
    """8-bit grey, the first row on top."""
    Image.fromarray(levels).save(OUT / name, method=6, quality=quality)
    print(name, levels.shape[::-1], (OUT / name).stat().st_size)


def grey(a, lo, hi):
    return np.round(np.clip((a - lo) / (hi - lo), 0, 1) * 255).astype(np.uint8)


def r(a, n=2):
    """Rounded, as plain numbers; whole ones without a point."""
    out = np.round(np.asarray(a, float), n).tolist()

    def whole(v):
        return [whole(u) for u in v] if isinstance(v, list) else int(v) if v == int(v) else v
    return whole(out)


def type_of(day, plane):
    code = str(day.type[plane])
    return TYPES.get(code, code)


# ---- the program's own objects ------------------------------------------------------------------------------------

def hour():
    """The recording as the program's picture [column, pitch], in standard deviations, and its length in s."""
    def make():
        sound = listen.read(REPO / "audio" / "oyster_bay.webm")
        return listen.picture(sound), len(sound) / listen.RATE
    return kept("picture", make)


def loudness():
    """The same recording before anything is taken off: [column, pitch] in dB."""
    def make():
        return 10 * np.log10(listen._power(listen.read(REPO / "audio" / "oyster_bay.webm")).T + 1e-20)
    return kept("loudness", make)


def follow():
    """The fly-overs; every find of the search for them, forwards and backwards in time, the strongest first; and how
    strong the best template is at every moment of the hour, as best(), before anything is taken out and after."""
    def make():
        rounds, finds, scores, before = lines._new_finds, [], {}, []

        def noted(search, left, now, level):
            if not before:
                before.append(best(now))
            scores.update(now)
            new = rounds(search, left, now, level)
            finds.extend(new)
            return new
        lines._new_finds = noted
        heard = lines.find(hour()[0])
        lines._new_finds = rounds
        finds.sort(key=lambda f: -f["first_score"])
        scales = range(len(templates.SCALES))
        level = [templates.luck([f["score"] for f in finds if f["sign"] < 0 and f["scale"] == s]
                                + [scores[s, True][0][i] for i in templates.peaks(
                                    scores[s, True][0], listen.HOP * templates.SCALES[s][0])]) for s in scales]
        strong = np.arange(5, 400, .5)
        mark = [float(next(x for x in strong if level[s](x) * len(scales) < lines.FALSE_FINDS)) for s in scales]
        for f in finds:
            f["mark"], f["false"] = mark[f["scale"]], level[f["scale"]](f["score"]) * len(scales)
        fields = "t", "v", "k", "d", "note", "sign", "first_score", "mark", "false"
        return heard, [{k: f[k] for k in fields} for f in finds], (before[0], best(scores))
    return kept("lines", make)


def best(scores, step=6):
    """What the best template collects in every `step` seconds, [forwards, backwards]."""
    out = np.zeros((2, 3600 // step))
    for (scale, rising), (score, *_) in scores.items():
        at = ((np.arange(len(score)) + .5) * listen.HOP * templates.SCALES[scale][0] / step).astype(int)
        np.maximum.at(out[int(rising)], np.minimum(at, out.shape[1] - 1), score)
    return out


def searching(data):
    """The run.Search of the recording. Its slow part, the random planes, is kept."""
    land = ground.load(data)
    day = flights.load(data, DATE, land)
    worked_out = match.luck, match.note_tables
    match.luck = lambda *a: kept("luck", lambda: worked_out[0](*a))
    match.note_tables = lambda *a: kept("notes", lambda: worked_out[1](*a))
    search = run.Search(day, land, follow()[0], hour()[1], CORES)
    match.luck, match.note_tables = worked_out
    return search


def searched(search):
    """The whole search with nothing but the date, step by step: numbers, candidates, places and the verdict."""
    def make():
        count, lock = {"pairs": 0, "votes": 0}, threading.Lock()
        meet, vote = sweep._meet, sweep._vote

        def add(name, n):
            with lock:
                count[name] += n
            return n

        def every(*a):
            """All the votes there are. The program saves itself those that no other vote comes near."""
            pairs, tests, wanted = a[5], a[13], a[14]
            if not len(tests):
                some, wanted[:pairs] = wanted[:pairs].copy(), 0xFFFF
                add("votes", vote(*a))
                wanted[:pairs] = some
            return vote(*a)
        sweep._meet, sweep._vote = lambda *a: add("pairs", meet(*a)), every
        found = sweep.sweep(search.day, search.sky, search.lines, search.tables, search.notes, run.WHOLE_DAY[0],
                            search.length, 2, CORES, kept=search.kept)
        sweep._meet, sweep._vote = meet, vote
        places, = solve.solve(search.sky, search.lines, search.tables, search.notes, found, run.WHOLE_DAY[0],
                              search.length, CORES, kept=search.kept)
        return count, found, places, verdict.decide(search, places)
    return kept("search", make)


# ---- what the microphone heard ------------------------------------------------------------------------------------

def sound():
    """log.webp: the program's picture, two rows and four columns to a pixel. log-raw.webp: the same before anything is
    taken off. stacks.webp: every line with all its harmonics on top of each other, one picture above the next.
    tones.webp: three harmonics of plane 1."""
    picture, _ = hour()
    heard, finds, strengths = follow()
    n = len(picture) // 4 * 4
    coarse = lambda a: a[:n, :632].reshape(n // 4, 4, 316, 2).mean((1, 3))
    small = coarse(picture)
    small /= 1.4826 * np.median(np.abs(small - np.median(small)))
    image("log.webp", grey(small, -1.5, 8).T[::-1], 45)
    raw = coarse(loudness())
    # the sound gets weaker towards high notes: a straight line through it is taken off, so that all of it can be seen
    pitch = np.arange(raw.shape[1])
    raw = raw - np.polyval(np.polyfit(pitch, np.median(raw, 0), 1), pitch)
    image("log-raw.webp", grey(raw, -9, 24).T[::-1], 45)
    # each stack: 201 seconds by 181 shifts of half a percent
    image("stacks.webp", np.concatenate([grey(x.stack, -1, 9).T[::-1] for x in heard]), 62)
    one = heard[0]
    column = round((one.near - 90) / listen.HOP)
    rows = [round(math.log(f / listen.LOW) / units.BIN) for f, _ in sorted(one.harmonics)]
    image("tones.webp", np.concatenate([grey(picture[column:column + 360, k - 40:k + 41], -.8, 4.6).T[::-1]
                                        for k in rows]), 84)
    kept_at = {round(x.near, 1): j + 1 for j, x in enumerate(heard)}
    return {
        "log": {"w": n // 4, "h": 316, "seconds": n * listen.HOP, "low": listen.LOW, "row": 2 * units.BIN,
                "sd": [-1.5, 8]},
        "stack": {"w": lines.LONG, "h": 2 * lines.SHIFTS + 1, "sd": [-1, 9]},
        "tones": {"w": 360, "h": 81, "from": r(column * listen.HOP), "hz": r([listen.FREQUENCY[k] for k in rows], 1)},
        # what the search for lines found, the strongest first: when, speed, fall, lowest note, strength, backwards?
        # the number of the line it became, how strong a find of its kind has to be, and how many as strong luck makes
        "finds": [[r(f["t"], 1), r(f["v"], 1), r(f["k"], 2), r(f["note"], 1), r(f["first_score"], 1),
                   int(f["sign"] < 0), kept_at.get(round(f["t"], 1), 0) if f["sign"] > 0 else 0,
                   r(f["mark"], 0), float(f"{f['false']:.2g}")] for f in finds],
        # what the best template collects every 6 s, [forwards, backwards]: before anything is taken out, and after
        "before": r(strengths[0], 0), "after": r(strengths[1], 0),
    }


def five(search, places):
    """Where the five planes came closest to the answer, in the order of their numbers on the page: their samples. The
    answer itself may count fewer of them, because the program tries only planes within 8 km of where it began to solve
    a place, and planes 3 and 4 passed 8.2 and 8.4 km from the microphone. For one that it left out this is the flight
    that fits the line best there."""
    s, heard = search.sky, match.as_arrays(search.lines)
    y, x, start = places.y[0], places.x[0], places.start[0]
    ear, cl = ground.ear_height(y, x, s.ground), units.cos_lat(y)
    far = np.sqrt(((s.x - x) * cl) ** 2 + (s.y - y) ** 2 + (s.h - ear) ** 2)
    pitch, when, on, count = np.empty(200), np.empty(200), np.empty((4, 200)), np.empty(420)

    def plane(j):
        if places.sample[0, j] >= 0:
            return int(places.sample[0, j])
        begin = start + heard.middle[j] - lines.SIDE
        near = np.flatnonzero((far < 1.1 * match.FARTHEST) & (s.t > begin + heard.first[j] - 30)
                              & (s.t < begin + heard.last[j] + 5))
        near = near[np.argsort(far[near])]
        near = near[np.unique(s.flight[near], return_index=True)[1]]           # each flight where it is closest
        worth = [solve._judge(s, heard, search.tables, search.notes, j, i, y, x, ear, begin, 9, pitch, when, on,
                              count)[0] for i in near]
        return int(near[np.argmax(worth)])
    return [plane(line - 1) for line in sorted(PLANES, key=PLANES.get)]


# ---- the flights around the microphone, for the page to play with ---------------------------------------------------

def sky(data, search, place):
    """near.bin: every flight that comes within NEAR of the microphone in that whole day, jets left out as the program
    does; lines.json: the lines, the program's tables for them, and who passed at the moment of each; and notes.bin:
    what each line's notes are worth for each type that flies there, by the row where the plane's own pitch lies."""
    day, s, heard = search.day, search.sky, match.as_arrays(search.lines)
    cl = units.cos_lat(Y0)
    close = (np.hypot((day.x - X0) * cl, day.y - Y0) < NEAR) & (day.above < 9000)
    flight_list, raw, names, sorts, planes = [], [], [], [], []
    ours = dict(zip(sorted(PLANES, key=PLANES.get), five(search, place)))
    for f in np.unique(day.flight[close]):
        # one stretch from the first to the last close moment, a little longer at both ends
        i = np.flatnonzero(close[day.first[f]:day.end[f]]) + day.first[f]
        for part in np.split(i, np.flatnonzero(np.diff(i) > 60) + 1):
            a, b = max(day.first[f], part[0] - 30), min(day.end[f], part[-1] + 31)
            name = type_of(day, day.plane[f])
            if name not in names:
                names.append(name)
            # the kind of engine, or one of the types whose notes the program knows, numbered anew
            sort, plane = int(s.kind[f]), int(day.plane[f])
            if sort >= match.KINDS:
                if sort not in sorts:
                    sorts.append(sort)
                sort = match.KINDS + sorts.index(sort)
            if plane not in planes:
                planes.append(plane)
            explains = [line for line, i in ours.items() if a <= i < b]
            flight_list.append([int(day.t[a] / 4), int(b - a), names.index(name), sort, explains[0] if explains else 0,
                                planes.index(plane)])
            raw.append(np.column_stack([(day.x[a:b] - X0) * .7, (day.y[a:b] - Y0) * .7, day.h[a:b] * 2,
                                        day.vx[a:b] * 100, day.vy[a:b] * 100, day.vz[a:b] * 100]))
    raw = np.concatenate(raw)
    save("near.bin", np.clip(np.round(raw), -32768, 32767).astype("<i2").tobytes())
    known = search.notes
    save("notes.bin", np.clip(np.round(16 * known.exact[:, [n - match.KINDS for n in sorts]]), -128, 127).astype(
        np.int8).tobytes())
    r0, c0 = round(Y0 / ground.STEP), round(X0 * units.cos_lat(round(Y0 / ground.STEP) * ground.STEP) / ground.STEP)
    out = []
    for j, x in enumerate(search.lines):
        on = x.strength > 0
        out.append({"t": r(x.t, 1), "middle": r(x.middle, 1), "near": r(x.near, 1), "fall": r(x.fall),
                    "spacing": r(x.spacing, 2), "tones": r(sorted(x.harmonics), 1),
                    "false": float(f"{x.false_finds:.2g}"),
                    "plane": PLANES.get(j + 1, 0), "level": r(np.where(on, x.level, 0)), "strength": r(x.strength),
                    "worth": r(search.tables[:, j]), "passed": passed(data, search, j)})
    return {
        "mic": [LAT0, LON0], "start": START, "length": r(search.length, 1), "lines": out,
        # points: kind of engine, class of the note. notes.bin: line, type, row, points x 16. Then what a line's notes
        # are worth to each type of the program's table on average, as odds, and what part of the day's planes are of
        # each kind of engine and of each type: for an aircraft that explains several lines
        "engines": r(known.classes, 3), "sorts": len(sorts), "mean": r(known.mean, 3), "share": r(known.share, 5),
        "types": names, "flights": flight_list,
        "ground": {"row": r0 - 32, "column": c0 - 32, "h": r(search.sky.ground[r0 - 32:r0 + 33, c0 - 32:c0 + 33], 0)},
    }, heard


_all = {}


def everyone(data, land):
    """Every aircraft near the microphone in that hour, jets included, resampled as the program does with the others."""
    if not _all:
        from flyloc import adsb
        z = adsb.read_cache(adsb.cache_path(DATE, (units.SOUTH, units.WEST, units.NORTH, units.EAST)))
        midnight = run.dt.datetime.fromisoformat(DATE + "T00:00:00+00:00").timestamp()
        rows = []
        for k, (a, n) in enumerate(zip(z["start"], z["length"])):
            p = z["pts"][a:a + n]
            m = ((p[:, 0] > midnight + START - 400) & (p[:, 0] < midnight + START + 4000)
                 & (abs(p[:, 1] - LAT0) < .2) & (abs(p[:, 2] - LON0) < .26))
            if m.sum() >= 3:
                rows.append(k)
        flight, s, plane = flights._resample(z["pts"], z["start"], z["length"], np.array(rows), midnight, land)
        s[4:7] *= (units.SOUND / flights.sound_speed(units.SOUTH + s[1] / units.M_LAT, s[3], DATE)).astype(np.float32)
        shapes = flights._types(data)
        jet = np.array([adsb.classify(str(t), str(c), shapes) == "jet" for t, c in zip(z["type"], z["cat"])])
        t, y, x, h, vy, vx, vz, _ = s
        none = np.zeros(1, np.int64)
        world = match.Sky(flight, t, y, x, h, vy, vx, vz, none, none, t[:1], land, np.zeros(len(plane), np.int64),
                          plane)
        cl, ear = units.cos_lat(Y0), ground.ear_height(Y0, X0, land)
        far = np.sqrt(((x - X0) * cl) ** 2 + (y - Y0) ** 2 + (h - ear) ** 2)
        inner = np.flatnonzero((flight[1:-1] == flight[:-2]) & (flight[1:-1] == flight[2:])) + 1
        closest = inner[(far[inner] < far[inner - 1]) & (far[inner] <= far[inner + 1]) & (far[inner] < 16_000)]
        _all.update(sky=world, closest=closest, far=far, ear=ear, type=z["type"], jet=jet, plane=plane)
    return _all


def passed(data, search, j):
    """Who came closest to the microphone just when line j was heard, whatever it is, the best fit first: type, jet?,
    distance and height (m), speed (m/s, over the ground: not scaled to the speed of sound as in the program's flights),
    s from the line's own moment, share of the line within one tolerance of the curve (match.TOLERANCES[3]), its note,
    and the curve itself, every 4 s: [s from the line's middle, rows]."""
    e, heard = everyone(data, search.sky.ground), match.as_arrays(search.lines)
    line, w = search.lines[j], e["sky"]
    begin = START + line.middle - lines.SIDE
    pitch, when, on, count = np.empty(200), np.empty(200), np.empty((4, 200)), np.empty(420)
    out = {}
    for i in e["closest"]:
        dt = w.t[i] + e["far"][i] / units.SOUND - START - line.near
        if abs(dt) > 30:
            continue
        m, near, closest, height, speed, _, _ = match.curve(w, i, Y0, X0, e["ear"], begin + heard.first[j],
                                                            begin + heard.last[j], pitch, when)
        if m < 3 or near > 16_000:
            continue
        k, covered, guess = match.lay(heard, j, pitch, when, m, closest, begin, on, count)
        share, note = match.share(on, k, covered, guess, 1 / heard.total[j], *match.TOLERANCES[3])
        p = e["plane"][w.flight[i]]
        code = str(e["type"][p])
        speed *= flights.sound_speed(LAT0, w.h[i], DATE) / units.SOUND
        row = [TYPES.get(code, code), int(e["jet"][p]), r(near, 0), r(height, 0), r(speed, 0), r(dt, 0), r(share),
               r(note, 1), r(np.column_stack([when[:m] - begin - lines.SIDE, pitch[:m]]), 1)]
        if share > out.get(p, [0] * 7)[6]:
            out[p] = row
    return sorted(out.values(), key=lambda v: -v[6])[:5]


# ---- random planes of the day ----------------------------------------------------------------------------------------

def crowd(search):
    """crowd.bin: the curves of CROWD random planes of the day, drawn as match.luck() draws them and as likely as each
    is to be heard: pitch in rows (x 100) every 6 s from 102 s before the steepest moment to 102 s after."""
    day, s, rng = search.day, search.sky, np.random.default_rng(5)
    t, out = np.arange(-102, 103, 6.0), []
    pitch, when = np.empty(200), np.empty(200)
    while len(out) < CROWD:
        i, off = int(rng.integers(0, len(day.t))), rng.uniform(-7000, 7000)
        v = math.hypot(day.vx[i], day.vy[i])
        if not (60 < day.above[i] < 7000 and v > 15):
            continue
        y = day.y[i] - off * day.vx[i] / v
        x = day.x[i] + off * day.vy[i] / v / units.cos_lat(y)
        ear = ground.ear_height(y, x, s.ground)
        m, near, _, height, _, _, _ = match.curve(s, i, y, x, ear, day.t[i] - 330, day.t[i] + 330, pitch, when)
        if m < 10 or near > 1.05 * math.hypot(off, day.h[i] - ear):
            continue
        chance = match.odds(near, height, v)
        if chance < -2.5 or rng.random() * 220 * (1 + math.exp(-chance)) > v:     # planes seldom heard pass seldom
            continue
        p, w = pitch[:m], when[:m]
        fall = (p[:-4] - p[4:]) / (w[4:] - w[:-4])
        fall[np.abs(w[2:-2] - day.t[i]) > 90] = -1
        middle = w[2 + int(np.argmax(fall))]
        if w[0] > middle - 102 or w[-1] < middle + 102:
            continue
        out.append(np.interp(t, w - middle, p))
    save("crowd.bin", np.clip(np.round(np.array(out) * 100), -32768, 32767).astype("<i2").tobytes())


# ---- what the search left --------------------------------------------------------------------------------------------

def on_map(y, x):
    lat, lon = units.to_degrees(np.asarray(y), np.asarray(x))
    return albers(lat, lon)


def near_town(lat, lon):
    """The nearest town of a short list, and how far it is (km)."""
    east = math.cos(math.radians(lat))
    far = {name: units.M_LAT / 1000 * math.hypot(a - lat, (b - lon) * east) for name, (a, b) in TOWNS.items()}
    name = min(far, key=far.get)
    return name, r(far[name], 0)


def account(search, places, k):
    """One place's account: what each plane that explains a line earns, and what each plane that nobody heard costs.
    `who` numbers the aircraft of the place. A curve is what one would hear: ln(pitch / own note) x 100, every 12 s from
    72 s before the plane is heard closest to 72 s after."""
    day, s, p = search.day, search.sky, places.take(slice(k, k + 1))
    y, x, start = p.y[0], p.x[0], p.start[0]
    lat, lon = units.to_degrees(y, x)
    ear, cl, earns, costs, who = ground.ear_height(y, x, s.ground), units.cos_lat(y), [], [], {}
    pitch, when, grid = np.empty(200), np.empty(200), np.arange(-72, 73, 12.0)

    def row(i, *more):
        far = math.sqrt(((s.x[i] - x) * cl) ** 2 + (s.y[i] - y) ** 2 + (s.h[i] - ear) ** 2)
        at, plane = s.t[i] + far / units.SOUND, int(day.plane[s.flight[i]])
        m = match.curve(s, i, y, x, ear, at - 130, at + 130, pitch, when)[0]
        curve = np.interp(grid, when[:m] - at, pitch[:m] * units.BIN * 100, np.nan, np.nan)
        curve = [None if math.isnan(v) else r(v, 0) for v in curve]
        return [type_of(day, plane), r(far, 0), r(s.h[i] - ear, 0), r(math.hypot(s.vx[i], s.vy[i]), 0),
                r(at - start, 0), *more, who.setdefault(plane, len(who) + 1), curve]
    for j in np.flatnonzero(p.sample[0] >= 0):
        earns.append([int(j) + 1, *row(p.sample[0, j], r(p.share[0, j]), r(p.worth[0, j]))])
    silent, chance, cost, _ = solve.unheard(s, y, x, start, search.length, p.sample[0], search.kept)
    for i, c in zip(silent, chance):
        costs.append(row(i, r(1 / (1 + math.exp(-c))), r(-match.silence(c, search.kept))))
    a, b = on_map(y, x)
    town, away = near_town(lat, lon)
    return {"rank": k + 1, "x": r(a, 1), "y": r(b, 1), "lat": r(lat), "lon": r(lon), "town": town, "km": away,
            "start": r(start, 0),
            "points": r(p.value[0], 3), "earns": earns, "silent": sorted(costs, key=lambda v: v[6]), "cost": r(cost, 3)}


def left(search):
    """places.json: the places that were kept, the accounts of some of them, and what each step left; rain.bin and
    rain.webp: the places where two planes agree, (x + 20) * 60, (y + 20) * 60 on the map and start / 2; land.bin: the
    points around the microphone."""
    count, found, places, v = searched(search)
    x, y = on_map(places.y, places.x)
    bits = ((places.sample >= 0) * 2 ** np.arange(places.sample.shape[1])).sum(1)
    away = np.hypot((places.x - X0) * units.cos_lat(Y0), places.y - Y0)
    a, b = on_map(found.y, found.x)
    # some of the whole day's, some that begin within half an hour of the right start, all within five minutes of it
    rng, late = np.random.default_rng(4), np.abs(found.start - START)
    some = [rng.permutation(len(a))[:RAIN[0]], rng.permutation(np.flatnonzero(late <= 1800))[:RAIN[1]],
            np.flatnonzero(late <= 300)]
    drops = [len(i) for i in some]
    some = np.concatenate(some)
    points = np.column_stack([(a[some] + 20) * 60, (b[some] + 20) * 60, found.start[some] / 2])
    save("rain.bin", np.clip(points, 0, 65535).round().astype("<u2").tobytes())
    cells, on = np.zeros((305, 488)), (a >= 0) & (a < 976) & (b >= 0) & (b < 610)
    np.add.at(cells, ((b[on] / 2).astype(int), (a[on] / 2).astype(int)), 1)
    image("rain.webp", grey(np.log1p(cells), 0, math.log1p(60)), 80)

    # how luck falls off, as in verdict.by_luck: k (1 + (points - floor) / width) ** -power wrong places
    best = np.sort(v.wrong)[::-1][:verdict.TAIL + 1]
    k = len(best) - 1
    earned = np.argsort(places.unheard - places.value)           # the most first, before silent planes cost anything
    chosen = sorted({*range(ACCOUNTS), *earned[:12].tolist(), *(rank - 1 for rank in TOLD)})
    landscape(search, places)
    day = search.day
    return {
        "counts": {"aircraft": len(day.icao), "planes": len(np.unique(day.plane)), "flights": len(day.first),
                   "positions": len(day.t), "spots": ground.ROWS * ground.COLUMNS, "pairs": count["pairs"],
                   "votes": count["votes"], "agree": len(found.y), "kept": len(found.parts[0]),
                   "places": len(places), "lines": np.bincount((places.sample >= 0).sum(1)).tolist(),
                   "random": match.PLANES, "rain": drops,
                   "within": {str(h): int((np.abs(found.start - START) <= h).sum()) for h in WITHIN}},
        "hours": np.histogram(found.start, 96, (0, 86400))[0].tolist(),
        "answer": {"points": r(places.value[0]), "start": r(places.start[0], 1), "off": r(away[0], 0),
                   "east": r((places.x[0] - X0) * units.cos_lat(Y0), 0), "north": r(places.y[0] - Y0, 0),
                   "luck": float(f"{v.luck:.3g}"), "lead": r(v.lead), "outcome": v.outcome},
        "tail": {"floor": r(best[-1], 3), "k": k, "width": r((best - best[-1]).sum() + verdict.THEORY, 3),
                 "power": k + verdict.THEORY},
        # x, y on the map, points, lines explained (bit j: line j + 1), start (s), what silent planes cost, how many
        # of those should have been heard more likely than not
        "places": [[r(p, 1), r(q, 1), r(w, 3), int(m), r(s, 0), r(u, 3), int(n)] for p, q, w, m, s, u, n in zip(
            x, y, places.value, bits, places.start, places.unheard, places.passes)],
        "accounts": [account(search, places, i) for i in chosen],
    }


GRID = (-18_000, -14_000, 400, 91, 71)         # m: west, south, step, columns, rows
CLOCKS = (-3.0, -1.0, 1.0, 3.0)                # s


def landscape(search, places):
    """land.bin: what each of the five planes is worth at every place around the microphone, for four clock errors:
    [plane, clock, row from the south, column], points x 12."""
    heard, s = match.as_arrays(search.lines), search.sky
    west, south, step, columns, rows = GRID
    order, samples = sorted(PLANES, key=PLANES.get), five(search, places)
    out = np.zeros((len(order), len(CLOCKS), rows, columns), np.uint8)
    pitch, when, on, count = np.empty(200), np.empty(200), np.empty((4, 200)), np.empty(420)
    for v in range(rows):
        y = Y0 + south + v * step
        for u in range(columns):
            x = X0 + (west + u * step) / units.cos_lat(y)
            ear = ground.ear_height(y, x, s.ground)
            for a, line in enumerate(order):
                j = line - 1
                for b, late in enumerate(CLOCKS):
                    begin = places.start[0] + late + heard.middle[j] - lines.SIDE
                    value, chance, *_ = solve._judge(
                        s, heard, search.tables, search.notes, j, samples[a], y, x, ear, begin, 9, pitch, when, on,
                        count)
                    value -= math.log1p(math.exp(chance))
                    out[a, b, v, u] = min(255, max(0, round(12 * value)))
    save("land.bin", out.tobytes())


# ---- the same search with fewer planes in the sky --------------------------------------------------------------------

def fewer(search):
    """The whole search for each of the 32 ways to take some of the five planes away: a plane that didn't fly has no
    line in the recording and no flight in the data. Three times: with nothing but the date, with the start known to
    half an hour, and to 15 s. For each run: the verdict's first letter; where the right place came among all, 0: it
    wasn't found; its points, how far off it is (m) and what each of the five planes adds to them; luck; the 51 best
    wrong places. `best`: what the planes would add if the program had begun to solve at the microphone."""
    places, order = searched(search)[2], [line - 1 for line in sorted(PLANES, key=PLANES.get)]
    first, end = (e[search.sky.flight[five(search, places)]] for e in (search.day.first, search.day.end))
    everything, height = search.lines, search.sky.h.copy()
    seconds, pitches = kept("luck", None)
    kinds = np.array([kind_of(str(t), str(s)) for t, s in zip(search.day.type, search.day.shape)])
    windows = {"15 s": [(START - 15, START + 15)], "30 min": [(START - 1800, START + 1800)], "date": run.WHOLE_DAY}

    def without(flew):
        """The search in which only these of the five planes flew."""
        stay = [j for j in range(len(everything)) if j not in order or order.index(j) in flew]
        s, h = copy.copy(search), height.copy()
        s.found, s.lines = {}, [everything[j] for j in stay]
        s.tables = match.worth(seconds[:, stay], search.length, search.kept)
        s.notes = match.note_tables(search.day, kinds, search.sky.kind, s.lines, pitches[stay])
        for k in range(5):
            if k not in flew:
                h[first[k]:end[k]] = 1e6
        s.sky = search.sky._replace(h=h)
        return s, stay

    def right(p, stay):
        """Which of the places is the microphone's, -1: none, and what each of the five planes adds to its points."""
        away = np.hypot((p.x - X0) * units.cos_lat(Y0), p.y - Y0)
        near = np.flatnonzero((away < 2000) & (np.abs(p.start - START) < 60))
        n, adds = int(near[0]) if len(near) else -1, [0.0] * 5
        for k, j in enumerate(order):
            i = p.sample[n, stay.index(j)] if n >= 0 and j in stay else -1
            if first[k] <= i < end[k]:
                adds[k] = float(p.worth[n, stay.index(j)])
        return n, adds

    def one(flew, starts):
        s, stay = without(flew)
        judged = s.answer(starts)
        p, v = judged.places, judged.verdict
        n, adds = right(p, stay)
        return {"outcome": v.outcome, "luck": v.luck, "lead": v.lead, "rank": n + 1, "adds": adds,
                "points": float(p.value[n]) if n >= 0 else None,
                "off": float(math.hypot((p.x[n] - X0) * units.cos_lat(Y0), p.y[n] - Y0)) if n >= 0 else None,
                "wrong": np.sort(v.wrong)[::-1], "best": float(p.value[0]) if len(p) else 0.0}

    def begun_there(flew):
        s, stay = without(flew)                        # it begins 500 m further north too, less than 8 km from all five
        here = sweep.Candidates(Y0 + np.array([0, 500]), np.full(2, X0), np.full(2, float(START)), np.ones(2),
                                [np.arange(2)])
        p, = solve.solve(s.sky, s.lines, s.tables, s.notes, here, run.WHOLE_DAY[0], s.length, CORES, kept=s.kept)
        return right(p, stay)[1]
    ways, out = [[k for k in range(5) if n >> k & 1] for n in range(32)], {}
    for name, starts in windows.items():
        out[name] = []
        for n, flew in enumerate(ways):
            v = kept(f"fewer-{name.replace(' ', '')}-{n}", lambda f=flew, w=starts: one(f, w))
            luck = v["luck"] if math.isfinite(v["luck"]) else None
            points, off = v["points"] and r(v["points"]), v["off"] and r(v["off"], 0)
            out[name].append([v["outcome"][0], v["rank"], points, off, r(v["adds"]), luck and float(f"{luck:.5g}"),
                              r(v["wrong"][:51])])
    out["best"] = [r(begun_there(flew)) for flew in ways]
    return out


def main():
    global WORK
    data, parts = Path(sys.argv[1]).resolve(), sys.argv[2:]
    os.environ["FLYLOC_DATA"] = str(data)
    WORK = data / "how"
    WORK.mkdir(exist_ok=True)
    wanted = lambda name: not parts or name in parts
    if wanted("sound"):
        save("heard.json", sound())
    if not {"sky", "crowd", "places", "fewer"}.isdisjoint(parts or ["sky"]):
        search = searching(data)
        if wanted("sky"):
            save("lines.json", sky(data, search, searched(search)[2])[0])
        if wanted("crowd"):
            crowd(search)
        if wanted("places"):
            save("places.json", left(search))
        if wanted("fewer"):
            save("fewer.json", fewer(search))


if __name__ == "__main__":
    main()
