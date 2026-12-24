"""The note of an engine tells its kind.

A propeller engine sounds at multiples of one frequency. For a four-cylinder engine they lie 67 to 94 Hz apart (two
blades, two strokes per turn), for a six-cylinder one 47 to 70 Hz (three strokes per turn against two or three blades)
or half of that, and a turboprop has one clean high note, its blades passing. The Doppler shift is taken out first, so
this is the spacing at the plane itself. Which kind an aircraft has follows from its ICAO type.
"""
import numpy as np

from .units import BIN

OTHER, FOUR, SIX, TURBOPROP = range(4)
NAMES = ("unknown engine", "four cylinders", "six cylinders", "turboprop")
FOUR_CYLINDERS = {
    "AA1", "AA5", "BE19", "BE23", "BE24", "BE76", "BE77", "BE95", "BL7", "BL8", "BR23", "C120", "C140", "C150",
    "C152", "C162", "C172", "C177", "C72R", "C77R", "CH60", "CH65", "CH70", "CH7A", "CH7B", "COZY", "CRUZ", "CTLS",
    "DA20", "DA40", "DA42", "DR40", "DV20", "ERCO", "EVSS", "FDCT", "G115", "GA7", "GLAS", "HUSK", "IR23", "J3",
    "JAB4", "KFOX", "L8", "LGEZ", "LNC2", "M20P", "P06T", "P208", "P2002", "P28A", "P28R", "PA11", "PA12", "PA14",
    "PA15", "PA16", "PA17", "PA18", "PA20", "PA22", "PA30", "PA38", "PA39", "PA44", "PIVI", "RV12", "RV14", "RV3",
    "RV4", "RV6", "RV7", "RV8", "RV9", "SAVG", "SIRA", "SLG2", "T67", "TAMP", "TB10", "TB9", "TOBA", "VEZE",
}
EDGES = np.log([33.0, 50.0, 70.0, 94.0, 205.0])        # Hz, spacing of the harmonics at the plane: four classes
# How often each kind of engine falls into each class: 64 fly-overs with known planes (build clips), smoothed
CHANCE = np.array([[0.25, 0.25, 0.25, 0.25],
                   [0.17, 0.06, 0.72, 0.05],
                   [0.34, 0.54, 0.05, 0.07],
                   [0.04, 0.04, 0.12, 0.80]])
TRIED = np.exp(np.arange(np.log(33.0), np.log(205.0), 0.004))    # Hz
OFF, ENOUGH, HIGHEST = 0.012, 0.88, 16                 # a harmonic lies this close (ln) to a multiple; one explains
                                                       # this much of the strength; up to this multiple


def kind_of(type_code, shape):
    """The kind of engine from the ICAO type ("C172") and its three-letter shape ("L1P": landplane, one piston)."""
    if len(shape) != 3 or shape[0] in "HG":            # helicopters have a note of their own
        return OTHER
    if shape[2] == "T":
        return TURBOPROP
    if shape[2] != "P":
        return OTHER
    return FOUR if type_code in FOUR_CYLINDERS else SIX


def spacing(lines):
    """The largest spacing (Hz) that explains the harmonics heard, or 0. lines: (frequency, strength) of each."""
    f = np.array([a for a, _ in lines], float)
    w = np.array([b for _, b in lines], float) ** 2
    multiple = f[None] / TRIED[:, None]
    n = np.maximum(1, np.round(multiple))
    off = np.abs(multiple / n - 1)
    fits = (off < OFF) & (n <= HIGHEST)
    explained = (fits * w).sum(1) / w.sum()
    good = np.flatnonzero(explained >= ENOUGH)
    if not len(good):
        return 0.0
    near = np.flatnonzero(np.abs(np.log(TRIED / TRIED[good[-1]])) < OFF)
    error = (off * w * fits).sum(1) / np.maximum((fits * w).sum(1), 1e-9) + 10 * (explained < ENOUGH)
    return float(TRIED[near[np.argmin(error[near])]])


def worth(common):
    """What a class is worth for each kind of engine: ln(its chance for that kind / its chance for the planes about).
    common: how often each kind of engine passes over a place that day."""
    share = np.asarray(common, float) / np.sum(common)
    about = (share[1:, None] * CHANCE[1:]).sum(0) / max(share[1:].sum(), 1e-9)
    table = np.log(CHANCE / about)
    table[OTHER] = 0
    return table


def bins(hz):
    """Pitch in steps of half a percent."""
    return np.log(hz) / BIN
