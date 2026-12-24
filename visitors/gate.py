#!/usr/bin/env python3
"""May this request run now? The first job of .github/workflows/locate.yml, and the one that talks to the visitor.

    gate.py ask                 decides about the issue that got the label, and tells the visitor
    gate.py done ok|failed      after the run: tells the visitor and closes the issue

At most PER_DAY requests run each day (UTC), counted from GitHub's own list of this workflow's runs, so nothing has to
be remembered between them. A run that comes too late says so and takes the label off again. It uses only Python's own
library and GitHub's `gh`.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

PER_DAY = 4
LABEL = "locate"                               # the owner's yes: only people with rights in the repository can add it
FILE = re.compile(r"https://github\.com/user-attachments/files/\d{1,20}/[A-Za-z0-9._-]{1,100}\.zip")


def api(path, **fields):
    """One call to GitHub. With fields, or method=..., it changes something."""
    method = fields.pop("method", "POST" if fields else "GET")
    command = ["gh", "api", "-X", method, f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"]
    if fields:
        command += ["--input", "-"]
    r = subprocess.run(command, input=json.dumps(fields) if fields else None, capture_output=True, text=True,
                       check=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


def say(issue, text):
    api(f"issues/{issue}/comments", body=text)


def before(runs, mine):
    """How many requests were let in today before this run. runs: GitHub's list; mine: this run's number. Two runs that
    start together count each other in one order only, so there are never more than PER_DAY. A run that was started
    again counts again."""
    return sum(r.get("run_attempt", 1) for r in runs
               if r["run_number"] < mine and r["display_title"].startswith(f"{LABEL} #"))


def ask(event):
    """Returns the address of the locked recording if the request may run now, else None."""
    issue = event["issue"]
    number = issue["number"]
    files = FILE.findall(issue.get("body") or "")
    if len(files) != 1:
        say(number, "There must be exactly one file from the upload page in this request, a `.zip`, and I found "
                    f"{len(files) or 'none'}. Please edit the request, or open a new one from the page.")
        api(f"issues/{number}/labels/{LABEL}", method="DELETE")
        return None
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    workflow = os.environ["GITHUB_WORKFLOW_REF"].split("@")[0].split("/")[-1]
    runs = api(f"actions/workflows/{workflow}/runs?event=issues&created=%3E%3D{today}&per_page=100")["workflow_runs"]
    if before(runs, int(os.environ["GITHUB_RUN_NUMBER"])) >= PER_DAY:
        say(number, f"Today's {PER_DAY} recordings have been searched already. This one is not forgotten: it can start "
                    "after midnight UTC, when the label is added again.")
        api(f"issues/{number}/labels/{LABEL}", method="DELETE")
        return None
    say(number, "The search has started. It usually takes about 10 minutes, and I'll write here when it is done. You "
                "can close the page meanwhile, but keep your private link: it is the only way to open the answer.")
    return files[0]


def done(number, well):
    if well:
        say(number, "Done. **Open your private link** to see the answer. Nobody else can open it. It stays there "
                    "for at least 30 days.")
        api(f"issues/{number}", method="PATCH", state="closed", state_reason="completed")
    else:
        say(number, "This didn't work: the file could not be opened, or the computer stopped. Please make the file "
                    "again on the upload page and open a new request.")
        api(f"issues/{number}", method="PATCH", state="closed", state_reason="not_planned")


def main():
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        event = json.load(f)
    if sys.argv[1:] == ["ask"]:
        address = ask(event)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"file={address or ''}\n")
    elif sys.argv[1:2] == ["done"]:
        done(event["issue"]["number"], sys.argv[2] == "ok")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
