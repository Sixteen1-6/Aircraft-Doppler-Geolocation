"""From lines to the place: the sweep over the country, the exact solution, and the verdict."""
from dataclasses import fields, replace

import numpy as np
import pytest
from conftest import LENGTH, START

from flyby import area, lines, match, run, solve, sweep, verdict
from flyby.units import cos_lat, to_degrees


@pytest.fixture(scope="module")
def search(world, land):
    day, lines = world
    return run.Search(day, land, lines, LENGTH, 2)


def anywhere(search, windows, need):
    """The best places of the whole country."""
    return search.places(windows, need, run._parts(None, None))[None, None, None]


@pytest.fixture(scope="module")
def whole_day(search):
    return anywhere(search, run.WHOLE_DAY, 2)


def away(places, place, i=0):
    return np.hypot((places.x[i] - place[1]) * cos_lat(place[0]), places.y[i] - place[0])


def test_whole_day(search, whole_day, place):
    assert away(whole_day, place) < 60 and whole_day.start[0] == pytest.approx(START, abs=0.5)
    assert list(search.sky.flight[whole_day.sample[0]]) == [0, 1, 2, 3]              # each line has its own plane
    assert (whole_day.share[0] > 0.9).all() and np.all(np.diff(whole_day.value) <= 0)
    v = verdict.decide(search, whole_day)
    assert v.outcome == verdict.LOCATED and "4 fly-overs" in v.reason


def test_known_start(search, place):
    places = anywhere(search, [(START - 20, START + 10)], 1)
    assert away(places, place) < 60
    assert ((places.start >= START - 23) & (places.start <= START + 13)).all()


def test_wrong_start_finds_nothing_clear(search, place):
    places = anywhere(search, [(START + 7200 - 15, START + 7200 + 15)], 1)
    if len(places):
        assert away(places, place) > 2000 or abs(places.start[0] - START) > 60
        assert verdict.decide(search, places).outcome != verdict.LOCATED


def test_a_rough_candidate_is_enough(search, whole_day, place):
    rng = np.random.default_rng(4)
    for north, east, later in zip(rng.uniform(-900, 900, 12), rng.uniform(-900, 900, 12), rng.uniform(-15, 15, 12)):
        rough = sweep.Candidates(np.array([place[0] + north]), np.array([place[1] + east / cos_lat(place[0])]),
                                 np.array([START + later]), np.zeros(1), [np.array([0])])
        found, = solve.solve(search.sky, search.lines, search.tables, search.notes, rough, (0, run.MIDNIGHT), LENGTH)
        assert away(found, place) < 60 and found.value[0] == pytest.approx(whole_day.value[0], abs=0.3)


def test_lines_that_fit_alone_are_passed_over(search, monkeypatch):
    """The sweep doesn't work out how well a line fits where no other fits at the same start. That loses nothing."""
    def spots():
        c = sweep.sweep(search.day, search.sky, search.lines, search.tables, search.notes, run.WHOLE_DAY[0], LENGTH)
        return c.y, c.x, c.start, c.value

    quick = spots()
    monkeypatch.setattr(sweep, "_company", lambda tests, pair_open: pair_open.fill(0xFFFF))
    assert len(quick[0]) > 100 and all(np.array_equal(a, b) for a, b in zip(quick, spots()))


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
    assert verdict.by_luck([12, 11, 0, -5, -9], 16) == verdict.by_luck([12, 11], 16)       # these fit nothing


def fake(values, xs, sample):
    n = len(values)
    return solve.Places(np.array(values, float), np.full(n, 1e6), np.array(xs, float), np.full(n, 1000.0), np.zeros(n),
                        np.zeros(n, int), np.array(sample), np.ones((n, 2)), np.ones((n, 2)), np.ones((n, 2)),
                        np.zeros(n))


def test_a_mirror_place_makes_it_ambiguous(search):
    """Two places that explain the same planes equally well can't be told apart, however unlikely luck is."""
    first = search.day.first
    n = np.arange(100)
    places = fake([40, 39, *(12 - 0.05 * n)], [1e6, 1.02e6, *(6e5 + 1e4 * n)],
                  [[first[0], first[1]]] * 2 + [[first[10 + 2 * i], first[11 + 2 * i]] for i in n])
    v = verdict.decide(search, places)
    assert v.outcome == verdict.AMBIGUOUS and len(v.rivals) == 2 and v.luck < 0.001
    alone = places.take(np.r_[0, 2:len(places)])
    assert verdict.decide(search, alone).outcome == verdict.LOCATED
    lucky = alone.take(np.arange(1, len(alone)))
    assert verdict.decide(search, lucky).outcome == verdict.NOT_LOCATED


def test_places_that_explain_one_line_do_not_hide_luck(search):
    """They pile up just below what one line can be worth; the places that explain two show how far luck gets."""
    first, n = search.day.first, np.arange(60)
    two = [(12 - 0.1 * i, [first[10 + 2 * i], first[11 + 2 * i]]) for i in n[:40]]
    one = [(10 - 0.001 * i, [first[100 + i], -1]) for i in n]

    def verdict_with(best, wrong):
        rows = [best, *sorted(wrong, key=lambda r: -r[0])]
        places = fake([v for v, _ in rows], 1e6 + 1e4 * np.arange(len(rows)), [s for _, s in rows])
        return verdict.decide(search, places)

    best = (14, [first[0], first[1]])
    assert verdict_with(best, two + one).luck == verdict_with(best, two).luck > 0.05
    assert verdict_with((10.5, [first[0], -1]), one).outcome != verdict.LOCATED           # one line alone: they count


def test_one_plane_is_never_enough(search):
    """However unlikely luck is. With too few other places to tell, no number is given for it either."""
    first, n = search.day.first, np.arange(1, 20)
    places = fake([30, *(5 - 0.1 * n)], 1e6 + 1e5 * np.arange(20), [[first[i], -1] for i in range(20)])
    v, few = verdict.decide(search, places), verdict.decide(search, places.take(np.arange(verdict.FEWEST)))
    assert v.luck < 0.001 and v.lead > 20 and v.outcome == verdict.AMBIGUOUS and "one fly-over" in v.reason
    assert np.isnan(few.luck) and few.outcome == verdict.AMBIGUOUS and few.reason == v.reason


def test_one_plane_that_passes_twice_is_one_plane(search):
    """Beside an airfield one plane may make every line that fits. It is one witness, however often it comes round."""
    first, n = search.day.first, np.arange(60)
    wrong = [[first[10 + 2 * i], first[11 + 2 * i]] for i in n]
    values, xs = [30, *(12 - 0.1 * n)], 1e6 + 1e4 * np.arange(61)
    twice = verdict.decide(search, fake(values, xs, [[first[0], first[0] + 100], *wrong]))
    assert twice.luck < verdict.SURE and twice.outcome == verdict.AMBIGUOUS and "one plane" in twice.reason
    assert verdict.decide(search, fake(values, xs, [[first[0], first[1]], *wrong])).outcome == verdict.LOCATED


def test_luck_needs_places_to_be_judged_by(search):
    """With a handful of other places nobody can say how far luck gets, however good the best one is."""
    first = search.day.first

    def verdict_with(others, second=lambda i: first[11 + 2 * i]):
        rows = [[first[10 + 2 * i], second(i)] for i in range(others)]
        return verdict.decide(search, fake([30, *(5 - 0.01 * np.arange(others))], 1e6 + 1e4 * np.arange(others + 1),
                                           [[first[0], first[1]], *rows]))

    few, enough = verdict_with(verdict.FEWEST - 1), verdict_with(verdict.FEWEST)
    assert few.outcome == verdict.AMBIGUOUS and "too few" in few.reason and not np.isfinite(few.luck)
    assert enough.outcome == verdict.LOCATED and len(enough.wrong) == verdict.FEWEST


def test_a_narrow_question_looks_at_the_hours_around(search, monkeypatch, place):
    """A few minutes leave too few wrong places. The hours around show what luck does there."""
    asked, look = [], search.places
    monkeypatch.setattr(search, "places", lambda *a: asked.append(a) or look(*a))
    windows = [(START - 300, START + 300)]
    found = search.answer(windows)
    places, v, more = found.places, found.verdict, found.more
    assert len(verdict.decide(search, places).wrong) <= verdict.TAIL and v.outcome == verdict.LOCATED
    assert away(places, place) < 60 and (np.abs(places.start - START) < 304).all()       # those around are no answers
    assert asked[0][:2] == (windows, 2) and asked[1][:2] == ([(START - 2100, START + 2100)], 2) and "starts" in more
    wide = asked[-1][0]
    there = look(*asked[-1])[None, None, None]
    there = there.value[verdict.is_wrong(search.sky, there, places.take([0]))]
    part = (600 + 2 * run.EDGE) / (wide[0][1] - wide[0][0] + 2 * run.EDGE)
    assert v.luck == pytest.approx(part * verdict.by_luck(there, places.value[0]))


def around(place, km):
    """The box that reaches so far from the place."""
    lat, lon = to_degrees(*place)
    return area.box(lat - km / 111, lon - km / 86, lat + km / 111, lon + km / 86)


def test_an_area_keeps_its_share_of_the_luck(search, place, whole_day):
    """The country shows how far luck gets, however small the area is, and the area's part of that counts."""
    free = search.answer(run.WHOLE_DAY).verdict
    assert free.outcome == verdict.LOCATED and free.share == 1 and free.outside is None
    before = free.luck
    for km in (300, 40, 2):
        found = search.answer(run.WHOLE_DAY, around(place, km))
        v = found.verdict
        assert away(found.places, place) < 60 and v.outcome == verdict.LOCATED and "in the area" in v.reason
        assert v.luck == pytest.approx(v.share * free.luck) and v.luck <= before and "whole country" in found.more
        before = v.luck
    assert v.share == 1 / (len(v.wrong) + 1) and np.array_equal(v.wrong, free.wrong)      # it holds no wrong place


def test_an_area_somewhere_else_names_the_place_outside(search, place, whole_day):
    """What was known may be wrong. The place is found all the same, but the answer isn't "located" any more."""
    y, x = place
    found = search.answer(run.WHOLE_DAY, around((y + 40_000, x), 20))
    places, v = found.places, found.verdict
    assert v.outcome != verdict.LOCATED and away(v.outside, place) < 60 and len(v.outside) == 1
    assert not len(places) or away(places, place) > 15_000
    found = search.answer(run.WHOLE_DAY, area.states("Maine"))                           # where no plane flies at all
    v = found.verdict
    assert not len(found.places) and v.outcome == verdict.NOT_LOCATED and "Maine fits" in v.reason
    assert found.more == ""
    assert away(v.outside, place) < 60


def test_a_likely_area(search, place):
    """It adds points to the places in it and takes some from the others, but it never keeps the right one back."""
    def disc(y, x, km):
        return area.Area("the birds' region", lambda y1, x1: np.hypot(y1 - y, (x1 - x) * cos_lat(y)) < 1000 * km, 0.9)

    y, x = place
    free = search.answer(run.WHOLE_DAY)
    right = search.answer(run.WHOLE_DAY, None, disc(y, x, 20))
    v = right.verdict
    assert v.outcome == verdict.LOCATED and away(right.places, place) < 60 and v.outside is None
    assert right.places.value[0] == pytest.approx(free.places.value[0])
    assert right.places.extra[0] == right.points[True] > 0
    assert v.share == pytest.approx(np.exp(-right.points[True])) and v.share < 0.5
    assert v.luck == pytest.approx(v.share * free.verdict.luck)
    assert "counts for a place in the birds' region" in right.more
    wrong = search.answer(run.WHOLE_DAY, None, disc(y + 150_000, x, 60))                     # it still finds the place
    assert away(wrong.places, place) < 60 and wrong.places.extra[0] == wrong.points[False] < 0
    assert wrong.verdict.luck == pytest.approx(np.exp(-wrong.points[False]) * free.verdict.luck)
    assert 5 < wrong.verdict.share < 10 and "times for a place outside the birds' region" in wrong.more
    both = search.answer(run.WHOLE_DAY, around(place, 40), disc(y, x, 20))                   # a certain one besides
    assert both.verdict.outcome == verdict.LOCATED and "in the area" in both.verdict.reason
    assert both.verdict.share < v.share
    assert both.places.extra[0] == both.points[True] and "a place in the birds' region in the area" in both.more


@pytest.mark.parametrize("trust", [0.5, 0.9, 0.99])
def test_a_likely_area_adds_no_luck(search, trust):
    """However the area lies: what luck gets on its two sides, by their chances, is what it gets without the area."""
    first, n = search.day.first, np.arange(98)
    rows = [[first[0], first[1]], *([first[2 + 2 * i], first[3 + 2 * i]] for i in n)]
    places = fake([14, *(12 - 0.05 * n)], [0, *(1e6 + 1e4 * n)], rows)
    free = verdict.decide(search, places)
    assert len(free.among) == 98 and free.share == 1
    for inside in (0, 3, 98):
        likely = area.Area("here", lambda y, x, here=inside: x < 1e6 + 1e4 * here, trust)
        points = run._points(likely, None, free.among, None)
        assert np.exp(points[True]) == pytest.approx(trust / ((inside + 1) / 100))
        luck = [verdict.decide(search, replace(places, extra=np.full(99, points[side]))).luck for side in (True, False)]
        assert trust * luck[0] + (1 - trust) * luck[1] == pytest.approx(free.luck)


def test_a_state_and_a_likely_area(search, place):
    """In a state too a place in the likely area is so many times likelier than one outside. But luck is the state's,
    and the likely area is never surer than it says."""
    n = np.arange(400)
    country = fake(20 - 0.01 * n, 1e6 + 1e3 * n, [[0, 1]] * 400)
    birds = area.Area("the birds' region", lambda y, x: x < 1.05e6, 0.9)                       # it holds 50 of them
    alone = run._points(birds, None, country, None)

    def within(first, last):
        state = area.Area("", lambda y, x: (x >= 1e6 + 1e3 * first) & (x < 1e6 + 1e3 * last))
        return run._points(birds, state, country, country.take(slice(first, last)))

    for first, last, share in ((45, 145, 6 / 102), (20, 60, 31 / 42)):
        points = within(first, last)
        trust = share * np.exp(points[True])
        assert trust + (1 - share) * np.exp(points[False]) == pytest.approx(1) and points[True] > 0 > points[False]
        if first == 45:                                      # less of the state than of the country: less sure
            assert points[True] - points[False] == pytest.approx(alone[True] - alone[False]) and trust < 0.9
        else:
            assert trust == pytest.approx(0.9)
    assert within(0, 53) is None                             # it holds 50 of 53, more than its trust
    assert within(0, 40) is None and within(60, 90) is None  # all of the state, nothing of it
    y, x = place
    km40, plain = around(place, 40), search.answer(run.WHOLE_DAY, around(place, 40))
    for north in (y, y + 900_000):
        birds = area.Area("", lambda y1, x1, north=north: np.hypot(y1 - north, x1 - x) < 300_000, 0.9)
        found = search.answer(run.WHOLE_DAY, km40, birds)
        assert found.points is None and found.verdict.luck == plain.verdict.luck and found.more == plain.more


def test_the_answer_without_the_likely_area_is_named(search):
    """The birds may be wrong. If the planes alone are sure of a place, it is named whatever the birds say."""
    first, n = search.day.first, np.arange(60)
    rows = [[first[2 * i], first[2 * i + 1]] for i in (0, 1, *(5 + n))]
    country = fake([20, 19, *(8 - 0.1 * n)], [1e6, 2e6, *(3e6 + 1e4 * n)], rows)
    sure, unsure, low = (verdict.Verdict(outcome, "", luck, 9.0, np.arange(1)) for outcome, luck in (
        (verdict.LOCATED, 0.001), (verdict.AMBIGUOUS, 0.1), (verdict.NOT_LOCATED, 0.5)))
    before, likely = verdict.Judged(country, sure, ""), area.Area("the birds' region", None, 0.9)
    for v in (sure, unsure, low):                                                            # another place is best now
        out = verdict.look_without(v, country.take([1]), before, likely)
        assert out.outcome == verdict.AMBIGUOUS and out.outside.value[0] == 20 and "another place" in out.reason
        assert verdict.look_without(v, country, verdict.Judged(country, unsure, ""), likely) is v     # nothing to name
    assert verdict.look_without(sure, country, before, likely) is sure                       # the same place
    for v in (unsure, low):
        out = verdict.look_without(v, country, before, likely)
        assert out.outcome == verdict.AMBIGUOUS and out.outside is None
        assert out.reason == "the best place would be the answer, but the birds' region speaks against it"


def test_a_place_on_the_edge_of_a_likely_area_is_one_place(search, place):
    """It is found from both sides. The better one stays."""
    y, x = place
    for holds, trust in ((lambda y1, x1: y1 > y, 0.9), (lambda y1, x1: x1 > x, 0.5)):
        found = search.answer(run.WHOLE_DAY, None, area.Area("the north or the east", holds, trust)).places
        assert away(found, place) < 60 and found.extra[0] == found.extra.max()
        same = (np.hypot(found.x - found.x[0], found.y - found.y[0]) < 500) & (abs(found.start - START) < 5)
        assert same.sum() == 1


def test_share_of_the_luck(search):
    """n of the N wrong places lie in the area, and the best place is one more in case it is wrong too."""
    first, n = search.day.first, np.arange(60)
    rows = [[first[10 + 2 * i], first[11 + 2 * i]] for i in n]
    country = fake([14, *(12 - 0.1 * n)], 1e6 + 1e4 * np.arange(61), [[first[0], first[1]], *rows])
    here = area.states("KS")
    whole = verdict.decide(search, country, own=country, area=here)
    assert whole.share == 1 and whole.luck == verdict.decide(search, country).luck > verdict.SURE
    for inside in (0, 1, 5):
        v = verdict.decide(search, country.take([0]), 2, country, 1.0, country.take(np.arange(inside + 1)), here)
        assert v.share == (inside + 1) / 61 and v.luck == pytest.approx(v.share * whole.luck)
    faint = fake([14, 5.9, 5.8], [1e6, 3e6, 4e6], [[first[0], first[1]], *rows[:2]])     # below the country's last one
    assert verdict.decide(search, faint, 2, country, 1.0, faint, here).share == 1 / 61


def test_the_same_planes_explained_better_outside(search):
    """Near a border the best place inside may be a poor copy of the right one beyond it."""
    first, n = search.day.first, np.arange(60)
    rows = [[first[10 + 2 * i], first[11 + 2 * i]] for i in n]
    planes = [first[0], first[1]]
    inside, x = area.Area("here", lambda y, x: x < 1.5e6), [1e6, *(2e6 + 1e4 * np.arange(61))]

    def alone(country):
        return verdict.Judged(country, verdict.decide(search, country), "")

    def look(outside, sample):
        """A place here with 18 points, one outside with so many: the verdict before and after looking there."""
        country = fake([outside, 18, *(12 - 0.1 * n)], [x[1], x[0], *x[2:]], [sample, planes, *rows])
        own = country.take([1])
        v = verdict.decide(search, own, 2, country, 1.0, own, inside)
        return v, verdict.look_outside(search, v, own, alone(country), inside)

    before, v = look(19, planes)
    assert before.outcome == verdict.LOCATED and v.outcome == verdict.AMBIGUOUS
    assert v.outside.value[0] == 19 and "same planes better" in v.reason
    before, v = look(19, rows[-1])                                # other planes, and no better than luck does
    assert v is before and v.outcome == verdict.LOCATED
    before, v = look(60, rows[-1])                                # other planes, but beyond all luck
    assert before.outside is None and v.outcome == verdict.AMBIGUOUS
    assert v.outside.value[0] == 60 and "luck ever does" in v.reason
    country = fake([14, 13], x[:2], [planes, planes])             # the place outside is the poorer copy
    v = verdict.Verdict(verdict.LOCATED, "", 0.001, 9.0, np.arange(1))
    assert verdict.look_outside(search, v, country.take([0]), alone(country), inside) is v


def test_luck_is_counted_before_it_is_scaled(search):
    """When hundreds of places around are better, the few seconds that were allowed still hold some of them."""
    first, n = search.day.first, np.arange(400)
    around = fake(30 - 0.01 * n, 1e6 + 1e4 * n, [[first[10 + i % 200], first[11 + i % 200]] for i in n])
    v = verdict.decide(search, fake([12], [5e5], [[first[0], first[1]]]), 1, around, 0.001)
    assert v.luck == pytest.approx(0.4) and v.outcome == verdict.NOT_LOCATED


def test_a_place_without_points_is_no_place(search):
    first = search.day.first
    v = verdict.decide(search, fake([-1, -4], [1e6, 1.1e6], [[first[0], first[1]], [first[2], -1]]))
    assert v.outcome == verdict.NOT_LOCATED and v.luck == float("inf")
    nowhere = fake([], [], np.zeros((0, 2), int))
    assert "two of the fly-overs" in verdict.decide(search, nowhere, need=2).reason
    assert "any of the fly-overs" in verdict.decide(search, nowhere, need=1).reason


def test_a_plane_may_be_one_of_the_lines_that_are_not_compared(world, land, search, place):
    """With more lines than MOST, a plane that makes none of the strongest costs less, and one that does gains less."""
    day, made = world
    sample = np.full(4, -1)
    _, chance, all_of_them, _ = solve.unheard(search.sky, *place, START, LENGTH, sample)
    _, _, half, _ = solve.unheard(search.sky, *place, START, LENGTH, sample, kept=0.5)
    heard = 1 / (1 + np.exp(-chance))
    assert all_of_them == pytest.approx(np.log(1 - heard).sum())
    assert half == pytest.approx(np.log(1 - 0.5 * heard).sum())
    seconds = np.exp(-0.3 * np.arange(match.LEVELS))[None, None, :] * np.ones((len(match.TOLERANCES), 2, 1))
    whole, part = match.worth(seconds, LENGTH), match.worth(seconds, LENGTH, 0.5)
    inside = (part > -6) & (whole < 16)
    assert inside.any() and np.allclose((whole - part)[inside], np.log(2))
    many = run.Search(day, land, made * 5, LENGTH, 2)
    assert len(many.lines) == lines.MOST and many.kept == lines.MOST / 20 and search.kept == 1


def test_one_sweep_serves_the_country_and_its_parts(search, place):
    """Each part gets the same as if it was the only one that is looked for."""
    given = search.day, search.sky, search.lines, search.tables, search.notes, run.WHOLE_DAY[0], LENGTH

    def found(*parts):
        spots = sweep.sweep(*given, 2, 2, parts)
        return spots, solve.solve(search.sky, search.lines, search.tables, search.notes, spots, *given[5:], 2)

    near, nowhere = around(place, 5).holds, area.states("ME").holds
    spots, together = found(None, near, nowhere)
    inside = near(spots.y, spots.x)
    assert 0 < inside.sum() < len(inside) and np.all(np.diff(spots.value) <= 0)
    assert [len(k) for k in spots.parts] == [len(inside), inside.sum(), 0]
    for part, places in zip((None, near, nowhere), together):
        alone, = found(part)[1]
        assert all(np.array_equal(getattr(alone, f.name), getattr(places, f.name)) for f in fields(places))
    assert len(together[0]) > len(together[1]) > 0 == len(together[2])
