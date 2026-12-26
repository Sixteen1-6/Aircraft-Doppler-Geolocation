"""The curve of a plane, how it is laid on a line, and what a share is worth."""
import math

import numpy as np
import pytest
from conftest import LENGTH, START, heard, points

from flyby import engines, match
from flyby.ground import ear_height
from flyby.lines import SHIFTS, SIDE


@pytest.fixture(scope="module")
def sky(world, land):
    day, _ = world
    return match.Sky(day.flight, day.t, day.y, day.x, day.h, day.vy, day.vx, day.vz, day.order, day.cell_start,
                     day.cell_t, land, np.full(len(day.first), engines.FOUR, np.int8), day.plane)


def closest(sky, day, flight, place):
    k = np.arange(day.first[flight], day.end[flight])
    return int(k[np.argmin(np.hypot((sky.x[k] - place[1]) * match.cos_lat(place[0]), sky.y[k] - place[0]))])


def test_curve_is_the_physics(world, sky, place):
    """The fast curve from 4-second samples against the pitch worked out from when each bit of sound arrives."""
    day, lines = world
    for f, line in enumerate(lines):
        i, ear = closest(sky, day, f, place), ear_height(*place, sky.ground)
        pitch, when = np.empty(200), np.empty(200)
        begin = START + line.middle - SIDE
        m, *_ = match.curve(sky, i, *place, ear, begin + 60, begin + 140, pitch, when)
        at = when[:m] - begin
        on = (at > 60) & (at < 140)
        line_at = np.interp(at[on], np.arange(201), line.level) - SHIFTS - 2.3
        assert on.sum() > 15 and np.abs(pitch[:m][on] - line_at).max() < 0.15        # rows of half a percent


def test_share_and_note(world, sky, place):
    day, lines = world
    h = match.as_arrays(lines)
    on, count, pitch, when = np.empty((4, 200)), np.empty(420), np.empty(200), np.empty(200)

    def shares(y, start):
        i, begin = closest(sky, day, 0, place), start + lines[0].middle - SIDE
        m, _, close, *_ = match.curve(sky, i, y, place[1], ear_height(y, place[1], sky.ground), begin + h.first[0],
                                      begin + h.last[0], pitch, when)
        k, covered, guess = match.lay(h, 0, pitch, when, m, close, begin, on, count)
        return match.share(on, k, covered, guess, 1 / h.total[0], 0.5, 0.5)

    share, note = shares(place[0], START)
    assert share > 0.95 and note == pytest.approx(SHIFTS + 2.3, abs=0.1)
    assert shares(place[0] + 700, START)[0] < 0.7               # 700 m away the curve is another one
    assert shares(place[0], START + 6)[0] < 0.5                 # and so it is 6 s later


def test_a_share_is_a_share_of_time(world, sky):
    """A fast plane sends many samples in the few seconds in which it is heard coming. They still count as seconds."""
    _, lines = world
    h, s = match.as_arrays(lines), np.arange(0, 2000, 4.0)                       # when the plane was where, every 4 s
    for speed in (50, 200):                                                      # straight in, then straight out
        way = np.abs(s - 1000) * speed
        when = s + way / match.SOUND - 1000 + SIDE                               # heard in the line's seconds
        pitch, on = np.full(len(s), 0.0), np.empty((4, len(s)))
        k, covered, _ = match.lay(h, 0, pitch, when, len(s), 0.0, 0.0, on, np.empty(420))
        coming = on[3, :k][when[(when > h.first[0]) & (when < h.last[0])][:k] < SIDE].sum()
        assert covered / h.total[0] == pytest.approx(1, abs=0.1)
        assert coming / covered == pytest.approx(0.5, abs=0.1)


def test_odds_fall_with_distance_and_rise_with_height():
    assert match.odds(1000, 800, 60) > match.odds(3000, 800, 60) > match.odds(6000, 800, 60)
    assert match.odds(3000, 1500, 60) > match.odds(3000, 300, 60)
    assert match.ODDS_RANGE[0] <= match.odds(8000, 30, 20) <= match.odds(100, 90, 90) <= match.ODDS_RANGE[1]


def test_worth_rises_with_share():
    rng = np.random.default_rng(1)
    at = np.clip(rng.beta(2, 6, 20_000) * match.LEVELS, 0, match.LEVELS - 1).astype(int)
    seconds = np.tile(np.bincount(at, minlength=match.LEVELS) * 60 / 20_000, (6, 2, 1))
    table = match.worth(seconds, LENGTH)
    assert table.shape == seconds.shape and np.isfinite(table).all()
    for q in match.JUDGE:
        assert table[q, 0, 35] > table[q, 0, 20] > table[q, 0, 8]  # rare by luck, common for the right plane
        assert (np.diff(table[q]) >= 0).all()                            # and a better fit never counts for less
        assert table[q, 0, 30] > table[q, 1, 30]                         # the clearer line is likelier a plane near by


def test_rare_shares_are_as_rare_as_they_were_seen_to_be():
    """Most planes fit badly, but some fit well, and those few must not be smoothed away."""
    rng = np.random.default_rng(4)
    most, few = rng.beta(4, 30, 19_800), rng.beta(5, 4, 200)
    at = np.clip(np.concatenate([most, few]) * match.LEVELS, 0, match.LEVELS - 1).astype(int)
    seconds = np.bincount(at, minlength=match.LEVELS) * 3 / 20_000                # each fits for 3 s
    seen, smooth = (x[::-1].cumsum()[::-1] for x in (seconds, match._smooth(seconds)))
    known = seen >= 10 * 3 / 20_000                                              # by ten planes or more
    assert known[: int(0.7 * match.LEVELS)].all()
    assert np.abs(np.log(smooth[known] / seen[known])).max() < 0.6


def test_spacing_and_engine():
    assert engines.spacing([(90, 9), (180, 8), (270, 7), (360, 6)]) == pytest.approx(90, rel=0.01)
    assert engines.spacing([(90, 9), (131, 9), (222, 9), (305, 9)]) == 0             # no spacing explains these
    assert engines.kind_of("C172", "L1P") == engines.FOUR
    assert engines.kind_of("C208", "L1T") == engines.TURBOPROP
    assert engines.kind_of("", "") == engines.OTHER


def test_heard_line_of_a_plane_that_misses(land):
    """A plane 20 km away draws hardly any curve: the checks above rest on lines that do fall."""
    line = heard(points(39.2, -95.0, START + 300, 55, 90, 700), (39.0, -95.0), START)
    assert line.fall < 0.3 and math.isfinite(line.t)
