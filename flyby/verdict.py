"""Is one place clearly the one, or could it be luck? The wrong places of the same run tell.

The search tries every spot and every allowed start, so it always finds places that fit a little. At most one of them is
right. All the others show what luck reaches in this recording, among the flights of this day, and how quickly such luck
runs out: their number falls by the same factor with every point of value. Carried on from the best fifty to the value
of the best place, this says how many wrong places as good as that one were to be expected.

When the start is known, many of them explain only one line. A single line is worth only so much, so these pile up just
below that and would hide how far luck gets with two. They are left out, unless the best place explains only one itself.
"""
from dataclasses import dataclass

import numpy as np

from .solve import AGAIN, APART, Places
from .units import cos_lat

LOCATED, AMBIGUOUS, NOT_LOCATED = "located", "ambiguous", "not located"
SURE = 0.02                    # wrong places as good as this one that luck makes: at most this many for "located"
MAYBE = 0.2                    # and for "ambiguous"
LEAD = 3.0                     # ln: the best place must be this much likelier than any place elsewhere, 20 to 1
TAIL = 50                      # wrong places that show what luck does
THEORY = 5                     # places that theory counts for: luck meets odds of e^x at most once in e^x tries
RELATED = 2                    # places that explain as many lines with the same passes are told apart by LEAD alone


@dataclass
class Verdict:
    outcome: str
    reason: str
    luck: float                # expected number of wrong places as good as the best one
    lead: float                # its value less the next best place's
    rivals: np.ndarray         # places that LEAD can't tell from the best one, positions, the best first


def by_luck(wrong, x):
    """How many wrong places with a value of x or more are to be expected. wrong: the values of the wrong places found.
    Their number falls exponentially, but a few values show only roughly how fast. Allowing for that, and for theory's
    word that it falls at least by e per point (worth THEORY places), makes this a power of x."""
    wrong = np.sort(np.asarray(wrong, float))[::-1][:TAIL + 1]
    floor = wrong[-1] if len(wrong) else 0.0
    if x <= floor:
        return float((wrong >= x).sum())
    k = max(1, len(wrong) - 1)
    return float(k * (1 + (x - floor) / ((wrong - floor).sum() + THEORY)) ** -(k + THEORY))


def _apart(places, best):
    return np.hypot((places.x - best.x[0]) * cos_lat(best.y[0]), places.y - best.y[0])


def _shared(sky, places, best):
    """How many passes each place has in common with the best one."""
    out = np.zeros(len(places), int)
    for i in best.sample[0][best.sample[0] >= 0]:
        k = places.sample
        out += ((k >= 0) & (sky.flight[k] == sky.flight[i]) & (np.abs(sky.t[k] - sky.t[i]) < AGAIN)).any(1)
    return out


def nothing(reason):
    """The verdict when there is no place at all."""
    return Verdict(NOT_LOCATED, reason, float("inf"), 0.0, np.array([], int))


def decide(sky, places: Places):
    """The verdict on the solved places, best first."""
    if not len(places):
        return nothing("no flight explains any of the fly-overs")
    best, explained = places.take(slice(0, 1)), (places.sample >= 0).sum(1)
    fits, elsewhere = int(explained[0]), _apart(places, best) > APART
    wrong = elsewhere & (_shared(sky, places, best) < RELATED) & (explained >= min(fits, 2))
    luck = by_luck(places.value[wrong], best.value[0])
    lead = float(best.value[0] - places.value[elsewhere].max(initial=0.0))
    rivals = np.flatnonzero(places.value > best.value[0] - LEAD)
    heard = f"{fits} fly-overs fit the flights that passed there" if fits > 1 else "one fly-over fits a flight there"
    if luck <= SURE and lead >= LEAD:
        return Verdict(LOCATED, f"{heard}; luck does this well in {_one_in(luck)}", luck, lead, rivals[:1])
    if luck <= SURE:
        return Verdict(AMBIGUOUS, "more than one place explains the same planes", luck, lead, rivals)
    if luck <= MAYBE:
        return Verdict(AMBIGUOUS, f"{heard}, but luck does this well in {_one_in(luck)}", luck, lead, rivals)
    return Verdict(NOT_LOCATED, "no place fits better than luck does", luck, lead, rivals)


def _one_in(luck):
    return "less than 1 recording in 1000" if luck < 0.001 else f"about 1 recording in {1 / luck:.0f}"

