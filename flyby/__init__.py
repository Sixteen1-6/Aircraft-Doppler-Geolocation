"""Where was this recorded? The planes heard in a recording, against every flight of that day.

A propeller plane's pitch falls as it passes. How it falls, second by second, follows from the plane's path and from
where the microphone stands; the path is in the public flight data. So for any place and start time the program can draw
the curves that the recording would hold, and look whether it holds them.

The steps, one module each, in the order they run:

    flights   the day's flights over the lower 48 states: where each propeller plane was, every 4 seconds
    ahead     gets the flights of a new date ready in a second process, while the first one listens
    midnight  the flights of two days as one, for a recording that runs past midnight UTC
    ground    the height of the ground, every 500 m
    listen    the recording as a picture: how loud each pitch is at each moment
    files     several files from one phone or recorder: when each began, as one recording with holes
    lines     the fly-overs in that picture, one falling line each
    engines   what the note tells about the engine: four cylinders, six, or a turboprop
    notes     does it sound like that aircraft? The notes that are heard, and those that each type makes
    match     how well a plane's curve fits a line, and how often luck fits as well
    area      where to look, if that is known: in a state, or between two latitudes and longitudes
    sweep     every plane at every spot of the country: where do several curves fit at once?
    solve     the exact place and start time at the best of those spots
    verdict   is one place clearly the one, or could it be luck?
    report    a page that shows the evidence
    run       all of it in order (./locate calls it)
"""
import contextlib
import hashlib
import os
import shutil
import sys
import time
from pathlib import Path

import numba

VERSION = "4.6+notes2"

# threads that wait for each other sleep instead of spinning: much faster when something else runs on the computer too
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")


def _compiled(folder):
    """Where numba keeps the compiled code of the modules in `folder`: in a place named after all of them. By itself it
    only looks at the file that holds a function, and goes on using the old code when a function or a constant that is
    called from there has changed."""
    code = hashlib.sha1(b"".join(p.read_bytes() for p in sorted(folder.glob("*.py")))).hexdigest()[:12]
    now = folder / "__pycache__" / f"compiled-{code}"
    for old in now.parent.glob("compiled-*"):
        with contextlib.suppress(OSError):
            if old != now and time.time() - old.stat().st_mtime > 86_400:      # a run that goes on may still use it
                shutil.rmtree(old)
    return now


numba.config.CACHE_DIR = str(_compiled(Path(__file__).resolve().parent))

# the ADS-B archive reader and the downloader live in flyover-locate/flyloc
_FLYLOC = str(Path(__file__).resolve().parents[1] / "flyover-locate")
if _FLYLOC not in sys.path:
    sys.path.insert(0, _FLYLOC)
