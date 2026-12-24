#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26"]
# ///
"""Download packed days of flights into flight-data/days/, to have them before a run or without a network later.

    flight-data/get.py 2025-07-12                    one day, about 100 MB
    flight-data/get.py 2025-07-01 2025-07-31         every day from the first to the second

Nobody needs to run this first: ./locate gets the day it needs by itself. Needs uv and aria2, as ./locate does.
"""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flyover-locate"))
from flyloc import net, packed


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    try:
        first, last = (dt.date.fromisoformat(d) for d in (sys.argv[1], sys.argv[-1]))
    except ValueError as e:
        sys.exit(f"{e}; dates look like 2025-07-12")
    failed = 0
    for k in range((last - first).days + 1):
        date = (first + dt.timedelta(days=k)).isoformat()
        try:
            file = packed.fetch(date)
            print(f"{date}: {file.stat().st_size / 1e6:.0f} MB, {file}")
        except net.NotFound:
            print(f"{date}: not stored; ./locate gets this day from the whole archive instead")
        except OSError as e:
            print(f"{date}: {e}")
            failed += 1
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
