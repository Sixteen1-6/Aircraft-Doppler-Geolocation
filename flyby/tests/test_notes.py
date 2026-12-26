"""The notes that an aircraft makes, how well those that are heard agree with them, and what that is worth."""
import math
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import LENGTH, START

from flyby import engines, match, notes, run, sweep
from flyby.lines import SHIFTS, STANDS_OUT
from flyby.listen import FREQUENCY, LOW, PITCHES
from flyby.units import BIN, cos_lat

HERE = notes.REACH             # the plane's own pitch lies where the line was found


def sung(hz, strength=None):
    """A line with these notes, Hz as the plane makes them."""
    at = np.log(np.asarray(hz, float) / LOW) / BIN
    return SimpleNamespace(notes=np.column_stack([at, np.full(len(at), 8.0) if strength is None else strength]))


def agreed(line, code, up=0):
    return notes.agree([line])[0, notes.TYPES.index(code), HERE + up]


ROTOR = 408 / 60               # turns a second of an R44's main rotor
R44 = [2 * ROTOR * n for n in (3, 4, 5, 6)] + [11.9 * ROTOR * n for n in (1, 2, 3)]
CARAVAN = [3 * 1750 / 60 * n for n in range(1, 7)]
SKYHAWK = [2350 / 60 * n for n in (1, 2, 3, 4, 6, 8)]


def test_the_table_is_sound():
    for types, turns, sources in notes.AIRCRAFT:
        slowest, fastest = turns if isinstance(turns, tuple) else (turns, turns)
        assert 200 < slowest <= fastest < 3000 and min(sources) > 0, types
        assert len(set(types.split())) == len(types.split())
    assert len(set(notes.TYPES)) == len(notes.TYPES) > 130


def test_an_aircraft_sounds_like_itself():
    """Each set of notes agrees best with the aircraft that makes it, whichever the others are."""
    for hz, code in ((R44, "R44"), (CARAVAN, "C208"), (SKYHAWK, "C172")):
        others = {t: agreed(sung(hz), t) for t in ("R44", "C208", "C172", "DH8D", "B407")}
        assert max(others, key=others.get) == code, others


def test_none_missing_none_left_over():
    whole = agreed(sung(CARAVAN), "C208")
    assert whole > 20 * agreed(sung(CARAVAN[:3] + [f * 1.06 for f in CARAVAN[3:]]), "C208")        # strangers
    every_second = sung(CARAVAN[1::2])                 # the first note and the third are missing: another aircraft
    assert agreed(every_second, "C208") < agreed(sung(CARAVAN[:3]), "C208")


def test_the_motion_is_taken_out():
    """Heard 5 % too high, because the line was found so much too high: at the right pitch the rotor is right again."""
    high = sung([f * math.exp(10 * BIN) for f in R44])
    table = notes.agree([high])[0, notes.TYPES.index("R44")]
    assert abs(int(np.argmax(table)) - HERE + 10) <= 4 and table[HERE - 10] > 100 * table[HERE + 10]


def test_a_clear_note_counts_more():
    hz = [*CARAVAN, 300.0]                             # one stranger
    loud, faint = (agreed(sung(hz, [9.0] * 6 + [s]), "C208") for s in (30.0, 4.1))
    assert faint > loud


def test_luck_gains_nothing():
    """What the notes are worth for a plane, as odds, is 1 on average over the planes of the day at the pitches of
    luck. So by luck nobody gains w points more often than one time in exp(w)."""
    rng = np.random.default_rng(2)
    lines = [sung(R44), sung(CARAVAN), sung(np.sort(rng.uniform(60, 800, 9))), sung([])]
    share, pitch = rng.uniform(0, 1, len(notes.TYPES)) ** 4, rng.uniform(0, 1, (4, 2 * notes.REACH + 1))
    pitch /= pitch.sum(1, keepdims=True)
    table = notes.worth(notes.agree(lines), share, pitch)
    odds = np.einsum("jtr,t,jr->j", np.exp(table), share / share.sum(), pitch)
    assert odds == pytest.approx(np.ones(4), rel=1e-6)
    assert table.min() >= math.log(notes.OTHERWISE) - 1e-9
    assert np.abs(table[3]).max() < 1e-9               # a line without notes says nothing


def test_notes_are_read_from_the_picture():
    """Rows that stand out, between the rows, clearest first; and moved to the pitch where the line was found."""
    along = np.random.default_rng(3).normal(0, 1, PITCHES)
    r = np.arange(PITCHES)
    for at, s in ((200.3, 12.0), (340.0, 25.0)):
        along += s * np.exp(-0.5 * ((r - at) / 1.2) ** 2)
    found = notes.heard(2 * along, 2.0, 7, STANDS_OUT)
    assert found[:2, 0] == pytest.approx([340 - 7, 200.3 - 7], abs=0.4) and found[0, 1] > found[1, 1] > 9
    assert (found[:, 1] >= STANDS_OUT * 0.99).all() and len(FREQUENCY) == PITCHES


@pytest.fixture(scope="module")
def tables(world, land):
    """The tables of the made-up day, its first plane an R44 and its second a type without an entry. The first line
    sounds like an R44."""
    day, lines = world
    kept = day.type.copy()
    day.type[0], day.type[1] = "R44", "ZZZZ"
    lines[0].notes = sung(R44).notes
    try:
        yield run.Search(day, land, lines, LENGTH, 2)
    finally:
        day.type[:], lines[0].notes = kept, np.zeros((0, 2))


def test_types_with_an_entry_and_without(tables, world):
    """A type of the table is judged by its notes, at the pitch that the place gives it. Any other one by the kind of
    its engine, as before."""
    search, note = tables, float(SHIFTS)
    kind = search.sky.kind
    assert kind[0] == match.KINDS + notes.TYPES.index("R44") and kind[1] == engines.kind_of("ZZZZ", "L1P")
    for spacing in (0.0, math.log(45), math.log(80)):
        by_kind = match.note_worth(search.notes, kind[1], 0, spacing, note)
        assert by_kind == (search.notes.classes[kind[1], 0 if spacing < 4 else 2] if spacing else 0)
        assert match.rough_note_worth(search.notes, kind[1], 0, spacing, note + 9) == by_kind
    own, others = (match.note_worth(search.notes, k, 0, 0.0, note) for k in (kind[0], kind[2]))
    assert own > 1 > others                            # one R44 among 303 Skyhawks, and it sounds like one
    assert match.note_worth(search.notes, kind[0], 0, 0.0, note + 30) < own
    far = match.note_worth(search.notes, kind[0], 0, 0.0, note + 500)
    assert far == pytest.approx(math.log(notes.OTHERWISE), abs=0.01)
    for off in (-3.0, 0.0, 3.5):                       # the first pass takes the best that is near
        assert match.rough_note_worth(search.notes, kind[0], 0, 0.0, note + off) >= own - 1e-9


def test_without_a_table_all_is_as_before(world, land, monkeypatch):
    monkeypatch.setattr(notes, "AIRCRAFT", ())
    monkeypatch.setattr(notes, "TYPES", ())
    day, lines = world
    search = run.Search(day, land, lines, LENGTH, 2)
    assert search.notes.exact.shape[1] == 0 and search.sky.kind.max() < match.KINDS


def test_the_first_pass_knows_the_pitch(tables, place):
    """The lines of the made-up world lie 2.3 rows above the planes' own pitch. So the first pass looks there."""
    def best(row):
        """What the right place gets if notes are worth 5 points for a plane whose own pitch lies in this row."""
        quick = np.zeros_like(tables.notes.quick)
        quick[:, :, quick.shape[2] // 2 + row] = 5.0
        found = sweep.sweep(tables.day, tables.sky, tables.lines, tables.tables, tables.notes._replace(quick=quick),
                            (START - 60, START + 60), LENGTH, 2, 2)
        near = (np.hypot((found.x - place[1]) * cos_lat(place[0]), found.y - place[0]) < 800)
        return found.value[near].max()

    without = best(40)
    assert max(best(2), best(3)) > without + 8 and best(-5) < without + 1
