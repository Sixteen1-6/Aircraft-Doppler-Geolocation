"""Step 1: keep every aircraft position over the continental US from the day's world archive.

The archive is adsb.lol's globe_history release for the date (about 4 GB in two or more tar parts). If it is not in
$WALK_DATA/adsb/<tag>/ yet, it is downloaded first (and resumed if a part is incomplete). Once the US positions are
cached, neither the download nor the archive is needed again.
"""
import time

from common import CONUS, DATE

from flyloc import adsb


def main():
    t0 = time.time()
    if not adsb.cache_path(DATE, CONUS).exists():
        try:
            print(f"archive for {DATE}: {adsb.fetch(DATE)}")
        except OSError as e:
            try:
                adsb.parts(DATE)                 # complete parts only (an aria2c .part is not one)
            except FileNotFoundError:
                raise e from None
            print(f"could not check the archive online ({e}); using the parts on disk")
    print(f"cached US positions in {adsb.extract(DATE, CONUS)} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":   # flyloc's extract uses a process pool: spawn (Windows, macOS) re-imports this file
    main()
