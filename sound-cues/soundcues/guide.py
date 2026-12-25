"""./locate with hints from the recording itself: the mains hum, the birds, or both.

The search is asked up to two questions. The plain one knows what the person said. When the hum tells the time, the
other one tries only the starts and the part of the country that the hum allows, where luck gets few tries. The birds'
region counts in both. Every hint can be wrong, so a place that the planes are sure of without them is always named.
PROTOCOL.md has the rules, fixed before they were measured.
"""
from __future__ import annotations

import datetime as dt
import functools
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import numpy as np

from flyby import run
from flyby.area import Area
from flyby.units import EAST, NORTH, SOUTH, WEST, to_map

from . import hints

SAME = 2000.0             # m: places closer than this are one
AT_ONCE = 30.0            # s: starts closer than this are one, as wide as the hum's window
LOCATED, AMBIGUOUS, NOT_LOCATED = SURENESS = "located", "ambiguous", "not located"


def locate(audio, date, data, folder, starts=None, area=None, cores=None, state=None, hum=False, birds=None):
    """Like locate() in flyby/run.py, with hints. hum: use the mains hum. birds: the sound to hear birds in, None: don't
    use them."""
    given = run.question(date, starts, area, state)
    with ThreadPoolExecutor() as beside:                           # while the search listens and reads the flights
        hearing = {}
        if hum:
            hearing["hum"] = beside.submit(hints.from_hum, audio, date, data)
        if birds:
            hearing["birds"] = beside.submit(hints.from_birds, birds, date, data, folder / "birds")
        recording = run.Recording(audio, date, data, cores)
        if recording.lines:
            recording.prepare(given)
        waited = time.time()
        said = {name: hint.result() for name, hint in hearing.items()}
    for hint in said.values():
        print(f"locate: {hint.text}", flush=True)
    seconds = round(time.time() - waited, 1)
    answer, notes = settle(recording.ask, plan(date, given, said))
    out = recording.write(answer, folder, notes) | facts(said)
    out["seconds"] = {"hints": seconds} | out["seconds"]
    (folder / "outcome.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def facts(said):
    """What the hints add to outcome.json."""
    return {"hints": {name: dict(told=hint.told, text=hint.text, **hint.facts) for name, hint in said.items()}}


@dataclass
class Plan:
    """What the search is asked."""
    plain: run.Question        # what the person said, and the birds
    bare: run.Question         # what the person said
    hummed: run.Question       # what the hum allows of that, and the birds. None if the hum doesn't tell
    against: bool              # the hum contradicts the person: then it is asked by itself
    notes: list                # a sentence for each hint


def plan(date, given, said):
    """The Plan. given: the run.Question with what the person said. said: {"hum": Hint, "birds": Hint}, those that were
    asked for."""
    everywhere = to_map(*(m.ravel() for m in np.mgrid[SOUTH:NORTH:0.05, WEST:EAST:0.05]))
    allowed = given.area.holds(*everywhere) if given.area else True
    hum, birds, plain = said.get("hum"), said.get("birds"), given
    notes = {name: hint.text for name, hint in said.items()}
    if birds and birds.told:
        if (allowed & birds.area.holds(*everywhere)).any():
            likely = dict(name=birds.area.name, trust=birds.area.trust)
            plain = replace(given, likely=birds.area, asked=given.asked | dict(likely=likely))
        else:
            notes["birds"] += f" None of that is in {given.area.name}, so the birds were left out."
    if not (hum and hum.told):
        return Plan(plain, given, None, False, list(notes.values()))
    windows, within = _cut(given.windows, hum.window), hum.area
    against = not windows or not (allowed & hum.area.holds(*everywhere)).any()
    if against:
        notes["hum"] += " That contradicts what is known about the recording, so it could only object."
        windows = [hum.window]
    elif given.area:
        within = _both(given.area, hum.area)
    return Plan(plain, given, run.question(date, windows, within, likely=plain.likely), against, list(notes.values()))


def settle(ask, plan):
    """The run.Answer that counts, and the sentences to go with it. ask: Recording.ask, or what stands in for it."""
    plain = ask(plan.plain)
    if plan.hummed is None:
        return plain, plan.notes
    bare = ask(plan.bare) if plan.plain.likely else plain
    answer, changes, other = combine(plain, bare, ask(plan.hummed), plan.against)
    note = [f"Without the hum the best guess would be {other['lat']:.5f}, {other['lon']:.5f}, started "
            f"{other['start_utc']} UTC."] if other else []
    return run.Answer(answer.outcome | changes, answer.evidence), plan.notes + note


def combine(plain, bare, hummed, against=False):
    """The run.Answer that counts, what must be changed in its outcome, and another best guess worth naming, if there is
    one. plain, bare, hummed: the answers to the questions of a Plan. against: nobody can tell whether the hum is wrong
    or what the person said. Then the plain question answers, and the hum may only object."""
    answer, objections = (plain, [hummed]) if against else (hummed, [plain, bare])
    guess = answer.outcome["guess"]
    for objection in objections:
        sure = objection.outcome["guess"]
        if objection.outcome["outcome"] == LOCATED and (against or not is_same(sure, guess)):
            hint = "the mains hum" if objection is not bare or bare is plain else "the mains hum and the birds"
            return objection, dict(outcome=AMBIGUOUS, reason=f"the planes and {hint} contradict each other",
                                   places=[p for p in (sure, guess) if p]), None
    if against:
        return plain, {}, None
    other = plain.outcome["guess"]
    if is_same(other, guess):
        return min(hummed, plain, key=lambda a: SURENESS.index(a.outcome["outcome"])), {}, None
    return hummed, {} if guess else dict(guess=other), other


def is_same(a, b):
    """Are these two guesses one place at one time?"""
    if a is None or b is None:
        return False
    apart = dt.datetime.fromisoformat(a["start_utc"]) - dt.datetime.fromisoformat(b["start_utc"])
    north = (a["lat"] - b["lat"]) * 111_200
    east = (a["lon"] - b["lon"]) * 111_200 * math.cos(math.radians(a["lat"]))
    return math.hypot(north, east) <= SAME and abs(apart.total_seconds()) <= AT_ONCE


def _cut(windows, window):
    """The part of the allowed starts that lies in the window. windows: [(from, to), ...] in s."""
    both = [(max(a, window[0]), min(b, window[1])) for a, b in windows]
    return [(a, b) for a, b in both if a < b]


@functools.cache
def _both(a, b):
    return Area(f"{a.name}, on this power grid", lambda y, x: a.holds(y, x) & b.holds(y, x))
