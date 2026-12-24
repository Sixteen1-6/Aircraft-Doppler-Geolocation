"""The day's flights: what the archive holds, put on the 4-second clock."""
import datetime as dt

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


def test_what_was_not_sent(land):
    p = points(40.0, -90.0, 30_000, 60, 0, 800)
    p[::2, 4] = p[::3, 7] = np.nan                                      # GPS height and climb rate only now and then
    p[10:16, 5:7] = np.nan                                              # no speed for half a minute: bridged
    day = make_day([p], land)
    assert len(day.first) == 1 and np.allclose(day.vy, 60, atol=0.1) and np.allclose(day.above, 800, atol=1)
    p[:, 5:7] = np.nan                                                  # never a speed: too rough for a curve
    assert len(make_day([points(40.0, -91.0, 30_000, 60, 0, 800), p], land).first) == 1


@pytest.mark.parametrize("what, wrong", [
    (1, 0.2),                                                           # a jump of 22 km to the north
    (5, 1500.0),                                                        # 1500 knots
    (6, 180.0),                                                         # backwards, for one point
])
def test_errors_in_the_archive_are_left_out(land, what, wrong):
    p = points(40.0, -90.0, 30_000, 60, 0, 800)
    p[40, what] += wrong
    day = make_day([p], land)
    assert len(day.first) == 1 and np.allclose(day.vy, 60, atol=0.1) and np.abs(np.diff(day.y) - 240).max() < 1


def test_two_planes_with_one_address(land):
    """Their positions alternate: no plane flew like that."""
    p, q = points(40.0, -90.0, 30_000, 60, 0, 800), points(40.3, -90.0, 30_002, 60, 0, 800)
    both = np.concatenate([p, q])
    assert len(make_day([both, points(41.0, -91.0, 30_000, 60, 0, 800)], land).first) == 1


def test_flights_of_one_plane_do_not_overlap(land):
    """Where a flight is cut, neither part is carried on into the other."""
    p = points(40.0, -90.0, 30_000, 60, 0, 800)
    p[50:, 1] += 0.1                                                    # from here on 11 km further north
    day = make_day([p], land)
    assert len(day.first) == 2 and day.t[day.end[0] - 1] < day.t[day.first[1]]


def test_what_flies_like_a_jet_is_left_out(land):
    """But not a fast turboprop: with the wind behind it, a Piaggio P180 is as fast as an airliner."""
    planes = [points(40.0 + 0.1 * i, -90.0, 30_000, v, 45, 5000) for i, v in enumerate((60, 240, 150, 215, 230))]
    pts, start = np.concatenate(planes), np.cumsum([0] + [len(p) for p in planes])
    day = flights._resample(pts, start[:-1], np.diff(start), np.arange(5), MIDNIGHT, land)
    flight, s, plane = flights._without_fast_ones(*day, turboprop=np.arange(5) == 4)
    assert list(plane) == [0, 2, 3, 4] and list(np.unique(flight)) == [0, 1, 2, 3] and s.shape[1] == len(flight)
    assert np.allclose([np.hypot(*s[4:6, flight == f]).mean() for f in range(4)], [60, 150, 215, 230], rtol=0.01)


def test_two_runs_may_read_the_same_day_at_once(land, tmp_path, monkeypatch):
    from flyloc import adsb
    archive = tmp_path / "archive"
    archive.touch()
    planes = [points(40.0, -90.0, 30_000, 60, 45, 800), points(41.0, -90.0, 30_000, 60, 45, 800)]
    pts = np.concatenate(planes)
    pts[:, 0] += dt.datetime(2024, 4, 6, tzinfo=dt.timezone.utc).timestamp() - MIDNIGHT
    z = dict(pts=pts, start=np.array([0, len(planes[0])]), length=np.array([len(p) for p in planes]),
             icao=np.array(["a1", "a2"]), reg=np.array(["N1", "N2"]), type=np.array(["C172", "B738"]),
             cat=np.array(["A1", "A3"]))
    monkeypatch.setattr(adsb, "cache_path", lambda date, box: archive)
    monkeypatch.setattr(adsb, "read_cache", lambda path: z)
    monkeypatch.setattr(flights, "_types", lambda data: {"C172": "L1P", "B738": "L2J"})
    folder = tmp_path / "flyby" / "2024-04-06"
    for _ in range(2):                       # the second one finds the folder of the first
        flights._build(folder, tmp_path, "2024-04-06", land)
        assert [p.name for p in folder.parent.iterdir()] == ["2024-04-06"]
    day = flights.load(tmp_path, "2024-04-06", land)
    assert len(day.first) == 1 and day.name(0) == "N1 C172" and abs(day.t.mean() - 30_000) < 5       # and no jet
    made = (folder / "about.npz").stat().st_mtime_ns
    flights.load(tmp_path, "2024-04-06", land)
    assert (folder / "about.npz").stat().st_mtime_ns == made            # kept
    monkeypatch.setattr(flights, "CODE", "changed")
    assert len(flights.load(tmp_path, "2024-04-06", land).first) == 1
    assert (folder / "about.npz").stat().st_mtime_ns != made            # but not when the code that made it has changed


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
