"""Step 1: keep every aircraft position over the continental US from the day's world archive
(adsb.lol, two tar parts, ~3.9 GB, in $WALK_DATA/adsb/v2026.09.08-planes-readsb-prod-0/)."""
import time

from common import CONUS, DATE

from flyloc import adsb

t0 = time.time()
print(f"cached US positions in {adsb.extract(DATE, CONUS)} ({time.time() - t0:.0f} s)")
