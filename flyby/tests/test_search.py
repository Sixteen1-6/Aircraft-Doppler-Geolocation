"""From lines to the place: the sweep over the country, the exact solution, and the verdict."""
import numpy as np
import pytest
from conftest import LENGTH, PLACE, START

from flyby import run, solve, verdict
from flyby.units import cos_lat, to_map

BOX = (*to_map(38.6, -95.5), *to_map(39.4, -94.5))         # the sweep is only made around the place, to save time


@pytest.fixture(scope="module")
def search(world, land):
    day, lines = world
    return run.Search(day, land, lines, LENGTH, 2, area=BOX)


@pytest.fixture(scope="module")
def whole_day(search):
    return search.places([(0.0, run.MIDNIGHT)], need=2)


def away(places, place, i=0):
    return np.hypot((places.x[i] - place[1]) * cos_lat(place[0]), places.y[i] - place[0])


def test_whole_day(search, whole_day, place):
    assert away(whole_day, place) < 60 and whole_day.start[0] == pytest.approx(START, abs=0.5)
    assert list(search.sky.flight[whole_day.sample[0]]) == [0, 1, 2, 3]              # each line has its own plane
    assert (whole_day.share[0] > 0.9).all() and np.all(np.diff(whole_day.value) <= 0)
    v = verdict.decide(search.sky, whole_day)
    assert v.outcome == verdict.LOCATED and v.luck < 0.01 and "4 fly-overs" in v.reason


def test_known_start(search, place):
    places = search.places([(START - 20, START + 10)], need=1)
    assert away(places, place) < 60
    assert ((places.start >= START - 23) & (places.start <= START + 13)).all()


def test_wrong_start_finds_nothing_clear(search, place):
    places = search.places([(START + 7200 - 15, START + 7200 + 15)], need=1)
    if len(places):
        assert away(places, place) > 2000 or abs(places.start[0] - START) > 60
        assert verdict.decide(search.sky, places).outcome != verdict.LOCATED


def test_unheard_planes_cost(search, place):
    """The same place without two of its lines: their planes now count as not heard."""
    y, x = place
    sample = np.array([-1, -1, -1, -1])
    who, chance, cost, likely = solve.unheard(search.sky, y, x, START, LENGTH, sample)
    assert {0, 1, 2, 3} <= set(search.sky.flight[who]) and likely >= 4
    assert cost == pytest.approx(-np.log1p(np.exp(chance)).sum()) and np.all(np.diff(chance) <= 0)


def test_places_are_distinct(whole_day):
    y, x, t = whole_day.y[:200], whole_day.x[:200], whole_day.start[:200]
    for i in range(1, len(y)):
        near = np.hypot((x[:i] - x[i]) * cos_lat(y[i]), y[:i] - y[i]) < solve.APART
        assert not np.any(near & (np.abs(t[:i] - t[i]) < solve.APART_START))


def test_by_luck():
    """Values that fall off exponentially: the tail says how many are to be expected further out."""
    rng = np.random.default_rng(2)
    far = np.log(100_000) + 3
    seen = [verdict.by_luck(np.sort(rng.exponential(1.0, 100_000))[::-1][:1000], far) for _ in range(200)]
    assert 0.04 < np.median(seen) < 0.12                      # exp(-3) = 0.05, and more because the rate is a guess
    wrong = np.linspace(10, 15, 1000)
    assert verdict.by_luck(wrong, 14.99) >= 1 and verdict.by_luck(wrong, 40) < 0.01
    assert verdict.by_luck([12, 11], 40) < 0.001 < verdict.by_luck([12, 11], 16)       # few: the theory helps
    assert verdict.by_luck([], 12) < 0.01 < verdict.by_luck([], 2)


def fake(values, xs, sample):
    n = len(values)
    return solve.Places(np.array(values, float), np.full(n, 1e6), np.array(xs, float), np.full(n, 1000.0), np.zeros(n),
                        np.zeros(n, int), np.array(sample), np.ones((n, 2)), np.ones((n, 2)), np.ones((n, 2)))


def test_a_mirror_place_makes_it_ambiguous(search):
    """Two places that explain the same planes equally well can't be told apart, however unlikely luck is."""
    first = search.day.first
    n = np.arange(100)
    places = fake([40, 39, *(12 - 0.05 * n)], [1e6, 1.02e6, *(6e5 + 1e4 * n)],
                  [[first[0], first[1]]] * 2 + [[first[10 + 2 * i], first[11 + 2 * i]] for i in n])
    v = verdict.decide(search.sky, places)
    assert v.outcome == verdict.AMBIGUOUS and len(v.rivals) == 2 and v.luck < 0.001
    alone = places.take(np.r_[0, 2:len(places)])
    assert verdict.decide(search.sky, alone).outcome == verdict.LOCATED
    lucky = alone.take(np.arange(1, len(alone)))
    assert verdict.decide(search.sky, lucky).outcome == verdict.NOT_LOCATED


def test_places_that_explain_one_line_do_not_hide_luck(search):
    """They pile up just below what one line can be worth; the places that explain two show how far luck gets."""
    first, n = search.day.first, np.arange(60)
    two = [(12 - 0.1 * i, [first[10 + 2 * i], first[11 + 2 * i]]) for i in n[:40]]
    one = [(10 - 0.001 * i, [first[100 + i], -1]) for i in n]

    def verdict_with(best, wrong):
        rows = [best, *sorted(wrong, key=lambda r: -r[0])]
        places = fake([v for v, _ in rows], 1e6 + 1e4 * np.arange(len(rows)), [s for _, s in rows])
        return verdict.decide(search.sky, places)

    best = (14, [first[0], first[1]])
    assert verdict_with(best, two + one).luck == verdict_with(best, two).luck > 0.05
    assert verdict_with((10.5, [first[0], -1]), one).outcome != verdict.LOCATED           # one line alone: they count


def test_place_is_in_the_test_world():
    assert BOX[0] < to_map(*PLACE)[0] < BOX[2]
