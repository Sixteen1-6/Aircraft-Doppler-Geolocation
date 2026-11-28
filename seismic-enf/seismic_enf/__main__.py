"""python -m seismic_enf <command> ...

  rebuild  --grid US-EAST --start 2026-09-08T20:00 --end 2026-09-08T21:30
           Find every public seismometer on that grid, keep the ones carrying grid hum, check
           them against each other and write a 1 s grid-frequency record (CSV.gz + JSON summary).
  discover --grid US-WEST --at 2024-06-20T18:00
           Only the scan: list the channels with a usable hum line at that time.
  compare  OURS.csv.gz TRUTH.csv [--truth-format zenodo]
           Correlation, typical error and time offset against a reference log.
  match    RECORDING.webm OURS.csv.gz [--from T --to T]
           Track the recording's mains hum and find the start time where it fits the record.
  recheck  RECORD.tracks.npz RECORD.csv.gz
           Rebuild a record offline from the station tracks saved with it (no network needed).

Times are UTC. Cache: ~/.cache/seismic-enf (or $SEISMIC_ENF_CACHE).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

from . import rebuild as RB
from .grids import GRIDS


def _t(s):
    t = dt.datetime.fromisoformat(s.replace("Z", ""))
    return t.replace(tzinfo=dt.timezone.utc)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="seismic_enf", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rebuild", help="build a grid-frequency record")
    r.add_argument("--grid", required=True, choices=GRIDS)
    r.add_argument("--start", required=True, help="UTC, e.g. 2026-09-08T20:00")
    r.add_argument("--end", help="UTC (default: start + 1 h)")
    r.add_argument("--out", default="out", help="output folder (default ./out)")
    r.add_argument("--keep", type=int, default=30, help="most stations to download (default 30)")
    r.add_argument("--max-channels", type=int, default=1200, help="probe at most this many channels (default 1200)")
    r.add_argument("--workers", type=int, default=6, help="parallel downloads (default 6; be polite)")
    d = sub.add_parser("discover", help="list hum-carrying channels at one time")
    d.add_argument("--grid", required=True, choices=GRIDS)
    d.add_argument("--at", required=True)
    d.add_argument("--max-channels", type=int, default=1200)
    d.add_argument("--workers", type=int, default=6)
    d.add_argument("--top", type=int, default=40)
    c = sub.add_parser("compare", help="check a record against a reference log")
    c.add_argument("ours")
    c.add_argument("truth")
    c.add_argument("--truth-format", default="auto", choices=("auto", "zenodo", "seismic-enf", "osf"))
    m = sub.add_parser("match", help="find when a recording was made, from its mains hum")
    m.add_argument("audio", help="any file ffmpeg can read")
    m.add_argument("record", help="a record written by 'rebuild' (CSV.gz)")
    m.add_argument("--from", dest="t_from", help="earliest start to try (UTC; default: start of record)")
    m.add_argument("--to", dest="t_to", help="latest start to try (UTC)")
    m.add_argument("--harmonic", type=int, help="force a harmonic of 60 Hz (default: pick the clearest)")
    k = sub.add_parser("recheck", help="rebuild a record offline from its saved station tracks")
    k.add_argument("tracks", help="the .tracks.npz written next to a record")
    k.add_argument("record", help="the record (.csv.gz) to compare with")
    a = ap.parse_args(argv)

    if a.cmd == "rebuild":
        s = _t(a.start)
        e = _t(a.end) if a.end else s + dt.timedelta(hours=1)
        RB.rebuild(a.grid, s, e, a.out, keep=a.keep, workers=a.workers, max_channels=a.max_channels)
    elif a.cmd == "discover":
        t = _t(a.at)
        t0 = int(t.timestamp())
        chans = RB.channels_for(a.grid, t0, t0 + 600)
        res = RB.probe(chans, t0, 600, a.workers, max_channels=a.max_channels)
        print(f"{sum(x['score'] >= 0.5 for x in res)} of {len(res)} channels carry a usable hum line")
        for x in res[:a.top]:
            print(f"{x['sid']:22s} {x['lat']:9.4f} {x['lon']:10.4f} fs={x['fs']:5.0f} "
                  f"harmonic={x['harmonic']} score={x['score']:.2f}")
    elif a.cmd == "match":
        from .match import match
        res = match(a.audio, a.record, _t(a.t_from) if a.t_from else None, _t(a.t_to) if a.t_to else None,
                    a.harmonic)
        print(json.dumps(res, indent=1))
    elif a.cmd == "recheck":
        print(json.dumps(RB.recheck(a.tracks, a.record), indent=1))
    elif a.cmd == "compare":
        from .compare import compare
        print(json.dumps(compare(a.ours, a.truth, a.truth_format), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
