"""One recording from sound to answer: every step in order, each with a line that says what came out of it.

locate() does it all. A program that has other clues, such as the mains hum or the birds, can use Recording itself. It
listens once, answers any number of questions, and writes the report for the one that counts.
"""
import datetime as dt
import json
import math
import time
from dataclasses import dataclass, replace

import numba
import numpy as np

from . import (
    VERSION,
    ahead,
    engines,
    files,
    flights,
    ground,
    lines,
    listen,
    match,
    midnight,
    report,
    solve,
    sweep,
    verdict,
)
from . import area as areas
from .flights import MIDNIGHT
from .units import to_degrees

WHOLE_DAY = [(0.0, MIDNIGHT)]
FEW = 120.0                    # s of allowed starts: up to this, spots where only one plane fits are looked at as well
AROUND = 1800.0                # s: when luck can't be judged by the allowed starts, those so close to them help out
EDGE = 10.0                    # s: a place that fits best at a start just outside the allowed ones is found as well
LATER = 300.0                  # s: the next day's flights are used until so long after the recording, for whole curves
HALF_DAY = 43_200.0            # s of allowed starts: from this on the next day's flights aren't fetched


class Steps:
    """Says what each step does and what came out of it, and keeps the times: [[name, does, result, seconds], ...]."""

    def __init__(self):
        self.done, self.since = [], 0.0

    def begin(self, name, does):
        n = 1 + sum(done[0].split()[0] == name for done in self.done)
        self.done.append([f"{name} {n}" if n > 1 else name, does, "", 0.0])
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


@dataclass
class Question:
    """What is known besides the date. question() makes it."""
    windows: list              # the allowed starts, [(from, to), ...] in s since the date's midnight UTC
    area: areas.Area           # the recording was made in it, None: unknown
    likely: areas.Area         # and probably in this one
    asked: dict                # all that as it was given, for outcome.json


def question(date, starts=None, area=None, state=None, likely=None):
    """The Question. starts: the allowed starts, [(from, to), ...] in s since the date's midnight UTC; None: the whole
    day. area: (south, west, north, east) in degrees, if the recording was made between these, or an area.Area. state:
    "NY" or "New York, CT", if it was made in that state or in one of those. likely: an area.Area with a trust below 1,
    in which it was probably made."""
    windows = _windows(starts or WHOLE_DAY)
    if not windows:
        raise ValueError(f"the start time is not on {date} (UTC)")
    if area and state:
        raise ValueError("give an area or a state, not both")
    if likely and not 0 < likely.trust < 1:
        raise ValueError("the trust in a likely area is a chance between 0 and 1")
    within = areas.states(state) if state else areas.box(*area) if isinstance(area, (tuple, list)) else area
    return Question(windows, within, likely, dict(
        starts=[list(w) for w in windows] if starts else None, area=area.name if area is within and area else area,
        state=within.name if state else None, likely=dict(name=likely.name, trust=likely.trust) if likely else None))


class Search:
    """The flights of the day and the fly-overs of the recording, ready to be compared. Of the fly-overs only the
    strongest are looked at; kept: which part of them all that is. also: more _parts() to look at in every sweep, for a
    program that asks many questions about the same starts."""

    def __init__(self, day, land, heard, length, cores):
        self.day, self.length, self.cores, self.found, self.also = day, length, cores, {}, {}
        self.lines, self.kept = heard[:lines.MOST], min(1.0, lines.MOST / len(heard))
        kinds = np.array([engines.kind_of(str(t), str(s)) for t, s in zip(day.type, day.shape)])
        kind = match.numbered(day, kinds)
        self.sky = match.Sky(day.flight, day.t, day.y, day.x, day.h, day.vy, day.vx, day.vz, day.order, day.cell_start,
                             day.cell_t, land, kind, day.plane)
        seconds, pitches = match.luck(day, self.sky, match.as_arrays(self.lines))
        self.notes = match.note_tables(day, kinds, kind, self.lines, pitches)
        self.tables = match.worth(seconds, np.diff(match.stretches(length)).sum(), self.kept)

    def places(self, windows, need, parts):
        """The best places for the starts in the windows, best first, in each of these _parts(): {name: Places}. need:
        fly-overs that must fit in the sweep."""
        found = self.found.setdefault((tuple(windows), need), {})
        if new := [name for name in parts if name not in found]:
            lists = []
            for w in windows:
                spots = sweep.sweep(self.day, self.sky, self.lines, self.tables, self.notes, w, self.length, need,
                                    self.cores, [parts[name] for name in new], self.kept)
                lists.append(solve.solve(self.sky, self.lines, self.tables, self.notes, spots, w, self.length,
                                         self.cores, kept=self.kept))
            found.update(zip(new, (solve.join(x) for x in zip(*lists))))
        return found

    def answer(self, windows, area=None, likely=None):
        """verdict.Judged for the starts in the windows. area and likely: as in Question. The whole country is searched
        in any case. It shows how far luck gets, of which the area has its share, and whether a place outside fits
        better. And the answer that comes out without the likely area is never kept back."""
        parts = _parts(area, likely) | self.also
        country = self._judged(windows, parts)

        def judged(*clue):
            """The answer in the area, and with what the likely area adds."""
            out = self._judged(windows, parts, area, *clue)
            if len(out.places):
                out.more += f"{', and ' if out.more else ''}{_counted(out, area, *clue[:1])}"
            if area:
                out.verdict = verdict.look_outside(self, out.verdict, out.places, country, area)
            return out

        out = judged() if area else country
        if likely and (points := _points(likely, area, country.verdict.among, out.verdict.among)):
            before, out = out, judged(likely, points)
            out.verdict = verdict.look_without(out.verdict, out.places, before, likely)
        return out

    def _judged(self, windows, parts, area=None, likely=None, points=None):
        """The answer with this much known. A narrow question may leave too few wrong places to judge luck by. Then the
        hours around are searched as well, further and further, and the allowed part of the luck found there counts.
        points: what the likely area adds."""
        need, reach, wide, more = 1 if sum(b - a for a, b in windows) <= FEW else 2, AROUND, windows, ""
        around = self.places(windows, need, parts)
        places = _pick(around, area, likely, points)
        parts = {name: holds for name, holds in parts.items() if not name[1]}     # luck is judged without likely areas
        while True:
            v = verdict.decide(self, places, need, around[None, None, None], _room(windows) / _room(wide),
                               around[area, None, None] if area else None, area)
            if len(v.wrong) > verdict.TAIL or wide == WHOLE_DAY or not len(places) or places.value[0] <= 0:
                return verdict.Judged(places, v, more, points)
            wide = _windows([(a - reach, b + reach) for a, b in windows])
            around = self.places(wide, need, parts)
            reach, more = 4 * reach, f"{_text(wide)}, of which the allowed part counts"


def _parts(area, likely):
    """What is searched by itself: the country, the area, and what of them lies in the likely area and what doesn't.
    {(area, likely, inside): what says which places lie in it, None: all}"""
    parts = {(None, None, None): None}
    if area:
        parts[area, None, None] = area.holds
    for inside in (True, False) if likely else ():
        parts[area, likely, inside] = lambda y, x, inside=inside: (
            (likely.holds(y, x) == inside) & (area is None or area.holds(y, x)))
    return parts


def _points(likely, area, country, wrong):
    """What a likely area adds to the points of the places in it (True) and outside (False). Points are ln(odds), so it
    is how much likelier the area makes them than luck does, which finds places wherever planes fly. country: the wrong
    places of the whole country, which show where. wrong: those in the area that was given besides, if there is one.
    None: it says nothing about where in that one. verdict.decide() takes as much from the luck as this adds, so both
    sides together get what luck has to give, and it isn't helped by an area that is wrong."""
    def share(places):                               # the best place may be a wrong one too, on either side of the edge
        return 0.5 if places is None else (likely.holds(places.y, places.x).sum() + 1) / (len(places) + 2)

    trust, held = likely.trust, share(country)
    if area:
        if areas.part(likely, area) in (0, 1):
            return None
        # a place in the likely area is so many times likelier than one outside it, here as in the whole country
        odds = trust / (1 - trust) * (1 - held) / held
        held = share(wrong)
        odds *= held / (1 - held)
        # but it is never surer here. If it is wrong, it may have missed narrowly, and then the place can well be here
        trust = min(odds / (1 + odds), max(trust, held))
        if trust == held:
            return None
    return {True: math.log(trust / held), False: math.log((1 - trust) / (1 - held))}


def _counted(judged, area, likely=None):
    """How much of the country's luck counts, in words."""
    share, where = judged.verdict.share, [area.name] if area else []
    if likely:
        inside = judged.places.extra[0] == judged.points[True]
        where = [f"a place {'in' if inside else 'outside'} {likely.name}", *where]
    much = f"of which {100 * share:.3g} % counts" if share <= 1 else f"counted {float(f'{share:.2g}'):g} times"
    return f"the whole country, {much} for {' in '.join(where)}"


def _pick(lists, area, likely, points):
    """The places of the area, or of the country, best first, with the points of the likely area."""
    if not likely:
        return lists[area, None, None]
    sides = [(lists[area, likely, inside], points[inside]) for inside in (True, False)]
    return solve.distinct(solve.join([replace(p, extra=np.full(len(p), more)) for p, more in sides]))


@dataclass
class Answer:
    """The answer to one Question."""
    outcome: dict              # as in outcome.json, but for the notes and the times
    evidence: report.Evidence  # None if no plane was heard


class Recording:
    """A recording that was listened to. The flights are read for the first question; those of a new date are got ready
    during the listening. audio: the file, or a list of files from one device in one place, which are one recording with
    holes; the date and every start are those of the first one. began: when each of these files began by the device's
    clock, datetimes, None: the files say it. cores: how many to use, None: all."""

    def __init__(self, audio, date, data, cores=None, began=None):
        all_cores, self.steps = numba.config.NUMBA_NUM_THREADS, Steps()
        self.cores = min(cores or all_cores, all_cores)
        numba.set_num_threads(self.cores)
        self.date, self.data, self.search, self.late, self.also = date, data, None, False, {}
        self.ahead = ahead.start(data, date, self.cores)

        self.steps.begin("listen", "Listening")
        paths = audio if isinstance(audio, list) else [audio]
        line, says = files.line_up(paths, [listen.read(path) for path in paths], began)
        pieces = files.pieces(line)
        self.sound = [(begun, begun + len(x) / listen.RATE) for begun, x in pieces]      # what is listened to, s
        self.files = [(path.name, after) for path, after, _ in line if any(a <= after < b for a, b in self.sound)]
        self.audio = ", ".join(path.name + ("" if (path.name, after) in self.files else " (too short, left out)")
                               for path, after, _ in line)
        if len(line) > 1:
            self._tell(line, says)
        self.pictures = [listen.picture(x) for _, x in pieces]
        heard, self.end = sum(b - a for a, b in self.sound), self.sound[-1][1]
        self.steps.end(f"{heard / 60:.0f} minutes of sound"
                       + (f" within {self.end / 60:.0f} minutes" if len(line) > 1 else "")
                       + f" drawn as a picture: {listen.PITCHES} pitches, two columns a second")
        del line, pieces

        self.steps.begin("lines", "Looking for planes that pass: lines in the picture that fall")
        self.lines = lines.together([(lines.find(p), a, b - a) for p, (a, b) in zip(self.pictures, self.sound)])
        self.steps.end(f"{len(self.lines)} fly-overs heard"
                       + (f", the {lines.MOST} clearest are used" if len(self.lines) > lines.MOST else ""))
        for n, x in enumerate(self.lines[:lines.MOST], 1):
            s = np.flatnonzero(x.strength)
            note = f", note {x.spacing:.0f} Hz" if x.spacing > 0 else ""
            print(f"    {n:2d}. at {self._when(x.t)}, followed for {s[-1] - s[0]} s{note}")

    def _tell(self, line, says):
        """Prints when each file began, so that a wrong time can be seen. line, says: from files.line_up()"""
        for n, (path, after, sound) in enumerate(line, 1):
            print(f"    {n:2d}. {path.name}, {len(sound) / listen.RATE / 60:.0f} min"
                  + (f", began {clock(after)} after the first" if n > 1 else "")
                  + ("" if (path.name, after) in self.files else ", too short and left out"))
        if says:
            print(f"    {says} when they began. If that is wrong, give --began")

    def _when(self, t):
        """A moment of the recording, in words. t: s after its start"""
        name, after = [f for f in self.files if f[1] <= t or f is self.files[0]][-1]
        return f"{int(t - after) // 60}:{int(t - after) % 60:02d}" + (f" in {name}" if len(self.files) > 1 else "")

    def together(self, questions):
        """From now on each sweep looks for the areas of all these Questions at once. ask() gives the same answers, but
        many questions about the same starts then take hardly longer than one."""
        self.also = {k: v for q in questions for k, v in _parts(q.area, q.likely).items()}

    def prepare(self, q):
        """Reads the flights for a Question and measures luck among them, unless that was done for the last one and will
        do. ask() begins with it. A program that waits for another clue can call it before, with what it knows by then:
        only the allowed starts matter. If the recording may run past midnight UTC, the first flights of the next day
        are used as well. With the date alone, or half a day of allowed starts, that is unlikely, and it takes another
        download, so then they are left out."""
        may_be_late = q.windows[-1][1] + self.end > MIDNIGHT
        late = may_be_late and _room(q.windows) < HALF_DAY
        if self.search and late == self.late:
            return
        self.steps.begin("flights", f"Reading every flight of {self.date} over the lower 48 states")
        if self.ahead:
            self.ahead.wait()
            self.ahead = None
        land = ground.load(self.data)
        day, more = flights.load(self.data, self.date, land), ""
        if late:
            day, more = self._and_the_next(day, land)
        elif may_be_late:
            more = (f"; if the recording began after {clock(MIDNIGHT - self.end)}, say so with --start, and the "
                    "next day's are used too")
        self.steps.end(f"{len(day.first):,} flights of propeller planes, helicopters and planes of unknown type{more}")

        self.steps.begin("luck", "Measuring luck: random planes of the day against every fly-over")
        self.search, self.late = Search(day, land, self.lines, self.sound, self.cores), late
        self.steps.end(f"{match.PLANES:,} random planes tried")

    def _and_the_next(self, day, land):
        """The day and as much of the next one as the recording may hold, and in words what to know about that."""
        after = (dt.date.fromisoformat(self.date) + dt.timedelta(days=1)).isoformat()
        try:
            both = midnight.join(day, flights.load(self.data, after, land), MIDNIGHT + self.end + LATER)
        except (OSError, RuntimeError) as e:            # no archive, or one without a single plane
            return day, (f"; planes heard after midnight stay unexplained, because the flights of {after} can't be "
                         f"had: {e}")
        return both, f", those of {after} until {clock(self.end + LATER)} among them"

    def ask(self, q: Question):
        """The Answer. A second question costs only its own search, unless one of the two needs the next day too."""
        if not self.lines:
            return Answer(self._outcome(q, verdict.nothing("no plane can be heard passing")), None)
        self.prepare(q)
        self.search.also = self.also
        between = "" if q.windows == WHOLE_DAY else ", " + _text(q.windows)
        self.steps.begin("search", f"Trying every plane at every spot of the country, one spot every 500 m{between}")
        found = self.search.answer(q.windows, q.area, q.likely)
        self.steps.end(f"{len(found.places):,} places kept{f' in {q.area.name}' if q.area else ''}, best first"
                       + (f"; luck judged by {found.more}" if found.more else "")
                       + (f"; {q.likely.name} isn't used, because it says nothing about where in {q.area.name}"
                          if q.likely and q.area and not found.points else ""))
        evidence = report.Evidence(self.search, self.pictures, self.files, found.places, len(self.lines),
                                   found.verdict.wrong, found.more)
        return Answer(self._outcome(q, found.verdict, found), evidence)

    def _outcome(self, q, v, found=None):
        out = dict(engine=f"flyby {VERSION}", audio=self.audio, date=self.date, **q.asked, outcome=v.outcome,
                   reason=v.reason, luck=v.luck if math.isfinite(v.luck) else None, compared_with=len(v.wrong),
                   share=v.share, lead=v.lead, places=[], guess=None, outside=None)
        if found:
            places = [_place(found.places, i, self.date) for i in v.rivals]
            out["guess"] = places[0] if places else None
            out["places"] = places if v.outcome != verdict.NOT_LOCATED else []
            out["outside"] = _place(v.outside, 0, self.date) if v.outside else None
            if q.likely:
                inside, outside = (round(found.points[side], 1) if found.points else 0.0 for side in (True, False))
                out["likely"] = dict(q.asked["likely"], used=bool(found.points), points_inside=inside,
                                     points_outside=outside)
        return dict(out, line=line(out))

    def write(self, answer: Answer, folder, notes=()):
        """Writes the answer to `folder`, outcome.json (in short) and report/index.html (all of it), and returns the
        outcome. notes: sentences for the reader, such as where a clue came from."""
        folder.mkdir(parents=True, exist_ok=True)
        out = dict(answer.outcome, notes=list(notes), line=line(answer.outcome))

        def keep():
            out["seconds"] = {name: s for name, _, _, s in self.steps.done}
            (folder / "outcome.json").write_text(json.dumps(out, indent=1) + "\n")

        keep()                                         # first of all: nothing in the page shall cost the answer
        self.steps.begin("report", "Writing the report")
        page = report.write(folder / "report", out, answer.evidence, self.steps.done[:-1])
        self.steps.end(str(page))
        keep()                                         # now with the time that the page took
        return out


def locate(audio, date, data, folder, starts=None, area=None, cores=None, state=None, began=None):
    """Finds where and when a recording was made, writes outcome.json and the report into `folder`, and returns the
    outcome. audio, began, cores: see Recording. starts, area, state: see question()."""
    q = question(date, starts, area, state)
    recording = Recording(audio, date, data, cores, began)
    return recording.write(recording.ask(q), folder)


def _place(places, i, date):
    lat, lon = to_degrees(places.y[i], places.x[i])
    start = dt.datetime.fromisoformat(date) + dt.timedelta(seconds=round(float(places.start[i])))
    return dict(lat=round(float(lat), 5), lon=round(float(lon), 5), start_utc=start.strftime("%Y-%m-%d %H:%M:%S"),
                value=round(float(places.points[i]), 1), planes=int((places.sample[i] >= 0).sum()))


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
        return text + (f" (with all that was given: {places})" if places else "")
    if len(out["places"]) > 1:
        return text + f"{out['reason']} ({places})"
    return text + out["reason"] + (f" (best guess {spot(guess)}, started {guess['start_utc']} UTC)" if guess else "")
