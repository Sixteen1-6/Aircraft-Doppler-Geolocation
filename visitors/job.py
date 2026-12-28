#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43", "imageio-ffmpeg>=0.5"]
# ///
"""One visitor's recording, from the locked file to the locked answer.

    visitors/job.py open FILE FOLDER       unlocks what the upload page made into FOLDER, with the private key in the
                                           environment variable LOCATE_KEY
    visitors/job.py run FOLDER [--data D]  runs ./locate on it and writes the answer, locked, to FOLDER/answer/NAME.bin.
                                           With --tell, the mailbox hears of each step, locked like the answer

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
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import places
import postman
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
STATES = REPO / "site" / "locate" / "states.json"      # the names that the page offers
MAGIC, ANSWER = b"DOPPLER1", b"DOPPLERA"
RATE = 2000                                    # Hz, of the samples that the page sends
BLOCK = 256                                    # samples that share a scale (lock.js)
SHORTEST, LONGEST = 15 * 60, 120 * 60          # s, as on the page (when.js)
BIGGEST = postman.BIGGEST                      # bytes
BIRDS = 5_500_000                              # bytes: ten minutes for the birds are 4.9 million
HUM = 15                                       # s: who knows the start so well needs no hum (TOL in ./locate)
PATIENCE = 45 * 60                             # s: a search that takes longer is stopped
LISTED = 15                                    # places that the answer lists, best first
STEP = "step: "                                # begins the lines in which the search says how far it is
GAP = "/*DATA*/null"                           # stands in the report page for its data
# The functions that the slides of the mathematics (site/locate/deck.js) show, as they are in the program
SHOWN = {"picture": ("listen", "picture"), "curve": ("match", "curve"), "share": ("match", "share"),
         "worth": ("match", "worth"), "notes": ("notes", "worth"), "odds": ("match", "odds"),
         "solve": ("solve", "_pull"), "luck": ("verdict", "by_luck"), "verdict": ("verdict", "decide")}


class Refused(Exception):
    """The file is not one that the page makes, or it asks for something that can't be done."""


# ---------------------------------------------------------------- opening

def _checked(about, samples):
    """The request, checked: nothing in it is believed because the page would never send it."""
    date, start, tol, reply, state, hum = (about.get(k) for k in ("date", "start", "tol", "reply", "state", "hum"))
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
    if state is not None and state not in list(json.loads(STATES.read_text(encoding="utf-8"))):
        raise Refused("the state can't be right")
    if hum is not None and hum is not True:
        raise Refused("the choices can't be right")
    if not SHORTEST - 1 <= samples / RATE <= LONGEST + 1:
        raise Refused(f"the recording must be {SHORTEST // 60} minutes to {LONGEST // 3600} hours long")
    return dict(date=date, start=start, tol=tol, reply=reply) | {k: v for k, v in (("state", state), ("hum", hum)) if v}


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
    """What is in a locked file: the request, the samples (16 bits, little-endian) and the piece for the birds, which is
    empty unless the visitor asked for them. The request says "birds" if there is one."""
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
    rest, birds = plain[4 + size:], about.get("birds", 0)
    if type(birds) is not int or not 0 <= birds <= min(len(rest), BIRDS):
        raise Refused("the piece for the birds can't be right")
    piece, sound = rest[:birds], unsqueeze(rest[birds:])
    if piece and piece[:4] != b"OggS":
        raise Refused("the piece for the birds can't be right")
    return _checked(about, len(sound)) | (dict(birds=True) if piece else {}), sound.tobytes(), piece


def name_of(reply):
    """The name under which the answer is published: it says nothing about the key it is made from."""
    return hashlib.sha256(b"name:" + reply.encode()).hexdigest()[:20]


def open_blob(blob, folder, private_pem):
    """Unlocks a request into folder: recording.wav, request.json and perhaps birds.ogg. Returns the answer's name."""
    request, sound, birds = unlock(blob, private_pem)
    folder.mkdir(parents=True, exist_ok=True)
    with wave.open(str(folder / "recording.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(sound)
    if birds:
        (folder / "birds.ogg").write_bytes(birds)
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


def program(data):
    """The path of a script that is ./locate, but its report lists the best LISTED places, and it says in a line of its
    own when a step begins and when it ends, also when it listens for the hum and the birds. Nothing else is different:
    the search and its verdict don't know of either.
    The packages it needs are read from ./locate itself."""
    original = REPO / "locate"
    if not (REPO / "flyby" / "report.py").exists():
        return original
    needs = re.search(r"^# /// script\n(?:#.*\n)*?# ///\n", original.read_text(encoding="utf-8"), re.M)[0]
    script = data / f"locate_{LISTED}.py"
    data.mkdir(parents=True, exist_ok=True)
    script.write_text(f"""{needs}import json
import runpy
import sys
import time

sys.path[:0] = [{str(REPO)!r}, {str(REPO / "sound-cues")!r}]
from flyby import report, run

report.LISTED = {LISTED}


def tell(*step):                               # in one piece: several steps can speak at the same time
    sys.stdout.write("\\n{STEP}" + json.dumps(step) + "\\n")
    sys.stdout.flush()


class Steps(run.Steps):
    def begin(self, name, does):
        super().begin(name, does)
        tell(self.done[-1][0], time.time())

    def end(self, result):
        super().end(result)
        name, _, words, seconds = self.done[-1]
        tell(name, words, seconds)


def told(name, listen):
    def listened(*about, **more):
        since = time.time()
        tell(name, since)
        hint = listen(*about, **more)
        tell(name, hint.text, round(time.time() - since, 1))
        return hint
    return listened


run.Steps = Steps
with open(sys.argv[1], encoding="utf-8") as f:
    known = json.load(f)
if known.get("hum") or "birds" in known:
    from soundcues import hints
    hints.from_hum, hints.from_birds = told("hum", hints.from_hum), told("birds", hints.from_birds)
runpy.run_path({str(original)!r}, run_name="__main__")
""", encoding="utf-8")
    return script


def for_visitors(text):
    """What ./locate says, without the parts that name one of its options: a visitor has no command line."""
    return " ".join(s for s in re.split(r"(?<=[.;]) ", text) if not re.search(r"--\w", s)).removesuffix(";")


def steps(said):
    """What the search has said about its steps: dict(done=[[name, what came out of it, seconds], ...], open={name: when
    it began}). More than one can be open: the hum and the birds are heard beside the others."""
    done, now = [], {}
    for text in said[:said.rfind("\n") + 1].splitlines():
        if text.startswith(STEP):
            name, *more = json.loads(text[len(STEP):])
            if len(more) == 1:
                now[name] = more[0]
            else:
                now.pop(name, None)
                done.append([name, for_visitors(more[0]) if name != "report" else "", more[1]])
    return dict(done=done, open=now)


def follow(command, log, patience, tell, far=steps):
    """Runs a command that writes to the file log, and calls tell(far(what it said)) whenever that has changed. Returns
    its exit code and what it said."""
    until, before = time.monotonic() + patience, None
    with open(log, "wb") as out:
        p = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=out)
    while True:
        try:
            code = p.wait(min(1, patience))
        except subprocess.TimeoutExpired:
            code = None
        said = log.read_text(encoding="utf-8", errors="replace")
        if tell and (now := far(said)) != before:
            before = now
            tell(now)
        if code is not None:
            return code, said
        if time.monotonic() > until:
            p.terminate()                      # uv hands this on to the search, which a kill would leave running
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            raise subprocess.TimeoutExpired(command, patience)


def named(place, data):
    """The town, county and state of the answer, or None if they can't be told: an answer without them is still one."""
    try:
        return places.near(place["lat"], place["lon"], data / "places")
    except Exception:
        return None


def birds_as_wav(folder):
    """birds.ogg as birds.wav, so that ./locate sees only sound files that this program wrote. The Ogg file is a
    stranger's, and ffmpeg reads it as nothing but Ogg: some other formats can name files to open. False if it can't."""
    exe = shutil.which("ffmpeg")
    if exe is None:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    command = [exe, "-v", "error", "-y", "-protocol_whitelist", "file", "-f", "ogg", "-i", str(folder / "birds.ogg"),
               "-t", "660", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(folder / "birds.wav")]
    try:
        return subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=300).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def grids(folder, date):
    """How many power grids are done with for the date: their record is there, or a mark that they had none."""
    there = (p.name for p in folder.glob(f"*_{date.replace('-', '')}T0000_*"))
    return len({name.split("_")[0] for name in there if name.endswith((".csv.gz", ".none"))})


def search(folder, data, patience=PATIENCE, tell=None):
    """Runs ./locate on an opened recording. Returns the answer: what outcome.json says, and what the page shows. tell
    is called with how far it is whenever that has changed: steps(), but with how many seconds each open one has taken,
    and which clues were asked for."""
    request = json.loads((folder / "request.json").read_text())
    name, asked = name_of(request["reply"]), {k: v for k, v in request.items() if k != "reply"}
    results = data / "results" / name
    known = dict(audio="recording.wav", date=request["date"], start_utc=request["start"], tol_s=request["tol"],
                 name=name)
    known |= {k: request[k] for k in ("state", "birds") if k in request}
    known["hum"], notes = "hum" in request, []  # ./locate would use it if nothing were said, but the visitor decides
    if known["hum"] and request["tol"] <= HUM:
        known["hum"] = False
        notes.append("The mains hum was not asked: it can't tell the start any better than you did.")
    if "birds" in request:
        if birds_as_wav(folder):
            known["birds_audio"] = "birds.wav"
        else:                                  # the planes matter most: it goes on without the birds
            del known["birds"]
            notes.append("The birds could not be used: the pieces of sound for them can't be read.")
    clues = [k for k in ("hum", "birds") if known.get(k)]
    (folder / "input.json").write_text(json.dumps(known))
    command = ["uv", "run", "--script", str(program(data)), str(folder / "input.json"), "--data", str(data)]
    log = folder / "log.txt"

    def far(said):
        now = steps(said) | dict(clues=clues)
        if "hum" in now["open"]:               # most of it is building the records of the three power grids for the day
            now["part"] = [grids(data / "gridlog", request["date"]), 3]
        return now

    def news(now):
        tell(now | dict(open=[[name, round(time.time() - began)] for name, began in now["open"].items()]))
    try:
        (code, said), why = follow(command, log, patience, tell and news, far), None
    except subprocess.TimeoutExpired:
        code, said = 1, log.read_text(encoding="utf-8", errors="replace")
        why = f"it took longer than {patience // 60} minutes"
    said = said.replace(str(folder), "").replace(str(data), "")
    if code == 0 and (results / "outcome.json").exists():
        found = json.loads((results / "outcome.json").read_text())
        shown, report = taken_apart((results / "report" / "index.html").read_text(encoding="utf-8"))
        near = named(found["guess"], data) if found["outcome"] == "located" else None
        both = found["places"] if "contradict" in found["reason"] else None        # the planes' place, the hum's
        return dict(asked, outcome=found["outcome"], reason=found["reason"], place=found["guess"], near=near,
                    outside=found.get("outside"), both=both, luck=found["luck"],
                    notes=notes + [for_visitors(x) for x in found.get("notes", [])],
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


def run(folder, data, tell=None):
    """Searches and writes the locked answer. Returns its path. tell(name, box) is called with each step of the search,
    locked like the answer: whoever carries it learns that the search goes on, and nothing else."""
    reply = json.loads((folder / "request.json").read_text())["reply"]
    try:
        answer = search(folder, data, tell=tell and (lambda now: tell(name_of(reply), lock_answer(now, reply))))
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
    r.add_argument("--tell", action="store_true", help="tell the mailbox of each step (in a run of locate.yml)")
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
        run(a.folder.resolve(), a.data.expanduser().resolve(), postman.progress if a.tell else None)
        print("answered")


if __name__ == "__main__":
    main()
