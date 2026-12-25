"""The flights of two days as one, for a recording that runs past midnight UTC.

The archive holds each UTC day by itself. Midnight UTC is 7 or 8 pm in New York and 4 or 5 pm in Los Angeles, when many
planes are in the air, and a flight that is under way then is in both days, half of it in each. flights.py carries every
track on for some seconds past its last point, and back from its first one. So the two halves of such a flight overlap
around midnight, and if they are at one place there, they are put together again in the middle of the overlap.
"""
import numpy as np

from . import flights
from .flights import DT, MIDNIGHT, MISPLACED
from .units import M_LAT, SOUTH

SAMPLES = ("t", "y", "x", "h", "vy", "vx", "vz", "above")
AIRCRAFT = ("icao", "registration", "type", "shape")


def join(day, after, until):
    """The flights of `day` and, up to `until` s after its midnight, those of `after`, the next day, as one Day."""
    joined = flights.Day.__new__(flights.Day)
    joined.date, joined.midnight = day.date, day.midnight
    for name in AIRCRAFT:
        setattr(joined, name, np.concatenate([getattr(day, name), getattr(after, name)]))
    _, first, which = np.unique(joined.icao, return_index=True, return_inverse=True)
    plane = first[which][len(day.icao):][after.plane]          # an aircraft of both days keeps its number of the first

    # an aircraft's last flight of the first day and its first one of the second: where they overlap, both are cut
    two = np.flatnonzero(np.diff(after.plane, prepend=-1))
    one = np.searchsorted(day.plane, plane[two], "right") - 1
    ends, begins = day.t[day.end[one] - 1], after.t[after.first[two]] + MIDNIGHT
    both = (one >= 0) & (day.plane[one] == plane[two]) & (ends >= begins)
    one, two, ends, begins = one[both], two[both], ends[both], begins[both]
    middle = DT * np.round((ends + begins) / (2 * DT))
    a = day.end[one] - 1 - ((ends - middle) / DT).astype(int)              # the sample of that moment in both days
    b = after.first[two] + ((middle - begins) / DT).astype(int)
    stays, comes = np.ones(len(day.t), bool), after.t < until - MIDNIGHT
    for i, end, k, begin in zip(a, day.end[one], b, after.first[two]):
        stays[i + 1:end] = comes[begin:k + 1] = False
    east = (day.x[a] - after.x[b]) * np.cos(np.radians(SOUTH + day.y[a] / M_LAT))
    same = np.sqrt(east ** 2 + (day.y[a] - after.y[b]) ** 2 + (day.h[a] - after.h[b]) ** 2) < MISPLACED

    # the flights of both days in one row, by aircraft and time as in a single day
    number = np.full(len(after.plane), -1)
    number[two[same]] = one[same]
    new = np.flatnonzero((number < 0) & (after.t[after.first] < until - MIDNIGHT))
    number[new] = len(day.plane) + np.arange(len(new))
    plane = np.concatenate([day.plane, plane[new]]).astype(day.plane.dtype)
    order = np.lexsort((np.concatenate([day.t[day.first], after.t[after.first[new]] + MIDNIGHT]), plane))
    place = np.empty(len(order), np.int32)
    place[order] = np.arange(len(order))
    joined.plane, joined.flight = plane[order], place[np.concatenate([day.flight[stays], number[after.flight[comes]]])]
    k = np.argsort(joined.flight, kind="stable")
    joined.flight = joined.flight[k]
    for name in SAMPLES:
        values = np.concatenate([getattr(day, name)[stays], getattr(after, name)[comes]])
        if name == "t":
            values[stays.sum():] += MIDNIGHT
        setattr(joined, name, values[k])
    cells = flights._cells(joined.y, joined.x, joined.above)
    joined.order = np.lexsort((joined.t, cells)).astype(np.int32)
    joined.cell_start = np.searchsorted(cells[joined.order], np.arange(flights.CELL_ROWS * flights.CELL_COLUMNS + 1))
    for name in flights.COLUMNS_SAVED:
        getattr(joined, name).flags.writeable = False          # like a saved day's: numba has the code for those
    joined.index()
    return joined
