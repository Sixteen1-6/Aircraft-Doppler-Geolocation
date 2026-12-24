#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43"]
# ///
"""One visitor's recording, from the locked file to the locked answer.

    visitors/job.py open FILE FOLDER       unlocks what the upload page made (a .zip) into FOLDER, with the private key
                                           in the environment variable LOCATE_KEY
    visitors/job.py run FOLDER [--data D]  runs ./locate on it and writes the answer, locked, to FOLDER/answer/NAME.bin

They are two commands so that the private key is gone before the search begins. In a public repository everyone can read
what a run prints, so these print nothing about the recording: no date, no place, not even whether there is one. All of
that is in the answer, which only the visitor's private link opens. site/locate/lock.js is the other side.
"""
import argparse
import array
import ast
import base64
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import wave
import zipfile
from pathlib import Path

import places
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
MAGIC, ANSWER = b"DOPPLER1", b"DOPPLERA"
RATE = 2000                                    # Hz, of the samples that the page sends
BLOCK = 256                                    # samples that share a scale (lock.js)
SHORTEST, LONGEST = 15 * 60, 120 * 60          # s, as on the page (when.js)
BIGGEST = 25_000_000                           # bytes: GitHub takes no larger attachment
PATIENCE = 45 * 60                             # s: a search that takes longer is stopped
LISTED = 15                                    # places that the answer lists, best first
GAP = "/*DATA*/null"                           # stands in the report page for its data
# The functions that the slides of the mathematics (site/locate/deck.js) show, as they are in the program
SHOWN = {"picture": ("listen", "picture"), "curve": ("match", "curve"), "share": ("match", "share"),
         "worth": ("match", "worth"), "odds": ("match", "odds"), "solve": ("solve", "_pull"),
         "luck": ("verdict", "by_luck"), "verdict": ("verdict", "decide")}


class Refused(Exception):
    """The file is not one that the page makes, or it asks for something that can't be done."""


# ---------------------------------------------------------------- opening

def _checked(about, samples):
    """The request, checked: nothing in it is believed because the page would never send it."""
    date, start, tol, reply = (about.get(k) for k in ("date", "start", "tol", "reply"))
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", date) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", start):
            raise ValueError
        away = dt.datetime.fromisoformat(start) - dt.datetime.fromisoformat(date + "T00:00:00Z")
        if not dt.timedelta(0) <= away <= dt.timedelta(days=1):
            raise ValueError
    except (TypeError, ValueError):
        raise Refused("the date or the start time can't be right") from None
    if isinstance(tol, bool) or not isinstance(tol, (int, float)) or not 1 <= tol <= 43_200:
        raise Refused("the give or take can't be right")
    if not isinstance(reply, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", reply):
        raise Refused("the key for the answer is missing")
    if not SHORTEST - 1 <= samples / RATE <= LONGEST + 1:
        raise Refused(f"the recording must be {SHORTEST // 60} minutes to {LONGEST // 3600} hours long")
    return dict(date=date, start=start, tol=tol, reply=reply)


def unsqueeze(sound):
    """The samples, 16 bits, of what squeeze() in site/locate/lock.js made of them."""
    if len(sound) % (1 + BLOCK * 3 // 2):
        raise Refused("this is not a file that the page made")
    out = array.array("h")
    for at in range(0, len(sound), 1 + BLOCK * 3 // 2):
        halved, block = sound[at], sound[at + 1:at + 1 + BLOCK * 3 // 2]
        if halved > 4:
            raise Refused("this is not a file that the page made")
        for low, both, high in zip(block[::3], block[1::3], block[2::3], strict=True):
            out.append((low + (both & 15) * 256 - 2048) << halved)
            out.append((both >> 4) + high * 16 - 2048 << halved)
    if sys.byteorder == "big":
        out.byteswap()
    return out


def unlock(blob, private_pem):
    """The request and the samples (16 bits, little-endian) in a locked file."""
    if blob[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                (entry,) = z.infolist()
                if entry.file_size > BIGGEST:
                    raise ValueError
                blob = z.read(entry)
        except (ValueError, zipfile.BadZipFile, NotImplementedError, RuntimeError):
            raise Refused("this is not a file that the page made") from None
    key = serialization.load_pem_private_key(private_pem, None)
    wrapped = key.key_size // 8
    if blob[:8] != MAGIC or len(blob) < 8 + wrapped + 12 + 16:
        raise Refused("this is not a file that the page made")
    iv, locked = blob[8 + wrapped:20 + wrapped], blob[20 + wrapped:]
    try:
        once = key.decrypt(blob[8:8 + wrapped], padding.OAEP(padding.MGF1(hashes.SHA256()), hashes.SHA256(), None))
        plain = AESGCM(once).decrypt(iv, locked, MAGIC)
    except (ValueError, InvalidTag):
        raise Refused("it was locked for another project, or it is damaged") from None
    size = int.from_bytes(plain[:4], "little")
    try:
        about = json.loads(plain[4:4 + size])
        if not isinstance(about, dict):
            raise ValueError
    except (ValueError, RecursionError):
        raise Refused("this is not a file that the page made") from None
    sound = unsqueeze(plain[4 + size:])
    return _checked(about, len(sound)), sound.tobytes()


def name_of(reply):
    """The name under which the answer is published: it says nothing about the key it is made from."""
    return hashlib.sha256(b"name:" + reply.encode()).hexdigest()[:20]


def open_blob(blob, folder, private_pem):
    """Unlocks a request into folder: recording.wav and request.json. Returns the answer's name."""
    request, sound = unlock(blob, private_pem)
    folder.mkdir(parents=True, exist_ok=True)
    with wave.open(str(folder / "recording.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(sound)
    (folder / "request.json").write_text(json.dumps(request))
    return name_of(request["reply"])


# ---------------------------------------------------------------- searching and answering

def code_shown():
    """The source of the functions in SHOWN: {name: {file, line, text}}. One that isn't there any more is left out."""
    out = {}
    for name, (module, function) in SHOWN.items():
        path = REPO / "flyby" / f"{module}.py"
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for node in ast.parse(text).body:
            if isinstance(node, ast.FunctionDef) and node.name == function:
                out[name] = dict(file=f"flyby/{module}.py", line=node.lineno, name=function,
                                 text="\n".join(text.splitlines()[node.lineno - 1:node.end_lineno]))
    return out


def rules():
    """The numbers that the page names, read from the program so that it can't name old ones: those that decide
    (verdict.py), and how many random planes show what luck does (match.py)."""
    def numbers(module):
        tree = ast.parse((REPO / "flyby" / f"{module}.py").read_text(encoding="utf-8"))
        return {x.targets[0].id: x.value.value for x in tree.body if isinstance(x, ast.Assign)
                and isinstance(x.targets[0], ast.Name) and isinstance(x.value, ast.Constant)}
    return numbers("verdict") | {"PLANES": numbers("match")["PLANES"]}


def taken_apart(report):
    """The report page's data, and the page with a gap where they were, which site/locate/answer.js fills again."""
    data = re.search(r"^const D = (\{.*\});$", report, re.M)
    if not data:
        raise ValueError("the report page holds its data in another way than taken_apart() expects")
    return json.loads(data[1]), report[:data.start(1)] + GAP + report[data.end(1):]


def with_points(data):
    """The path of a script that is ./locate, but its report lists the best LISTED places. Nothing else is different:
    the search and its verdict don't know that number. The packages it needs are read from ./locate itself."""
    program = REPO / "locate"
    if not (REPO / "flyby" / "report.py").exists():
        return program
    needs = re.search(r"^# /// script\n(?:#.*\n)*?# ///\n", program.read_text(encoding="utf-8"), re.M)[0]
    script = data / f"locate_{LISTED}.py"
    data.mkdir(parents=True, exist_ok=True)
    script.write_text(f"""{needs}import runpy
import sys

sys.path.insert(0, {str(REPO)!r})
from flyby import report

report.LISTED = {LISTED}
runpy.run_path({str(program)!r}, run_name="__main__")
""", encoding="utf-8")
    return script


def named(place, data):
    """The town, county and state of the answer, or None if they can't be told: an answer without them is still one."""
    try:
        return places.near(place["lat"], place["lon"], data / "places")
    except Exception:
        return None


def search(folder, data, patience=PATIENCE):
    """Runs ./locate on an opened recording. Returns the answer: what outcome.json says, and what the page shows."""
    request = json.loads((folder / "request.json").read_text())
    name, asked = name_of(request["reply"]), {k: request[k] for k in ("date", "start", "tol")}
    results = data / "results" / name
    command = ["uv", "run", "--script", str(with_points(data)), str(folder / "recording.wav"), request["date"],
               "--start", request["start"], "--tol", str(request["tol"]), "--name", name, "--data", str(data)]
    log = folder / "log.txt"
    try:
        with open(log, "wb") as out:
            code = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                                  timeout=patience).returncode
        why = None
    except subprocess.TimeoutExpired:
        code, why = 1, f"it took longer than {patience // 60} minutes"
    said = log.read_text(encoding="utf-8", errors="replace").replace(str(folder), "").replace(str(data), "")
    if code == 0 and (results / "outcome.json").exists():
        found = json.loads((results / "outcome.json").read_text())
        shown, report = taken_apart((results / "report" / "index.html").read_text(encoding="utf-8"))
        near = named(found["guess"], data) if found["outcome"] == "located" else None
        return dict(asked, outcome=found["outcome"], reason=found["reason"], place=found["guess"], near=near,
                    luck=found["luck"],
                    lead=found["lead"], seconds=round(sum(found["seconds"].values())), run=shown, code=code_shown(),
                    rules=rules(), report=report)
    if not why:
        last = [x[8:] for x in said.splitlines() if x.startswith("locate: ")]
        why = last[-1] if code and last and "Traceback" not in said else "the program stopped with an error"
    return dict(asked, outcome="failed", reason=why, log=said[-3000:])


def lock_answer(answer, reply):
    """The answer, locked with the visitor's reply key."""
    key, iv = base64.urlsafe_b64decode(reply + "="), os.urandom(12)
    packed = gzip.compress(json.dumps(answer, separators=(",", ":")).encode(), 9)
    return ANSWER + iv + AESGCM(key).encrypt(iv, packed, ANSWER)


def run(folder, data):
    """Searches and writes the locked answer. Returns its path."""
    reply = json.loads((folder / "request.json").read_text())["reply"]
    try:
        answer = search(folder, data)
    except Exception as e:                     # the visitor gets an answer in any case, and the public log no details
        answer = dict(outcome="failed", reason="the program stopped with an error",
                      log=f"{type(e).__name__}: {e}"[-3000:])
    path = folder / "answer" / f"{name_of(reply)}.bin"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(lock_answer(answer, reply))
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    o = sub.add_parser("open")
    o.add_argument("file", type=Path)
    o.add_argument("folder", type=Path)
    r = sub.add_parser("run")
    r.add_argument("folder", type=Path)
    r.add_argument("--data", type=Path, default=Path.home() / "flyover-data")
    a = ap.parse_args()
    if a.what == "open":
        if not (key := os.environ.get("LOCATE_KEY", "")).strip():
            sys.exit("job: the private key is missing (the secret LOCATE_KEY, see visitors/README.md)")
        try:
            open_blob(a.file.read_bytes(), a.folder.resolve(), key.encode())
        except Refused as e:
            sys.exit(f"job: {e}")
        print("opened")
    else:
        run(a.folder.resolve(), a.data.expanduser().resolve())
        print("answered")


if __name__ == "__main__":
    main()
