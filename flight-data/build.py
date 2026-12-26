"""Make the packed days and store them in this repository's Releases. The workflows new-days.yml and flight-data.yml run
this on GitHub's machines; the days that are stored already are left alone, so it can be stopped and started again at
any time.

    python flight-data/build.py missing 2025-01-01 2025-12-31 [--per-job 8]    the days not stored yet, as JSON
    python flight-data/build.py make 2025-07-12 ... [--upload] [--wary]        pack days, and store them
    python flight-data/build.py index                                          write index.csv from what is stored

One day takes about 5 minutes on 4 cores, 16 GB of memory and 13 GB of disk. Needs aria2, and for everything but `make`
without --upload GitHub's command line program (gh), signed in.
"""
import argparse
import csv
import datetime as dt
import json
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flyover-locate"))
from flyloc import adsb, packed

HERE = Path(__file__).resolve().parent
REPO = packed.HOME.removeprefix("https://github.com/")
YEARS = range(2025, dt.date.today().year + 1)             # each has a release


class Holes(Exception):
    pass


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def stored(tag):
    """The files of a release that are completely uploaded: name -> size and SHA-256."""
    releases = json.loads(gh("api", f"repos/{REPO}/releases?per_page=100"))
    release = next((r["id"] for r in releases if r["tag_name"] == tag), None)
    out, page = {}, 1
    while release:
        assets = json.loads(gh("api", f"repos/{REPO}/releases/{release}/assets?per_page=100&page={page}"))
        out |= {a["name"]: (a["size"], (a.get("digest") or "").removeprefix("sha256:"))
                for a in assets if a["state"] == "uploaded"}
        if len(assets) < 100:
            break
        page += 1
    return out


def missing(first, last, per_job):
    """The days from first to last that aren't stored, in groups of per_job."""
    first, last = dt.date.fromisoformat(first), dt.date.fromisoformat(last)
    have = {name for year in range(first.year, last.year + 1) for name in stored(packed.tag(str(year)))}
    days = [(first + dt.timedelta(days=k)).isoformat() for k in range((last - first).days + 1)]
    days = [d for d in days if f"{d}.zip" not in have]
    return [" ".join(days[i:i + per_job]) for i in range(0, len(days), per_job)]


def holes(times, date):
    """When the archive begins or ends to have next to nothing: the ten minutes with five times more or fewer points
    than the ten before. On days without a hole the largest such step was 3.5, on the 17 with one it was 26 or more."""
    if not len(times):
        return ["00:00"]
    midnight = dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc).timestamp()
    pieces = 1 + np.bincount(np.clip((times - midnight) // 600, 0, 143).astype(int), minlength=144)
    edges = 1 + np.flatnonzero(np.abs(np.diff(np.log(pieces))) > np.log(5))
    return [f"{k // 6:02d}:{k % 6}0" for k in edges]


def make(date, upload, wary=False):
    """Pack one day; with upload, store it and delete it here. If `wary`, a day with holes isn't stored."""
    t0 = time.time()
    file = packed.FOLDER / f"{date}.zip"
    if not file.exists():
        adsb.fetch(date, archive=True)
        cache = adsb.extract(date, packed.BOX, archive=True)
        for part in adsb.parts(date):
            part.unlink()                                     # 4 GB, no longer needed
        about = packed.pack(cache, file, date, adsb.type_table())
        shutil.rmtree(cache.parent)
        print(f"{date}: {about['with_points']:,} aircraft, {about['points']:,} points, "
              f"{file.stat().st_size / 1e6:.1f} MB in {time.time() - t0:.0f} s", flush=True)
    if wary and (gone := holes(packed.read(file)[1][:, 0], date)):
        raise Holes(f"hardly any flights for a while, before or after {' and '.join(gone[:4])}, so it isn't stored")
    if upload:
        gh("release", "upload", packed.tag(date), str(file), "--clobber", "--repo", REPO)
        file.unlink()


def index():
    rows = [(name.removesuffix(".zip"), size, sha, packed.url(name.removesuffix(".zip")))
            for year in YEARS for name, (size, sha) in sorted(stored(packed.tag(str(year))).items())]
    with open(HERE / "index.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(("date", "bytes", "sha256", "url"))
        out.writerows(rows)
    print(f"{len(rows)} days, {sum(r[1] for r in rows) / 1e9:.1f} GB")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    p = sub.add_parser("missing")
    p.add_argument("first")
    p.add_argument("last")
    p.add_argument("--per-job", type=int, default=8)
    p = sub.add_parser("make")
    p.add_argument("dates", nargs="+")
    p.add_argument("--upload", action="store_true")
    p.add_argument("--wary", action="store_true", help="leave out days with holes of twenty minutes or more")
    sub.add_parser("index")
    a = ap.parse_args()
    if a.do == "missing":
        print(json.dumps(missing(a.first, a.last, a.per_job)))
    elif a.do == "index":
        index()
    else:
        failed = []
        for date in a.dates:
            try:
                make(date, a.upload, a.wary)
            except FileNotFoundError as e:                    # adsb.lol has no such day
                print(f"{date}: {e}", flush=True)
            except Holes as e:
                print(f"{date}: {e}", flush=True)
                failed.append(date)
            except Exception:                                 # one bad day must not stop the others
                traceback.print_exc()
                failed.append(date)
                shutil.rmtree(adsb.day_dir(date), ignore_errors=True)
        if failed:
            sys.exit(f"failed: {' '.join(failed)}")


if __name__ == "__main__":
    main()
