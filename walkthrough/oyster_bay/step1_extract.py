"""Step 1: keep every aircraft position over the continental US from the day's world archive.

Needs the adsb.lol archive for the day (two tar parts, ~3.9 GB) in
$FLYLOC_DATA/adsb/v2026.09.08-planes-readsb-prod-0/ (`python -m flyloc fetch 2026-09-08`,
or download the two release assets directly).
"""
import time

from common import CONUS, DATE

from flyloc import adsb

t0 = time.time()
path = adsb.extract(DATE, CONUS)
print(f"cached US positions in {path} ({time.time() - t0:.0f} s)")
