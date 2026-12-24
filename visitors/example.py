#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43"]
# ///
"""Makes one of the page's examples out of a real answer.

    visitors/example.py ANSWER LINK OUT      ANSWER: the locked answer; visitors/serve.py keeps them in visitors/answers
                                             of its data folder. LINK: its private link, or the key at the end of it.
                                             OUT: site/locate/example.json or site/locate/example-unsure.json

Send the recording through the page, so that the example is what a visitor would get. Nothing in the answer changes, but
the planes keep only their type: who owns them is nobody's business on a public page.
"""
import base64
import gzip
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from job import ANSWER


def unlock(box, link):
    key = base64.urlsafe_b64decode(link.split("=")[-1] + "=")
    return json.loads(gzip.decompress(AESGCM(key).decrypt(box[8:20], box[20:], ANSWER)))


def nameless(answer):
    """The answer without registrations and transponder codes. Two fly-overs by one plane can still be told from two
    planes: each plane gets a number."""
    run, numbers = answer["run"], {}
    for plane in [f["plane"] for f in run["fly_overs"] if f["plane"]] + run["tracks"]:
        number = numbers.setdefault(plane["icao"], len(numbers) + 1)
        plane.update(name=plane["type"] or f"plane {number}", icao=f"plane {number}")
    return answer


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    box, link, out = sys.argv[1:]
    answer = nameless(unlock(Path(box).read_bytes(), link))
    Path(out).write_text(json.dumps(answer, separators=(",", ":")), encoding="utf-8")
    print(f"{out}: {answer['outcome']}, {len(answer['run']['places'])} places")


if __name__ == "__main__":
    main()
