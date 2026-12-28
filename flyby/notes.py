"""Does it sound like that aircraft? The notes that are heard against the ones that the aircraft makes.

The sound of a fly-over is averaged along its own falling line. That takes the motion out, and what stands out then are
the notes of the thing itself (lines.py). An aircraft has notes of its own: its propeller or rotor turns so many times a
second, every blade beats once per turn, every cylinder fires once in two turns of the engine, and each of these sources
sounds at its multiples. AIRCRAFT says how fast a type turns, and how often per turn each of its sources sounds.

A place and a start that put a plane on a line also say how much motion there was, and so at which pitch the notes lie
at the plane itself. Every note that is heard is then one of the plane's own or a stranger. How well do they agree?

    product over the notes heard of ( STRANGE + (1 - STRANGE) * mean over the sources that are heard of
                                      how closely the note lies on one of the source's notes / how many it has )

where the clearer a note is, the more it counts. So a plane that has notes everywhere explains anything, and gets
nothing for it. One whose few notes are just the ones that are heard gets much, and one that ought to have others gets
next to nothing: none missing, none left over. Taken is the mean over all speeds at which the type may turn and over
which of its sources are heard. The worth of a match is

    ln( how well this plane agrees  /  how well the planes of the day do on average, at the pitches luck gives them )

so luck is measured in the same run, as it is for the curves (match.py): it gains w points at most one time in exp(w).

Which type an aircraft is, is one fact, however often it passes. So the passes of one aircraft are compared together
with the planes of the day, and not each pass anew (match.note_worth_known). What they are worth is the sum of their
worths, less

    ln( the mean over the planes of the day of the product of what the passes are worth to them, as odds )

where that is above 0. For one pass it is 0. An aircraft of a rare type gains its rareness once, by all of its passes
together. Two aircraft are two facts, also when they are of the same type.

It is one calculation for everything that flies. A type that isn't in the table is judged by the kind of its engine
instead, as before (engines.py).
"""
import functools
import itertools
import math

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .listen import LOW, PITCHES
from .units import BIN

# Three numbers counted at known places (docs/ACCURACY.md)
OFF_KEY = 2.5                  # rows: how far a note lies off the multiple that it is (standard deviation)
STRANGE = 0.05                 # the part of the notes heard along a plane's line that aren't the plane's
OTHERWISE = 0.08               # the part of the planes that don't turn as their handbook says, or have other blades

LOUDEST = 24                   # at most so many notes of a fly-over count, the clearest
STEP = 0.5                     # rows: steps in which turning speeds are tried
REACH = 60                     # rows: a plane's own pitch is looked at this far either way of where the line was found
SURE = 0.015                   # how exactly a speed is known: a governor keeps it, and the pitch is read, within 1.5 %
SLOWEST = 0.7                  # a piston engine flies with 70 to 100 % of the highest speed it is allowed
WIDE = 40.0                    # rows: how smoothly the notes of a recording are taken to be spread over the pitches
FEW = 10                       # and as many evenly spread ones are added


def _piston(blades, cylinders, gear=1.0):
    """How often per turn of the propeller its blades beat, and an engine that turns `gear` times as fast fires: all
    cylinders, those on one side, a single one."""
    return blades, gear * cylinders / 2, gear * cylinders / 4, gear / 2


# Looked up type by type in type certificates, pilots' handbooks and, where these name none, what pilots write: types
# (ICAO); turns a minute of the propeller or main rotor, for piston engines the highest that is allowed, for governed
# ones the slowest and the fastest that are flown in climb, cruise and descent; and how often per turn each source
# sounds. A type stands in as many rows as it has variants. In it are the 136 types that are in the air most: 89 % of
# all time in the air on eight days drawn by chance from 2025 and 2026, jets and balloons left out, or 95 % of the time
# of those whose type is known.
AIRCRAFT = (
    # four cylinders, two blades
    ("C172 P28A PA44 AA5 C72R M20P P28R DA40 C177 C77R PA30 BE95 PA23 BE23 BE24 BE76 PA18 PA22 BL8 HUSK RV4 RV6 RV7 "
     "RV8 RV9 RV14 TWEN PA24", 2700, _piston(2, 4)),
    ("CH7A CH7B DV20", 2800, _piston(2, 4)),
    ("C150 C162", 2750, _piston(2, 4)),
    ("PA38", 2600, _piston(2, 4)),
    ("C152", 2550, _piston(2, 4)),
    ("DA40 DA42 SR20", 2700, _piston(3, 4)),
    # six cylinders
    ("PA24 PA32 P32R BE33 BE35 BE36 BE55 BE58 C170 M20T RV10 SR20", 2700, _piston(2, 6)),
    ("C185 C206", 2850, _piston(2, 6)),
    ("PA34", 2800, _piston(2, 6)),
    ("C310 AC50", 2625, _piston(2, 6)),
    ("C182 C180 PA46", 2600, _piston(2, 6)),
    ("PA27 P28B", 2575, _piston(2, 6)),
    ("C82R C82S C82T", 2400, _piston(2, 6)),
    ("PA32 P32R BE33 BE35 BE36 BE55 BE58 BT36 C310 C340 C402 C414 T206 T210 P210 M20P SR20 SR22 S22T", 2700,
     _piston(3, 6)),
    ("C185 C206 C210", 2850, _piston(3, 6)),
    ("PA34", 2800, _piston(3, 6)),
    ("COL4", 2600, _piston(3, 6)),
    ("PA31 M20T AC50 AEST", 2575, _piston(3, 6)),
    ("PA46", 2500, _piston(3, 6)),
    ("C182 C82R C82S C82T", 2400, _piston(3, 6)),
    ("S22T", 2500, _piston(4, 6)),
    ("P212", 2575, _piston(4, 6)),
    # geared engines: Rotax 912 and its kin, diesels, and the big Continental of the Cessna 421
    ("RV12 FDCT P06T SIRA", 2388, _piston(2, 4, 2.4286)),
    ("DV20", 2385, _piston(2, 4, 2.4286)),
    ("CRUZ FDCT SLG4", 2388, _piston(3, 4, 2.4286)),
    ("PIAT", 2552, _piston(2, 4, 2.2727)),
    ("DA42 DA62 DA40", 2300, _piston(3, 4, 1.69)),
    ("C421", 2275, _piston(3, 6, 1.4993)),
    # turboprops: only the blades have a note
    ("PC12 EPIC", (1700, 1700), (4,)),
    ("EPIC", (1500, 1700), (5,)),
    ("PC12", (1550, 1700), (5,)),
    ("P46T TEX2", (2000, 2000), (4,)),
    ("P46T", (2000, 2000), (5,)),
    ("TBM7 TBM8", (1600, 2000), (4,)),
    ("TBM7 TBM8", (1600, 2000), (5,)),
    ("TBM9", (1925, 2000), (5,)),
    ("BE20", (1700, 1900), (3,)),
    ("BE20", (1600, 1900), (4,)),
    ("B350 BE30", (1500, 1700), (4,)),
    ("BE9L", (1900, 2000), (3,)),
    ("BE9L", (1700, 2000), (4,)),
    ("BE10", (1900, 1900), (3,)),
    ("BE10", (1900, 1940), (4,)),
    ("BE9T", (1700, 1900), (4,)),
    ("BE99", (2200, 2200), (3,)),
    ("B190", (1450, 1550), (4,)),
    ("C208", (1600, 1900), (3,)),
    ("C425", (1700, 1850), (3,)),
    ("C441", (1920, 2000), (3,)),
    ("C441", (1920, 2000), (4,)),
    ("DHC6", (1650, 2000), (3,)),
    ("DH3T", (1800, 2000), (3,)),
    ("DH3T", (1527, 1591), (4,)),
    ("K100", (2000, 2200), (4,)),
    ("AT8T", (1700, 1700), (5,)),
    ("P180", (1800, 2000), (5,)),
    ("SW4 MU2", (1527, 1543), (4,)),
    ("MU2", (1920, 1940), (3,)),
    ("DH8A DH8C", (900, 1050), (4,)),
    ("DH8D", (850, 900), (6,)),
    ("AT75", (984, 984), (6,)),
    ("SF34", (1230, 1230), (4,)),
    ("SB20", (950, 950), (6,)),
    ("E120", (1105, 1300), (4,)),
    ("C130", (1020, 1020), (4,)),
    ("C30J", (1020.7, 1020.7), (6,)),
    ("V22", (333, 397), (3,)),
    # helicopters: main rotor, tail rotor (blades times how much faster it turns), and the engine if it has cylinders.
    # Tail rotors whose blades are unevenly spaced have no single note and are left out.
    ("R22", (520, 530), (2, 12.818, *_piston(0, 4, 5.0055)[1:])),
    ("R44", (404, 408), (2, 11.899, *_piston(0, 6, 6.6604)[1:])),
    ("R66", (408, 408), (2, 11.899)),
    ("B06", (394, 395), (2, 12.944)),
    ("B505", (383, 383), (2, 12.908)),
    ("B407", (413, 413), (4, 12.087)),
    ("B429", (395, 395), (4,)),
    ("AS50", (375, 405), (3, 10.588)),
    ("EC30", (375, 405), (3,)),
    ("EC35", (383, 417), (4,)),
    ("EC45", (368, 398), (4, 11.326)),
    ("EC45", (370, 410), (4,)),
    ("AS65", (350, 365), (4,)),
    ("A119", (384, 392), (4, 10.86)),
    ("A139", (296, 296), (5, 19.39)),
    ("H500", (473, 492), (5, 11.93)),
    ("H500", (469, 489), (4, 12.87)),
    ("S76", (293, 313), (4, 21.99)),
    ("H60", (257.8, 257.8), (4, 18.46)),
    ("H47", (225, 225), (3,)),
)
TYPES = tuple(sorted({t for types, *_ in AIRCRAFT for t in types.split()}))


def heard(along, noise, offset, stands_out):
    """The notes in the mean strength of every row along a line: rows that stand out and are the highest within three,
    clearest first. [n, 2]: how far each lies above LOW (rows, between the rows too) where the plane's own pitch is
    taken to be, and its strength in standard deviations. offset: rows by which the line's first pitch lies above it."""
    z = along / noise
    r = np.arange(3, PITCHES - 3)
    r = r[(z[r] >= stands_out) & (z[r] == np.max([z[r + k] for k in range(-3, 4)], axis=0))]
    r = r[np.argsort(-z[r], kind="stable")][:LOUDEST]
    a, b, c = z[r - 1], z[r], z[r + 1]
    between = 0.5 * (a - c) / np.minimum(a - 2 * b + c, -1e-9)
    return np.column_stack([r + np.clip(between, -0.5, 0.5) - offset, b])


HIGHEST = 1200                 # rows: the highest multiple of a turn that is heard, some 400


@functools.lru_cache(None)
def _source(often):
    """The notes of a source that sounds so often per turn: where they lie, in rows above one turn, and how closely each
    pitch lies on one of them, a density per row on a grid of STEP."""
    at = np.log(often * np.arange(1, int(math.exp(HIGHEST * BIN) / often) + 1)) / BIN
    at = at[at >= 0]
    grid, k = np.zeros(int(HIGHEST / STEP) + 2), at / STEP
    low = np.floor(k).astype(int)
    np.add.at(grid, low, 1 - (k - low))
    np.add.at(grid, low + 1, k - low)
    return at, gaussian_filter1d(grid, OFF_KEY / STEP) / STEP


def _spread(lines):
    """How likely a note is heard at each pitch, whatever made it: density per row over the picture's rows, from all
    notes of this recording and FEW evenly spread ones."""
    count = np.full(PITCHES, FEW / PITCHES)
    for x in lines:
        np.add.at(count, np.clip(np.round(x.notes[:, 0]).astype(int), 0, PITCHES - 1), 1.0)
    count = gaussian_filter1d(count, WIDE, mode="reflect")
    return count / count.sum()


def agree(lines):
    """How well each type of TYPES agrees with each line, if the plane's own pitch lies so many rows above where the
    line was found: [line, type, REACH + rows]. A line without notes agrees with all of them alike."""
    one_turn = [_turn(turns) for _, turns, _ in AIRCRAFT]              # rows above LOW: the slowest and the fastest
    z0 = math.floor((min((a for a, _ in one_turn), default=0) - REACH) / STEP) - 1
    z = np.arange(z0, math.ceil((max((b for _, b in one_turn), default=0) + REACH) / STEP) + 2)
    spread, sung = _spread(lines), [j for j, x in enumerate(lines) if len(x.notes)]
    up = np.arange(-REACH, REACH + 1)
    out, variants = np.zeros((len(lines), len(TYPES), len(up))), np.zeros(len(TYPES))
    known = {}
    for (types, _, sources), (a, b) in zip(AIRCRAFT, one_turn):
        # the plane's own pitch lies `up` rows higher, so a turn lies as much lower among the notes as heard
        first, last = (np.round((v - up) / STEP).astype(int) - z0 for v in (a, b))
        mean = np.ones((len(lines), len(up)))
        if sung:
            total = _agree([lines[j].notes for j in sung], sources, z, first[-1], last[0], spread, known)
            total = np.concatenate([np.zeros((len(sung), 1)), np.cumsum(total, axis=1)], axis=1)
            mean[sung] = (total[:, last + 1 - first[-1]] - total[:, first - first[-1]]) / (last + 1 - first)
        for k in [TYPES.index(t) for t in types.split()]:
            out[:, k] += mean
            variants[k] += 1
    return out / variants[:, None]


def _turn(turns):
    """One turn a second of the slowest and the fastest speed in flight, in rows above LOW."""
    slowest, fastest = turns if isinstance(turns, tuple) else (SLOWEST * turns, turns)
    return [math.log(v / 60 / LOW) / BIN for v in (slowest * (1 - SURE), fastest * (1 + SURE))]


def _agree(notes, sources, z, first, last, spread, known):
    """The product over the notes of each line, for a turn that lies z[first] to z[last] steps above LOW: [line, step].
    The mean over which of the sources are heard: any one, or any of them together. known: what was worked out for other
    aircraft, how closely each note lies on each source's notes at every step."""
    at, strength = np.concatenate(notes).T
    begin = np.r_[0, np.cumsum([len(x) for x in notes])[:-1]]
    counts = strength * np.repeat([len(x) / x[:, 1].sum() for x in notes], [len(x) for x in notes])
    for often in set(sources) - set(known):
        where, close = _source(often)
        row = np.round(where[:, None] + z[::8] * STEP).astype(int)     # [note, step], rows above LOW
        many = np.where((row >= 0) & (row < PITCHES), spread[np.clip(row, 0, PITCHES - 1)], 0).sum(0)
        k = np.round(at[:, None] / STEP).astype(int) - z
        on = np.where((k >= 0) & (k < len(close)), close[np.clip(k, 0, len(close) - 1)], 0)
        known[often] = on / np.maximum(np.interp(z, z[::8], many), 1e-9)
    on, sources = [known[often][:, first:last + 1] for often in sorted(set(sources))], len(set(sources))
    out = 0
    for n in range(1, sources + 1):
        for some in itertools.combinations(on, n):
            fits = np.log(STRANGE + (1 - STRANGE) * sum(some) / n)
            out = out + np.exp(np.add.reduceat(counts[:, None] * fits, begin))
    return out / (2 ** sources - 1)


def worth(agreed, share, pitch):
    """What the notes add to a match: ln(this type / the planes of the day), [line, type, REACH + rows]. share: how
    many of the planes heard that day are of each type; pitch: [line, REACH + rows], how often luck puts a plane's own
    pitch there."""
    about = np.einsum("jtr,t,jr->j", agreed, share / max(share.sum(), 1e-300), pitch)
    return np.log((1 - OTHERWISE) * agreed / about[:, None, None] + OTHERWISE)
