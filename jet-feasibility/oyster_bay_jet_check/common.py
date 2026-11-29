"""Shared constants and helpers for the Oyster Bay jet check (real data only).

Big files stay out of the repository: inputs are read from $FLYOVER_DATA (default ~/flyover-data, filled by
scripts/fetch_data.py) and every output is written to $FLYOVER_DATA/work/jet-check (override with JET_CHECK_WORK).
"""

import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("FLYOVER_DATA") or Path.home() / "flyover-data")

LAT, LON = 40.876466, -73.524951
REC0 = 1788898650.0  # 2026-09-08 20:17:30 UTC
GROUND_MSL = 1.2  # m, SRTM1 N40W074 bilinear at the recorder (shoreline; NOT 20-40 m)
MIC_AGL = 2.0  # m, assumed (unknown)
GEOID = -30.0  # m, repo constant (walkthrough/oyster_bay/us/common.py GEOID_N); ADS-B geometric alt is ellipsoidal
OBS_H_ELL = GROUND_MSL + MIC_AGL + GEOID
OBS_H_MSL = GROUND_MSL + MIC_AGL
C = 343.0  # m/s (20 C); see notes for the temperature evidence
FT, KT, FPM = 0.3048, 0.514444, 0.00508
WORK = str(Path(os.environ.get("JET_CHECK_WORK") or DATA / "work" / "jet-check"))
WAV = str(DATA / "audio" / "oyster_bay_48k_mono.wav")
TYPES = str(DATA / "icao_aircraft_types2.json")
# Unmodified readsb traces of every aircraft over the continental US that day (scripts/fetch_data.py us 2026-09-08).
# An older local layout kept them in adsb_conus/traces; it is used when the current one is absent.
TRACES = next(
    (str(p) for p in (DATA / "adsb_us" / "2026-09-08" / "traces", DATA / "adsb_conus" / "traces") if p.is_dir()),
    str(DATA / "adsb_us" / "2026-09-08" / "traces"),
)

AIRPORTS = {  # approximate reference points (from memory), used ONLY to label the arrival/departure airport
    "LGA": (40.7769, -73.8740),
    "JFK": (40.6413, -73.7781),
    "EWR": (40.6895, -74.1745),
    "HPN": (41.0670, -73.7076),
    "FRG": (40.7288, -73.4134),
    "ISP": (40.7952, -73.1002),
    "TEB": (40.8501, -74.0608),
    "BDR": (41.1635, -73.1262),
}


def enu(lat, lon, lat0=LAT, lon0=LON):
    R = 6371000.0
    x = np.radians(np.asarray(lon, float) - lon0) * R * np.cos(np.radians(lat0))
    y = np.radians(np.asarray(lat, float) - lat0) * R
    return x, y


def klass(tcode, cat, table):
    d = table.get(tcode or "", [None, None])
    d = d[1] if isinstance(d, list) and len(d) > 1 else None
    if d and len(d) == 3:
        if d[0] == "H":
            return "helicopter"
        if d[0] == "G":
            return "other"
        return {"P": "piston", "T": "turboprop", "J": "jet", "E": "other"}.get(d[2], "unknown")
    if cat == "A7":
        return "helicopter"
    return "unknown"


def load_wav_mmap():
    from scipy.io import wavfile

    sr, x = wavfile.read(WAV, mmap=True)
    return sr, x
