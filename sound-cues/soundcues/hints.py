"""What the mains hum and the birds in a recording say, as hints for ./locate.

The hum gives the start and the power grid, the birds a region. Both are right most of the time, not always, so neither
may hide the true place. PROTOCOL.md has the rules, fixed before they were measured. A hint that can't be had (no hum
in the recording, no birds, no network) is left out, and the answer says why.
"""
from __future__ import annotations

import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field

import numpy as np

from flyby.area import Area
from flyby.units import to_degrees

from . import REPO, gridlog, hum, humclock

BIRDS = REPO / "bird-locate"
TOLERANCE = 15.0          # s: twice the hum clock's largest error on the development clips
TRUST = 0.9               # how often a region from the birds holds the true place, by its own claim
LOWEST = 16_000           # samples a second: the birds need the sound up to 8 kHz
RATE = 48_000             # samples a second that the bird detector works at
WORKERS = 4               # bird detectors side by side, at most: each needs memory of its own
PATIENCE = 20 * 60        # s, for the birds: an hour of sound takes 1 minute, and fetching the detector 3, once
GRIDS = {"US-EAST": "the eastern", "US-WEST": "the western", "US-TEXAS": "the Texas"}


@dataclass
class Hint:
    """What a cue says. told: whether it says anything. text: a sentence for people, what it says or why it doesn't."""
    told: bool
    text: str
    facts: dict = field(default_factory=dict)      # for outcome.json
    window: tuple = None                           # the starts it allows, s since the date's midnight UTC
    area: Area = None                              # where it says the recording was made


def from_hum(audio, date, data):
    """When the recording started, and on which power grid. Builds the logs of the grids when the date is new."""
    try:
        logs = gridlog.logs_for(date, gridlog.folder(data))
        said = hum.date_clip(audio, date, logs)
    except Exception as e:                     # whatever it is, the planes can still be searched for
        return Hint(False, f"The mains hum could not be used: {_first_line(e)}.", {"status": "failed"})
    short = [g for g, path in logs.items() if not path or not gridlog.whole(path)]
    if short:
        said["incomplete"] = short
    without = "".join(f" The record of {GRIDS[g]} power grid could not be had in full." for g in short)
    if said["status"] != "dated":
        why = said.get("why") or "it is too faint, or it fits several times of the day about as well"
        return Hint(False, f"The mains hum does not tell the time: {why}.{without}", said)
    when = said["start_utc"].replace("T", " ").rstrip("Z")
    return dated(said["grid"], said["start_s"], f"The mains hum in the recording says that it began at {when} UTC, on "
                 f"{GRIDS[said['grid']]} power grid.{without}", said)


def dated(grid, start, text, facts):
    """The hint of a hum that tells the start, in s since the date's midnight UTC."""
    return Hint(True, text, facts, (start - TOLERANCE, start + TOLERANCE), served(grid))


@functools.cache
def served(grid):
    """The part of the country with this power grid, as a box."""
    south, north, west, east = hum.AREAS[grid]

    def holds(y, x):
        lat, lon = to_degrees(y, x)
        return (lat >= south) & (lat <= north) & (lon >= west) & (lon <= east)

    return Area(f"the area of {GRIDS[grid]} power grid", holds)


def from_birds(audio, date, data, folder):
    """In which part of the country the birds in the recording live. bird-locate works it out, in a Python of its own
    that uv sets up, because it needs large packages that nothing else here needs. The network gets the names of the
    birds and the month, never the sound."""
    folder.mkdir(parents=True, exist_ok=True)
    sound = folder / "sound.flac"
    try:
        rate = _one_channel(audio, sound)
        if rate < LOWEST:
            return Hint(False, f"The birds were not asked: they need a file with {LOWEST:,} samples a second or more.",
                        {"status": "too low"})
        uv = os.environ.get("UV") or shutil.which("uv")
        if not uv:
            return Hint(False, "The birds could not be used: uv is missing.", {"status": "failed"})
        command = [uv, "run", "--no-project", "--with-requirements", "requirements.txt", "python", "-m", "birdloc",
                   "locate", str(sound), "--date", date, "--range", "gbif", "--allow-download", "--no-map",
                   "--workers", str(min(os.cpu_count() or 1, WORKERS)), "--out", str(folder)]
        code, errors = _follow(command, BIRDS, _own_python(data))
        if code:
            result = folder / "result.json"                        # bird-locate writes there what went wrong
            why = json.loads(result.read_text(encoding="utf-8"))["error"] if result.exists() else None
            said = [why] if why else errors.strip().splitlines() or ["no reason given"]
            return Hint(False, f"The birds could not be used: {said[-1]}.", {"status": "failed"})
        return read_birds(folder)
    except Exception as e:                     # whatever it is, the planes can still be searched for
        return Hint(False, f"The birds could not be used: {_first_line(e)}.", {"status": "failed"})
    finally:
        sound.unlink(missing_ok=True)


def read_birds(folder):
    """The hint from a finished run of bird-locate."""
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    names = [s["common_name"] for s in result.get("species") or []]
    facts = {"status": result["verdict"], "why": result["verdict_reason"], "species": names}
    if result["verdict"] != "region":
        return Hint(False, f"The birds don't narrow it down: {result['verdict_reason']}.", facts)
    share = result["regions"]["90"]["share_of_conus"]
    facts.update(share=share, trust=TRUST)
    return Hint(True, f"The {result['n_species_used']} kinds of birds in the recording point to {100 * share:.0f} % of "
                      f"the country, and such a region is right about {10 * TRUST:.0f} times in 10.", facts,
                area=region(folder))


def region(folder):
    """The part of the country that holds the place with a chance of 90 %."""
    if str(BIRDS) not in sys.path:
        sys.path.insert(0, str(BIRDS))
    from scipy.ndimage import distance_transform_edt

    from birdloc import grid, score
    from birdloc.config import DEFAULT

    g = grid.grid_for(DEFAULT)
    cells = score.region(np.load(folder / "posterior.npy"), g.area_km2, TRUST, DEFAULT)[0]
    inside = np.zeros(g.index.shape, bool)
    inside[g.row, g.col] = cells
    # A place on a small island or a pier may lie in a cell without land: the nearest cell with land speaks for it.
    nearest = distance_transform_edt(g.index < 0, return_distances=False, return_indices=True)
    inside = inside[tuple(nearest)]

    def holds(y, x):
        lat, lon = to_degrees(y, x)
        row = np.clip((lat - g.lat0) / g.step, 0, g.n_rows - 1).astype(int)
        return inside[row, np.clip((lon - g.lon0) / g.step, 0, g.n_cols - 1).astype(int)]

    return Area("the birds' region", holds, TRUST)


def _one_channel(audio, out):
    """Writes the sound to `out` as the bird detector gets it, and returns the samples a second that the file holds.
    Every recording is treated alike, whatever its rate and channels: one channel, the mean of all, as in the search and
    in the hum clock, and RATE samples a second. So nothing in the results tells one recorder from another."""
    command = [humclock.ffmpeg(), "-hide_banner", "-y", "-i", str(audio), "-vn", "-ac", "1", "-ar", str(RATE),
               "-sample_fmt", "s16", str(out)]
    run = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    rate = re.search(r"Audio:.*?(\d+) Hz", run.stderr)
    if run.returncode or not rate:
        raise ValueError(f"ffmpeg cannot read {audio.name}")
    return int(rate.group(1))


def _follow(command, folder, env):
    """Runs a command for no longer than PATIENCE. Returns its exit code and what it wrote about errors. That goes to a
    file, because a pipe would have to be read until the last of its child processes has gone too."""
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=errors)
        try:
            code = process.wait(PATIENCE)
        except subprocess.TimeoutExpired:
            process.terminate()                                    # uv passes it on to the Python that it started
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise TimeoutError(f"they took more than {PATIENCE / 60:.0f} minutes") from None
        errors.seek(0)
        return code, errors.read().decode(errors="replace")


def _own_python(data):
    """The environment for a Python that is not this one."""
    out = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME")}
    return out | {"FLYOVER_DATA": str(data)}


def _first_line(e):
    return (str(e).strip().splitlines() or [type(e).__name__])[0]
