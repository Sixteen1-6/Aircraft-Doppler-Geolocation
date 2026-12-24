"""One recording from sound to answer: every step in order, each with a line that says what came out of it."""
import datetime as dt
import json
import math
import time

import numba
import numpy as np

from . import VERSION, engines, flights, ground, lines, listen, match, report, solve, sweep, verdict
from . import area as areas
from .units import to_degrees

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
    strongest are looked at; kept: which part of them all that is. area: the area.Area where the recording was made, if
    that is known."""

    def __init__(self, day, land, heard, length, cores, area=None):
        self.day, self.length, self.cores, self.area, self.found = day, length, cores, area, {}
        self.lines, self.kept = heard[:lines.MOST], min(1.0, lines.MOST / len(heard))
        kind = np.array([engines.kind_of(str(t), str(s)) for t, s in zip(day.type, day.shape)], np.int8)[day.plane]
        self.sky = match.Sky(day.flight, day.t, day.y, day.x, day.h, day.vy, day.vx, day.vz, day.order, day.cell_start,
                             day.cell_t, land, kind)
        self.notes = match.engine_worth(day, kind)
        self.tables = match.worth(match.luck(day, self.sky, match.as_arrays(self.lines)), length, self.kept)

    def places(self, windows, need):
        """The best places for the starts in the windows, best first: in the whole country, and in the area (None if
        there is none). need: fly-overs that must fit in the sweep."""
        asked = (tuple(windows), need)
        if asked not in self.found:
            parts, found = [None, self.area.holds] if self.area else [None], []
            for w in windows:
                spots = sweep.sweep(self.day, self.sky, self.lines, self.tables, self.notes, w, self.length, need,
                                    self.cores, parts, self.kept)
                found.append([solve.solve(self.sky, self.lines, self.tables, self.notes, c, w, self.length, self.cores,
                                          kept=self.kept) for c in spots])
            self.found[asked] = [solve.join(f) for f in zip(*found)] + [None] * (2 - len(parts))
        return self.found[asked]

    def answer(self, windows):
        """The best places for the starts in the windows, best first, the verdict on them, and what else was searched to
        judge luck by, in words. With an area the whole country is searched all the same. It shows how far luck gets, of
        which the area has its share, and whether a place outside fits better."""
        country, v, more = self._judged(windows)
        if not self.area:
            return country, v, more
        places, own, more = self._judged(windows, in_area=True)
        if len(places):
            more += (f"{', and ' if more else ''}the whole country, of which {100 * own.share:.3g} % counts for "
                     f"{self.area.name}")
        return places, verdict.look_outside(self, own, places, country, v), more

    def _judged(self, windows, in_area=False):
        """The answer for the whole country, or for the area by itself. A narrow question may leave too few wrong places
        to judge luck by. Then the hours around are searched as well, further and further, and the allowed part of the
        luck found there counts."""
        need, reach, wide, more = 1 if sum(b - a for a, b in windows) <= FEW else 2, AROUND, windows, ""
        country, own = self.places(windows, need)
        places = own if in_area else country
        v = verdict.decide(self, places, need, country, 1.0, own if in_area else None)
        while len(v.wrong) <= verdict.TAIL and wide != WHOLE_DAY and len(places) and places.value[0] > 0:
            wide = _windows([(a - reach, b + reach) for a, b in windows])
            country, own = self.places(wide, need)
            v = verdict.decide(self, places, need, country, _room(windows) / _room(wide), own if in_area else None)
            reach, more = 4 * reach, f"{_text(wide)}, of which the allowed part counts"
        return places, v, more


def locate(audio, date, data, folder, starts=None, area=None, cores=None, state=None):
    """Finds where and when a recording was made, writes outcome.json and the report into `folder`, and returns the
    outcome. starts: the allowed starts, [(from, to), ...] in s since the date's midnight UTC; None: the whole day.
    area: (south, west, north, east) in degrees, if it was made between these. cores: how many to use, None: all. state:
    "NY" or "New York, CT", if it was made in that state or in one of those."""
    all_cores, steps = numba.config.NUMBA_NUM_THREADS, Steps()
    cores = min(cores or all_cores, all_cores)
    numba.set_num_threads(cores)
    windows = _windows(starts or WHOLE_DAY)
    if not windows:
        raise ValueError(f"the start time is not on {date} (UTC)")
    if area and state:
        raise ValueError("give an area or a state, not both")
    within = areas.states(state) if state else areas.box(*area) if area else None
    asked = dict(starts=[list(w) for w in windows] if starts else None, area=list(area) if area else None,
                 state=within.name if state else None)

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
    search = Search(day, land, heard, length, cores, within)
    steps.end(f"{match.PLANES:,} random planes tried")

    between = "" if windows == WHOLE_DAY else ", " + _text(windows)
    steps.begin("search", f"Trying every plane at every spot of the country, one spot every 500 m{between}")
    places, v, more = search.answer(windows)
    steps.end(f"{len(places):,} places kept{f' in {within.name}' if within else ''}, best first"
              + (f"; luck judged by {more}" if more else ""))
    evidence = report.Evidence(search, picture, places, len(heard), v.wrong, more)
    return _finish(folder, steps, audio, date, asked, v, evidence)


def _finish(folder, steps, audio, date, asked, v, evidence):
    """Writes what came out: outcome.json (the answer in short) and report/index.html (all of it)."""
    folder.mkdir(parents=True, exist_ok=True)
    out = dict(engine=f"flyby {VERSION}", audio=audio.name, date=date, **asked, outcome=v.outcome, reason=v.reason,
               luck=v.luck if math.isfinite(v.luck) else None, compared_with=len(v.wrong), share=v.share, lead=v.lead,
               places=[], guess=None, outside=None)
    if evidence:
        places = [_place(evidence.places, i, date) for i in v.rivals]
        out["guess"] = places[0] if places else None
        out["places"] = places if v.outcome != verdict.NOT_LOCATED else []
        out["outside"] = _place(v.outside, 0, date) if v.outside else None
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

    text, guess, places = f"{out['outcome']}: ", out["guess"], "; ".join(spot(p) for p in out["places"][:3])
    if len(out["places"]) > 3:
        places += "; ..."
    if out["outcome"] == verdict.LOCATED:
        return text + f"{spot(guess)}, recording started {guess['start_utc']} UTC ({out['reason']})"
    if other := out.get("outside"):
        text += f"{out['reason']}: {spot(other)}, started {other['start_utc']} UTC"
        return text + (f" (within what was given: {places})" if places else "")
    if len(out["places"]) > 1:
        return text + f"{out['reason']} ({places})"
    return text + out["reason"] + (f" (best guess {spot(guess)}, started {guess['start_utc']} UTC)" if guess else "")
