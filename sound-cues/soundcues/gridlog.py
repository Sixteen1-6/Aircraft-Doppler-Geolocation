"""The three grid logs of one UTC day, built once and kept.

seismic-enf finds stations by listening to ten minutes of up to 1,200 of them, which takes most of its time. The
stations that agreed on earlier days usually still do, so those are asked first (stations.json). If fewer than three
agree, or the log has holes, the full search runs.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "seismic-enf"))

from seismic_enf import rebuild as enf  # noqa: E402 - found through the path above

GRIDS = ("US-EAST", "US-WEST", "US-TEXAS")
KNOWN = HERE / "stations.json"
GOOD = {"coverage": 0.95, "median_stations": 3}


def folder(data=None):
    """Where the logs are kept. data: the data folder, else $FLYOVER_DATA, else ~/flyover-data."""
    root = data or os.environ.get("FLYOVER_DATA") or os.path.join(os.path.expanduser("~"), "flyover-data")
    d = Path(root) / "gridlog"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _stem(out, grid, day):
    return Path(out) / f"{grid}_{day:%Y%m%dT%H%M}_{day + dt.timedelta(days=1):%Y%m%dT%H%M}"


def _answers(service):
    """Whether a data centre can be reached from here. One that can't costs minutes per station in timeouts."""
    try:
        urllib.request.urlopen(service + "/version", timeout=10).close()
        return True
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False


def _reachable(channels, seen):
    for c in channels:
        if c["dataselect"] not in seen:
            seen[c["dataselect"]] = _answers(c["dataselect"])
    return [c for c in channels if seen[c["dataselect"]]]


def log_for(grid, date, out=None, workers=6, log=print):
    """Path of the grid's log for the UTC date (YYYY-MM-DD), or None when too few stations carry a hum."""
    out = Path(out or folder())
    day = dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc)
    path = Path(str(_stem(out, grid, day)) + ".csv.gz")
    if path.exists():
        return path
    end = day + dt.timedelta(days=1)
    known = set(json.loads(KNOWN.read_text()).get(grid, []))
    every, seen = enf.channels_for, {}
    try:
        for only in (known, None):
            enf.channels_for = lambda *a, only=only, **k: _reachable(
                [c for c in every(*a, **k) if only is None or c["sid"] in only], seen)
            try:
                _, meta = enf.rebuild(grid, day, end, str(out), workers=workers, log=log)
                if all(meta[k] >= v for k, v in GOOD.items()):
                    break
            except SystemExit as e:         # seismic-enf's way of saying: too few stations
                log(f"{grid}: {e}")
            if only is not None:
                log(f"{grid}: the known stations are not enough, looking for more")
    finally:
        enf.channels_for = every
    return path if path.exists() else None


def logs_for(date, out=None):
    """{grid: path of its log for the date, or None}. Logs that are missing are built side by side, each by a Python of
    its own, because most of the time goes into waiting for the data centres."""
    out = Path(out or folder())
    day = dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc)
    paths = {g: Path(str(_stem(out, g, day)) + ".csv.gz") for g in GRIDS}
    missing = [g for g, path in paths.items() if not path.exists()]
    if missing:
        print(f"Building the record of the power grid's pitch on {date}, once per date: 4 to 10 minutes", flush=True)
    running = [subprocess.Popen([sys.executable, "-m", "soundcues.gridlog", g, date, str(out)], cwd=HERE.parent,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL) for g in missing]
    for process in running:
        process.wait()
    return {g: path if path.exists() else None for g, path in paths.items()}


if __name__ == "__main__":
    log_for(*sys.argv[1:4])
