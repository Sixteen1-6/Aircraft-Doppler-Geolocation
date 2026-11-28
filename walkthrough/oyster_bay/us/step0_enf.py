"""Step 0: date the recording from its mains hum (ENF), before any flight is looked at.

A recording made near mains-powered equipment picks up the grid's 60 Hz hum (often more clearly at 120, 240 or
360 Hz). The grid's frequency wanders by a few hundredths of a hertz, the same everywhere on one grid, so the hum
in the recording is a fingerprint of when it was made. seismic-enf rebuilds that wander for the whole given
date from public seismometers, for the Eastern, Western and Texas grids, and slides the recording's hum along each.

Fixed rule (set on the dev recordings before blind test 2; Oyster Bay gave r 0.79 vs a runner-up of 0.32, and
wrong-day records gave a best r of 0.11-0.40 within 0.05 of their runners-up):
  no hum      the clearest harmonic has a usable line in fewer than 80 % of seconds: nothing is used
  dated       best r >= 0.5, it beats every start more than 60 s away on that grid by >= 0.2, and the other
              grids' best by >= 0.2. Steps 3 and 5 then use the grid and the start time.
  not dated   otherwise: hum present but no clear fit. Nothing is used.
Texas was added after its rebuild was graded on two 2019 windows (r 0.9985, 0.8 and 1.3 mHz) and checked in
2026 (9 agreeing stations; r 0.06 and 0.05 against the Eastern and Western records). Quebec, Alaska and Hawaii
are separate grids and are not searched.

Output: $WALK_DATA/us/NAME/enf.json, plus the two day records in $WALK_DATA/us/NAME/enf/ (each record also
saves its per-station tracks, so it can be checked again without downloading anything). All of it is also
copied to recordings/NAME/enf/, to be committed (see seismic-enf/DATA.md).
"""
import argparse
import datetime as dt
import shutil
import sys

import numpy as np

from common import DATE, REC, REC_LEN, REPO, WORK, write_json

sys.path.insert(0, str(REPO / "seismic-enf"))
from seismic_enf.match import audio_track, match_track
from seismic_enf.rebuild import rebuild

GRIDS = ("US-EAST", "US-WEST", "US-TEXAS")
MIN_HUM = 0.80              # share of seconds with a grid-like line on the clearest harmonic
MIN_R = 0.50
MIN_LEAD = 0.20             # over the runner-up start (> 60 s away) and over the other grid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    a = ap.parse_args()
    print(f"recording: {a.audio} ({REC_LEN:.0f} s), date {DATE}")
    f_a, h, score = audio_track(a.audio)
    out = {"date": DATE, "harmonic_hz": 60 * h, "hum_score": round(score, 3),
           "rule": {"min_hum": MIN_HUM, "min_r": MIN_R, "min_lead": MIN_LEAD}}
    if score < MIN_HUM:
        out["status"] = "no hum"
        print(f"ENF: no usable mains hum (best {60 * h} Hz in {score * 100:.0f} % of seconds < {MIN_HUM * 100:.0f} %)")
        write_json(WORK / "enf.json", out, indent=1)
        keep()
        return
    day = dt.datetime.fromisoformat(DATE).replace(tzinfo=dt.timezone.utc)
    res = {}
    for g in GRIDS:
        print(f"\n== {g}: rebuilding {DATE} from public seismometers")
        stem, meta = rebuild(g, day, day + dt.timedelta(days=1), str(WORK / "enf"))
        last = day + dt.timedelta(days=1) - dt.timedelta(seconds=len(f_a))
        m = match_track(f_a, h, score, stem + ".csv.gz", day, last, keep_curve=True)
        m.update(record=stem + ".csv.gz", coverage=meta["coverage"], median_stations=meta["median_stations"])
        res[g] = m
        print(f"{g}: best start {m['best_start_utc']}  r {m['r']:.3f}  runner-up {m['runner_up_r']:.3f}  "
              f"(record covers {meta['coverage'] * 100:.0f} % of the day)")
    # for the slides: the recording's hum track, and r at every start on each grid
    np.savez_compressed(WORK / "enf" / "curves.npz", f_audio=f_a, harmonic=h,
                        **{f"{g}_{k}": res[g].pop(f"_{k}") for g in res for k in ("starts", "r", "t0", "rec")})
    best = max(res, key=lambda g: res[g]["r"])
    other = max((res[g]["r"] for g in res if g != best), default=0.0)
    b = res[best]
    lead_start, lead_grid = b["r"] - (b["runner_up_r"] or 0.0), b["r"] - other
    ok = b["r"] >= MIN_R and lead_start >= MIN_LEAD and lead_grid >= MIN_LEAD
    start = dt.datetime.fromisoformat(b["best_start_utc"]).timestamp()
    out.update(status="dated" if ok else "not dated", grid=best, start_utc=b["best_start_utc"], start_unix=start,
               r=b["r"], lead_over_other_starts=round(lead_start, 3), lead_over_other_grid=round(lead_grid, 3),
               grids=res)
    print(f"\nENF VERDICT: {out['status']}: {best}, recording start {b['best_start_utc']} "
          f"(r {b['r']:.2f}; lead {lead_start:.2f} over other starts, {lead_grid:.2f} over the other grid)")
    write_json(WORK / "enf.json", out, indent=1)
    keep()


def keep():
    """Copy step 0's outputs into the recording's folder, so they are committed with it and survive the
    container: the verdict, the match curves, and both day records with their per-station tracks."""
    dst = REC / "enf"
    dst.mkdir(exist_ok=True)
    shutil.copy2(WORK / "enf.json", dst / "enf.json")
    for p in (WORK / "enf").glob("*"):
        if p.suffix in (".gz", ".json", ".npz"):
            shutil.copy2(p, dst / p.name)
    print(f"kept in {dst}")


if __name__ == "__main__":
    main()
