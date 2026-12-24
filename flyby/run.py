"""One recording from sound to answer: every step in order, each with a line that says what came out of it."""
import datetime as dt
import json
import math
import time

import numba
import numpy as np

from . import VERSION, engines, flights, ground, lines, listen, match, report, solve, sweep, verdict
from .units import EAST, NORTH, SOUTH, WEST, to_degrees, to_map

MIDNIGHT = 86_400.0
WHOLE_DAY = [(0.0, MIDNIGHT)]
FEW = 120.0                    # s of allowed starts: up to this, spots where only one plane fits are looked at as well
AROUND = 1800.0                # s: when luck can't be judged by the allowed starts, those so close to them help out
EDGE = 10.0                    # s: a place that fits best at a start just outside the allowed ones is found as well


class Steps:
    """Says what each step does and what came out of it, and keeps the times: [[name, does, result, seconds], ...]."""

    def __init__(self):
        self.done, self.since = [], 0.0

    def begin(self, name, does):
        self.done.append([name, does, "", 0.0])
        self.since = time.time()
        print(f"\n{does} ...", flush=True)

    def end(self, result):
        self.done[-1][2:] = result, round(time.time() - self.since, 1)
        print(f"  {result}  ({self.done[-1][3]:.0f} s)", flush=True)


def _windows(starts):
    """Stretches of allowed starts, cut to the day, overlapping ones joined."""
    out = []
    for a, b in sorted(starts):
        a, b = max(0.0, a), min(MIDNIGHT, b)
        if a > b:
            continue
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _room(windows):
    """How many seconds of starts the windows let in."""
    return sum(b - a + 2 * EDGE for a, b in windows)


def clock(s):
    """Seconds since midnight as hh:mm:ss."""
    return f"{int(s) // 3600:02d}:{int(s) // 60 % 60:02d}:{int(s) % 60:02d}"


def _text(windows):
    return "starts " + ", ".join(f"{clock(a)}-{clock(b)}" for a, b in windows)


class Search:
    """The flights of the day and the fly-overs of the recording, ready to be compared. Of the fly-overs only the
    strongest are looked at; kept: which part of them all that is."""

    def __init__(self, day, land, heard, length, cores, area=None):
        self.day, self.length, self.cores, self.area = day, length, cores, area
        self.lines, self.kept = heard[:lines.MOST], min(1.0, lines.MOST / len(heard))
        kind = np.array([engines.kind_of(str(t), str(s)) for t, s in zip(day.type, day.shape)], np.int8)[day.plane]
        self.sky = match.Sky(day.flight, day.t, day.y, day.x, day.h, day.vy, day.vx, day.vz, day.order, day.cell_start,
                             day.cell_t, land, kind)
        self.notes = match.engine_worth(day, kind)
        self.tables = match.worth(match.luck(day, self.sky, match.as_arrays(self.lines)), length, self.kept)

    def places(self, windows, need, area):
        """The best places for the starts in the windows, best first. need: fly-overs that must fit in the sweep. area:
        where to look, None: in the whole country."""
        found = []
        for w in windows:
            c = sweep.sweep(self.day, self.sky, self.lines, self.tables, self.notes, w, self.length, need, self.cores,
                            area, self.kept)
            found.append(solve.solve(self.sky, self.lines, self.tables, self.notes, c, w, self.length, self.cores,
                                     kept=self.kept))
        return solve.join(found)

    def answer(self, windows):
        """The best places for the starts in the windows, best first, the verdict on them, and what else was searched to
        judge luck by, in words. A narrow question may leave too few wrong places for that. Then the hours around are
        searched as well, further and further, and the allowed part of the luck found there counts. If that doesn't
        settle it for an area, the whole country is searched: a part of it holds no more luck than all of it. So an
        area never makes the answer worse."""
        need, reach, wide, more = 1 if sum(b - a for a, b in windows) <= FEW else 2, AROUND, windows, ""
        places = self.places(windows, need, self.area)
        v = verdict.decide(self, places, need)
        if not len(places) or places.value[0] <= 0:
            return places, v, more
        while len(v.wrong) <= verdict.TAIL and wide != WHOLE_DAY:
            wide = _windows([(a - reach, b + reach) for a, b in windows])
            v = verdict.decide(self, places, need, self.places(wide, need, self.area), _room(windows) / _room(wide))
            reach, more = 4 * reach, f"{_text(wide)}, of which the allowed part counts"
        if self.area and v.outcome != verdict.LOCATED:
            whole = verdict.decide(self, places, need, self.places(windows, need, None))
            if not v.luck <= whole.luck:                         # nan, too few places to tell, is no answer either
                v, more = whole, "the whole country, because a part of it holds no more luck than all of it"
        return places, v, more


def locate(audio, date, data, folder, starts=None, area=None, cores=None):
    """Finds where and when a recording was made, writes outcome.json and the report into `folder`, and returns the
    outcome. starts: the allowed starts, [(from, to), ...] in s since the date's midnight UTC; None: the whole day.
    area: (south, west, north, east) in degrees, to search only there. cores: how many to use, None: all."""
    all_cores, steps = numba.config.NUMBA_NUM_THREADS, Steps()
    cores = min(cores or all_cores, all_cores)
    numba.set_num_threads(cores)
    windows = _windows(starts or WHOLE_DAY)
    if not windows:
        raise ValueError(f"the start time is not on {date} (UTC)")
    asked = dict(starts=[list(w) for w in windows] if starts else None, area=list(area) if area else None)
    if area:
        if area[2] < SOUTH or area[0] > NORTH or area[3] < WEST or area[1] > EAST:
            raise ValueError("the area lies outside the lower 48 states")
        y, x = to_map(np.array([area[0], area[2]]), np.array([area[1], area[3]]))
        area = (y[0], x[0], y[1], x[1])

    steps.begin("listen", "Listening")
    sound = listen.read(audio)
    length = len(sound) / listen.RATE
    picture = listen.picture(sound)
    del sound
    steps.end(f"{length / 60:.0f} minutes of sound drawn as a picture: {listen.PITCHES} pitches, two columns a second")

    steps.begin("lines", "Looking for planes that pass: lines in the picture that fall")
    heard = lines.find(picture)
    steps.end(f"{len(heard)} fly-overs heard" + (f", the {lines.MOST} clearest are used" if len(heard) > lines.MOST
                                                 else ""))
    for n, x in enumerate(heard[:lines.MOST], 1):
        s = np.flatnonzero(x.strength)
        note = f", note {x.spacing:.0f} Hz" if x.spacing > 0 else ""
        print(f"    {n:2d}. at {int(x.t) // 60}:{int(x.t) % 60:02d}, followed for {s[-1] - s[0]} s{note}")
    if not heard:
        return _finish(folder, steps, audio, date, asked, verdict.nothing("no plane can be heard passing"), None)

    steps.begin("flights", f"Reading every flight of {date} over the lower 48 states")
    land = ground.load(data)
    day = flights.load(data, date, land)
    steps.end(f"{len(day.first):,} flights of propeller planes, helicopters and planes of unknown type")

    steps.begin("luck", "Measuring luck: random planes of the day against every fly-over")
    search = Search(day, land, heard, length, cores, area)
    steps.end(f"{match.PLANES:,} random planes tried")

    between = "" if windows == WHOLE_DAY else ", " + _text(windows)
    where = "in the area" if area else "of the country"
    steps.begin("search", f"Trying every plane at every spot {where}, one spot every 500 m{between}")
    places, v, more = search.answer(windows)
    steps.end(f"{len(places):,} places kept, best first" + (f"; luck judged by {more}" if more else ""))
    evidence = report.Evidence(search, picture, places, len(heard), v.wrong, more)
    return _finish(folder, steps, audio, date, asked, v, evidence)


def _finish(folder, steps, audio, date, asked, v, evidence):
    """Writes what came out: outcome.json (the answer in short) and report/index.html (all of it)."""
    folder.mkdir(parents=True, exist_ok=True)
    out = dict(engine=f"flyby {VERSION}", audio=audio.name, date=date, **asked, outcome=v.outcome, reason=v.reason,
               luck=v.luck if math.isfinite(v.luck) else None, compared_with=len(v.wrong), lead=v.lead, places=[],
               guess=None)
    if evidence:
        places = [_place(evidence.places, i, date) for i in v.rivals]
        out["guess"] = places[0] if places else None
        out["places"] = places if v.outcome != verdict.NOT_LOCATED else []
    out["line"] = line(out)
    steps.begin("report", "Writing the report")
    page = report.write(folder / "report", out, evidence, steps.done[:-1])
    steps.end(str(page))
    out["seconds"] = {name: s for name, _, _, s in steps.done}
    (folder / "outcome.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def _place(places, i, date):
    lat, lon = to_degrees(places.y[i], places.x[i])
    start = dt.datetime.fromisoformat(date) + dt.timedelta(seconds=round(float(places.start[i])))
    return dict(lat=round(float(lat), 5), lon=round(float(lon), 5), start_utc=start.strftime("%Y-%m-%d %H:%M:%S"),
                value=round(float(places.value[i]), 1), planes=int((places.sample[i] >= 0).sum()))


def line(out):
    """The outcome in one line."""
    def spot(p):
        return f"{p['lat']:.5f}, {p['lon']:.5f}"

    text, guess = f"{out['outcome']}: ", out["guess"]
    if out["outcome"] == verdict.LOCATED:
        return text + f"{spot(guess)}, recording started {guess['start_utc']} UTC ({out['reason']})"
    if len(out["places"]) > 1:
        more = "; ..." if len(out["places"]) > 3 else ""
        return text + f"{out['reason']} ({'; '.join(spot(p) for p in out['places'][:3])}{more})"
    return text + out["reason"] + (f" (best guess {spot(guess)}, started {guess['start_utc']} UTC)" if guess else "")
