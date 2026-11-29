"""Grid, areas, outline and week arithmetic. Hand-written inputs here are geometry only."""
from __future__ import annotations

import math

import numpy as np
import pytest
from conftest import OYSTER_BAY

from birdloc import grid
from birdloc.config import DEFAULT

R = DEFAULT.earth_radius_km


def test_week_from_date():
    assert grid.week_of("2026-01-01") == 1
    assert grid.week_of("2026-01-07") == 1
    assert grid.week_of("2026-01-08") == 2
    assert grid.week_of("2026-01-22") == 4
    assert grid.week_of("2026-01-31") == 4          # days 29 to 31 stay in the month's fourth week
    assert grid.week_of("2026-09-08") == 34         # the Oyster Bay recording
    assert grid.week_of("2026-12-31") == 48
    with pytest.raises(ValueError):
        grid.week_of("2026-13-01")


def test_rectangle_area_and_distance():
    # a 1 x 1 degree rectangle on the equator, and a whole hemisphere
    assert grid.rect_area_km2(0, 1, 1) == pytest.approx(R ** 2 * math.radians(1) * math.sin(math.radians(1)))
    assert grid.rect_area_km2(0, 90, 360) == pytest.approx(2 * math.pi * R ** 2)
    assert float(grid.haversine_km(0, 0, 1, 0)) == pytest.approx(R * math.radians(1))        # 111.195 km
    assert float(grid.haversine_km(40, -100, 40, -100)) == 0.0
    assert float(grid.haversine_km(0, 0, 0, 180)) == pytest.approx(math.pi * R)


def test_even_odd_with_a_hole():
    square = np.array([[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]], dtype=float)
    hole = np.array([[1, 1], [3, 1], [3, 3], [1, 3], [1, 1]], dtype=float)
    lats, lons = [0.5, 2.0, 5.0], [0.5, 2.0, 3.5, 4.5]
    got = grid.points_on_land(lats, lons, [square, hole])
    assert got.tolist() == [[True, True, True, False], [True, False, True, False], [False, False, False, False]]


def test_outline_follows_the_shoreline():
    rings, sha = grid.load_outline()
    assert len(sha) == 64 and len(rings) >= 20
    assert not grid.point_on_land(43.5, -87.0, rings)       # mid Lake Michigan
    assert grid.point_on_land(40.8, -73.2, rings)           # Long Island
    assert grid.point_on_land(38.5, -98.0, rings)           # Kansas
    assert not grid.point_on_land(30.0, -70.0, rings)       # Atlantic
    assert not grid.point_on_land(52.0, -100.0, rings)      # Canada


def test_grid_cells_and_prior():
    g = grid.build_grid()
    assert g.step == 0.25 and g.lattice == 5
    assert g.n_cells == 13566
    assert g.total_area_km2 == pytest.approx(7.829e6, rel=1e-3)
    assert g.prior.sum() == pytest.approx(1.0)
    assert g.land_fraction.min() == pytest.approx(1 / 25) and g.land_fraction.max() == 1.0
    # a fully inland cell weighs cos(latitude of its centre): the exact rectangle area is proportional to it
    inland = np.flatnonzero(g.land_fraction == 1.0)
    centre = g.lat0 + g.step * (g.row[inland] + 0.5)
    ratio = g.area_km2[inland] / np.cos(np.radians(centre))
    assert ratio.max() / ratio.min() == pytest.approx(1.0, abs=1e-12)
    assert np.allclose(g.lat[inland], centre)               # evaluated at the centre when all of it is land


def test_oyster_bay_is_in_a_coastal_cell():
    g = grid.build_grid()
    cell, snap = g.locate_cell(*OYSTER_BAY)
    assert snap == 0.0 and cell == g.cell_of(*OYSTER_BAY) >= 0
    south, west, north, east = g.bounds(cell)
    assert south <= OYSTER_BAY[0] < north and west <= OYSTER_BAY[1] < east
    assert 0 < g.land_fraction[cell] < 1                    # a shoreline cell: kept, with part of its area
    assert g.area_km2[cell] == pytest.approx(grid.rect_area_km2(south, north, 0.25) * g.land_fraction[cell])


def test_a_place_off_the_grid_snaps_to_the_nearest_cell():
    g = grid.build_grid()
    assert g.cell_of(36.0, -70.0) == -1                     # open Atlantic
    cell, snap = g.locate_cell(36.0, -70.0)
    assert cell >= 0 and snap > DEFAULT.snap_flag_km
    assert snap == pytest.approx(float(grid.haversine_km(36.0, -70.0, g.lat[cell], g.lon[cell])))
    # the nearest cell by great-circle distance, not by degrees (which would pick cell 8347, 587 km away)
    assert cell == int(np.argmin(grid.haversine_km(36.0, -70.0, g.lat, g.lon))) == 3849
    assert snap == pytest.approx(496.04, abs=0.01)
    # just off the Florida Keys: outside every cell, but nearer than the 50 km flag
    assert g.cell_of(25.0, -80.0) == -1
    cell, snap = g.locate_cell(25.0, -80.0)
    assert cell == int(np.argmin(grid.haversine_km(25.0, -80.0, g.lat, g.lon)))
    assert 0 < snap < DEFAULT.snap_flag_km and snap == pytest.approx(46.83, abs=0.01)


def test_coarse_grids_use_the_same_rules():
    for step, n in ((1.0, 908), (3.0, None)):
        g = grid.build_grid(step)
        if n:
            assert g.n_cells == n
        assert g.total_area_km2 == pytest.approx(7.83e6, rel=1e-2)      # 25 sample points per cell: coarser
