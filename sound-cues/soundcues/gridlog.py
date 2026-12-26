"""The three grid logs of one UTC day: downloaded if this repository has them, else built once and kept.

Nearly all days since January 2025 are packed (hum-data/README.md): 2 MB instead of the 1 GB from which they were built.
For any other day seismic-enf does it. It finds stations by listening to ten minutes of up to 1,200 of them, which takes
most of its time. The stations that agreed on earlier days usually still do, so those are asked first (stations.json).
The full search runs only if they give less than half of the day.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from http.client import HTTPException
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "seismic-enf"), str(HERE.parents[1] / "flyover-locate")]

from seismic_enf import rebuild as enf  # noqa: E402 - found through the path above

GRIDS = ("US-EAST", "US-WEST", "US-TEXAS")
KNOWN = HERE / "stations.json"
GOOD = {"coverage": 0.95, "median_stations": 3}
ENOUGH = 0.5               # of the day, from the known stations. Others are looked for only below. In Texas often fewer
                           # than three agree, but listening to 200 more never made the log better
PATIENCE = 12 * 60         # s: a day takes 4 to 10 minutes; a data centre that hangs must not hold up the search


def folder(data=None):
    """Where the logs are kept. data: the data folder, else $FLYOVER_DATA, else ~/flyover-data."""
    root = data or os.environ.get("FLYOVER_DATA") or os.path.join(os.path.expanduser("~"), "flyover-data")
    d = Path(root) / "gridlog"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _stem(out, grid, day):
    return Path(out) / f"{grid}_{day:%Y%m%dT%H%M}_{day + dt.timedelta(days=1):%Y%m%dT%H%M}"


def whole(path, strict=False):
    """Whether this log is as good as it gets. If not, because a download failed, it is built again the next time.
    Unless `strict`, a good log counts as whole though something failed."""
    try:
        meta = json.loads(Path(str(path).removesuffix(".csv.gz") + ".json").read_text())
    except (OSError, ValueError):
        return False
    return path.exists() and (meta.get("failed_downloads") == 0 or (not strict and _good(meta)))


def settled(path, strict=False):
    """Whether asking again would be of no use: the log is there, or no station had anything to give that day."""
    return whole(path, strict) or (_nothing(path).exists() and not path.exists())


def _nothing(path):
    return Path(str(path).removesuffix(".csv.gz") + ".none")


def empty(path):
    """Whether no two stations agreed for a single second. Then the log is as good as it gets, but says nothing."""
    meta = Path(str(path).removesuffix(".csv.gz") + ".json")
    return meta.exists() and json.loads(meta.read_text())["coverage"] == 0


def _good(meta):
    return all(meta[k] >= v for k, v in GOOD.items())


def good(path):
    """Whether the log is there and covers nearly the whole day, with stations enough."""
    meta = Path(str(path).removesuffix(".csv.gz") + ".json")
    return path.exists() and meta.exists() and _good(json.loads(meta.read_text()))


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


def log_for(grid, date, out=None, workers=6, log=print, strict=False):
    """Path of the grid's log for the UTC date (YYYY-MM-DD), or None when too few stations answer or carry a hum. With
    `strict` a good log that is there is built again if something is missing in it."""
    out = Path(out or folder())
    day = dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc)
    path = Path(str(_stem(out, grid, day)) + ".csv.gz")
    if whole(path, strict):
        return path
    end = day + dt.timedelta(days=1)
    known = set(json.loads(KNOWN.read_text()).get(grid, []))
    every, seen, failed = enf.channels_for, {}, len(enf.fdsn.failed)
    try:
        for only in (known, None):
            enf.channels_for = lambda *a, only=only, **k: _reachable(
                [c for c in every(*a, **k) if only is None or c["sid"] in only], seen)
            try:
                stem, meta = enf.rebuild(grid, day, end, str(out), workers=workers, log=log, known=known)
                silent = sorted(centre for centre, answers in seen.items() if not answers)
                if silent:                  # their stations were left out, which is a failed download too
                    meta.update(failed_downloads=meta["failed_downloads"] + len(silent), silent_centres=silent)
                    Path(stem + ".json").write_text(json.dumps(meta, indent=1))
                if meta["coverage"] >= ENOUGH:
                    break
            except SystemExit as e:         # seismic-enf's way of saying: too few stations
                log(f"{grid}: {e}")
            if enf.fdsn.closed:             # the known stations may be there another day: don't ask 1,200 others for it
                break
            if only is not None:
                log(f"{grid}: the known stations are not enough, looking for more")
    finally:
        enf.channels_for = every
    if path.exists():
        return path
    if len(enf.fdsn.failed) == failed and all(seen.values()):
        _nothing(path).touch()
    return None


def paths_for(date, out):
    """{grid: where its log for the date is, or would be}."""
    day = dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc)
    return {g: Path(str(_stem(out, g, day)) + ".csv.gz") for g in GRIDS}


def url(date):
    from flyloc import packed
    return f"{packed.HOME}/releases/download/hum-{date[:4]}/{date}.zip"


def fetch(date, out):
    """Unpacks the day's logs from this repository's Releases. False if it has no such day, or if it can't be reached
    three times: building the logs instead loads 1 GB."""
    for wait in (2, 4, 0):
        try:
            with urllib.request.urlopen(url(date), timeout=30) as r:
                day = zipfile.ZipFile(io.BytesIO(r.read()))
            if set(day.namelist()) - names(date):
                return False
            day.extractall(out)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
        except (OSError, HTTPException, zipfile.BadZipFile):
            pass
        time.sleep(wait)
    return False


def names(date):
    """The files that a packed day may hold. A log comes before its JSON file, without which it doesn't count."""
    stems = [path.name.removesuffix(".csv.gz") for path in paths_for(date, "").values()]
    return {stem + end for stem in stems for end in (".csv.gz", ".json", ".none")}


def logs_for(date, out=None):
    """{grid: path of its log for the date, or None if there is nothing in it}. Logs that this repository doesn't have
    are built side by side, each by a Python of its own, because most of the time goes into waiting for the data
    centres, and stopped after PATIENCE. An OSError if none could be had. What was finished stays, and the next time
    goes on from there."""
    out = Path(out or folder())
    paths = paths_for(date, out)
    if not all(settled(path) for path in paths.values()):
        fetch(date, out)
    missing = [g for g, path in paths.items() if not settled(path)]
    if missing:
        print(f"Building the record of the power grid's pitch on {date}, once per date: 4 to 10 minutes", flush=True)
    with tempfile.TemporaryFile() as wrong:
        running = [subprocess.Popen([sys.executable, "-m", "soundcues.gridlog", g, date, str(out)], cwd=HERE.parent,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=wrong) for g in missing]
        until, late = time.monotonic() + PATIENCE, False
        for g, process in zip(missing, running):
            try:
                process.wait(max(0, until - time.monotonic()))
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                paths[g].unlink(missing_ok=True)       # it may have been stopped while writing
                late = True
        if late and not any(path.exists() for path in paths.values()):
            raise TimeoutError(f"working out the pitch of the power grid on that day took more than {PATIENCE // 60} "
                               "minutes. The next run goes on from there, and --no-hum does without it")
        if any(process.returncode for process in running) and not any(path.exists() for path in paths.values()):
            wrong.seek(0)
            last = wrong.read().decode(errors="replace").strip().splitlines()[-1:]
            raise OSError(f"no record of the power grid could be had ({''.join(last) or 'no reason given'})")
    return {g: path if path.exists() and not empty(path) else None for g, path in paths.items()}


if __name__ == "__main__":
    try:
        if log_for(*sys.argv[1:4]) is None:
            sys.exit(next(iter(enf.fdsn.closed.values()), "too few of the seismometers answered or carry its hum"))
    except (OSError, RuntimeError) as e:               # one line for logs_for
        sys.exit(" ".join(str(e).split()))
