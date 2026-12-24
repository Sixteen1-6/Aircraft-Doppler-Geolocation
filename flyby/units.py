"""The map and the few physical constants that every step shares.

Places are held in metres on a plain map: y metres north of the southern edge, x metres east of the western edge as
measured at the equator. A distance east on the ground is x times the cosine of the latitude.
"""
import math

import numba as nb

SOUTH, NORTH, WEST, EAST = 24.0, 50.0, -125.0, -66.0    # degrees: the lower 48 states
M_LAT, M_LON = 110_950.0, 111_320.0                    # metres per degree north, and east at the equator
SOUND = 343.0                  # m/s. Flight speeds are stored as if sound had this speed (flights.sound_speed)
BIN = 0.005                    # one step of pitch, as a natural logarithm: half a percent
EAR = 2.0                      # m, the microphone's height above the ground
GEOID = -30.0                  # m, GPS height of the sea over the lower 48 states (it lies between -8 and -36 m)
EAR_GPS = EAR + GEOID          # ground height above the sea + EAR_GPS = the microphone's GPS height


@nb.njit(cache=True)
def cos_lat(y):
    """Cosine of the latitude y metres north of the southern edge."""
    return math.cos(math.radians(SOUTH + y / M_LAT))


def to_map(lat, lon):
    return (lat - SOUTH) * M_LAT, (lon - WEST) * M_LON


def to_degrees(y, x):
    return SOUTH + y / M_LAT, WEST + x / M_LON
