"""Where and when was this recorded? The planes tell, and the mains hum tells them where to look.

    cd sound-cues
    python -m soundcues.locate CLIP DATE                 the audio file and the UTC date on which it was recorded

`./locate` searches every start time of the day and the whole country. When the hum clock can date the recording, this
command first tries only the starts and the part of the country that the hum allows, which is quick and leaves luck few
tries. The hum is almost always right, but not always. So unless that first search is sure of its place, the whole
search runs too, and a place that only the whole search is sure of is named as well. PROTOCOL.md has the rules, fixed
before they were measured.

The results go to <data>/results/NAME/: outcome.json, and the pages of both searches in hum/report and whole/report.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from pathlib import Path

from . import gridlog, hum

REPO = Path(__file__).resolve().parents[2]
TOLERANCE = 15.0          # s: twice the hum clock's largest error on the development clips
SAME = 2000.0             # m: places closer than this are one
LOCATED, AMBIGUOUS, NOT_LOCATED = SURENESS = "located", "ambiguous", "not located"


def _search():
    """The search of ./locate. Imported when it is needed, because it compiles itself."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from flyby import run
    return run.locate


def date_by_hum(audio, date, data):
    """The hum clock's answer; the logs of the three grids are built the first time a date is asked for."""
    logs = {g: gridlog.log_for(g, date, out=gridlog.folder(data)) for g in gridlog.GRIDS}
    return hum.date_clip(audio, date, logs)


def is_same(a, b):
    """Are these two guesses one place?"""
    if a is None or b is None:
        return False
    north = (a["lat"] - b["lat"]) * 111_200
    east = (a["lon"] - b["lon"]) * 111_200 * math.cos(math.radians(a["lat"]))
    return math.hypot(north, east) <= SAME


def combine(near, whole):
    """One answer from the search with the hum and the whole search: (outcome, reason, places, guess)."""
    if whole["outcome"] == LOCATED and not is_same(near["guess"], whole["guess"]):
        places = [p for p in (whole["guess"], near["guess"]) if p]
        return AMBIGUOUS, "the planes and the mains hum contradict each other", places, places[0]
    if is_same(near["guess"], whole["guess"]):
        best = min(near, whole, key=lambda o: SURENESS.index(o["outcome"]))
        return best["outcome"], best["reason"], best["places"], best["guess"]
    return near["outcome"], near["reason"], near["places"], near["guess"] or whole["guess"]


def locate(audio, date, data, folder, cores=None, clock=date_by_hum, search=None):
    """The answer as a dict, written to folder/outcome.json. clock and search: the hum clock and the search to use."""
    search = search or _search()
    begun = time.time()
    dated = clock(audio, date, data)
    seconds = {"hum": round(time.time() - begun, 1)}
    near = whole = None
    if dated["status"] == "dated":
        print(f"\nThe mains hum says: started {dated['start_utc']}, on the {dated['grid']} grid", flush=True)
        start, (south, north, west, east) = dated["start_s"], dated["area"]
        near = search(audio, date, data, folder / "hum", [(start - TOLERANCE, start + TOLERANCE)],
                      (south, west, north, east), cores)
        seconds["search with the hum"] = round(sum(near["seconds"].values()), 1)
    else:
        print("\nThe mains hum can't date this recording", flush=True)
    if near is None or near["outcome"] != LOCATED:
        whole = search(audio, date, data, folder / "whole", None, None, cores)
        seconds["whole search"] = round(sum(whole["seconds"].values()), 1)
    if near and whole:
        outcome, reason, places, guess = combine(near, whole)
    else:
        outcome, reason, places, guess = (((near or whole)[k]) for k in ("outcome", "reason", "places", "guess"))
    seconds["all"] = round(time.time() - begun, 1)
    other = whole["guess"] if near and whole and not places and not is_same(guess, whole["guess"]) else None
    out = dict(audio=audio.name, date=date, outcome=outcome, reason=reason, places=places, guess=guess,
               other=other, hum=dated, seconds=seconds,
               searches={k: v["line"] for k, v in (("with the hum", near), ("whole", whole)) if v})
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "outcome.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def line(out):
    """The answer in one line."""
    def spot(p):
        return f"{p['lat']:.5f}, {p['lon']:.5f}, started {p['start_utc']} UTC"

    named = "; ".join(spot(p) for p in out["places"][:3])
    if not named and out["guess"]:
        named = "best guess " + spot(out["guess"])
        named += f"; the whole search's: {spot(out['other'])}" if out["other"] else ""
    return f"{out['outcome']}: {out['reason']}" + (f" ({named})" if named else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio", type=Path)
    ap.add_argument("date", help="UTC date, YYYY-MM-DD")
    ap.add_argument("--name", help="the run's name (default: from the audio file and the date)")
    ap.add_argument("--data", type=Path, help="the data folder (default: $FLYOVER_DATA or ~/flyover-data)")
    ap.add_argument("--cores", type=int, help="how many processor cores to use (default: all)")
    a = ap.parse_args()
    data = (a.data or Path(os.environ.get("FLYOVER_DATA") or Path.home() / "flyover-data")).expanduser().resolve()
    os.environ["FLYLOC_DATA"] = str(data)                 # the flights are downloaded there too
    name = a.name or re.sub(r"[^A-Za-z0-9_-]+", "_", a.audio.stem) + f"_{a.date}_hum"
    out = locate(a.audio.resolve(), a.date, data, data / "results" / name, a.cores)
    print(f"\nRESULT: {line(out)}")


if __name__ == "__main__":
    main()
