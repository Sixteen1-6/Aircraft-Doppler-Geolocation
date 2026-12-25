"""Several files from one device: when each began, what is listened to in one piece, and the search with holes."""
import datetime as dt
import subprocess
from pathlib import Path

import numpy as np
import pytest
from conftest import LENGTH, PLACE, START

from flyby import files, lines, listen, match, report, run, solve
from flyby.lines import FALSE_FINDS

NOON = dt.datetime(2024, 4, 6, 12)


@pytest.mark.parametrize("name, when", [
    ("20240406_120000.WAV", NOON), ("SMA01234_20240406_120000.wav", NOON), ("20240406 120000-1A2B3C4D.m4a", NOON),
    ("Recording 2024-04-06 12.00.00.m4a", NOON), ("2024-04-06T12:00:00Z.flac", NOON), ("20240406_126000.WAV", None),
    ("PXL_20240406_120000123.mp4", NOON), ("99999999_20240406_120000.wav", NOON), ("2024040612.wav", None),
    ("2024-04-06 03.30.00 PM.wav", None), ("2024-04-06 03.30.00pm.wav", None), ("20240406_120000 park.wav", NOON),
    ("120240406_120000.WAV", None), ("park.m4a", None), ("2024-04-06.wav", None)])
def test_the_name_says_when_a_file_began(name, when, monkeypatch):
    monkeypatch.setattr(files, "_said", lambda path: {})
    assert files.clocks([Path(name)], [600.0])[0] == [when]


def test_the_device_writes_it_into_the_file(tmp_path):
    """An iPhone and a field recorder write down when a recording began, Android when it ended."""
    def made(name, *told, **tags):
        path = tmp_path / name
        told += tuple(x for k, v in tags.items() for x in ("-metadata", f"{k.replace('__', '.')}={v}"))
        subprocess.run([listen.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "sine=100:d=40:r=8000", *told, str(path)],
                       check=True)
        return path

    phone, noon = ("-movflags", "use_metadata_tags"), "2024-04-06T12:00:00Z"
    iphone = made("iphone.m4a", *phone, creation_time=noon)
    android = made("android.m4a", *phone, creation_time=noon, com__android__version=14)
    recorder = made("ZOOM0001.wav", "-write_bext", "1", origination_date="2024-04-06", origination_time="12:00:00")
    named, empty = made("20240406_070000.m4a", *phone, creation_time=noon), made("empty.m4a")
    seven = NOON - dt.timedelta(hours=5)
    began, says = files.clocks([iphone, android, recorder], [40.0] * 3)
    assert began == [NOON, NOON - dt.timedelta(seconds=40), NOON] and says.endswith("into them says")
    began, says = files.clocks([named, tmp_path / "20240406_080000.m4a"], [40.0] * 2)
    assert began == [seven, seven + dt.timedelta(hours=1)] and says == "Their names say"
    # one name says nothing, so none is used: the others hold the local time, and what is in the files is UTC
    assert files.clocks([named, iphone, empty], [40.0] * 3)[0] == [NOON, NOON, None]


def sound(seconds):
    return np.ones(int(seconds * listen.RATE), np.float32)


def test_they_are_put_in_order():
    paths = [Path("b_20240406_130000.wav"), Path("a_20240406_120000.wav")]
    line, says = files.line_up(paths, [sound(600), sound(60)])
    assert [(path.name[0], after, len(x) / listen.RATE) for path, after, x in line] == [("a", 0, 60), ("b", 3600, 600)]
    assert says == "Their names say"
    named = [Path("one.wav"), Path("two.wav")]
    times = [NOON, NOON + dt.timedelta(seconds=90)]
    line, says = files.line_up(named, [sound(60), sound(60)], times)
    assert [after for _, after, _ in line] == [0, 90] and not says
    with pytest.raises(ValueError, match=r"began 30 s before one\.wav ended"):
        files.line_up(named, [sound(120), sound(60)], times)
    with pytest.raises(ValueError, match=r"two\.wav began 1\.5 days after one\.wav"):
        files.line_up(named, [sound(60), sound(60)], [NOON, NOON + dt.timedelta(days=1.5)])
    almost = [NOON, NOON + dt.timedelta(days=1) - dt.timedelta(seconds=30)]
    assert files.line_up(named, [sound(60), sound(30)], almost)[0][1][1] == files.DAY - 30
    with pytest.raises(ValueError, match="within 24 hours"):
        files.line_up(named, [sound(60), sound(60)], almost)


def test_a_file_that_does_not_say_when(monkeypatch):
    monkeypatch.setattr(files, "_said", lambda path: {})
    with pytest.raises(ValueError, match=r"nothing inside .*two\.wav does.*--began"):
        files.line_up([Path("20240406_120000.wav"), Path("two.wav")], [sound(60), sound(60)])


def test_files_that_follow_each_other_are_one_piece():
    line = [(Path("a"), 0.0, sound(60)), (Path("b"), 62.0, sound(60)), (Path("c"), 200.0, sound(60))]
    first, second = files.pieces(line)
    assert first[0] == 0 and len(first[1]) == 122 * listen.RATE and second[0] == 200
    assert np.flatnonzero(first[1] == 0)[[0, -1]].tolist() == [60 * listen.RATE, 62 * listen.RATE - 1]


def test_a_clock_that_runs_a_little_fast():
    """The clock that counts the samples may be faster than the one that tells the time. Then each file seems to end
    after the next one has begun. Every file has to stay at its own time, or the last one is late by all of that."""
    named = [Path(f"{n}.wav") for n in range(8)]
    line, _ = files.line_up(named, [np.full(61 * listen.RATE, n + 1, np.float32) for n in range(8)],
                            [NOON + dt.timedelta(minutes=n) for n in range(8)])
    (begun, joined), = files.pieces(line)
    assert begun == 0 and len(joined) == (7 * 60 + 61) * listen.RATE
    assert np.flatnonzero(np.diff(joined)).tolist() == [(60 * n + 1) * listen.RATE - 1 for n in range(1, 8)]
    with pytest.raises(ValueError, match=r"began 6 s before 0\.wav ended"):
        files.line_up(named[:2], [sound(66), sound(60)], [NOON, NOON + dt.timedelta(minutes=1)])


def test_a_short_piece_is_left_out():
    """The last file, for example, before the battery was empty, or a first one to try the recorder. That one still is
    the first: its start is the one that may be given, and all times are counted from there."""
    line = [(Path("try"), 0.0, sound(9)), (Path("b"), 300.0, sound(60)), (Path("end"), 361.0, sound(9)),
            (Path("late"), 900.0, sound(29))]
    assert [(begun, len(x) / listen.RATE) for begun, x in files.pieces(line)] == [(300, 70)]
    with pytest.raises(ValueError, match=r"park\.wav: only 3 s long"):
        files.pieces(files.line_up([Path("park.wav")], [sound(3)])[0])


@pytest.mark.parametrize("short", [0, 1])
def test_a_day_of_files_can_be_drawn(short, monkeypatch):
    """A day is drawn with a minute in each column, and a file of half a minute has to show, too."""
    monkeypatch.setattr(report, "_png", lambda ink: ink)
    pictures = [np.ones((70 if n == short else 7200, listen.PITCHES), np.float32) for n in (0, 1)]
    drawn = np.flatnonzero((report._recording(pictures, [0.0, 23 * 3600.0]) > -1 / 6).any(0))
    assert len(drawn) > 2 and drawn[0] == 0 and np.diff(drawn).max() > 1000


def test_luck_gets_one_recording_s_worth_of_false_finds(world):
    """Two files of the same length: what luck finds in one of them twice as easily counts twice."""
    from dataclasses import replace

    line = world[1][0]
    clear, faint = replace(line, false_finds=0.1, score=9.0), replace(line, false_finds=0.6 * FALSE_FINDS, score=5.0)
    assert [(x.score, x.t, x.false_finds) for x in lines.together([([clear, faint], 0.0, 600.0)])] == [
        (x.score, x.t, x.false_finds) for x in (clear, faint)]
    both = lines.together([([replace(clear, score=7.0), faint], 0.0, 600.0), ([clear], 4000.0, 600.0)])
    told = np.array([(x.score, x.t - line.t, x.false_finds) for x in both])
    assert told == pytest.approx(np.array([(9.0, 4000.0, 0.2), (7.0, 0.0, 0.2)]))


def test_a_plane_that_passes_in_a_hole_is_not_missed(world, land):
    """At the right place no plane is left over. Without its line the third one is, unless nothing was recorded then."""
    day, heard = world
    search = run.Search(day, land, heard[:2] + heard[3:], LENGTH, 2)
    y, x = (float(v) for v in run.areas.to_map(*PLACE))
    t = heard[2].t

    def missed(sound):
        return len(solve.unheard(search.sky, y, x, START, sound, np.array([-1]))[0])

    whole = missed(LENGTH)
    assert whole == missed([(0.0, LENGTH)]) == missed([(0.0, t - 100), (t - 100, LENGTH)])
    assert missed([(0.0, t - 100), (t + 100, LENGTH)]) == whole - 1
    assert match.stretches(LENGTH).tolist() == [[0.0, LENGTH]]
