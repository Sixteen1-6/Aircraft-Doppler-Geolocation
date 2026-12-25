"""./locate: what the command line and INPUT.json ask of the search, and its last line (the search is stood in)."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import numba
import pytest

import flyby
from flyby import run

REPO = Path(__file__).resolve().parents[2]
NOON = 12 * 3600.0


@pytest.fixture
def locate(monkeypatch, tmp_path):
    loader = importlib.machinery.SourceFileLoader("locate_cli", str(REPO / "locate"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("locate_cli", loader))
    loader.exec_module(module)
    monkeypatch.setattr("flyloc.net.require", lambda: "aria2c")
    monkeypatch.setenv("FLYLOC_DATA", "somewhere else")
    (tmp_path / "park 1.flac").write_bytes(b"sound")
    seen = []

    def search(audio, date, data, folder, starts, area, cores, state, began):
        seen.append((folder.name, starts, area or state, cores))
        go.files.append((audio, began))
        return {"outcome": go.outcome, "line": f"{go.outcome}: no plane can be heard passing"}

    monkeypatch.setattr(run, "locate", search)

    def go(*args, spec=None, audio=("park 1.flac",)):
        """Runs ./locate; returns the run's name, the starts, the area or state and the cores it asks for."""
        first = [*(str(tmp_path / name) for name in audio), "2024-04-06"]
        if spec is not None:
            (tmp_path / "in.json").write_text(json.dumps(spec))
            first = [str(tmp_path / "in.json")]
        monkeypatch.setattr("sys.argv", ["locate", *first, "--data", str(tmp_path), *args])
        module.main()
        return seen[-1]

    go.module, go.files, go.outcome = module, [], "not located"
    return go


def test_nothing_known(locate, capsys):
    name, starts, area, cores = locate()
    assert name.startswith("park_1_2024-04-06_") and (starts, area, cores) == (None, None, None)
    assert capsys.readouterr().out.rstrip().endswith("\nRESULT: not located: no plane can be heard passing")


def test_what_would_help(locate, capsys):
    locate()
    said = capsys.readouterr().out
    assert "two hours of sound" in said and all(f"({x})" in said for x in ("--state", "--start", "--hum"))
    locate("--state", "NY", "--start", "2024-04-06T12:00:00")
    said = capsys.readouterr().out
    assert "two hours of sound" in said and not any(f"({x})" in said for x in ("--state", "--start", "--hum"))
    locate.outcome = "located"
    locate()
    assert "two hours of sound" not in capsys.readouterr().out


def test_a_start(locate):
    plain = locate()[0]
    name, starts, *_ = locate("--start", "2024-04-06T12:00:00")
    assert starts == [(NOON - 15, NOON + 15)] and name.startswith(plain + "_")         # never the first run's folder
    other, starts, *_ = locate("--start", "2024-04-06T12:00", "--tol", "1800", "--cores", "2")
    assert starts == [(NOON - 1800, NOON + 1800)] and other not in (name, plain)
    assert locate("--start", "2024-04-06T08:00:00-04:00")[1] == [(NOON - 15, NOON + 15)]


def test_an_area(locate):
    assert locate("--area", "38", "-80", "42", "-73")[2] == [38, -80, 42, -73]


def test_a_state(locate, capsys):
    plain, (name, _, state, _) = locate()[0], locate("--state", "NY")
    assert state == "NY" and name.startswith(plain + "_") and name != locate("--state", "NJ")[0]
    assert "2024-04-06, in NY\n" in capsys.readouterr().out
    assert locate(spec={"audio": "park 1.flac", "date": "2024-04-06", "state": "NY"})[:3] == (name, None, "NY")


def test_the_hum_and_the_birds(locate, monkeypatch, tmp_path):
    """They are asked only when they are asked for. Then sound-cues/ takes over with the same facts."""
    plain, seen = locate()[0], []
    guide = types.SimpleNamespace(locate=lambda *a, hum, birds: seen.append((a[3].name, a[4], a[7], hum, birds)) or
                                  {"outcome": "not located", "line": "not located: no plane can be heard passing"})
    monkeypatch.setitem(sys.modules, "soundcues", types.SimpleNamespace(guide=guide))
    sound = tmp_path / "park 1.flac"
    locate("--hum")
    locate("--birds", "--state", "NY", "--start", "2024-04-06T12:00:00")
    assert seen[0][1:] == (None, None, True, None) and seen[0][0].startswith(plain + "_")
    assert seen[1][1:] == ([(NOON - 15, NOON + 15)], "NY", False, sound)
    spec = {"audio": "park 1.flac", "date": "2024-04-06", "hum": True, "birds": True, "birds_audio": "high.flac"}
    (tmp_path / "high.flac").write_bytes(b"high sound")
    locate(spec=spec)
    assert seen[2][3:] == (True, tmp_path / "high.flac")
    assert locate(spec=spec | {"hum": False, "birds": False, "birds_audio": None})[0] == plain and len(seen) == 3


def test_input_file(locate):
    spec = {"audio": "park 1.flac", "date": "2024-04-06", "start_utc": 1712404800, "tol_s": 5, "name": "mine",
            "alternatives": [{"offset_s": -3600, "why": "summer time"}, {"offset_s": 60, "tol_s": 30}],
            "region": [38, -80, 42, -73], "source": "the file's time stamp"}
    name, starts, area, _ = locate(spec=spec)
    assert name == "mine" and area == [38, -80, 42, -73]
    assert starts == [(NOON - 5, NOON + 5), (NOON - 3605, NOON - 3595), (NOON + 30, NOON + 90)]


def test_several_files(locate, tmp_path, capsys):
    """They go to the search as a list, and the run is named after the first one and the sound of all."""
    for name in ("a.wav", "b.wav"):
        (tmp_path / name).write_bytes(name.encode())
    both, times = ("a.wav", "b.wav"), ["2024-04-06T08:00:00-04:00", "2024-04-06T13:10:00Z"]
    name, starts, *_ = locate("--start", "2024-04-06T12:00:00", audio=both)
    assert name.startswith("a_2024-04-06_") and name != locate("--start", "2024-04-06T12:00:00", audio=both[:1])[0]
    assert starts == [(NOON - 15, NOON + 15)] and "a.wav, b.wav, 2024-04-06, started" in capsys.readouterr().out
    assert locate.files[0] == ([tmp_path / "a.wav", tmp_path / "b.wav"], None)
    assert locate.files[1] == (tmp_path / "a.wav", None)
    named = locate(audio=both)[0]
    assert locate("--began", *times, audio=both)[0].startswith(named + "_")
    first, second = locate.files[-1][1]
    assert (second - first).total_seconds() == 4200
    assert locate(spec={"audio": list(both), "date": "2024-04-06"})[0] == named and locate.files[-1] == locate.files[2]
    for said, says in (["--hum"], "one file"), (["--birds"], "one file"), (["--began", times[0]], "2 file"):
        with pytest.raises(SystemExit, match=says):
            locate(*said, audio=both)


@pytest.mark.parametrize("args, spec, says", [
    (["--tol", "5"], None, "needs a start"),
    (["--start", "noon"], None, "must look like"),
    (["--start", "2024-04-06T12:00", "--tol", "-1"], None, "negative"),
    (["--area", "42", "-80", "38", "-73"], None, "south west north east"),
    (["--area", "38", "-80", "42", "-73", "--state", "NY"], None, "not both"),
    (["--name", "a/b"], None, "may hold only"),
    ([], {"audio": "park 1.flac"}, 'needs "date"'),
    ([], {"audio": "park 1.flac", "date": "6 April"}, "YYYY-MM-DD"),
    ([], {"audio": "none.flac", "date": "2024-04-06"}, "no audio file"),
    ([], {"audio": ["park 1.flac", "none.flac"], "date": "2024-04-06"}, "no audio file"),
    ([], {"audio": ["park 1.flac", 5], "date": "2024-04-06"}, "lists of texts"),
    ([], {"audio": ["park 1.flac"] * 2, "date": "2024-04-06", "began": ["8:00", "9:00"]}, "a file's time must"),
    ([], {"audio": ["park 1.flac"] * 2, "date": "2024-04-06",
          "began": ["2024-04-06T08:00:00", "2024-04-06T09:00:00Z"]}, "have a time zone, or none"),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "began": ["2024-04-06T08:00:00"]}, "each of several files"),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "when": 5}, "unknown key"),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "tol_s": "5"}, "can't be"),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "tol_s": True}, "can't be"),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "hum": "yes"}, "can't be"),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "birds": True, "birds_audio": "none.flac"}, "no sound to hear"),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "birds_audio": "park 1.flac"}, 'needs "birds"'),
    ([], {"audio": "park 1.flac", "date": "2024-04-06", "start_utc": 0, "alternatives": [5]}, "an alternative is"),
    (["--name", "x"], {"audio": "park 1.flac", "date": "2024-04-06"}, "goes into the file"),
    (["--state", "NY"], {"audio": "park 1.flac", "date": "2024-04-06"}, "goes into the file"),
])
def test_mistakes_are_named(locate, args, spec, says):
    with pytest.raises(SystemExit) as e:
        locate(*args, spec=spec)
    assert says in str(e.value)


def test_a_search_that_cannot_be_made(locate, monkeypatch):
    def refuse(*_, began):
        raise ValueError("the start time is not on 2024-04-06 (UTC)")
    monkeypatch.setattr(run, "locate", refuse)
    with pytest.raises(SystemExit, match="not on 2024-04-06"):
        locate("--start", "2025-01-01T00:00")


def test_the_engine_before(locate, monkeypatch):
    """--engine v3.3 hands everything else over to its own front door."""
    seen = []
    monkeypatch.setattr(locate.module.subprocess, "run",
                        lambda command: seen.append(command) or subprocess.CompletedProcess(command, 3))
    for how in (["--engine", "v3.3"], ["--engine=v3.3"]):
        with pytest.raises(SystemExit) as e:
            locate(*how, "--with-a")
        command = seen.pop()
        assert e.value.code == 3 and command[1].endswith("locate_v33.py") and Path(command[1]).exists()
        assert command[-1] == "--with-a" and not any(x.startswith("--engine") or x == "v3.3" for x in command)


def test_downloads_go_into_the_data_folder(locate, tmp_path):
    import flyloc
    locate()
    assert flyloc.data_root() == tmp_path


def test_compiled_code_is_never_older_than_the_source(tmp_path):
    """numba by itself would not see that a function in b, which a function in a calls, has changed."""
    (tmp_path / "a.py").write_text("1")
    (tmp_path / "b.py").write_text("2")
    first = flyby._compiled(tmp_path)
    first.mkdir(parents=True)
    assert flyby._compiled(tmp_path) == first and first.exists()
    (tmp_path / "b.py").write_text("3")
    assert flyby._compiled(tmp_path) != first and first.exists()        # another run may still use it
    os.utime(first, (0, 0))
    assert flyby._compiled(tmp_path) != first and not first.exists()
    assert str(flyby._compiled(REPO / "flyby")) == numba.config.CACHE_DIR
