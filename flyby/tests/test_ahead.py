"""The second process that gets the flights of a new date ready."""
import datetime as dt
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from conftest import MIDNIGHT, points

from flyby import ahead, flights
from flyby.units import EAST, NORTH, SOUTH, WEST

DATE = "2024-04-06"


@pytest.fixture
def data(tmp_path, monkeypatch, land):
    """A data folder with all that a day is made from: the ground, the types, and an archive with one plane in it."""
    from flyloc import adsb
    monkeypatch.setenv("FLYLOC_DATA", str(tmp_path))
    archive = adsb.cache_path(DATE, (SOUTH, WEST, NORTH, EAST))
    for folder in (tmp_path / "flyby" / "ground", archive.parent):
        folder.mkdir(parents=True)
    np.save(tmp_path / "flyby" / "ground" / "ground_500m.npy", land)
    (tmp_path / "flyby" / "aircraft_types.json").write_text('{"C172": ["Skyhawk", "L1P"]}')
    p = points(40.0, -90.0, 30_000, 60, 45, 800)
    p[:, 0] += dt.datetime(2024, 4, 6, tzinfo=dt.timezone.utc).timestamp() - MIDNIGHT
    np.savez(archive, pts=p, start=[0], length=[len(p)], icao=["a1"], reg=["N1"], type=["C172"], cat=["A1"])
    return tmp_path


@pytest.fixture
def program(tmp_path):
    """Writes a made-up program, a shell script, and returns where it is."""
    if os.name != "posix":
        pytest.skip("the made-up programs are shell scripts")

    def write(name, script):
        path = tmp_path / "bin" / name
        path.parent.mkdir()
        path.write_text(f"#!/bin/sh\n{script}\n")
        path.chmod(0o755)
        return path

    return write


@pytest.fixture
def aria2c(program, monkeypatch):
    """Puts a made-up aria2c, the program that downloads, in front of the real one."""
    def put(script):
        monkeypatch.setenv("PATH", f"{program('aria2c', script).parent}{os.pathsep}{os.environ['PATH']}")

    return put


def comes(true, within=60):
    """Waits until something is true, and says whether it came true."""
    end = time.time() + within
    while not true() and time.time() < end:
        time.sleep(0.05)
    return true()


def test_the_day_is_ready_after_the_wait(data, monkeypatch):
    ahead.start(data, DATE, 1).wait()
    monkeypatch.setattr(flights, "_build", lambda *a: pytest.fail("the day is made twice"))
    assert flights.load(data, DATE, None).name(0) == "N1 C172"
    assert ahead.start(data, DATE, 1) is None                          # nothing left to do


def test_a_day_that_cannot_be_had(data, aria2c, capsys):
    aria2c("exit 3")                                                   # what aria2c says when there is no such file
    ahead.start(data, "2024-04-07", 1).wait()
    assert "the first try failed: no ADS-B archive for 2024-04-07" in capsys.readouterr().out


def test_it_ends_with_the_process_that_began_it(data, aria2c):
    """And so does a download that it has begun."""
    aria2c(f"trap 'touch {data}/ended; exit 1' TERM; touch {data}/begun; sleep 60 & wait")
    process = ahead.start(data, "2024-04-07", 1).process
    assert comes((data / "begun").exists) and process.poll() is None
    process.stdin.close()                                              # as when the first process is gone
    assert comes((data / "ended").exists) and process.wait(60) != 0


def test_nothing_is_left_of_a_day_that_is_not_needed(data, aria2c):
    """As when no plane can be heard: the first process comes to its end while the second is still downloading."""
    aria2c(f"""for a; do case $a in --dir=*) folder=${{a#*=}};; --out=*) name=${{a#*=}};; esac; done
               echo half > $folder/$name; echo $folder/$name > {data}/where; mv {data}/where {data}/begun; sleep 60""")
    first = f"""if True:
        import time
        from pathlib import Path
        from flyby import ahead
        data = Path({str(data)!r})
        number = ahead.start(data, "2024-04-07", 1).process.pid
        (data / "flyby" / f"2024-04-07.{{number}}.tmp").mkdir()
        while not (data / "begun").exists():
            time.sleep(0.05)
        print(Path((data / "begun").read_text().strip()).exists())"""
    ran = subprocess.run([sys.executable, "-c", first], cwd=Path(ahead.__file__).parents[1], capture_output=True,
                         text=True, timeout=120)
    assert (ran.stdout, ran.stderr) == ("True\n", "")
    assert not Path((data / "begun").read_text().strip()).exists()
    assert not list((data / "flyby").glob("2024-04-07*"))


def test_only_its_own_unfinished_files_are_removed(data):
    """Its number can be 10, as in a container, and 10 is a month as well."""
    second = ahead.start(data, DATE, 1)
    second.wait()
    second.process.pid, second.writes_to = 10, {data / "day"}
    archive = "v2024.10.07-planes-readsb-prod-0.tar"
    others = [f"{archive}.aa", f"{archive}.ab.part", f"{archive}.ab.part.aria2", "2024-10-07.110.tmp", "a.110.7.part"]
    own = ["2024-10-07.10.tmp", "region_0a1b.10_pts.tmp", "region_0a1b.10_tmp.npz", "2024-10-07.zip.10.140.part",
           "2024-10-07.zip.10.140.part.aria2"]
    (data / "day").mkdir()
    for name in others + own:
        (data / "day" / name).touch()
    second.stop()
    assert sorted(p.name for p in (data / "day").iterdir()) == sorted(others)


def test_the_wait_ends_when_the_process_is_killed(data, program, monkeypatch):
    """As the system does when memory runs out. Its helpers live on, and they hold its output open."""
    monkeypatch.setattr(sys, "executable", str(program("python", "sleep 60 & kill -9 $$")))
    begun = time.time()
    ahead.start(data, DATE, 1).wait()
    assert time.time() - begun < 30
