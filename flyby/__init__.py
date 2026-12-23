"""Where was this recorded? The planes heard in a recording, against every flight of that day.

A propeller plane's pitch falls as it passes. How it falls, second by second, follows from the plane's path and from
where the microphone stands; the path is in the public flight data. So for any place and start time the program can draw
the curves that the recording would hold, and look whether it holds them.

The steps, one module each, in the order they run:

    flights   the day's flights over the lower 48 states: where each propeller plane was, every 4 seconds
    ground    the height of the ground, every 500 m
    listen    the recording as a picture: how loud each pitch is at each moment
    lines     the fly-overs in that picture, one falling line each
    engines   what the note tells about the engine: four cylinders, six, or a turboprop
    match     how well a plane's curve fits a line, and how often luck fits as well
    sweep     every plane at every spot of the country: where do several curves fit at once?
    solve     the exact place and start time at the best of those spots
    verdict   is one place clearly the one, or could it be luck?
    report    a page that shows the evidence
    run       all of it in order (./locate calls it)
"""
import os
import sys
from pathlib import Path

VERSION = "4.0"

# threads that wait for each other sleep instead of spinning: much faster when something else runs on the computer too
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

# the ADS-B archive reader and the downloader live in flyover-locate/flyloc
_FLYLOC = str(Path(__file__).resolve().parents[1] / "flyover-locate")
if _FLYLOC not in sys.path:
    sys.path.insert(0, _FLYLOC)
