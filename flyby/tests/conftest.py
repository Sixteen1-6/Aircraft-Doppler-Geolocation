"""A small made-up world for the tests: flat ground, a few straight flights, and the lines they would draw at one place.

It checks that the code does what it says. It says nothing about how well recordings are located: only real recordings
can (docs/ACCURACY.md).
"""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from flyby import flights, ground, lines
from flyby.units import BIN, EAR, GEOID, M_LAT, M_LON, SOUND, to_map

HEIGHT = 300.0                 # m above the sea, everywhere
PLACE, START, LENGTH = (39.0, -95.0), 50_000.0, 1800.0
MIDNIGHT = 1.7e9 // 86_400 * 86_400
LATE = 85_348.0                # the start in `two_days`: midnight comes just when the third plane passes


def points(lat, lon, t, speed, track, height, half=240.0, every=5.0):
    """What the archive holds of a plane that is over a place at time t (s since midnight), straight and level: time,
    lat, lon, pressure and GPS altitude (ft), ground speed (kt), track, climb."""
    s = np.arange(-half, half + 1, every)
    east, north = speed * math.sin(math.radians(track)) * s, speed * math.cos(math.radians(track)) * s
    feet = (HEIGHT + GEOID + height) / 0.3048
    p = np.empty((len(s), 8))
    p[:, 0], p[:, 1] = MIDNIGHT + t + s, lat + north / M_LAT
    p[:, 2] = lon + east / (M_LON * math.cos(math.radians(lat)))
    p[:, 3:] = feet, feet, speed / 0.514444, track, 0.0
    return p


def make_day(planes, land, names=None):
    """The planes, one array of points() each, as flights.Day would hold them."""
    start = np.cumsum([0] + [len(p) for p in planes])
    flight, s, plane = flights._resample(np.concatenate(planes), start[:-1], np.diff(start), np.arange(len(planes)),
                                         MIDNIGHT, land)
    day = flights.Day.__new__(flights.Day)
    day.flight, day.plane, day.midnight, day.date = flight, plane, MIDNIGHT, "2023-11-14"
    day.t, day.y, day.x, day.h, day.vy, day.vx, day.vz, day.above = s
    cells = flights._cells(day.y, day.x, day.above)
    day.order = np.lexsort((day.t, cells)).astype(np.int32)
    day.cell_start = np.searchsorted(cells[day.order], np.arange(flights.CELL_ROWS * flights.CELL_COLUMNS + 1))
    day.icao = day.registration = np.array(names or [f"N{i}TEST" for i in range(len(planes))])
    day.type, day.shape = np.full(len(planes), "C172"), np.full(len(planes), "L1P")
    day.index()
    return day


def heard(p, place, start, note=90.0):
    """The line that a plane draws at a place, worked out from the bare physics: when each bit of sound arrives, and how
    far the pitch is shifted then. None if it can't be heard."""
    lat, lon = place
    cl = math.cos(math.radians(lat))
    s = np.linspace(p[0, 0], p[-1, 0], 4000)
    x, y = (np.interp(s, p[:, 0], (p[:, 2] - lon) * M_LON * cl), np.interp(s, p[:, 0], (p[:, 1] - lat) * M_LAT))
    z = p[0, 4] * 0.3048 - (HEIGHT + GEOID + EAR)
    distance = np.sqrt(x * x + y * y + z * z)
    arrives = s - MIDNIGHT - start + distance / SOUND
    shift = np.gradient(s, arrives)                          # pitch heard over pitch made: time runs at another speed
    middle = float(arrives[np.argmin(np.gradient(shift, arrives))])
    at = middle + np.arange(lines.LONG) - lines.SIDE
    level = np.interp(at, arrives, np.log(shift) / BIN) + lines.SHIFTS + 2.3
    strength = np.where((np.abs(at - middle) < 45) & (at > arrives[0]) & (at < arrives[-1]), 30.0, 0.0)
    fall = -float(np.min(np.gradient(shift, arrives))) * SOUND
    return lines.Line(t=middle, fall=fall, middle=middle, near=middle, level=level, strength=strength,
                      harmonics=[(note, 9.0), (2 * note, 7.0)], spacing=0.0, false_finds=0.0,
                      stack=np.zeros((lines.LONG, 2 * lines.SHIFTS + 1), np.float32))


@pytest.fixture(scope="session")
def land():
    return np.full((ground.ROWS, ground.COLUMNS), HEIGHT, np.float32)


@pytest.fixture(scope="session")
def planes():
    """Four planes that pass the place, and 300 others in the country around it that day."""
    rng = np.random.default_rng(5)
    lat, lon = PLACE
    passes = [points(lat + 0.010, lon, START + 200, 55, 80, 700),
              points(lat - 0.004, lon + 0.012, START + 620, 62, 200, 900),
              points(lat, lon - 0.015, START + 1050, 48, 350, 500),
              points(lat + 0.012, lon - 0.012, START + 1500, 70, 130, 1100)]
    others = [points(lat + rng.uniform(-0.6, 0.6), lon + rng.uniform(-0.8, 0.8), rng.uniform(2000, 84_000),
                     rng.uniform(40, 90), rng.uniform(0, 360), rng.uniform(300, 2000)) for _ in range(300)]
    return passes + others


@pytest.fixture(scope="session")
def world(planes, land):
    """Their day, and the lines of the four."""
    return make_day(planes, land), [heard(p, PLACE, START) for p in planes[:4]]


@pytest.fixture(scope="session")
def two_days(planes, land):
    """The same planes later that day, so that the recording runs past midnight, and 20 more that are in the air just
    then: the two days as the archive would hold them, each with its own list of aircraft, and a day without the cut."""
    more = [points(33 + 0.2 * i, -110 + i, START - LATE + 86_200 + 21 * i, 40 + 2 * i, 17 * i, 500) for i in range(20)]
    whole = {f"N{i}TEST": p + np.r_[LATE - START, np.zeros(7)] for i, p in enumerate(planes + more)}
    midnight = MIDNIGHT + 86_400
    first = {name: p[p[:, 0] < midnight] for name, p in whole.items()}
    second = {name: p[p[:, 0] >= midnight] - np.r_[86_400.0, np.zeros(7)] for name, p in reversed(whole.items())}
    parts = ({name: p for name, p in day.items() if len(p)} for day in (first, second, whole))
    return [make_day(list(day.values()), land, list(day)) for day in parts]


@pytest.fixture(scope="session")
def place():
    return to_map(*PLACE)
