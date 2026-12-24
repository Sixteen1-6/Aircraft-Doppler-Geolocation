#!/usr/bin/env python3
"""May this search run now? The first step of .github/workflows/locate.yml.

The mailbox starts no more than PER_DAY searches a day (UTC). This counts them once more, from GitHub's own list of this
workflow's runs, so the limit holds even if the mailbox is wrong. A run that is one too many sends its recording back in
line for the next day. It uses only Python's own library and GitHub's `gh`.
"""
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import postman

PER_DAY = json.loads((Path(__file__).parent / "mailbox" / "wrangler.json").read_text())["vars"]["PER_DAY"]


def before(runs, mine):
    """How many searches were let in today before this run. runs: GitHub's list; mine: this run's number. Two runs that
    start together count each other in one order only, so there are never more than PER_DAY. A run that was started
    again counts again."""
    return sum(r.get("run_attempt", 1) for r in runs if r["run_number"] < mine)


def runs_today():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = f"actions/workflows/locate.yml/runs?event=workflow_dispatch&created=%3E%3D{today}&per_page=100"
    r = subprocess.run(["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"], capture_output=True, text=True,
                       check=True)
    return json.loads(r.stdout)["workflow_runs"]


def main():
    go = before(runs_today(), int(os.environ["GITHUB_RUN_NUMBER"])) < PER_DAY
    if not go:
        postman.tell(os.environ["NAME"], "later")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"go={'yes' if go else 'no'}\n")
    print("yes" if go else f"not today: {PER_DAY} have run")


if __name__ == "__main__":
    main()
