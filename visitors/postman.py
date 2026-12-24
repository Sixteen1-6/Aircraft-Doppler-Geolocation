#!/usr/bin/env python3
"""Talks to the mailbox (visitors/mailbox/) from a run of locate.yml.

    postman.py fetch NAME FILE                 brings the locked recording
    postman.py tell NAME done|failed|later     says how the run ended

Its address is in the environment variable MAILBOX. The mailbox believes this because of a token that GitHub signs for
this one run and that is worth nothing after some minutes. It uses only Python's own library.
"""
import contextlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OURS = re.compile(r"https://doppler-mailbox\.[a-z0-9-]+\.workers\.dev|http://localhost:\d+")
BIGGEST = 25_000_000                           # bytes, as in mailbox.js
FRESH = 180                                    # s: how long a token is used
_token = {}


def address():
    at = os.environ["MAILBOX"]
    if not OURS.fullmatch(at):
        raise ValueError("this is not the address of the mailbox")
    return at


def token():
    """GitHub's word that this is a run of locate.yml. The job needs the permission "id-token: write" for it."""
    if time.monotonic() > _token.get("until", 0):
        url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=" + urllib.parse.quote(address(), safe="")
        head = {"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}
        with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=30) as r:
            _token.update(value=json.load(r)["value"], until=time.monotonic() + FRESH)
    return _token["value"]


def ask(method, path, body=None, tries=5, timeout=60):
    """One call to the mailbox. Returns the bytes it sends, or None if it has nothing there."""
    for turn in range(tries):
        try:
            head = {"Authorization": "Bearer " + token(), "User-Agent": "locate"}
            r = urllib.request.Request(f"{address()}/{path}", method=method, data=body, headers=head)
            with urllib.request.urlopen(r, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code < 500 or turn == tries - 1:
                raise
        except OSError:
            if turn == tries - 1:
                raise
        time.sleep(2 ** turn)


def fetch(name):
    """The locked recording, from its pieces."""
    out = b""
    while (piece := ask("GET", f"{name}/{len(out) >> 20}")) is not None:
        out += piece
        if len(piece) < 1 << 20 or len(out) > BIGGEST:
            break
    return out


def tell(name, how):
    ask("POST", f"{name}/{how}", b"")


def progress(name, box):
    """What the search has done so far, locked for the visitor. The search goes on if this doesn't get through."""
    with contextlib.suppress(OSError, KeyError, ValueError):
        ask("PUT", f"{name}/progress", box, tries=2, timeout=10)


def main():
    what, name, *more = sys.argv[1:]
    if not re.fullmatch(r"[0-9a-f]{20}", name):
        sys.exit("postman: this is not a request")
    if what == "fetch":
        blob = fetch(name)
        if not blob:
            sys.exit("postman: the mailbox doesn't have it any more")
        Path(more[0]).write_bytes(blob)
    elif what == "tell" and more[0] in ("done", "failed", "later"):
        tell(name, more[0])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
