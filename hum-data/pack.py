"""Make the packed records of the power grids and store them in this repository's Releases. The workflows new-days.yml
and hum-data.yml run this on GitHub's machines; the days that are stored already are left alone, so it can be stopped
and started again.

    python hum-data/pack.py missing 2025-01-01 2025-12-31 [--jobs 6]    the days not stored yet, as JSON, shared out
    python hum-data/pack.py make 2025-07-12 ... [--upload] [--hours 5]  build days, and store them (--wary: good ones)
    python hum-data/pack.py again 2025-01-30 ... [--upload]             make empty records again from the stored tracks
    python hum-data/pack.py index                                       write index.csv from what is stored

A day loads about 1 GB and takes 6 minutes of one core. EarthScope gives 1 GiB a day without an account and 1 TiB with
one: SEISMIC_ENF_TOKEN holds the account's access token. `missing`, `index` and --upload need GitHub's command line
program (gh), signed in.
"""
import argparse
import csv
import datetime as dt
import io
import json
import os
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import partial
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "flight-data"), str(HERE.parent / "sound-cues")]

from build import YEARS, gh, stored  # noqa: E402 - flight-data/build.py
from soundcues import gridlog  # noqa: E402

from flyloc import packed  # noqa: E402

DAYS = HERE / "days"
REPO = packed.HOME.removeprefix("https://github.com/")
AT_ONCE = 10                                      # days uploaded together: GitHub counts the calls
TRIES = 3
SETTLES = 3                                       # days after which a day's data is taken to be complete
LATE = 9                                          # days after which nothing more is waited for (new-days.yml)


def tag(date):
    return f"hum-{date[:4]}"


def tracks(date):
    """What each station heard, from which the records can be made again without loading 1 GB."""
    return f"{date}.tracks.zip"


def missing(first, last, jobs):
    """The days from first to last that aren't stored, shared out among so many jobs. Without the last days: a station
    whose data comes in late would be missing in their records for good."""
    first, last = dt.date.fromisoformat(first), dt.date.fromisoformat(last)
    last = min(last, dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=SETTLES))
    have = {name for year in range(first.year, last.year + 1) for name in stored(f"hum-{year}")}
    days = [(first + dt.timedelta(days=k)).isoformat() for k in range((last - first).days + 1)]
    days = [d for d in days if f"{d}.zip" not in have]
    return [" ".join(days[k::jobs]) for k in range(min(jobs, len(days)))]


def build(grid, date):
    """Builds the log of one grid. Returns why something is missing in it, or None."""
    fdsn = gridlog.enf.fdsn
    fdsn.closed.clear()
    fdsn.failed.clear()
    gridlog.log_for(grid, date, DAYS, log=lambda text: None, strict=True)
    if not gridlog.settled(gridlog.paths_for(date, DAYS)[grid], strict=True):
        return next(iter([*fdsn.closed.values(), *fdsn.failed]), "a data centre doesn't answer")


def full_hour():
    """Seconds until a minute after the next full hour, when hourly allowances begin anew."""
    return 3660 - time.time() % 3600


def settle(grids, date, until, last):
    """Builds the logs of a day in the pool `grids`. Returns whether all are there. If the account's hourly allowance
    is used up, it goes on in the next hour, but not after `until`. If a download failed, the day has to wait for its
    `last` turn. Then it is asked for a few times more, and a good log counts though something is still missing in it.
    What was loaded is kept, so another try asks only for the rest."""
    paths, wait = gridlog.paths_for(date, DAYS), 0
    try:
        for _ in range(TRIES):
            if time.time() + wait > until:
                break
            time.sleep(wait)
            waiting = [grids.submit(build, grid, date) for grid, path in paths.items()
                       if not gridlog.settled(path, strict=True)]
            why = [text for text in [future.result() for future in waiting] if text]
            if not why:
                return True
            print(f"{date}: {why[0]}", flush=True)
            if any("used up" in text for text in why):
                wait = full_hour()
            elif last:
                wait = 60
            else:
                break
    except Exception:                                 # one bad day must not stop the others
        traceback.print_exc()
    return last and all(gridlog.settled(path) for path in paths.values())


def faults(date):
    """Why the records of a day shouldn't be stored without anybody looking at them. In the East and the West they were
    good on each of the first 721 days, so anything less is a fault. In Texas they weren't on one day in eight of 2026,
    but such a day waits until it is LATE, because stations may still send."""
    late = (dt.datetime.now(dt.timezone.utc).date() - dt.date.fromisoformat(date)).days >= LATE
    out = []
    for grid, path in gridlog.paths_for(date, DAYS).items():
        if not path.exists():
            out.append(f"{grid} has no record")
        elif not gridlog.good(path) and not (grid == "US-TEXAS" and late):
            meta = json.loads(Path(str(path).removesuffix(".csv.gz") + ".json").read_text())
            out.append(f"{grid} covers {100 * meta['coverage']:.0f} % with {meta['median_stations']:g} stations")
    return out


def pack(date):
    """The day's two files: the records, and what they were made of."""
    paths = gridlog.paths_for(date, DAYS)
    files = [DAYS / f"{date}.zip", DAYS / tracks(date)]
    with zipfile.ZipFile(files[0], "w", zipfile.ZIP_DEFLATED) as records, zipfile.ZipFile(files[1], "w") as rows:
        for path in paths.values():
            stem = str(path).removesuffix(".csv.gz")
            for end in (".csv.gz", ".json", ".none"):                 # the JSON file last, as gridlog.fetch wants it
                if Path(stem + end).exists():
                    records.write(stem + end, Path(stem + end).name)
            if Path(stem + ".tracks.npz").exists():
                rows.write(stem + ".tracks.npz", Path(stem + ".tracks.npz").name)
    covered = [json.loads(Path(str(p).removesuffix(".csv.gz") + ".json").read_text())["coverage"] if p.exists() else 0
               for p in paths.values()]
    print(f"{date}: {files[0].stat().st_size / 1e6:.1f} MB; of the day " + ", ".join(
        f"{grid} {100 * c:.0f} %" for grid, c in zip(paths, covered)), flush=True)
    return files


def store(files):
    """Uploads the pairs of pack(), and deletes them here. The records go last: a day counts as stored when they are
    there. GitHub takes about 500 uploads an hour. If it refuses, they are sent again after a minute and in the next
    hour. Returns the pairs that it still refuses, to be sent with the next ones."""
    for wait in (60, full_hour(), 0):
        try:
            for tagged in sorted({tag(records.name) for records, _ in files}):
                for which in (1, 0):
                    mine = [str(pair[which]) for pair in files if tag(pair[0].name) == tagged]
                    gh("release", "upload", tagged, *mine, "--clobber", "--repo", REPO)
            break
        except subprocess.CalledProcessError as e:
            print(f"GitHub refused an upload: {(e.stderr or '').strip()[-300:]}", flush=True)
            time.sleep(wait)
    else:
        return files
    for records, rows in files:
        for path in [records, rows, *DAYS.glob(f"*_{records.stem.replace('-', '')}T0000_*")]:
            path.unlink()
    return []


def make(dates, upload, hours, wary=False):
    """Builds and stores the days, and begins none after so many hours. What failed is tried once more at the end.
    If `wary`, a day with faults() isn't stored. Returns the days that are still missing."""
    until, left, done, doubtful = time.time() + hours * 3600, dates, [], []
    DAYS.mkdir(exist_ok=True)
    with ProcessPoolExecutor(os.cpu_count()) as grids, ThreadPoolExecutor(2) as days:      # two at once keep it busy
        for last in (False, True):
            failed, turn = [], partial(settle, grids, until=until, last=last)
            for date, there in zip(left, days.map(turn, left), strict=True):
                if there and wary and (why := faults(date)):
                    print(f"{date} isn't stored, at least not yet: {', '.join(why)}", flush=True)
                    doubtful.append(date)
                elif there:
                    done.append(pack(date))
                else:
                    failed.append(date)
                if upload and len(done) >= AT_ONCE:
                    done = store(done)
            left = failed
    if upload and done:
        left += [records.stem for records, _ in store(done)]
    return left + doubtful


def again(dates, upload):
    """Makes the records of these days that hold nothing again, from the stored tracks and with today's rules of
    agreement, without loading anything. Stores the days in which that brought something. Returns those that GitHub
    refused."""
    DAYS.mkdir(exist_ok=True)
    done, known = [], json.loads(gridlog.KNOWN.read_text())
    for date in dates:
        for name in (f"{date}.zip", tracks(date)):
            with urllib.request.urlopen(f"{gridlog.url(date).rpartition('/')[0]}/{name}", timeout=60) as r:
                zipfile.ZipFile(io.BytesIO(r.read())).extractall(DAYS)
        empty = {grid: str(path).removesuffix(".csv.gz") for grid, path in gridlog.paths_for(date, DAYS).items()
                 if gridlog.empty(path)}
        came = [gridlog.enf.rebuild_offline(stem, known[grid], log=lambda text: None)["coverage"]
                for grid, stem in empty.items()]
        if any(came):
            done.append(pack(date))
        if upload and len(done) >= AT_ONCE:
            done = store(done)
    return [records.stem for records, _ in (store(done) if upload and done else [])]


def about(row):
    """A line of index.csv: what stored() says of a day, and how much of it each record covers (a share) with how many
    stations (their median)."""
    with urllib.request.urlopen(row["url"], timeout=60) as r:
        day = zipfile.ZipFile(io.BytesIO(r.read()))
    for grid, path in gridlog.paths_for(row["date"], "").items():
        name = path.name.removesuffix(".csv.gz") + ".json"
        meta = json.loads(day.read(name)) if name in day.namelist() else dict(coverage=0, median_stations=0)
        row |= {f"{grid}_covered": f"{meta['coverage']:.3f}", f"{grid}_stations": f"{meta['median_stations']:g}"}
    return row


def index():
    file, known = HERE / "index.csv", {}
    if file.exists():
        with open(file) as f:
            known = {row["sha256"]: row for row in csv.DictReader(f)}
    days = [dict(date=name.removesuffix(".zip"), bytes=size, sha256=sha, url=gridlog.url(name.removesuffix(".zip")))
            for year in YEARS for name, (size, sha) in sorted(stored(f"hum-{year}").items())
            if not name.endswith(".tracks.zip")]
    with ThreadPoolExecutor(8) as some:
        rows = list(some.map(lambda day: known.get(day["sha256"]) or about(day), days))
    with open(file, "w", newline="") as f:
        out = csv.DictWriter(f, rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    print(f"{len(rows)} days, {sum(int(r['bytes']) for r in rows) / 1e9:.1f} GB")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    p = sub.add_parser("missing")
    p.add_argument("first")
    p.add_argument("last")
    p.add_argument("--jobs", type=int, default=6)
    p = sub.add_parser("make")
    p.add_argument("dates", nargs="+")
    p.add_argument("--upload", action="store_true")
    p.add_argument("--hours", type=float, default=1e6, help="begin no day after so many hours")
    p.add_argument("--wary", action="store_true", help="leave out days in whose records something is missing")
    p = sub.add_parser("again")
    p.add_argument("dates", nargs="+")
    p.add_argument("--upload", action="store_true")
    sub.add_parser("index")
    a = ap.parse_args()
    if a.do == "missing":
        print(json.dumps(missing(a.first, a.last, a.jobs)))
    elif a.do == "index":
        index()
    elif left := again(a.dates, a.upload) if a.do == "again" else make(a.dates, a.upload, a.hours, a.wary):
        sys.exit(f"still missing: {' '.join(left)}")


if __name__ == "__main__":
    main()
