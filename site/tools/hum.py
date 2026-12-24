"""Build the walkthrough's hum data (hum.json, hum.webp and hum-parts.webp in site/how/data/) from one real run of the
hum clock on the Oyster Bay example.

    FLYOVER_DATA=... python site/tools/hum.py

Needs sound-cues/ and seismic-enf/ with their requirements, Pillow and ffmpeg. The logs of the three power grids for the
day are read from $FLYOVER_DATA/gridlog, and built first when they are missing (10 minutes or more). The rest takes a
minute. What goes on the page is derived from the recording. The recording itself never does.

hum.json        the day, the known start, the tool's own answer, and for each grid how far it was from 60 Hz every 8 s
                from midnight UTC: half thousandths of a hertz, one signed byte each, base64, -128 where the log misses.
                areas: where the grids are, as roughly as seismic-enf draws them, on the 975 x 610 map of us.json
hum.webp        how much louder the recording is at each moment and pitch than around it, all twelve multiples added:
                one column every 8 s, one row for each thousandth of a hertz, high pitch on top, 255 is `top`
hum-parts.webp  the same for each multiple by itself, one picture under the other, coarser and in 16 steps of grey
"""
import base64
import datetime as dt
import itertools
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SITE = Path(__file__).resolve().parents[1]
REPO, OUT = SITE.parent, SITE / "how" / "data"
sys.path.insert(0, str(REPO / "sound-cues"))

from day import albers  # noqa: E402, I001 - site/tools/day.py: the US map's projection
from soundcues import gridlog, hum, humclock  # noqa: E402 - found through the path above

from seismic_enf import grids  # noqa: E402 - gridlog puts seismic-enf/ on the path

AUDIO, DATE = REPO / "audio" / "oyster_bay.webm", "2026-09-08"
KNOWN = 20 * 3600 + 17 * 60 + 30              # s after midnight UTC: the start found from the planes
STEP = humclock.HOP_S                         # s between two columns, and between two values of a log
REACH, TOP = 62, 30.0                         # thousandths of a hertz shown either way; the evidence that is white
FINE = 4                                      # thousandths of a hertz in one row of the single pictures
PART_REACH, PART_TOP, GREYS = 60, 4.0, 16


def smooth(log):
    """The log as the matcher reads it: means over 9 s, nan where more than half of them are missing."""
    ok, nine = np.isfinite(log), np.ones(9)
    n = np.convolve(ok.astype(float), nine, "same")
    return np.where(n > 4.5, np.convolve(np.where(ok, log, 0), nine, "same") / np.maximum(n, 1e-9), np.nan)


def line(path, log):
    """What the page keeps of a grid's log (one value for each second of the day)."""
    v = smooth(log)[::STEP] * 2000
    v = np.append(v, v[-1])                   # midnight at the end of the day
    v = np.where(np.isfinite(v), np.round(v), -128).astype(np.int8)
    about = json.loads(Path(str(path).replace(".csv.gz", ".json")).read_text())
    used = [s for s in about["stations"] if s["windows_used"]]
    return {"stations": len(used), "agree": round(about["median_stations"]), "networks": about["networks_used"],
            "line": base64.b64encode(v.tobytes()).decode()}


def outline(corners, n=10):
    """A shape with corners (lon, lat) as an SVG path on the map; each side gets n points, as it is bent there."""
    a = np.array([*corners, corners[0]], float)
    u = np.arange(n)[:, None] / n
    p = np.concatenate([q + (r - q) * u for q, r in itertools.pairwise(a)])
    return "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in zip(*albers(p[:, 1], p[:, 0]))) + "Z"


def areas():
    def between(west, east):
        return outline([(west, 52), (east, 52), (east, 22), (west, 22)])
    return {"west": between(-130, grids.WEST_OF), "east": between(grids.EAST_OF, -60),
            "state": outline(grids.TEXAS_STATE), "texas": outline(grids.ERCOT_CORE)}


def picture(name, a, **how):
    """a: grey levels, one row for each moment; saved with time to the right and the high pitch on top."""
    p = OUT / name
    Image.fromarray(a.T[::-1].astype(np.uint8)).save(p, lossless=True, quality=100, method=6)
    print(name, p.stat().st_size)
    return {"w": len(a), "h": a.shape[1], **how}


def main():
    paths = {g: gridlog.log_for(g, DATE) for g in gridlog.GRIDS}
    centres, each = humclock.loudness_map(humclock.load_audio(AUDIO))
    total, middle = each.sum(axis=0), len(humclock.DEV) // 2
    day0 = int(dt.datetime.fromisoformat(DATE).replace(tzinfo=dt.timezone.utc).timestamp())
    found, matches = {}, {}
    for g, p in paths.items():
        if p:
            t0, log = humclock.load_log(p)
            assert (t0, len(log)) == (day0, 86400), f"{p} should run from midnight to midnight"
            matches[g] = humclock.match(centres, total, t0, log)[0]
            found[g.split("-")[1].lower()] = line(p, log)
    answer = hum.decide(matches, day0)
    print(json.dumps(answer, indent=1))

    whole = np.round(np.clip(total[:, middle - REACH:middle + REACH + 1] / TOP, 0, 1) * 255)
    rows = range(-PART_REACH, PART_REACH + 1, FINE)
    parts = [np.stack([one[:, middle + r - FINE // 2:middle + r + FINE // 2].mean(1) for r in rows], 1) for one in each]
    grey = np.round(np.clip(np.concatenate(parts[::-1], 1) / PART_TOP, 0, 1) * (GREYS - 1)) * (255 // (GREYS - 1))
    data = {"date": DATE, "known": KNOWN, "step": STEP, "first": int(centres[0]), "tool": answer, "grids": found,
            "areas": areas(), "whole": picture("hum.webp", whole, reach=REACH, top=TOP),
            "parts": picture("hum-parts.webp", grey, reach=PART_REACH, top=PART_TOP, fine=FINE,
                             multiples=list(humclock.HARMONICS))}
    p = OUT / "hum.json"
    p.write_text(json.dumps(data, separators=(",", ":")))
    print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main()
