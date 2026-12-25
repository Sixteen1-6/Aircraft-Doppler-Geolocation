"""A recording that runs past midnight UTC: the flights of two days as one."""
import numpy as np
import pytest
from conftest import HEIGHT, LATE, LENGTH, MIDNIGHT, PLACE, START, make_day, points

from flyby import flights, midnight, run, sweep
from flyby.flights import DT
from flyby.units import cos_lat, to_map

UNTIL = 86_400 + LENGTH + run.LATER


@pytest.fixture(scope="module")
def joined(two_days):
    return midnight.join(*two_days[:2], UNTIL)


def tracks(day):
    """Every flight's samples up to UNTIL, by the aircraft's name."""
    out = {}
    for f, (a, b) in enumerate(zip(day.first, day.end)):
        k = np.arange(a, b)[day.t[a:b] < UNTIL]
        if len(k):
            track = np.stack([v[k] for v in (day.t, day.y, day.x, day.h, day.vy, day.vx)])
            out.setdefault(day.name(f), []).append(track)
    return out


def test_a_flight_in_two_days_is_whole_again(two_days, joined):
    first, second, whole = two_days
    cut = [name for name, parts in tracks(whole).items() if parts[0][0, 0] < 86_340 and parts[0][0, -1] > 86_460]
    assert len(cut) > 15 and "N2TEST C172" in cut and list(first.icao) != list(second.icao)
    found, right = tracks(joined), tracks(whole)
    assert sorted(found) == sorted(right) and all(len(parts) == 1 for parts in found.values())
    for name in right:
        a, b = found[name][0], right[name][0]
        kept = np.isin(b[0], a[0])                     # a flight that has only just begun at midnight loses that bit
        assert (kept.all() if name in cut else (~kept).sum() * DT < 50) and np.abs(a - b[:, kept]).max() < 1.0, name


def test_the_day_is_in_order(joined):
    assert (np.diff(joined.flight) >= 0).all() and len(joined.plane) == len(joined.first) == joined.flight[-1] + 1
    assert (np.diff(joined.plane) >= 0).all() and (np.diff(joined.t)[np.diff(joined.flight) == 0] == DT).all()
    for i in range(0, len(joined.t), 3000):
        r, c = flights.cell_of(joined.y[i], joined.x[i])
        k = r * flights.CELL_COLUMNS + c
        inside = joined.order[joined.cell_start[k]:joined.cell_start[k + 1]]
        assert i in inside and np.all(np.diff(joined.t[inside]) >= 0)
    assert all(not getattr(joined, name).flags.writeable for name in flights.COLUMNS_SAVED)


def test_the_answer_is_that_of_a_day_without_a_cut(two_days, joined, world, land):
    lines, y, x = world[1], *to_map(*PLACE)
    found = []
    for day in (joined, two_days[2]):
        a = run.Search(day, land, lines, LENGTH, 2).answer([(LATE - 15, LATE + 15)])
        places, sample = a.places, a.places.sample[0]
        assert np.hypot((places.x[0] - x) * cos_lat(y), places.y[0] - y) < 60 and a.verdict.outcome == "located"
        assert places.start[0] == pytest.approx(LATE, abs=0.5)
        assert (sample >= 0).all() and day.t[sample].min() < 86_400 < day.t[sample].max()          # planes of both days
        found.append(places.value[0])
    assert found[0] == pytest.approx(found[1], abs=0.5)


def test_one_aircraft_at_two_places_is_two_flights(land):
    """Its first track ends just before midnight, the second begins right after it, 11 km further north."""
    p = points(40.0, -90.0, 86_400, 60, 0, 800)
    first, second = p[p[:, 0] < MIDNIGHT + 86_400], p[p[:, 0] >= MIDNIGHT + 86_400] - np.r_[86_400.0, np.zeros(7)]
    assert len(midnight.join(make_day([first], land), make_day([second], land), UNTIL).first) == 1
    second[:, 1] += 0.1
    day = midnight.join(make_day([first], land), make_day([second], land), UNTIL)
    assert list(day.plane) == [0, 0] and day.t[day.end[0] - 1] < day.t[day.first[1]]


def test_a_night_without_flights(two_days, land):
    """Nothing is lost when nobody flies after midnight."""
    first, morning = two_days[0], make_day([points(40.0, -90.0, 40_000, 60, 0, 800)], land, ["N5TEST"])
    day = midnight.join(first, morning, UNTIL)
    assert np.array_equal(day.t, first.t) and np.array_equal(day.flight, first.flight)
    assert day.h[0] == first.h[0] > HEIGHT


def test_the_sweep_knows_no_end_of_the_day(world, land):
    """The same planes and the same recording 12 and a half hours later, far into the next day."""
    day, lines = world
    def spots(later):
        moved = flights.Day.__new__(flights.Day)
        moved.__dict__.update(day.__dict__, t=day.t + np.float32(later), cell_t=day.cell_t + np.float32(later))
        s = run.Search(moved, land, lines, LENGTH, 2)
        starts = START + later - 900, START + later + 900
        c = sweep.sweep(moved, s.sky, lines, s.tables, s.notes, starts, LENGTH, 2, 2)
        return len(c.y), c.value[:50]

    (n, now), (m, then) = spots(0.0), spots(45_000.0)
    assert n > 10 and abs(n - m) <= 0.02 * n and np.allclose(now, then, atol=0.05)
