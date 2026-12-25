"""The whole run on the made-up world: outcome.json, the line, and the report page."""
import json
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import LATE, LENGTH, PLACE, START, heard, points

from flyby import ahead, area, engines, flights, ground, lines, listen, report, run, verdict
from flyby.units import to_map


def test_windows():
    assert run._windows([(100, 200), (150, 300), (500, 600)]) == [(100, 300), (500, 600)]
    assert run._windows([(-50, 10), (86_390, 90_000)]) == [(0.0, 10), (86_390, 86_400.0)]
    assert run._windows([(90_000, 91_000)]) == []
    assert run.clock(3661.9) == "01:01:01"


@pytest.fixture
def stand_in(monkeypatch, world, land):
    """The made-up world instead of the recording's and the day's data."""
    day, made = world
    monkeypatch.setattr(listen, "read", lambda audio: np.zeros(int(LENGTH * listen.RATE), np.float32))
    empty = np.zeros((int(LENGTH / listen.HOP), listen.PITCHES), np.float32)
    monkeypatch.setattr(listen, "picture", lambda sound: empty)
    monkeypatch.setattr(lines, "find", lambda picture: made)
    monkeypatch.setattr(ground, "load", lambda data: land)
    monkeypatch.setattr(flights, "load", lambda data, date, ground: day)
    monkeypatch.setattr(ahead, "start", lambda data, date, cores: None)
    return made


AREA = (38.7, -95.3, 39.3, -94.7)


def test_located(stand_in, tmp_path, capsys):
    out = run.locate(tmp_path / "park <!--<script>.flac", "2023-11-14", tmp_path, tmp_path / "run",
                     [(START - 15, START + 15)], AREA, cores=2)
    assert out["outcome"] == verdict.LOCATED and out["places"] == [out["guess"]]
    assert abs(out["guess"]["lat"] - PLACE[0]) < 0.001 and abs(out["guess"]["lon"] - PLACE[1]) < 0.001
    assert out["guess"]["start_utc"] == "2023-11-14 13:53:20" and out["guess"]["planes"] == 4
    where = f"{out['guess']['lat']:.5f}, {out['guess']['lon']:.5f}"
    assert out["line"].startswith(f"located: {where}, recording started 2023-11-14 13:53:20 UTC")
    assert json.loads((tmp_path / "run" / "outcome.json").read_text())["line"] == out["line"]
    page = (tmp_path / "run" / "report" / "index.html").read_text()
    data = json.loads(page.split("const D = ")[1].split(";\n")[0])
    assert data["guess"] == out["guess"]
    assert [f["plane"]["name"] for f in data["fly_overs"]] == [f"N{i}TEST C172" for i in range(4)]
    assert data["starts"] == out["starts"] == [[START - 15, START + 15]] and data["area"] == list(AREA)
    assert len(data["places"]) > 1 and data["heard"] == 4
    assert data["audio"] == "park <!--<script>.flac" and "park <" not in page          # a name can't break the page
    assert "src=\"http" not in page and "/*DATA*/" not in page
    said = capsys.readouterr().out
    assert "4 fly-overs heard" in said and "Writing the report" in said


def test_a_state(stand_in, tmp_path):
    """The place is in Kansas. Asked about Nebraska, the program must not say "located", but where the place is."""
    def ask(state):
        out = run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path / state, state=state, cores=2)
        page = (tmp_path / state / "report" / "index.html").read_text()
        return out, json.loads(page.split("const D = ")[1].split(";\n")[0])

    right, page = ask("KS")
    assert right["outcome"] == verdict.LOCATED and right["state"] == page["state"] == "Kansas"
    assert right["outside"] is None and right["share"] < 1 and "in Kansas" in right["line"]
    wrong, page = ask("Nebraska")
    assert wrong["outcome"] == verdict.NOT_LOCATED and wrong["places"] == [] and "one outside does" in wrong["reason"]
    assert wrong["outside"] == page["outside"] == right["guess"]
    where = f"{right['guess']['lat']:.5f}, {right['guess']['lon']:.5f}"
    assert wrong["line"].endswith(f"but one outside does: {where}, started 2023-11-14 13:53:20 UTC")


def test_one_recording_and_several_questions(stand_in, monkeypatch, tmp_path):
    """A program with other clues listens once, asks twice, and says in the report where the clues came from."""
    listened, read = [], listen.read
    monkeypatch.setattr(listen, "read", lambda audio: listened.append(audio) or read(audio))
    recording, date = run.Recording(tmp_path / "a.flac", "2023-11-14", tmp_path, 2), "2023-11-14"
    kansas, south = area.states("KS"), to_map(38.9, -95.0)[0]
    birds = area.Area("the region the birds point to", lambda y, x: kansas.holds(y, x) & (y > south), 0.9)
    plain = recording.ask(run.question(date))
    near = recording.ask(run.question(date, [(START - 15, START + 15)], kansas, likely=birds))
    assert plain.outcome["outcome"] == near.outcome["outcome"] == verdict.LOCATED and len(listened) == 1
    assert plain.outcome["guess"]["lat"] == pytest.approx(near.outcome["guess"]["lat"], abs=0.001)
    likely = near.outcome["likely"]
    assert near.outcome["area"] == "Kansas" and likely["trust"] == 0.9 and likely["used"]
    whole = recording.ask(run.question(date, state="KS", likely=area.Area("the plains", kansas.holds, 0.9))).outcome
    assert not whole["likely"]["used"] and whole["outcome"] == verdict.LOCATED
    assert recording.steps.done[-1][2].endswith("the plains isn't used, because it says nothing about where in Kansas")
    near.outcome |= dict(outcome=verdict.AMBIGUOUS, reason="the clues contradict each other")
    out = recording.write(near, tmp_path / "run", ["The hum dates it.", "The birds sing in Kansas."])
    assert out["line"].startswith("ambiguous: the clues contradict each other")
    assert {"search", "search 2", "search 3", "report"} <= set(out["seconds"])
    assert json.loads((tmp_path / "run" / "outcome.json").read_text())["notes"] == out["notes"]
    data = json.loads((tmp_path / "run" / "report" / "index.html").read_text().split("const D = ")[1].split(";\n")[0])
    assert data["notes"] == out["notes"] and data["likely"]["name"] == birds.name and data["outcome"] == "ambiguous"
    asked = [run.question(date, state=s, likely=b) for s in ("KS", "NE") for b in (None, birds)]
    alone = [recording.ask(q).outcome for q in asked]
    recording.search.found.clear()
    recording.together(asked)                              # one sweep for all of them, and nothing else changes
    assert [recording.ask(q).outcome for q in asked] == alone and len(recording.search.found) == 1
    for trust in (0, 1, 90):
        with pytest.raises(ValueError, match="a chance between 0 and 1"):
            run.question(date, likely=area.Area("", kansas.holds, trust))


def test_several_files(stand_in, monkeypatch, tmp_path, capsys):
    """The same four planes in three files from a recorder whose clock is an hour slow: the same place. Before them it
    was tried for some seconds, 200 s earlier. That file is too short to be used, but every start is the first one's."""
    begun, length = {"125320": 0, "130820": 900, "131640": 1400}, {"125320": 800, "130820": 300, "131640": 300}
    held = iter([[replace(x, t=x.t - a, middle=x.middle - a, near=x.near - a) for x in stand_in if a < x.t < a + n]
                 for a, n in zip(begun.values(), length.values())])
    monkeypatch.setattr(listen, "read",
                        lambda path: np.zeros(length.get(path.stem[-6:], 9) * listen.RATE, np.float32))
    monkeypatch.setattr(listen, "picture", lambda sound: np.zeros((len(sound) // listen.RATE * 2, listen.PITCHES)))
    monkeypatch.setattr(lines, "find", lambda picture: next(held))
    recorded = [tmp_path / f"20231114_{name}.WAV" for name in ("131640", "125320", "125000", "130820")]
    out = run.locate(recorded, "2023-11-14", tmp_path, tmp_path / "run", [(START - 215, START - 185)], AREA, cores=2)
    assert out["outcome"] == verdict.LOCATED and out["guess"]["planes"] == 4
    assert abs(out["guess"]["lat"] - PLACE[0]) < 0.001 and abs(out["guess"]["lon"] - PLACE[1]) < 0.001
    assert out["guess"]["start_utc"] == "2023-11-14 13:50:00"           # that of the file left out, so it is named
    assert out["audio"].startswith("20231114_125000.WAV (too short, left out), 20231114_125320.WAV, ")
    said = capsys.readouterr().out
    assert "23 minutes of sound within 32 minutes" in said and " in 20231114_131640.WAV, followed" in said
    assert "1. 20231114_125000.WAV, 0 min, too short and left out\n" in said
    assert "3. 20231114_130820.WAV, 5 min, began 00:18:20 after the first\n" in said
    assert "Their names say when they began" in said
    page = json.loads((tmp_path / "run" / "report" / "index.html").read_text().split("const D = ")[1].split(";\n")[0])
    assert page["length"] == 1900 and [after for _, after in page["files"]] == [200, 1100, 1600]


def test_nothing_heard(stand_in, monkeypatch, tmp_path):
    monkeypatch.setattr(lines, "find", lambda picture: [])
    out = run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path / "run")
    assert out["outcome"] == verdict.NOT_LOCATED and out["guess"] is out["starts"] is out["area"] is None
    assert out["line"] == "not located: no plane can be heard passing"
    assert (tmp_path / "run" / "report" / "index.html").exists()


def test_a_page_that_fails_does_not_cost_the_answer(stand_in, monkeypatch, tmp_path):
    monkeypatch.setattr(lines, "find", lambda picture: [])
    monkeypatch.setattr(report, "write", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path / "run")
    assert json.loads((tmp_path / "run" / "outcome.json").read_text())["line"].startswith("not located: ")


def test_planes_that_are_not_in_the_flights(stand_in, monkeypatch, tmp_path):
    """Lines of planes that flew nowhere near: no place may be claimed."""
    other = [heard(points(39.0, -95.0 + 0.01 * i, START + 300 * i, 50 + 9 * i, 77 * i, 400 + 300 * i), PLACE, START)
             for i in range(1, 4)]
    monkeypatch.setattr(lines, "find", lambda picture: other)
    out = run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path / "run", None, AREA, cores=2)
    assert out["outcome"] != verdict.LOCATED
    assert bool(out["places"]) == (out["outcome"] == verdict.AMBIGUOUS)


def test_past_midnight(stand_in, two_days, monkeypatch, tmp_path, capsys):
    """A recording that runs into the next day is located by the planes of both."""
    monkeypatch.setattr(flights, "load", lambda data, date, ground: two_days[int(date == "2023-11-15")])
    out = run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path / "run", [(LATE - 15, LATE + 15)], AREA, 2)
    assert "those of 2023-11-15 until 00:35:00 among them" in capsys.readouterr().out
    assert out["outcome"] == verdict.LOCATED and out["guess"]["planes"] == 4
    assert out["guess"]["start_utc"] == "2023-11-14 23:42:28"


def test_when_the_next_day_is_read(stand_in, two_days, monkeypatch, tmp_path, capsys):
    """If the recording may run into it, but not with half a day of starts or more, whatever was asked before. If it
    can't be had, the first day has to do."""
    first, second, _ = two_days
    date, after, read = "2023-11-14", "2023-11-15", []
    days = {date: first, after: second}

    def load(data, day, ground):
        read.append(day)
        if isinstance(days[day], Exception):
            raise days[day]
        return days[day]

    monkeypatch.setattr(flights, "load", load)
    monkeypatch.setattr(run, "Search", lambda day, *_: SimpleNamespace(day=day))
    recording = run.Recording(tmp_path / "a.flac", date, tmp_path, 2)
    assert not read

    def look(starts, dates):
        read.clear()
        recording.prepare(run.question(date, starts))
        assert read == dates
        return recording.search.day, capsys.readouterr().out

    late = [(LATE - 15, LATE + 15)]
    day, said = look(None, [date])
    assert day is first and "began after 23:30:00, say so with --start" in said
    look([(40_000, 86_400)], [])
    look([(50_000, 86_400)], [date, after])
    look([(40_000, 80_000)], [date])
    day, said = look(late, [date, after])
    assert len(day.first) > len(first.first) and f"those of {after} until 00:35:00 among them" in said
    look(late, [])
    day, said = look([(40_000, 80_000)], [date])
    assert day is first and after not in said and "--start" not in said
    for error in FileNotFoundError(f"no archive for {after}"), RuntimeError("no aircraft inside the region"):
        days[after] = error
        day, said = look(late, [date, after])
        assert day is first and f"the flights of {after} can't be had: {error}" in said
        look(None, [date])
    assert [name for name, *_ in recording.steps.done][2:6] == ["flights", "luck", "flights 2", "luck 2"]


def test_the_flights_are_got_ready_during_the_listening(stand_in, monkeypatch, tmp_path):
    done, date = [], "2023-11-14"

    def note(name, gives=None):
        return lambda *a: done.append(name) or gives

    monkeypatch.setattr(ahead, "start", note("begin", SimpleNamespace(wait=note("wait"))))
    monkeypatch.setattr(lines, "find", note("listen", stand_in))
    monkeypatch.setattr(flights, "load", note("load", SimpleNamespace(first=[])))
    monkeypatch.setattr(run, "Search", note("luck"))
    recording = run.Recording(tmp_path / "a.flac", date, tmp_path, 2)
    for _ in range(2):
        recording.search = None
        recording.prepare(run.question(date))
    assert done == ["begin", "listen", "wait", "load", "luck", "load", "luck"]


def test_wrong_day(tmp_path):
    with pytest.raises(ValueError, match="not on"):
        run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path, [(90_000, 90_030)])


def test_an_area_somewhere_else(tmp_path):
    for box in ((51, -100, 52, -90), (30, -60, 40, -50), (10, -100, 20, -90), (30, -140, 40, -130)):
        with pytest.raises(ValueError, match="outside the lower 48 states"):
            run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path, None, box)
    with pytest.raises(ValueError, match="'AK' is none of the lower 48 states"):
        run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path, state="AK")
    with pytest.raises(ValueError, match="not both"):
        run.locate(tmp_path / "a.flac", "2023-11-14", tmp_path, tmp_path, None, AREA, state="NY")


def test_lines_of_the_outcome():
    p = dict(lat=39.0, lon=-95.0, start_utc="2023-11-14 13:53:20")
    out = dict(outcome="ambiguous", reason="two fit", places=[p, dict(p, lat=40.0)], guess=p)
    assert run.line(out) == "ambiguous: two fit (39.00000, -95.00000; 40.00000, -95.00000)"
    out = dict(outcome="not located", reason="no place fits better than luck does", places=[], guess=p)
    assert run.line(out).endswith("(best guess 39.00000, -95.00000, started 2023-11-14 13:53:20 UTC)")
    out = dict(outcome="ambiguous", reason="a place outside Iowa explains the same planes better", places=[p], guess=p,
               outside=dict(p, lat=40.0))
    assert run.line(out) == ("ambiguous: a place outside Iowa explains the same planes better: 40.00000, -95.00000, "
                             "started 2023-11-14 13:53:20 UTC (with all that was given: 39.00000, -95.00000)")


def test_every_engine_is_known():
    assert {engines.kind_of(t, "L1P") for t in ("C172", "BE36")} == {engines.FOUR, engines.SIX}
