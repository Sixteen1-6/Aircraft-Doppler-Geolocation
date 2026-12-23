"""python -m soundcues.hum CLIP DATE: the start time and the power grid of a recording, from its mains hum.

Prints and returns one answer: "dated" with the start, its tolerance, the area that grid serves and the chance that the
date is wrong, or "not dated". The recording has to begin and end on the given UTC day.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math

from . import gridlog, humclock

MIN_LEAD = 1.5            # PROTOCOL.md: fixed before the Eastern and Western logs were used
TOLERANCE_S = 10          # chosen after seeing the 16 development clips it dated: the largest error was 7 s
MIN_FRAMES = 10           # about 2 minutes of sound: less can't hold enough of the grid's wander
# Where each grid serves homes, drawn generously because the grids overlap at their borders:
# south, north, west, east.
AREAS = {"US-EAST": (24.0, 50.0, -108.0, -66.0), "US-WEST": (30.0, 50.0, -125.5, -100.5),
         "US-TEXAS": (25.5, 36.6, -105.5, -93.3)}


def chance_wrong(lead):
    """The chance that a search leads by this much when the log can't match the clip.
    Measured on 216 such searches (another day, another grid, or a log run backwards): 26 % lead by 0.5, 6.5 % by 1,
    2.3 % by 1.25 and 0.9 % by 1.5; the largest lead was 1.72. This curve follows them from 1 on. It stops at 1 in
    1,000, because 216 searches can't show anything rarer."""
    return min(1.0, max(0.001, 3.3 * math.exp(-4.0 * lead)))


def decide(matches, day0):
    """matches: {grid: Match}. The best start of all grids, if it leads every other start on every grid."""
    grid = max(matches, key=lambda g: matches[g].score)
    m = matches[grid]
    others = [q.score for g, q in matches.items() if g != grid]
    lead = min([m.lead] + [m.score - z for z in others])
    out = {"status": "dated" if lead >= MIN_LEAD else "not dated", "lead": round(lead, 2), "score": round(m.score, 2)}
    if out["status"] == "dated":
        out.update(grid=grid, start_s=m.start_unix - day0, tolerance_s=TOLERANCE_S, area=AREAS[grid],
                   start_utc=dt.datetime.fromtimestamp(m.start_unix, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   chance_wrong=float(f"{chance_wrong(lead):.2g}"),
                   recorder_clock_ppm=round(m.clock_ppm))
    out["grids"] = {g: {"score": round(q.score, 2), "lead": round(q.lead, 2), "log_covers": round(q.covered, 2)}
                    for g, q in matches.items()}
    return out


def date_clip(audio, date, logs=None, log=print):
    """logs: {grid: path of its log}; built from public seismometers when not given."""
    if logs is None:
        logs = {g: gridlog.log_for(g, date, log=log) for g in gridlog.GRIDS}
    logs = {g: p for g, p in logs.items() if p}
    if not logs:
        return {"status": "not dated", "why": "no grid log for this day"}
    centres, L = humclock.loudness_map(humclock.load_audio(audio))
    if len(centres) < MIN_FRAMES:
        return {"status": "not dated", "why": "the recording is too short"}
    day0 = int(dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc).timestamp())
    matches = {}
    for g, p in logs.items():
        t0, f = humclock.load_log(p)
        matches[g] = humclock.match(centres, L.sum(axis=0), t0, f, first=day0)[0]
    return decide(matches, day0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio")
    ap.add_argument("date", help="UTC date, YYYY-MM-DD")
    a = ap.parse_args()
    print(json.dumps(date_clip(a.audio, a.date, log=lambda s: print(s, flush=True)), indent=1))


if __name__ == "__main__":
    main()
