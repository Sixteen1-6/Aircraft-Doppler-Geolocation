#!/usr/bin/env python3
"""Publishes a locked answer on the branch "answers", where the upload page fetches it: publish.py FOLDER

The branch holds nothing but the answers of the last KEEP days and is always a single commit without a past, so an
answer that is taken off it is off it for good. The folder comes from the job that handled the visitor's file, so only
its one expected file is looked at, and only as bytes.
"""
import json
import re
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

BRANCH, KEEP, BIGGEST = "answers", 30, 20_000_000
ABOUT = """Answers for visitors of the upload page, each locked with a key that only its visitor has.
Written by .github/workflows/locate.yml. dates.json says when each one was made; they go after 30 days.
"""


def git(folder, *words, check=True):
    r = subprocess.run(["git", "-C", str(folder), *words], check=check, capture_output=True, text=True)
    return r.stdout.strip()


def tidy(folder, today):
    """Takes off what is too old, and writes down the date of what is new."""
    path = folder / "dates.json"
    dates = json.loads(path.read_text()) if path.exists() else {}
    names = {p.stem: p for p in folder.glob("*.bin")}
    dates = {n: dates.get(n, today.isoformat()) for n in names}
    for n, when in list(dates.items()):
        if date.fromisoformat(when) < today - timedelta(days=KEEP):
            names[n].unlink()
            del dates[n]
    path.write_text(json.dumps(dates, indent=1, sort_keys=True) + "\n")
    (folder / "README.md").write_text(ABOUT)


def publish(repo, name, blob, tries=6):
    """One commit with the answers so far and this one. Another run may publish at the same moment: then once more."""
    for turn in range(tries):
        old = git(repo, "ls-remote", "origin", f"refs/heads/{BRANCH}").split("\t")[0]
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            git(folder, "init", "-q")
            git(folder, "config", "user.name", "github-actions[bot]")
            git(folder, "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
            if old:
                git(repo, "fetch", "-q", "--depth=1", "origin", old)
                git(repo, f"--work-tree={folder}", "restore", f"--source={old}", ".")
            (folder / f"{name}.bin").write_bytes(blob)
            tidy(folder, date.today())
            git(folder, "add", "-A")
            git(folder, "commit", "-q", "-m", "Locked answers")
            git(repo, "fetch", "-q", str(folder), "HEAD")
        new = git(repo, "rev-parse", "FETCH_HEAD")
        pushed = subprocess.run(["git", "-C", str(repo), "push", "-q", f"--force-with-lease=refs/heads/{BRANCH}:{old}",
                                 "origin", f"{new}:refs/heads/{BRANCH}"], capture_output=True, text=True)
        if not pushed.returncode:
            return
        time.sleep(2 + 3 * turn)
    raise SystemExit(f"publish: git push failed {tries} times: {pushed.stderr.strip()[-300:]}")


def main():
    (path,) = Path(sys.argv[1]).glob("*.bin")
    if not re.fullmatch(r"[0-9a-f]{20}\.bin", path.name) or path.stat().st_size > BIGGEST:
        sys.exit("publish: this is not an answer")
    publish(Path(__file__).resolve().parents[1], path.stem, path.read_bytes())
    print("published")


if __name__ == "__main__":
    main()
