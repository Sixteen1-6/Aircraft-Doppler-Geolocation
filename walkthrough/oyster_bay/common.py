"""Shared settings and helpers for the Oyster Bay walkthrough.

The walkthrough has no audio (YouTube is not reachable from the cloud sessions), so each
fly-over is represented by the curve dopplertrack fitted to the real recording
(inputs/oyster_bay_ev*.json). Everything else (the flight data, the search, the checks)
is real.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "flyover-locate"))
sys.path.insert(0, str(REPO / "audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts"))

# Big downloads stay out of the repository.
os.environ.setdefault("FLYLOC_DATA", str(Path(os.environ.get("WALK_DATA", HERE / "data")).resolve()))
WORK = Path(os.environ["FLYLOC_DATA"]) / "walk"
WORK.mkdir(parents=True, exist_ok=True)

DATE = "2026-09-08"                      # the one thing we are told about the recording
CONUS = (24.0, -125.0, 50.0, -66.0)      # lat_min, lon_min, lat_max, lon_max
REC_LEN = 3600.0                         # the clip is one hour long
C = 343.2                                # speed of sound at 20 C (m/s)

# Answer key, used ONLY to grade the result at the very end (never by the search).
TRUTH = {"lat": 40.876466, "lon": -73.524951, "rec_start_utc": "2026-09-08 20:17:30",
         "plane_1": "N22NY (Pilatus PC-12)", "plane_2": "N93CQ (King Air 350)"}


def event(name):
    """One measured fly-over: when it was loudest (t_cpa, seconds into the clip), its tone
    (f0, Hz), and the speed v (m/s) and closest distance d (m) the curve fit gives."""
    e = json.load(open(HERE / "inputs" / f"oyster_bay_{name}.json"))
    e["k"] = e["v"] ** 2 / e["d"]        # curve steepness: much better pinned than v or d alone
    return e


def measured_curve(e, step=0.5):
    """The fitted curve of a fly-over, sampled every `step` s over its window.
    This stands in for the ridge traced from the spectrogram."""
    from afg.physics import doppler_linear
    t = np.arange(e["t_start"], e["t_end"] + 1e-9, step)
    return t, doppler_linear(t, e["f0"], e["v"], e["d"], e["t_cpa"], C)


def busy_windows():
    """Stretches of the clip where dopplertrack's detector saw some fly-over (any strength).
    Outside these, no aircraft should pass close to the microphone."""
    d = json.load(open(HERE / "inputs" / "oyster_bay_detected.json"))
    return [(e["t_start"], e["t_end"]) for e in d]


def utc(t):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(float(t), timezone.utc).strftime("%H:%M:%S")
