"""Is one place clearly the one, or could it be luck? The wrong places of the same run tell.

The search tries every spot and every allowed start, so it always finds places that fit a little. At most one of them is
right. All the others show what luck reaches in this recording, among the flights of this day, and how quickly such luck
runs out: their number falls by the same factor with every point of value. Carried on from the best fifty to the value
of the best place, this says how many wrong places as good as that one were to be expected.

When the start is known, many of them explain only one line. A single line is worth only so much, so these pile up just
below that and would hide how far luck gets with two. They are left out, unless the best place explains only one itself.
And whatever luck says, one plane alone is never enough for "located", even if it passed twice.

All of this needs wrong places to learn from. A few minutes of allowed starts or a small area may leave less than fifty.
Then run.Search.answer() asks about the hours around as well, and the allowed part of the luck found there counts. If
even the whole day leaves only a handful, nobody can tell how far luck gets, and the answer is at most "ambiguous".
"""
from dataclasses import dataclass

import numpy as np

from .solve import AGAIN, APART, Places
from .units import cos_lat

LOCATED, AMBIGUOUS, NOT_LOCATED = "located", "ambiguous", "not located"
SURE = 0.02                    # wrong places as good as this one that luck makes: at most this many for "located"
MAYBE = 0.2                    # and for "ambiguous"
LEAD = 3.0                     # the best place must be this far ahead of any place elsewhere: about ten times likelier
TAIL = 50                      # wrong places that show what luck does
THEORY = 5                     # places that theory counts for: luck meets odds of e^x at most once in e^x tries
RELATED = 2                    # places that explain as many lines with the same passes are told apart by LEAD alone
FEWEST = 10                    # with fewer wrong places than this nobody can say how far luck gets


@dataclass
class Verdict:
    outcome: str
    reason: str
    luck: float                # expected number of wrong places as good as the best one; nan: too few places to tell
    lead: float                # its value less the next best place's
    rivals: np.ndarray         # places that LEAD can't tell from the best one, positions, the best first
    wrong: np.ndarray = ()     # the values of the wrong places that show how far luck gets


def by_luck(wrong, x):
    """How many wrong places with a value of x or more are to be expected. wrong: the values of the wrong places found.
    Their number falls exponentially, but a few values show only roughly how fast. Allowing for that, and for theory's
    word that it falls at least by e per point (worth THEORY places), makes this a power of x. Places without a point
    say nothing: they fit no better than any place does."""
    wrong = np.asarray(wrong, float)
    wrong = np.sort(wrong[wrong > 0])[::-1]
    best = wrong[:TAIL + 1]
    floor = best[-1] if len(best) else 0.0
    if x <= floor:
        return float((wrong >= x).sum())
    k = max(1, len(best) - 1)
    return float(k * (1 + (x - floor) / ((best - floor).sum() + THEORY)) ** -(k + THEORY))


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


def wrong_places(sky, places: Places, best):
    """The values of the places that show how far luck gets. best: the place that is compared with them, as Places."""
    explained, fits = (places.sample >= 0).sum(1), int((best.sample[0] >= 0).sum())
    elsewhere = (_apart(places, best) > APART) & (_shared(sky, places, best) < RELATED)
    return places.value[elsewhere & (explained >= min(fits, 2)) & (places.value > 0)]


def decide(search, places: Places, need=2, around: Places = None, part=1.0):
    """The verdict on the solved places, best first. need: fly-overs that had to fit at a place to be looked at.
    around: the places of a wider search, to judge luck by those; part: how much of that search was asked for."""
    if not len(places):
        return nothing("nowhere do flights explain " + ("two of the fly-overs" if need > 1 else "any of the fly-overs"))
    best = places.take(slice(0, 1))
    passes = best.sample[0][best.sample[0] >= 0]
    aircraft = len(np.unique(search.day.plane[search.sky.flight[passes]]))
    wrong = wrong_places(search.sky, places if around is None else around, best)
    luck = part * by_luck(wrong, best.value[0]) if best.value[0] > 0 else float("inf")
    lead = float(best.value[0] - places.value[_apart(places, best) > APART].max(initial=0.0))
    rivals = np.flatnonzero(places.value > best.value[0] - LEAD)

    def say(outcome, reason):
        return Verdict(outcome, reason, luck, lead, rivals[:1] if outcome == LOCATED else rivals, wrong)

    heard = f"{len(passes)} fly-overs fit the flights that passed there"
    if luck > MAYBE:
        return say(NOT_LOCATED, "no place fits better than luck does")
    if len(passes) < 2:
        return say(AMBIGUOUS, "one fly-over fits a flight there, and one is too few to be sure")
    if aircraft < 2:
        return say(AMBIGUOUS, f"{len(passes)} fly-overs fit there, but all by one plane, and one is too few to be sure")
    if len(wrong) < FEWEST:
        luck = float("nan")
        return say(AMBIGUOUS, f"{heard}, but there are too few other places to tell how far luck gets")
    if luck > SURE:
        return say(AMBIGUOUS, f"{heard}, but luck does this well in {_one_in(luck)}")
    if lead < LEAD:
        return say(AMBIGUOUS, "more than one place fits about as well")
    return say(LOCATED, f"{heard}; luck does this well in {_one_in(luck)}")


def _one_in(luck):
    """In words. Two digits are plenty: other random planes would have changed the number by a factor of 1.3 or so."""
    return "less than 1 recording in 1000" if luck < 0.001 else f"about 1 recording in {float(f'{1 / luck:.2g}'):.0f}"
