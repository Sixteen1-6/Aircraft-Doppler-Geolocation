"""The day's flights: what the archive holds, put on the 4-second clock."""
import numpy as np
import pytest
from conftest import HEIGHT, MIDNIGHT, make_day, points

from flyby import flights
from flyby.units import GEOID, M_LAT, cos_lat, to_degrees, to_map


def test_straight_flight(land):
    p = points(40.0, -90.0, 30_000, 60, 45, 800)
    day = make_day([p], land)
    assert np.allclose(np.diff(day.t), flights.DT) and (day.t % flights.DT == 0).all()
    y, x = to_map(40.0, -90.0)
    s = day.t - 30_000
    assert np.abs(day.y - (y + 60 * np.sqrt(0.5) * s)).max() < 1.5
    assert np.abs((day.x - x) * cos_lat(y) - 60 * np.sqrt(0.5) * s).max() < 8           # the map narrows to the north
    assert np.allclose(np.hypot(day.vx, day.vy), 60, atol=0.1)
    assert np.allclose(day.above, 800, atol=0.5) and np.allclose(day.h, HEIGHT + GEOID + 800, atol=0.5)


def test_holes_in_the_reception(land):
    p = points(40.0, -90.0, 30_000, 60, 90, 800)
    t = p[:, 0] - MIDNIGHT - 30_000
    assert len(make_day([p[np.abs(t) > 30]], land).first) == 1       # 60 s of straight flight: bridged
    assert len(make_day([p[np.abs(t) > 60]], land).first) == 2       # two minutes: two flights
    turned = p.copy()
    turned[t > 0, 6] = 270
    turned[t > 0, 2] = 2 * -90.0 - turned[t > 0, 2] + 0.05
    assert len(make_day([turned[np.abs(t) > 30]], land).first) == 2  # another direction: not the same


def test_speeds_that_were_not_sent(land):
    p = points(40.0, -90.0, 30_000, 60, 0, 800)
    p[10:20, 5:7] = np.nan
    p[::2, 4] = np.nan                                                  # GPS height only now and then
    day = make_day([p], land)
    assert np.allclose(day.vy, 60, atol=0.5) and np.allclose(day.above, 800, atol=1)


def test_what_flies_like_a_jet_is_left_out(land):
    planes = [points(40.0 + 0.1 * i, -90.0, 30_000, speed, 45, 5000) for i, speed in enumerate((60, 240, 150, 215))]
    pts, start = np.concatenate(planes), np.cumsum([0] + [len(p) for p in planes])
    flight, s, plane = flights._without_fast_ones(*flights._resample(pts, start[:-1], np.diff(start), np.arange(4),
                                                                     MIDNIGHT, land))
    assert list(plane) == [0, 2, 3] and list(np.unique(flight)) == [0, 1, 2] and s.shape[1] == len(flight)
    assert np.allclose([np.hypot(*s[4:6, flight == f]).mean() for f in range(3)], [60, 150, 215], rtol=0.01)


def test_cells_find_every_sample(world):
    day, _ = world
    assert sorted(day.order) == list(range(len(day.t)))
    for i in range(0, len(day.t), 5000):
        r, c = flights.cell_of(day.y[i], day.x[i])
        k = r * flights.CELL_COLUMNS + c
        inside = day.order[day.cell_start[k]:day.cell_start[k + 1]]
        assert i in inside and np.all(np.diff(day.t[inside]) >= 0)


def test_sound_is_slower_in_the_cold():
    warm, cold = flights.sound_speed(30.0, 0.0, "2024-07-20"), flights.sound_speed(45.0, 0.0, "2024-01-20")
    assert 345 < warm < 352 and 318 < cold < 333
    low, high = flights.sound_speed(40.0, 0, "2024-04-06"), flights.sound_speed(40.0, 1000, "2024-04-06")
    assert low - high == pytest.approx(3.94, abs=0.01)


def test_map():
    y, x = to_map(41.5, -72.25)
    assert to_degrees(y, x) == (pytest.approx(41.5), pytest.approx(-72.25))
    assert y == pytest.approx(17.5 * M_LAT) and cos_lat(y) == pytest.approx(np.cos(np.radians(41.5)))
