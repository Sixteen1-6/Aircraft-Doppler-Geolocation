"""Where to look: the states, drawn from their outlines, and boxes."""
import numpy as np
import pytest

from flyby import area
from flyby.ground import COLUMNS, ROWS, STEP
from flyby.units import EAST, NORTH, SOUTH, WEST, cos_lat, to_map


def holds(where, *places):
    """Which of these places, (lat, lon), lie in the area."""
    lat, lon = np.array(places, float).T
    return where.holds(*to_map(lat, lon)).tolist()


def test_a_state_and_its_neighbours():
    new_york = area.states("NY")
    assert new_york.name == "New York"
    assert holds(new_york, (40.876, -73.525), (42.89, -78.88), (44.70, -73.45), (41.07, -71.86)) == [True] * 4
    assert holds(new_york, (40.73, -74.30), (41.40, -73.20), (43.65, -79.38), (39.0, -95.0)) == [False] * 4


def test_a_state_counts_for_a_little_more_than_its_outline():
    """5 km over the border into another state, 25 km out to sea: the outlines are only rough."""
    kansas, maine = area.states("KS"), area.states("ME")
    assert holds(kansas, (40.04, -98.0), (40.06, -98.0)) == [True, False]               # its border is at 40 degrees
    assert holds(maine, (43.76, -69.32), (43.40, -69.32)) == [True, False]              # Monhegan Island; the open sea
    assert holds(area.states("VA"), (37.83, -75.99)) == [True]                          # Tangier Island
    assert holds(area.states("DC"), (38.90, -77.04)) == holds(area.states("VA"), (38.90, -77.04)) == [True]


def test_names_and_letters():
    assert area.states(" new  york,CT , ny").name == "Connecticut or New York"
    assert area.states("dc").name == "District of Columbia" and len(area.STATES) == 49
    for text, wrong in (("Ontario", "Ontario"), ("NY,", ""), ("NY,HI", "HI"), ("", "")):
        with pytest.raises(ValueError, match=f"'{wrong}' is none of the lower 48"):
            area.states(text)


def test_every_state_is_drawn_where_it_is():
    """Together they fill the country, and no spot of the sweep falls off the picture."""
    rng = np.random.default_rng(1)
    lat, lon = rng.uniform(SOUTH, NORTH, 20_000), rng.uniform(WEST, EAST, 20_000)
    held = {code: area.states(code).holds(*to_map(lat, lon)) for code in area.STATES}
    inland = (lat > 37) & (lat < 41) & (lon > -119) & (lon < -78)
    number = sum(v.astype(int) for v in held.values())
    assert (number[inland] > 0).all() and number.max() <= 4
    assert [code for code in held if not held[code].any()] in ([], ["DC"])                # too small for these points
    largest = sorted(held, key=lambda code: -(held[code] * np.cos(np.radians(lat))).sum())
    assert largest[:3] == ["TX", "CA", "MT"]
    edge = np.array([0.0, (ROWS - 1) * STEP]), np.array([0.0, (COLUMNS - 1) * STEP / cos_lat((ROWS - 1) * STEP)])
    assert not area.states("FL,WA,ME").holds(*edge).any()


def test_how_much_of_an_area_lies_in_another():
    kansas, middle = area.states("KS"), to_map(38.5, -98.4)[1]
    west = area.Area("the west", lambda y, x: x < middle, 0.9)
    assert area.part(west, kansas) == pytest.approx(0.5, abs=0.03)
    assert area.part(west, area.states("CO")) == 1 and area.part(west, area.states("ME")) == 0
    assert area.part(kansas, kansas) == 1 and 0 < area.part(kansas, area.states("NE")) < 0.1          # the border


def test_a_box():
    box = area.box(38.95, -95.05, 39.05, -94.95)
    assert holds(box, (39.0, -95.0), (39.053, -95.0), (39.0, -95.055)) == [True] * 3                 # and one spot more
    assert holds(box, (39.06, -95.0), (39.0, -95.06), (38.94, -95.0), (39.0, -94.94)) == [False] * 4
